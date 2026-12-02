"""Fixed, administrator-authorized maintenance for Debian and pinned CoMaps.

Package operations run in a separate system service, so ending the desktop
session does not terminate dpkg. No endpoint accepts commands, package names,
repository URLs, signing policies, profile paths or an operating-system release.
"""
from __future__ import annotations

import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from .components import _host_json, _secure_location, read_regular
from .errors import OfflineError

ROOT = Path('/var/lib/offlinewerk/native-updates')
HELPER = '/usr/lib/offlinewerk/offlinewerk-native-maintenance'
MAP_SCRIPT = Path('/usr/share/offlinewerk/scripts/install-comaps.py')
PROFILES = Path('/usr/share/offlinewerk/profiles')
COMMON_LOCK = Path('/var/lib/offlinewerk/component-updates/install.lock')
ACTIONS = {'check', 'apply-system', 'apply-maps'}
ENVIRONMENT = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C', 'LANG': 'C',
               'DEBIAN_FRONTEND': 'noninteractive', 'NEEDRESTART_MODE': 'l'}
VERSION = re.compile(r'[0-9][0-9A-Za-z.+~:-]{0,127}\Z')
PLAN_ID = re.compile(r'[a-f0-9]{64}\Z')
APT_PREFERENCES = '''Package: offlinewerk*
Pin: version *
Pin-Priority: -1

Package: *
Pin: release n=trixie
Pin-Priority: 700

Package: *
Pin: release n=trixie-security
Pin-Priority: 700

Package: *
Pin: release n=trixie-updates
Pin-Priority: 700

Package: *
Pin: release *
Pin-Priority: -1
'''


def fail(message, code='native_update_failed'):
    raise OfflineError(message, code)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def _json(path):
    _secure_location(path)
    value = json.loads(read_regular(path))
    if not isinstance(value, dict):
        fail('Invalid native maintenance record.', 'native_state_invalid')
    return value


def status():
    """Only public package metadata; no host files or credentials are returned."""
    result = {'schema_version': 1, 'state': 'not_checked', 'plan': None,
              'authorization_required': True, 'reboot_required': Path('/run/reboot-required').is_file(),
              'base': 'debian-13', 'os_release_upgrade_supported': False}
    try:
        if (ROOT / 'status.json').exists():
            record = _json(ROOT / 'status.json')
            result.update({key: record[key] for key in ('state', 'action', 'started_at', 'finished_at', 'error_code') if key in record})
        if (ROOT / 'plan.json').exists():
            plan = _json(ROOT / 'plan.json')
            # Return only the named public fields, even if a future receipt
            # gains internal paths. Expired plans remain visible but disabled.
            result['plan'] = {key: plan[key] for key in ('id', 'created_at', 'expires_at', 'system', 'maps')}
            result['plan']['expired'] = time.time() >= plan['expires_at']
    except (OSError, ValueError, KeyError, TypeError, OfflineError):
        result.update(state='unavailable', error_code='native_state_invalid', plan=None)
    return result


def parse_plan(output):
    """Read apt's C-locale simulation and fail closed on removals/own packages."""
    if not isinstance(output, str) or len(output.encode()) > 4 * 1024 * 1024:
        fail('APT simulation output exceeds its limit.', 'native_plan_invalid')
    changes, seen = [], set()
    pattern = re.compile(r'^Inst ([a-z0-9][a-z0-9+.-]*(?::[a-z0-9]+)?) (?:\[([^\]]+)\] )?\(([^ ]+) .+\)$')
    for line in output.splitlines():
        if line.startswith(('Remv ', 'Purg ')):
            fail('Native maintenance cannot remove packages.', 'native_plan_unsafe')
        if not line.startswith('Inst '):
            continue
        match = pattern.fullmatch(line)
        if not match or match[1] in seen or not VERSION.fullmatch(match[3]):
            fail('Unrecognized APT installation plan.', 'native_plan_invalid')
        package, before, after = match.groups()
        if package.split(':')[0].startswith('offlinewerk'):
            fail('OfflineWerk packages must use the signed component channel.', 'native_plan_unsafe')
        seen.add(package)
        changes.append({'package': package, 'installed_version': before, 'candidate_version': after})
    if len(changes) > 5000:
        fail('APT update plan is too large.', 'native_plan_invalid')
    return sorted(changes, key=lambda item: item['package'])


