"""Fixed scene metadata, real bounded panorama images and authenticated HTTP."""
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

from test_media import MediaFixture
from offlinewerk.errors import OfflineError
from offlinewerk.manager import Manager
from offlinewerk.server import Handler, LocalServer, STATIC
from offlinewerk import scene3d


class SceneMetadataTests(unittest.TestCase):
    def test_installed_scenes_are_bilingual_and_do_not_claim_medical_review(self):
        english, german = scene3d.catalog(), scene3d.catalog("de")
        self.assertEqual(len(english["scenes"]), 36)
        self.assertFalse(english["hardware_acceptance"])
        for en, de in zip(english["scenes"], german["scenes"]):
            self.assertEqual(en["id"], de["id"])
            self.assertEqual([x["id"] for x in en["steps"]], [x["id"] for x in de["steps"]])
            self.assertNotEqual(en["title"], de["title"])
            self.assertFalse(en["clinical_instruction"])
            self.assertTrue(en["notice"] and de["notice"])
        body = scene3d.scene("body-orientation")
        self.assertEqual(body["review"], "unreviewed-schematic")
        body["steps"][0]["text"] = "local mutation"
        self.assertNotEqual(scene3d.scene("body-orientation")["steps"][0]["text"], "local mutation")

    def test_unknown_remote_or_traversal_scene_ids_are_not_executable(self):
        for identity in ("../body", "https://example.test/scene.js", "file:///etc/passwd", None, "organs"):
            with self.assertRaises(OfflineError):
                scene3d.scene(identity)
        with self.assertRaises(OfflineError):
            scene3d.catalog("unknown")

    def test_vendored_runtime_matches_pinned_upstream_provenance(self):
        root = STATIC / "vendor/three/0.180.0"
        provenance = json.loads((root / "PROVENANCE.json").read_text())
        self.assertEqual(provenance["version"], scene3d.THREE_VERSION)
        self.assertEqual(provenance["license"], "MIT")
        self.assertEqual(provenance["modifications"], [])
        self.assertFalse(provenance["runtime_network_required"])
        for name, info in provenance["files"].items():
            raw = (root / name).read_bytes()
            raw.decode("utf-8")
            self.assertEqual(len(raw), info["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), info["sha256"])
        self.assertIn("MIT License", (root / "LICENSE").read_text())
        self.assertIn("./three.core.min.js", (root / "three.module.min.js").read_text())


class PanoramaFixture(MediaFixture):
    def picture(self, size=(2560, 1280), name="library/pictures/panorama.png"):
        from PIL import Image, ImageDraw
        path = self.storage.safe_path(name)
        image = Image.new("RGB", size, (20, 80, 65))
        pen = ImageDraw.Draw(image)
        for index, color in enumerate(((210, 80, 50), (50, 140, 90), (50, 90, 190), (180, 130, 50))):
            pen.rectangle((index * size[0] // 4, 0, (index + 1) * size[0] // 4, size[1] // 2), fill=color)
        image.save(path)
        return self.library.register(name)


class PanoramaTests(PanoramaFixture):
    def test_real_panorama_is_bounded_hdd_owned_and_original_preserved(self):
        from PIL import Image
        row = self.picture()
        source = self.storage.safe_path(row["path"])
        original = hashlib.sha256(source.read_bytes()).hexdigest()
        result = scene3d.prepare_panorama(self.storage, row["id"])
        self.assertEqual((result["width"], result["height"]), (2048, 1024))
        self.assertLessEqual(result["bytes"], scene3d.MAX_PANORAMA_BYTES)
        cached, _ = scene3d.panorama_path(self.storage, row["id"])
        self.assertTrue(cached.is_relative_to(self.storage.root / "apps/media/cache/panoramas"))
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), original)
        with Image.open(cached) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertEqual(image.size, (2048, 1024))
            self.assertFalse(image.getexif())
        self.assertFalse(scene3d.prepare_panorama(self.storage, row["id"])["created"])
        self.assertEqual(list(cached.parent.glob(".panorama-*")), [])
        source.write_bytes(b"replaced after preview creation")
        self.assert_code("stale_index", scene3d.prepare_panorama, self.storage, row["id"])

    def test_wrong_ratio_and_decoder_budgets_leave_no_partial_file(self):
        row = self.picture((800, 600))
        self.assert_code("panorama_ratio", scene3d.prepare_panorama, self.storage, row["id"])
        row = self.picture((800, 400), "library/pictures/large.png")
        with mock.patch.object(scene3d, "MAX_SOURCE_PIXELS", 1000):
            self.assert_code("image_limit", scene3d.prepare_panorama, self.storage, row["id"])
        with mock.patch.object(scene3d, "MAX_SOURCE_BYTES", 4):
            self.assert_code("image_limit", scene3d.prepare_panorama, self.storage, row["id"])
        root = self.storage.safe_path("apps/media/cache/panoramas")
        self.assertEqual(list(root.iterdir()), [])

    def test_private_paths_symlinks_stale_media_and_missing_disk_are_refused(self):
        row = self.picture((640, 320))
        self.assert_code("invalid_id", scene3d.prepare_panorama, self.storage, "../../config/rclone.conf")
        self.storage.safe_path(row["path"]).write_bytes(b"changed")
        self.assert_code("stale_index", scene3d.prepare_panorama, self.storage, row["id"])
        row = self.picture((640, 320), "library/pictures/new.png")
        cache, _ = scene3d.panorama_path(self.storage, row["id"])
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.symlink_to(self.base / "outside.jpg")
        self.assert_code("unsafe_path", scene3d.prepare_panorama, self.storage, row["id"])
        cache.unlink()
        self.missing = True
        self.assert_code("volume_missing", scene3d.prepare_panorama, self.storage, row["id"])
        self.assertFalse(cache.exists())

    def test_derived_cache_is_revalidated_and_disk_loss_stops_stream(self):
        row = self.picture((640, 320))
        scene3d.prepare_panorama(self.storage, row["id"])
        cache, _ = scene3d.panorama_path(self.storage, row["id"])
        from PIL import Image
        Image.new("RGB", (3000, 1500)).save(cache)
        fake = SimpleNamespace(command="GET", _headers=lambda *a: None, end_headers=lambda: None, wfile=io.BytesIO())
        self.assert_code("image_limit", scene3d.stream_panorama, fake, self.storage, row["id"])
        cache.unlink()
        scene3d.prepare_panorama(self.storage, row["id"])
        writes=[]
        def write(data):
            writes.append(len(data)); self.missing = True
        fake.wfile = SimpleNamespace(write=write)
        with mock.patch("offlinewerk.library.CHUNK_SIZE", 128):
            try:
                self.assert_code("volume_missing", scene3d.stream_panorama, fake, self.storage, row["id"])
            finally:
                self.missing = False
        self.assertEqual(writes, [128])


class SceneHandler(Handler):
    """Use production handlers/auth; only the browser fixture adds a test page."""
    def do_HEAD(self):
        self._dispatch(False)

    def _get(self, path, query):
        if not scene3d.handle_get(self, path, query):
            return super()._get(path, query)

    def _post(self, path, body):
        if not scene3d.handle_post(self, path, body):
            return super()._post(path, body)


class SceneHTTPTests(PanoramaFixture):
    def setUp(self):
        super().setUp()
        self.server = LocalServer(0, Manager(storage_factory=lambda: self.storage), "scene3d-test-token")
        self.server.RequestHandlerClass = SceneHandler
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=3)

    def request(self, path, body=None, token=True, origin=None, head=False):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        headers = {"X-Offlinewerk-Token": self.server.token} if token else {}
        if origin:
            headers["Origin"] = origin
        if body is not None:
            headers["Content-Type"] = "application/json"
        client.request("HEAD" if head else "POST" if body is not None else "GET", path,
                       json.dumps(body) if body is not None else None, headers)
        response = client.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        client.close()
        return result

    def test_metadata_works_without_hdd_but_keeps_api_authorization(self):
        self.missing = True
        code, _, raw = self.request("/api/3d/scenes?lang=de")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["scenes"][0]["title"], "Orientierung am Körper")
        self.assertEqual(self.request("/api/3d/scenes", token=False)[0], 403)
        self.assertEqual(self.request("/api/3d/scenes", origin="https://evil.example")[0], 403)
        self.assertEqual(self.request("/api/3d/scenes?lang=en&lang=de")[0], 400)
        self.assertEqual(self.request("/api/3d/scenes/custom")[0], 404)

    def test_panorama_post_and_bounded_stream_use_real_module_paths(self):
        row = self.picture((640, 320))
        code, _, raw = self.request("/api/3d/panorama", {"id": row["id"]})
        self.assertEqual(code, 200)
        prepared = json.loads(raw)
        code, headers, raw = self.request(prepared["url"])
        self.assertEqual(code, 200)
        self.assertEqual(headers["Content-Type"], "image/jpeg")
        self.assertEqual(len(raw), prepared["bytes"])
        self.assertEqual(raw[:2], b"\xff\xd8")
        self.assertEqual(self.request(prepared["url"], head=True)[2], b"")
        self.assertEqual(self.request(prepared["url"], token=False)[0], 403)
        self.assertEqual(self.request(prepared["url"] + "?source=remote")[0], 400)
        self.assertEqual(self.request("/api/3d/panorama", {"id": row["id"], "url": "https://example.test"})[0], 400)
        self.missing = True
        self.assertEqual(self.request(prepared["url"])[0], 400)


if __name__ == "__main__":
    unittest.main()
