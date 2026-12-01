"""Running-host and staged-image memory policy, without altering host swap."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from offlinewerk.errors import OfflineError
from offlinewerk import memory_policy

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("image_memory_policy", ROOT / "scripts/apply-memory-policy.py")
image_policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image_policy)


def qualified_snapshot():
    return {"errors": [], "swaps": "Filename\tType\tSize\tUsed\tPriority", "fstab": "",
            "resume": "0:0", "power_state": "freeze mem disk", "cmdline": "quiet noresume",
            "sleep": {"allowhibernation": "no", "allowhybridsleep": "no", "allowsuspendthenhibernate": "no"},
            "core_limit": (0, 0), "core_pattern": "|/bin/false", "suid_dumpable": "0",
            "coredump": {"storage": "none", "processsizemax": "0"}, "zram": {}}


class Probe:
    def __init__(self, value):
        self.value = value

    def snapshot(self):
        return self.value


class MemoryPolicyTests(unittest.TestCase):
    def inspect(self, value):
        return memory_policy.status(probe=Probe(value))

    def test_no_swap_and_verified_zram_are_supported(self):
        value = qualified_snapshot()
        self.assertTrue(memory_policy.require_private_memory(probe=Probe(value))["qualified"])
        value["swaps"] += "\n/dev/zram0 partition 1048576 0 100"
        value["zram"] = {"/dev/zram0": {"verified_block_device": True, "backing_device": "none"}}
        self.assertTrue(self.inspect(value)["qualified"])

    def test_persistent_swap_and_zram_writeback_block_secrets(self):
        for name in ("/swapfile", "/dev/sda2", "/dev/mapper/encrypted-swap", "/dev/disk/by-uuid/x"):
            with self.subTest(name=name):
                value = qualified_snapshot()
                value["swaps"] += "\n" + name + " partition 1048576 0 -2"
                with self.assertRaises(OfflineError) as raised:
                    memory_policy.require_private_memory(probe=Probe(value))
                self.assertEqual(raised.exception.code, "memory_policy_unqualified")
                self.assertIn("persistent_swap", [item["code"] for item in self.inspect(value)["reasons"]])
        for backing, verified in (("/dev/sda3", True), (None, True), ("none", False)):
            value = qualified_snapshot()
            value["swaps"] += "\n/dev/zram0 partition 1048576 0 100"
            value["zram"] = {"/dev/zram0": {"verified_block_device": verified, "backing_device": backing}}
            self.assertFalse(self.inspect(value)["qualified"])

    def test_resume_crash_handler_and_missing_policy_fail_closed(self):
        cases = [("resume", "8:2"), ("cmdline", "quiet resume=UUID=secret"), ("core_limit", (0, -1)),
                 ("core_pattern", "|/usr/local/bin/unknown-handler"), ("suid_dumpable", "2"),
                 ("coredump", {"storage": "none", "processsizemax": "1G"}), ("sleep", {}),
                 ("errors", ["swaps"]), ("swaps", "garbage"), ("fstab", "/swap none swap defaults 0 0"),
                 ("fstab", "/swap none swap")]
        for key, changed in cases:
            with self.subTest(key=key, changed=changed):
                value = qualified_snapshot()
                value[key] = changed
                self.assertFalse(self.inspect(value)["qualified"])

    def test_systemd_core_pipe_is_supported_only_with_disabled_processing(self):
        value = qualified_snapshot()
        value["core_pattern"] = "|/usr/lib/systemd/systemd-coredump %P %u %g %s %t %c %h"
        self.assertTrue(self.inspect(value)["qualified"])
        value["coredump"]["storage"] = "external"
        self.assertFalse(self.inspect(value)["qualified"])

    def test_configuration_dropin_precedence_and_masking_are_effective(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dirs = [root / name for name in ("etc", "run", "usr-local", "usr")]
            for directory in dirs:
                (directory / "sleep.conf.d").mkdir(parents=True)
            (dirs[3] / "sleep.conf").write_text("[Sleep]\nAllowHibernation=yes\n")
            (dirs[3] / "sleep.conf.d/90-policy.conf").write_text("[Sleep]\nAllowHibernation=yes\n")
            (dirs[0] / "sleep.conf.d/90-policy.conf").write_text("[Sleep]\nAllowHibernation=no\n")
            (dirs[3] / "sleep.conf.d/99-vendor.conf").write_text("[Sleep]\nAllowHibernation=yes\n")
            settings = memory_policy.effective_configuration("sleep.conf", "Sleep", roots=dirs)
            self.assertEqual(settings["allowhibernation"], "yes")
            (dirs[0] / "sleep.conf.d/99-vendor.conf").symlink_to("/dev/null")
            settings = memory_policy.effective_configuration("sleep.conf", "Sleep", roots=dirs)
            self.assertEqual(settings["allowhibernation"], "no")

    def test_probe_failure_never_unblocks(self):
        probe = mock.Mock()
        probe.snapshot.side_effect = PermissionError("restricted")
        self.assertFalse(memory_policy.status(probe=probe)["qualified"])

    def test_direct_process_hardener_sets_limits_in_child_only(self):
        script = "from offlinewerk.memory_policy import harden_process; import resource; harden_process(); assert resource.getrlimit(resource.RLIMIT_CORE)==(0,0)"
        run = subprocess.run(["python3", "-c", script], capture_output=True, text=True,
                             env=dict(os.environ, PYTHONPATH=str(ROOT / "src")))
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_every_shipped_service_has_zero_core_limit(self):
        paths = [*ROOT.joinpath("packaging/systemd").rglob("*.service"), ROOT / "scripts/platforms/raspberrypi/offlinewerk-firstboot.service"]
        for path in paths:
            self.assertIn("LimitCORE=0", path.read_text(), str(path))


class ImageMemoryPolicyTests(unittest.TestCase):
    def image_root(self, root):
        (root / "etc").mkdir()
        (root / "etc/os-release").write_text('ID=debian\nVERSION_ID="13"\nVERSION_CODENAME=trixie\n')
        (root / "etc/fstab").write_text("UUID=system / ext4 defaults 0 1\n/swapfile none swap sw 0 0\n")

    def test_image_policy_applies_only_to_staged_root_and_records_no_runtime_pass(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.image_root(root)
            with mock.patch.object(subprocess, "run") as commands:
                planned = image_policy.configure(root, "pc-amd64")
                self.assertEqual(planned["status"], "planned")
                self.assertFalse((root / "etc/systemd").exists())
                receipt = image_policy.configure(root, "pc-amd64", apply=True)
            commands.assert_not_called()
            self.assertEqual(receipt["status"], "configured")
            self.assertFalse(receipt["runtime_validated"])
            self.assertFalse(receipt["hardware_validated"])
            self.assertIn("# OfflineWerk disabled image swap:", (root / "etc/fstab").read_text())
            self.assertIn("UUID=system / ext4", (root / "etc/fstab").read_text())
            self.assertEqual(os.readlink(root / "etc/systemd/system/hibernate.target"), "/dev/null")
            self.assertEqual(json.loads((root / image_policy.RECEIPT.lstrip("/")).read_text()), receipt)
            again = image_policy.configure(root, "pc-amd64", apply=True)
            self.assertEqual(again["source_fstab_swap_entries_disabled"], 0)

    def test_host_root_and_escaping_image_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            image_policy.configure(Path("/"), "pc-amd64", apply=True)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.image_root(root)
            (root / "etc/systemd").symlink_to("/tmp")
            with self.assertRaises(ValueError):
                image_policy.configure(root, "pc-amd64", apply=True)


if __name__ == "__main__":
    unittest.main()
