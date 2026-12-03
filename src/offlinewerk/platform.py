"""Application-owned state on a verified volume, with an explicit layout upgrade.

Registry and status reads never create directories or databases. The legacy
content/cloud managers retain authority over their existing JSON until their
own migration is implemented; layout 2 records that ownership rather than
silently introducing a second writer.
"""
from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import time
import unicodedata
import uuid

from . import __version__
from .errors import OfflineError
from .storage import fsync_directory, identifier

LAYOUT_VERSION = 2
STATE_SCHEMA_VERSION = 1
APPLICATION_ID = 0x4F574B31
MAX_JSON_BYTES = 16 * 1024 * 1024
MAX_RECORD_BYTES = 64 * 1024
MAX_RECORDS = 100000

# Packaged declarations only: writable-volume manifests cannot install code.
APPLICATIONS = (
    ("dashboard", "Dashboard", "Zentrale", "Status, search and local settings", "Status, Suche und lokale Einstellungen", True, False),
    ("files", "Files", "Dateien", "Your local documents and records", "Deine lokalen Dokumente und Einträge", True, False),
    ("knowledge", "Knowledge", "Wissen", "Knowledge archives and bookmarks", "Wissensarchive und Lesezeichen", True, True),
    ("maps", "Maps", "Karten", "Map collections and native navigation", "Kartensammlungen und native Navigation", True, True),
    ("media", "Media", "Medien", "Music, pictures and video collections", "Musik-, Bilder- und Videosammlungen", True, True),
    ("cloud", "Cloud2OfflineWerk", "Cloud2OfflineWerk", "Local copies of cloud and NAS files", "Lokale Kopien von Cloud- und NAS-Dateien", True, True),
    ("first-aid", "First aid", "Erste Hilfe", "First-aid library and review status", "Erste-Hilfe-Bibliothek und Prüfstatus", True, True),
    ("preparedness", "Preparedness", "Vorsorge", "Household plans and practical checklists", "Haushaltspläne und praktische Checklisten", True, True),
    ("outdoors", "Outdoors", "Draußen", "Practical outdoor learning", "Praktisches Lernen für unterwegs", True, True),
    ("nature", "European nature fieldbook", "Europäisches Naturbuch", "Herbs, fruits, fungi and medicinal plants", "Wildkräuter, Früchte, Pilze und Heilpflanzen", True, True),
    ("repair", "Repair and energy", "Reparatur und Energie", "Equipment records and maintenance", "Geräteunterlagen und Wartung", True, True),
)
APP_IDS = tuple(item[0] for item in APPLICATIONS)
LEGACY_FILES = {
    "config/sources.json": "knowledge", "state/content.json": "knowledge",
    "state/last-content-run.json": "knowledge", "config/cloud.json": "cloud",
    "state/cloud.json": "cloud", "state/last-cloud-run.json": "cloud",
    "state/world.json": "maps", "state/world-plan.json": "maps",
    "state/world-progress.json": "maps", "state/last-job.json": "dashboard",
}
LAYOUT_DIRECTORIES = (
    "library/documents", "library/music", "library/pictures", "library/videos", "library/recordings",
    "system/catalog", "system/updates", "system/jobs", "system/health", "security/vault", "exports",
)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _language(language):
    if language not in ("en", "de"):
        raise OfflineError("Unsupported interface language.", "invalid_language")
    return language


def registry(language="en"):
    """Return packaged application declarations, without requiring a data disk."""
    language = _language(language)
    from .runtime_components import snapshot
    inventory = snapshot()
    installed = {item['app_id']: item for item in inventory['components'] if item['type'] == 'application'}
    unavailable = {item.get('app_id'): item for item in inventory['unavailable']}
    return [
        {"id": app_id, "title": de if language == "de" else en,
         "description": desc_de if language == "de" else desc_en,
         "route": "/dashboard#app=" + app_id, "component_version": installed.get(app_id, {}).get('version'),
         "package": installed.get(app_id, {}).get('package', 'offlinewerk-app-' + app_id),
         "installation_mode": inventory['mode'],
         "component_error": unavailable.get(app_id, {}).get('code') if app_id not in installed else None,
         "state_schema_version": STATE_SCHEMA_VERSION, "read_schema_range": [1, 1],
         "write_schema_range": [1, 1], "implemented": implemented and app_id in installed,
         "content_required": content_required, "capabilities": ["records", "search", "backup"],
         "database_path": f"apps/{app_id}/state/state.sqlite"}
        for app_id, en, de, desc_en, desc_de, implemented, content_required in APPLICATIONS
    ]


