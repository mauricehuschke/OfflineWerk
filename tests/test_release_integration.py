"""Cross-component boundaries after the Debian package split.

Mount and host-memory evidence is synthetic. HTTP, ciphertext, subprocess
imports and filesystem operations use real disposable resources.
"""
from __future__ import annotations

import copy
import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from test_storage import VolumeFixture
from offlinewerk import components
from offlinewerk.cli import application_environment, open_interface
from offlinewerk.config import save_config
from offlinewerk.errors import OfflineError
from offlinewerk.manager import Manager
from offlinewerk.platform import registry
from offlinewerk.server import LocalServer
from offlinewerk.vault import CredentialVault, VAULT_PATH

ROOT = Path(__file__).resolve().parents[1]


class PrivateMemoryBoundaries(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.runtime = self.base / 'private-memory'
        self.runtime.mkdir(mode=0o700)
        self.vault = CredentialVault(self.storage, runtime_root=lambda: self.runtime)

    def blocked(self):
        return mock.patch('offlinewerk.memory_policy.require_private_memory',
                          side_effect=OfflineError('Synthetic persistent swap', 'memory_policy_unqualified'))

    def test_unqualified_create_and_unlock_do_not_retain_credentials(self):
        with self.blocked():
            self.assert_code('memory_policy_unqualified', self.vault.create, 'a test-only long passphrase')
        self.assertFalse(self.storage.safe_path(VAULT_PATH).exists())
        self.vault.create('a test-only long passphrase')
        self.vault.put('example', 'private credential')
        before = self.storage.safe_path(VAULT_PATH).read_bytes()
        self.vault.lock()
        with self.blocked():
            self.assert_code('memory_policy_unqualified', self.vault.unlock, 'a test-only long passphrase')
        self.assertFalse(self.vault.status()['unlocked'])
        self.assertEqual(self.storage.safe_path(VAULT_PATH).read_bytes(), before)

    def test_policy_loss_locks_an_existing_session_before_secret_access(self):
        self.vault.create('a test-only long passphrase')
        self.vault.put('example', 'private credential')
        with self.blocked():
            self.assert_code('memory_policy_unqualified', self.vault.get, 'example')
            with self.assertRaises(OfflineError) as error:
                with self.vault.secret_file('example'):
                    self.fail('A plaintext lease must not start')
            self.assertEqual(error.exception.code, 'memory_policy_unqualified')
        self.assertFalse(self.vault.status()['unlocked'])
        self.assertEqual(list(self.runtime.iterdir()), [])

    def test_browser_and_native_profiles_are_not_started_on_unqualified_host(self):
        before = set(self.storage.root.rglob('*'))
        with self.blocked(), mock.patch('offlinewerk.cli.subprocess.Popen') as spawn:
            self.assert_code('memory_policy_unqualified', open_interface)
            self.assert_code('memory_policy_unqualified', application_environment, self.storage, 'office')
            spawn.assert_not_called()
        self.assertEqual(set(self.storage.root.rglob('*')), before)

    def test_legacy_cloud_copy_cannot_start_on_unqualified_host(self):
        from offlinewerk.cloud import CloudManager
        runner = mock.Mock()
        manager = CloudManager(self.storage, runner=runner, executable='/usr/bin/rclone')
        with self.blocked():
            self.assert_code('memory_policy_unqualified', manager.run)
        runner.assert_not_called()



class PackageBaselineTests(unittest.TestCase):
    def test_source_checkouts_and_removed_package_receipts_are_not_dependencies(self):
        actual = {'core': {'id': 'core', 'type': 'core', 'version': '0.2.0', 'package': 'offlinewerk',
                           'package_installed': True, 'mode': 'installed'},
                  'media': {'id': 'media', 'type': 'application', 'version': '0.2.0',
                            'package': 'offlinewerk-app-media', 'package_installed': False, 'mode': 'source-checkout'}}
        host = {'installed': {'media': {'id': 'media', 'type': 'application', 'version': '0.3.0',
                                       'package': 'offlinewerk-app-media'}}}
        with mock.patch('offlinewerk.runtime_components.installed_versions', return_value=actual):
            installed = components.installed_components(host=host)
        self.assertEqual(set(installed), {'core'})
        with self.assertRaises(OfflineError) as error:
            components.historical_floor({'id': 'media', 'type': 'application', 'version': '0.2.0'}, host)
        self.assertEqual(error.exception.code, 'unsafe_rollback')

    def test_actual_version_wins_over_stale_receipt_and_content_is_retained(self):
        current = {'core': {'id': 'core', 'type': 'core', 'version': '0.2.2', 'package': 'offlinewerk',
                            'package_installed': True, 'mode': 'installed'}}
        local = {'installed': {'water-guide': {'id': 'water-guide', 'type': 'content', 'version': '1.0'}}}
        host = {'installed': {'core': {'id': 'core', 'type': 'core', 'version': '0.2.0', 'package': 'offlinewerk'}}}
        with mock.patch('offlinewerk.runtime_components.installed_versions', return_value=current):
            result = components.installed_components(local, host)
        self.assertEqual(result['core']['version'], '0.2.2')
        self.assertEqual(result['water-guide']['version'], '1.0')

    def test_content_cannot_shadow_a_real_executable_component(self):
        actual = {'media': {'id': 'media', 'type': 'application', 'version': '0.2.0',
                             'package': 'offlinewerk-app-media', 'package_installed': True}}
        with mock.patch('offlinewerk.runtime_components.installed_versions', return_value=actual):
            with self.assertRaises(OfflineError) as error:
                components.installed_components({'installed': {'media': {'id': 'media', 'type': 'content', 'version': '9'}}})
        self.assertEqual(error.exception.code, 'component_identity')


class RuntimeHTTPBoundaries(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.host = self.base / 'host.json'
        save_config(self.storage, self.host)
        self.manager = Manager(self.host, storage_factory=lambda: self.storage, volumes=lambda: [])
        self.server = LocalServer(0, self.manager, 'm9-test-only-token')
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, path, *, token=True, headers=None):
        client = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=5)
        supplied = {'X-Offlinewerk-Token': self.server.token} if token else {}
        supplied.update(headers or {})
        client.request('GET', path, headers=supplied)
        response = client.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        client.close()
        return result

    def test_fixed_source_wrappers_and_inventory_are_separate_from_data_disk(self):
        self.missing = True
        code, _, body = self.request('/api/frontend')
        self.assertEqual(code, 200)
        frontends = json.loads(body)['frontends']
        self.assertTrue(any(item['entrypoint'] == '/apps/media.js' for item in frontends))
        self.assertEqual(self.request('/api/frontend', token=False)[0], 403)
        self.assertEqual(self.request('/apps/media.js', token=False)[0], 200)
        self.assertNotEqual(self.request('/apps/../../etc/passwd', token=False)[0], 200)
        code, _, body = self.request('/api/components/runtime')
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)['mode'], 'source-checkout')

    def test_absent_application_has_explicit_unavailable_state(self):
        from offlinewerk.runtime_components import snapshot
        inventory = copy.deepcopy(snapshot())
        inventory['components'] = [item for item in inventory['components'] if item['id'] != 'media']
        inventory['unavailable'].append({'id': 'media', 'app_id': 'media', 'package': 'offlinewerk-app-media',
                                         'code': 'package_missing', 'reason': 'Synthetic missing package'})
        with mock.patch('offlinewerk.runtime_components.snapshot', return_value=inventory):
            code, _, body = self.request('/api/apps')
        self.assertEqual(code, 200)
        media = next(item for item in json.loads(body)['apps'] if item['id'] == 'media')
        self.assertFalse(media['implemented'])
        self.assertEqual(media['readiness'], 'not_installed')
        self.assertIsNone(media['component_version'])

    def test_host_policy_loss_clears_manager_vault_before_reporting_status(self):
        vault = self.manager.vault()
        vault.create('a test-only long passphrase')
        state = {'schema_version': 1, 'qualified': False, 'reasons': [{'code': 'persistent_swap', 'message': 'Synthetic test'}]}
        with mock.patch('offlinewerk.memory_policy.status', return_value=state):
            code, _, body = self.request('/api/status')
            self.assertEqual(code, 200)
            self.assertFalse(json.loads(body)['memory_policy']['qualified'])
            code, _, body = self.request('/api/vault/status')
            self.assertEqual(code, 200)
            self.assertFalse(json.loads(body)['unlocked'])
        self.assertFalse(vault.status()['unlocked'])

    def test_packaged_help_is_html_only_and_respects_host_boundary(self):
        guide = self.base / 'guides'
        guide.mkdir()
        (guide / 'INSTALL.html').write_text('<!doctype html><title>Offline guide</title>Local instructions')
        (guide / 'secret.json').write_text('must not be served')
        (guide / 'symlink.html').symlink_to(guide / 'INSTALL.html')
        with mock.patch('offlinewerk.server.GUIDES', guide):
            code, headers, body = self.request('/guide/INSTALL.html', token=False)
            self.assertEqual(code, 200)
            self.assertIn(b'Local instructions', body)
            self.assertIn("default-src 'none'", headers['Content-Security-Policy'])
            self.assertEqual(self.request('/guide/INSTALL.html', token=False, headers={'Origin': 'https://foreign.invalid'})[0], 403)
            self.assertEqual(self.request('/guide/secret.json')[0], 404)
            self.assertEqual(self.request('/guide/symlink.html')[0], 404)
            pages = json.loads(self.request('/api/help/index')[2])['pages']
            self.assertEqual([page['file'] for page in pages], ['INSTALL.html'])


