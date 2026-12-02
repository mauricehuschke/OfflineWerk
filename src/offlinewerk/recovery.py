"""Verified import, consistent backup, and non-destructive recovery generations."""
from __future__ import annotations

import contextlib
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import stat
import subprocess
import tempfile

from .errors import OfflineError
from .storage import fsync_directory, identifier, inspect_mount, _mount_fingerprint

CHUNK_BYTES = 2 * 1024 * 1024
MAX_FILES = 250000
MANIFEST_LIMIT = 64 * 1024 * 1024


def _absolute_directory(path):
    path = Path(path)
    if not path.is_absolute() or path != path.resolve() or not path.is_dir():
        raise OfflineError("Ein vorhandener absoluter Verzeichnispfad ohne Links wird benötigt.", "unsafe_path")
    return path


def _tree(root):
    files, directories = [], []
    root = _absolute_directory(root)
    for directory, names, filenames in os.walk(root, followlinks=False):
        parent = Path(directory)
        for name in sorted(names):
            child = parent / name
            if child.is_symlink() or "\\" in name:
                raise OfflineError("Verzeichnisse mit symbolischen Links werden nicht importiert.", "unsafe_path")
            directories.append(child.relative_to(root).as_posix())
        for name in sorted(filenames):
            child = parent / name
            if child.is_symlink() or not stat.S_ISREG(child.lstat().st_mode) or "\\" in name:
                raise OfflineError("Nur gewöhnliche Dateien ohne Links werden gesichert.", "unsafe_path")
            files.append(child)
            if len(files) > MAX_FILES:
                raise OfflineError("Dateigrenze überschritten; kleinere Sammlungen sichern.", "too_many_files")
    return sorted(files), sorted(directories)


def _hash(path, validate=lambda: None):
    digest = hashlib.sha256()
    count = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise OfflineError("Unerwarteter Dateityp.", "unsafe_path")
        while data := handle.read(CHUNK_BYTES):
            validate()
            digest.update(data)
            count += len(data)
    return digest.hexdigest(), count


def _sqlite(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        return handle.read(16) == b"SQLite format 3\0"


def _copy_file(source, destination, validate=lambda: None, *, sqlite_backup=True):
    validate()
    before = source.stat()
    if sqlite_backup and _sqlite(source):
        with contextlib.closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5)) as src:
            src.execute("PRAGMA trusted_schema=OFF")
            src.execute("PRAGMA temp_store=MEMORY")
            with contextlib.closing(sqlite3.connect(destination)) as dst:
                dst.execute("PRAGMA synchronous=EXTRA")
                dst.execute("PRAGMA temp_store=MEMORY")
                src.backup(dst, pages=256, progress=lambda *_: validate())
                # A portable snapshot must not require/create WAL sidecars.
                dst.execute("PRAGMA journal_mode=DELETE")
                if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise OfflineError("Datenbanksicherung ist nicht konsistent.", "database_corrupt")
                dst.commit()
        kind = "sqlite-backup"
    else:
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as src, open(destination, "xb") as dst:
            opened = os.fstat(src.fileno())
            if not stat.S_ISREG(opened.st_mode) or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
                raise OfflineError("Quelldatei wurde gewechselt.", "source_changed")
            while block := src.read(CHUNK_BYTES):
                validate()
                dst.write(block)
            dst.flush()
            os.fsync(dst.fileno())
        after = source.stat()
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise OfflineError("Quelldatei wurde während der Kopie geändert.", "source_changed")
        kind = "file"
    os.chmod(destination, 0o600)
    validate()
    digest, size = _hash(destination, validate)
    return {"sha256": digest, "size_bytes": size, "kind": kind}


def _write_json(path, value):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    fsync_directory(path.parent)


