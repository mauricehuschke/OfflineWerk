#!/usr/bin/python3
"""Install the reviewed CoMaps/Flatpak pins; never deploy a floating latest ref.

This program is deliberately separate from all background content updaters.
The default is a read-only plan. --apply requires an explicit root invocation.
"""
from __future__ import annotations

import argparse
import base64
import configparser
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

FLATPAK = "/usr/bin/flatpak"
OSTREE = "/usr/bin/ostree"
REPO = Path("/var/lib/flatpak/repo")
RECEIPT = Path("/var/lib/offlinewerk/comaps-installed.json")
DEFAULT_PROFILE = Path(__file__).resolve().parents[1] / "profiles/comaps.json"
OFFICIAL_URL = "https://dl.flathub.org/repo/"
COMMIT = re.compile(r"[a-f0-9]{64}\Z")
REF = re.compile(r"(?:app|runtime)/[A-Za-z0-9_.-]+/x86_64/[A-Za-z0-9_.-]+\Z")


def load_profile(path):
    path = Path(path)
    if path.stat().st_size > 65536:
        raise ValueError("Runtimeprofil zu groß")
    profile = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(profile, dict) or profile.get("schema_version") != 1:
        raise ValueError("Unbekanntes Runtimeprofil")
    if profile.get("app_id") != "app.comaps.comaps" or profile.get("ref") != "app/app.comaps.comaps/x86_64/stable":
        raise ValueError("Dieses Installationsprogramm ist ausschließlich für CoMaps/x86_64/stable")
    if profile.get("repository_url") != OFFICIAL_URL or profile.get("flatpak_remote") != "prepberlin-flathub":
        raise ValueError("Unerwartete Flatpak-Herkunft")
    if profile.get("installed_receipt") != str(RECEIPT):
        raise ValueError("Unerwarteter Quittungspfad")
    runtimes = profile.get("runtime_components")
    if not isinstance(runtimes, list) or not 1 <= len(runtimes) <= 8:
        raise ValueError("Runtimekomponenten fehlen")
    items = runtimes + [{"ref": profile["ref"], "ostree_commit": profile.get("ostree_commit")}]
    refs = set()
    for item in items:
        if not isinstance(item, dict) or not REF.fullmatch(item.get("ref", "")) or not COMMIT.fullmatch(item.get("ostree_commit", "")):
            raise ValueError("Jede Komponente benötigt einen vollständigen Ref und konkreten OSTree-Commit")
        if item["ref"] in refs:
            raise ValueError("Doppelter Runtime-Ref")
        refs.add(item["ref"])
    if {"ref": profile.get("runtime_ref"), "ostree_commit": profile.get("runtime_commit")} not in runtimes:
        raise ValueError("Hauptruntime und Runtimekomponenten widersprechen sich")
    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", profile.get("map_series", "")):
        raise ValueError("Kartenkompatibilitätsserie fehlt")
    if not isinstance(profile.get("base_map_version"), int) or profile["base_map_version"] < 100000:
        raise ValueError("Version des eingebauten Kartenkatalogs fehlt")
    descriptor = path.parent / "flathub.flatpakrepo"
    raw = descriptor.read_bytes()
    if hashlib.sha256(raw).hexdigest() != profile.get("repository_descriptor_sha256"):
        raise ValueError("Flathub-Repositorybeschreibung wurde verändert")
    repo_config = configparser.ConfigParser(interpolation=None)
    repo_config.read_string(raw.decode("utf-8"))
    if repo_config.get("Flatpak Repo", "Url") != OFFICIAL_URL:
        raise ValueError("Repositorybeschreibung verweist auf eine andere Herkunft")
    key = base64.b64decode(repo_config.get("Flatpak Repo", "GPGKey"), validate=True)
    if hashlib.sha256(key).hexdigest() != profile.get("gpg_key_sha256"):
        raise ValueError("Flathub-Signaturschlüssel wurde verändert")
    return profile, descriptor, items


def run(argv, *, capture=False, check=True):
    print("+ " + shlex.join(argv), flush=True)
    return subprocess.run(argv, check=check, text=True, capture_output=capture,
                          env=dict(os.environ, PATH="/usr/sbin:/usr/bin:/sbin:/bin", LC_ALL="C"))


