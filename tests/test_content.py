import base64
import contextlib
import copy
import hashlib
import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from offlinewerk.catalog import validate_source, trusted_url
from offlinewerk.content import ContentManager, resolve_kiwix, validate_artifact
from offlinewerk.cloud import CloudManager, validate_profile
from offlinewerk.errors import OfflineError


class TestStorage:
    """Filesystem-backed volume double with an explicit removable-mount switch."""
    def __init__(self, path):
        self.mount_path = Path(path)
        self.root = self.mount_path / "offlinewerk"
        self.root.mkdir()
        self.available = True
        self.space = 1000 * 1024 ** 3
        self.fail_commit = None
        self.locked = False

    def validate(self):
        if not self.available:
            raise OfflineError("Datenträger fehlt.", "storage_unavailable")

    @contextlib.contextmanager
    def lock(self):
        self.validate()
        if self.locked:
            raise OfflineError("Belegt", "busy")
        self.locked = True
        try:
            yield
        finally:
            self.locked = False

    def safe_path(self, relative):
        self.validate()
        parts = Path(relative).parts
        if Path(relative).is_absolute() or ".." in parts:
            raise OfflineError("Pfad", "unsafe_path")
        path = self.root
        for part in parts:
            path = path / part
            if path.is_symlink():
                raise OfflineError("Symlink", "unsafe_path")
        return path

    def ensure_space(self, needed, reserve_bytes=20 * 1024 ** 3):
        self.validate()
        if needed + reserve_bytes > self.space:
            raise OfflineError("Kein Platz", "disk_full")

    def atomic_json(self, path, value):
        self.validate()
        if self.fail_commit and self.fail_commit(path, value):
            self.fail_commit = None
            raise OSError("simulated power/storage commit failure")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(value), encoding="utf-8")
        temporary.replace(path)


class Response(io.BytesIO):
    def __init__(self, data, headers=None, status=200, after_read=None):
        super().__init__(data)
        self.headers = headers or {"Content-Length": str(len(data))}
        self.status = status
        self.after_read = after_read

    def read(self, size=-1):
        output = super().read(size)
        if self.after_read:
            self.after_read()
        return output


class HTTPDouble:
    def __init__(self, data):
        self.data = data
        self.calls = []
        self.response = None
        self.metadata = {}

    def open(self, url, headers=None):
        self.calls.append((url, headers))
        if self.response:
            factory = self.response
            self.response = None
            return factory()
        offset = int(headers["Range"].split("=")[1].split("-")[0]) if headers and "Range" in headers else 0
        if offset:
            return Response(self.data[offset:], {"Content-Length": str(len(self.data) - offset),
                            "Content-Range": f"bytes {offset}-{len(self.data)-1}/{len(self.data)}"}, status=206)
        return Response(self.data)

    def read_small(self, url):
        return self.metadata[url]


def direct_source(data=b"first version", **changes):
    item = {"id": "manual", "title": "Handbuch", "kind": "file", "provider": "https",
            "enabled": True, "url": "https://download.osgeo.org/manual.pdf",
            "sha256": hashlib.sha256(data).hexdigest(), "max_bytes": 1024 * 1024,
            "size_bytes": len(data)}
    item.update(changes)
    return item