def _second_device(path, storage):
    """Require a mounted, writable, independent physical USB/ext4 device."""
    parent = _absolute_directory(path if Path(path).exists() else Path(path).parent)
    if parent == storage.root or storage.root in parent.parents or parent.stat().st_dev == storage.mount_path.stat().st_dev:
        raise OfflineError("Eine Sicherung braucht einen zweiten unabhängigen Datenträger.", "backup_same_device")
    try:
        result = subprocess.run(["findmnt", "--json", "--target", str(parent), "--output", "TARGET"], check=True,
                                capture_output=True, text=True, timeout=10)
        mounts = json.loads(result.stdout)["filesystems"]
        if len(mounts) != 1:
            raise ValueError("mount")
        info = inspect_mount(mounts[0]["target"])
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        raise OfflineError("Sicherungsdatenträger konnte nicht geprüft werden.", "backup_destination") from exc
    if info["filesystem_uuid"] == storage.filesystem_uuid:
        raise OfflineError("Quelle und Sicherung liegen auf demselben Dateisystem.", "backup_same_device")
    from .provisioning import scan_devices
    rows = scan_devices()["devices"]
    def ancestry(uuid):
        matches = [row for row in rows if row.get("uuid") == uuid]
        if len(matches) != 1:
            raise OfflineError("Physischer Sicherungsdatenträger ist nicht eindeutig.", "backup_destination")
        item, seen = matches[0], set()
        while item.get("parent"):
            if item["path"] in seen:
                raise OfflineError("Mehrdeutige Datenträgerhierarchie.", "backup_destination")
            seen.add(item["path"])
            parents = [row for row in rows if row["path"] == item["parent"]]
            if len(parents) != 1:
                raise OfflineError("Datenträgerhierarchie fehlt.", "backup_destination")
            item = parents[0]
        return item["path"]
    if ancestry(storage.filesystem_uuid) == ancestry(info["filesystem_uuid"]):
        raise OfflineError("Zwei Partitionen derselben Platte sind keine unabhängige Sicherung.", "backup_same_device")
    return {"mount_path": info["mount_path"], "filesystem_uuid": info["filesystem_uuid"], "device": parent.stat().st_dev}


def import_tree(storage, source, import_id):
    """Copy a selected existing directory into a fresh verified import generation."""
    identifier(import_id)
    source = _absolute_directory(source)
    if source == storage.root or storage.root in source.parents or source in storage.root.parents:
        raise OfflineError("Importquelle und OfflineWerk-Bibliothek dürfen sich nicht überlappen.", "unsafe_path")
    files, directories = _tree(source)
    databases = {p for p in files if _sqlite(p)}
    sidecars = {Path(str(db)+suffix) for db in databases for suffix in ('-wal','-shm','-journal')}
    files = [p for p in files if p not in sidecars]
    with storage.lock():
        destination = storage.safe_path(f"library/imports/{import_id}")
        if destination.exists():
            raise OfflineError("Diese Importkennung ist bereits vorhanden.", "already_exists")
        storage.ensure_space(sum(p.stat().st_size for p in files))
        stage = storage.safe_path(f"staging/import-{secrets.token_hex(16)}")
        stage.mkdir(mode=0o700)
        try:
            for name in directories:
                (stage/name).mkdir(mode=0o700, parents=True, exist_ok=True)
            entries = []
            for path in files:
                relative = path.relative_to(source).as_posix()
                target = stage / relative
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                entries.append({"path": relative, **_copy_file(path, target, storage.validate)})
            manifest = {"schema_version": 1, "kind": "verified-import", "id": import_id,
                        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "files": entries}
            # Keep metadata separately, so a user file named manifest.json is safe.
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            storage.validate()
            os.rename(stage, destination)
            fsync_directory(destination.parent)
            storage.atomic_json(storage.safe_path(f"state/imports/{import_id}.json"), manifest)
            return {"ok": True, "path": destination.relative_to(storage.root).as_posix(), "files": len(entries),
                    "bytes": sum(row["size_bytes"] for row in entries), "verified": True}
        finally:
            if stage.exists():
                shutil.rmtree(stage)


