#!/usr/bin/env python3
"""Install the same host packages as the native builder, during docker build."""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys


def main(argv=None):
    target, base_image = argv or sys.argv[1:]
    spec = importlib.util.spec_from_file_location("distribution", Path(__file__).with_name("build-distribution.py"))
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    if target not in builder.TARGETS:
        raise ValueError("Unbekanntes OfflineWerk-Buildziel")
    architecture = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    if architecture != builder.TARGETS[target]["architecture"]:
        raise ValueError("Docker-Basis und Buildziel haben unterschiedliche Architekturen")
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    if release.get("ID", "").strip('"') != "debian" or release.get("VERSION_CODENAME", "").strip('"') != "trixie":
        raise ValueError("Das Builder-Image muss auf Debian 13/trixie beruhen")
    # Every target gets a small real chroot/loop probe; no Docker daemon or
    # application payload is installed into the builder itself.
    extras = ["bash", "busybox-static", "util-linux", "fdisk", "e2fsprogs", "file", "tar"]
    packages = sorted(set(builder.COMMON_PACKAGES + builder.TARGETS[target]["build_packages"] + extras))
    if any(not re.fullmatch(r"[a-z0-9][a-z0-9+.-]*", package) for package in packages):
        raise ValueError("Ungültiger Paketname in der Buildkonfiguration")
    subprocess.run(["apt-get", "install", "--yes", "--no-install-recommends", *packages], check=True)
    directory = Path("/usr/local/share/offlinewerk-builder")
    directory.mkdir(parents=True, exist_ok=True)
    inventory = subprocess.check_output(["dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${Architecture}\n"], text=True)
    (directory / "packages.tsv").write_text(inventory)
    (directory / "image.json").write_text(json.dumps({
        "target": target, "architecture": architecture, "debian_image_argument": base_image,
        "distribution": "trixie", "requested_packages": packages,
        "image_build_is_not_distribution_build": True,
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