def create_mbtiles(path, title="Testkarte"):
    image = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE metadata (name TEXT,value TEXT)")
        db.execute("CREATE TABLE tiles (zoom_level INTEGER,tile_column INTEGER,tile_row INTEGER,tile_data BLOB)")
        db.executemany("INSERT INTO metadata VALUES (?,?)", [("format", "png"), ("name", title)])
        db.execute("INSERT INTO tiles VALUES (0,0,0,?)", (image,))
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LocalImports(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.storage = TestStorage(self.temporary.name)
        self.http = HTTPDouble(b"")
        self.manager = ContentManager(self.storage, http=self.http)
        self.original = self.storage.mount_path / "Meine Karte.mbtiles"
        self.digest = create_mbtiles(self.original)

    def active(self):
        return next(x for x in self.manager.inventory()["items"] if x["id"] == "region")

    def import_map(self, digest=None):
        return self.manager.import_local(self.original, "region", "Meine Region", digest or self.digest)

    def test_import_retains_original_and_has_no_online_update(self):
        before = self.original.read_bytes()
        result = self.import_map()
        self.assertTrue(result["ok"])
        self.assertEqual(self.original.read_bytes(), before)
        item = self.active()
        self.assertEqual(item["provider"], "local")
        self.assertFalse(item["enabled"])
        self.assertEqual(self.storage.safe_path(item["active_path"]).read_bytes(), before)
        self.assertEqual(self.manager.update(["region"])["results"][0]["status"], "local")
        self.assertEqual(self.http.calls, [])
        with self.assertRaises(OfflineError):
            self.manager.save_source({"id": "region", "enabled": True})

    def test_next_import_and_rollback_preserve_both_verified_files(self):
        self.import_map()
        first = self.active()
        with sqlite3.connect(self.original) as db:
            db.execute("UPDATE metadata SET value='Zweite Ausgabe' WHERE name='name'")
        second_digest = hashlib.sha256(self.original.read_bytes()).hexdigest()
        self.import_map(second_digest)
        second = self.active()
        self.assertEqual(second["previous_version"], first["active_version"])
        self.assertNotEqual(second["active_version"], first["active_version"])
        self.assertEqual(self.import_map(second_digest)["status"], "current")
        self.assertEqual(self.active()["previous_version"], first["active_version"])
        self.manager.rollback("region")
        self.assertEqual(self.active()["active_version"], first["active_version"])
        self.assertTrue(self.storage.safe_path(second["active_path"]).is_file())
        self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), second_digest)

    def test_failed_checks_preserve_active_and_original(self):
        self.import_map()
        first = self.active()["active_version"]
        with self.assertRaises(OfflineError) as failure:
            self.import_map("0" * 64)
        self.assertEqual(failure.exception.code, "checksum_mismatch")
        self.assertEqual(self.active()["active_version"], first)
        self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), self.digest)
        self.original.write_bytes(b"not a raster map")
        invalid_digest = hashlib.sha256(self.original.read_bytes()).hexdigest()
        with self.assertRaises(OfflineError) as failure:
            self.import_map(invalid_digest)
        self.assertEqual(failure.exception.code, "invalid_artifact")
        self.assertEqual(self.active()["active_version"], first)

    def test_off_volume_symlink_and_reserve_are_enforced(self):
        with tempfile.TemporaryDirectory() as external:
            outside = Path(external) / "map.mbtiles"
            outside.write_bytes(self.original.read_bytes())
            with self.assertRaises(OfflineError):
                self.manager.import_local(outside, "region", "Region", self.digest)
            link = self.storage.mount_path / "link.mbtiles"
            link.symlink_to(outside)
            with self.assertRaises(OfflineError):
                self.manager.import_local(link, "region", "Region", self.digest)
        self.storage.space = 20 * 1024 ** 3
        with self.assertRaises(OfflineError) as failure:
            self.import_map()
        self.assertEqual(failure.exception.code, "disk_full")
        self.assertNotIn("region", [x["id"] for x in self.manager.catalog()])
        self.assertTrue(self.original.is_file())

    def test_commit_failure_leaves_source_unpublished_and_retry_recovers(self):
        self.storage.fail_commit = lambda path, value: path.name == "content.json"
        with self.assertRaises(OSError):
            self.import_map()
        self.assertNotIn("region", [x["id"] for x in self.manager.catalog()])
        self.assertTrue(self.original.is_file())
        self.assertTrue(self.import_map()["ok"])
        self.assertEqual(self.active()["active_version"], self.digest)


