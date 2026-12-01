#!/usr/bin/env python3
"""Build a native Debian-based image; never write a physical installation disk."""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from urllib.parse import unquote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
GIB = 1024 ** 3
PRODUCT = "OfflineWerk OS"
SOURCE_ROOTS = ("README.md", "README.de.md", "AGENTS.md", "AGENTS.de.md", "LICENSE", "pyproject.toml", "src", "catalogs", "profiles", "docs", "scripts", "packaging", "live", "tests",
                "docker", "docker-compose.build.yml", ".dockerignore", ".gitattributes", ".gitignore")
TARGETS = {
    "pc-amd64": {
        "architecture": "amd64", "format": "iso", "builder": "debian-live",
        "label": "PC and laptop · Intel / AMD · 64 bit",
        "label_de": "PC und Laptop · Intel / AMD · 64 Bit",
        "models": ["amd64 PCs with BIOS or UEFI"],
        "base": "Debian 13 (trixie)", "minimum_free_gib": 100,
        "build_packages": ["live-build", "debootstrap", "xorriso", "squashfs-tools", "isolinux",
                           "syslinux-common", "syslinux-utils", "grub-pc-bin", "grub-efi-amd64-bin",
                           "grub-efi-amd64-signed", "shim-signed", "mtools", "dosfstools"],
    },
    "raspberrypi-arm64": {
        "architecture": "arm64", "format": "img.xz", "builder": "raspberry-pi",
        "label": "Raspberry Pi 4 B and 5 · 64 bit",
        "label_de": "Raspberry Pi 4 B und 5 · 64 Bit",
        "models": ["Raspberry Pi 4 Model B", "Raspberry Pi 5"],
        "base": "Raspberry Pi OS 13 (trixie), Debian-based", "minimum_free_gib": 100,
        "base_de": "Raspberry Pi OS 13 (trixie), Debian-basiert",
        "build_packages": ["curl", "xz-utils", "util-linux", "e2fsprogs", "parted", "dosfstools", "systemd-container", "fdisk"],
    },
}
COMMON_PACKAGES = ["python3", "python3-markdown", "dpkg-dev", "ca-certificates", "debian-archive-keyring", "gnupg", "git", "xz-utils"]


