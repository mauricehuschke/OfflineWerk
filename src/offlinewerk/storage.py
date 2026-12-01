"""Fail-closed external-volume access. Never silently use an internal directory."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import uuid as uuidlib

from .errors import OfflineError

DIRECTORIES = ("config", "state", "knowledge", "maps", "cloud", "work", "recovery", "staging")
ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")
RESERVE_BYTES = 20 * 1024**3
_MOUNT_CACHE = {}
_MOUNT_CACHE_LOCK = threading.Lock()


def identifier(value):
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise OfflineError("Ungültige Kennung; nur kleine Buchstaben, Ziffern, - und _.", "invalid_id")
    return value


def _command_json(args):
    try:
        result = subprocess.run(args, check=True, capture_output=True, text=True, timeout=10)
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise OfflineError("Datenträgerinformationen konnten nicht gelesen werden.", "volume_probe_failed") from exc


def _block_devices():
    data = _command_json(["lsblk", "--json", "--bytes", "--output", "PATH,TYPE,FSTYPE,UUID,LABEL,MOUNTPOINTS,SIZE,RM,TRAN"])
    rows = []

    def visit(items, external=False):
        for item in items:
            ext = external or item.get("tran") == "usb" or item.get("rm") in (True, 1, "1")
            rows.append({**item, "external": ext})
            visit(item.get("children", []), ext)

    visit(data.get("blockdevices", []))
    return rows


def inspect_mount(path):
    """Only a real, exactly matching mounted USB/removable ext4 filesystem qualifies."""
    original = Path(os.path.abspath(os.path.expanduser(str(path))))
    if original != original.resolve():
        raise OfflineError("Der Einhängepunkt darf kein symbolischer Link sein.", "unsafe_mount")
    if original in (Path("/"), Path("/home"), Path("/usr"), Path("/var"), Path("/tmp")):
        raise OfflineError("Ein Systemverzeichnis ist kein externer Datenträger.", "unsafe_mount")
    data = _command_json(["findmnt", "--json", "--mountpoint", str(original), "--output", "TARGET,SOURCE,FSTYPE,UUID,OPTIONS"])
    mounts = data.get("filesystems", [])
    if len(mounts) != 1 or mounts[0].get("target") != str(original):
        raise OfflineError("Die externe Festplatte ist nicht an diesem Pfad eingehängt.", "volume_missing")
    mount = mounts[0]
    fs_uuid = mount.get("uuid")
    if not fs_uuid:
        raise OfflineError("Der Datenträger hat keine erkennbare Dateisystem-UUID.", "volume_uuid_missing")
    devices = [d for d in _block_devices() if d.get("uuid") == fs_uuid]
    if len(devices) != 1 or not devices[0]["external"]:
        raise OfflineError("Erwartet wird eine eindeutig erkennbare USB-/Wechselplatte.", "not_external")
    if mount.get("fstype") != "ext4" or "ro" in mount.get("options", "").split(","):
        raise OfflineError("Benötigt wird eine beschreibbar eingehängte ext4-Partition.", "unsupported_filesystem")
    if not os.access(original, os.R_OK | os.W_OK | os.X_OK):
        raise OfflineError("Der angemeldete Benutzer hat keine Schreibrechte auf der Datenplatte.", "volume_permission")
    usage = shutil.disk_usage(original)
    return {"mount_path": str(original), "filesystem_uuid": fs_uuid, "fstype": "ext4",
            "external": True, "writable": True, "label": devices[0].get("label") or "",
            "total_bytes": usage.total, "free_bytes": usage.free, "size_bytes": usage.total}


def list_volumes():
    volumes = []
    for device in _block_devices():
        if not device.get("uuid"):
            continue
        for mount in device.get("mountpoints") or []:
            if not mount or mount == "/":
                continue
            row = {"mount_path": mount, "filesystem_uuid": device["uuid"],
                   "fstype": device.get("fstype"), "size_bytes": int(device.get("size") or 0),
                   "label": device.get("label") or "", "writable": False,
                   "eligible": False, "reason": ""}
            try:
                row.update(inspect_mount(mount))
                row["eligible"] = True
            except OfflineError as exc:
                row["reason"] = str(exc)
            volumes.append(row)
    return volumes


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _mount_fingerprint(path):
    """Kernel mount instance, not just an existing directory (no subprocesses).

    Replacing/unmounting a filesystem changes this identity. UUID/USB ancestry
    is checked in full once per identity by inspect_mount, never inferred here.
    """
    path = Path(path)
    if path != path.resolve():
        raise OfflineError("Der Einhängepunkt enthält einen symbolischen Link.", "unsafe_mount")
    def unescape(value):
        return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), value)
    try:
        matches = []
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            fields = line.split()
            separator = fields.index("-")
            if unescape(fields[4]) == str(path):
                matches.append((fields[0], fields[2], fields[3], fields[4], fields[5],
                                *fields[separator + 1:separator + 4]))
        if len(matches) != 1:
            raise OfflineError("Die externe Festplatte ist nicht eindeutig eingehängt.", "volume_missing")
        fingerprint = matches[0]
        device = path.stat().st_dev
        if fingerprint[1] != f"{os.major(device)}:{os.minor(device)}":
            raise OfflineError("Der Datenträger wurde während der Prüfung gewechselt.", "volume_changed")
        if fingerprint[5] != "ext4" or "ro" in fingerprint[4].split(",") or "ro" in fingerprint[7].split(","):
            raise OfflineError("Die Datenplatte ist nicht beschreibbar als ext4 eingehängt.", "volume_unavailable")
        return fingerprint
    except (OSError, ValueError, IndexError) as exc:
        raise OfflineError("Die Einbindung der Datenplatte kann nicht geprüft werden.", "volume_probe_failed") from exc


def _cached_mount_info(path, fingerprint):
    key = str(path)
    with _MOUNT_CACHE_LOCK:
        cached = _MOUNT_CACHE.get(key)
        if cached is None or cached[0] != fingerprint:
            info = inspect_mount(path)
            if _mount_fingerprint(path) != fingerprint:
                raise OfflineError("Der Datenträger wurde während der Prüfung gewechselt.", "volume_changed")
            if len(_MOUNT_CACHE) >= 64:
                _MOUNT_CACHE.clear()
            _MOUNT_CACHE[key] = (fingerprint, info)
        else:
            info = cached[1]
    usage = shutil.disk_usage(path)
    return {**info, "free_bytes": usage.free, "total_bytes": usage.total}


class Storage:
    def __init__(self, mount_path, filesystem_uuid, volume_id, *, inspector=None):
        self.mount_path = Path(os.path.abspath(str(mount_path)))
        self.root = self.mount_path / "offlinewerk"
        self.filesystem_uuid = filesystem_uuid
        self.volume_id = volume_id
        self._inspector = inspector
        self._fingerprint = None

    def validate(self):
        if self._inspector is not None:
            info = self._inspector(self.mount_path)
        else:
            fingerprint = _mount_fingerprint(self.mount_path)
            if self._fingerprint is not None and fingerprint != self._fingerprint:
                raise OfflineError("Die Datenplatte wurde während der Aufgabe neu eingehängt. Aufgabe erneut starten.", "volume_changed")
            info = _cached_mount_info(self.mount_path, fingerprint)
            self._fingerprint = fingerprint
        if info.get("filesystem_uuid") != self.filesystem_uuid:
            raise OfflineError("An diesem Pfad ist eine andere Festplatte eingehängt.", "wrong_volume")
        if info.get("fstype") != "ext4" or not info.get("external") or not info.get("writable"):
            raise OfflineError("Die Datenplatte ist nicht für Schreibzugriffe verfügbar.", "volume_unavailable")
        if self.root.is_symlink() or not self.root.is_dir():
            raise OfflineError("Der registrierte Datenbereich fehlt oder ist ein Link.", "volume_identity")
        marker = self.root / ".identity.json"
        if marker.is_symlink():
            raise OfflineError("Ungültige Datenträgerkennung.", "volume_identity")
        try:
            if marker.stat().st_size > 8192:
                raise ValueError("marker too big")
            identity = json.loads(marker.read_text(encoding="utf-8"))
            valid = identity.get("schema_version") == 1 and identity.get("volume_id") == self.volume_id
        except (OSError, ValueError, AttributeError) as exc:
            raise OfflineError("Die Identität des Datenbereichs kann nicht geprüft werden.", "volume_identity") from exc
        if not valid:
            raise OfflineError("Die registrierte Bibliothek stimmt nicht mit der HDD überein.", "volume_identity")
        return info

    def safe_path(self, relative):
        if not isinstance(relative, str) or "\x00" in relative or "\\" in relative:
            raise OfflineError("Ungültiger Datenpfad.", "unsafe_path")
        rel = Path(relative)
        if rel.is_absolute() or ".." in rel.parts:
            raise OfflineError("Der Datenpfad verlässt die Bibliothek.", "unsafe_path")
        current = self.root
        if current.is_symlink():
            raise OfflineError("Der Datenbereich darf kein Link sein.", "unsafe_path")
        for part in rel.parts:
            current = current / part
            if current.is_symlink():
                raise OfflineError("Symbolische Links sind in verwalteten Pfaden nicht erlaubt.", "unsafe_path")
            if current.exists() and current != self.root / rel and not current.is_dir():
                raise OfflineError("Ungültiger Zwischenpfad.", "unsafe_path")
        return current

    @contextlib.contextmanager
    def lock(self):
        self.validate()
        lock_path = self.safe_path("state/operation.lock")
        fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise OfflineError("Eine andere Aufgabe verwendet die Datenplatte bereits.", "busy") from exc
            self.validate()
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def ensure_space(self, required_bytes, reserve_bytes=RESERVE_BYTES):
        self.validate()
        if not isinstance(required_bytes, int) or required_bytes < 0 or reserve_bytes < 0:
            raise OfflineError("Ungültige Speicherplatzanforderung.", "invalid_size")
        if shutil.disk_usage(self.mount_path).free < required_bytes + reserve_bytes:
            raise OfflineError("Zu wenig freier Speicher einschließlich der Sicherheitsreserve.", "insufficient_space")

    def atomic_json(self, path, value):
        self.validate()
        try:
            rel = Path(path).relative_to(self.root)
        except ValueError as exc:
            raise OfflineError("Schreiben außerhalb der Datenplatte ist nicht erlaubt.", "unsafe_path") from exc
        target = self.safe_path(str(rel))
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        data = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(prefix=".pending-", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            self.validate()
            self.safe_path(str(rel))
            os.replace(tmp_name, target)
            fsync_directory(target.parent)
        finally:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(tmp_name)


def register_volume(mount_path, filesystem_uuid, *, inspector=None):
    probe = inspector or inspect_mount
    info = probe(mount_path)
    if not filesystem_uuid or info.get("filesystem_uuid") != filesystem_uuid:
        raise OfflineError("Die ausgewählte Festplatte hat sich geändert.", "wrong_volume")
    if info.get("fstype") != "ext4" or not info.get("external") or not info.get("writable"):
        raise OfflineError("Benötigt wird eine beschreibbare externe ext4-Partition.", "unsupported_filesystem")
    mount = Path(os.path.abspath(str(mount_path)))
    root = mount / "offlinewerk"
    if root.is_symlink():
        raise OfflineError("Der Datenbereich darf kein symbolischer Link sein.", "unsafe_path")
    marker = root / ".identity.json"
    if root.exists() and not marker.exists() and any(root.iterdir()):
        raise OfflineError("Der Ordner offlinewerk enthält nicht registrierte Dateien. Bitte anderen Datenordner vorbereiten.", "unmanaged_directory")
    root.mkdir(mode=0o700, exist_ok=True)
    if marker.is_symlink():
        raise OfflineError("Ungültige Identitätsdatei.", "unsafe_path")
    if marker.exists():
        try:
            if marker.stat().st_size > 8192:
                raise ValueError("marker too big")
            identity = json.loads(marker.read_text(encoding="utf-8"))
            if not isinstance(identity, dict) or identity.get("schema_version") != 1:
                raise ValueError("marker schema")
            volume_id = str(uuidlib.UUID(identity["volume_id"]))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise OfflineError("Vorhandene Bibliothekskennung ist beschädigt.", "volume_identity") from exc
    else:
        volume_id = str(uuidlib.uuid4())
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"schema_version": 1, "volume_id": volume_id}, handle)
            handle.flush()
            os.fsync(handle.fileno())
        fsync_directory(root)
    storage = Storage(mount, filesystem_uuid, volume_id, inspector=inspector)
    storage.validate()
    for name in DIRECTORIES:
        storage.safe_path(name).mkdir(mode=0o700, exist_ok=True)
    storage.validate()
    return storage