def component_commands(profile, item, installed=False, origin=None):
    remote = origin or profile["flatpak_remote"]
    ref, commit = item["ref"], item["ostree_commit"]
    pull = [OSTREE, f"--repo={REPO}", "pull", "--depth=0", remote, f"{ref}@{commit}"]
    common = ["--system", "--no-pull", "--no-deps", "--no-related", "--noninteractive", "--assumeyes"]
    if installed:
        deploy = [FLATPAK, "update", *common, f"--commit={commit}", ref]
    else:
        deploy = [FLATPAK, "install", *common, remote, ref]
    return pull, deploy


def existing_info(ref, option):
    result = run([FLATPAK, "info", "--system", option, ref], capture=True, check=False)
    if result.returncode:
        return None
    return result.stdout.strip()


def verify_remote(remote, profile):
    # Never trust a pre-existing remote merely because its name is familiar.
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", remote):
        raise ValueError("Ungültiger Remotename")
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(REPO / "config")
    section = f'remote "{remote}"'
    if cfg.get(section, "url", fallback="").rstrip("/") != OFFICIAL_URL.rstrip("/"):
        raise ValueError(f"Remote {remote} ist nicht die offizielle Flathub-Herkunft")
    if cfg.get(section, "gpg-verify", fallback="false") != "true" or cfg.get(section, "gpg-verify-summary", fallback="false") != "true":
        raise ValueError(f"Signaturprüfung für {remote} ist nicht vollständig aktiviert")
    keyring = REPO / f"{remote}.trustedkeys.gpg"
    with tempfile.TemporaryDirectory(prefix="prepberlin-key-") as temp:
        result = run(["/usr/bin/gpg", "--no-options", "--batch", "--homedir", temp,
                      "--with-colons", "--show-keys", str(keyring)], capture=True)
    primary = []
    expecting_primary = False
    for line in result.stdout.splitlines():
        fields = line.split(":")
        if fields[0] == "pub":
            expecting_primary = True
        elif fields[0] == "fpr" and expecting_primary:
            primary.append(fields[9])
            expecting_primary = False
    if primary != [profile["gpg_primary_fingerprint"]]:
        raise ValueError(f"Remote {remote} hat einen unerwarteten Signaturschlüssel")


def host_preflight():
    if os.getuid() != 0:
        raise ValueError("--apply benötigt einen bewussten root-Aufruf; zunächst den Plan ohne --apply lesen")
    for binary in (FLATPAK, OSTREE, "/usr/bin/gpg"):
        if not Path(binary).is_file():
            raise ValueError("Werkzeuge fehlen. Auf Debian 13 zuerst: sudo apt-get install flatpak ostree gnupg")
    os_release = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            os_release[key] = value.strip('"')
    if os_release.get("ID") != "debian" or os_release.get("VERSION_CODENAME") != "trixie":
        raise ValueError("Dieses Profil ist für Debian 13/trixie vorgesehen")
    if run(["/usr/bin/dpkg", "--print-architecture"], capture=True).stdout.strip() != "amd64":
        raise ValueError("Dieses Runtimeprofil ist ausschließlich für amd64")
    # The supported X270 layout keeps /usr and the system-wide Flatpak store on
    # the internal system filesystem. A custom /var arrangement needs review.
    parent = Path("/var/lib/flatpak")
    for part in (Path("/var"), Path("/var/lib"), parent):
        if part.is_symlink():
            raise ValueError("Systemweiter Flatpak-Speicher darf nicht über einen Link umgeleitet sein")
    existing = parent if parent.exists() else parent.parent
    if existing.stat().st_dev != Path("/usr").stat().st_dev:
        raise ValueError("/var/lib/flatpak und /usr müssen auf dem internen Systemdateisystem liegen")
    if shutil.disk_usage(existing).free < 10 * 1024**3:
        raise ValueError("Mindestens 10 GiB freier Platz für Download und Laufzeiten auf der SSD erforderlich")


