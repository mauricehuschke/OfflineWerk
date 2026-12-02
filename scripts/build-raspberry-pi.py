#!/usr/bin/python3
"""Build OfflineWerk's Raspberry Pi 4B/5 image from a pinned vendor image.

No device is flashed. A native arm64 Debian-13 build host is required. The
default build needs root; --plan only reads the profile and needs no privileges,
network, package installation, disk image, or supplied output directories.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import errno
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import stat
import struct
import subprocess
import sys
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILE = ROOT / "profiles/raspberrypi-arm64.json"
TOOLS = ("curl", "xz", "losetup", "sfdisk", "e2fsck", "resize2fs", "mount", "umount",
         "systemd-nspawn", "dpkg-deb", "dpkg", "tar", "unshare", "findmnt")
GIB = 1024**3
SYSFS = Path("/sys")
DEVICE_ROOT = Path("/dev")
# Linux UAPI, include/uapi/linux/loop.h. LOOP_CONFIGURE atomically binds an
# unused loop device; the older SET_FD/SET_STATUS sequence is deliberately not
# used. Debian-13 build kernels support this interface (available since 5.8).
LOOP_CTL_GET_FREE = 0x4C82
LOOP_CONFIGURE = 0x4C0A
LOOP_GET_STATUS64 = 0x4C05
LOOP_CLR_FD = 0x4C01
LO_FLAGS_AUTOCLEAR = 4
LO_FLAGS_PARTSCAN = 8
LOOP_INFO64 = struct.Struct("=QQQQQIIII64s64s32sQQ")


def sysfs_device_number(directory):
    value = (directory / "dev").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[0-9]+:[0-9]+", value):
        raise ValueError("Ungültige Gerätekennung aus sysfs")
    major, minor = (int(part) for part in value.split(":"))
    return os.makedev(major, minor)


def checked_device_node(path, kind, device_number, created):
    """Use or create one exact node; never replace/chmod an existing inode."""
    made = False
    try:
        info = path.lstat()
    except FileNotFoundError:
        try:
            os.mknod(path, kind | 0o600, device_number)
            made = True
        except FileExistsError:
            # udev, if present, may have won the race. Validate its node too.
            pass
        info = path.lstat()
    if stat.S_IFMT(info.st_mode) != kind or info.st_rdev != device_number:
        raise ValueError(f"Unerwarteter oder umgeleiteter Geräteknoten: {path}")
    if made:
        created.append((path, info.st_dev, info.st_ino, kind, device_number))


def remove_created_device_nodes(created):
    for path, filesystem, inode, kind, number in reversed(created):
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if (info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode), info.st_rdev) == (filesystem, inode, kind, number):
            path.unlink()


def loop_sysfs_directory(name):
    if not re.fullmatch(r"loop[0-9]+", name):
        raise ValueError("Ungültiger Loopgerätename")
    actual = (SYSFS / "class/block" / name).resolve(strict=True)
    expected = SYSFS / "devices/virtual/block" / name
    if actual != expected.resolve(strict=True):
        raise ValueError("Loopgerät ist nicht das erwartete virtuelle Kernelgerät")
    return actual


def kernel_encoded_device(device):
    # LOOP_GET_STATUS64 uses huge_encode_dev(), the kernel's 32-bit encoding.
    major, minor = os.major(device), os.minor(device)
    return (minor & 0xFF) | (major << 8) | ((minor & ~0xFF) << 12)


class ImageLoop:
    """One owned loop mapping; keep its descriptor open until all mounts end."""

    def __init__(self, path, descriptor, image, image_descriptor, created, partscan):
        self.path = path
        self.descriptor = descriptor
        self.image = image
        self.image_descriptor = image_descriptor
        self.created = created
        self.partscan = partscan
        info = os.fstat(image_descriptor)
        self.image_identity = (info.st_dev, info.st_ino)

    def __str__(self):
        return str(self.path)

    def __fspath__(self):
        return str(self.path)

    def verify_backing(self, raw=None):
        # A file path reported by sysfs can use another mount namespace's name.
        # Device+inode from the kernel ioctl identify the actual backing object
        # without trusting a truncated reference string or a host path alias.
        image_info = os.fstat(self.image_descriptor)
        if (image_info.st_dev, image_info.st_ino) != self.image_identity:
            raise ValueError("Backing-Dateideskriptor hat sich verändert")
        if raw is not None:
            raw = regular_absolute(raw)
            raw_info = raw.stat()
            if raw != self.image or (raw_info.st_dev, raw_info.st_ino) != self.image_identity:
                raise ValueError("Loopgerät gehört nicht zu dieser Image-Datei")
        data = bytearray(LOOP_INFO64.size)
        fcntl.ioctl(self.descriptor, LOOP_GET_STATUS64, data, True)
        device, inode, _, offset, limit, number, _, _, flags = LOOP_INFO64.unpack(data)[:9]
        if ((device, inode) != (kernel_encoded_device(image_info.st_dev), image_info.st_ino)
                or offset != 0 or limit != 0 or number != int(self.path.name[4:])):
            raise ValueError("Kernel-Loopzuordnung stimmt nicht mit der eigenen Image-Datei überein")
        if self.partscan and not flags & LO_FLAGS_PARTSCAN:
            raise ValueError("Kernel-Partitionsscan ist nicht aktiviert")
        directory = loop_sysfs_directory(self.path.name)
        expected = sysfs_device_number(directory)
        device_info = os.fstat(self.descriptor)
        if not stat.S_ISBLK(device_info.st_mode) or device_info.st_rdev != expected:
            raise ValueError("Loopdeskriptor und sysfs-Gerätekennung widersprechen sich")
        return directory


@contextmanager
def allocate_image_loop(raw, partscan=True):
    """Yield ImageLoop for one regular file, including private Docker /dev.

    The caller must unmount its image before leaving the context. No host udev
    daemon, device-tree bind mount, or pre-created /dev/loopNpN is required.
    Only the kernel-selected free loop node and its verified children are ever
    created. Existing nodes and other mappings are never replaced or detached.
    """
    raw = regular_absolute(raw)
    created = []
    file_fd = control_fd = loop_fd = None
    handle = None
    configured = False
    try:
        file_fd = os.open(raw, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
        if not stat.S_ISREG(os.fstat(file_fd).st_mode):
            raise ValueError("Loop-Backing muss eine reguläre Image-Datei sein")
        control_sysfs = (SYSFS / "class/misc/loop-control").resolve(strict=True)
        if control_sysfs != (SYSFS / "devices/virtual/misc/loop-control").resolve(strict=True):
            raise ValueError("Kein überprüfbarer Loop-Control-Kerneltreiber vorhanden")
        control = DEVICE_ROOT / "loop-control"
        control_number = sysfs_device_number(control_sysfs)
        checked_device_node(control, stat.S_IFCHR, control_number, created)
        control_fd = os.open(control, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
        control_info = os.fstat(control_fd)
        if not stat.S_ISCHR(control_info.st_mode) or control_info.st_rdev != control_number:
            raise ValueError("Geöffneter Loop-Control-Knoten stimmt nicht mit sysfs überein")
        for _ in range(8):
            number = fcntl.ioctl(control_fd, LOOP_CTL_GET_FREE)
            if not isinstance(number, int) or not 0 <= number < 2**31:
                raise ValueError("Ungültiger freier Loopindex vom Kernel")
            name = f"loop{number}"
            directory = loop_sysfs_directory(name)
            device_number = sysfs_device_number(directory)
            if os.major(device_number) != 7:
                raise ValueError("Virtuelles Loopgerät besitzt nicht den Linux-Loop-Major")
            device = DEVICE_ROOT / name
            checked_device_node(device, stat.S_IFBLK, device_number, created)
            loop_fd = os.open(device, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
            opened = os.fstat(loop_fd)
            if not stat.S_ISBLK(opened.st_mode) or opened.st_rdev != device_number:
                raise ValueError("Geöffneter Loopknoten stimmt nicht mit sysfs überein")
            flags = LO_FLAGS_AUTOCLEAR | (LO_FLAGS_PARTSCAN if partscan else 0)
            info = LOOP_INFO64.pack(0, 0, 0, 0, 0, number, 0, 0, flags,
                                    b"OfflineWerk build image", b"", b"", 0, 0)
            config = struct.pack("=II", file_fd, 512) + info + bytes(8 * 8)
            try:
                fcntl.ioctl(loop_fd, LOOP_CONFIGURE, config)
            except OSError as exc:
                os.close(loop_fd)
                loop_fd = None
                if exc.errno == errno.EBUSY:
                    # GET_FREE is not a reservation. Another builder may have
                    # claimed this loop in the meantime; never clear its map.
                    # Preserve a node that this competing owner might now use.
                    created[:] = [entry for entry in created if entry[0] != device]
                    continue
                raise
            configured = True
            handle = ImageLoop(device, loop_fd, raw, file_fd, created, partscan)
            handle.verify_backing(raw)
            break
        else:
            raise ValueError("Kein freies Loopgerät nach begrenzten Allokationsversuchen")
        yield handle
    finally:
        try:
            if configured and handle is not None:
                # Do not detach a changed/unrelated mapping even during cleanup.
                handle.verify_backing()
                fcntl.ioctl(loop_fd, LOOP_CLR_FD)
        finally:
            for descriptor in (loop_fd, control_fd, file_fd):
                if descriptor is not None:
                    os.close(descriptor)
            remove_created_device_nodes(created)


def ensure_partition_nodes(loop, raw):
    """Return this owned image's p1/p2 nodes, using their actual sysfs numbers."""
    if not isinstance(loop, ImageLoop):
        raise ValueError("Partitionsknoten erfordern ein selbst allokiertes ImageLoop")
    directory = loop.verify_backing(raw)
    if not loop.partscan:
        raise ValueError("Dieses Loopgerät wurde ohne Partitionsscan angelegt")
    metadata = []
    for attempt in range(20):
        try:
            metadata = []
            for number in (1, 2):
                name = f"{loop.path.name}p{number}"
                child = (SYSFS / "class/block" / name).resolve(strict=True)
                if child.parent != directory or child.name != name:
                    raise ValueError("Partitionsknoten gehört nicht zum eigenen Loopgerät")
                if (child / "partition").read_text(encoding="ascii").strip() != str(number):
                    raise ValueError("Kernel-Partitionsnummer stimmt nicht überein")
                metadata.append((DEVICE_ROOT / name, sysfs_device_number(child)))
            break
        except FileNotFoundError:
            if attempt == 19:
                raise ValueError("Der Kernel hat keine zwei Image-Partitionen veröffentlicht") from None
            time.sleep(0.05)
    # Kernel identities were checked for both children before creating either
    # node. Partition minors may be dynamically allocated (e.g. major 259).
    for path, number in metadata:
        checked_device_node(path, stat.S_IFBLK, number, loop.created)
    loop.verify_backing(raw)
    return tuple(path for path, _ in metadata)


