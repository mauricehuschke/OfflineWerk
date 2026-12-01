#!/usr/bin/env python3
"""Configure RAM-only swap and disabled crash/hibernation dumps in an image.

Like branding, this is an explicit image-construction action, never a package
post-install action. It never invokes swapoff, swapon or a host sysctl write.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location("offlinewerk_image_boundary", Path(__file__).with_name("apply-image-branding.py"))
boundary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boundary)
MASKS = ("hibernate.target", "hybrid-sleep.target", "suspend-then-hibernate.target",
         "dphys-swapfile.service", "rpi-swap.service", "swapfile.service")
RECEIPT = "/usr/share/offlinewerk/build/memory-policy.json"


def configure(root, target, context=None, apply=False, template_root=None):
    root = Path(root).absolute()
    if root.is_symlink() or root != root.resolve():
        raise ValueError("An image root must not traverse symlinks.")
    boundary.validate_context(root, target, context)
    base = boundary.checked_path(root, "/etc/os-release", leaf_symlink=True)
    boundary.validate_base(boundary.parse_os_release(base.read_text()), target)
    if template_root is None:
        template_root = Path(__file__).resolve().parents[1] / "packaging/image-policy"
        if not template_root.is_dir():
            template_root = Path(__file__).resolve().parents[1] / "image-policy"
    template_root = Path(template_root)
    paths = sorted(path for path in template_root.rglob("*") if path.is_file())
    if not paths or any(path.is_symlink() for path in paths):
        raise ValueError("The complete regular memory-policy template set is required.")
    changes = []
    for path in paths:
        relative = path.relative_to(template_root).as_posix()
        destination = boundary.checked_path(root, "/" + relative)
        changes.append((destination, path.read_bytes()))
    fstab = boundary.checked_path(root, "/etc/fstab")
    removed, lines = 0, []
    if fstab.exists():
        for line in fstab.read_text().splitlines():
            fields = line.strip().split()
            if len(fields) >= 3 and not fields[0].startswith("#") and fields[2] == "swap":
                # This is the disposable vendor/image filesystem, not a user
                # installation. Preserve the old line visibly for review.
                line = "# OfflineWerk disabled image swap: " + line
                removed += 1
            lines.append(line)
        changes.append((fstab, ("\n".join(lines) + "\n").encode()))
    cmdline = None
    if target == "raspberrypi-arm64":
        cmdline = boundary.checked_path(root, "/boot/firmware/cmdline.txt")
        if not cmdline.is_file():
            raise ValueError("The Pi boot command line is missing.")
        words = [word for word in cmdline.read_text().split() if not word.startswith(("resume=", "resume_offset=")) and word != "noresume"]
        changes.append((cmdline, (" ".join([*words, "noresume"]) + "\n").encode()))
    masks = []
    for name in MASKS:
        parent = boundary.checked_path(root, "/etc/systemd/system")
        path = parent / name
        if path.exists() or path.is_symlink():
            if not path.is_symlink() or os.readlink(path) != "/dev/null":
                raise ValueError("Refusing to overwrite an existing image service override: " + name)
        masks.append(path)
    receipt = {"schema_version": 1, "policy_version": 1, "product": "OfflineWerk OS", "target": target,
               "scope": "image-configuration-only", "status": "configured" if apply else "planned",
               "runtime_validated": False, "hardware_validated": False,
               "swap_policy": "zram-without-persistent-writeback", "hibernation": "disabled",
               "crash_dump_storage": "disabled", "source_fstab_swap_entries_disabled": removed,
               "host_swap_commands_executed": False,
               "configuration": [{"path": "/" + path.relative_to(root).as_posix(), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)} for path, data in changes],
               "masked_units": list(MASKS), "runtime_guard": "offlinewerk.memory_policy.require_private_memory",
               "administrator_memory_access_prevented": False}
    if apply:
        for path, data in changes:
            boundary.atomic_write(path, data)
        for path in masks:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.is_symlink():
                path.symlink_to("/dev/null")
        boundary.atomic_write(boundary.checked_path(root, RECEIPT), (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode())
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/"))
    parser.add_argument("--target", choices=boundary.TARGET_CONTEXT, required=True)
    parser.add_argument("--image-context", choices=set(boundary.TARGET_CONTEXT.values()))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(configure(args.root, args.target, args.image_context, args.apply), sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError) as error:
        print("OfflineWerk image memory policy: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