def save_receipt(profile, items):
    directory = RECEIPT.parent
    if directory.is_symlink() or RECEIPT.is_symlink():
        raise ValueError("Unsicherer Quittungspfad")
    directory.mkdir(mode=0o755, exist_ok=True)
    directory.chmod(0o755)
    data = {key: profile[key] for key in (
        "schema_version", "app_id", "ref", "ostree_commit", "runtime_ref", "runtime_commit",
        "source_git_commit", "source_tag", "app_version", "map_series", "base_map_version", "countries_public_key_hex")}
    data.update(runtime_components=items[:-1], signatures_verified=True, hardware_validated=False,
                installed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    fd, pending = tempfile.mkstemp(prefix=".comaps-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fchmod(handle.fileno(), 0o644)
            os.fsync(handle.fileno())
        os.replace(pending, RECEIPT)
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(pending):
            os.unlink(pending)


def apply(profile, descriptor, items):
    host_preflight()
    lock_fd = os.open("/run/lock/prepberlin-comaps-install.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run([FLATPAK, "remote-add", "--system", "--if-not-exists", "--from", profile["flatpak_remote"], str(descriptor)])
        verify_remote(profile["flatpak_remote"], profile)
        masks = run([FLATPAK, "mask", "--system"], capture=True).stdout.splitlines()
        deployment = []
        for item in items:
            current = existing_info(item["ref"], "--show-commit")
            origin = existing_info(item["ref"], "--show-origin") if current else profile["flatpak_remote"]
            verify_remote(origin, profile)
            pull, deploy = component_commands(profile, item, bool(current), origin)
            run(pull)
            local = run([OSTREE, f"--repo={REPO}", "rev-parse", f"{origin}:{item['ref']}"], capture=True).stdout.strip()
            if local != item["ostree_commit"]:
                raise ValueError("Der heruntergeladene Ref entspricht nicht dem festgelegten Commit")
            deployment.append((item, deploy, current))
        # All pinned payloads have been fetched before any deployment changes.
        for item, deploy, current in deployment:
            if current != item["ostree_commit"]:
                if item["ref"] in masks:
                    run([FLATPAK, "mask", "--system", "--remove", item["ref"]])
                try:
                    run(deploy)
                finally:
                    run([FLATPAK, "mask", "--system", item["ref"]])
            else:
                run([FLATPAK, "mask", "--system", item["ref"]])
            if existing_info(item["ref"], "--show-commit") != item["ostree_commit"]:
                raise ValueError("Installierter Commit entspricht nicht dem Runtimeprofil")
        if existing_info(profile["ref"], "--show-runtime") != profile["runtime_ref"].removeprefix("runtime/"):
            raise ValueError("CoMaps verlangt eine andere Runtime als das Profil")
        location = existing_info(profile["ref"], "--show-location")
        if not location or not Path(location).is_relative_to(Path("/var/lib/flatpak/app")):
            raise ValueError("Unerwarteter Installationsort der App")
        countries = Path(location) / "files/share/comaps/data/countries.txt"
        if countries.stat().st_size > 2 * 1024**2:
            raise ValueError("Unerwartet großer eingebauter Kartenkatalog")
        built_in = json.loads(countries.read_text())
        if built_in["map_series"] != profile["map_series"] or built_in["v"] != profile["base_map_version"]:
            raise ValueError("Installierte App und Kartenkompatibilitätsserie widersprechen sich")
        save_receipt(profile, items)
        print("CoMaps und festgelegte Runtimes installiert; Updates maskiert. Hardware-/Offline-Abnahme steht aus.")
    finally:
        os.close(lock_fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--apply", action="store_true", help="festgelegte Versionen ausdrücklich systemweit installieren")
    args = parser.parse_args(argv)
    try:
        profile, descriptor, items = load_profile(args.profile)
        print(f"PrepBerlin / CoMaps {profile['app_version']} / Kartenserie {profile['map_series']}")
        print("Speicher: Programme und Runtimes /var/lib/flatpak auf SSD; Kartendaten werden hier nicht geladen.")
        for item in items:
            print(f"{item['ref']}\n  {item['ostree_commit']}")
        if args.apply:
            apply(profile, descriptor, items)
        else:
            print("Nur Plan; keine Änderungen und kein Netzwerk. Bewusste Installation mit --apply.")
        return 0
    except (OSError, ValueError, KeyError, TypeError, configparser.Error, subprocess.SubprocessError) as exc:
        print(f"CoMaps-Installation abgebrochen: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
