"""Exercise platform state through the real authenticated loopback API."""
import http.client
import json
import threading
from types import SimpleNamespace
from unittest import mock

from test_storage import VolumeFixture
from offlinewerk.config import save_config
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer


class PlatformHTTPTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        space = mock.patch("offlinewerk.storage.shutil.disk_usage", return_value=SimpleNamespace(
            total=200*1024**3, free=100*1024**3, used=100*1024**3))
        space.start()
        self.addCleanup(space.stop)
        self.host = self.base / "host.json"
        save_config(self.storage, self.host)
        self.server = LocalServer(0, Manager(self.host, storage_factory=lambda: self.storage), "platform-test-session")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(3)

    def request(self, path, body=None, token=True):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        headers = {"X-Offlinewerk-Token": self.server.token} if token else {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection.request("POST" if body is not None else "GET", path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, json.loads(data) if data.startswith(b"{") else data

    def test_explicit_migration_records_search_and_conflict(self):
        self.assertEqual(self.request("/api/apps?lang=de")[0], 200)
        self.assertFalse(self.storage.safe_path("layout.json").exists())
        self.assertEqual(self.request("/api/platform/migrate", {})[0], 200)
        self.assertTrue(self.request("/api/platform/status")[1]["ready"])
        route = "/api/apps/knowledge/records"
        body = {"kind": "note", "id": "water", "data": {"title": "Water checklist", "text": "Stored locally"}, "expected_revision": 0}
        self.assertEqual(self.request(route, body)[0], 200)
        self.assertNotEqual(self.request(route, body)[0], 200)
        record = self.request(route+"?kind=note")[1]["records"][0]
        self.assertEqual(record["data"]["title"], "Water checklist")
        hits = self.request("/api/search?q=water&lang=en")[1]["results"]
        self.assertTrue(any(hit["app_id"] == "knowledge" for hit in hits))
        self.assertEqual(self.request(route+"/delete", {"kind":"note","id":"water","expected_revision":record["revision"]})[0], 200)
        self.assertEqual(self.request(route)[1]["records"], [])

    def test_missing_disk_keeps_shell_but_blocks_state_and_migration(self):
        self.missing = True
        self.assertEqual(self.request("/dashboard", token=False)[0], 200)
        self.assertEqual(self.request("/api/apps")[0], 200)
        self.assertFalse(self.request("/api/platform/status")[1]["ready"])
        self.assertNotEqual(self.request("/api/platform/migrate", {})[0], 200)
        self.assertNotEqual(self.request("/api/apps/knowledge/records")[0], 200)
        self.assertFalse(self.storage.safe_path("layout.json").exists())

    def test_platform_operations_require_auth_and_reject_unknown_parameters(self):
        self.assertEqual(self.request("/api/platform/migrate", {}, token=False)[0], 403)
        self.assertEqual(self.request("/api/apps", token=False)[0], 403)
        self.assertEqual(self.request("/api/platform/migrate", {"force": True})[0], 400)
        self.assertEqual(self.request("/api/apps?lang=unsupported")[0], 400)
