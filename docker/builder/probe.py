#!/usr/bin/env python3
"""Exercise real container prerequisites using only an owned 128-MiB test image.

The entrypoint invokes this in a private mount namespace. No host disk or
pre-existing loop mapping is selected or formatted. This is not a boot test.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import stat
import subprocess
import uuid


def run(argv, *, input=None):
    print("+ " + " ".join(map(str, argv)), flush=True)
    subprocess.run(list(map(str, argv)), input=input, text=True, check=True, stdin=None if input is not None else subprocess.DEVNULL)


def writable_cgroup():
    root = Path("/sys/fs/cgroup")
    if not (root / "cgroup.controllers").is_file():
        raise ValueError("Das Pi-Ziel benötigt eine private cgroup-v2-Sicht.")
    child = root / ("offlinewerk-probe-" + uuid.uuid4().hex[:12])
    try:
        child.mkdir()
        child.rmdir()
    except OSError as exc:
        raise ValueError("cgroup v2 ist nicht beschreibbar. Privilegierten rootful Docker-Container verwenden; keine Host-cgroups einhängen.") from exc


def probe(source, work, target):
    if os.getuid() != 0:
        raise ValueError("Die Containerprobe benötigt root und den vorgesehenen privilegierten Container.")
    if Path("/proc/self/ns/mnt").readlink() == Path("/proc/1/ns/mnt").readlink():
        raise ValueError("Die Containerprobe muss in einer eigenen privaten Mount-Namespace laufen.")
    if work.exists() or work.is_symlink() or not work.is_absolute():
        raise ValueError("Die Probe benötigt ein neues eigenes Arbeitsverzeichnis.")
    if any(p.is_symlink() for p in work.parents):
        raise ValueError("Symlink im Probe-Arbeitsverzeichnis.")
    work.mkdir(mode=0o700)
    mounted = []
    complete = False
    spec = importlib.util.spec_from_file_location("pi_loop", source / "scripts/build-raspberry-pi.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if target == "raspberrypi-arm64":
        writable_cgroup()
    raw = work / "probe.img"
    with raw.open("xb") as handle:
        handle.truncate(128 * 1024**2)
    run(["sfdisk", "--no-reread", "--no-tell-kernel", raw], input="label: dos\nunit: sectors\n\nstart=2048,size=131072,type=c\nstart=133120,size=126976,type=83\n")
    try:
        with module.allocate_image_loop(raw, partscan=True) as loop:
            boot_device, root_device = module.ensure_partition_nodes(loop, raw)
            # The allocator verifies backing inode/device before these commands.
            run(["mkfs.vfat", "-F", "32", boot_device])
            run(["mkfs.ext4", "-F", "-q", root_device])
            root = work / "root"
            root.mkdir()
            try:
                run(["mount", root_device, root])
                mounted.append(root)
                for name in ("bin", "usr/lib", "etc", "dev", "proc", "sys", "run", "tmp", "boot"):
                    (root / name).mkdir(parents=True, exist_ok=True)
                (root / "tmp").chmod(0o1777)
                run(["mount", boot_device, root / "boot"])
                mounted.append(root / "boot")
                (root / "boot/probe.txt").write_text("OfflineWerk owned FAT32 probe\n")
                shutil.copyfile(shutil.which("busybox") or "/bin/busybox", root / "bin/busybox")
                (root / "bin/busybox").chmod(0o755)
                (root / "etc/os-release").write_text('ID=debian\nVERSION_CODENAME=trixie\nPRETTY_NAME="OfflineWerk build probe"\n')
                os.mknod(root / "dev/null", stat.S_IFCHR | 0o666, os.makedev(1, 3))
                os.chown(root / "tmp", 1, 1)
                os.chown(root / "tmp", 0, 0)
                (root / "etc/probe-link").symlink_to("os-release")
                os.link(root / "etc/os-release", root / "etc/probe-hardlink")
                run(["chroot", root, "/bin/busybox", "true"])
                if target == "raspberrypi-arm64":
                    run(["systemd-nspawn", "--quiet", "--directory", root,
                         "--machine=offlinewerk-check-" + uuid.uuid4().hex[:12], "--register=no", "--keep-unit",
                         "--as-pid2", "--settings=no", "--private-users=no", "--private-network",
                         "--link-journal=no", "--resolv-conf=off", "--timezone=off", "--console=pipe",
                         "/bin/busybox", "true"])
                complete = True
            finally:
                errors = []
                for mountpoint in reversed(mounted):
                    try:
                        run(["umount", mountpoint])
                    except subprocess.SubprocessError as exc:
                        errors.append(str(exc))
                if errors:
                    raise ValueError("Probe-Mounts konnten nicht gelöst werden: " + "; ".join(errors))
    finally:
        # A failed probe remains available for diagnosis. Its private namespace
        # exits with this process; AUTOCLEAR bounds the allocated loop lifetime.
        if complete and not any(os.path.ismount(path) for path in mounted):
            shutil.rmtree(work)
    print("Mount-, FAT32-/ext4-, Loop-, Geräte- und Chrootprobe erfolgreich." +
          (" Native nspawn-/cgroup-Probe erfolgreich." if target == "raspberrypi-arm64" else ""), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--target", choices=["pc-amd64", "raspberrypi-arm64"], required=True)
    args = parser.parse_args(argv)
    probe(args.source, args.work, args.target)


if __name__ == "__main__":
    main()