def _app_id(value):
    identifier(value)
    if value not in APP_IDS:
        raise OfflineError("Application is not registered by the installed package.", "unknown_app")
    return value


def _json_bytes(value, maximum=MAX_RECORD_BYTES):
    try:
        data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeError) as exc:
        raise OfflineError("The record must contain finite, JSON-compatible values.", "invalid_record") from exc
    if len(data) > maximum:
        raise OfflineError("The record exceeds its size limit.", "record_too_large")
    return data


def _read_bytes(storage, relative, limit=MAX_JSON_BYTES):
    storage.validate()
    path = storage.safe_path(relative)
    with path.open("rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise OfflineError("State file is not a bounded regular file.", "state_corrupt")
        data = handle.read(limit + 1)
    storage.validate()
    if len(data) > limit:
        raise OfflineError("State file exceeds its size limit.", "state_corrupt")
    return data


def _read_json(storage, relative, default=None, limit=MAX_JSON_BYTES):
    path = storage.safe_path(relative)
    if not path.exists():
        return default
    try:
        value = json.loads(_read_bytes(storage, relative, limit), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise OfflineError("A stored state file is invalid JSON.", "state_corrupt") from exc
    return value


def _mkdir(storage, relative):
    storage.validate()
    path = storage.safe_path(relative)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    storage.validate()
    storage.safe_path(relative)
    return path


def _write_bytes(storage, relative, data):
    path = storage.safe_path(relative)
    _mkdir(storage, str(path.parent.relative_to(storage.root)))
    fd, pending = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        storage.validate()
        storage.safe_path(relative)
        os.replace(pending, path)
        fsync_directory(path.parent)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(pending)


def _layout(storage, required=False):
    storage.validate()
    value = _read_json(storage, "layout.json", limit=128 * 1024)
    if value is None:
        if required:
            raise OfflineError("Prepare the application data layout first.", "migration_required")
        return None
    if (not isinstance(value, dict) or value.get("schema_version") != 1
            or value.get("volume_id") != storage.volume_id):
        raise OfflineError("The application layout does not match this volume.", "layout_corrupt")
    if value.get("data_layout_version") != LAYOUT_VERSION:
        raise OfflineError("This application cannot read or write the data layout.", "layout_incompatible")
    expected = {app_id: f"apps/{app_id}/state/state.sqlite" for app_id in APP_IDS}
    previous = {key: path for key, path in expected.items() if key != "nature"}
    if value.get("databases") not in (expected, previous) or value.get("state_schema_version") != STATE_SCHEMA_VERSION:
        raise OfflineError("The declared application ownership is incompatible.", "layout_incompatible")
    return value


def _database_path(storage, app_id):
    storage.validate()
    relative = f"apps/{_app_id(app_id)}/state/state.sqlite"
    path = storage.safe_path(relative)
    if not path.is_file():
        raise OfflineError("An application database is missing; it was not replaced with an empty one.", "database_missing")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise OfflineError("The application database is not a private regular file.", "unsafe_path")
    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = storage.safe_path(relative + suffix)
        if sidecar.exists() and (not sidecar.is_file() or sidecar.stat().st_nlink != 1):
            raise OfflineError("An application database sidecar is unsafe.", "unsafe_path")
    with path.open("rb") as handle:
        header = handle.read(100)
    if len(header) < 100 or not header.startswith(b"SQLite format 3\x00"):
        raise OfflineError("An application database is corrupt.", "database_corrupt")
    # Refuse WAL before SQLite could create sidecars during a supposedly read-only
    # status check. This generation only supports rollback-journal databases.
    if header[18:20] != b"\x01\x01":
        raise OfflineError("This database requires an unsupported journal mode.", "database_incompatible")
    return path


def _connect(storage, app_id, *, write=False, require_layout=True):
    if require_layout:
        _layout(storage, required=True)
    path = _database_path(storage, app_id)
    uri = path.as_uri() + ("?mode=rw" if write else "?mode=ro")
    connection = sqlite3.connect(uri, uri=True, timeout=2, isolation_level=None)
    try:
        connection.row_factory = sqlite3.Row
        connection.enable_load_extension(False)
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.execute("PRAGMA temp_store=MEMORY")
        if not write:
            connection.execute("PRAGMA query_only=ON")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        app_magic = connection.execute("PRAGMA application_id").fetchone()[0]
        if version != STATE_SCHEMA_VERSION or app_magic != APPLICATION_ID:
            raise OfflineError("The database schema is incompatible with this application.", "database_incompatible")
        owner = connection.execute("SELECT value FROM metadata WHERE key='app_id'").fetchone()
        if owner is None or owner[0] != app_id:
            raise OfflineError("A database belongs to another application.", "database_owner")
        connection.execute("SELECT kind,record_id,payload,title,search_text,revision,updated_at FROM records LIMIT 0")
        connection.execute("SELECT source_path,sha256,bytes,entry_count,authority FROM migration_references LIMIT 0")
        generation = connection.execute("SELECT value FROM metadata WHERE key='revision'").fetchone()
        if generation is None or not str(generation[0]).isdigit():
            raise OfflineError("The application revision counter is invalid.", "database_corrupt")
        if connection.execute("SELECT COUNT(*) FROM sqlite_master WHERE type IN ('trigger','view')").fetchone()[0]:
            raise OfflineError("Unexpected executable schema objects in application state.", "database_incompatible")
        if connection.execute("PRAGMA journal_mode").fetchone()[0].lower() != "delete":
            raise OfflineError("Unsupported application journal mode.", "database_incompatible")
        if write:
            connection.execute("PRAGMA synchronous=EXTRA")
            if connection.execute("PRAGMA synchronous").fetchone()[0] != 3:
                raise OfflineError("The requested database durability mode is unavailable.", "database_incompatible")
        storage.validate()
        return connection
    except BaseException:
        connection.close()
        raise


def _verified_backup(storage, source, destination):
    """Consistent SQLite copy; caller holds the volume's writer lock."""
    destination = storage.safe_path(str(destination.relative_to(storage.root)))
    if destination.exists():
        raise OfflineError("The backup destination already exists.", "destination_exists")
    _mkdir(storage, str(destination.parent.relative_to(storage.root)))
    storage.ensure_space(max(1024 * 1024, source.execute("PRAGMA page_count").fetchone()[0] * source.execute("PRAGMA page_size").fetchone()[0]))
    fd, pending = tempfile.mkstemp(prefix=".backup-", suffix=".sqlite", dir=destination.parent)
    os.close(fd)
    target = sqlite3.connect(pending, isolation_level=None)
    target.execute("PRAGMA temp_store=MEMORY")
    target.execute("PRAGMA journal_mode=DELETE")
    target.execute("PRAGMA synchronous=EXTRA")
    deadline = time.monotonic() + 300
    def progress(_status, _remaining, _total):
        storage.validate()
        if time.monotonic() > deadline:
            raise OfflineError("Database backup timed out.", "backup_timeout")
    try:
        source.backup(target, pages=128, progress=progress, sleep=0.01)
        if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise OfflineError("Database backup integrity check failed.", "backup_invalid")
        target.close()
        with open(pending, "rb") as handle:
            os.fsync(handle.fileno())
        storage.validate()
        storage.safe_path(str(destination.relative_to(storage.root)))
        os.replace(pending, destination)
        fsync_directory(destination.parent)
        return {"path": str(destination.relative_to(storage.root)), "bytes": destination.stat().st_size,
                "sha256": hashlib.sha256(destination.read_bytes()).hexdigest()}
    finally:
        target.close()
        with contextlib.suppress(FileNotFoundError):
            os.unlink(pending)


class AppState:
    """Short, independent transactions in one registered application's database."""

    def __init__(self, storage, app_id):
        self.storage = storage
        self.app_id = _app_id(app_id)

    @staticmethod
    def _record(row):
        return {"kind": row["kind"], "id": row["record_id"], "data": json.loads(row["payload"]),
                "revision": row["revision"], "updated_at": row["updated_at"]}

    def list_records(self, kind, *, limit=200, offset=0):
        identifier(kind)
        if type(limit) is not int or not 1 <= limit <= 1000 or type(offset) is not int or offset < 0:
            raise OfflineError("Invalid record page.", "invalid_request")
        with contextlib.closing(_connect(self.storage, self.app_id)) as connection:
            rows = connection.execute("SELECT * FROM records WHERE kind=? ORDER BY updated_at DESC,record_id LIMIT ? OFFSET ?", (kind, limit, offset)).fetchall()
            self.storage.validate()
        return [self._record(row) for row in rows]

    def get_record(self, kind, record_id):
        identifier(kind)
        identifier(record_id)
        with contextlib.closing(_connect(self.storage, self.app_id)) as connection:
            row = connection.execute("SELECT * FROM records WHERE kind=? AND record_id=?", (kind, record_id)).fetchone()
            self.storage.validate()
        if row is None:
            raise OfflineError("Record not found.", "not_found")
        return self._record(row)

    def put_record(self, kind, record_id, payload, *, expected_revision=None):
        identifier(kind)
        identifier(record_id)
        if not isinstance(payload, dict):
            raise OfflineError("A record must be a JSON object.", "invalid_record")
        raw = _json_bytes(payload).decode("utf-8")
        if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 0):
            raise OfflineError("Invalid expected record revision.", "invalid_revision")
        title = next((str(payload[key])[:200] for key in ("title", "name", "label") if isinstance(payload.get(key), str)), record_id)
        search_text = unicodedata.normalize("NFKC", raw).casefold()
        _layout(self.storage, required=True)
        with self.storage.lock(), contextlib.closing(_connect(self.storage, self.app_id, write=True)) as connection:
            try:
                connection.execute("BEGIN IMMEDIATE")
                current = connection.execute("SELECT revision FROM records WHERE kind=? AND record_id=?", (kind, record_id)).fetchone()
                revision = current[0] if current else 0
                if expected_revision is not None and revision != expected_revision:
                    raise OfflineError("This record changed in another view; reload it before saving.", "revision_conflict")
                if current is None and connection.execute("SELECT COUNT(*) FROM records").fetchone()[0] >= MAX_RECORDS:
                    raise OfflineError("The application record limit has been reached.", "record_limit")
                self.storage.ensure_space(MAX_RECORD_BYTES * 4)
                revision = int(connection.execute("SELECT value FROM metadata WHERE key='revision'").fetchone()[0]) + 1
                updated = now()
                connection.execute("UPDATE metadata SET value=? WHERE key='revision'", (str(revision),))
                connection.execute("INSERT INTO records(kind,record_id,payload,title,search_text,revision,updated_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(kind,record_id) DO UPDATE SET payload=excluded.payload,title=excluded.title,search_text=excluded.search_text,revision=excluded.revision,updated_at=excluded.updated_at", (kind, record_id, raw, title, search_text, revision, updated))
                self.storage.validate()
                connection.execute("COMMIT")
            except BaseException:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
        return {"kind": kind, "id": record_id, "data": payload, "revision": revision, "updated_at": updated}

    def delete_record(self, kind, record_id, *, expected_revision=None):
        identifier(kind)
        identifier(record_id)
        if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 0):
            raise OfflineError("Invalid expected record revision.", "invalid_revision")
        _layout(self.storage, required=True)
        with self.storage.lock(), contextlib.closing(_connect(self.storage, self.app_id, write=True)) as connection:
            try:
                connection.execute("BEGIN IMMEDIATE")
                current = connection.execute("SELECT revision FROM records WHERE kind=? AND record_id=?", (kind, record_id)).fetchone()
                if expected_revision is not None and (current[0] if current else 0) != expected_revision:
                    raise OfflineError("This record changed; reload it before deleting.", "revision_conflict")
                connection.execute("DELETE FROM records WHERE kind=? AND record_id=?", (kind, record_id))
                self.storage.validate()
                connection.execute("COMMIT")
            except BaseException:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
        return {"ok": True, "kind": kind, "id": record_id, "deleted": current is not None}

    def search(self, query, *, limit=20):
        if not isinstance(query, str) or not query.strip() or len(query) > 256 or type(limit) is not int or not 1 <= limit <= 100:
            raise OfflineError("Search needs 1–256 characters and a bounded result limit.", "invalid_query")
        normalized = unicodedata.normalize("NFKC", query.strip()).casefold()
        with contextlib.closing(_connect(self.storage, self.app_id)) as connection:
            rows = connection.execute("SELECT * FROM records WHERE instr(search_text,?) > 0 ORDER BY updated_at DESC,record_id LIMIT ?", (normalized, limit)).fetchall()
            self.storage.validate()
        return [self._record(row) for row in rows]

    def backup(self, destination):
        destination = Path(destination)
        if not destination.is_absolute():
            destination = self.storage.root / destination
        try:
            relative = destination.relative_to(self.storage.root)
        except ValueError as exc:
            raise OfflineError("Stage a consistent backup on the verified data volume first.", "unsafe_path") from exc
        if not relative.parts or relative.parts[0] not in ("recovery", "exports") or destination.suffix != ".sqlite":
            raise OfflineError("Database backups belong in recovery/ or exports/ as .sqlite files.", "unsafe_path")
        _layout(self.storage, required=True)
        with self.storage.lock(), contextlib.closing(_connect(self.storage, self.app_id)) as source:
            return _verified_backup(self.storage, source, destination)


