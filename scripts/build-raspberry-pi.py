#!/usr/bin/python3
"""Build OfflineWerk's Raspberry Pi 4B/5 image from a pinned vendor image.

No device is flashed. A native arm64 Debian-13 build host is required. The
default build needs root; --plan only reads the profile and needs no privileges,
network, package installation, disk image, or supplied output directories.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILE = ROOT / "profiles/raspberrypi-arm64.json"
TOOLS = ("curl", "xz", "losetup", "sfdisk", "e2fsck", "resize2fs", "mount", "umount",
         "systemd-nspawn", "dpkg-deb", "dpkg", "tar", "unshare", "findmnt")
GIB = 1024**3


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


def prepare_paths(workdir, output, deb):
    workdir = regular_absolute(workdir, directory=True)
    output = regular_absolute(output, directory=True)
    deb = regular_absolute(deb)
    if not deb.is_file():
        raise ValueError("OfflineWerk-.deb fehlt")
    if workdir == output or workdir in output.parents or output in workdir.parents:
        raise ValueError("Arbeits- und Ausgabeverzeichnis müssen getrennt sein")
    for path in (workdir, output):
        if path.exists() and any(path.iterdir()):
            raise ValueError(f"Verzeichnis muss leer sein: {path}")
    if workdir in ROOT.parents or workdir == ROOT or output in ROOT.parents or output == ROOT:
        raise ValueError("Das Quellrepository ist kein Build-/Ausgabeverzeichnis")
    return workdir, output, deb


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


def copy_input(deb, directory):
    directory.mkdir()
    shutil.copyfile(deb, directory / "offlinewerk.deb")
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
    workdir, output, deb = prepare_paths(args.workdir, args.output, args.deb)
    fields = run(["dpkg-deb", "--field", deb, "Package", "Architecture", "Version"], capture=True).stdout
    values = dict(line.split(": ", 1) for line in fields.splitlines() if ": " in line)
    if values.get("Package") != "offlinewerk" or values.get("Architecture") not in {"all", "arm64"}:
        raise ValueError("Eingabepaket ist nicht OfflineWerk/all oder OfflineWerk/arm64")
    for path in (workdir, output):
        path.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(workdir).free < 80 * GIB or shutil.disk_usage(output).free < 32 * GIB:
        raise ValueError("Mindestens 80 GiB Arbeits- und 32 GiB Ausgabeplatz erforderlich")
    (workdir / ".offlinewerk-pi-build").write_text("offlinewerk-raspberrypi-build-v1\n")
    input_dir = workdir / "input"
    evidence = workdir / "evidence"
    evidence.mkdir()
    copy_input(deb, input_dir)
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
    loop = None
    mounted = []
    target = workdir / "root"
    target.mkdir()
    try:
        loop = run(["losetup", "--find", "--show", "--partscan", raw], capture=True).stdout.strip()
        if not re.fullmatch(r"/dev/loop[0-9]+", loop):
            raise ValueError("Unerwartetes Loopgerät")
        for _ in range(50):
            if Path(loop + "p1").exists() and Path(loop + "p2").exists():
                break
            time.sleep(0.1)
        else:
            raise ValueError("Loop-Partitionsgeräte fehlen")
        run(["e2fsck", "-p", "-f", loop + "p2"], allowed=(0, 1))
        run(["resize2fs", loop + "p2"])
        run(["mount", "-o", "rw", loop + "p2", target])
        mounted.append(target)
        boot = target / "boot/firmware"
        if not boot.is_dir() or boot.is_symlink():
            raise ValueError("Das Basisabbild hat keinen regulären /boot/firmware-Mountpunkt")
        run(["mount", "-o", "rw", loop + "p1", boot])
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
        if loop and re.fullmatch(r"/dev/loop[0-9]+", loop):
            try:
                run(["losetup", "--detach", loop])
            except subprocess.SubprocessError as exc:
                errors.append(str(exc))
        if errors:
            raise ValueError("Build-Mounts konnten nicht vollständig gelöst werden: " + "; ".join(errors))
    apt_inventory = json.loads((evidence / "apt-sources/inventory.json").read_text())
    if apt_inventory.get("complete") is not True:
        raise ValueError("Korrespondierende APT-Quellen sind unvollständig")
    version = values["Version"]
    filename_version = re.sub(r"[^A-Za-z0-9.+~-]", "_", version)
    image = output / f"offlinewerk-{filename_version}-raspberrypi-arm64.img.xz"
    temporary = output / (image.name + ".part")
    with temporary.open("xb") as handle:
        run(["xz", "--compress", "--stdout", "--threads=2", "--memlimit-compress=50%", "-6", raw], stdout=handle)
    run(["xz", "--test", temporary])
    os.replace(temporary, image)
    source_archive = output / "raspberrypi-apt-sources.tar.xz"
    run(["tar", "-cJf", source_archive, "-C", evidence, "apt-sources"])
    own_archive = output / "raspberrypi-offlinewerk-source.tar.xz"
    roots = [name for name in ("README.md", "LICENSE", "src", "scripts", "profiles", "packaging", "live", "docs", "catalogs", "tests") if (ROOT / name).exists()]
    run(["tar", "--exclude=__pycache__", "--exclude=*.pyc", "-cJf", own_archive, "-C", ROOT, *roots])
    for source, name in ((evidence / "apt-sources/packages.tsv", "packages.tsv"),
                         (evidence / "apt-sources/inventory.json", "source-inventory.json"),
                         (evidence / "runtime-receipt.json", "runtime-receipt.json"),
                         (evidence / "base.info", "base.info")):
        shutil.copyfile(source, output / name)
    artifacts = sorted(path for path in output.iterdir() if path.is_file())
    (output / "SHA256SUMS").write_text("".join(f"{sha256(path)}  {path.name}\n" for path in artifacts))
    result = {
        "schema_version": 1, "target": "raspberrypi-arm64", "architecture": "arm64",
        "image": str(image), "image_path": str(image), "image_sha256": sha256(image), "image_bytes": image.stat().st_size,
        "raw_image_bytes": target_size, "models": profile["models"], "base_source": profile["base_source"],
        "packages_inventory": str(output / "packages.tsv"), "runtime_receipt": str(output / "runtime-receipt.json"),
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
    parser.add_argument("--deb", type=Path)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--base-image", type=Path, help="bereits geladenes offizielles .img.xz; SHA256 bleibt verpflichtend")
    parser.add_argument("--plan", action="store_true", help="nur das geprüfte Boardprofil anzeigen")
    parser.add_argument("--mount-namespace", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        profile = load_profile(args.profile)
        if args.plan:
            print(json.dumps(profile, ensure_ascii=False, indent=2))
            return 0
        if any(value is None for value in (args.workdir, args.output, args.deb)):
            raise ValueError("--workdir, --output und --deb sind für den Imagebau erforderlich")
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