def run(args, *, capture=False, input=None, stdout=None, allowed=(0,)):
    args = [str(arg) for arg in args]
    print("+ " + shlex.join(args), flush=True)
    result = subprocess.run(args, text=True, input=input, stdout=stdout,
                            capture_output=capture, env=dict(os.environ, LC_ALL="C",
                            PATH="/usr/sbin:/usr/bin:/sbin:/bin"))
    if result.returncode not in allowed:
        raise subprocess.CalledProcessError(result.returncode, args, result.stdout, result.stderr)
    return result


def sha256(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def load_profile(path):
    path = Path(path)
    if path.stat().st_size > 65536:
        raise ValueError("Boardprofil ist zu groß")
    profile = json.loads(path.read_text(encoding="utf-8"))
    if profile.get("schema_version") != 1 or profile.get("target") != "raspberrypi-arm64":
        raise ValueError("Unbekanntes Boardprofil")
    if profile.get("architecture") != "arm64" or profile.get("distribution") != "trixie":
        raise ValueError("Nur arm64/Trixie ist für diesen Builder vorgesehen")
    if profile.get("models") != ["Raspberry Pi 4 Model B", "Raspberry Pi 5"]:
        raise ValueError("Die konkrete Gerätematrix muss separat geprüft werden")
    if profile.get("hardware_validated") is not False:
        raise ValueError("Das Buildrezept ist kein Hardware-Abnahmenachweis")
    size = profile.get("image_size_gib")
    if type(size) is not int or not 24 <= size <= 128:
        raise ValueError("Imagegröße muss zwischen 24 und 128 GiB liegen")
    base = profile.get("base_source", {})
    url = urlsplit(base.get("url", ""))
    if (url.scheme != "https" or url.netloc != "downloads.raspberrypi.com" or
            not re.fullmatch(r"/raspios_lite_arm64/images/raspios_lite_arm64-\d{4}-\d{2}-\d{2}/\d{4}-\d{2}-\d{2}-raspios-trixie-arm64-lite\.img\.xz", url.path)):
        raise ValueError("Ein konkretes offizielles Raspberry-Pi-OS-Lite-Archiv ist erforderlich")
    if not re.fullmatch(r"[a-f0-9]{64}", base.get("sha256", "")):
        raise ValueError("SHA256 des Basisabbilds fehlt")
    if not re.fullmatch(r"[a-f0-9]{40}", base.get("builder_commit", "")):
        raise ValueError("pi-gen-Quellrevision fehlt")
    if profile.get("runtime_profile") != "comaps-arm64.json":
        raise ValueError("Das Boardprofil muss das native CoMaps-arm64-Profil auswählen")
    return profile


def partition_layout(table, raw_size):
    table = table.get("partitiontable", {})
    parts = table.get("partitions", [])
    if table.get("label") != "dos" or table.get("sectorsize") != 512 or len(parts) != 2:
        raise ValueError("Das Basisabbild hat nicht das geprüfte MBR-Layout mit zwei Partitionen")
    boot, root = parts
    if str(boot.get("type", "")).lower().lstrip("0") not in {"b", "c"} or str(root.get("type", "")).lower() != "83":
        raise ValueError("Erwartet werden FAT-Boot- und Linux-Rootpartition")
    for part in parts:
        if type(part.get("start")) is not int or type(part.get("size")) is not int or part["start"] < 2048 or part["size"] <= 0:
            raise ValueError("Ungültige Partitionsgrenzen")
    if boot["start"] + boot["size"] > root["start"] or (root["start"] + root["size"]) * 512 > raw_size:
        raise ValueError("Partitionen überlappen sich oder überschreiten die Datei")
    if not re.fullmatch(r"0x[0-9a-fA-F]{8}", table.get("id", "")):
        raise ValueError("MBR-Datenträgerkennung fehlt")
    return boot, root, table["id"][2:].lower()


def regular_absolute(path, *, directory=False):
    path = Path(path)
    if not path.is_absolute() or path == Path("/") or any(char in str(path) for char in ("\n", "\r", ":")):
        raise ValueError("Absolute Pfade ohne Zeilenumbruch oder Doppelpunkt erforderlich")
    # Do not let a root image build traverse a user-prepared symlink.
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError(f"Symlink als Buildpfad nicht zugelassen: {part}")
    if path.exists():
        if directory and not path.is_dir():
            raise ValueError("Build-/Ausgabeziel ist kein Verzeichnis")
        if not directory and not stat.S_ISREG(path.stat().st_mode):
            raise ValueError("Eingabe muss eine reguläre Datei sein; Blockgeräte sind ausgeschlossen")
    return path


def prepare_paths(workdir, output, packages):
    workdir = regular_absolute(workdir, directory=True)
    output = regular_absolute(output, directory=True)
    packages = regular_absolute(packages, directory=True)
    if not packages.is_dir():
        raise ValueError("Das vollständige OfflineWerk-Paketverzeichnis fehlt")
    if workdir == output or workdir in output.parents or output in workdir.parents:
        raise ValueError("Arbeits- und Ausgabeverzeichnis müssen getrennt sein")
    for path in (workdir, output):
        if path.exists() and any(path.iterdir()):
            raise ValueError(f"Verzeichnis muss leer sein: {path}")
    if workdir in ROOT.parents or workdir == ROOT or output in ROOT.parents or output == ROOT:
        raise ValueError("Das Quellrepository ist kein Build-/Ausgabeverzeichnis")
    if workdir.is_relative_to(packages) or output.is_relative_to(packages):
        raise ValueError("Paketquellen dürfen keine Buildausgaben enthalten")
    return workdir, output, packages


def host_preflight():
    if os.getuid() != 0:
        raise ValueError("Imagebau benötigt root auf einem nativen arm64-Buildhost; --plan ist ohne root möglich")
    for name in TOOLS:
        if not shutil.which(name):
            raise ValueError(f"Buildwerkzeug fehlt: {name}")
    if run(["dpkg", "--print-architecture"], capture=True).stdout.strip() != "arm64":
        raise ValueError("Dieser Builder unterstützt ausschließlich einen nativen arm64-Buildhost")
    if os.uname().machine not in {"aarch64", "arm64"}:
        raise ValueError("Emulierte Cross-Builds sind nicht für dieses Buildrezept abgenommen")
    release = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep:
            release[key] = value.strip('"')
    if release.get("ID") not in {"debian", "raspbian"} or release.get("VERSION_CODENAME") != "trixie":
        raise ValueError("Debian 13 oder Raspberry Pi OS Trixie als Buildhost erforderlich")


def download(url, target):
    temporary = target.with_name(target.name + ".part")
    run(["curl", "--fail", "--location", "--proto", "=https", "--proto-redir", "=https",
         "--tlsv1.2", "--retry", "3", "--connect-timeout", "20", "--output", temporary, url])
    os.replace(temporary, target)


def package_tool():
    spec = importlib.util.spec_from_file_location("offlinewerk_pi_packages", ROOT / "scripts/build-components.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_input(packages, directory, package_set=None, update_trust=None):
    package_set = package_set or package_tool().validate_package_set(packages, ROOT)
    directory.mkdir()
    (directory / "debs").mkdir()
    for package in package_set["packages"]:
        shutil.copyfile(packages / package["file"], directory / "debs" / package["file"])
    shutil.copyfile(packages / "packages.json", directory / "component-packages.json")
    shutil.copyfile(packages / "source-inputs.json", directory / "component-source-inputs.json")
    mapping = {
        ROOT / "profiles/raspberrypi-arm64.packages": "packages",
        ROOT / "scripts/collect-apt-sources.py": "collect-apt-sources.py",
        ROOT / "scripts/platforms/raspberrypi/firstboot.py": "firstboot.py",
        ROOT / "scripts/platforms/raspberrypi/customize.sh": "customize.sh",
        ROOT / "scripts/platforms/raspberrypi/offlinewerk-firstboot.service": "offlinewerk-firstboot.service",
        ROOT / "live/config/includes.chroot/etc/apt/apt.conf.d/20auto-upgrades": "20auto-upgrades",
        ROOT / "live/config/includes.chroot/etc/apt/apt.conf.d/52offlinewerk-unattended": "52offlinewerk-unattended",
        ROOT / "live/config/includes.chroot/etc/apt/preferences.d/90offlinewerk": "90offlinewerk",
    }
    for source, target in mapping.items():
        shutil.copyfile(source, directory / target)
    if update_trust is not None:
        spec = importlib.util.spec_from_file_location("offlinewerk_pi_trust", ROOT / "scripts/apply-update-trust.py")
        trust = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(trust)
        (directory / "components-trust.json").write_bytes(trust.canonical(trust.load_policy(update_trust)))


def cleanup_identity(root):
    # Preserve the board vendor's first-boot partition growth/key generation,
    # activated by systemd ConditionFirstBoot and an uninitialized machine-id.
    for path in (root / "etc/machine-id", root / "var/lib/dbus/machine-id"):
        if path.is_symlink() or path.exists():
            path.unlink()
    (root / "etc/machine-id").write_text("uninitialized\n")
    for pattern in ("etc/ssh/ssh_host_*", "var/lib/systemd/random-seed", "var/lib/NetworkManager/secret_key",
                    "var/lib/NetworkManager/secret_key.tmp", "root/.bash_history", "root/.python_history"):
        for path in root.glob(pattern):
            if path.is_file() or path.is_symlink():
                path.unlink()
    for rel in ("root/.ssh", "var/lib/cloud", "var/log/journal"):
        path = root / rel
        if path.is_symlink():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
    for path in (root / "var/log").rglob("*"):
        if path.is_file() and not path.is_symlink():
            path.write_bytes(b"")
    for name in ("userconf", "userconf.txt", "user-data", "meta-data", "network-config", "firstrun.sh", "custom.toml", "ssh", "ssh.txt"):
        path = root / "boot/firmware" / name
        if path.is_file() or path.is_symlink():
            path.unlink()
    for path in (root / "etc/NetworkManager/system-connections").glob("*"):
        if path.is_file() or path.is_symlink():
            path.unlink()
    # The target NetworkManager supplies DNS when the installed system starts.
    resolv = root / "etc/resolv.conf"
    if resolv.exists() or resolv.is_symlink():
        resolv.unlink()
    resolv.symlink_to("/run/NetworkManager/resolv.conf")


def verify_image_root(root, disk_id):
    boot = root / "boot/firmware"
    for name in ("config.txt", "cmdline.txt", "bcm2711-rpi-4-b.dtb", "bcm2712-rpi-5-b.dtb", "kernel8.img", "kernel_2712.img"):
        if not (boot / name).is_file():
            raise ValueError(f"Board-Bootdatei fehlt: {name}")
    cmdline = (boot / "cmdline.txt").read_text().split()
    if f"root=PARTUUID={disk_id}-02" not in cmdline:
        raise ValueError("Boot-Kommandozeile und unveränderte MBR-Datenträgerkennung widersprechen sich")
    if any(token.startswith("systemd.run=") for token in cmdline):
        raise ValueError("Ungeprüfter Firstboot-Befehl in der Boot-Kommandozeile")
    if "resize" not in cmdline:
        raise ValueError("Der überprüfte Hersteller-Erststart zur Rootpartitionsvergrößerung fehlt")
    for rel in ("usr/share/initramfs-tools/scripts/local-premount/resize_early",
                "usr/share/initramfs-tools/scripts/local-bottom/set_partuuid",
                "usr/lib/systemd/system/rpi-resize.service"):
        if not (root / rel).is_file():
            raise ValueError(f"Hersteller-Erststartkomponente fehlt: {rel}")
    resize_link = root / "etc/systemd/system/sysinit.target.wants/rpi-resize.service"
    if not resize_link.is_symlink() or not str(resize_link.readlink()).endswith("/rpi-resize.service"):
        raise ValueError("Hersteller-Dateisystemvergrößerung ist nicht aktiviert")
    if not (root / "etc/xdg/autostart/offlinewerk.desktop").is_file():
        raise ValueError("OfflineWerk-Wizardautostart fehlt")
    branding_path = root / "usr/share/offlinewerk/build/branding.json"
    if not branding_path.is_file():
        raise ValueError("OfflineWerk OS Branding-Nachweis fehlt")
    branding = json.loads(branding_path.read_text())
    if branding.get("product") != "OfflineWerk OS" or branding.get("target") != "raspberrypi-arm64":
        raise ValueError("Branding-Nachweis gehört nicht zum Pi-Abbild")
    if not (root / "var/lib/offlinewerk/comaps-installed.json").is_file():
        raise ValueError("CoMaps wurde nicht in das Image eingebettet")
    receipt = json.loads((root / "var/lib/offlinewerk/comaps-installed.json").read_text())
    if receipt.get("debian_arch") != "arm64" or receipt.get("flatpak_arch") != "aarch64" or receipt.get("signatures_verified") is not True:
        raise ValueError("CoMaps-Quittung ist nicht für das geprüfte arm64-Profil")
    for line in (root / "etc/shadow").read_text().splitlines():
        fields = line.split(":")
        if len(fields) >= 2 and fields[1] and not fields[1].startswith(("!", "*")):
            raise ValueError("Ein vorab gesetztes Kennwort darf nicht im öffentlichen Image stehen")
    if (root / "var/lib/offlinewerk/firstboot-complete").exists():
        raise ValueError("Die öffentliche Ersteinrichtung darf nicht bereits abgeschlossen sein")
    if list((root / "etc/ssh").glob("ssh_host_*")):
        raise ValueError("SSH-Hostschlüssel dürfen nicht im öffentlichen Image stehen")


def build(args, profile):
    host_preflight()
    workdir, output, packages = prepare_paths(args.workdir, args.output, args.packages)
    package_set = package_tool().validate_package_set(packages, ROOT)
    for path in (workdir, output):
        path.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(workdir).free < 80 * GIB or shutil.disk_usage(output).free < 32 * GIB:
        raise ValueError("Mindestens 80 GiB Arbeits- und 32 GiB Ausgabeplatz erforderlich")
    (workdir / ".offlinewerk-pi-build").write_text("offlinewerk-raspberrypi-build-v1\n")
    input_dir = workdir / "input"
    evidence = workdir / "evidence"
    evidence.mkdir()
    copy_input(packages, input_dir, package_set, getattr(args, "update_trust", None))
    base = workdir / "base.img.xz"
    if args.base_image:
        source = regular_absolute(args.base_image)
        if not source.is_file():
            raise ValueError("Lokales Basisabbild fehlt")
        shutil.copyfile(source, base)
    else:
        download(profile["base_source"]["url"], base)
    if sha256(base) != profile["base_source"]["sha256"]:
        raise ValueError("SHA256 des Basisabbilds stimmt nicht mit dem überprüften Profil überein")
    # Metadata is evidence, never the source of the trusted image checksum.
    download(profile["base_source"]["metadata_url"], evidence / "base.info")
    raw = workdir / "offlinewerk.img"
    with raw.open("xb") as handle:
        run(["xz", "--decompress", "--stdout", "--memlimit-decompress=1GiB", base], stdout=handle)
    if raw.stat().st_size > 8 * GIB:
        raise ValueError("Das Lite-Basisabbild ist unerwartet groß")
    initial = json.loads(run(["sfdisk", "--json", raw], capture=True).stdout)
    boot_part, root_part, disk_id = partition_layout(initial, raw.stat().st_size)
    with raw.open("rb") as handle:
        boot_code = handle.read(440)
    target_size = profile["image_size_gib"] * GIB
    with raw.open("r+b") as handle:
        handle.truncate(target_size)
    sectors = target_size // 512 - root_part["start"]
    run(["sfdisk", "--no-reread", "--no-tell-kernel", "-N", "2", raw], input=f"{root_part['start']},{sectors},83\n")
    changed = json.loads(run(["sfdisk", "--json", raw], capture=True).stdout)
    changed_boot, _, changed_id = partition_layout(changed, target_size)
    with raw.open("rb") as handle:
        unchanged_boot_code = handle.read(440) == boot_code
    if changed_boot != boot_part or changed_id != disk_id or not unchanged_boot_code:
        raise ValueError("Imagevergrößerung hat die Bootpartition oder MBR-Kennung verändert")
    mounted = []
    target = workdir / "root"
    target.mkdir()
    with allocate_image_loop(raw, partscan=True) as loop:
        boot_device, root_device = ensure_partition_nodes(loop, raw)
        try:
            run(["e2fsck", "-p", "-f", root_device], allowed=(0, 1))
            run(["resize2fs", root_device])
            run(["mount", "-o", "rw", root_device, target])
            mounted.append(target)
            boot = target / "boot/firmware"
            if not boot.is_dir() or boot.is_symlink():
                raise ValueError("Das Basisabbild hat keinen regulären /boot/firmware-Mountpunkt")
            run(["mount", "-o", "rw", boot_device, boot])
            mounted.append(boot)
            run(["systemd-nspawn", "--quiet", "--directory", target, "--machine=offlinewerk-pi-build",
                 "--register=no", "--keep-unit", "--as-pid2", "--settings=no", "--private-users=no",
                 "--link-journal=no", "--resolv-conf=bind-host", "--timezone=off",
                 f"--bind-ro={input_dir}:/opt/offlinewerk-build",
                 f"--bind={evidence}:/opt/offlinewerk-evidence",
                 "/bin/bash", "/opt/offlinewerk-build/customize.sh"])
            cleanup_identity(target)
            verify_image_root(target, disk_id)
            (target / "etc/offlinewerk").mkdir(exist_ok=True)
            (target / "etc/offlinewerk/platform.json").write_text(json.dumps({
                "target": profile["target"], "architecture": "arm64", "models": profile["models"],
                "hardware_validated": False, "base_source": profile["base_source"]}, indent=2) + "\n")
            os.sync()
        finally:
            errors = []
            for mountpoint in reversed(mounted):
                try:
                    run(["umount", mountpoint])
                except subprocess.SubprocessError as exc:
                    errors.append(str(exc))
            if errors:
                raise ValueError("Build-Mounts konnten nicht vollständig gelöst werden: " + "; ".join(errors))
    apt_inventory = json.loads((evidence / "apt-sources/inventory.json").read_text())
    if apt_inventory.get("complete") is not True:
        raise ValueError("Korrespondierende APT-Quellen sind unvollständig")
    version = next(entry["version"] for entry in package_set["packages"] if entry["id"] == "core")
    filename_version = re.sub(r"[^A-Za-z0-9.+~-]", "_", version)
    image = output / f"offlinewerk-{filename_version}-raspberrypi-arm64.img.xz"
    temporary = output / (image.name + ".part")
    with temporary.open("xb") as handle:
        run(["xz", "--compress", "--stdout", "--threads=2", "--memlimit-compress=50%", "-6", raw], stdout=handle)
    run(["xz", "--test", temporary])
    os.replace(temporary, image)
    source_archive = output / "raspberrypi-apt-sources.tar.xz"
    run(["tar", "-cJf", source_archive, "-C", evidence, "apt-sources"])
    own_archive = output / "offlinewerk-components-source.tar.xz"
    shutil.copyfile(packages / package_set["source"]["archive"], own_archive)
    for source, name in ((evidence / "apt-sources/packages.tsv", "packages.tsv"),
                         (evidence / "apt-sources/inventory.json", "source-inventory.json"),
                         (evidence / "runtime-receipt.json", "runtime-receipt.json"),
                         (evidence / "branding.json", "branding.json"),
                         (evidence / "components.json", "components.json"),
                         (evidence / "memory-policy.json", "memory-policy.json"),
                         (evidence / "update-trust.json", "update-trust.json"),
                         (packages / "packages.json", "component-packages.json"),
                         (packages / "source-inputs.json", "component-source-inputs.json"),
                         (evidence / "base.info", "base.info")):
        shutil.copyfile(source, output / name)
    artifacts = sorted(path for path in output.iterdir() if path.is_file())
    (output / "SHA256SUMS").write_text("".join(f"{sha256(path)}  {path.name}\n" for path in artifacts))
    result = {
        "schema_version": 1, "target": "raspberrypi-arm64", "architecture": "arm64",
        "image": str(image), "image_path": str(image), "image_sha256": sha256(image), "image_bytes": image.stat().st_size,
        "raw_image_bytes": target_size, "models": profile["models"], "base_source": profile["base_source"],
        "packages_inventory": str(output / "packages.tsv"), "runtime_receipt": str(output / "runtime-receipt.json"),
        "branding_receipt": str(output / "branding.json"),
        "component_receipt": str(output / "components.json"),
        "memory_policy_receipt": str(output / "memory-policy.json"),
        "update_trust_receipt": str(output / "update-trust.json"),
        "component_package_receipt": str(output / "component-packages.json"),
        "component_packages_dir": str(packages),
        "component_source_receipt": str(output / "component-source-inputs.json"),
        "source_artifacts": [str(source_archive), str(own_archive)],
        "source_inventory": str(output / "source-inventory.json"),
        "hardware_validated": False, "boot_validated": False, "build_status": "image-built",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (output / "image-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(f"Image gebaut: {image}\nNoch nicht auf Raspberry-Pi-Hardware getestet.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--packages", type=Path, help="vollständige Ausgabe von build-deb.sh einschließlich packages.json und Quellen")
    parser.add_argument("--deb", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--base-image", type=Path, help="bereits geladenes offizielles .img.xz; SHA256 bleibt verpflichtend")
    parser.add_argument("--update-trust", type=Path, help="geprüfte öffentliche Update-Vertrauensrichtlinie; keine privaten Schlüssel")
    parser.add_argument("--plan", action="store_true", help="nur das geprüfte Boardprofil anzeigen")
    parser.add_argument("--mount-namespace", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        profile = load_profile(args.profile)
        if args.plan:
            print(json.dumps(profile, ensure_ascii=False, indent=2))
            return 0
        if args.deb is not None:
            raise ValueError("Ein einzelnes --deb enthält seit 0.2.0 nicht alle Apps; --packages mit dem vollständigen Paketverzeichnis verwenden")
        if any(value is None for value in (args.workdir, args.output, args.packages)):
            raise ValueError("--workdir, --output und --packages sind für den Imagebau erforderlich")
        if not args.mount_namespace:
            host_preflight()
            # Mounts are private to the build. Only loop devices must be detached
            # explicitly; the original host filesystem is never a build root.
            return run(["unshare", "--mount", "--propagation", "private", "/usr/bin/python3", Path(__file__).resolve(),
                        *(argv if argv is not None else sys.argv[1:]), "--mount-namespace"]).returncode
        def interrupted(signum, frame):
            raise KeyboardInterrupt("Imagebau unterbrochen")
        signal.signal(signal.SIGTERM, interrupted)
        return build(args, profile)
    except (OSError, ValueError, KeyError, TypeError, KeyboardInterrupt, subprocess.SubprocessError) as exc:
        print(f"Raspberry-Pi-Imagebau fehlgeschlagen: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