def _run(arguments, *, runner=subprocess.run, capture=False, log=None):
    kwargs = {'env': ENVIRONMENT, 'check': False, 'text': True}
    if capture:
        kwargs['capture_output'] = True
    elif log is not None:
        kwargs.update(stdout=log, stderr=subprocess.STDOUT)
    process = runner(arguments, **kwargs)
    if process.returncode:
        fail('The package tool failed. Review the administrator maintenance log before retrying.', 'native_tool_failed')
    return process.stdout if capture else None


def _base(runner):
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    if (release.get('ID', '').strip('"') not in {'debian', 'raspbian'}
            or release.get('VERSION_ID', '').strip('"') != '13'
            or release.get('VERSION_CODENAME', '').strip('"') != 'trixie'):
        fail('Native maintenance requires the supported Debian 13 base.', 'native_base_unsupported')
    arch = _run(['/usr/bin/dpkg', '--print-architecture'], runner=runner, capture=True).strip()
    if arch not in {'amd64', 'arm64'}:
        fail('Unsupported native architecture.', 'native_base_unsupported')
    audit = _run(['/usr/bin/dpkg', '--audit'], runner=runner, capture=True)
    if audit.strip():
        fail('dpkg reports unfinished package work; administrator recovery is required before another update.', 'native_recovery_required')
    return arch


def _maps_plan(arch):
    profile = PROFILES / ('comaps-' + arch + '.json')
    if not MAP_SCRIPT.is_file() or not profile.is_file():
        return {'supported': False, 'available': False, 'version': None, 'installed_version': None,
                'profile_sha256': None, 'installation_verified': False, 'reason': 'maps_component_not_installed'}
    _secure_location(profile)
    _secure_location(MAP_SCRIPT)
    spec = importlib.util.spec_from_file_location('offlinewerk_native_comaps', MAP_SCRIPT)
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    value, _, _ = installer.load_profile(profile)
    installed = {}
    if installer.RECEIPT.exists():
        installed = _json(installer.RECEIPT)
    refs = [*value['runtime_components'], {'ref': value['ref'], 'ostree_commit': value['ostree_commit']}]
    actual_matches = all(installer.existing_info(item['ref'], '--show-commit') == item['ostree_commit'] for item in refs)
    keys = ('ref', 'ostree_commit', 'runtime_components')
    receipt_matches = all(installed.get(key) == value.get(key) for key in keys)
    needed = not actual_matches or not receipt_matches or installed.get('signatures_verified') is not True
    return {'supported': True, 'available': needed, 'version': value['app_version'], 'profile_sha256': hashlib.sha256(profile.read_bytes()).hexdigest(),
            'installed_version': installed.get('app_version'), 'installation_verified': not needed}


def _arguments(preferences):
    return ['/usr/bin/apt-get', '-o', 'APT::Get::AllowUnauthenticated=false',
            '-o', 'APT::Default-Release=', '-o', 'APT::Get::allow-downgrades=false',
            '-o', 'APT::Get::allow-change-held-packages=false', '-o', 'APT::Get::force-yes=false',
            '-o', 'APT::Get::AutomaticRemove=false', '-o', 'APT::Get::Purge=false',
            '-o', 'Acquire::AllowInsecureRepositories=false', '-o', 'Acquire::AllowDowngradeToInsecureRepositories=false',
            '-o', 'Acquire::Check-Valid-Until=true', '-o', 'Acquire::Retries=2',
            '-o', 'Acquire::http::Timeout=30', '-o', 'Acquire::https::Timeout=30',
            '-o', 'Dir::Etc::preferences=' + str(preferences), '-o', 'Dir::Etc::preferencesparts=-',
            '-o', 'Dpkg::Options::=--force-confold', '-o', 'DPkg::Lock::Timeout=60']


