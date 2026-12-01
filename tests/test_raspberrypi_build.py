"""Pi build contracts; no mounts, root operations, downloads or OS installation."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load("raspberrypi_builder", "scripts/build-raspberry-pi.py")
firstboot = load("raspberrypi_firstboot", "scripts/platforms/raspberrypi/firstboot.py")


class RaspberryPiBuildTests(unittest.TestCase):
    def test_plan_needs_no_privileges_subprocesses_or_writes(self):
        with mock.patch.object(builder, "build") as build, mock.patch.object(builder, "run") as run, mock.patch("builtins.print"):
            self.assertEqual(builder.main(["--plan"]), 0)
        build.assert_not_called()
        run.assert_not_called()
        profile = builder.load_profile(builder.DEFAULT_PROFILE)
        self.assertEqual(profile["models"], ["Raspberry Pi 4 Model B", "Raspberry Pi 5"])
        self.assertEqual(profile["architecture"], "arm64")
        self.assertFalse(profile["hardware_validated"])
        self.assertIn("2026-11-30", profile["base_source"]["url"])

    def test_unpinned_or_unreviewed_board_profile_is_rejected(self):
        original = builder.load_profile(builder.DEFAULT_PROFILE)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "profile.json"
            for change in ("url", "sha256", "models"):
                profile = copy.deepcopy(original)
                if change == "url":
                    profile["base_source"][change] = "https://downloads.raspberrypi.com/raspios_lite_arm64_latest"
                elif change == "sha256":
                    profile["base_source"][change] = "latest"
                else:
                    profile[change] = ["All ARM computers"]
                path.write_text(json.dumps(profile))
                with self.assertRaises(ValueError):
                    builder.load_profile(path)

    def table(self):
        return {"partitiontable": {"label": "dos", "sectorsize": 512, "id": "0xabcdef12",
                "partitions": [{"node": "image1", "start": 8192, "size": 1048576, "type": "c"},
                               {"node": "image2", "start": 1056768, "size": 4000000, "type": "83"}]}}

    def test_partition_guard_refuses_other_layouts_and_overlaps(self):
        table = self.table()
        self.assertEqual(builder.partition_layout(table, 3 * builder.GIB)[2], "abcdef12")
        invalid = copy.deepcopy(table)
        invalid["partitiontable"]["partitions"][1]["start"] = 100000
        with self.assertRaises(ValueError):
            builder.partition_layout(invalid, 3 * builder.GIB)
        invalid = copy.deepcopy(table)
        invalid["partitiontable"]["partitions"].append(dict(invalid["partitiontable"]["partitions"][1]))
        with self.assertRaises(ValueError):
            builder.partition_layout(invalid, 3 * builder.GIB)
        with self.assertRaises(ValueError):
            builder.partition_layout(table, 2 * builder.GIB)

    def test_nonempty_and_symlink_paths_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            deb = root / "input.deb"
            deb.write_bytes(b"not installed by this test")
            work = root / "work"
            work.mkdir()
            marker = work / "keep.txt"
            marker.write_text("unchanged")
            with self.assertRaises(ValueError):
                builder.prepare_paths(work, root / "out", deb)
            self.assertEqual(marker.read_text(), "unchanged")
            link = root / "link"
            link.symlink_to(work, target_is_directory=True)
            with self.assertRaises(ValueError):
                builder.prepare_paths(link, root / "out", deb)

    def test_native_architecture_is_required_before_any_image_mutation(self):
        with mock.patch.object(builder.os, "getuid", return_value=0), mock.patch.object(builder.shutil, "which", return_value="/bin/tool"), mock.patch.object(builder, "run", return_value=subprocess.CompletedProcess([], 0, stdout="amd64\n")):
            with self.assertRaisesRegex(ValueError, "nativen arm64"):
                builder.host_preflight()

    def test_firstboot_rejects_reserved_names_and_empty_or_locked_passwords(self):
        for name in ("root", "nobody", "Admin", "-option", "a/b", "", "x" * 32):
            self.assertFalse(firstboot.valid_username(name))
        self.assertTrue(firstboot.valid_username("moe-pi"))
        with tempfile.TemporaryDirectory() as temp:
            shadow = Path(temp) / "shadow"
            for password in ("", "!", "*", "!$y$locked"):
                shadow.write_text(f"moe:{password}:0:0:99999:7:::\n")
                self.assertFalse(firstboot.password_is_set("moe", shadow))
            shadow.write_text("moe:$y$chosen-on-device:0:0:99999:7:::\n")
            self.assertTrue(firstboot.password_is_set("moe", shadow))

    def test_firstboot_group_name_is_rejected_before_pending_is_written(self):
        with tempfile.TemporaryDirectory() as temp:
            pending = Path(temp) / "pending.json"
            answers = iter(["video", "moe"])

            def answer(prompt):
                self.assertFalse(pending.exists())
                return next(answers)

            def group(name):
                if name == "video":
                    return object()
                raise KeyError(name)

            with mock.patch.object(firstboot, "PENDING", pending), mock.patch.object(firstboot.pwd, "getpwnam", side_effect=KeyError), mock.patch.object(firstboot.grp, "getgrnam", side_effect=group), mock.patch("builtins.input", side_effect=answer) as inputs, mock.patch("builtins.print"), mock.patch.object(firstboot.subprocess, "run") as commands:
                self.assertEqual(firstboot.choose_username(), "moe")
            self.assertEqual(inputs.call_count, 2)
            self.assertEqual(json.loads(pending.read_text()), {"username": "moe"})
            commands.assert_not_called()

    def test_firstboot_pending_group_collision_can_be_reselected_without_deleting_group(self):
        for collision in ("sudo", "partly-created"):
            with self.subTest(collision=collision), tempfile.TemporaryDirectory() as temp:
                pending = Path(temp) / "pending.json"
                pending.write_text(json.dumps({"username": collision}))
                groups = {collision}

                def group(name):
                    if name in groups:
                        return object()
                    raise KeyError(name)

                with mock.patch.object(firstboot, "PENDING", pending), mock.patch.object(firstboot.pwd, "getpwnam", side_effect=KeyError), mock.patch.object(firstboot.grp, "getgrnam", side_effect=group), mock.patch("builtins.input", return_value="moe") as inputs, mock.patch("builtins.print"), mock.patch.object(firstboot.subprocess, "run") as commands:
                    self.assertEqual(firstboot.choose_username(), "moe")
                inputs.assert_called_once()
                self.assertEqual(json.loads(pending.read_text()), {"username": "moe"})
                self.assertEqual(groups, {collision})
                commands.assert_not_called()

    def test_identity_cleanup_removes_keys_and_keeps_offline_configuration(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for directory in ("etc/ssh", "etc/NetworkManager/system-connections", "var/lib/dbus", "var/lib/systemd", "var/lib/cloud", "var/log", "boot/firmware", "root/.ssh", "var/lib/offlinewerk"):
                (root / directory).mkdir(parents=True, exist_ok=True)
            for name in ("etc/ssh/ssh_host_ed25519_key", "var/lib/systemd/random-seed", "var/lib/dbus/machine-id", "etc/machine-id", "boot/firmware/user-data", "root/.ssh/authorized_keys"):
                (root / name).write_text("must not be distributed")
            (root / "var/lib/offlinewerk/comaps-installed.json").write_text("receipt")
            builder.cleanup_identity(root)
            self.assertEqual((root / "etc/machine-id").read_text(), "uninitialized\n")
            self.assertFalse(list((root / "etc/ssh").glob("ssh_host_*")))
            self.assertFalse((root / "root/.ssh").exists())
            self.assertFalse((root / "boot/firmware/user-data").exists())
            self.assertEqual((root / "var/lib/offlinewerk/comaps-installed.json").read_text(), "receipt")

    def test_bootstrap_embeds_runtime_and_does_not_defer_download_to_user(self):
        script = (ROOT / "scripts/platforms/raspberrypi/customize.sh").read_text()
        self.assertIn("comaps-arm64.json --apply", script)
        self.assertIn("collect-apt-sources.py --output", script)
        self.assertIn("MODULES=most", script)
        self.assertIn("systemctl --root=/ mask ssh.service", script)
        self.assertIn("ConditionPathExists=/var/lib/offlinewerk/firstboot-complete", script)
        self.assertNotIn("NOPASSWD:", script)
        packages = [x for x in (ROOT / "profiles/raspberrypi-arm64.packages").read_text().splitlines() if x and not x.startswith("#")]
        self.assertEqual(len(packages), len(set(packages)))
        for name in packages:
            self.assertRegex(name, r"^[a-z0-9][a-z0-9+.-]*$")
        for name in ("task-xfce-desktop", "flatpak", "ostree", "kiwix-tools", "rclone", "restic", "qmapshack"):
            self.assertIn(name, packages)

    @unittest.skipUnless(shutil.which("systemd-analyze"), "systemd-analyze not available")
    def test_firstboot_unit_syntax(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "offlinewerk-firstboot.service"
            unit = (ROOT / "scripts/platforms/raspberrypi/offlinewerk-firstboot.service").read_text()
            path.write_text(unit.replace("/usr/lib/offlinewerk/raspberrypi-firstboot", str(ROOT / "scripts/platforms/raspberrypi/firstboot.py")))
            result = subprocess.run(["systemd-analyze", "verify", "--man=no", path], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
