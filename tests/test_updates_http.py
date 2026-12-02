"""Exercise real signed content through authenticated asynchronous HTTP routes."""
import http.client
import json
import threading
import time
import unittest
from unittest import mock

import test_components
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer


class UpdatesHTTPTests(unittest.TestCase):
    def test_signed_inspection_apply_tamper_and_authentication(self):
        fixture = test_components.ComponentsTests('runTest')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        manager = Manager(storage_factory=lambda:fixture.store)
        server = LocalServer(0, manager, 'component-api-test-token')
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def close():
            server.shutdown(); server.server_close(); thread.join(3)
        self.addCleanup(close)
        def request(path, body=None, token=True):
            connection = http.client.HTTPConnection('127.0.0.1', server.server_address[1], timeout=5)
            headers = {'X-Offlinewerk-Token':server.token} if token else {}
            if body is not None: headers['Content-Type']='application/json'
            connection.request('POST' if body is not None else 'GET',path,json.dumps(body) if body is not None else None,headers)
            response=connection.getresponse(); result=json.loads(response.read()); connection.close()
            return response.status,result
        def wait():
            for _ in range(100):
                with manager._guard: job=dict(manager._job)
                if not job['running']: return job
                time.sleep(.02)
            self.fail('Component operation did not finish')
        with mock.patch('offlinewerk.updates_http.ComponentUpdater',return_value=fixture.updater):
            self.assertEqual(request('/api/components/status',token=False)[0],403)
            self.assertEqual(request('/api/components/status')[1]['trust'],'configured')
            self.assertEqual(request('/api/components/inspect',{'bundle':str(fixture.bundle),'command':'id'})[0],400)
            self.assertEqual(request('/api/components/inspect',{'bundle':str(fixture.bundle)})[0],202)
            self.assertTrue(wait()['result']['ok'])
            self.assertEqual(fixture.updater.status()['installed'],[])
            self.assertEqual(request('/api/components/apply',{'bundle':str(fixture.bundle)})[0],202)
            self.assertIsNone(wait()['error'])
            self.assertEqual(request('/api/components/status')[1]['installed'][0]['id'],'preparedness')
            (fixture.bundle/'pack.zip').write_bytes(b'tampered payload')
            self.assertEqual(request('/api/components/apply',{'bundle':str(fixture.bundle)})[0],202)
            self.assertEqual(wait()['error_code'],'artifact_integrity')
            self.assertEqual(fixture.updater.active_content('preparedness')['version'],'1.0')
