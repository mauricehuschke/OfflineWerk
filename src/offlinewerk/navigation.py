"""Pinned native CoMaps runtime, private HDD profile and read-only map snapshot."""
from __future__ import annotations

import contextlib
import fcntl
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid

from .errors import OfflineError
from .storage import fsync_directory

APP_ID = "app.comaps.comaps"
SHA256 = re.compile(r"[a-f0-9]{64}\Z")
_PROBE_LOCK = threading.Lock()
_PROBE_CACHE = None
ARCHITECTURES = {"amd64": "x86_64", "arm64": "aarch64"}


@lru_cache(maxsize=1)
def debian_architecture():
    """The dpkg userspace architecture, independent of the kernel's uname."""
    try:
        probe = subprocess.run(["/usr/bin/dpkg", "--print-architecture"], capture_output=True,
                               text=True, timeout=5, check=True)
        architecture = probe.stdout.strip()
        if architecture not in ARCHITECTURES:
            raise ValueError("unsupported architecture")
        return architecture
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise OfflineError("Dieses System hat keine unterstützte Debian-Architektur (amd64/arm64).", "runtime_architecture") from exc


def profile_path_for_architecture(architecture):
    if architecture not in ARCHITECTURES:
        raise OfflineError("Für diese Architektur fehlt ein geprüftes CoMaps-Profil.", "runtime_architecture")
    name = f"comaps-{architecture}.json"
    installed = Path("/usr/share/offlinewerk/profiles") / name
    source = Path(__file__).resolve().parents[2] / "profiles" / name
    return installed if installed.exists() else source


def load_profile(architecture=None):
    architecture = architecture or debian_architecture()
    path = profile_path_for_architecture(architecture)
    try:
        if path.stat().st_size > 64 * 1024:
            raise ValueError("profile too large")
        value = json.loads(path.read_text())
        if value.get("schema_version") != 1 or value.get("app_id") != APP_ID:
            raise ValueError("profile")
        flatpak_arch = ARCHITECTURES[architecture]
        if value.get("debian_arch") != architecture or value.get("flatpak_arch") != flatpak_arch:
            raise ValueError("architecture")
        if value.get("ref") != f"app/{APP_ID}/{flatpak_arch}/stable":
            raise ValueError("application ref")
        if not SHA256.fullmatch(value.get("ostree_commit", "")):
            raise ValueError("commit")
        if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}", value.get("map_series", "")):
            raise ValueError("series")
        components = value.get("runtime_components")
        if not isinstance(components, list) or not 1 <= len(components) <= 10:
            raise ValueError("runtime")
        for component in components:
            if not isinstance(component, dict) or not SHA256.fullmatch(component.get("ostree_commit", "")):
                raise ValueError("runtime commit")
            if not re.fullmatch(r"runtime/[A-Za-z0-9._-]+/" + re.escape(flatpak_arch) + r"/[A-Za-z0-9._-]+", component.get("ref", "")):
                raise ValueError("runtime ref")
        return value
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        raise OfflineError("Das gepflegte CoMaps-Kompatibilitätsprofil fehlt oder ist ungültig.", "runtime_profile") from exc


def runtime_status(*, force=False):
    global _PROBE_CACHE
    with _PROBE_LOCK:
        now = time.monotonic()
        if not force and _PROBE_CACHE and now - _PROBE_CACHE[0] < 5:
            return dict(_PROBE_CACHE[1])
        result = {"available": False, "compatible": False, "app_id": APP_ID,
                  "commit": None, "expected_commit": None, "reason": "CoMaps ist noch nicht eingerichtet."}
        try:
            profile = load_profile()
            result.update(expected_commit=profile["ostree_commit"], series=profile["map_series"],
                          debian_arch=profile["debian_arch"], flatpak_arch=profile["flatpak_arch"],
                          app_version=profile.get("app_version"), hardware_validated=False)
            executable = shutil.which("flatpak")
            if not executable:
                raise OfflineError("Die im OfflineWerk-Abbild vorgesehene CoMaps-Laufzeit fehlt; Systemabbild prüfen.", "runtime_missing")
            references = [{"ref": profile["ref"], "ostree_commit": profile["ostree_commit"]}, *profile["runtime_components"]]
            for index, reference in enumerate(references):
                probe = subprocess.run([executable, "info", "--system", "--show-commit", reference["ref"]],
                                       capture_output=True, text=True, timeout=8, check=False)
                found = probe.stdout.strip()
                if index == 0:
                    result.update(available=probe.returncode == 0 and bool(SHA256.fullmatch(found)), commit=found or None)
                if probe.returncode or found != reference["ostree_commit"]:
                    raise OfflineError("CoMaps oder eine benötigte Laufzeit fehlt bzw. weicht vom freigegebenen Kompatibilitätsprofil ab.", "runtime_mismatch")
            result.update(compatible=True, reason="App und benötigte Laufzeiten entsprechen dem festgelegten Profil.")
        except (OfflineError, OSError, subprocess.SubprocessError) as exc:
            result["reason"] = str(exc)
        _PROBE_CACHE = (now, result)
        return dict(result)