class CoreWithoutOptionalPackages(unittest.TestCase):
    def test_real_subprocess_import_and_loopback_status_without_app_modules(self):
        profile = json.loads((ROOT / 'profiles/component-packages.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            package = target / 'offlinewerk'
            shutil.copytree(ROOT / 'src/offlinewerk', package, ignore=shutil.ignore_patterns('__pycache__'))
            for item in profile['components']:
                if item['id'] == 'core':
                    continue
                for pattern in item.get('files', []):
                    if not pattern.startswith('src/offlinewerk/'):
                        continue
                    for source in ROOT.glob(pattern):
                        relative = source.relative_to(ROOT / 'src/offlinewerk')
                        path = package / relative
                        if path.is_file():
                            path.unlink()
            script = '''import http.client,json,threading
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer
from offlinewerk.errors import OfflineError
def absent(): raise OfflineError('No registered volume','not_configured')
manager=Manager(storage_factory=absent,volumes=lambda:[])
server=LocalServer(0,manager,'isolated-core-token')
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
 for path in ['/', '/api/status','/api/platform/status','/api/frontend','/api/components/runtime']:
  client=http.client.HTTPConnection('127.0.0.1',server.server_address[1],timeout=10)
  client.request('GET',path,headers={'X-Offlinewerk-Token':server.token});reply=client.getresponse();body=reply.read()
  assert reply.status==200,(path,reply.status,body)
  if path=='/': assert b'offlinewerk-app-dashboard' in body
  if path=='/api/frontend': assert json.loads(body)['frontends']==[]
  client.close()
finally:
 server.shutdown();server.server_close();thread.join()
print('core-only loopback startup passed')
'''
            # A fresh interpreter cannot use engines already imported by this
            # test runner, and this location cannot qualify as a source checkout.
            env = {**os.environ, 'PYTHONPATH': str(target)}
            result = subprocess.run([sys.executable, '-c', script], cwd=target, env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn('core-only loopback startup passed', result.stdout)
