"""Exercise the shared manager, authenticated scheduler CLI and connection API."""
import time
from unittest import mock

import test_platform_http
from offlinewerk.cli import reconcile_connections


class ConnectionIntegrationTests(test_platform_http.PlatformHTTPTests):
    def test_api_configuration_and_locked_job_never_return_credentials(self):
        self.request('/api/platform/migrate', {})
        self.assertEqual(self.request('/api/connection-providers',token=False)[0],403)
        providers=self.request('/api/connection-providers?lang=de')[1]['providers']
        self.assertIn('drive',[provider['id'] for provider in providers])
        record={'id':'test-drive','label':'Test Drive','provider':'drive','remote':'selected:Documents',
                'enabled':False,'on_login':False,'interval_hours':24,'bandwidth_mib':1,'expected_revision':0}
        self.assertEqual(self.request('/api/connections',record)[0],200)
        self.assertEqual(self.request('/api/connections')[1]['connections'][0]['label'],'Test Drive')
        with mock.patch.object(self.server.manager, 'schedule_connection_check'):
            self.assertEqual(self.request('/api/vault/create', {'passphrase':'a long local test passphrase'})[0],200)
        config='[selected]\ntype=drive\nscope=drive.readonly\ntoken={"access_token":"private-token-for-test"}\n'
        code, result=self.request('/api/connections/test-drive/import-config',{'config':config})
        self.assertEqual(code,200)
        self.assertNotIn('private-token-for-test',str(result))
        self.assertNotIn('private-token-for-test',str(self.request('/api/connections')[1]))
        self.assertNotIn(b'private-token-for-test',self.storage.safe_path('security/vault/credentials.json').read_bytes())
        self.request('/api/vault/lock',{})
        self.assertEqual(self.request('/api/connections/test-drive/run',{})[0],202)
        for _ in range(100):
            jobs=self.request('/api/cloud-jobs')[1]['jobs']
            if jobs and jobs[0]['state']=='blocked-auth':break
            time.sleep(.02)
        self.assertEqual(jobs[0]['state'],'blocked-auth')
        # A session cookie for media must never authorize the scheduler API.
        self.assertEqual(self.request('/api/cloud-reconcile',{},token=False)[0],403)
        self.assertEqual(self.request('/api/cloud-reconcile',{'on_login':'yes'})[0],400)

    def test_authenticated_scheduler_cli_uses_existing_manager(self):
        manager=self.server.manager
        with mock.patch('offlinewerk.cli._read_ui_token',return_value=self.server.token), mock.patch.object(manager,'reconcile_connections',return_value={'ok':True,'queued':[],'vault_unlocked':False}) as reconcile:
            self.assertTrue(reconcile_connections(self.server.server_address[1])['ok'])
            reconcile.assert_called_once_with(False)

    def test_startup_defers_busy_and_unlock_drains_already_queued_work(self):
        manager=self.server.manager
        fake=mock.Mock()
        fake.reconcile.return_value={'ok':True,'queued':[],'vault_unlocked':True}
        fake.jobs.list.return_value=[{'state':'queued'}]
        fake.run_pending.return_value={'ok':True,'jobs':[]}
        with mock.patch('offlinewerk.connectors.ConnectorManager',return_value=fake), mock.patch.object(manager,'vault',return_value=object()):
            manager._job['running']=True
            self.assertEqual(manager.reconcile_connections(True)['deferred'],'busy')
            fake.reconcile.assert_not_called()
            manager._job['running']=False
            result=manager.reconcile_connections()
            self.assertIn('worker',result)
            for _ in range(100):
                if not manager._job['running']:break
                time.sleep(.01)
            fake.reconcile.assert_called_once_with(on_login=True)
            fake.run_pending.assert_called_once_with(10)
            self.assertFalse(manager._cloud_login_pending)

    def test_disk_unavailable_is_waiting_without_internal_fallback(self):
        self.missing=True
        result=self.server.manager.reconcile_connections(True)
        self.assertEqual(result['waiting'],'volume_missing')
        self.assertTrue(self.server.manager._cloud_login_pending)
