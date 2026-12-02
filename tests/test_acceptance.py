"""Read-only actual SQLite/HTTP evidence and honest acceptance boundaries."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

from offlinewerk import acceptance, __version__
from offlinewerk.errors import OfflineError
from offlinewerk.platform import AppPlatform, AppState
from test_storage import VolumeFixture
from offlinewerk.config import save_config
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer


class Probe:
    def __init__(self, storage):
        self.store = storage
    def host(self): return {'architecture': 'amd64', 'os': {'ID': 'debian', 'VERSION_ID': '13'}, 'scope': 'explicit-test-fixture'}
    def components(self): return {'mode': 'installed', 'components': [{'id': 'media', 'app_id': 'media', 'type': 'application', 'version': '0.2.0'}], 'unavailable': []}
    def package_bytes(self, _): return {'files_checked': 1, 'fixture': True}
    def package_audit(self): return {'audit_exit_code': 0, 'fixture': True}
    def memory(self): return {'qualified': True, 'fixture': True}
    def trust(self): return {'configured': True, 'fixture': True}
    def storage(self): return self.store
    def databases(self, storage, inventory): return [{'result': 'passed', **acceptance.database_observation(storage, 'media')}]
    def service(self): return {'manager': 'active', 'fixture': True}
    def interface(self): return {'running_version': __version__, 'fixture': True}


class ReadOnlyAcceptance(VolumeFixture):
    def setUp(self):
        super().setUp()
        # Model only the external-volume free-space boundary; real temporary
        # SQLite/bytes below are inspected without any data writes by the probe.
        patcher = mock.patch('offlinewerk.storage.shutil.disk_usage', return_value=SimpleNamespace(
            total=200 * 1024**3, free=100 * 1024**3, used=100 * 1024**3))
        patcher.start(); self.addCleanup(patcher.stop)
        AppPlatform(self.storage).migrate()
        AppState(self.storage, 'media').put_record('notes', 'preserve-me', {'text': 'PRIVATE-CONTENT-MUST-NOT-BE-EXPORTED'})
        self.probe = Probe(self.storage)

    def snapshot(self):
        return {str(p.relative_to(self.storage.root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.storage.root.rglob('*') if p.is_file()}

    def test_real_databases_remain_byte_identical_and_no_private_contents_exported(self):
        before = self.snapshot()
        report = acceptance.collect_report(probe=self.probe)
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(report['automated_checks_passed'])
        self.assertFalse(report['acceptance_complete'])
        self.assertFalse(report['hardware_execution_verified'])
        self.assertFalse(report['public_release_approved'])
        self.assertNotIn('PRIVATE-CONTENT', json.dumps(report))
        manual = [c for c in report['checks'] if c.get('requires_independent_evidence')]
        self.assertEqual(len(manual), len(acceptance.MANUAL_CASES))
        self.assertTrue(all(c['result'] == 'not-run' for c in manual))

    def test_source_checkout_and_missing_storage_cannot_satisfy_installed_acceptance(self):
        self.probe.components = lambda: {'mode': 'source-checkout', 'components': [], 'unavailable': []}
        self.probe.storage = mock.Mock(side_effect=OfflineError('private-volume-path', 'volume_missing'))
        report = acceptance.collect_report(probe=self.probe)
        results = {c['id']: c for c in report['checks']}
        self.assertFalse(report['automated_checks_passed'])
        self.assertEqual(results['installed-components']['result'], 'failed')
        self.assertEqual(results['package-byte-integrity']['result'], 'not-run')
        self.assertEqual(results['external-volume-identity']['code'], 'volume_missing')
        self.assertNotIn('private-volume-path', json.dumps(report))

    def test_failed_memory_trust_and_command_do_not_disappear_or_promote_report(self):
        self.probe.memory = lambda: {'qualified': False}
        self.probe.trust = lambda: {'configured': False}
        self.probe.service = mock.Mock(side_effect=subprocess.TimeoutExpired(['sensitive-argument'], 1))
        report = acceptance.collect_report(probe=self.probe)
        results = {c['id']: c['result'] for c in report['checks']}
        self.assertEqual(results['private-memory'], 'failed')
        self.assertEqual(results['update-trust'], 'failed')
        self.assertEqual(results['desktop-service'], 'failed')
        self.assertNotIn('sensitive-argument', json.dumps(report))
        self.assertFalse(report['automated_checks_passed'])

    def test_active_journals_are_not_ignored_by_immutable_database_read(self):
        path = self.storage.safe_path('apps/media/state/state.sqlite')
        wal = path.with_name(path.name + '-wal')
        wal.write_bytes(b'active journal')
        with self.assertRaisesRegex(ValueError, 'database_busy'):
            acceptance.database_observation(self.storage, 'media')
        self.assertEqual(wal.read_bytes(), b'active journal')

    def test_wrong_owner_corruption_and_symlink_are_reported_without_repair(self):
        path = self.storage.safe_path('apps/media/state/state.sqlite')
        before = path.read_bytes()
        path.write_bytes(b'not a database')
        row = acceptance.LinuxAcceptanceProbe().databases(self.storage, self.probe.components())[0]
        self.assertEqual(row['result'], 'failed')
        self.assertEqual(path.read_bytes(), b'not a database')
        path.write_bytes(before)
        other = self.storage.safe_path('apps/files/state/state.sqlite')
        path.unlink(); path.symlink_to(other)
        with self.assertRaises(OfflineError): acceptance.database_observation(self.storage, 'media')

    def test_report_output_is_private_new_only_and_refuses_symlink_parent(self):
        report = acceptance.collect_report(probe=self.probe)
        path = self.base / 'report.json'
        acceptance.write_new(path, report)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError): acceptance.write_new(path, report)
        linked = self.base / 'linked'; linked.symlink_to(self.base)
        with self.assertRaises(ValueError): acceptance.write_new(linked / 'other.json', report)
        self.assertFalse((self.base / 'other.json').exists())

    def test_package_file_hashes_and_conffile_exclusion(self):
        probe = acceptance.LinuxAcceptanceProbe()
        manifest = {'files': [{'path': '/usr/share/fixture', 'bytes': 3, 'sha256': hashlib.sha256(b'yes').hexdigest()},
                              {'path': '/etc/offlinewerk/components-trust.json', 'bytes': 1, 'sha256': 'wrong'}]}
        with mock.patch.object(acceptance, '_json', return_value=manifest), mock.patch.object(acceptance, '_read', return_value=b'yes') as read:
            result = probe.package_bytes(self.probe.components())
            self.assertEqual(result['files_checked'], 1)
            self.assertEqual(read.call_count, 1)
        with mock.patch.object(acceptance, '_json', return_value=manifest), mock.patch.object(acceptance, '_read', return_value=b'bad'):
            with self.assertRaisesRegex(ValueError, 'package_file_changed'): probe.package_bytes(self.probe.components())

    def test_cli_writes_blocked_report_with_distinct_exit_status(self):
        report = acceptance.collect_report(probe=self.probe)
        report['automated_checks_passed'] = False
        path = self.base/'cli.json'
        with mock.patch.object(acceptance, 'collect_report', return_value=report), mock.patch('builtins.print'):
            self.assertEqual(acceptance.main(['--output', str(path)]), 2)
        self.assertFalse(json.loads(path.read_text())['acceptance_complete'])

    def test_exported_memory_observation_omits_personal_swap_paths(self):
        value = {'schema_version': 1, 'qualified': False,
                 'scope': 'current-process-and-running-host',
                 'active_swap': ['/home/private-person/private-directory/swapfile', '/dev/zram0'],
                 'reasons': [{'code': 'persistent_swap', 'message': 'A future diagnostic with a private path'}]}
        with mock.patch('offlinewerk.memory_policy.status', return_value=value):
            observed = acceptance.LinuxAcceptanceProbe().memory()
        self.assertEqual(observed['active_swap_count'], 2)
        self.assertEqual(observed['reason_codes'], ['persistent_swap'])
        self.assertFalse(observed['qualified'])
        self.assertNotIn('private', json.dumps(observed))
        self.assertEqual(value['active_swap'][0], '/home/private-person/private-directory/swapfile')


class LocalHTTPAcceptance(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.host = self.base/'host.json'
        save_config(self.storage, self.host)
        self.manager = Manager(self.host, storage_factory=lambda: self.storage, volumes=lambda: [])
        self.server = LocalServer(0, self.manager, 'acceptance-fixture-token-not-a-credential')
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=3)

    def test_actual_loopback_status_and_no_token_or_private_paths_in_report(self):
        directory = self.base/'private-runtime'
        directory.mkdir(mode=0o700)
        child = directory/'offlinewerk'; child.mkdir(mode=0o700)
        path = child/'ui-token'; path.write_text(self.server.token); path.chmod(0o600)
        probe = acceptance.LinuxAcceptanceProbe(port=self.port)
        with mock.patch.dict(os.environ, {'XDG_RUNTIME_DIR': str(directory), 'HTTP_PROXY': 'http://127.0.0.1:1'}):
            result = probe.interface()
        self.assertEqual(result['/api/status'], 200)
        self.assertNotIn(self.server.token, json.dumps(result))
        self.assertNotIn(str(self.storage.mount_path), json.dumps(result))

    def test_unsafe_runtime_and_wrong_token_do_not_create_or_change_files(self):
        directory = self.base/'public-runtime'; directory.mkdir(mode=0o755)
        probe = acceptance.LinuxAcceptanceProbe(port=self.port)
        with mock.patch.dict(os.environ, {'XDG_RUNTIME_DIR': str(directory)}):
            with self.assertRaisesRegex(ValueError, 'private_runtime_required'): probe.interface()
        self.assertEqual(list(directory.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
