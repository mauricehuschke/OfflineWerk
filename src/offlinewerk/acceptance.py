"""Read-only observations of an installed host; never a release approval.

No device is formatted, service restarted, package installed or credential
unlocked. Reports contain versions and checks, not account/file contents.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

from . import __version__
from .errors import OfflineError

MAX_BYTES = 2 * 1024 * 1024
STATUSES = {"passed", "failed", "not-run", "unavailable"}
MANUAL_CASES = (
    ("image-boot-install", "Boot and install the exact PC/Pi image on each claimed target."),
    ("cold-offline-workflows", "Reboot without internet/LAN and exercise the selected real collections."),
    ("physical-volume-failure", "Use an expendable drive for physical removal, power interruption and recovery."),
    ("restore-second-host", "Restore an independent backup and rebind the drive on another physical host."),
    ("native-graphics-media", "Exercise native Firefox, VLC, actual GPU/WebGL, codecs and input."),
    ("world-and-knowledge", "Download and verify the full selected world/ZIM collections, search and route offline."),
    ("gnss-navigation", "Acquire an offline fix and test the actual receiver and navigation features."),
    ("provider-imports", "Authorize real providers and check representative personal exports and subsequent imports."),
    ("clinical-content", "Obtain independent medical, editorial and language approval for exact licensed content."),
    ("source-and-release", "Review complete corresponding sources and authorized release attestations."),
    ("power-suspend", "Measure battery/power, suspend and thermal behavior on the target hardware."),
)


def _read(path, maximum=MAX_BYTES, *, protected=False):
    path = Path(path).absolute()
    if path != path.resolve():
        raise ValueError("symbolic_path")
    if protected:
        for parent in path.parents:
            info = parent.stat()
            if info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError("unprotected_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
            raise ValueError("not_bounded_regular_file")
        if protected and (info.st_uid != 0 or info.st_mode & 0o022):
            raise ValueError("unprotected_file")
        raw = stream.read(maximum + 1)
        if len(raw) > maximum or info.st_size != len(raw):
            raise ValueError("file_changed")
        after = os.fstat(stream.fileno())
        if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("file_changed")
        return raw


def _json(path, maximum=MAX_BYTES, *, protected=False):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    return json.loads(_read(path, maximum, protected=protected), object_pairs_hook=pairs)


def _kernel_text(path, maximum):
    # procfs/sysfs files deliberately report synthetic/zero lengths. These
    # fixed read-only host facts cannot use regular package-file length checks.
    with Path(path).open('rb') as stream:
        value = stream.read(maximum + 1)
    if len(value) > maximum:
        raise ValueError('host_fact_too_large')
    return value.decode(errors='replace')


def _command(argv, timeout=10):
    return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=timeout, text=True, check=False,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C",
                               **{key: os.environ[key] for key in ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS") if key in os.environ}})


def database_observation(storage, app_id):
    """Immutable, bounded SQLite inspection; refuse live journals/stale WAL views."""
    from .platform import APPLICATION_ID, STATE_SCHEMA_VERSION
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", app_id):
        raise ValueError("invalid_application")
    storage.validate()
    path = storage.safe_path(f"apps/{app_id}/state/state.sqlite")
    if path != path.resolve() or not path.is_file():
        raise ValueError("database_missing")
    def fingerprint():
        storage.validate()
        info = path.stat()
        for suffix in ("-wal", "-journal"):
            other = path.with_name(path.name + suffix)
            if other.is_symlink() or other.exists() and other.stat().st_size:
                raise ValueError("database_busy")
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns
    before = fingerprint()
    deadline = time.monotonic() + 5
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=0)) as db:
        db.enable_load_extension(False)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        schema = db.execute("PRAGMA user_version").fetchone()[0]
        magic = db.execute("PRAGMA application_id").fetchone()[0]
        if schema != STATE_SCHEMA_VERSION or magic != APPLICATION_ID:
            raise ValueError("database_incompatible")
        owner = db.execute("SELECT value FROM metadata WHERE key='app_id'").fetchone()
        if owner != (app_id,):
            raise ValueError("database_owner")
        if db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type IN ('view','trigger')").fetchone()[0]:
            raise ValueError("database_executable_schema")
        health = db.execute("PRAGMA quick_check(1)").fetchone()
        if health != ("ok",):
            raise ValueError("database_corrupt")
        count = db.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    if fingerprint() != before:
        raise ValueError("database_changed")
    return {"app_id": app_id, "schema": schema, "records": count,
            "integrity": "quick_check(1)", "personal_content_included": False}


class LinuxAcceptanceProbe:
    def __init__(self, config_path=None, port=8090):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("invalid_port")
        self.config_path, self.port = config_path, port

    def host(self):
        from .components import architecture
        release = {}
        for line in _read(Path('/etc/os-release').resolve(), 16384).decode().splitlines():
            if '=' in line:
                key, value = line.split('=', 1)
                if key in {'ID', 'VERSION_ID', 'VERSION_CODENAME'}:
                    release[key] = value.strip('"')[:128]
        facts = {"os": release, "architecture": architecture(), "kernel": platform.release(),
                 "cpu_count": os.cpu_count(), "report_uid": os.getuid()}
        try:
            raw = _kernel_text('/proc/meminfo', 65536)
            match = re.search(r'^MemTotal:\s+(\d+) kB$', raw, re.MULTILINE)
            facts['memory_bytes'] = int(match[1]) * 1024 if match else None
        except (OSError, ValueError):
            facts['memory_bytes'] = None
        facts['model'] = None
        for filename in ('/sys/devices/virtual/dmi/id/product_name', '/proc/device-tree/model'):
            try:
                facts['model'] = _kernel_text(filename, 512).strip('\x00\n')
                break
            except (OSError, ValueError):
                pass
        return facts

    def components(self):
        from .runtime_components import snapshot
        return snapshot()

    def package_bytes(self, inventory):
        checked = 0
        for component in inventory['components']:
            ident = component['id']
            if not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', ident):
                raise ValueError('invalid_component')
            manifest = _json('/usr/share/offlinewerk/components/' + ident + '.json', protected=True)
            files = manifest.get('files')
            if not isinstance(files, list) or not 1 <= len(files) <= 8192:
                raise ValueError('invalid_component_manifest')
            for entry in files:
                name = entry.get('path', '')
                # Administrator-owned conffiles may legitimately change (trust,
                # policy). Their current policy is checked separately.
                if name.startswith('/etc/'):
                    continue
                if not name.startswith('/usr/') or '..' in Path(name).parts:
                    raise ValueError('unexpected_package_path')
                expected = entry.get('bytes')
                if type(expected) is not int or not 0 <= expected <= 64 * 1024 * 1024:
                    raise ValueError('invalid_package_length')
                raw = _read(name, expected, protected=True)
                if len(raw) != expected or hashlib.sha256(raw).hexdigest() != entry.get('sha256'):
                    raise ValueError('package_file_changed')
                checked += 1
        return {'files_checked': checked, 'scope': 'exact-packaged-usr-files', 'conffiles_excluded': True}

    def package_audit(self):
        result = _command(['/usr/bin/dpkg', '--audit'])
        if result.returncode or result.stdout.strip() or result.stderr.strip():
            raise ValueError('package_database_inconsistent')
        return {'audit_exit_code': result.returncode}

    def memory(self):
        from .memory_policy import status
        value = status()
        # A swap file can live in a personally named directory. Export only
        # counts and diagnostic codes, never the kernel's literal path list.
        return {'schema_version': value['schema_version'], 'qualified': value['qualified'],
                'scope': value['scope'], 'active_swap_count': len(value.get('active_swap', [])),
                'reason_codes': [item['code'] for item in value.get('reasons', [])],
                'configuration_changes_applied': False,
                'administrator_memory_access_prevented': False}

    def trust(self):
        from .components import load_trust
        trust = load_trust()
        revoked = set(trust.get('revoked_key_ids', []))
        active = [key for key in trust['keys'] if key['id'] not in revoked]
        roles = sorted({role for key in active for role in key.get('roles', [])})
        return {'active_key_ids': [key['id'] for key in active], 'roles': roles,
                'configured': 'code' in roles and 'content' in roles,
                'scope': 'enrollment-only; no catalog fetched or publisher approval inferred'}

    def storage(self):
        from .config import get_storage
        return get_storage(self.config_path)

    def databases(self, storage, inventory):
        ids = sorted({item['app_id'] for item in inventory['components'] if item['type'] == 'application'})
        if not ids:
            raise ValueError('no_installed_applications')
        results = []
        for app_id in ids:
            try:
                results.append({'result': 'passed', **database_observation(storage, app_id)})
            except (OSError, ValueError, sqlite3.Error, OfflineError) as error:
                results.append({'app_id': app_id, 'result': 'failed',
                                'code': getattr(error, 'code', str(error) if isinstance(error, ValueError) else 'database_unavailable')})
        return results

    def service(self):
        result = _command(['/usr/bin/systemctl', '--user', 'is-active', 'offlinewerk-manager.service'])
        if result.returncode or result.stdout.strip() != 'active':
            raise ValueError('manager_service_not_active')
        return {'manager': 'active', 'desktop_session_scope': True}

    def interface(self):
        runtime = Path(os.environ.get('XDG_RUNTIME_DIR', str(Path(tempfile.gettempdir()) / f'offlinewerk-{os.getuid()}')))
        directory = runtime / 'offlinewerk'
        for path in (runtime, directory):
            info = path.stat()
            if path != path.resolve() or not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError('private_runtime_required')
        token_path = directory / 'ui-token'
        token_info = token_path.lstat()
        if token_info.st_uid != os.getuid() or token_info.st_mode & 0o077:
            raise ValueError('private_token_required')
        token = _read(token_path, 256).decode().strip()
        if not 20 <= len(token) <= 128:
            raise ValueError('invalid_token')
        result = {}
        for route in ('/dashboard', '/api/status', '/api/components/status'):
            client = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
            try:
                client.request('GET', route, headers={'X-Offlinewerk-Token': token})
                response = client.getresponse()
                body = response.read(MAX_BYTES + 1)
                if response.status != 200 or len(body) > MAX_BYTES:
                    raise ValueError('local_interface_unavailable')
                if route == '/dashboard':
                    if not response.getheader('Content-Security-Policy') or response.getheader('X-Content-Type-Options') != 'nosniff':
                        raise ValueError('interface_security_headers')
                else:
                    parsed = json.loads(body)
                    if not isinstance(parsed, dict):
                        raise ValueError('invalid_interface_response')
                    # Preserve only readiness/version; never raw provider state,
                    # credentials, mount labels, filenames or request tokens.
                    if route == '/api/status':
                        result['running_version'] = parsed.get('version')
                        result['configured'] = parsed.get('configured')
                        result['storage_available'] = parsed.get('storage', {}).get('available')
                    else:
                        result['restart_required'] = parsed.get('restart_required')
                result[route] = response.status
            finally:
                client.close()
        if result.get('running_version') != __version__ or result.get('restart_required') is True:
            raise ValueError('running_service_needs_restart')
        return result


def collect_report(config_path=None, port=8090, *, probe=None):
    probe = probe or LinuxAcceptanceProbe(config_path, port)
    checks = []
    def observe(ident, function, verdict=lambda _: True):
        try:
            evidence = function()
            success = verdict(evidence)
            checks.append({'id': ident, 'result': 'passed' if success else 'failed', 'evidence': evidence})
            return evidence
        except (OSError, ImportError, ValueError, sqlite3.Error, OfflineError, subprocess.SubprocessError) as error:
            # Exception text can contain a personal path or server response.
            # Known domain codes are sufficient for exported reports.
            code = getattr(error, 'code', None)
            if code is None and isinstance(error, ValueError) and re.fullmatch(r'[a-z][a-z0-9_]{0,79}', str(error)):
                code = str(error)
            checks.append({'id': ident, 'result': 'unavailable' if isinstance(error, (OSError, ImportError)) else 'failed',
                           'code': code or type(error).__name__})
            return None
    host = observe('host-identity', probe.host)
    inventory = observe('installed-components', probe.components,
                        lambda v: v['mode'] == 'installed' and bool(v['components']) and not v['unavailable'])
    if inventory and inventory.get('mode') == 'installed' and inventory.get('components'):
        observe('package-byte-integrity', lambda: probe.package_bytes(inventory))
        observe('debian-package-audit', probe.package_audit)
    else:
        checks.extend({'id': name, 'result': 'not-run', 'reason': 'An actual installed component inventory is required.'}
                      for name in ('package-byte-integrity', 'debian-package-audit'))
    observe('private-memory', probe.memory, lambda v: v.get('qualified') is True)
    observe('update-trust', probe.trust, lambda v: v.get('configured') is True)
    storage = None
    try:
        storage = probe.storage()
        info = storage.validate()
        evidence = {key: info.get(key) for key in ('fstype', 'external', 'writable', 'total_bytes', 'free_bytes')}
        evidence['volume_identity_sha256'] = hashlib.sha256(storage.volume_id.encode()).hexdigest()
        checks.append({'id': 'external-volume-identity', 'result': 'passed', 'evidence': evidence})
    except (OSError, ValueError, OfflineError) as error:
        checks.append({'id': 'external-volume-identity', 'result': 'unavailable', 'code': getattr(error, 'code', 'storage_unavailable')})
    if storage and inventory:
        observe('application-databases', lambda: probe.databases(storage, inventory),
                lambda rows: bool(rows) and all(row['result'] == 'passed' for row in rows))
    else:
        checks.append({'id': 'application-databases', 'result': 'not-run', 'reason': 'A verified data volume and application inventory are required.'})
    observe('desktop-service', probe.service)
    observe('local-interface', probe.interface)
    automated_ok = bool(checks) and all(row['result'] == 'passed' for row in checks)
    checks.extend({'id': ident, 'result': 'not-run', 'reason': reason, 'requires_independent_evidence': True}
                  for ident, reason in MANUAL_CASES)
    return {'schema_version': 1, 'product': 'OfflineWerk', 'version': __version__,
            'recorded_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'scope': 'read-only-installed-host-observation', 'host': host,
            'automated_checks_passed': automated_ok, 'checks': checks,
            'hardware_execution_verified': False, 'public_release_approved': False,
            'acceptance_complete': False, 'configuration_changes_applied': False,
            'credentials_or_personal_file_contents_included': False}


def write_new(path, report):
    path = Path(path).absolute()
    if path.parent != path.parent.resolve() or not path.parent.is_dir():
        raise ValueError('Output needs an existing real directory.')
    raw = (json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only OfflineWerk host observations; never a hardware/release approval')
    parser.add_argument('--config', type=Path)
    parser.add_argument('--port', type=int, default=8090)
    parser.add_argument('--output', type=Path, help='New JSON file; existing files are never overwritten')
    args = parser.parse_args(argv)
    try:
        report = collect_report(args.config, args.port)
        if args.output:
            write_new(args.output, report)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report['automated_checks_passed'] else 2
    except (OSError, ValueError) as error:
        print(json.dumps({'ok': False, 'code': 'report_failed', 'error_type': type(error).__name__}), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
