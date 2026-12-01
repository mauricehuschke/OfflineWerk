"""Mock Linux loop ioctls/sysfs; never create or modify real device nodes."""
from __future__ import annotations

from contextlib import contextmanager, ExitStack
import errno
import importlib.util
import os
from pathlib import Path
import stat
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pi_loop_builder", ROOT / "scripts/build-raspberry-pi.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def make_sysfs(root, numbers=(4, 5)):
    (root / "class/block").mkdir(parents=True)
    (root / "class/misc").mkdir()
    control = root / "devices/virtual/misc/loop-control"
    control.mkdir(parents=True)
    (control / "dev").write_text("10:237\n")
    (root / "class/misc/loop-control").symlink_to(control)
    for number in numbers:
        loop = root / f"devices/virtual/block/loop{number}"
        loop.mkdir(parents=True)
        (loop / "dev").write_text(f"7:{number}\n")
        (root / f"class/block/loop{number}").symlink_to(loop)
        for partition, minor in ((1, 41), (2, 42)):
            child = loop / f"loop{number}p{partition}"
            child.mkdir()
            (child / "dev").write_text(f"259:{minor}\n")
            (child / "partition").write_text(f"{partition}\n")
            (root / f"class/block/loop{number}p{partition}").symlink_to(child)


class ImageLoopTests(unittest.TestCase):
    @contextmanager
    def kernel(self, *, busy_first=False, foreign_backing=False):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = root / "image.img"
            raw.write_bytes(b"mock image")
            raw_stat = raw.stat()
            sysfs = root / "sys"
            devices = root / "dev"
            devices.mkdir()
            make_sysfs(sysfs)
            state = SimpleNamespace(raw=raw, sysfs=sysfs, devices=devices, configured=[], cleared=[],
                                    closed=[], nodes=[], removed=[], attempts=0)

            def open_device(path, flags):
                path = Path(path)
                if path == raw:
                    return 10
                if path == devices / "loop-control":
                    return 11
                return 1000 + int(path.name[4:])

            def fstat(descriptor):
                if descriptor == 10:
                    return raw_stat
                if descriptor == 11:
                    return SimpleNamespace(st_mode=stat.S_IFCHR | 0o600, st_rdev=os.makedev(10, 237))
                return SimpleNamespace(st_mode=stat.S_IFBLK | 0o600, st_rdev=os.makedev(7, descriptor - 1000))

            def ioctl(descriptor, request, value=0, mutate=False):
                if request == builder.LOOP_CTL_GET_FREE:
                    self.assertEqual(descriptor, 11)
                    state.attempts += 1
                    return 5 if busy_first and state.attempts > 1 else 4
                if request == builder.LOOP_CONFIGURE:
                    self.assertEqual(len(value), 304)
                    self.assertEqual(struct.unpack_from("=II", value), (10, 512))
                    fields = builder.LOOP_INFO64.unpack_from(value, 8)
                    if busy_first and descriptor == 1004:
                        raise OSError(errno.EBUSY, "other owner claimed the candidate")
                    state.configured.append((descriptor, fields[8]))
                    return 0
                if request == builder.LOOP_GET_STATUS64:
                    value[:] = builder.LOOP_INFO64.pack(
                        builder.kernel_encoded_device(raw_stat.st_dev), raw_stat.st_ino + int(foreign_backing),
                        0, 0, 0, descriptor - 1000, 0, 0, 12, b"", b"", b"", 0, 0)
                    return 0
                if request == builder.LOOP_CLR_FD:
                    state.cleared.append(descriptor)
                    return 0
                raise AssertionError(f"unexpected ioctl {request}")

            def node(path, kind, number, created):
                state.nodes.append((path, kind, number))
                created.append((path, 1, len(state.nodes), kind, number))

            with ExitStack() as stack:
                stack.enter_context(mock.patch.object(builder, "SYSFS", sysfs))
                stack.enter_context(mock.patch.object(builder, "DEVICE_ROOT", devices))
                stack.enter_context(mock.patch.object(builder.os, "open", side_effect=open_device))
                stack.enter_context(mock.patch.object(builder.os, "fstat", side_effect=fstat))
                stack.enter_context(mock.patch.object(builder.os, "close", side_effect=state.closed.append))
                stack.enter_context(mock.patch.object(builder.fcntl, "ioctl", side_effect=ioctl))
                stack.enter_context(mock.patch.object(builder, "checked_device_node", side_effect=node))
                stack.enter_context(mock.patch.object(builder, "remove_created_device_nodes", side_effect=lambda entries: state.removed.extend(entries)))
                yield state

    def test_allocator_owns_exact_backing_and_partitions_without_udev(self):
        with self.kernel() as state:
            with builder.allocate_image_loop(state.raw) as loop:
                self.assertEqual(str(loop), str(state.devices / "loop4"))
                devices = builder.ensure_partition_nodes(loop, state.raw)
                self.assertEqual(devices, (state.devices / "loop4p1", state.devices / "loop4p2"))
                self.assertFalse(state.cleared)
            self.assertEqual(state.configured, [(1004, builder.LO_FLAGS_AUTOCLEAR | builder.LO_FLAGS_PARTSCAN)])
            self.assertEqual(state.cleared, [1004])
            self.assertEqual(set(state.closed), {10, 11, 1004})
            self.assertEqual([(x[0].name, x[2]) for x in state.nodes[-2:]],
                             [("loop4p1", os.makedev(259, 41)), ("loop4p2", os.makedev(259, 42))])

    def test_allocation_race_never_detaches_competing_loop_mapping(self):
        with self.kernel(busy_first=True) as state:
            with builder.allocate_image_loop(state.raw) as loop:
                self.assertEqual(loop.path.name, "loop5")
            self.assertEqual(state.cleared, [1005])
            self.assertNotIn("loop4", [entry[0].name for entry in state.removed])

    def test_foreign_backing_is_never_yielded_or_explicitly_detached(self):
        with self.kernel(foreign_backing=True) as state:
            with self.assertRaisesRegex(ValueError, "Kernel-Loopzuordnung"):
                with builder.allocate_image_loop(state.raw):
                    self.fail("foreign backing must not be yielded")
            self.assertEqual(state.cleared, [])

    def test_foreign_partition_is_rejected_before_creating_either_partition_node(self):
        with self.kernel() as state:
            child = state.sysfs / "class/block/loop4p2"
            child.unlink()
            child.symlink_to(state.sysfs / "devices/virtual/block/loop5/loop5p2")
            with builder.allocate_image_loop(state.raw) as loop:
                before = len(state.nodes)
                with self.assertRaisesRegex(ValueError, "Partitionsknoten gehört nicht"):
                    builder.ensure_partition_nodes(loop, state.raw)
                self.assertEqual(len(state.nodes), before)

    def test_existing_regular_file_and_symlink_are_never_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            existing = Path(temp) / "loop4"
            existing.write_text("keep")
            symlink = Path(temp) / "loop4p1"
            symlink.symlink_to(existing)
            with mock.patch.object(builder.os, "mknod") as create:
                for path in (existing, symlink):
                    with self.assertRaises(ValueError):
                        builder.checked_device_node(path, stat.S_IFBLK, os.makedev(7, 4), [])
            create.assert_not_called()
            self.assertEqual(existing.read_text(), "keep")
            self.assertTrue(symlink.is_symlink())

    def test_node_creation_records_identity_and_cleanup_preserves_replacement(self):
        path = Path("/mock-dev/loop4p1")
        number = os.makedev(259, 41)
        info = SimpleNamespace(st_mode=stat.S_IFBLK | 0o600, st_rdev=number, st_dev=12, st_ino=34)
        created = []
        with mock.patch.object(Path, "lstat", side_effect=[FileNotFoundError(), info]), mock.patch.object(builder.os, "mknod") as create:
            builder.checked_device_node(path, stat.S_IFBLK, number, created)
        create.assert_called_once_with(path, stat.S_IFBLK | 0o600, number)
        self.assertEqual(created, [(path, 12, 34, stat.S_IFBLK, number)])
        replacement = SimpleNamespace(st_mode=info.st_mode, st_rdev=number, st_dev=12, st_ino=35)
        with mock.patch.object(Path, "lstat", return_value=replacement), mock.patch.object(Path, "unlink") as remove:
            builder.remove_created_device_nodes(created)
        remove.assert_not_called()
        with mock.patch.object(Path, "lstat", return_value=info), mock.patch.object(Path, "unlink") as remove:
            builder.remove_created_device_nodes(created)
        remove.assert_called_once()


if __name__ == "__main__":
    unittest.main()