def _make_plan(apt, arch, runner):
    output = _run([*apt, '--simulate', '--no-remove', '--with-new-pkgs', 'upgrade'], runner=runner, capture=True)
    return {'system': parse_plan(output), 'maps': _maps_plan(arch)}


def _exact_plan(apt, changes, runner):
    versions = [item['package'] + '=' + item['candidate_version'] for item in changes]
    output = _run([*apt, '--simulate', '--no-remove', 'install', *versions], runner=runner, capture=True)
    if parse_plan(output) != changes:
        fail('The exact package transaction differs from the reviewed plan.', 'native_plan_stale')
    return versions


def _verify_installed(changes, runner):
    names = [item['package'] for item in changes]
    output = _run(['/usr/bin/dpkg-query', '--show', '--showformat=${binary:Package}\t${db:Status-Status}\t${Version}\n', *names],
                  runner=runner, capture=True)
    installed = {}
    for line in output.splitlines():
        fields = line.split('\t')
        if len(fields) != 3 or fields[0] in installed:
            fail('The actual dpkg result is ambiguous.', 'native_verification_failed')
        installed[fields[0]] = fields[1:]
    for item in changes:
        name = item['package']
        actual = installed.get(name)
        if actual is None and ':' not in name:
            matches = [value for key, value in installed.items() if key.split(':')[0] == name]
            actual = matches[0] if len(matches) == 1 else None
        if actual != ['installed', item['candidate_version']]:
            fail('A planned package did not reach its exact installed version.', 'native_verification_failed')


