"""Storage API acceptance with real vault and simulated destructive adapter."""
import json
import time
from pathlib import Path
from unittest import mock

import test_platform_http
import test_provisioning
from offlinewerk.cli import open_interface
from offlinewerk.errors import OfflineError


class StorageHTTPTests(test_platform_http.PlatformHTTPTests):
    # Inherit the real HTTP fixture; its platform checks also cover the enlarged shell.
    def wait_job(self):
        for _ in range(100):
            value = self.request('/api/status')[1]['job']
            if not value['running']:
                return value
            time.sleep(.02)
        self.fail('Background operation did not finish')

    def test_device_confirmation_and_cancel_over_authenticated_api(self):
        fake = test_provisioning.PreparationTests('runTest')
        fake.setUp()
        self.addCleanup(fake.doCleanups)
        self.server.manager._provisioner = fake.provisioner
        self.assertEqual(self.request('/api/storage/devices', token=False)[0], 403)
        self.assertEqual(self.request('/api/storage/plan', {'device':'/dev/sda'})[0], 400)
        plan = self.request('/api/storage/plan', {'device':'/dev/sdb'})[1]
        self.assertEqual(self.request('/api/storage/prepare', {'plan_id':plan['plan_id'], 'confirmation':'yes'})[0], 202)
        self.assertEqual(self.wait_job()['error_code'], 'confirmation_required')
        self.assertEqual(fake.operations, [])
        self.assertEqual(self.request('/api/storage/cancel', {'plan_id':plan['plan_id']})[0], 200)
        self.assertEqual(fake.operations, [])
        plan = self.request('/api/storage/plan', {'device':'/dev/sdb'})[1]
        self.assertEqual(self.request('/api/storage/prepare', {'plan_id':plan['plan_id'], 'confirmation':plan['confirmation']})[0], 202)
        job = self.wait_job()
        self.assertIsNone(job['error'])
        self.assertTrue(job['result']['requires_host_binding'])
        self.assertEqual(fake.operations, [('format','/dev/sdb')])

    def test_vault_secret_is_never_returned_and_locks_on_disk_loss(self):
        password = 'a sufficiently long private passphrase'
        code, result = self.request('/api/vault/create', {'passphrase':password})
        self.assertEqual(code, 200)
        self.assertNotIn(password, json.dumps(result))
        self.server.manager.vault().put('private-example', 'secret-value')
        self.assertNotIn('secret-value', json.dumps(self.request('/api/vault/status')[1]))
        self.assertEqual(self.request('/api/vault/create', {'passphrase':password, 'command':'id'})[0], 400)
        self.assertEqual(self.request('/api/vault/lock', {})[0], 200)
        self.assertFalse(self.request('/api/vault/status')[1]['unlocked'])
        self.assertEqual(self.request('/api/vault/unlock', {'passphrase':password})[0], 200)
        self.missing = True
        self.assertNotEqual(self.request('/api/vault/status')[0], 200)
        self.assertIsNone(self.server.manager._vault)

    def test_dashboard_browser_uses_disposable_private_runtime_not_hdd(self):
        runtime = self.base/'ram-fixture'
        runtime.mkdir(mode=0o700)
        seen = []
        def launch(command, storage=None, env=None):
            profile = Path(command[command.index('--profile')+1])
            seen.append(profile)
            self.assertIsNone(storage)
            self.assertEqual(profile.parent, runtime)
            self.assertIn(str(profile/'downloads'), (profile/'user.js').read_text())
            self.assertTrue(all(Path(env[name]).is_relative_to(profile) for name in ('TMPDIR','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME')))
            return 0
        with mock.patch('offlinewerk.cli.shutil.which', return_value='/usr/bin/firefox-esr'), mock.patch('offlinewerk.cli._read_ui_token', return_value='test-token'), mock.patch('offlinewerk.vault._runtime_root', return_value=runtime), mock.patch('offlinewerk.cli.run_managed', side_effect=launch):
            self.assertEqual(open_interface(), 0)
        self.assertFalse(seen[0].exists())
        with mock.patch('offlinewerk.cli.shutil.which', return_value='/usr/bin/firefox-esr'), mock.patch('offlinewerk.cli._read_ui_token', return_value='test-token'), mock.patch('offlinewerk.vault._runtime_root', side_effect=OfflineError('No private RAM', 'runtime_unavailable')), mock.patch('offlinewerk.cli.run_managed') as launch:
            with self.assertRaises(OfflineError):
                open_interface()
            launch.assert_not_called()
