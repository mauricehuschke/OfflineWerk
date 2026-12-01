"""Pinned runtime and mutable-reader/immutable-archive integration boundaries."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from test_storage import VolumeFixture
from offlinewerk.errors import OfflineError
from offlinewerk import navigation


class NavigationProfile(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.profile = navigation.load_profile()
        self.first = self.create_snapshot("261122", "first")

    def create_snapshot(self, version, suffix):
        relative = f"maps/comaps/{version}-{suffix}"
        path = self.storage.safe_path(relative)
        path.mkdir(parents=True)
        files = []
        for name in ("World.mwm", "WorldCoasts.mwm", "Berlin.mwm"):
            data = (suffix + name).encode()
            (path / name).write_bytes(data)
            files.append({"filename": name, "size_bytes": len(data)})
        (path / "countries.txt").write_text(json.dumps({"v": int(version), "map_series": self.profile["map_series"]}))
        (path / "countries.txt.sig").write_bytes(b"signature fixture")
        (path / "verification.json").write_text(json.dumps({"files": files}))
        return {"series": self.profile["map_series"], "version": int(version), "active_path": relative, "ready": True}

    def test_map_links_are_readonly_granted_and_personal_paths_are_separate(self):
        profile, env, writable, snapshot, grants = navigation.prepare_profile(self.storage, self.first)
        self.assertEqual((writable / "261122/Berlin.mwm").read_bytes(), b"firstBerlin.mwm")
        self.assertTrue((writable / "261122/Berlin.mwm").is_symlink())
        self.assertEqual((writable / "countries.txt").read_bytes(), (snapshot / "countries.txt").read_bytes())
        with mock.patch.object(navigation.shutil, "which", return_value="/usr/bin/flatpak"):
            command = navigation.flatpak_command(profile, env, writable, snapshot, grants)
        self.assertIn("--unshare=network", command)
        self.assertIn("--nofilesystem=host:reset", command)
        self.assertIn(f"--filesystem={snapshot}:ro", command)
        self.assertNotIn(f"--filesystem={self.storage.root}:rw", command)
        self.assertFalse(any("cloud" in argument for argument in command))
        for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "TMPDIR", "MWM_WRITABLE_DIR"):
            self.assertIn(f"--env={key}={env[key]}", command)

    def test_switch_and_rollback_preserve_bookmarks_and_retire_old_links(self):
        _, env, writable, _, _ = navigation.prepare_profile(self.storage, self.first)
        bookmarks = Path(env["XDG_CONFIG_HOME"]) / "CoMaps/bookmarks"
        bookmarks.mkdir(parents=True)
        (bookmarks / "my-route.kml").write_text("personal route")
        (writable / "bookmarks_metadata.json").write_text("personal metadata")
        second = self.create_snapshot("261129", "second")
        navigation.prepare_profile(self.storage, second)
        self.assertFalse((writable / "261122").exists())
        self.assertTrue((writable / "261129").is_dir())
        navigation.prepare_profile(self.storage, self.first)
        self.assertFalse((writable / "261129").exists())
        self.assertEqual((writable / "261122/Berlin.mwm").read_bytes(), b"firstBerlin.mwm")
        self.assertEqual((bookmarks / "my-route.kml").read_text(), "personal route")
        self.assertEqual((writable / "bookmarks_metadata.json").read_text(), "personal metadata")
        self.assertEqual(len(list(self.storage.safe_path("state/apps/comaps/retired").iterdir())), 2)

    def test_interrupted_profile_preparation_recovers_without_deleting_maps(self):
        with mock.patch.object(navigation, "_copy_metadata", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                navigation.prepare_profile(self.storage, self.first)
        profile, env, writable, snapshot, grants = navigation.prepare_profile(self.storage, self.first)
        self.assertTrue((writable / "261122/World.mwm").is_symlink())
        self.assertTrue((snapshot / "World.mwm").is_file())
        binding = json.loads(self.storage.safe_path("state/apps/comaps/profile-binding.json").read_text())
        self.assertNotIn("pending", binding)

    def test_foreign_profile_map_and_older_than_app_base_are_rejected(self):
        _, _, writable, _, _ = navigation.prepare_profile(self.storage, self.first)
        foreign = writable / "261120"
        foreign.mkdir()
        (foreign / "keep.txt").write_text("keep")
        with self.assertRaises(OfflineError) as failure:
            navigation.prepare_profile(self.storage, self.first)
        self.assertEqual(failure.exception.code, "profile_conflict")
        self.assertEqual((foreign / "keep.txt").read_text(), "keep")
        with self.assertRaises(OfflineError) as failure:
            navigation.prepare_profile(self.storage, {**self.first, "version": self.profile["base_map_version"] - 1})
        self.assertEqual(failure.exception.code, "map_incompatible")

    def test_missing_world_file_refuses_profile(self):
        self.storage.safe_path(self.first["active_path"] + "/WorldCoasts.mwm").unlink()
        with self.assertRaises(OfflineError) as failure:
            navigation.prepare_profile(self.storage, self.first)
        self.assertEqual(failure.exception.code, "world_incomplete")

    def test_runtime_checks_real_deployed_commits_not_only_install_receipt(self):
        expected = [self.profile["ostree_commit"], *[p["ostree_commit"] for p in self.profile["runtime_components"]]]
        with mock.patch.object(navigation.shutil, "which", return_value="/usr/bin/flatpak"), \
             mock.patch.object(navigation.subprocess, "run", side_effect=[SimpleNamespace(returncode=0, stdout=x) for x in expected]):
            result = navigation.runtime_status(force=True)
        self.assertTrue(result["compatible"])
        with mock.patch.object(navigation.shutil, "which", return_value="/usr/bin/flatpak"), \
             mock.patch.object(navigation.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="0" * 64)):
            result = navigation.runtime_status(force=True)
        self.assertTrue(result["available"])
        self.assertFalse(result["compatible"])
        self.assertNotEqual(result["commit"], result["expected_commit"])
        navigation._PROBE_CACHE = None