def _read_verification(snapshot):
    path = snapshot / "verification.json"
    try:
        if path.is_symlink() or path.stat().st_size > 8 * 1024 * 1024:
            raise ValueError("verification")
        value = json.loads(path.read_text())
        files = value.get("files")
        if not isinstance(files, list) or not 2 <= len(files) <= 20000:
            raise ValueError("file list")
        names = set()
        for item in files:
            name = item.get("filename")
            if not isinstance(name, str) or not name.endswith(".mwm") or len(name) > 240:
                raise ValueError("filename")
            if name in names or Path(name).name != name or "\\" in name or ".." in name or any(ord(c) < 32 for c in name):
                raise ValueError("unsafe filename")
            names.add(name)
            file = snapshot / name
            if file.is_symlink() or not file.is_file() or file.stat().st_size != item.get("size_bytes"):
                raise ValueError("missing map")
        if not {"World.mwm", "WorldCoasts.mwm"}.issubset(names):
            raise ValueError("world files")
        return value, sorted(names)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        raise OfflineError("Die aktive Weltkartengeneration ist nicht konsistent; erneut prüfen.", "world_incomplete") from exc


def _copy_metadata(storage, source, destination):
    storage.validate()
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 8 * 1024 * 1024:
        raise OfflineError("Ungültige Weltkarten-Metadaten.", "world_incomplete")
    if destination.is_symlink():
        raise OfflineError("Der CoMaps-Metadatenpfad darf kein Link sein.", "unsafe_path")
    fd, pending = tempfile.mkstemp(prefix=".metadata-", dir=destination.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(source.read_bytes())
            handle.flush()
            os.fsync(handle.fileno())
        storage.validate()
        os.replace(pending, destination)
        fsync_directory(destination.parent)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(pending)


def prepare_profile(storage, world_status):
    """Called while navigation.lock is held. Never remove bookmarks or map files.

    Per-file symlinks are intentional here: CoMaps needs writable index dirs,
    but its source snapshot is exposed read-only inside the Flatpak namespace.
    """
    from .cli import application_environment
    storage.validate()
    profile = load_profile()
    version = str(world_status.get("version", ""))
    if (not re.fullmatch(r"\d{6}", version) or int(version) < profile.get("base_map_version", 999999)
            or world_status.get("series") != profile["map_series"]):
        raise OfflineError("Kartenstand und installierte CoMaps-Basis passen nicht zusammen.", "map_incompatible")
    snapshot = storage.safe_path(world_status["active_path"])
    _, names = _read_verification(snapshot)
    env = application_environment(storage, "comaps")
    writable = storage.safe_path("state/apps/comaps/writable")
    writable.mkdir(mode=0o700, parents=True, exist_ok=True)
    state_dir = storage.safe_path("state/apps/comaps/user-state")
    state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    env["XDG_STATE_HOME"] = str(state_dir)
    marker = storage.safe_path("state/apps/comaps/profile-binding.json")
    old_binding = {}
    if marker.exists():
        try:
            if marker.stat().st_size > 8192:
                raise ValueError("binding")
            old_binding = json.loads(marker.read_text())
            if not isinstance(old_binding, dict):
                raise ValueError("binding")
        except (ValueError, OSError) as exc:
            raise OfflineError("Das CoMaps-Profil muss vor einem Versionswechsel geprüft werden.", "profile_conflict") from exc
    bound_path = old_binding.get("active_path")
    old_version = str(old_binding.get("version", ""))
    pending = old_binding.get("pending", {})
    if not isinstance(pending, dict):
        raise OfflineError("Der angefangene CoMaps-Profilwechsel ist ungültig.", "profile_conflict")
    pending_version = str(pending.get("version", ""))
    known_versions = {v for v in (old_version, pending_version) if re.fullmatch(r"\d{6}", v)}
    numeric = [p for p in writable.iterdir() if re.fullmatch(r"\d{6}", p.name)]
    if any(p.is_symlink() or not p.is_dir() or p.name not in known_versions for p in numeric):
        raise OfflineError("Im CoMaps-Profil liegen nicht zugeordnete Kartendateien. Vor dem Start manuell prüfen.", "profile_conflict")
    desired = {"version": version, "active_path": world_status["active_path"]}
    storage.atomic_json(marker, {**old_binding, "schema_version": 1, "pending": desired})
    for existing in numeric:
        matches = existing.name == version and (bound_path == world_status["active_path"] or pending == desired)
        if not matches:
            retired = storage.safe_path("state/apps/comaps/retired")
            retired.mkdir(mode=0o700, parents=True, exist_ok=True)
            storage.validate()
            os.rename(existing, retired / (existing.name + "-" + uuid.uuid4().hex))
    map_dir = writable / version
    if not map_dir.exists():
        storage.validate()
        map_dir.mkdir(mode=0o700)
    for name in names:
        storage.validate()
        target = snapshot / name
        link = map_dir / name
        if link.is_symlink():
            if os.readlink(link) != str(target):
                raise OfflineError("Ein CoMaps-Kartenverweis zeigt auf einen unerwarteten Bestand.", "profile_conflict")
        elif link.exists():
            raise OfflineError("CoMaps hat eigene Kartendateien im verwalteten Profil; keine Dateien wurden überschrieben.", "profile_conflict")
        else:
            link.symlink_to(target)
    _copy_metadata(storage, snapshot / "countries.txt", writable / "countries.txt")
    _copy_metadata(storage, snapshot / "countries.txt.sig", writable / "countries.txt.sig")
    storage.atomic_json(marker, {"schema_version": 1, "version": version, "active_path": world_status["active_path"]})
    env["MWM_WRITABLE_DIR"] = str(writable)
    env["MWM_RESOURCES_DIR"] = "/app/share/comaps/data"
    grants = [Path(env[key]) for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "TMPDIR")]
    return profile, env, writable, snapshot, grants