class RecoveryManager:
    def __init__(self, storage, *, destination_inspector=None):
        self.storage = storage
        self.destination_inspector = destination_inspector or _second_device
        self._custom_destination = destination_inspector is not None

    def _checked_destination(self, path):
        initial = self.destination_inspector(path, self.storage)
        fingerprint = None if self._custom_destination else _mount_fingerprint(initial['mount_path'])
        def validate():
            self.storage.validate()
            if self._custom_destination:
                unchanged = self.destination_inspector(path, self.storage) == initial
            else:
                unchanged = (_mount_fingerprint(initial['mount_path']) == fingerprint
                             and Path(path).resolve() == Path(path)
                             and Path(path).stat().st_dev == initial['device'])
            if not unchanged:
                raise OfflineError("Sicherungsdatenträger wurde gewechselt.", "device_changed")
        return validate

    def backup(self, destination):
        store = self.storage
        destination = Path(destination)
        if not destination.is_absolute() or destination.exists() or destination.is_symlink():
            raise OfflineError("Eine neue absolute Sicherungsadresse wird benötigt.", "backup_destination")
        _absolute_directory(destination.parent)
        validate = self._checked_destination(destination.parent)
        with store.lock():
            validate()
            files, directories = _tree(store.root)
            database_paths = {path for path in files if _sqlite(path)}
            sidecars = {Path(str(db)+suffix) for db in database_paths for suffix in ('-wal','-shm','-journal')}
            files = [p for p in files if p != store.root/'state/operation.lock' and p not in sidecars]
            required = sum(p.stat().st_size for p in files)
            if shutil.disk_usage(destination.parent).free < required + 1024**3:
                raise OfflineError("Zu wenig Platz für eine vollständige Sicherung mit Reserve.", "insufficient_space")
            stage = Path(tempfile.mkdtemp(prefix=".offlinewerk-backup-", dir=destination.parent))
            try:
                payload = stage/'data'
                payload.mkdir(mode=0o700)
                for name in directories:
                    (payload/name).mkdir(mode=0o700, parents=True, exist_ok=True)
                entries = []
                for source in files:
                    validate()
                    relative = source.relative_to(store.root).as_posix()
                    target = payload/relative
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    entries.append({"path": relative, **_copy_file(source, target, validate)})
                manifest = {"schema_version": 1, "kind": "offlinewerk-backup", "volume_id": store.volume_id,
                            "source_filesystem_uuid": store.filesystem_uuid,
                            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "directories": directories, "files": entries, "complete": True}
                _write_json(stage/'manifest.json', manifest)
                self.verify(stage, validate=validate)
                validate()
                os.rename(stage, destination)
                fsync_directory(destination.parent)
                return {"ok": True, "path": str(destination), "files": len(entries),
                        "bytes": sum(row["size_bytes"] for row in entries), "verified": True,
                        "manifest_sha256": _hash(destination/'manifest.json')[0]}
            finally:
                if stage.exists():
                    shutil.rmtree(stage)

    def verify(self, backup_directory, *, validate=lambda: None):
        backup = _absolute_directory(backup_directory)
        manifest_path = backup/'manifest.json'
        if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.stat().st_size > MANIFEST_LIMIT:
            raise OfflineError("Sicherungsmanifest fehlt oder ist ungültig.", "backup_corrupt")
        try:
            manifest = json.loads(manifest_path.read_text())
            if (not isinstance(manifest, dict) or manifest.get('schema_version') != 1 or manifest.get('kind') != 'offlinewerk-backup'
                    or manifest.get('complete') is not True or not isinstance(manifest.get('files'), list)
                    or len(manifest['files']) > MAX_FILES or not isinstance(manifest.get('directories'), list)):
                raise ValueError('manifest')
            expected = {}
            for entry in manifest['files']:
                name = entry['path']
                relative = Path(name)
                if not isinstance(name, str) or relative.is_absolute() or '..' in relative.parts or '\\' in name or not name or name in expected:
                    raise ValueError('path')
                if entry.get('kind') not in ('file','sqlite-backup') or not isinstance(entry['size_bytes'],int) or entry['size_bytes'] < 0:
                    raise ValueError('entry')
                expected[name] = entry
            files, directories = _tree(backup/'data')
            actual = {p.relative_to(backup/'data').as_posix():p for p in files}
            if set(actual) != set(expected) or directories != sorted(manifest['directories']):
                raise ValueError('inventory')
            for name, path in actual.items():
                digest, size = _hash(path, validate)
                if size != expected[name]['size_bytes'] or digest != expected[name]['sha256']:
                    raise ValueError('hash')
                if expected[name]['kind'] == 'sqlite-backup':
                    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
                        db.execute('PRAGMA trusted_schema=OFF')
                        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                            raise ValueError('database')
            identity = json.loads((backup/'data/.identity.json').read_text())
            if identity.get('schema_version') != 1 or identity.get('volume_id') != manifest.get('volume_id'):
                raise ValueError('identity')
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error) as exc:
            raise OfflineError("Sicherung ist unvollständig, verändert oder beschädigt.", "backup_corrupt") from exc
        return manifest

    def restore(self, backup_directory):
        store = self.storage
        backup = _absolute_directory(backup_directory)
        validate_backup = self._checked_destination(backup)
        manifest = self.verify(backup, validate=validate_backup)
        with store.lock():
            validate_backup()
            store.ensure_space(sum(row['size_bytes'] for row in manifest['files']))
            restore_id = 'restore-' + secrets.token_hex(16)
            directory = store.safe_path('recovery/restores/'+restore_id)
            directory.mkdir(mode=0o700, parents=True)
            payload = directory/'data'
            payload.mkdir(mode=0o700)
            try:
                for name in manifest['directories']:
                    (payload/name).mkdir(mode=0o700, parents=True, exist_ok=True)
                for entry in manifest['files']:
                    source = backup/'data'/entry['path']
                    target = payload/entry['path']
                    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    copied = _copy_file(source,target,validate_backup,sqlite_backup=False)
                    if copied['sha256'] != entry['sha256'] or copied['size_bytes'] != entry['size_bytes']:
                        raise OfflineError("Sicherungsquelle wurde während der Wiederherstellung verändert.", "backup_corrupt")
                _write_json(directory/'manifest.json',manifest)
                self.verify(directory,validate=store.validate)
                receipt = {'schema_version':1,'restore_id':restore_id,'target_volume_id':store.volume_id,
                           'source_volume_id':manifest['volume_id'],'status':'verified-separate-generation',
                           'live_data_unchanged':True,'activation_confirmation':'REPLACE EMPTY '+store.volume_id}
                store.atomic_json(directory/'receipt.json',receipt)
                return {'ok':True,**receipt,'path':directory.relative_to(store.root).as_posix()}
            except Exception:
                # Preserve a partial generation for diagnosis; never mark it verified.
                raise

    def activate_empty_volume(self, restore_id, confirmation):
        """Atomically exchange only a fresh/empty library with a verified restore.

        Existing personal data always blocks activation. The caller must rebind
        the returned filesystem UUID/volume identity before using the library.
        """
        identifier(restore_id)
        store = self.storage
        if confirmation != 'REPLACE EMPTY '+store.volume_id:
            raise OfflineError("Die Bestätigung für die leere Zielbibliothek fehlt.", "confirmation_required")
        with store.lock():
            directory = store.safe_path('recovery/restores/'+restore_id)
            receipt_path = directory/'receipt.json'
            if receipt_path.is_symlink() or not receipt_path.is_file():
                raise OfflineError("Geprüfter Wiederherstellungsstand fehlt.", "restore_missing")
            receipt = json.loads(receipt_path.read_text())
            if receipt.get('status') != 'verified-separate-generation' or receipt.get('target_volume_id') != store.volume_id:
                raise OfflineError("Wiederherstellungsziel stimmt nicht überein.", "restore_missing")
            manifest = self.verify(directory,validate=store.validate)
            files,_ = _tree(store.root)
            allowed = {'.identity.json','state/operation.lock','recovery/host-binding.json'}
            for path in files:
                relative = path.relative_to(store.root).as_posix()
                if relative not in allowed and not relative.startswith('recovery/restores/'+restore_id+'/'):
                    raise OfflineError("Die Zielbibliothek enthält bereits Daten; getrennten Wiederherstellungsstand verwenden.", "restore_would_overwrite")
            temporary_name = '.offlinewerk-restored-'+secrets.token_hex(16)
            temporary = store.mount_path/temporary_name
            if temporary.exists() or temporary.is_symlink():
                raise OfflineError("Wiederherstellungsadresse ist belegt.", "unsafe_path")
            libc = ctypes.CDLL(None,use_errno=True)
            rename = getattr(libc,'renameat2',None)
            if rename is None:
                raise OfflineError("Atomarer Verzeichnistausch wird nicht unterstützt.", "atomic_restore_unavailable")
            rename.argtypes = [ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
            rename.restype = ctypes.c_int
            store.validate()
            os.rename(directory/'data',temporary)
            swapped = False
            try:
                fd = os.open(store.mount_path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
                try:
                    store.validate()
                    if rename(fd,b'offlinewerk',fd,temporary_name.encode(),2) != 0:
                        raise OSError(ctypes.get_errno(),'atomic directory exchange failed')
                    swapped = True
                    os.fsync(fd)
                finally:
                    os.close(fd)
            finally:
                if not swapped:
                    os.rename(temporary,directory/'data')
            return {'ok':True,'activated':True,'requires_host_binding':True,'mount_path':str(store.mount_path),
                    'filesystem_uuid':store.filesystem_uuid,'volume_id':manifest['volume_id'],
                    'previous_empty_library':temporary_name}
