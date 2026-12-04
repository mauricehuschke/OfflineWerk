#!/usr/bin/python3
"""Actual Debian lifecycle in a disposable container, with explicit HDD fixtures.

Never execute this runner on a host. The parent docker controller supplies an
offline container, read-only artifacts and a fresh output directory.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time

TOKEN = 'explicit-acceptance-fixture-token-not-a-credential'
DATA = Path('/data/library')


def guard():
    if (os.getuid() != 0 or os.environ.get('OFFLINEWERK_DISPOSABLE_ACCEPTANCE') != 'package-lifecycle-v1'
            or not Path('/.dockerenv').is_file() or not Path('/results').is_dir()
            or not Path('/baseline/packages.json').is_file()):
        raise RuntimeError('This destructive package test runs only in its disposable Docker container.')


def read(path):
    path = Path(path)
    if path != path.resolve() or not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError('Unsafe or unbounded metadata input.')
    return json.loads(path.read_text())


def sha(path):
    path = Path(path)
    if path != path.resolve() or not path.is_file():
        raise ValueError('Input artifacts must be regular files without symlinks.')
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            value.update(chunk)
    return value.hexdigest()


def command(argv, timeout=600):
    print(json.dumps({'command': argv}), flush=True)
    return subprocess.run(argv, check=True, timeout=timeout, text=True, capture_output=True,
                          stdin=subprocess.DEVNULL,
                          env={**os.environ, 'DEBIAN_FRONTEND': 'noninteractive', 'LANG': 'C.UTF-8',
                               'PATH': '/usr/sbin:/usr/bin:/sbin:/bin'})


def storage():
    from offlinewerk.storage import Storage
    marker = read(DATA/'offlinewerk/.identity.json')
    # Only the physical mount boundary is a fixture. SQLite, file bytes,
    # signatures, installed code, apt and dpkg execute without stubs.
    return Storage(DATA, 'explicit-container-volume-fixture', marker['volume_id'], inspector=lambda _: {
        'filesystem_uuid': 'explicit-container-volume-fixture', 'fstype': 'ext4', 'external': True,
        'writable': True, 'total_bytes': 8*1024**3, 'free_bytes': shutil.disk_usage(DATA).free})


def snapshot_personal():
    files = [DATA/'offlinewerk/.identity.json', DATA/'offlinewerk/work/acceptance-sentinel.txt']
    files += sorted((DATA/'offlinewerk/apps').glob('*/state/state.sqlite'))
    return {str(path.relative_to(DATA/'offlinewerk')): sha(path) for path in files}


def seed():
    from offlinewerk.platform import APP_IDS, AppPlatform, AppState
    from offlinewerk.storage import register_volume
    DATA.mkdir(parents=True)
    info = {'filesystem_uuid': 'explicit-container-volume-fixture', 'fstype': 'ext4', 'external': True,
            'writable': True, 'total_bytes': 8*1024**3, 'free_bytes': shutil.disk_usage(DATA).free}
    store = register_volume(DATA, info['filesystem_uuid'], inspector=lambda _: info)
    AppPlatform(store).migrate()
    for app in APP_IDS:
        AppState(store, app).put_record('acceptance', 'preserve-me', {'text': 'Synthetic personal record', 'app': app})
    store.safe_path('work/acceptance-sentinel.txt').write_text('Synthetic personal file; retain through package upgrades/removal.\n')
    return {'applications': len(APP_IDS), 'personal_content_included': False}


def verify_personal():
    from offlinewerk.platform import APP_IDS, AppState
    store = storage()
    # A newly installed app has no personal record in the baseline.
    baseline = read(DATA/'offlinewerk'/'layout.json')['databases']
    for app in baseline:
        record = AppState(store, app).get_record('acceptance', 'preserve-me')
        if record['data'] != {'text': 'Synthetic personal record', 'app': app}:
            raise ValueError('A synthetic application record changed.')
    return {'applications': len(baseline), 'records_preserved': True}


def inventory():
    from offlinewerk.runtime_components import COMPONENT_IDS, snapshot
    value = snapshot()
    if value.get('mode') != 'installed' or value.get('unavailable') or {item['id'] for item in value.get('components', [])} != set(COMPONENT_IDS):
        raise ValueError('The actual installed component inventory is incomplete or invalid.')
    return {item['id']: item['version'] for item in value['components']}


def apply():
    from offlinewerk.components import ComponentUpdater, INSTALL_HELPER
    def authorized_root(args, **kwargs):
        # Polkit/session transport is outside this container test. The exact
        # installed root helper is executed, including real signature recheck,
        # apt simulation/installation and dpkg version queries.
        if INSTALL_HELPER not in args or args[-1] != '/bundle':
            raise ValueError('Unexpected privileged handoff command in acceptance fixture.')
        return subprocess.run([INSTALL_HELPER, '/bundle'], **kwargs)
    result = ComponentUpdater(storage(), runner=authorized_root).apply_bundle('/bundle')
    if result.get('ok') is not True:
        raise ValueError('The installed component updater did not complete.')
    return result


def api():
    from offlinewerk.manager import Manager
    from offlinewerk.server import LocalServer
    from offlinewerk.memory_policy import harden_process
    harden_process()
    store = storage()
    manager = Manager(storage_factory=lambda: store, volumes=lambda: [])
    server = LocalServer(8090, manager=manager, token=TOKEN)
    server.serve_forever()


def started_backend():
    process = subprocess.Popen(['/usr/bin/python3', '-I', '/acceptance/lifecycle.py', 'serve'],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for attempt in range(50):
            if process.poll() is not None:
                raise ValueError('The installed backend exited before readiness.')
            client = http.client.HTTPConnection('127.0.0.1', 8090, timeout=1)
            try:
                client.request('GET', '/api/status', headers={'X-Offlinewerk-Token': TOKEN})
                response = client.getresponse()
                raw = response.read(2*1024*1024 + 1)
                if response.status == 200 and len(raw) <= 2*1024*1024:
                    result = json.loads(raw)
                    return process, {'version': result['version'], 'pid': process.pid}
            except (OSError, ValueError):
                pass
            finally:
                client.close()
            time.sleep(.1)
        raise ValueError('The installed backend did not become ready.')
    except BaseException:
        stop(process)
        raise


def stop(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try: process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill(); process.wait(timeout=5)


def fresh(action):
    result = command(['/usr/bin/python3', '-I', '/acceptance/lifecycle.py', action])
    value = json.loads(result.stdout)
    return value


def lifecycle():
    guard()
    report = {'schema_version': 1, 'recorded_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'scope': 'real-apt-dpkg-installed-code-with-explicit-container-storage-fixture',
              'status': 'failed', 'steps': [], 'container_network': 'none',
              'physical_storage_validated': False, 'systemd_desktop_session_validated': False,
              'polkit_authorization_validated': False, 'hardware_execution_verified': False,
              'public_release_approved': False, 'memory_policy_qualified': False,
              'scope_limits': ['mount/USB metadata injected only in this test runner',
                               'privilege transport replaced by direct already-authorized root helper',
                               'backend restarted as a subprocess; no full desktop/systemd boot',
                               'no physical data drive, cloud account, medical approval or image acceptance']}
    backend = None
    try:
        packages = read('/baseline/packages.json')
        paths, names, old = [], [], {}
        for entry in packages.get('packages', []):
            name, filename = entry['package'], entry['file']
            if (not re.fullmatch(r'offlinewerk(?:-[a-z0-9-]+)?', name) or '/' in filename or '..' in filename
                    or not filename.endswith('.deb') or entry['id'] in old or name in names):
                raise ValueError('Invalid baseline package identity.')
            path = Path('/baseline')/filename
            if path.stat().st_size != entry['bytes'] or sha(path) != entry['sha256']:
                raise ValueError('Baseline package bytes differ from their build receipt.')
            paths.append(str(path)); names.append(name); old[entry['id']] = entry['version']
        if set(old) != set(packages.get('required_image_components', [])) or 'core' not in old:
            raise ValueError('Use the complete baseline package set declared by its build receipt.')
        report['baseline_receipt_sha256'] = sha('/baseline/packages.json')
        report['update_catalog_sha256'] = sha('/bundle/catalog.json')
        report['independent_trust_sha256'] = sha('/fixture-trust.json')
        base = ['/usr/bin/apt-get', '--no-download', '--no-remove', '--no-install-recommends', '--yes']
        command([*base, 'install', *paths])
        if fresh('inventory') != old:
            raise ValueError('Installed baseline versions differ from built package versions.')
        report['steps'].append({'id': 'baseline-real-install', 'result': 'passed', 'versions': old})
        # This isolated trust is not written back to source or a production host.
        shutil.copyfile('/fixture-trust.json', '/etc/offlinewerk/components-trust.json')
        Path('/etc/offlinewerk/components-trust.json').chmod(0o644)
        report['steps'].append({'id': 'seed-synthetic-personal-data', 'result': 'passed', **fresh('seed')})
        personal_before = snapshot_personal()
        backend, before = started_backend()
        report['steps'].append({'id': 'baseline-backend', 'result': 'passed', **before})
        updated = fresh('apply')
        report['steps'].append({'id': 'signed-real-apt-update', 'result': 'passed', 'result_summary': updated})
        after = fresh('inventory')
        signed = read('/bundle/catalog.json')['signed']
        targets = {entry['id']: entry for entry in signed['components']}
        changed_types = set()
        for ident, version in after.items():
            if version != old.get(ident):
                if ident not in targets or version != targets[ident]['version']:
                    raise ValueError('Installed version differs from signed target metadata.')
                changed_types.add(targets[ident]['type'])
        if not {'core', 'application', 'connector'} <= changed_types:
            raise ValueError('The acceptance bundle must upgrade core, at least one app and at least one engine.')
        stop(backend); backend = None
        backend, restarted = started_backend()
        if restarted['version'] != after['core'] or restarted['pid'] == before['pid']:
            raise ValueError('A fresh backend did not load the updated core.')
        report['steps'].append({'id': 'fresh-updated-backend', 'result': 'passed', **restarted, 'versions': after})
        report['steps'].append({'id': 'application-records-retained', 'result': 'passed', **fresh('personal')})
        if personal_before != snapshot_personal():
            raise ValueError('An unchanged-schema personal database or file changed during update.')
        contents = [entry for entry in signed['components'] if entry['type'] == 'content']
        if not contents:
            report['steps'].append({'id': 'content-update', 'result': 'not-run', 'reason': 'No signed content component supplied.'})
        else:
            state = read(DATA/'offlinewerk/system/updates/components.json')
            for entry in contents:
                installed = state.get('installed', {}).get(entry['id'], {})
                if installed.get('version') != entry['version'] or installed.get('artifact_sha256') != entry['artifact']['sha256']:
                    raise ValueError('Content state differs from the signed generation.')
                active = read(DATA/'offlinewerk/apps'/entry['app_id']/'packs'/entry['id']/'active.json')
                if active != {'schema_version': 1, **installed}:
                    raise ValueError('The active content pointer differs from the accepted generation.')
                if not installed.get('files'):
                    raise ValueError('The signed content fixture contains no files.')
                for content_file in installed['files']:
                    relative = Path(installed['path'])/content_file['path']
                    if relative.is_absolute() or '..' in relative.parts:
                        raise ValueError('Unsafe active content path.')
                    target = DATA/'offlinewerk'/relative
                    if target.stat().st_size != content_file['bytes'] or sha(target) != content_file['sha256']:
                        raise ValueError('Activated content bytes differ from their verified receipt.')
            report['steps'].append({'id': 'content-update', 'result': 'passed', 'components': len(contents)})
        stop(backend); backend = None
        command(['/usr/bin/apt-get', '--no-download', '--yes', 'purge', *names])
        if snapshot_personal() != personal_before:
            raise ValueError('Package removal deleted or changed personal data.')
        audit = command(['/usr/bin/dpkg', '--audit'])
        if audit.stdout.strip() or audit.stderr.strip():
            raise ValueError('The Debian package database is inconsistent after removal.')
        if Path('/usr/bin/offlinewerk').exists():
            raise ValueError('The core executable remains after package purge.')
        report['steps'].append({'id': 'real-purge-preserves-personal-data', 'result': 'passed'})
        report['status'] = 'passed' if contents else 'incomplete'
    except Exception as error:
        report['failure'] = {'type': type(error).__name__, 'code': getattr(error, 'code', 'lifecycle_failed')}
        print(json.dumps({'failure': str(error)}), flush=True)
        if isinstance(error, subprocess.CalledProcessError):
            print((error.stdout or '')[-16000:], flush=True)
            print((error.stderr or '')[-16000:], flush=True)
    finally:
        stop(backend)
        result = Path('/results/lifecycle.json')
        with result.open('x') as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False); stream.write('\n')
        result.chmod(0o600)
        os.chown(result, int(os.environ.get('REPORT_UID', '0')), int(os.environ.get('REPORT_GID', '0')))
    return 0 if report['status'] == 'passed' else 2


def main():
    action = sys.argv[1] if len(sys.argv) == 2 else ''
    guard()
    if action == 'run': return lifecycle()
    if action == 'serve': api(); return 0
    actions = {'seed': seed, 'inventory': inventory, 'apply': apply, 'personal': verify_personal}
    if action not in actions:
        raise ValueError('Unknown acceptance operation.')
    print(json.dumps(actions[action](), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
