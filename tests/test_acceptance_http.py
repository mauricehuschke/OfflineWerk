"""Local report endpoint keeps authentication, read-only scope and honest results."""
import copy
import http.client
import json
import threading
from unittest import mock

from offlinewerk import acceptance
from offlinewerk.config import save_config
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer
from test_storage import VolumeFixture


class AcceptanceHTTP(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.host = self.base / 'host.json'
        save_config(self.storage, self.host)
        self.manager = Manager(self.host, storage_factory=lambda: self.storage, volumes=lambda: [])
        self.server = LocalServer(0, self.manager, 'local-report-fixture-token')
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, path='/api/acceptance/report', token=True, headers=None, method='GET'):
        selected = {'X-Offlinewerk-Token': self.server.token} if token else {}
        selected.update(headers or {})
        if method == 'POST':
            selected['Content-Type'] = 'application/json'
        client = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=10)
        try:
            client.request(method, path, body='{}' if method == 'POST' else None, headers=selected)
            response = client.getresponse()
            return response.status, json.loads(response.read())
        finally:
            client.close()

    def test_authentication_origin_and_no_arbitrary_probe_options(self):
        with mock.patch.object(acceptance, 'collect_report') as probe:
            self.assertEqual(self.request(token=False)[0], 403)
            for headers in ({'Origin': 'https://outside.invalid'}, {'Host': 'outside.invalid'}, {'Sec-Fetch-Site': 'cross-site'}):
                self.assertEqual(self.request(headers=headers)[0], 403)
            self.assertEqual(self.request('/api/acceptance/report?config=/private/path')[0], 400)
            self.assertEqual(self.request(method='POST')[0], 404)
            probe.assert_not_called()

    def test_report_uses_actual_bound_port_and_does_not_promote_or_change_it(self):
        observed = {'scope': 'explicit-response-fixture', 'automated_checks_passed': False,
                    'checks': [{'id': 'installed-components', 'result': 'failed'}],
                    'acceptance_complete': False, 'hardware_execution_verified': False,
                    'public_release_approved': False}
        before = self.host.read_bytes()
        expected = copy.deepcopy(observed)
        with mock.patch.object(acceptance, 'collect_report', return_value=observed) as probe:
            code, result = self.request()
            self.assertEqual(code, 200)
            self.assertEqual(result, expected)
            probe.assert_called_once_with(self.host, self.server.server_address[1])
        self.assertEqual(observed, expected)
        self.assertEqual(self.host.read_bytes(), before)
        self.assertFalse(self.manager._job['running'])

    def test_active_operation_prevents_a_conflicting_observation(self):
        self.manager._job['running'] = True
        with mock.patch.object(acceptance, 'collect_report') as probe:
            code, result = self.request()
            self.assertEqual(code, 409)
            self.assertEqual(result['code'], 'busy')
            probe.assert_not_called()
