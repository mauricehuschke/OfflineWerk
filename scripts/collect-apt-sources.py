#!/usr/bin/python3
"""Collect exact installed APT sources and licence notices inside a build root.

Run only in an image build chroot/container, never as an ordinary updater. A
missing source version is a build error; a current but different version is not
a substitute for the source corresponding to an installed binary.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

SUITES = {"trixie", "trixie-updates", "trixie-security"}
HOSTS = {"deb.debian.org", "security.debian.org", "archive.raspberrypi.com"}
PACKAGE = re.compile(r"[a-z0-9][a-z0-9+.-]*\Z")
VERSION = re.compile(r"[0-9A-Za-z.+:~_-]+\Z")
APT_SECURITY = ["-o", "APT::Get::AllowUnauthenticated=false", "-o",
                "Acquire::AllowInsecureRepositories=false", "-o",
                "Acquire::AllowDowngradeToInsecureRepositories=false", "-o",
                "Acquire::Check-Valid-Until=true"]


def command(args, *, capture=False, cwd=None):
    print("+ " + " ".join(str(x) for x in args), flush=True)
    return subprocess.run(args, check=True, text=True, capture_output=capture, cwd=cwd,
                          env=dict(os.environ, LC_ALL="C", DEBIAN_FRONTEND="noninteractive"))


def validate_source(uris, suites, options=""):
    if not uris or not suites or any(suite not in SUITES for suite in suites):
        raise ValueError("Nur feste Debian-13-/Raspberry-Pi-OS-Trixie-Quellen sind zugelassen")
    for uri in uris:
        parsed = urlsplit(uri)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in HOSTS or parsed.username or parsed.password:
            raise ValueError(f"Nicht freigegebene APT-Herkunft: {uri}")
    # Existing trust bypasses must not be copied into a source stanza.
    if re.search(r"(?i)(?:trusted|allow-insecure|allow-weak|allow-downgrade-to-insecure)\s*[:=]\s*(?:yes|true|1)", options):
        raise ValueError("APT-Quelle umgeht die Signaturprüfung")
    if re.search(r"(?i)check-valid-until\s*[:=]\s*(?:no|false|0)", options):
        raise ValueError("APT-Quelle umgeht die Gültigkeitsprüfung")


def sources_from_list(text):
    result = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"(deb|deb-src)\s+(\[[^\]]+\]\s+)?(\S+)\s+(\S+)\s+(.+)", line)
        if not match:
            raise ValueError(f"Unbekannte APT-Quellenzeile: {line}")
        kind, options, uri, suite, components = match.groups()
        validate_source([uri], [suite], options or "")
        if kind == "deb":
            result.append(f"deb-src {options or ''}{uri} {suite} {components}")
    return "\n".join(result) + ("\n" if result else "")


def parse_deb822(text):
    stanzas = []
    current = {}
    key = None
    for line in text.splitlines() + [""]:
        if not line.strip():
            if current:
                stanzas.append(current)
            current, key = {}, None
            continue
        if line.startswith("#"):
            continue
        if line[0].isspace() and key:
            current[key] += "\n" + line
        else:
            key, separator, value = line.partition(":")
            if not separator or key in current:
                raise ValueError("Ungültiger deb822-Quellenabschnitt")
            current[key] = value.strip()
    return stanzas


def sources_from_deb822(text):
    output = []
    for stanza in parse_deb822(text):
        if stanza.get("Enabled", "yes").lower() == "no":
            continue
        types = stanza.get("Types", "").split()
        if not types or any(item not in {"deb", "deb-src"} for item in types):
            raise ValueError("Unbekannter deb822-Quellentyp")
        validate_source(stanza.get("URIs", "").split(), stanza.get("Suites", "").split(),
                        "\n".join(f"{key}: {value}" for key, value in stanza.items()))
        if "deb" in types:
            stanza["Types"] = "deb-src"
            output.append("\n".join(f"{key}: {value}" for key, value in stanza.items()))
    return "\n\n".join(output) + ("\n" if output else "")


def enable_sources(apt_dir=Path("/etc/apt")):
    apt_dir = Path(apt_dir)
    source_dir = apt_dir / "sources.list.d"
    output_list = source_dir / "offlinewerk-build-sources.list"
    output_deb822 = source_dir / "offlinewerk-build-sources.sources"
    paths = sorted([apt_dir / "sources.list", *source_dir.glob("*.list"), *source_dir.glob("*.sources")])
    lists, deb822 = [], []
    for path in paths:
        if path in {output_list, output_deb822} or not path.is_file():
            continue
        raw = path.read_text(encoding="utf-8")
        if path.suffix == ".sources":
            deb822.append(sources_from_deb822(raw))
        else:
            lists.append(sources_from_list(raw))
    if not any(lists) and not any(deb822):
        raise ValueError("Keine freigegebenen binären APT-Quellen gefunden")
    source_dir.mkdir(parents=True, exist_ok=True)
    output_list.write_text("".join(lists), encoding="utf-8")
    output_deb822.write_text("\n".join(deb822), encoding="utf-8")
    return [output_list, output_deb822]


def own_package_declarations():
    paths = [Path("/usr/share/offlinewerk/profiles/component-packages.json"),
             Path(__file__).resolve().parents[1] / "profiles/component-packages.json"]
    declaration = next((path for path in paths if path.is_file() and not path.is_symlink()), None)
    if declaration is None:
        raise ValueError("Die explizite OfflineWerk-Paketdeklaration fehlt")
    profile = json.loads(declaration.read_text())
    if profile.get("schema_version") != 1:
        raise ValueError("Unbekannte OfflineWerk-Paketdeklaration")
    components = profile.get("components", [])
    core = next((entry for entry in components if entry.get("id") == "core"), {})
    if not VERSION.fullmatch(core.get("version", "")):
        raise ValueError("Eigene Quellpaketversion fehlt")
    return {entry["package"]: core["version"] for entry in components}


def installed_inventory(raw, own_packages=None):
    own_packages = own_package_declarations() if own_packages is None else own_packages
    packages, sources = [], set()
    for line in raw.splitlines():
        fields = line.split("\t")
        if len(fields) != 6:
            raise ValueError("Unvollständige dpkg-Inventarzeile")
        status, binary, binary_version, source, source_version, arch = fields
        if status != "installed":
            continue
        name = binary.split(":", 1)[0]
        source = source or name
        source_version = source_version or binary_version
        if not PACKAGE.fullmatch(name) or not PACKAGE.fullmatch(source) or not VERSION.fullmatch(source_version):
            raise ValueError("Ungültige Paket-/Quellpaketidentität im dpkg-Inventar")
        own = name in own_packages
        if own and (source != "offlinewerk" or source_version != own_packages[name]):
            raise ValueError("Eigenes Binärpaket verweist auf eine unerwartete Quellidentität")
        if not own and source == "offlinewerk":
            raise ValueError("Nicht deklariertes Binärpaket beansprucht die eigenen Quellen")
        packages.append({"binary_package": binary, "binary_version": binary_version,
                         "architecture": arch, "source_package": source,
                         "source_version": source_version, "own_source": own})
        if not own:
            sources.add((source, source_version))
    if not packages or not sources:
        raise ValueError("Leeres Paket-/Quellinventar")
    return packages, sorted(sources)


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def verify_source_versions(payload, sources):
    found = set()
    for dsc in Path(payload).glob("*.dsc"):
        values = {}
        for line in dsc.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition(":")
            if sep and key in {"Source", "Version"}:
                values[key] = value.strip()
        if "Source" in values and "Version" in values:
            found.add((values["Source"], values["Version"]))
    missing = set(sources) - found
    if missing:
        raise ValueError("Korrespondierende .dsc-Dateien fehlen: " + ", ".join(f"{x}={y}" for x, y in sorted(missing)))


def collect(output, *, add_sources=False):
    if os.getuid() != 0:
        raise ValueError("Quellsammlung muss ausdrücklich als root im Build-Chroot laufen")
    output = Path(output)
    if not output.is_absolute() or output == Path("/") or output.is_symlink():
        raise ValueError("Absolutes, reguläres Ausgabeverzeichnis erforderlich")
    if output.exists() and any(output.iterdir()):
        raise ValueError("Ausgabeverzeichnis ist nicht leer")
    output.mkdir(parents=True, exist_ok=True)
    inventory = {"schema_version": 1, "complete": False,
                 "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "excluded_own_source_packages": [], "files": []}
    try:
        if add_sources:
            enable_sources()
        command(["/usr/bin/apt-get", *APT_SECURITY, "update"])
        raw = command(["/usr/bin/dpkg-query", "-W", "-f=${db:Status-Status}\t${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\t${Architecture}\n"], capture=True).stdout
        packages, sources = installed_inventory(raw)
        own_packages = {entry["binary_package"].split(":", 1)[0] for entry in packages if entry["own_source"]}
        if own_packages != set(own_package_declarations()):
            raise ValueError("Das vollständige eigene Komponentenpaket-Set wurde nicht installiert")
        own_receipt = Path("/usr/share/offlinewerk/build/component-source-inputs.json")
        if not own_receipt.is_file() or own_receipt.is_symlink():
            raise ValueError("Der genaue Quellnachweis der eigenen Pakete fehlt")
        own_source = json.loads(own_receipt.read_text())
        if own_source.get("schema_version") != 1 or own_source.get("source_package") != "offlinewerk" or not re.fullmatch(r"[a-f0-9]{64}", own_source.get("sha256", "")):
            raise ValueError("Der eigene Quellnachweis ist ungültig")
        inventory["excluded_own_source_packages"] = sorted(own_packages)
        inventory["own_source_receipt"] = own_source
        (output / "packages.tsv").write_text(raw, encoding="utf-8")
        inventory["packages"] = packages
        inventory["source_packages"] = [{"name": name, "version": version} for name, version in sources]
        payload = output / "sources"
        notices = output / "copyright"
        payload.mkdir()
        notices.mkdir()
        for entry in packages:
            name = entry["binary_package"].split(":", 1)[0]
            notice = Path("/usr/share/doc") / name / "copyright"
            if not notice.is_file():
                raise ValueError(f"Copyright-Nachweis fehlt für {name}")
            shutil.copyfile(notice, notices / (entry["binary_package"] + ".copyright"))
        # Chunking limits argument size while retaining every exact source version.
        for start in range(0, len(sources), 20):
            specs = [f"{name}={version}" for name, version in sources[start:start + 20]]
            command(["/usr/bin/apt-get", *APT_SECURITY, "--yes", "--download-only", "--only-source", "source", *specs], cwd=payload)
        # Each requested source must have a matching .dsc, not merely an exit-0
        # command or a source with the same package name and another version.
        verify_source_versions(payload, sources)
        for path in sorted(output.rglob("*")):
            if path.is_file() and path.name != "inventory.json":
                inventory["files"].append({"path": path.relative_to(output).as_posix(),
                                           "bytes": path.stat().st_size, "sha256": digest(path)})
        inventory["complete"] = True
    except Exception as exc:
        inventory["error"] = str(exc)
        raise
    finally:
        (output / "inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return inventory


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--enable-sources", action="store_true", help="deb-src im Wegwerf-Build-Chroot ergänzen")
    args = parser.parse_args(argv)
    try:
        inventory = collect(args.output, add_sources=args.enable_sources)
        print(f"Vollständig: {len(inventory['source_packages'])} Quellpaketversionen; {args.output / 'inventory.json'}")
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Quellsammlung fehlgeschlagen: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