def flatpak_command(profile, env, writable, snapshot, grants):
    executable = shutil.which("flatpak")
    if not executable:
        raise OfflineError("Flatpak fehlt.", "runtime_missing")
    architecture = profile.get("debian_arch")
    flatpak_arch = ARCHITECTURES.get(architecture)
    if not flatpak_arch or profile.get("flatpak_arch") != flatpak_arch:
        raise OfflineError("Ungültige CoMaps-Zielarchitektur.", "runtime_architecture")
    command = [executable, "run", "--system", "--arch=" + flatpak_arch, "--branch=stable", "--die-with-parent", "--unshare=network", "--nofilesystem=host:reset"]
    for path in [writable, *grants]:
        if ":" in str(path):
            raise OfflineError("Der CoMaps-Mountpfad darf keinen Doppelpunkt enthalten.", "unsafe_path")
        command.append("--filesystem=" + str(path) + ":rw")
    if ":" in str(snapshot):
        raise OfflineError("Der CoMaps-Mountpfad darf keinen Doppelpunkt enthalten.", "unsafe_path")
    command.append("--filesystem=" + str(snapshot) + ":ro")
    for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "TMPDIR", "MWM_WRITABLE_DIR", "MWM_RESOURCES_DIR"):
        command.append("--env=" + key + "=" + env[key])
    command.append(profile["app_id"])
    return command


def launch(storage):
    from .worldmaps import WorldMapManager
    from .cli import run_managed
    runtime = runtime_status(force=True)
    if not runtime["compatible"]:
        raise OfflineError(runtime["reason"], "runtime_mismatch")
    status = WorldMapManager(storage).status()
    if not status.get("ready"):
        raise OfflineError("Zuerst das vollständige kompatible Weltarchiv laden und prüfen.", "world_incomplete")
    path = storage.safe_path("state/navigation.lock")
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise OfflineError("Die verwaltete Navigation läuft bereits.", "busy") from exc
        profile, env, writable, snapshot, grants = prepare_profile(storage, status)
        command = flatpak_command(profile, env, writable, snapshot, grants)
        return run_managed(command, storage, env)
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
