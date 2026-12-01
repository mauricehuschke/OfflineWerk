"""Storage failure boundaries using real files, locks, and injected mount evidence."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from offlinewerk.config import load_config, save_config
from offlinewerk.errors import OfflineError
from offlinewerk.storage import Storage, register_volume, RESERVE_BYTES, _mount_fingerprint
import offlinewerk.storage as storage_module


def qualified_memory_patch():
    """Inject a synthetic supported host; never claim physical memory evidence."""
    return mock.patch('offlinewerk.memory_policy.LinuxMemoryProbe.snapshot', return_value={
        'errors': [], 'swaps': 'Filename Type Size Used Priority', 'fstab': '',
        'cmdline': '', 'resume': '0:0', 'power_state': 'freeze mem disk',
        'sleep': {'allowhibernation': 'no', 'allowhybridsleep': 'no', 'allowsuspendthenhibernate': 'no'},
        'core_limit': (0, 0), 'coredump': {'storage': 'none', 'processsizemax': '0'},
        'core_pattern': 'core', 'suid_dumpable': '0', 'zram': {},
    })


class VolumeFixture(unittest.TestCase):
    def setUp(self):
        memory = qualified_memory_patch()
        memory.start()
        self.addCleanup(memory.stop)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.mount = self.base / "external disk"
        self.mount.mkdir()
        self.info = {"filesystem_uuid": "filesystem-uuid", "fstype": "ext4",
                     "external": True, "writable": True, "free_bytes": 100 * 1024**3,
                     "total_bytes": 200 * 1024**3}
        self.missing = False
        def inspector(path):
            if self.missing:
                raise OfflineError("Datenträger fehlt.", "volume_missing")
            return copy.deepcopy(self.info)
        self.inspector = inspector
        self.storage = register_volume(self.mount, self.info["filesystem_uuid"], inspector=inspector)
        self.marker = self.storage.root / ".identity.json"
        self.identity = self.marker.read_bytes()

    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(OfflineError) as failure:
            function(*args, **kwargs)
        self.assertEqual(failure.exception.code, code)


class StorageBoundaries(VolumeFixture):
    def test_missing_mount_and_wrong_uuid_fail_before_writing(self):
        target = self.storage.root / "state/new.json"
        self.missing = True
        self.assert_code("volume_missing", self.storage.atomic_json, target, {"test": 1})
        self.assertFalse(target.exists())
        self.missing = False
        self.info["filesystem_uuid"] = "other-filesystem"
        self.assert_code("wrong_volume", self.storage.validate)
        self.assert_code("wrong_volume", register_volume, self.mount, "filesystem-uuid", inspector=self.inspector)
        self.assertEqual(self.marker.read_bytes(), self.identity)

    def test_readonly_internal_and_wrong_filesystem_are_rejected(self):
        for key, value in (("writable", False), ("external", False), ("fstype", "ntfs")):
            with self.subTest(key=key):
                previous = self.info[key]
                self.info[key] = value
                self.assert_code("volume_unavailable", self.storage.validate)
                self.assert_code("unsupported_filesystem", register_volume, self.mount,
                                 self.info["filesystem_uuid"], inspector=self.inspector)
                self.info[key] = previous

    def test_identity_schema_missing_corruption_and_wrong_volume(self):
        invalid = [b"{broken", b"[]", b"x" * 8193,
                   json.dumps({"schema_version": 2, "volume_id": self.storage.volume_id}).encode(),
                   json.dumps({"schema_version": 1, "volume_id": "wrong"}).encode()]
        for data in invalid:
            with self.subTest(data=data[:50]):
                self.marker.write_bytes(data)
                self.assert_code("volume_identity", self.storage.validate)
        self.marker.unlink()
        self.assert_code("volume_identity", self.storage.validate)
        self.marker.write_bytes(self.identity)
        self.storage.validate()

    def test_registration_rejects_bad_marker_schema_and_symlink(self):
        self.marker.write_text(json.dumps({"schema_version": 999, "volume_id": self.storage.volume_id}))
        self.assert_code("volume_identity", register_volume, self.mount, self.info["filesystem_uuid"], inspector=self.inspector)
        self.marker.unlink()
        external = self.base / "identity-copy.json"
        external.write_bytes(self.identity)
        self.marker.symlink_to(external)
        self.assert_code("unsafe_path", register_volume, self.mount, self.info["filesystem_uuid"], inspector=self.inspector)
        self.assert_code("volume_identity", self.storage.validate)

    def test_traversal_and_symbolic_links_cannot_escape_data_root(self):
        for path in ("../outside", "/etc/passwd", "state/../../outside", "state\\outside", "bad\x00path"):
            with self.subTest(path=path):
                self.assert_code("unsafe_path", self.storage.safe_path, path)
        outside = self.base / "outside"
        outside.mkdir()
        (self.storage.root / "work/link").symlink_to(outside, target_is_directory=True)
        self.assert_code("unsafe_path", self.storage.safe_path, "work/link/new.json")
        self.assert_code("unsafe_path", self.storage.atomic_json,
                         self.storage.root / "work/link/new.json", {"test": 1})
        self.assert_code("unsafe_path", self.storage.atomic_json, outside / "new.json", {"test": 1})
        self.assertEqual(list(outside.iterdir()), [])

    def test_real_kernel_flock_excludes_a_second_open_description(self):
        second = Storage(self.mount, self.storage.filesystem_uuid, self.storage.volume_id, inspector=self.inspector)
        with self.storage.lock():
            with self.assertRaises(OfflineError) as failure:
                with second.lock():
                    self.fail("A competing kernel lock must not be acquired")
            self.assertEqual(failure.exception.code, "busy")
            # A failed second lock must not release the first holder's lock.
            with self.assertRaises(OfflineError):
                with second.lock():
                    self.fail("The first lock was lost")
        with second.lock():
            second.validate()

    def test_reserve_threshold_is_inclusive_and_negative_requests_fail(self):
        required = 12345
        usage = SimpleNamespace(total=100 * 1024**3, free=required + RESERVE_BYTES)
        with mock.patch.object(storage_module.shutil, "disk_usage", return_value=usage):
            self.storage.ensure_space(required)
            usage.free -= 1
            self.assert_code("insufficient_space", self.storage.ensure_space, required)
            self.assert_code("invalid_size", self.storage.ensure_space, -1)

    def test_rebinding_preserves_identity_and_existing_library(self):
        user_file = self.storage.root / "work/keep.txt"
        user_file.write_text("existing data")
        destination = self.base / "new mount point"
        self.mount.rename(destination)
        rebound = register_volume(destination, self.storage.filesystem_uuid, inspector=self.inspector)
        self.assertEqual(rebound.volume_id, self.storage.volume_id)
        self.assertEqual((rebound.root / "work/keep.txt").read_text(), "existing data")
        self.assertEqual((rebound.root / ".identity.json").read_bytes(), self.identity)


class HostConfiguration(VolumeFixture):
    def test_recovery_write_failure_does_not_change_existing_host_binding(self):
        host = self.base / "internal/host.json"
        save_config(self.storage, host)
        before = host.read_bytes()
        with mock.patch.object(self.storage, "atomic_json", side_effect=OSError("recovery device failure")):
            with self.assertRaises(OSError):
                save_config(self.storage, host)
        self.assertEqual(host.read_bytes(), before)
        self.assertEqual(load_config(host)["volume_id"], self.storage.volume_id)

    def test_config_and_recovery_contain_only_portable_binding_fields(self):
        host = self.base / "internal/host.json"
        result = save_config(self.storage, host)
        expected = {"schema_version", "mount_path", "filesystem_uuid", "volume_id"}
        self.assertEqual(set(result), expected)
        self.assertEqual(load_config(host), result)
        recovery = json.loads((self.storage.root / "recovery/host-binding.json").read_text())
        self.assertEqual(recovery, result)
        self.assertEqual(host.stat().st_mode & 0o077, 0)

    def test_missing_invalid_and_symlink_host_config(self):
        host = self.base / "host.json"
        self.assertIsNone(load_config(host))
        cases = ["{broken", "[]", json.dumps({"schema_version": 2}),
                 json.dumps({"schema_version": 1, "mount_path": "relative", "filesystem_uuid": "uuid", "volume_id": "id"})]
        for payload in cases:
            with self.subTest(payload=payload):
                host.write_text(payload)
                self.assert_code("invalid_config", load_config, host)
        host.unlink()
        external = self.base / "separate.json"
        external.write_text("unchanged")
        host.symlink_to(external)
        self.assert_code("invalid_config", load_config, host)
        self.assert_code("unsafe_path", save_config, self.storage, host)
        self.assertEqual(external.read_text(), "unchanged")


class KernelMountFastPath(VolumeFixture):
    def mountinfo(self, *, device=None, mount_options="rw,relatime", super_options="rw", target=None, fs_type="ext4"):
        current_device = self.mount.stat().st_dev
        device = device or f"{os.major(current_device)}:{os.minor(current_device)}"
        escaped = str(target or self.mount).replace(" ", "\\040")
        return f"42 20 {device} / {escaped} {mount_options} - {fs_type} /dev/test {super_options}\n"

    def test_mountinfo_decodes_spaces_and_requires_exact_writable_device(self):
        with mock.patch.object(Path, "read_text", return_value=self.mountinfo()):
            fingerprint = _mount_fingerprint(self.mount)
        self.assertEqual(fingerprint[0], "42")
        for line, code in ((self.mountinfo(target=self.mount / "child"), "volume_missing"),
                           (self.mountinfo(device="999:999"), "volume_changed"),
                           (self.mountinfo(mount_options="ro,relatime"), "volume_unavailable"),
                           (self.mountinfo(super_options="ro"), "volume_unavailable"),
                           (self.mountinfo(fs_type="vfat"), "volume_unavailable")):
            with self.subTest(code=code, line=line), mock.patch.object(Path, "read_text", return_value=line):
                self.assert_code(code, _mount_fingerprint, self.mount)

    def test_same_kernel_instance_uses_one_full_inspection_but_rechecks_marker(self):
        native = Storage(self.mount, self.storage.filesystem_uuid, self.storage.volume_id)
        fingerprint = ("42", "1:2", "/", str(self.mount), "rw", "ext4", "/dev/test", "rw")
        with mock.patch.dict(storage_module._MOUNT_CACHE, {}, clear=True), \
             mock.patch.object(storage_module, "_mount_fingerprint", return_value=fingerprint), \
             mock.patch.object(storage_module, "inspect_mount", return_value=self.info) as inspect:
            native.validate()
            native.validate()
            self.assertEqual(inspect.call_count, 1)
            self.marker.write_text("{}")
            self.assert_code("volume_identity", native.validate)
            self.assertEqual(inspect.call_count, 1)

    def test_changed_kernel_instance_aborts_running_storage(self):
        native = Storage(self.mount, self.storage.filesystem_uuid, self.storage.volume_id)
        first = ("42", "1:2")
        second = ("43", "1:2")
        with mock.patch.dict(storage_module._MOUNT_CACHE, {}, clear=True), \
             mock.patch.object(storage_module, "_mount_fingerprint", side_effect=[first, first, second]), \
             mock.patch.object(storage_module, "inspect_mount", return_value=self.info) as inspect:
            native.validate()
            self.assert_code("volume_changed", native.validate)
            self.assertEqual(inspect.call_count, 1)

    def test_mount_change_during_full_inspection_is_never_cached(self):
        native = Storage(self.mount, self.storage.filesystem_uuid, self.storage.volume_id)
        with mock.patch.dict(storage_module._MOUNT_CACHE, {}, clear=True), \
             mock.patch.object(storage_module, "_mount_fingerprint", side_effect=[("42",), ("43",)]), \
             mock.patch.object(storage_module, "inspect_mount", return_value=self.info):
            self.assert_code("volume_changed", native.validate)
            self.assertNotIn(str(self.mount), storage_module._MOUNT_CACHE)


if __name__ == "__main__":
    unittest.main()