class BuildError(Exception):
    pass


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(4 * 1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def version():
    for node in ast.parse((ROOT / "src/offlinewerk/__init__.py").read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "__version__" for x in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, str) and re.fullmatch(r"[0-9][0-9A-Za-z.+~-]*", value):
                return value
    raise BuildError("Paketversion fehlt oder ist ungültig.")


def foundation_metadata(target):
    """Describe reviewed candidates and implemented preview capabilities, never qualification."""
    hardware = json.loads((ROOT / "profiles/hardware-targets.json").read_text())
    contract = json.loads((ROOT / "profiles/platform-contract-v2.json").read_text())
    if (not isinstance(hardware, dict) or hardware.get("schema_version") != 1 or hardware.get("product_id") != "offlinewerk"
            or hardware.get("status") != "qualification-candidates"
            or hardware.get("public_release_approved") is not False):
        raise BuildError("Hardwareprofil ist keine ungeprüfte Kandidatenliste.")
    targets = hardware.get("targets", [])
    if not isinstance(targets, list) or not all(isinstance(item, dict) for item in targets):
        raise BuildError("Hardware-Kandidaten müssen deklarierte Objekte sein.")
    candidates = [item for item in targets if item.get("build_target") == target]
    if not candidates or any(item.get("architecture") != TARGETS[target]["architecture"]
                             or item.get("qualification_status") != "unqualified"
                             or item.get("hardware_validated") is not False
                             or item.get("artifact_sha256") is not None
                             or item.get("evidence") != [] for item in candidates):
        raise BuildError("Ein Kandidatenprofil darf keine Hardwareabnahme behaupten.")
    if (not isinstance(contract, dict) or contract.get("schema_version") != 1 or contract.get("contract_id") != "offlinewerk-platform-v2"
            or contract.get("status") != "partial-implementation" or contract.get("runtime_enabled") is not True
            or not isinstance(contract.get("implemented_capabilities"), list)
            or not {"application-registry", "application-state", "layout-v2", "dashboard", "bilingual-controls"}.issubset(contract["implemented_capabilities"])
            or contract.get("replaces_current_contract") is not False):
        raise BuildError("Die deklarierte Plattform muss zu den implementierten Funktionen passen.")
    return {"hardware_candidates": [item["id"] for item in candidates],
            "hardware_qualification": "unqualified",
            "successor_contract": {"id": contract["contract_id"], "status": contract["status"], "runtime_enabled": True,
                                   "implemented_capabilities": contract["implemented_capabilities"]}}


def verify_branding_receipt(path, target):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise BuildError("Branding-Nachweis des erzeugten Abbilds fehlt.")
    receipt = json.loads(path.read_text())
    asset_root = ROOT / "packaging/branding"
    manifest_path = asset_root / "manifest.json"
    brand = json.loads(manifest_path.read_text())
    if (not isinstance(receipt, dict) or receipt.get("schema_version") != 1 or receipt.get("product") != PRODUCT
            or receipt.get("target") != target or receipt.get("version") != version()
            or receipt.get("scope") != "image-configuration-only"
            or receipt.get("brand_revision") != brand.get("revision")
            or receipt.get("manifest_sha256") != sha256(manifest_path)
            or receipt.get("wallpaper") != "/usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg"
            or receipt.get("user_wallpaper_preferences") != "unchanged"):
        raise BuildError("Branding-Nachweis passt nicht zum aktuellen Abbild und Quellstand.")
    expected = {item["path"]: item["sha256"] for item in brand["assets"]}
    if receipt.get("asset_sha256") != expected or any(sha256(asset_root / name) != digest for name, digest in expected.items()):
        raise BuildError("Branding-Ressourcen stimmen nicht mit dem Abbildnachweis überein.")
    base = receipt.get("base_os_release", {})
    accepted = {"debian"} if target == "pc-amd64" else {"debian", "raspbian"}
    if (not isinstance(base, dict) or base.get("ID") not in accepted or base.get("VERSION_ID") != "13"
            or base.get("VERSION_CODENAME") != "trixie"
            or not isinstance(receipt.get("base_os_release_sha256"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", receipt["base_os_release_sha256"])):
        raise BuildError("Branding-Nachweis bewahrt keine passende Basisidentität.")
    return receipt


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def command(argv, *, log=None, cwd=None):
    print("+ " + " ".join(map(str, argv)), flush=True)
    if log is None:
        subprocess.run(list(map(str, argv)), check=True, cwd=cwd)
        return
    with Path(log).open("a") as output:
        with subprocess.Popen(list(map(str, argv)), cwd=cwd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace") as process:
            for line in process.stdout:
                output.write(line)
                output.flush()
                print(line, end="", flush=True)
            if process.wait():
                raise BuildError(f"Buildschritt fehlgeschlagen; Protokoll: {log}")


def empty_destination(value):
    path = Path(value).expanduser().absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise BuildError(f"Buildpfad darf keine symbolischen Links enthalten: {path}")
    path = path.resolve()
    if path == Path("/") or path == ROOT or path in ROOT.parents:
        raise BuildError(f"Kein eigenes Buildverzeichnis: {path}")
    if any(path.is_relative_to(ROOT / name) for name in SOURCE_ROOTS):
        raise BuildError(f"Buildausgaben dürfen nicht innerhalb der eingebundenen Projektquellen liegen: {path}")
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise BuildError(f"Verzeichnis muss neu oder leer sein; vorhandene Daten bleiben erhalten: {path}")
    return path


def plan(target, workdir, output):
    profile = TARGETS[target]
    return {
        "product": PRODUCT, "product_id": "offlinewerk", **foundation_metadata(target),
        "target": target, "base": profile["base"], "architecture": profile["architecture"],
        "build_host": f"Debian 13/trixie, nativ {profile['architecture']}, root, Internet während des Builds",
        "minimum_free_gib": profile["minimum_free_gib"],
        "workdir": str(workdir), "output": str(output),
        "image": f"offlinewerk-{version()}-{target}.{profile['format']}",
        "includes": ["Xfce", "OfflineWerk-Einrichtungsassistent", "OfflineWerk OS Hintergrund und Anmeldung", "CoMaps mit festgelegten Runtimes",
                     "Kiwix", "rclone", "LibreOffice", "lokale Startskripte und Paketänderungen"],
        "content": "Karten, Wissensarchive und eigene Cloud-Dateien werden nach der Installation auf die Datenplatte geladen.",
        "build_packages": sorted(set(COMMON_PACKAGES + profile["build_packages"])),
        "hardware_validation": "Ein erfolgreicher Build ersetzt keinen Installations- und Offline-Test am Zielgerät.",
    }


def host_preflight(target, workdir, output):
    if os.geteuid() != 0:
        raise BuildError("Der Image-Build benötigt root in einer eigenen Debian-13-Buildumgebung. --plan benötigt kein root.")
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    if release.get("ID", "").strip('"') != "debian" or release.get("VERSION_CODENAME", "").strip('"') != "trixie":
        raise BuildError("Als Buildsystem wird Debian 13/trixie benötigt; keine Pakete aus testing oder sid.")
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    if arch != TARGETS[target]["architecture"]:
        raise BuildError(f"{target} benötigt einen nativen {TARGETS[target]['architecture']}-Buildhost. Cross-Build ist nicht freigegeben.")
    for dest in (workdir, output):
        parent = dest
        while not parent.exists():
            parent = parent.parent
        if shutil.disk_usage(parent).free < TARGETS[target]["minimum_free_gib"] * GIB:
            raise BuildError(f"Mindestens {TARGETS[target]['minimum_free_gib']} GiB freier Platz für Image, Runtimes und Quellen erforderlich: {parent}")


def tool_preflight(target, signing_key=None):
    tools = ["python3", "bash", "dpkg-deb", "git", "tar", "xz", "unshare", "mount", "umount"]
    tools += (["lb", "debootstrap", "xorriso", "mksquashfs", "chroot"] if target == "pc-amd64" else
              ["curl", "losetup", "sfdisk", "e2fsck", "resize2fs", "systemd-nspawn", "findmnt"])
    missing = [tool for tool in tools if not shutil.which(tool)]
    if missing:
        raise BuildError("Buildwerkzeuge fehlen: " + ", ".join(missing) + "; --install-build-deps verwenden.")
    try:
        import markdown  # noqa: F401; fail before any large download, not at export.
    except ImportError as exc:
        raise BuildError("python3-markdown fehlt im Buildsystem; --install-build-deps verwenden.") from exc
    if signing_key:
        if not re.fullmatch(r"[A-Fa-f0-9]{40}|[A-Fa-f0-9]{64}", signing_key):
            raise BuildError("--signing-key erwartet den vollständigen GPG-Fingerprint.")
        keys = subprocess.check_output(["gpg", "--batch", "--with-colons", "--list-secret-keys", signing_key], text=True)
        if not any(line.startswith("sec:") for line in keys.splitlines()):
            raise BuildError("Der gewählte Signaturschlüssel ist in der Buildumgebung nicht verfügbar.")


def own_source(workdir):
    """Capture the actual build tree, including local changes; omit output and secrets."""
    destination = workdir / "offlinewerk-source.tar.xz"
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1796083200"))
    inventory = []
    with tarfile.open(destination, "w:xz") as archive:
        for root in SOURCE_ROOTS:
            base = ROOT / root
            files = sorted(base.rglob("*")) if base.is_dir() else [base]
            for path in files:
                if not path.is_file() or path.is_symlink() or "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                    continue
                relative = path.relative_to(ROOT).as_posix()
                info = archive.gettarinfo(str(path), arcname="offlinewerk/" + relative)
                info.uid = info.gid = 0
                info.uname = info.gname = "root"
                info.mtime = epoch
                with path.open("rb") as stream:
                    archive.addfile(info, stream)
                inventory.append({"path": relative, "sha256": sha256(path)})
    try:
        commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        dirty = bool(subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain"], text=True))
    except (OSError, subprocess.SubprocessError):
        commit, dirty = None, None
    metadata = {"git_commit": commit, "working_tree_modified": dirty, "files": inventory}
    snapshot_info = ROOT / ".offlinewerk-snapshot.json"
    if commit is None and snapshot_info.is_file() and not snapshot_info.is_symlink():
        if snapshot_info.stat().st_size > 1024 * 1024:
            raise BuildError("Quellsnapshot-Metadaten sind zu groß.")
        previous = json.loads(snapshot_info.read_text())
        previous_commit = previous.get("git_commit")
        if (previous.get("schema_version") != 1 or previous.get("origin") != "docker-readonly-checkout"
                or previous_commit is not None and not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", previous_commit)
                or previous.get("working_tree_modified") not in (True, False, None)):
            raise BuildError("Ungültiger Git-Bezug des Docker-Quellsnapshots.")
        metadata.update(git_commit=previous_commit, working_tree_modified=previous.get("working_tree_modified"),
                        git_metadata_origin="docker-readonly-checkout",
                        normalized_crlf_files=previous.get("normalized_crlf_files", []))
    write_json(workdir / "source-inputs.json", metadata)
    return destination


def freeze_source(source, workdir):
    # This archive was created above from an allowlist; extraction still rejects
    # links and traversal. Every build stage uses this same immutable snapshot.
    destination = workdir / "source"
    destination.mkdir()
    with tarfile.open(source, "r:xz") as archive:
        for item in archive.getmembers():
            path = Path(item.name)
            if not item.isfile() or path.is_absolute() or ".." in path.parts or path.parts[0] != "offlinewerk":
                raise BuildError("Ungültiger Eintrag im eigenen Quellarchiv.")
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(item) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            target.chmod(item.mode & 0o777)
    return destination / "offlinewerk"


def pc_build(workdir):
    live = workdir / "live"
    command([ROOT / "scripts/prepare-live.sh", live], log=workdir / "build.log")
    command([ROOT / "scripts/build-iso.sh", live], log=workdir / "build.log")
    apt_sources = workdir / "offlinewerk-pc-apt-sources.tar.xz"
    command([ROOT / "scripts/collect-live-sources.sh", live, apt_sources], log=workdir / "build.log")
    images = sorted(live.glob("*.iso"))
    if len(images) != 1:
        raise BuildError("Genau ein tatsächliches PC-ISO wird erwartet.")
    inventory = live / "chroot/usr/share/offlinewerk/build/packages.tsv"
    receipt = live / "chroot/var/lib/offlinewerk/comaps-installed.json"
    sources = sorted(p for p in live.glob("*.tar*") if p.is_file())
    if not sources:
        raise BuildError("Debian-Quellarchiv fehlt; der Build ist unvollständig.")
    return {"image": str(images[0]), "architecture": "amd64", "models": TARGETS["pc-amd64"]["models"],
            "base_source": {"distribution": "trixie", "mirror": "https://deb.debian.org/debian/"},
            "packages_inventory": str(inventory), "runtime_receipt": str(receipt),
            "branding_receipt": str(live / "chroot/usr/share/offlinewerk/build/branding.json"),
            "source_artifacts": list(map(str, [*sources, apt_sources])),
            "source_inventory": str(live / "chroot/var/tmp/offlinewerk-apt-sources/inventory.json"),
            "apt_source_status": "exact-installed-versions-collected"}


def pi_build(workdir):
    packages = workdir / "packages"
    command([ROOT / "scripts/build-deb.sh", packages], log=workdir / "build.log")
    debs = list(packages.glob("offlinewerk_*_all.deb"))
    if len(debs) != 1:
        raise BuildError("Genau ein OfflineWerk-Paket wird erwartet.")
    output = workdir / "pi-image"
    command([ROOT / "scripts/build-raspberry-pi.sh", "--workdir", workdir / "pi-work",
             "--output", output, "--deb", debs[0]], log=workdir / "build.log")
    return json.loads((output / "image-result.json").read_text())


def check_image(path, target):
    """Reject absent/truncated/wrong-format output; this is not a boot test."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size < 32 * 1024 * 1024:
        raise BuildError("Image fehlt, ist ein Link oder ist offensichtlich unvollständig.")
    with path.open("rb") as handle:
        if TARGETS[target]["format"] == "iso":
            handle.seek(16 * 2048 + 1)
            valid = handle.read(5) == b"CD001"
        else:
            valid = handle.read(6) == b"\xfd7zXZ\x00"
    if not valid:
        raise BuildError("Buildausgabe hat nicht das erwartete Imageformat.")


GUIDES = (
    ("README.md", "README.html", "en"),
    ("README.de.md", "README.de.html", "de"),
    ("docs/INSTALL.md", "INSTALL.html", "en"),
    ("docs/INSTALL.de.md", "INSTALL.de.html", "de"),
    ("docs/DASHBOARD.md", "DASHBOARD.html", "en"),
    ("docs/DASHBOARD.de.md", "DASHBOARD.de.html", "de"),
    ("docs/FILES.md", "FILES.html", "en"),
    ("docs/FILES.de.md", "FILES.de.html", "de"),
    ("docs/MEDIA.md", "MEDIA.html", "en"),
    ("docs/MEDIA.de.md", "MEDIA.de.html", "de"),
    ("docs/CLOUD_CONNECTIONS.md", "CLOUD_CONNECTIONS.html", "en"),
    ("docs/CLOUD_CONNECTIONS.de.md", "CLOUD_CONNECTIONS.de.html", "de"),
    ("docs/INSTRUCTIONS.md", "INSTRUCTIONS.html", "en"),
    ("docs/INSTRUCTIONS.de.md", "INSTRUCTIONS.de.html", "de"),
    ("docs/PHOTO_IMPORT.md", "PHOTO_IMPORT.html", "en"),
    ("docs/PHOTO_IMPORT.de.md", "PHOTO_IMPORT.de.html", "de"),
    ("docs/NAS_PROVIDERS.md", "NAS_PROVIDERS.html", "en"),
    ("docs/NAS_PROVIDERS.de.md", "NAS_PROVIDERS.de.html", "de"),
    ("docs/3D_GUIDES.md", "3D_GUIDES.html", "en"),
    ("docs/3D_GUIDES.de.md", "3D_GUIDES.de.html", "de"),
    ("docs/WORLD_MAPS.md", "WORLD_MAPS.html", "en"),
    ("docs/WORLD_MAPS.de.md", "WORLD_MAPS.de.html", "de"),
    ("docs/STORAGE_LIFECYCLE.md", "STORAGE_LIFECYCLE.html", "en"),
    ("docs/STORAGE_LIFECYCLE.de.md", "STORAGE_LIFECYCLE.de.html", "de"),
    ("docs/COMPONENT_UPDATES.md", "COMPONENT_UPDATES.html", "en"),
    ("docs/COMPONENT_UPDATES.de.md", "COMPONENT_UPDATES.de.html", "de"),
    ("docs/maintainers/COMPONENT_UPDATES.md", "COMPONENT_ADMIN.html", "en"),
    ("docs/maintainers/COMPONENT_UPDATES.de.md", "COMPONENT_ADMIN.de.html", "de"),
    ("catalogs/README.md", "CONTENT.html", "en"),
    ("catalogs/README.de.md", "CONTENT.de.html", "de"),
)


def language_suffix(language):
    if language not in {"en", "de"}:
        raise BuildError("Unsupported documentation language: " + language)
    return ".de" if language == "de" else ""


def download_page(manifest, language="en"):
    suffix = language_suffix(language)
    escaped = html.escape
    image = manifest["image"]
    profile = TARGETS[manifest["target"]]
    label = profile.get("label_de", manifest["target_label"]) if language == "de" else manifest["target_label"]
    base = profile.get("base_de", manifest["base"]) if language == "de" else manifest["base"]
    words = {
        "en": {
            "title": "Download OfflineWerk OS", "tagline": "YOUR KNOWLEDGE. YOUR MAPS. OFFLINE.",
            "heading": "Your own OfflineWerk",
            "intro": "Install OfflineWerk and set up your maps, knowledge archives and personal files on a separate data drive.",
            "development": "Development version:",
            "status": "This image has been built. Installation, offline operation and hardware compatibility still need to be tested on the target device.",
            "download": "Download image", "install": "Installation and initial setup", "checksums": "Checksums",
            "details": "Version details", "after_heading": "After installation",
            "after": "Sign in to the desktop. The setup wizard helps you connect your data drive, select knowledge archives and download the complete world map archive. This initial download needs Internet access; successfully downloaded content remains available offline afterwards.",
            "storage": "Programs are stored on the system drive. Maps, knowledge archives and personal files belong on your separate data drive. Live positioning also requires a suitable GPS/GNSS receiver.",
            "sources": "Sources and licences", "learn": "Get to know OfflineWerk",
            "notice": "Distribution package for a development version. Source availability and outstanding checks are recorded in the version details. This is not evidence of a stable release.",
        },
        "de": {
            "title": "OfflineWerk OS herunterladen", "tagline": "DEIN WISSEN. DEINE KARTEN. OFFLINE.",
            "heading": "Dein eigenes OfflineWerk",
            "intro": "Installiere OfflineWerk und richte deine Karten, Wissensarchive und persönlichen Dateien auf einem eigenen Datenträger ein.",
            "development": "Entwicklungsversion:",
            "status": "Dieses Abbild wurde gebaut. Installation, Offline-Betrieb und Hardwarekompatibilität müssen am Zielgerät noch geprüft werden.",
            "download": "Abbild herunterladen", "install": "Installation und erste Einrichtung", "checksums": "Prüfsummen",
            "details": "Versionsdetails", "after_heading": "Nach der Installation",
            "after": "Melde dich am Desktop an. Der Einrichtungsassistent hilft dir bei der Datenplatte, der Auswahl deiner Wissensarchive und dem vollständigen Weltkarten-Download. Für diese Erstbefüllung brauchst du Internet; anschließend bleiben fertig geladene Inhalte offline nutzbar.",
            "storage": "Die Systemplatte enthält Programme. Karten, Wissensarchive und persönliche Dateien liegen auf deinem separaten Datenträger. Ein Navigationsgerät mit Standortbestimmung benötigt zusätzlich einen geeigneten GPS/GNSS-Empfänger.",
            "sources": "Quellen und Lizenzen", "learn": "OfflineWerk kennenlernen",
            "notice": "Bereitstellungspaket für eine Entwicklungsversion. Quellenstatus und noch offene Prüfungen stehen in den Versionsdetails. Dies ist kein Nachweis einer stabilen Veröffentlichung.",
        },
    }[language]
    return f'''<!doctype html>
<html lang="{language}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{words['title']}</title><style>
body{{font:18px/1.6 system-ui,sans-serif;color:#142c2b;background:#f2f5ee;max-width:54rem;margin:4rem auto;padding:0 1.5rem}}
a{{color:#125d4d}}.download{{display:inline-block;background:#175b49;color:white;padding:.8rem 1.3rem;border-radius:.5rem;text-decoration:none}}
code{{overflow-wrap:anywhere}}section{{background:white;border:1px solid #d5ded2;border-radius:1rem;padding:1.5rem;margin:1.5rem 0}}small{{color:#435653}}
</style><main><nav><a href="index.html" lang="en" hreflang="en">English</a> · <a href="index.de.html" lang="de" hreflang="de">Deutsch</a></nav>
<p>{words['tagline']}</p><h1>{words['heading']}</h1><p>{words['intro']}</p>
<section><h2>{escaped(label)}</h2><p>Version {escaped(manifest['version'])} · {escaped(base)}</p>
<p><strong>{words['development']}</strong> {words['status']}</p>
<a class="download" href="{escaped(image['file'], quote=True)}">{words['download']} · {image['size_bytes'] / GIB:.1f} GiB</a>
<p><a href="guide/INSTALL{suffix}.html">{words['install']}</a> · <a href="SHA256SUMS">{words['checksums']}</a> · <a href="release.json">{words['details']}</a></p>
<p><small>SHA-256: <code>{image['sha256']}</code></small></p></section>
<h2>{words['after_heading']}</h2><p>{words['after']}</p><p>{words['storage']}</p>
<p><a href="SOURCES{suffix}.md">{words['sources']}</a> · <a href="guide/README{suffix}.html">{words['learn']}</a></p>
<p><small>{words['notice']}</small></p>
</main></html>'''


def render_guides(output):
    try:
        import markdown
    except ImportError as exc:
        raise BuildError("python3-markdown fehlt im Buildsystem; --install-build-deps verwenden.") from exc
    destinations = {(ROOT / source).resolve(): name for source, name, _ in GUIDES}
    destinations[(ROOT / "LICENSE").resolve()] = "../sources/OfflineWerk-LICENSE"
    for relative, name, language in GUIDES:
        source = ROOT / relative
        suffix = language_suffix(language)
        # Resolve against the source document, not against its exported name:
        # README.md also exists inside catalogs/, and language links are local.
        def rewrite_link(match):
            address = html.unescape(match.group(2))
            url = urlsplit(address)
            if url.scheme or url.netloc or not url.path:
                return match.group(0)
            destination = (source.parent / unquote(url.path)).resolve()
            if destination not in destinations:
                raise BuildError(f"User guide links to content missing from the offline HTML export: {relative}: {address}")
            address = urlunsplit(("", "", destinations[destination], url.query, url.fragment))
            return match.group(1) + html.escape(address, quote=True) + '"'
        rendered = markdown.markdown(source.read_text(), extensions=["markdown.extensions.tables", "markdown.extensions.fenced_code", "markdown.extensions.toc"],
                                     extension_configs={"markdown.extensions.toc": {"slugify": lambda value, _: re.sub(r"[^\w -]", "", value.lower()).replace(" ", "-")}})
        rendered = re.sub(r'(\b(?:href|src)=")([^"]*)"', rewrite_link, rendered)
        title, content = ("Guide", "Content") if language == "en" else ("Anleitung", "Inhalte")
        page = f'<!doctype html><html lang="{language}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OfflineWerk · {title}</title><style>body{{font:18px/1.6 system-ui,sans-serif;max-width:60rem;margin:3rem auto;padding:0 1rem;color:#142c2b}}table{{border-collapse:collapse;width:100%;font-size:.9em}}td,th{{border:1px solid #ccd5d0;padding:.6rem;text-align:left}}a{{color:#125d4d}}pre{{overflow:auto;padding:1rem;background:#edf2ee}}code{{overflow-wrap:anywhere}}</style><nav><a href="../index{suffix}.html">Download</a> · <a href="INSTALL{suffix}.html">Installation</a> · <a href="CONTENT{suffix}.html">{content}</a></nav><main>' + rendered + '</main></html>'
        (output / "guide" / name).write_text(page)


def source_notice(language="en"):
    language_suffix(language)
    if language == "en":
        return (
            "# Sources and licences\n\nEnglish | [Deutsch](SOURCES.de.md)\n\n"
            "OfflineWerk includes free software from several projects and device firmware with their own licence terms. "
            "OfflineWerk's source code and the operating system sources collected during the build are in `sources`. "
            "Package versions, the pinned CoMaps profile and its installation receipt are in `metadata`. "
            "Installed Debian packages provide their licence notices under `/usr/share/doc`.\n\n"
            "The automatic export does not yet demonstrate that all corresponding sources are available. "
            "Before public redistribution, the sources of the pinned Flatpak app and its runtimes in particular "
            "must be added and checked against their licence terms. A project URL does not replace this source provision. "
            "The exact status is recorded in `release.json`.\n\n"
            "Maps and knowledge archives are downloaded separately; their licences and provenance are recorded in the respective catalogue.\n")
    return (
        "# Quellen und Lizenzen\n\n[English](SOURCES.md) | Deutsch\n\n"
        "OfflineWerk enthält freie Software verschiedener Projekte sowie Gerätefirmware mit eigenen Lizenzbedingungen. "
        "Die OfflineWerk-Quellen und mit dem Build erfassten Betriebssystemquellen liegen im Ordner `sources`. "
        "Paketversionen, das festgelegte CoMaps-Profil und dessen Installationsnachweis liegen in `metadata`. "
        "Die installierten Debian-Pakete bringen ihre Lizenzhinweise unter `/usr/share/doc` mit.\n\n"
        "Der automatische Export belegt noch keine vollständige Bereitstellung aller korrespondierenden Quellen. "
        "Vor öffentlicher Weitergabe müssen insbesondere die Quellen der festgelegten Flatpak-App und ihrer Runtimes "
        "ergänzt und mit den Lizenzbedingungen abgeglichen werden. Eine Projekt-URL ersetzt diese Quellbereitstellung nicht. "
        "Der genaue Status steht in `release.json`.\n\n"
        "Karten und Wissensarchive werden separat geladen; deren Lizenzen und Herkunft stehen im jeweiligen Katalog.\n")


def export_download(target, result, workdir, output, source):
    profile = TARGETS[target]
    foundation = foundation_metadata(target)
    if result.get("architecture") != profile["architecture"]:
        raise BuildError("Imagearchitektur widerspricht dem gewählten Ziel.")
    image = Path(result["image"])
    check_image(image, target)
    branding_path = Path(result.get("branding_receipt", ""))
    verify_branding_receipt(branding_path, target)
    receipt = Path(result["runtime_receipt"])
    packages = Path(result["packages_inventory"])
    if not receipt.is_file() or not packages.is_file() or not packages.stat().st_size:
        raise BuildError("Installationsnachweis für CoMaps oder Paketbestand fehlt.")
    runtime = json.loads(receipt.read_text())
    if not isinstance(runtime, dict) or not runtime:
        raise BuildError("Runtime-Nachweis ist ungültig.")
    pinned = json.loads((ROOT / "profiles" / f"comaps-{profile['architecture']}.json").read_text())
    keys = ["debian_arch", "flatpak_arch", "app_id", "ref", "ostree_commit", "runtime_ref", "runtime_commit", "map_series", "base_map_version"]
    if runtime.get("signatures_verified") is not True or any(runtime.get(key) != pinned[key] for key in keys):
        raise BuildError("Runtime-Nachweis widerspricht dem festgelegten signierten Profil.")
    expected_components = {(item["ref"], item["ostree_commit"]) for item in pinned["runtime_components"]}
    actual_components = {(item["ref"], item["ostree_commit"]) for item in runtime.get("runtime_components", [])}
    if actual_components != expected_components:
        raise BuildError("Der Runtime-Nachweis enthält nicht alle festgelegten Komponenten.")
    if runtime.get("embedded_manifest_sha256") != pinned["source_lock"]["sha256"]:
        raise BuildError("Der Quellmanifest-Nachweis passt nicht zur installierten App.")
    apt_inventory = Path(result["source_inventory"])
    if json.loads(apt_inventory.read_text()).get("complete") is not True:
        raise BuildError("Die korrespondierenden APT-Quellen sind noch unvollständig.")
    name = f"offlinewerk-{version()}-{target}.{profile['format']}"
    (output / "sources").mkdir()
    (output / "metadata").mkdir()
    (output / "guide").mkdir()
    shutil.copyfile(image, output / name)
    shutil.copyfile(packages, output / "metadata/packages.tsv")
    shutil.copyfile(receipt, output / "metadata/comaps-installed.json")
    shutil.copyfile(branding_path, output / "metadata/branding.json")
    for declaration in ("hardware-targets.json", "platform-contract-v2.json"):
        shutil.copyfile(ROOT / "profiles" / declaration, output / "metadata" / declaration)
    shutil.copyfile(apt_inventory, output / "metadata/apt-source-inventory.json")
    shutil.copyfile(workdir / "source-inputs.json", output / "metadata/source-inputs.json")
    shutil.copyfile(ROOT / "profiles" / f"comaps-{profile['architecture']}.json", output / "metadata/comaps-profile.json")
    for guide in (*[source for source, _, _ in GUIDES], "LICENSE"):
        destination = output / "guide" / guide
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / guide, destination)
    render_guides(output)
    shutil.copyfile(ROOT / "LICENSE", output / "sources/OfflineWerk-LICENSE")
    all_sources = [source, *map(Path, result.get("source_artifacts", []))]
    source_files = []
    for artifact in all_sources:
        if artifact.is_symlink() or not artifact.is_file():
            raise BuildError(f"Quellartefakt fehlt oder ist kein reguläres Archiv: {artifact}")
        dest = output / "sources" / artifact.name
        if dest.exists():
            raise BuildError(f"Doppelter Quellarchivname: {artifact.name}")
        shutil.copyfile(artifact, dest)
        source_files.append({"file": dest.relative_to(output).as_posix(), "sha256": sha256(dest), "size_bytes": dest.stat().st_size})
    manifest = {
        "schema_version": 1, "product": PRODUCT, "product_id": "offlinewerk", "version": version(), "channel": "development-preview",
        **foundation,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "target": target, "target_label": profile["label"], "architecture": profile["architecture"], "public_release_ready": False,
        "base": profile["base"], "models": result.get("models", profile["models"]), "base_source": result.get("base_source"),
        "image": {"file": name, "sha256": sha256(output / name), "size_bytes": (output / name).stat().st_size},
        "documentation": {"default_language": "en", "languages": ["en", "de"],
                          "download_pages": {"en": "index.html", "de": "index.de.html"},
                          "installation_guides": {"en": "guide/INSTALL.html", "de": "guide/INSTALL.de.html"}},
        "sources": source_files, "apt_source_status": "exact-installed-versions-collected",
        "flatpak_source_status": "corresponding-source-bundle-required-before-public-redistribution",
        "validation": {"image_format": "checked", "runtime_installation_receipt": "present", "branding_receipt": "checked",
                       "boot": "not-performed-by-builder", "installed_offline_stack": "not-performed-by-builder",
                       "hardware": "not-performed-by-builder"},
    }
    write_json(output / "release.json", manifest)
    for language in ("en", "de"):
        suffix = language_suffix(language)
        (output / f"SOURCES{suffix}.md").write_text(source_notice(language))
        (output / f"index{suffix}.html").write_text(download_page(manifest, language))
    return manifest


def checksums(output, signing_key=None):
    files = sorted(p for p in output.rglob("*") if p.is_file() and p.name not in {"SHA256SUMS", "SHA256SUMS.asc", ".offlinewerk-build-in-progress"})
    (output / "SHA256SUMS").write_text("".join(f"{sha256(p)}  {p.relative_to(output).as_posix()}\n" for p in files))
    if signing_key:
        command(["gpg", "--batch", "--armor", "--local-user", signing_key, "--detach-sign", "--output", output / "SHA256SUMS.asc", output / "SHA256SUMS"])


def main(argv=None):
    global ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=TARGETS)
    parser.add_argument("--workdir", type=Path, default=ROOT / "build/distribution")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/download")
    parser.add_argument("--plan", action="store_true", help="Buildplan anzeigen, nichts anlegen oder herunterladen")
    parser.add_argument("--install-build-deps", action="store_true", help="Buildwerkzeuge per signiertem APT im Buildsystem installieren")
    parser.add_argument("--signing-key", help="Vorhandenen GPG-Schlüssel für SHA256SUMS verwenden")
    args = parser.parse_args(argv)
    try:
        workdir, output = empty_destination(args.workdir), empty_destination(args.output)
        if workdir == output or workdir in output.parents or output in workdir.parents:
            raise BuildError("Build- und Ausgabeverzeichnis dürfen nicht ineinander liegen.")
        selected = plan(args.target, workdir, output)
        if args.plan:
            print(json.dumps(selected, ensure_ascii=False, indent=2))
            return 0
        host_preflight(args.target, workdir, output)
        if args.install_build_deps:
            command(["apt-get", "update"])
            command(["apt-get", "install", "--yes", "--no-install-recommends", *selected["build_packages"]])
        tool_preflight(args.target, args.signing_key)
        workdir.mkdir(parents=True, exist_ok=True)
        output.mkdir(parents=True, exist_ok=True)
        (output / ".offlinewerk-build-in-progress").write_text("Build unvollständig; noch kein Downloadpaket.\n")
        write_json(workdir / "build-plan.json", selected)
        source = own_source(workdir)
        ROOT = freeze_source(source, workdir)
        result = pc_build(workdir) if args.target == "pc-amd64" else pi_build(workdir)
        write_json(workdir / "image-result.json", result)
        export_download(args.target, result, workdir, output, source)
        checksums(output, args.signing_key)
        (output / ".offlinewerk-build-in-progress").unlink()
        print(f"\nAbbild und Downloadseite gebaut: {output / 'index.html'}")
        print("Entwicklungsversion: Installations-/Offline-Test und Quellenprüfung für öffentliche Weitergabe stehen noch aus; siehe release.json.")
        return 0
    except (BuildError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Distribution nicht fertiggestellt: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