class ContentTransactions(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.storage = TestStorage(self.temporary.name)
        self.http = HTTPDouble(b"first version")
        self.manager = ContentManager(self.storage, http=self.http)
        self.manager.save_source(direct_source())

    def active(self):
        return next(x for x in self.manager.inventory()["items"] if x["id"] == "manual")

    def test_verified_activation_and_atomic_rollback(self):
        self.assertTrue(self.manager.update(["manual"])["ok"])
        initial = self.active()
        self.assertTrue(initial["installed"])
        self.assertEqual(self.storage.safe_path(initial["active_path"]).read_bytes(), self.http.data)
        second = b"second complete version"
        self.http.data = second
        self.manager.save_source(direct_source(second))
        self.assertTrue(self.manager.update(["manual"])["ok"])
        updated = self.active()
        self.assertEqual(updated["previous_version"], initial["active_version"])
        self.assertEqual(len(updated["versions"]), 2)
        self.manager.rollback("manual")
        self.assertEqual(self.active()["active_version"], initial["active_version"])
        self.assertTrue(self.storage.safe_path(updated["active_path"]).is_file())

    def test_catalog_distinguishes_recorded_installation_from_missing_local_file(self):
        self.manager.update(['manual'])
        item=self.active()
        self.assertTrue(item['present'])
        self.storage.safe_path(item['active_path']).unlink()
        current=self.active()
        self.assertTrue(current['installed'])
        self.assertFalse(current['present'])
        self.assertEqual(current['active_version'],item['active_version'])

    def test_wrong_digest_preserves_previous_and_never_activates(self):
        self.manager.update(["manual"])
        initial = self.active()["active_version"]
        self.manager.save_source(direct_source(b"new archive!!"))
        self.http.data = b"bad archive!!"
        result = self.manager.update(["manual"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["results"][0]["code"], "checksum_mismatch")
        self.assertEqual(self.active()["active_version"], initial)

    def test_existing_version_is_reused_when_source_filename_changes(self):
        self.manager.update(["manual"])
        first = self.active()
        second = b"second complete version"
        self.http.data = second
        self.manager.save_source(direct_source(second))
        self.manager.update(["manual"])
        self.manager.save_source(direct_source(url="https://download.osgeo.org/renamed.pdf"))
        self.http.data = b"first version"
        result = self.manager.update(["manual"])
        self.assertTrue(result["ok"])
        self.assertEqual(self.active()["active_path"], first["active_path"])
        self.assertEqual(len(self.active()["versions"]), 2)
        self.assertEqual(self.storage.safe_path(self.active()["active_path"]).read_bytes(), self.http.data)

    def test_truncated_download_resumes_and_checks_entire_file(self):
        self.http.response = lambda: Response(b"first", {"Content-Length": str(len(self.http.data))})
        first = self.manager.update(["manual"])
        self.assertFalse(first["ok"])
        self.assertEqual(first["results"][0]["code"], "incomplete_download")
        self.assertFalse(self.active()["installed"])
        second = self.manager.update(["manual"])
        self.assertTrue(second["ok"])
        self.assertEqual(self.http.calls[-1][1], {"Range": "bytes=5-"})

    def test_bad_content_range_is_rejected(self):
        stage = self.storage.safe_path("staging")
        stage.mkdir()
        part = stage / f"manual-{direct_source()['sha256']}.part"
        part.write_bytes(b"first")
        self.http.response = lambda: Response(b"version", {"Content-Range": "bytes 0-6/7"}, 206)
        result = self.manager.update(["manual"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["results"][0]["code"], "invalid_partial")

    def test_removal_aborts_without_internal_fallback(self):
        self.http.response = lambda: Response(self.http.data, after_read=lambda: setattr(self.storage, "available", False))
        with self.assertRaises(OfflineError):
            self.manager.update(["manual"])
        self.storage.available = True
        self.assertFalse(self.active()["installed"])
        self.assertFalse(any(self.storage.root.glob("knowledge/**/*.pdf")))

    def test_full_disk_does_not_replace_active(self):
        self.manager.update(["manual"])
        initial = self.active()["active_version"]
        self.manager.save_source(direct_source(b"replacement"))
        self.http.data = b"replacement"
        self.storage.space = 20 * 1024 ** 3
        result = self.manager.update(["manual"])
        self.assertFalse(result["ok"])
        self.assertEqual(self.active()["active_version"], initial)

    def test_commit_failure_does_not_publish_candidate_on_error_write(self):
        self.manager.update(["manual"])
        initial = self.active()["active_version"]
        new = b"new version for power loss"
        self.http.data = new
        source = direct_source(new)
        self.manager.save_source(source)
        self.storage.fail_commit = lambda path, value: (path.name == "content.json"
            and value.get("sources", {}).get("manual", {}).get("active") == source["sha256"])
        result = self.manager.update(["manual"])
        self.assertFalse(result["ok"])
        self.assertEqual(self.active()["active_version"], initial)
        # A later retry can adopt the orphaned, verified immutable file.
        self.assertTrue(self.manager.update(["manual"])["ok"])

    def test_disabled_defaults_do_not_download(self):
        self.manager.save_source({"id": "manual", "enabled": False})
        result = self.manager.update()
        self.assertEqual(result["results"], [])
        self.assertEqual(self.http.calls, [])

    def test_symbolic_link_at_target_is_not_followed(self):
        external = Path(self.temporary.name) / "elsewhere"
        external.mkdir()
        (self.storage.root / "staging").symlink_to(external, target_is_directory=True)
        result = self.manager.update(["manual"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["results"][0]["code"], "unsafe_path")
        self.assertEqual(list(external.iterdir()), [])

    def test_real_storage_contract_with_injected_mount_inspector(self):
        from offlinewerk.storage import register_volume
        mount = Path(self.temporary.name) / "real-storage"
        mount.mkdir()
        def inspector(path):
            return {"filesystem_uuid": "test-uuid", "fstype": "ext4", "external": True, "writable": True}
        storage = register_volume(mount, "test-uuid", inspector=inspector)
        manager = ContentManager(storage, http=HTTPDouble(b"first version"))
        manager.save_source(direct_source())
        # Capacity is an independent environmental property; test the contract,
        # leaving disk-capacity decisions to the dedicated failure case above.
        with mock.patch.object(storage, "ensure_space", side_effect=lambda *a, **k: storage.validate()):
            self.assertTrue(manager.update(["manual"])["ok"])
        item = next(x for x in manager.inventory()["items"] if x["id"] == "manual")
        self.assertEqual(storage.safe_path(item["active_path"]).read_bytes(), b"first version")


class SourcesAndFormats(unittest.TestCase):
    def test_sources_reject_untrusted_schemes_hosts_and_credentials(self):
        for url in ("http://download.kiwix.org/test", "https://localhost/test", "https://127.0.0.1/test",
                    "https://download.kiwix.org:8443/test", "https://user:pw@download.kiwix.org/test",
                    "https://download.kiwix.org.evil.test/a"):
            with self.subTest(url=url), self.assertRaises(OfflineError):
                trusted_url(url)
        with self.assertRaises(OfflineError):
            validate_source(direct_source(sha256=""))
        with self.assertRaises(OfflineError):
            validate_source(direct_source(id="../escape"))

    def test_kiwix_exact_metalink_size_overrides_rounded_opds(self):
        from offlinewerk.content import OPDS_URL
        from urllib.parse import urlencode
        source = {"name": "wikipedia_de_all", "flavour": "maxi", "language": "deu", "max_bytes": 100000}
        client = HTTPDouble(b"")
        url = OPDS_URL + "?" + urlencode({"name": "wikipedia_de_all", "count": "100", "lang": "deu"})
        client.metadata[url] = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry>
        <name>wikipedia_de_all</name><flavour>maxi</flavour><updated>2026-10-01</updated>
        <link rel="http://opds-spec.org/acquisition/open-access" type="application/x-zim"
          href="https://lb.download.kiwix.org/zim/wikipedia/wikipedia_de_all_maxi_2026-10.zim.meta4" length="1024"/>
        </entry></feed>'''
        metalink = "https://lb.download.kiwix.org/zim/wikipedia/wikipedia_de_all_maxi_2026-10.zim.meta4"
        client.metadata[metalink] = ('''<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="wikipedia_de_all_maxi_2026-10.zim">
         <size>999</size><hash type="sha-256">''' + "a" * 64 + "</hash></file></metalink>").encode()
        resolved = resolve_kiwix(source, client)
        self.assertEqual(resolved["size_bytes"], 999)
        self.assertEqual(resolved["sha256"], "a" * 64)
        client.metadata[metalink] = b'<!DOCTYPE x [<!ENTITY z "xx">]><metalink/>'
        with self.assertRaises(OfflineError):
            resolve_kiwix(source, client)

    def test_raster_mbtiles_validated_and_vector_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "map.mbtiles"
            image = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE metadata (name TEXT,value TEXT)")
                db.execute("CREATE TABLE tiles (zoom_level INTEGER,tile_column INTEGER,tile_row INTEGER,tile_data BLOB)")
                db.execute("INSERT INTO metadata VALUES ('format','png')")
                db.execute("INSERT INTO tiles VALUES (0,0,0,?)", (image,))
            self.assertEqual(validate_artifact(path, "mbtiles")["tile_format"], "png")
            with sqlite3.connect(path) as db:
                db.execute("UPDATE metadata SET value='pbf' WHERE name='format'")
            with self.assertRaises(OfflineError):
                validate_artifact(path, "mbtiles")


class CloudSafety(unittest.TestCase):
    def setUp(self):
        from test_storage import qualified_memory_patch
        memory = qualified_memory_patch()
        memory.start()
        self.addCleanup(memory.stop)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.storage = TestStorage(self.temporary.name)
        self.calls = []
        self.returncode = 0
        def runner(argv, log):
            self.calls.append(argv)
            log.write_text("{\"level\":\"info\"}\n")
            return self.returncode
        self.manager = CloudManager(self.storage, runner=runner, executable="/usr/bin/rclone")
        self.manager.save_profile({"id": "drive", "label": "Dokumente", "remote": "drive:Meine Dateien", "enabled": True})
        configuration = self.storage.safe_path("config/rclone.conf")
        configuration.write_text("[drive]\ntype = drive\ntoken = SUPERSECRET\n")
        configuration.chmod(0o600)

    def test_copy_direction_and_unique_history_no_remote_mutation(self):
        first = self.manager.run()
        second = self.manager.run()
        self.assertTrue(first["ok"])
        for argv in self.calls:
            self.assertEqual(argv[1], "copy")
            self.assertEqual(argv[2], "drive:Meine Dateien")
            self.assertTrue(argv[3].startswith(str(self.storage.root)))
            self.assertIn("--backup-dir", argv)
            self.assertTrue(argv[argv.index("--cache-dir") + 1].startswith(str(self.storage.root)))
            self.assertNotIn("sync", argv)
            self.assertNotIn("SUPERSECRET", str(argv))
        self.assertNotEqual(first["results"][0]["history_path"], second["results"][0]["history_path"])
        self.assertNotIn("SUPERSECRET", str(self.manager.list_profiles()))

    def test_failure_does_not_advance_last_success(self):
        self.manager.run()
        before = self.manager.list_profiles()[0]["last_success"]
        self.returncode = 3
        result = self.manager.run()
        self.assertFalse(result["ok"])
        self.assertEqual(before, self.manager.list_profiles()[0]["last_success"])
        self.assertIsNotNone(self.manager.list_profiles()[0]["last_error"])

    def test_missing_drive_and_insecure_config_refuse_execution(self):
        self.storage.available = False
        with self.assertRaises(OfflineError):
            self.manager.run()
        self.storage.available = True
        self.storage.safe_path("config/rclone.conf").chmod(0o644)
        with self.assertRaises(OfflineError):
            self.manager.run()
        self.assertEqual(self.calls, [])

    def test_connection_strings_and_option_injection_not_allowed(self):
        for remote in (":http,url=https://evil/:", "--delete", "/etc", "drive:path\n--delete", "drive,env_auth=true:path"):
            with self.subTest(remote=remote), self.assertRaises(OfflineError):
                validate_profile({"id": "x", "label": "x", "remote": remote})

    def test_existing_destination_symlink_refused(self):
        target = self.storage.safe_path("cloud/drive/current")
        target.mkdir(parents=True)
        (target / "outside").symlink_to("/tmp")
        with self.assertRaises(OfflineError):
            self.manager.run()
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