def perform(action, plan_id=None, *, runner=subprocess.run):
    """Privileged worker; public caller may choose only a fixed action/plan ID."""
    if os.getuid() != 0:
        fail('Administrator authentication is required.', 'authorization_required')
    if action not in ACTIONS or (action != 'check' and (not isinstance(plan_id, str) or not PLAN_ID.fullmatch(plan_id))):
        fail('Invalid fixed native-maintenance action.', 'invalid_request')
    _secure_location(ROOT, exists=False)
    ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)
    _secure_location(ROOT)
    _secure_location(COMMON_LOCK, exists=False)
    COMMON_LOCK.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd = os.open(COMMON_LOCK, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'a+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fail('Another software update is running.', 'busy')
        report = {'schema_version': 1, 'state': 'running', 'action': action, 'started_at': int(time.time())}
        _host_json(ROOT / 'status.json', report)
        try:
            arch = _base(runner)
            with tempfile.TemporaryDirectory(prefix='apt-', dir=ROOT) as temp:
                preferences = Path(temp) / 'preferences'
                preferences.write_text(APT_PREFERENCES)
                apt = _arguments(preferences)
                log_fd = os.open(ROOT / 'administrator.log', os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
                with os.fdopen(log_fd, 'w') as log:
                    if action == 'check':
                        _run([*apt, '--error-on=any', 'update'], runner=runner, log=log)
                        current = _make_plan(apt, arch, runner)
                        current.update(schema_version=1, created_at=int(time.time()), expires_at=int(time.time()) + 3600,
                                       architecture=arch)
                        current['id'] = hashlib.sha256(_canonical(current)).hexdigest()
                        _host_json(ROOT / 'plan.json', current)
                    else:
                        previous = _json(ROOT / 'plan.json')
                        payload = {key: value for key, value in previous.items() if key != 'id'}
                        if (previous.get('id') != plan_id or hashlib.sha256(_canonical(payload)).hexdigest() != plan_id
                                or time.time() >= previous.get('expires_at', 0) or previous.get('architecture') != arch):
                            fail('The maintenance plan expired or changed. Check again.', 'native_plan_stale')
                        current = _make_plan(apt, arch, runner)
                        if any(current[key] != previous[key] for key in ('system', 'maps')):
                            fail('Package candidates or the pinned maps profile changed. Check again.', 'native_plan_stale')
                        if action == 'apply-maps' and current['maps'].get('supported') is False:
                            fail('The native maps component is not installed.', 'native_maps_unavailable')
                        if action == 'apply-system' and current['system']:
                            versions = _exact_plan(apt, current['system'], runner)
                            auto_output = _run(['/usr/bin/apt-mark', 'showauto'], runner=runner, capture=True)
                            auto_before = set(auto_output.splitlines())
                            _run([*apt, '--download-only', '--yes', '--no-remove', 'install', *versions], runner=runner, log=log)
                            # Re-evaluate after download and refuse changed plans.
                            if _make_plan(apt, arch, runner) != current:
                                fail('The package plan changed while downloading.', 'native_plan_stale')
                            _exact_plan(apt, current['system'], runner)
                            _run([*apt, '--no-download', '--yes', '--no-remove', 'install', *versions], runner=runner, log=log)
                            _verify_installed(current['system'], runner)
                            # An exact `install package=version` can change
                            # automatic-package flags. Preserve old automatic
                            # dependencies and mark newly required deps auto.
                            auto = [item['package'] for item in current['system'] if item['installed_version'] is None
                                    or item['package'] in auto_before or item['package'].split(':')[0] in auto_before]
                            if auto:
                                _run(['/usr/bin/apt-mark', 'auto', *auto], runner=runner, log=log)
                        elif action == 'apply-maps' and current['maps']['available']:
                            _run(['/usr/bin/python3', '-I', str(MAP_SCRIPT), '--profile', str(PROFILES / ('comaps-' + arch + '.json')), '--apply'], runner=runner, log=log)
                        _base(runner)
                        if action == 'apply-maps' and _maps_plan(arch)['available']:
                            fail('The actual maps installation did not reach its pinned version.', 'native_verification_failed')
                        # The used plan is intentionally single-use, even when
                        # a tool needed no work. A new check observes new state.
                        (ROOT / 'plan.json').unlink()
            report.update(state='checked' if action == 'check' else 'completed', finished_at=int(time.time()))
            _host_json(ROOT / 'status.json', report)
            return report
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, OfflineError) as error:
            report.update(state='failed', finished_at=int(time.time()), error_code=getattr(error, 'code', 'native_update_failed'))
            _host_json(ROOT / 'status.json', report)
            raise


def launch(action, plan_id=None, *, runner=subprocess.run):
    if os.getuid() != 0:
        fail('Administrator authentication is required.', 'authorization_required')
    if action not in ACTIONS or (action != 'check' and (not isinstance(plan_id, str) or not PLAN_ID.fullmatch(plan_id))):
        fail('Invalid fixed native-maintenance action.', 'invalid_request')
    command = ['/usr/bin/systemd-run', '--unit=offlinewerk-native-maintenance', '--collect', '--wait',
               '--service-type=exec', '--property=UMask=0077', '--property=TimeoutStopSec=infinity',
               '--', '/usr/bin/python3', '-I', '-m', 'offlinewerk.native_updates', '--worker', action]
    if action != 'check':
        command.append(plan_id)
    _run(command, runner=runner)
    return {'ok': True, 'action': action}


def request(action, plan_id=None):
    if action not in ACTIONS or (action != 'check' and (not isinstance(plan_id, str) or not PLAN_ID.fullmatch(plan_id))):
        fail('Invalid native-maintenance request.', 'invalid_request')
    # The manager service intentionally has NoNewPrivileges=true. Handoff to
    # a sibling user unit preserves that boundary while polkit still asks the
    # active desktop administrator; the privileged helper creates a system job.
    command = ['/usr/bin/systemd-run', '--user', '--wait', '--pipe', '--collect', '--quiet', '/usr/bin/pkexec', HELPER, action]
    if action != 'check':
        command.append(plan_id)
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode:
        fail('Native maintenance failed or authorization was cancelled. Check its status before retrying.', 'native_authorization_or_operation_failed')
    return {'ok': True, 'native_updates': status(), 'restart_required': action != 'check'}


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if len(args) not in (2, 3) or args[0] != '--worker':
            fail('Use the fixed administrator-authorized maintenance helper.', 'invalid_request')
        print(json.dumps(perform(args[1], args[2] if len(args) == 3 else None), sort_keys=True))
        return 0
    except (OfflineError, OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({'ok': False, 'code': getattr(error, 'code', 'native_update_failed')}), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
