"""Real SQLite and filesystem evidence for the application layout transition."""
import hashlib
import json
import sqlite3
from types import SimpleNamespace
import unittest
from unittest import mock

from test_storage import VolumeFixture
from offlinewerk.errors import OfflineError
from offlinewerk.platform import APP_IDS, AppPlatform, AppState, registry
from offlinewerk.storage import register_volume
import offlinewerk.platform as platform_module
import offlinewerk.storage as storage_module


class PlatformTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.platform = AppPlatform(self.storage)
        # Only available space is simulated. Databases, transactions, locks,
        # files, integrity checks and backup calls execute on real temporary files.
        patcher = mock.patch.object(storage_module.shutil, "disk_usage", return_value=SimpleNamespace(
            total=200 * 1024**3, free=100 * 1024**3, used=100 * 1024**3))
        patcher.start()
        self.addCleanup(patcher.stop)

    def files(self):
        return {str(path.relative_to(self.storage.root)): path.read_bytes()
                for path in self.storage.root.rglob("*") if path.is_file()}

    def seed_legacy(self):
        sources = {"schema_version": 1, "sources": [{"id": "example", "enabled": False}]}
        cloud = {"schema_version": 1, "profiles": [{"id": "work", "label": "Work", "remote": "nas:Documents", "enabled": False}]}
        self.storage.safe_path("config/sources.json").write_text(json.dumps(sources, indent=3))
        self.storage.safe_path("config/cloud.json").write_text(json.dumps(cloud))
        self.storage.safe_path("config/rclone.conf").write_text("private token: never imported into app records")
        self.storage.safe_path("work/personal.txt").write_text("preserve my work")
        return sources, cloud

    def test_registry_and_unavailable_status_need_no_disk(self):
        self.assertEqual(len(registry()), 11)
        self.assertEqual(registry("de")[1]["title"], "Dateien")
        self.assertEqual(registry("en")[1]["title"], "Files")
        state = AppPlatform(None).status()
        self.assertFalse(state["ready"])
        self.assertEqual(state["error_code"], "not_configured")
        self.assertTrue(all(app["readiness"] == "unavailable" for app in AppPlatform(None).apps()))
        self.assert_code("invalid_language", registry, "fr")

    def test_legacy_status_and_failed_record_write_create_nothing(self):
        before = self.files()
        state = self.platform.status()
        self.assertTrue(state["migration_required"])
        self.assertEqual(state["data_layout_version"], 1)
        self.platform.apps("de")
        self.assert_code("migration_required", AppState(self.storage, "files").put_record, "note", "one", {"text": "hello"})
        self.assertEqual(self.files(), before)
        self.assertFalse(self.storage.safe_path("apps").exists())

    def test_migration_preserves_legacy_bytes_and_owns_separate_databases(self):
        self.seed_legacy()
        before = self.files()
        result = self.platform.migrate()
        self.assertEqual(result["application_databases"], 11)
        self.assertEqual(result["legacy_json_files"], 2)
        for path, data in before.items():
            self.assertEqual(self.storage.safe_path(path).read_bytes(), data, path)
        backup = self.storage.safe_path(result["backup_path"])
        self.assertEqual((backup / "legacy/config/cloud.json").read_bytes(), before["config/cloud.json"])
        self.assertFalse((backup / "legacy/config/rclone.conf").exists())
        inodes = set()
        for app_id in APP_IDS:
            path = self.storage.safe_path(f"apps/{app_id}/state/state.sqlite")
            inodes.add(path.stat().st_ino)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with sqlite3.connect(path) as connection:
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(connection.execute("SELECT value FROM metadata WHERE key='app_id'").fetchone()[0], app_id)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM records").fetchone()[0], 0)
                count = connection.execute("SELECT COUNT(*) FROM migration_references").fetchone()[0]
                self.assertEqual(count, 1 if app_id in ("cloud", "knowledge") else 0)
        self.assertEqual(len(inodes), len(APP_IDS))
        for directory in ("library/music", "library/videos", "library/recordings", "system/jobs", "security/vault", "apps/maps/profiles"):
            self.assertTrue(self.storage.safe_path(directory).is_dir())
        self.assertTrue(self.platform.status()["ready"])
        apps = {app["id"]: app for app in self.platform.apps()}
        self.assertEqual(apps["first-aid"]["readiness"], "ready")
        self.assertEqual(apps["first-aid"]["content_readiness"], "not_installed")
        self.assertEqual(apps["maps"]["content_readiness"], "not_assessed")

    def test_migration_is_idempotent_and_preserves_new_personal_edits(self):
        first = self.platform.migrate()
        state = AppState(self.storage, "files")
        created = state.put_record("note", "test", {"text": "new edit"}, expected_revision=0)
        before = self.files()
        repeated = self.platform.migrate()
        self.assertTrue(repeated["already_current"])
        self.assertEqual(first["migration_id"], repeated["migration_id"])
        self.assertEqual(state.get_record("note", "test"), created)
        self.assertEqual(self.files(), before)

    def test_interrupted_backup_and_database_phases_resume_same_attempt(self):
        self.seed_legacy()
        def stop_after_backup(stage):
            if stage == "backup-complete":
                raise OSError("simulated interruption")
        with mock.patch.object(self.platform, "_checkpoint", side_effect=stop_after_backup):
            with self.assertRaises(OSError):
                self.platform.migrate()
        journal = json.loads(self.storage.safe_path("state/layout-v2-migration.json").read_text())
        self.assertFalse(self.storage.safe_path("layout.json").exists())
        self.assert_code("migration_required", AppState(self.storage, "files").list_records, "note")
        def stop_after_databases(stage):
            if stage == "databases-complete":
                raise OSError("second simulated interruption")
        with mock.patch.object(self.platform, "_checkpoint", side_effect=stop_after_databases):
            with self.assertRaises(OSError):
                self.platform.migrate()
        self.assertFalse(self.storage.safe_path("layout.json").exists())
        result = self.platform.migrate()
        self.assertEqual(result["migration_id"], journal["migration_id"])
        self.assertTrue(self.platform.status()["ready"])

    def test_activation_survives_failure_before_final_journal_update(self):
        original = self.storage.atomic_json
        def interrupted(path, value):
            if path.name == "layout-v2-migration.json" and value["stage"] == "committed":
                raise OSError("power interruption after authority switch")
            return original(path, value)
        with mock.patch.object(self.storage, "atomic_json", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.platform.migrate()
        self.assertTrue(self.storage.safe_path("layout.json").exists())
        self.assertTrue(self.platform.status()["ready"])
        result = self.platform.migrate()
        self.assertTrue(result["already_current"])
        self.assertEqual(self.platform.status()["migration_state"], "committed")

    def test_changed_legacy_inputs_need_explicit_restart_and_keep_old_backup(self):
        self.seed_legacy()
        def interruption(stage):
            if stage == "databases-complete":
                raise OSError("interrupted")
        with mock.patch.object(self.platform, "_checkpoint", side_effect=interruption):
            with self.assertRaises(OSError):
                self.platform.migrate()
        journal = json.loads(self.storage.safe_path("state/layout-v2-migration.json").read_text())
        old_backup = self.storage.safe_path(f"recovery/layout-v2/{journal['migration_id']}/legacy/config/cloud.json")
        old_bytes = old_backup.read_bytes()
        updated = {"schema_version": 1, "profiles": []}
        self.storage.safe_path("config/cloud.json").write_text(json.dumps(updated))
        self.assert_code("migration_source_changed", self.platform.migrate)
        result = self.platform.migrate(restart=True)
        self.assertNotEqual(result["migration_id"], journal["migration_id"])
        self.assertEqual(old_backup.read_bytes(), old_bytes)
        self.assertTrue(self.storage.safe_path(result["backup_path"] + "/databases/cloud.sqlite").is_file())
        self.assertEqual(json.loads(self.storage.safe_path("config/cloud.json").read_text()), updated)

    def test_corrupt_preserved_backup_is_not_silently_overwritten(self):
        self.seed_legacy()
        def interruption(stage):
            if stage == "backup-complete":
                raise OSError("interrupted")
        with mock.patch.object(self.platform, "_checkpoint", side_effect=interruption):
            with self.assertRaises(OSError):
                self.platform.migrate()
        journal = json.loads(self.storage.safe_path("state/layout-v2-migration.json").read_text())
        target = self.storage.safe_path(f"recovery/layout-v2/{journal['migration_id']}/legacy/config/cloud.json")
        target.write_text("damaged backup")
        self.assert_code("migration_backup_mismatch", self.platform.migrate)
        self.assertEqual(target.read_text(), "damaged backup")
        self.assertFalse(self.platform.status()["ready"])

    def test_invalid_legacy_json_blocks_before_layout_or_databases(self):
        self.storage.safe_path("config/sources.json").write_text("{broken")
        self.assert_code("migration_input_invalid", self.platform.migrate)
        self.assertFalse(self.storage.safe_path("apps").exists())
        self.assertFalse(self.storage.safe_path("layout.json").exists())

    def test_missing_wrong_and_unwritable_volume_never_create_fallback(self):
        before = self.files()
        self.missing = True
        self.assertFalse(self.platform.status()["ready"])
        self.assert_code("volume_missing", self.platform.migrate)
        self.missing = False
        self.info["filesystem_uuid"] = "different-disk"
        self.assert_code("wrong_volume", self.platform.migrate)
        self.info["filesystem_uuid"] = self.storage.filesystem_uuid
        self.info["writable"] = False
        self.assert_code("volume_unavailable", self.platform.migrate)
        self.info["writable"] = True
        self.assertEqual(self.files(), before)

    def test_symlinked_application_directory_and_journal_sidecars_are_refused(self):
        outside = self.base / "outside"
        outside.mkdir()
        self.storage.safe_path("apps").symlink_to(outside, target_is_directory=True)
        self.assert_code("unsafe_path", self.platform.migrate)
        self.assertEqual(list(outside.iterdir()), [])
        self.storage.root.joinpath("apps").unlink()
        self.platform.migrate()
        state = AppState(self.storage, "files")
        database = self.storage.safe_path("apps/files/state/state.sqlite")
        database.with_name(database.name + "-journal").symlink_to(outside / "unknown")
        self.assert_code("unsafe_path", state.list_records, "note")

    def test_records_are_independent_searchable_and_revision_checked(self):
        self.platform.migrate()
        files = AppState(self.storage, "files")
        knowledge = AppState(self.storage, "knowledge")
        record = files.put_record("note", "water", {"title": "Wasser", "text": "Trinkwasser — prüfen"}, expected_revision=0)
        other = knowledge.put_record("bookmark", "water", {"title": "Wasserwissen", "text": "Archiv"}, expected_revision=0)
        self.assertEqual(files.list_records("note"), [record])
        self.assertEqual(knowledge.list_records("note"), [])
        self.assertEqual(files.search("TRINKWASSER"), [record])
        hits = self.platform.search("wasser", "de")
        self.assertEqual({hit["app_id"] for hit in hits}, {"files", "knowledge"})
        self.assertIn("Dateien", {hit["app_title"] for hit in hits})
        self.assertEqual(knowledge.get_record("bookmark", "water"), other)
        changed = files.put_record("note", "water", {"text": "updated"}, expected_revision=record["revision"])
        self.assert_code("revision_conflict", files.put_record, "note", "water", {"text": "stale"}, expected_revision=record["revision"])
        self.assert_code("revision_conflict", files.delete_record, "note", "water", expected_revision=record["revision"])
        self.assertTrue(files.delete_record("note", "water", expected_revision=changed["revision"])["deleted"])
        recreated = files.put_record("note", "water", {"text": "new"}, expected_revision=0)
        self.assertGreater(recreated["revision"], changed["revision"])
        self.assert_code("revision_conflict", files.put_record, "note", "water", {}, expected_revision=changed["revision"])

    def test_payload_bounds_identifier_validation_and_literal_search(self):
        self.platform.migrate()
        state = AppState(self.storage, "files")
        self.assert_code("unknown_app", AppState, self.storage, "unknown")
        self.assert_code("invalid_id", state.put_record, "note", "../outside", {})
        self.assert_code("invalid_record", state.put_record, "note", "one", {"value": float("nan")})
        self.assert_code("record_too_large", state.put_record, "note", "one", {"text": "x" * (65536 + 1)})
        self.assert_code("invalid_revision", state.put_record, "note", "one", {}, expected_revision=True)
        self.assert_code("invalid_request", state.list_records, "note", limit=100000)
        self.assert_code("invalid_query", state.search, "")
        row = state.put_record("note", "literal", {"text": "100%_' OR 1=1;"})
        self.assertEqual(state.search("%_' OR 1=1;"), [row])
        self.assertEqual(state.search("anything else"), [])
        with mock.patch.object(platform_module, "MAX_RECORDS", 1):
            self.assert_code("record_limit", state.put_record, "note", "two", {})

    def test_disk_loss_before_commit_rolls_back_record_and_revision(self):
        self.platform.migrate()
        state = AppState(self.storage, "files")
        initial = state.put_record("note", "one", {"text": "before"})
        def lose_disk(_size):
            self.missing = True
        try:
            with mock.patch.object(self.storage, "ensure_space", side_effect=lose_disk):
                self.assert_code("volume_missing", state.put_record, "note", "one", {"text": "uncommitted"})
        finally:
            self.missing = False
        self.assertEqual(state.get_record("note", "one"), initial)

    def test_database_owner_schema_and_missing_file_never_reset_state(self):
        self.platform.migrate()
        state = AppState(self.storage, "files")
        state.put_record("note", "one", {"text": "preserve"})
        path = self.storage.safe_path("apps/files/state/state.sqlite")
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA user_version=999")
        before = path.read_bytes()
        self.assert_code("database_incompatible", state.put_record, "note", "one", {})
        self.assertEqual(path.read_bytes(), before)
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA user_version=1")
            connection.execute("UPDATE metadata SET value='maps' WHERE key='app_id'")
        self.assert_code("database_owner", state.list_records, "note")
        path.unlink()
        self.assert_code("database_missing", state.put_record, "note", "one", {})
        self.assert_code("database_missing", self.platform.migrate)
        self.assertFalse(path.exists())

    def test_future_layout_is_rejected_without_rewriting(self):
        self.platform.migrate()
        path = self.storage.safe_path("layout.json")
        value = json.loads(path.read_text())
        value["data_layout_version"] = 999
        path.write_text(json.dumps(value))
        before = self.files()
        self.assertEqual(self.platform.status()["error_code"], "layout_incompatible")
        self.assert_code("layout_incompatible", self.platform.migrate)
        self.assertEqual(self.files(), before)

    def test_wal_mode_is_refused_before_read_can_create_sidecars(self):
        self.platform.migrate()
        path = self.storage.safe_path("apps/files/state/state.sqlite")
        with sqlite3.connect(path) as connection:
            self.assertEqual(connection.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        before = self.files()
        self.assert_code("database_incompatible", AppState(self.storage, "files").list_records, "note")
        self.assertFalse(self.platform.status()["ready"])
        self.assertEqual(self.files(), before)

    def test_backup_copies_committed_snapshot_not_uncommitted_edits(self):
        self.platform.migrate()
        state = AppState(self.storage, "files")
        record = state.put_record("note", "one", {"text": "committed"})
        path = self.storage.safe_path("apps/files/state/state.sqlite")
        external = sqlite3.connect(path, isolation_level=None)
        try:
            external.execute("BEGIN IMMEDIATE")
            external.execute("UPDATE records SET payload=? WHERE kind='note'", ('{"text":"uncommitted"}',))
            result = state.backup("exports/files.sqlite")
        finally:
            external.execute("ROLLBACK")
            external.close()
        backup = self.storage.safe_path(result["path"])
        with sqlite3.connect(backup) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(json.loads(connection.execute("SELECT payload FROM records").fetchone()[0]), record["data"])
        self.assertEqual(hashlib.sha256(backup.read_bytes()).hexdigest(), result["sha256"])
        self.assert_code("destination_exists", state.backup, "exports/files.sqlite")
        self.assert_code("unsafe_path", state.backup, self.base / "outside.sqlite")
        self.assert_code("unsafe_path", state.backup, "apps/files/state/state.sqlite")

    def test_read_only_status_does_not_change_migrated_files(self):
        self.platform.migrate()
        before = self.files()
        self.platform.status()
        self.platform.apps()
        self.platform.search("unmatched")
        self.assertEqual(self.files(), before)

    def test_second_host_rebind_reads_the_same_application_state(self):
        self.platform.migrate()
        record = AppState(self.storage, "files").put_record("note", "one", {"text": "portable"})
        destination = self.base / "second host mount"
        self.mount.rename(destination)
        rebound = register_volume(destination, self.storage.filesystem_uuid, inspector=self.inspector)
        self.assertEqual(rebound.volume_id, self.storage.volume_id)
        self.assertTrue(AppPlatform(rebound).status()["ready"])
        self.assertEqual(AppState(rebound, "files").get_record("note", "one"), record)

    def test_volume_lock_excludes_competing_application_writers(self):
        self.platform.migrate()
        state = AppState(self.storage, "files")
        with self.storage.lock():
            self.assert_code("busy", state.put_record, "note", "one", {"text": "should not write"})
        self.assertEqual(state.list_records("note"), [])


if __name__ == "__main__":
    unittest.main()
