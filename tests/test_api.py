"""Exercise the real loopback server and real on-disk application state."""
import base64
import hashlib
import http.client
import json
import sqlite3
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

from test_storage import VolumeFixture
from offlinewerk.config import save_config
from offlinewerk.content import ContentManager
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer
from offlinewerk.cli import active_zim_paths, application_environment, main

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6yXIAAAAASUVORK5CYII=")


class HTTPIntegration(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.host = self.base / "host/host.json"
        save_config(self.storage, self.host)
        self.manager = Manager(self.host, storage_factory=lambda: self.storage, volumes=lambda: [])
        self.server = LocalServer(0, self.manager, "known-local-test-token")
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, path, *, token=True, body=None, headers=None, raw=None):
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        supplied = {"X-Offlinewerk-Token": self.server.token} if token else {}
        if body is not None or raw is not None:
            supplied["Content-Type"] = "application/json"
        supplied.update(headers or {})
        payload = raw if raw is not None else json.dumps(body) if body is not None else None
        client.request("POST" if payload is not None else "GET", path, body=payload, headers=supplied)
        response = client.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        client.close()
        return result

    def test_static_and_status_no_secrets_in_public_page(self):
        code, headers, body = self.request("/", token=False)
        self.assertEqual(code, 200)
        self.assertNotIn(self.server.token.encode(), body)
        self.assertIn("script-src 'self'", headers["Content-Security-Policy"])
        code, _, body = self.request("/api/status")
        self.assertEqual(code, 200)
        status = json.loads(body)
        self.assertTrue(status["configured"])
        self.assertTrue(status["storage"]["available"])

    def test_auth_origin_and_host_are_enforced_independently(self):
        self.assertEqual(self.request("/api/status", token=False)[0], 403)
        self.assertEqual(self.request("/api/status", headers={"X-Offlinewerk-Token": "wrong"})[0], 403)
        for headers in ({"Host": "evil.example:8090"}, {"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request("/api/status", headers=headers)[0], 403)

    def test_json_request_limits_and_object_schema(self):
        for raw in ("[1,2]", "broken", "x" * (64 * 1024 + 1)):
            self.assertEqual(self.request("/api/setup", raw=raw)[0], 400)
        self.assertEqual(self.request("/api/setup", body={}, headers={"Content-Type": "text/plain"})[0], 400)
        self.assertEqual(self.request("/api/setup", body={"unknown": True})[0], 400)

    def test_setup_tools_require_auth_and_reject_command_arguments(self):
        with mock.patch("offlinewerk.manager.subprocess.Popen") as spawn:
            for path in ("/api/setup/open-disks", "/api/cloud/configure"):
                self.assertEqual(self.request(path, token=False, body={})[0], 403)
                self.assertEqual(self.request(path, body={"command": "anything"})[0], 400)
            spawn.assert_not_called()

    def test_disk_setup_opens_without_bound_storage_but_cloud_requires_it(self):
        self.missing = True
        with mock.patch.dict("os.environ", {"DISPLAY": ":test"}), \
             mock.patch("offlinewerk.manager.shutil.which", side_effect=lambda name: "/usr/bin/" + name), \
             mock.patch("offlinewerk.manager.subprocess.Popen") as spawn:
            self.assertEqual(self.request("/api/setup/open-disks", body={})[0], 202)
            self.assertEqual(spawn.call_args.args[0], ["/usr/bin/gnome-disks"])
            self.assertEqual(self.request("/api/cloud/configure", body={})[0], 400)
            self.assertEqual(spawn.call_count, 1)

    def test_cloud_setup_uses_fixed_terminal_command_and_registered_config(self):
        with mock.patch.dict("os.environ", {"DISPLAY": ":test"}), \
             mock.patch("offlinewerk.manager.shutil.which", side_effect=lambda name: "/usr/bin/" + name), \
             mock.patch("offlinewerk.manager.subprocess.Popen") as spawn:
            self.assertEqual(self.request("/api/cloud/configure", body={})[0], 202)
            command = spawn.call_args.args[0]
            self.assertEqual(command[:3], ["/usr/bin/xfce4-terminal", "--disable-server", "--execute"])
            self.assertEqual(command[-3:], ["--config", str(self.host), "rclone-config"])

    def test_only_public_regular_files_are_downloadable(self):
        target = self.storage.safe_path("work/notes.txt")
        target.write_text("offline notes")
        secret = self.storage.safe_path("config/rclone.conf")
        secret.write_text("not exposed")
        self.assertEqual(self.request("/files/work/notes.txt")[2], b"offline notes")
        for path in ("/files/config/rclone.conf", "/files/state/content.json", "/files/recovery/host-binding.json"):
            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 403)
        self.assertEqual(self.request("/files/work/%2e%2e/config/rclone.conf")[0], 400)
        self.storage.safe_path("work/link.txt").symlink_to(secret)
        self.assertEqual(self.request("/files/work/link.txt")[0], 400)
        listing = json.loads(self.request("/api/files?path=work")[2])
        self.assertEqual([x["name"] for x in listing["entries"]], ["notes.txt"])

    def test_missing_volume_blocks_files_and_mutation(self):
        self.missing = True
        status = json.loads(self.request("/api/status")[2])
        self.assertFalse(status["storage"]["available"])
        self.assertEqual(self.request("/api/update", body={})[0], 400)
        self.assertEqual(self.request("/api/files")[0], 400)

    def test_corrupt_last_job_does_not_crash_server_or_stick_running(self):
        self.storage.safe_path("state/last-job.json").write_text("[]")
        self.assertEqual(self.request("/api/status")[0], 200)
        with mock.patch("offlinewerk.manager.ContentManager.update", return_value={"ok": True, "results": []}):
            self.manager._job["running"] = True
            self.manager._run_job(self.storage, "content", [])
        self.assertFalse(self.manager._job["running"])
        self.assertIsNotNone(self.manager._job["error"])

    def test_health_never_claims_target_hardware_acceptance(self):
        health = json.loads(self.request("/api/health")[2])
        self.assertFalse(health["ready"])
        self.assertTrue(any(x["id"] == "offline_acceptance" and not x["ok"] for x in health["checks"]))

    def test_world_status_never_claims_an_unpopulated_archive_ready(self):
        code, _, body = self.request("/api/world")
        self.assertEqual(code, 200)
        status = json.loads(body)
        self.assertFalse(status["ready"])
        self.assertIsNone(status["active_path"])
        self.assertEqual(self.request("/api/navigation/open", body={})[0], 400)
        self.assertEqual(self.request("/api/world/plan", token=False, body={})[0], 403)

    def test_world_plan_runs_as_authenticated_background_job(self):
        from offlinewerk.worldmaps import WorldMapManager
        import time
        with mock.patch.object(WorldMapManager, "plan", return_value={"ok": True, "file_count": 1161}):
            code, _, body = self.request("/api/world/plan", body={})
            self.assertEqual(code, 202)
            self.assertTrue(json.loads(body)["accepted"])
            deadline = time.monotonic() + 2
            while self.manager._job["running"] and time.monotonic() < deadline:
                time.sleep(0.01)
        self.assertEqual(self.manager._job["kind"], "world-plan")
        self.assertFalse(self.manager._job["running"])
        self.assertEqual(self.manager._job["result"]["file_count"], 1161)

    def test_real_mbtiles_import_metadata_and_xyz_to_tms_tile(self):
        path = self.storage.safe_path("work/map.mbtiles")
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
            db.execute("CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB)")
            db.executemany("INSERT INTO metadata VALUES (?,?)", [("name", "Test map"), ("format", "png"),
                              ("bounds", "-180,-85,180,85"), ("attribution", "<script>untrusted</script>")])
            db.execute("INSERT INTO tiles VALUES (1,0,1,?)", (PNG,))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with mock.patch("offlinewerk.storage.shutil.disk_usage", return_value=SimpleNamespace(free=100 * 1024**3)):
            ContentManager(self.storage).import_local(path, "local-map", "Local map", digest)
        maps = json.loads(self.request("/api/maps")[2])["maps"]
        self.assertEqual(maps, [{"id": "local-map", "title": "Local map"}])
        meta = json.loads(self.request("/api/maps/local-map/meta")[2])
        self.assertEqual((meta["minzoom"], meta["maxzoom"]), (1, 1))
        code, headers, image = self.request("/api/maps/local-map/tiles/1/0/0")
        self.assertEqual(code, 200)
        self.assertEqual(headers["Content-Type"], "image/png")
        self.assertEqual(image, PNG)
        self.assertEqual(self.request("/api/maps/local-map/tiles/1/0/1")[0], 404)
        self.assertEqual(self.request("/api/maps/local-map/tiles/1/999/0")[0], 400)
        self.assertEqual(self.request("/api/maps/local-map/tiles/1/0/0", token=False)[0], 403)
        self.assertEqual(self.request("/map", token=False)[0], 200)


class LauncherBoundaries(VolumeFixture):
    def test_managed_profile_environment_stays_on_external_disk(self):
        before = __import__("os").environ.get("HOME")
        env = application_environment(self.storage, "office")
        for key in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "TMPDIR"):
            self.assertTrue(env[key].startswith(str(self.storage.root) + "/"))
        self.assertEqual(env.get("HOME"), before)

    def test_kiwix_only_receives_active_versions(self):
        old = self.storage.safe_path("knowledge/test/old.zim")
        old.parent.mkdir(parents=True)
        old.write_bytes(b"old")
        current = self.storage.safe_path("knowledge/test/current.zim")
        current.write_bytes(b"current")
        inv = {"items": [{"kind": "zim", "active_path": "knowledge/test/current.zim"},
                         {"kind": "map", "active_path": "knowledge/test/old.zim"}]}
        with mock.patch("offlinewerk.cli.ContentManager.inventory", return_value=inv):
            self.assertEqual(active_zim_paths(self.storage), [str(current)])

    def test_storage_ready_returns_failure_without_creating_data(self):
        path = self.base / "absent/host.json"
        self.assertEqual(main(["--config", str(path), "storage-ready"]), 1)
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
