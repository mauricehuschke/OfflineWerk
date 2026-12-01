import base64
import copy
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from offlinewerk.errors import OfflineError
from offlinewerk.worldmaps import WorldMapManager, MAP_BASES, META_URL, PUBLIC_KEY_HEX, parse_manifest, verify_ed25519
from test_content import TestStorage, Response


def fixture_signature(raw):
    # Explicit injectable verifier double. Production always uses Ed25519.
    return hashlib.sha256(raw).digest() * 2


class WorldHTTPDouble:
    def __init__(self):
        self.payloads = {}
        self.calls = []
        self.latest = 261122
        self.series = "2026.10.27"
        self.truncate = None
        self.remove_drive = None
        self.broken_signature = False
        self.add_version(self.latest)

    def add_version(self, version):
        bodies = {"World": f"world base {version}".encode(), "WorldCoasts": f"world coasts {version}".encode(),
                  "Region A": f"region A routing and contours {version}".encode(),
                  "Region_B": f"region B routing and contours {version}".encode()}
        entries = [{"id": name, "s": len(body), "sha1_base64": base64.b64encode(hashlib.sha1(body).digest()).decode()}
                   for name, body in bodies.items()]
        # A duplicated country-tree leaf must be downloaded only once.
        document = {"id": "Countries", "v": version, "map_series": self.series,
                    "g": entries[:2] + [{"id": "Regions", "g": entries[2:] + [entries[2]]}]}
        raw = json.dumps(document).encode()
        for base in MAP_BASES:
            prefix = f"{base}/maps/{self.series}/{version}/"
            self.payloads[prefix + "countries.txt"] = raw
            self.payloads[prefix + "countries.txt.sig"] = fixture_signature(raw)
            for name, body in bodies.items():
                self.payloads[prefix + urllib.parse.quote(name + ".mwm", safe="")] = body
        return raw, bodies

    def read_small(self, url, limit=4 * 1024**2):
        if url == META_URL:
            return json.dumps({"map-series": {self.series: {"status": "active", "latest": self.latest}}}).encode()
        if self.broken_signature and url.endswith(".sig"):
            return b"x" * 64
        return self.payloads[url]

    def open(self, url, headers=None):
        headers = headers or {}
        self.calls.append((url, headers))
        data = self.payloads[url]
        offset = int(headers["Range"].split("=")[1].split("-")[0]) if headers.get("Range") else 0
        response_headers = {"Content-Length": str(len(data) - offset)}
        if offset:
            response_headers["Content-Range"] = f"bytes {offset}-{len(data) - 1}/{len(data)}"
        body = data[offset:]
        if self.truncate and self.truncate in url:
            body = body[:max(1, len(body) // 3)]
        return Response(body, response_headers, 206 if offset else 200, self.remove_drive)


class WorldSnapshots(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.storage = TestStorage(self.temporary.name)
        self.http = WorldHTTPDouble()
        self.profile = {"schema_version": 1, "app_id": "app.comaps.comaps", "ref": "app/app.comaps.comaps/x86_64/stable",
                        "ostree_commit": "a" * 64, "runtime_ref": "runtime/org.kde.Platform/x86_64/6.11",
                        "runtime_commit": "b" * 64, "source_git_commit": "c" * 40, "map_series": self.http.series,
                        "base_map_version": 261105, "countries_public_key_hex": PUBLIC_KEY_HEX,
                        "runtime_components": [{"ref": "runtime/org.kde.Platform/x86_64/6.11", "ostree_commit": "b" * 64}]}
        self.profile_path = Path(self.temporary.name) / "profile.json"
        self.profile_path.write_text(json.dumps(self.profile))
        self.runtime_compatible = True
        self.manager = WorldMapManager(self.storage, http=self.http, profile_path=self.profile_path,
                                       verifier=lambda raw, sig, key, work: sig == fixture_signature(raw),
                                       runtime_probe=lambda: {"compatible": self.runtime_compatible, "reason": "Fixture runtime"})

    def activate(self):
        self.manager.plan()
        result = self.manager.update()
        self.assertTrue(result["ok"], result)
        return self.manager.status()

    def next_version(self):
        self.http.latest = 261129
        self.http.add_version(261129)
        return self.manager.plan()

    def test_plan_verifies_manifest_and_deduplicates_whole_world(self):
        plan = self.manager.plan()
        expected = sum(len(self.http.payloads[f"{MAP_BASES[0]}/maps/{self.http.series}/{self.http.latest}/{urllib.parse.quote(x['filename'], safe='')}"])
                       for x in plan["files"])
        self.assertEqual(plan["file_count"], 4)
        self.assertEqual(plan["total_bytes"], expected)
        self.assertEqual({x["id"] for x in plan["files"]}, {"World", "WorldCoasts", "Region A", "Region_B"})
        self.assertEqual(self.http.calls, [])
        saved = json.loads(self.storage.safe_path("state/world-plan.json").read_text())
        self.assertEqual(saved["manifest_sha256"], plan["manifest_sha256"])
        status = self.manager.status()
        self.assertFalse(status["ready"])
        self.assertEqual(status["missing_count"], 4)
        self.assertEqual(status["count"], 0)

    def test_signature_failure_keeps_previous_reviewed_plan(self):
        previous = self.manager.plan()
        self.http.latest = 261129
        self.http.add_version(261129)
        self.http.broken_signature = True
        with self.assertRaises(OfflineError) as failure:
            self.manager.plan()
        self.assertEqual(failure.exception.code, "invalid_signature")
        self.assertEqual(self.manager.status()["plan"]["id"], previous["id"])
        self.assertEqual(self.http.calls, [])

    def test_complete_snapshot_uses_flat_layout_and_records_both_hashes(self):
        status = self.activate()
        self.assertTrue(status["ready"])
        self.assertEqual(status["count"], 4)
        self.assertEqual(status["missing_count"], 0)
        self.assertEqual(status["missing_bytes"], 0)
        root = self.storage.safe_path(status["active_path"])
        self.assertTrue((root / "World.mwm").is_file())
        self.assertTrue((root / "countries.txt.sig").is_file())
        receipt = json.loads((root / "verification.json").read_text())
        for item in receipt["files"]:
            self.assertEqual(hashlib.sha256((root / item["filename"]).read_bytes()).hexdigest(), item["sha256"])
            self.assertEqual((root / item["filename"]).stat().st_mode & 0o222, 0)
        self.assertFalse((root / str(self.http.latest)).exists())

    def test_partial_download_never_activates_and_resumes_full_hash(self):
        self.manager.plan()
        self.http.truncate = "Region%20A.mwm"
        first = self.manager.update()
        self.assertFalse(first["ok"])
        self.assertIsNone(self.manager.status()["active_path"])
        self.assertEqual(self.manager.status()["count"], 0)
        self.http.truncate = None
        self.assertTrue(self.manager.update()["ok"])
        self.assertTrue(any("Range" in headers for _, headers in self.http.calls))
        self.assertTrue(self.manager.status()["ready"])

    def test_complete_corrupt_partial_is_quarantined_then_downloaded_again(self):
        plan = self.manager.plan()
        item = plan["files"][0]
        folder = self.storage.safe_path("staging/comaps/" + plan["id"])
        folder.mkdir(parents=True)
        partial = folder / (item["filename"] + ".part")
        partial.write_bytes(b"!" * item["size_bytes"])
        self.assertTrue(self.manager.update()["ok"])
        self.assertTrue(self.manager.status()["ready"])
        rejected = list(self.storage.safe_path("staging/comaps-rejected").iterdir())
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0].read_bytes(), b"!" * item["size_bytes"])
        active = self.storage.safe_path(self.manager.status()["active_path"])
        self.assertFalse(any("rejected" in path.name for path in active.iterdir()))

    def test_bad_region_prevents_whole_new_generation_activation(self):
        first = self.activate()
        self.next_version()
        for base in MAP_BASES:
            url = f"{base}/maps/{self.http.series}/{self.http.latest}/World.mwm"
            self.http.payloads[url] = b"x" * len(self.http.payloads[url])
        result = self.manager.update()
        self.assertFalse(result["ok"])
        self.assertEqual(result["code"], "checksum_mismatch")
        self.assertEqual(self.manager.status()["active_path"], first["active_path"])
        self.assertTrue(self.storage.safe_path(first["active_path"]).is_dir())

    def test_full_update_and_rollback_preserve_both_snapshots(self):
        first = self.activate()
        self.next_version()
        self.assertTrue(self.manager.update()["ok"])
        second = self.manager.status()
        self.assertEqual(second["previous_path"], first["active_path"])
        rolled = self.manager.rollback()
        self.assertTrue(rolled["ok"])
        self.assertEqual(rolled["active_path"], first["active_path"])
        self.assertTrue(self.storage.safe_path(second["active_path"]).is_dir())

    def test_corrupt_previous_snapshot_cannot_be_activated(self):
        first = self.activate()
        self.next_version()
        self.manager.update()
        current = self.manager.status()["active_path"]
        old = self.storage.safe_path(first["active_path"]) / "World.mwm"
        old.chmod(0o600)
        old.write_bytes(b"!" * old.stat().st_size)
        with self.assertRaises(OfflineError) as failure:
            self.manager.rollback()
        self.assertEqual(failure.exception.code, "checksum_mismatch")
        self.assertEqual(self.manager.status()["active_path"], current)

    def test_activation_commit_failure_preserves_previous_and_retry_adopts_snapshot(self):
        first = self.activate()
        plan = self.next_version()
        self.storage.fail_commit = lambda path, value: path.name == "world.json" and value.get("active") == plan["id"]
        self.assertFalse(self.manager.update()["ok"])
        self.assertEqual(self.manager.status()["active_path"], first["active_path"])
        self.assertTrue(self.manager.update()["ok"])
        self.assertEqual(self.manager.status()["previous_path"], first["active_path"])

    def test_world_can_be_prepared_without_runtime_but_is_not_ready(self):
        self.runtime_compatible = False
        self.assertFalse(self.manager.plan()["compatible"])
        result = self.manager.update()
        self.assertTrue(result["ok"])
        self.assertFalse(result["ready"])
        status = self.manager.status()
        self.assertFalse(status["ready"])
        self.assertEqual(status["missing_count"], 0)
        self.runtime_compatible = True
        self.assertTrue(self.manager.status()["ready"])

    def test_new_provider_version_does_not_replace_previously_planned_version(self):
        plan = self.manager.plan()
        self.http.latest = 261129
        self.http.add_version(self.http.latest)
        self.assertEqual(self.manager.update()["version"], plan["version"])
        self.assertFalse(any("/261129/" in url for url, _ in self.http.calls))

    def test_minimum_embedded_map_version_is_enforced_for_plan_rollback_and_status(self):
        first = self.activate()
        self.next_version()
        self.manager.update()
        self.profile["base_map_version"] = 261129
        self.profile_path.write_text(json.dumps(self.profile))
        with self.assertRaises(OfflineError) as failure:
            self.manager.rollback()
        self.assertEqual(failure.exception.code, "incompatible_maps")
        self.http.latest = 261122
        with self.assertRaises(OfflineError):
            self.manager.plan()
        self.profile["base_map_version"] = 261201
        self.profile_path.write_text(json.dumps(self.profile))
        self.assertFalse(self.manager.status()["ready"])
        self.assertFalse(self.manager.status()["compatible"])

    def test_reserve_and_drive_removal_leave_no_active_snapshot(self):
        self.manager.plan()
        self.storage.space = 20 * 1024**3
        result = self.manager.update()
        self.assertFalse(result["ok"])
        self.assertEqual(self.http.calls, [])
        self.storage.space = 1000 * 1024**3
        self.http.remove_drive = lambda: setattr(self.storage, "available", False)
        with self.assertRaises(OfflineError):
            self.manager.update()
        self.storage.available = True
        self.assertIsNone(self.manager.status()["active_path"])

    def test_missing_active_file_is_reported_without_claiming_readiness(self):
        status = self.activate()
        root = self.storage.safe_path(status["active_path"])
        root.chmod(0o700)
        path = root / "World.mwm"
        size = path.stat().st_size
        path.unlink()
        after = self.manager.status()
        self.assertEqual(after["missing_count"], 1)
        self.assertEqual(after["missing_bytes"], size)
        self.assertFalse(after["ready"])

    def test_status_rejects_missing_signature_changed_manifest_and_changed_file_list(self):
        status = self.activate()
        root = self.storage.safe_path(status["active_path"])
        for name in ("countries.txt", "countries.txt.sig", "verification.json"):
            path = root / name
            original = path.read_bytes()
            path.chmod(0o600)
            if name == "verification.json":
                data = json.loads(original)
                data["files"][0]["filename"] = "wrong.mwm"
                path.write_text(json.dumps(data))
            else:
                path.write_bytes(b"!" * len(original))
            with self.subTest(name=name), self.assertRaises(OfflineError):
                self.manager.status()
            path.write_bytes(original)
        root.chmod(0o700)
        (root / "countries.txt.sig").unlink()
        with self.assertRaises(OfflineError):
            self.manager.status()

    def test_failed_deep_check_of_current_snapshot_clears_readiness(self):
        status = self.activate()
        path = self.storage.safe_path(status["active_path"]) / "World.mwm"
        path.chmod(0o600)
        path.write_bytes(b"!" * path.stat().st_size)
        self.assertFalse(self.manager.update()["ok"])
        self.assertFalse(self.manager.status()["ready"])

    def test_manifest_rejects_traversal_conflicts_missing_world_and_wrong_series(self):
        raw, _ = self.http.add_version(self.http.latest)
        good = json.loads(raw)
        cases = []
        wrong_name = copy.deepcopy(good)
        wrong_name["g"][0]["id"] = "../World"
        cases.append(wrong_name)
        conflict = copy.deepcopy(good)
        conflict["g"][2]["g"][-1]["s"] += 1
        cases.append(conflict)
        missing = copy.deepcopy(good)
        missing["g"] = missing["g"][1:]
        cases.append(missing)
        future = copy.deepcopy(good)
        future["map_series"] = "2027.01.01"
        cases.append(future)
        for document in cases:
            with self.subTest(document=document), self.assertRaises(OfflineError):
                parse_manifest(json.dumps(document).encode(), self.http.series, self.http.latest)

    def test_unreviewed_plan_and_symlink_staging_are_rejected(self):
        with self.assertRaises(OfflineError) as failure:
            self.manager.update()
        self.assertEqual(failure.exception.code, "world_plan_required")
        self.manager.plan()
        outside = Path(self.temporary.name) / "outside"
        outside.mkdir()
        staging = self.storage.safe_path("staging")
        staging.mkdir(exist_ok=True)
        (staging / "comaps").symlink_to(outside, target_is_directory=True)
        self.assertFalse(self.manager.update()["ok"])
        self.assertEqual(list(outside.iterdir()), [])


class RealSignatureVerification(unittest.TestCase):
    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL is a required target runtime dependency")
    def test_real_openssl_ed25519_signature_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            private, public = root / "private.pem", root / "public.der"
            message, signature = root / "message", root / "signature"
            message.write_bytes(b"deterministic test manifest bytes")
            for argv in (["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(private)],
                         ["openssl", "pkey", "-in", str(private), "-pubout", "-outform", "DER", "-out", str(public)],
                         ["openssl", "pkeyutl", "-sign", "-inkey", str(private), "-rawin", "-in", str(message), "-out", str(signature)]):
                subprocess.run(argv, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            key = public.read_bytes()[-32:].hex()
            self.assertTrue(verify_ed25519(message.read_bytes(), signature.read_bytes(), key, root / "work"))
            with self.assertRaises(OfflineError) as failure:
                verify_ed25519(message.read_bytes() + b"!", signature.read_bytes(), key, root / "work")
            self.assertEqual(failure.exception.code, "invalid_signature")


if __name__ == "__main__":
    unittest.main()