class AppPlatform:
    def __init__(self, storage):
        self.storage = storage

    def status(self):
        result = {"api_version": 1, "ready": False, "storage_available": False,
                  "data_layout_version": None, "required_layout_version": LAYOUT_VERSION,
                  "migration_required": False, "migration_state": None,
                  "application_count": len(APP_IDS), "error_code": None}
        if self.storage is None:
            return {**result, "error_code": "not_configured"}
        try:
            self.storage.validate()
            result["storage_available"] = True
            layout = _layout(self.storage)
            journal = _read_json(self.storage, "state/layout-v2-migration.json", limit=128 * 1024)
            if journal is not None:
                self._validate_journal(journal)
                result["migration_state"] = journal["stage"]
            if layout is None:
                return {**result, "data_layout_version": 1, "migration_required": True,
                        "error_code": "migration_required"}
            if 'nature' not in layout['databases']:
                return {**result, 'data_layout_version': LAYOUT_VERSION, 'migration_required': True,
                        'error_code': 'migration_required'}
            for app_id in APP_IDS:
                with contextlib.closing(_connect(self.storage, app_id)):
                    pass
            return {**result, "ready": True, "data_layout_version": LAYOUT_VERSION,
                    "migration_id": layout.get("migration_id"), "error_code": None}
        except OfflineError as exc:
            return {**result, "error_code": exc.code, "error": str(exc)}
        except (OSError, sqlite3.Error, ValueError) as exc:
            return {**result, "error_code": "state_corrupt", "error": "Application state could not be checked."}

    def apps(self, language="en"):
        apps = registry(language)
        state = self.status()
        for app in apps:
            if not app['implemented']:
                readiness = 'not_installed'
            elif not state["ready"]:
                readiness = "migration_required" if state["migration_required"] else "unavailable"
            else:
                readiness = "ready" if app["implemented"] else "not_installed"
            app.update(readiness=readiness, database_ready=state["ready"],
                       content_readiness="not_assessed" if app["content_required"] else "not_required",
                       reason=app['component_error'] if not app['implemented'] else state["error_code"] if not state["ready"] else None)
            if app['implemented'] and state['ready'] and app['id'] in {'preparedness', 'outdoors', 'repair', 'first-aid', 'nature'}:
                try:
                    from .optional import load_module
                    collection = load_module('instructions').InstructionLibrary(self.storage).catalog(app['id'], language)
                    app['content_readiness'] = ('incomplete' if collection['unavailable'] else
                        'review_due' if any(p['review']['status'] == 'review-due' for p in collection['packs']) else
                        'ready' if collection['packs'] else 'not_installed')
                    app['content_pack_count'] = len(collection['packs'])
                except (OfflineError, OSError) as exc:
                    app.update(content_readiness='unavailable', content_error=getattr(exc, 'code', 'io_error'))
        return apps

    def search(self, query, language="en"):
        if self.storage is None:
            raise OfflineError("The data disk is unavailable.", "not_configured")
        _layout(self.storage, required=True)
        results = []
        for app in registry(language):
            for record in AppState(self.storage, app["id"]).search(query, limit=10):
                data = record["data"]
                title = next((data[key] for key in ("title", "name", "label") if isinstance(data.get(key), str)), record["id"])
                excerpt = next((data[key] for key in ("text", "note", "description") if isinstance(data.get(key), str)), "")
                results.append({"app_id": app["id"], "app_title": app["title"], "kind": record["kind"],
                                "id": record["id"], "title": title[:200], "excerpt": excerpt[:240],
                                "route": app["route"], "revision": record["revision"], "updated_at": record["updated_at"]})
        return sorted(results, key=lambda value: value["updated_at"], reverse=True)[:100]

    def _validate_journal(self, journal):
        if (not isinstance(journal, dict) or journal.get("schema_version") != 1
                or journal.get("volume_id") != self.storage.volume_id or journal.get("target_layout") != LAYOUT_VERSION
                or not isinstance(journal.get("migration_id"), str) or len(journal["migration_id"]) != 32
                or any(c not in "0123456789abcdef" for c in journal["migration_id"])
                or journal.get("stage") not in ("planned", "backup-complete", "databases-complete", "committed")
                or not isinstance(journal.get("inventory"), list)
                or not isinstance(journal.get("previous_attempts", []), list)
                or len(journal.get("previous_attempts", [])) > 16):
            raise OfflineError("The layout migration journal is invalid.", "migration_corrupt")
        for entry in journal["inventory"]:
            if (not isinstance(entry, dict) or entry.get("path") not in LEGACY_FILES
                    or entry.get("app_id") != LEGACY_FILES[entry["path"]]
                    or type(entry.get("bytes")) is not int or not 0 <= entry["bytes"] <= MAX_JSON_BYTES
                    or not isinstance(entry.get("sha256"), str) or len(entry["sha256"]) != 64
                    or any(c not in "0123456789abcdef" for c in entry["sha256"])
                    or type(entry.get("entry_count")) is not int or entry["entry_count"] < 0):
                raise OfflineError("The migration inventory is invalid.", "migration_corrupt")
        if len({entry["path"] for entry in journal["inventory"]}) != len(journal["inventory"]):
            raise OfflineError("Duplicate migration input.", "migration_corrupt")
        for attempt in journal.get("previous_attempts", []):
            if not isinstance(attempt, str) or len(attempt) != 32 or any(c not in "0123456789abcdef" for c in attempt):
                raise OfflineError("Invalid previous migration attempt.", "migration_corrupt")

    def _inventory(self):
        entries = []
        for relative, app_id in LEGACY_FILES.items():
            if not self.storage.safe_path(relative).exists():
                continue
            raw = _read_bytes(self.storage, relative)
            try:
                value = json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
            except (ValueError, UnicodeError, RecursionError) as exc:
                raise OfflineError("Repair invalid legacy JSON before migrating.", "migration_input_invalid") from exc
            if not isinstance(value, dict):
                raise OfflineError("Legacy configuration must be a JSON object.", "migration_input_invalid")
            collection = next((value[key] for key in ("sources", "profiles", "items") if isinstance(value.get(key), (dict, list))), value)
            entries.append({"path": relative, "app_id": app_id, "sha256": hashlib.sha256(raw).hexdigest(),
                            "bytes": len(raw), "entry_count": len(collection), "authority": "legacy-json"})
        return entries

    def _advance(self, journal, stage):
        journal.update(stage=stage, updated_at=now())
        self.storage.atomic_json(self.storage.safe_path("state/layout-v2-migration.json"), journal)
        self._checkpoint(stage)

    def _checkpoint(self, stage):
        """A patchable failure boundary for interruption tests; no production bypass."""

    def _initialize_database(self, app_id, journal):
        storage = self.storage
        relative = f"apps/{app_id}/state/state.sqlite"
        path = storage.safe_path(relative)
        references = [entry for entry in journal["inventory"] if entry["app_id"] == app_id]
        expected = sorted((entry["path"], entry["sha256"], entry["bytes"], entry["entry_count"], "legacy-json") for entry in references)
        if path.exists():
            with contextlib.closing(_connect(storage, app_id, write=True, require_layout=False)) as connection:
                owner = connection.execute("SELECT value FROM metadata WHERE key='migration_id'").fetchone()[0]
                actual = [tuple(row) for row in connection.execute("SELECT source_path,sha256,bytes,entry_count,authority FROM migration_references ORDER BY source_path")]
                if owner == journal["migration_id"] and actual == expected:
                    return
                if owner not in journal["previous_attempts"] or connection.execute("SELECT COUNT(*) FROM records").fetchone()[0] != 0:
                    raise OfflineError("Unaccepted database state exists; it will not be overwritten.", "migration_state_conflict")
                backup = storage.safe_path(f"recovery/layout-v2/{journal['migration_id']}/databases/{app_id}.sqlite")
                if not backup.exists():
                    _verified_backup(storage, connection, backup)
                connection.execute("BEGIN IMMEDIATE")
                try:
                    connection.execute("DELETE FROM migration_references")
                    connection.executemany("INSERT INTO migration_references VALUES(?,?,?,?,?)", expected)
                    connection.execute("UPDATE metadata SET value=? WHERE key='migration_id'", (journal["migration_id"],))
                    storage.validate()
                    connection.execute("COMMIT")
                except BaseException:
                    connection.execute("ROLLBACK")
                    raise
            return
        _mkdir(storage, str(path.parent.relative_to(storage.root)))
        fd, pending = tempfile.mkstemp(prefix=".migration-", suffix=".sqlite", dir=path.parent)
        os.close(fd)
        connection = sqlite3.connect(pending, isolation_level=None)
        try:
            connection.execute("PRAGMA journal_mode=DELETE")
            connection.execute("PRAGMA synchronous=EXTRA")
            connection.execute("PRAGMA temp_store=MEMORY")
            connection.executescript(f"""
                PRAGMA application_id={APPLICATION_ID};
                PRAGMA user_version={STATE_SCHEMA_VERSION};
                CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE records(kind TEXT NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL,
                    title TEXT NOT NULL, search_text TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0),
                    updated_at TEXT NOT NULL, PRIMARY KEY(kind,record_id));
                CREATE INDEX records_updated ON records(updated_at DESC);
                CREATE TABLE migration_references(source_path TEXT PRIMARY KEY, sha256 TEXT NOT NULL,
                    bytes INTEGER NOT NULL, entry_count INTEGER NOT NULL, authority TEXT NOT NULL CHECK(authority='legacy-json'));
            """)
            connection.execute("BEGIN IMMEDIATE")
            connection.executemany("INSERT INTO metadata VALUES(?,?)", [("app_id", app_id), ("migration_id", journal["migration_id"]), ("revision", "0")])
            connection.executemany("INSERT INTO migration_references VALUES(?,?,?,?,?)", expected)
            storage.validate()
            connection.execute("COMMIT")
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise OfflineError("New application database failed verification.", "database_corrupt")
            connection.close()
            with open(pending, "rb") as handle:
                os.fsync(handle.fileno())
            storage.validate()
            storage.safe_path(relative)
            os.replace(pending, path)
            fsync_directory(path.parent)
        finally:
            connection.close()
            with contextlib.suppress(FileNotFoundError):
                os.unlink(pending)

    def migrate(self, *, restart=False):
        if self.storage is None:
            raise OfflineError("The data disk is unavailable.", "not_configured")
        if type(restart) is not bool:
            raise OfflineError("restart must be a boolean.", "invalid_request")
        storage = self.storage
        with storage.lock():
            layout = _layout(storage)
            journal = _read_json(storage, "state/layout-v2-migration.json", limit=128 * 1024)
            if journal is not None:
                self._validate_journal(journal)
            if layout is not None:
                added = 'nature' not in layout['databases']
                if added:
                    # Only extend a recognised previous layout after checking its existing databases.
                    for app_id in layout['databases']:
                        with contextlib.closing(_connect(storage, app_id)):
                            pass
                    for suffix in ("state", "packs", "cache", "profiles", "exports", "logs"):
                        _mkdir(storage, f"apps/nature/{suffix}")
                    self._initialize_database('nature', {'migration_id': layout['migration_id'],
                                                         'inventory': [], 'previous_attempts': []})
                    layout['databases']['nature'] = 'apps/nature/state/state.sqlite'
                    storage.atomic_json(storage.safe_path("layout.json"), layout)
                for app_id in APP_IDS:
                    with contextlib.closing(_connect(storage, app_id)):
                        pass
                if journal and journal["migration_id"] == layout.get("migration_id") and journal["stage"] != "committed":
                    self._advance(journal, "committed")
                return {"ok": True, "already_current": not added, "data_layout_version": LAYOUT_VERSION,
                        "migration_id": layout.get("migration_id")}
            inventory = self._inventory()
            if journal and journal["inventory"] != inventory and not restart:
                raise OfflineError("Legacy JSON changed after the interrupted migration. Restart creates a new preserved recovery snapshot.", "migration_source_changed")
            if journal is None or restart:
                previous = [*journal.get("previous_attempts", []), journal["migration_id"]] if journal else []
                if len(previous) > 16:
                    raise OfflineError("Too many retained attempts; review recovery evidence before continuing.", "migration_attempt_limit")
                journal = {"schema_version": 1, "volume_id": storage.volume_id, "target_layout": LAYOUT_VERSION,
                           "migration_id": uuid.uuid4().hex, "stage": "planned", "started_at": now(),
                           "inventory": inventory, "previous_attempts": previous}
                self._advance(journal, "planned")
            storage.ensure_space(sum(entry["bytes"] for entry in inventory) + 10 * 1024 * 1024)
            backup_root = f"recovery/layout-v2/{journal['migration_id']}"
            for entry in inventory:
                raw = _read_bytes(storage, entry["path"])
                if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
                    raise OfflineError("Legacy inputs changed during migration.", "migration_source_changed")
                target = f"{backup_root}/legacy/{entry['path']}"
                if storage.safe_path(target).exists():
                    if _read_bytes(storage, target) != raw:
                        raise OfflineError("A preserved migration backup does not match its inventory.", "migration_backup_mismatch")
                else:
                    _write_bytes(storage, target, raw)
            storage.atomic_json(storage.safe_path(f"{backup_root}/inventory.json"), {"schema_version": 1, "migration_id": journal["migration_id"], "files": inventory})
            self._advance(journal, "backup-complete")
            for relative in LAYOUT_DIRECTORIES:
                _mkdir(storage, relative)
            for app_id in APP_IDS:
                for suffix in ("state", "packs", "cache", "profiles", "exports", "logs"):
                    _mkdir(storage, f"apps/{app_id}/{suffix}")
                self._initialize_database(app_id, journal)
            self._advance(journal, "databases-complete")
            if self._inventory() != inventory:
                raise OfflineError("Legacy inputs changed before layout activation.", "migration_source_changed")
            layout = {"schema_version": 1, "data_layout_version": LAYOUT_VERSION,
                      "state_schema_version": STATE_SCHEMA_VERSION, "volume_id": storage.volume_id,
                      "migration_id": journal["migration_id"], "activated_at": now(),
                      "databases": {app_id: f"apps/{app_id}/state/state.sqlite" for app_id in APP_IDS},
                      "legacy_authority": {"content": "state/content.json", "cloud": "config/cloud.json + state/cloud.json",
                                           "world_maps": "state/world.json"},
                      "preserved_paths": ["knowledge", "maps", "cloud", "work", "config", "state"]}
            storage.atomic_json(storage.safe_path("layout.json"), layout)
            self._advance(journal, "committed")
            return {"ok": True, "already_current": False, "data_layout_version": LAYOUT_VERSION,
                    "migration_id": journal["migration_id"], "backup_path": backup_root,
                    "legacy_json_files": len(inventory), "application_databases": len(APP_IDS),
                    "legacy_authority_preserved": True}
