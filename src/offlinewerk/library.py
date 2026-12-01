"""Bounded local library indexing, personal media state and native launchers.

Large files remain files. The cache is owned by media; other applications use
this read interface rather than opening its database. No writable-volume code,
remote artwork, arbitrary command or private application path is accepted.
"""
from __future__ import annotations

import contextlib
import ctypes
import errno
from datetime import datetime, timezone
import hashlib
import html
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import re
import signal
import sqlite3
import stat
import subprocess
import tempfile
import threading
import time
import uuid

from .errors import OfflineError
from .platform import AppPlatform, AppState
from .storage import fsync_directory, identifier

PUBLIC_ROOTS = ("library", "work", "knowledge", "cloud", "maps")
INDEX = "apps/media/cache/index.sqlite"
INDEX_MAGIC = 0x4F574D31
CHUNK_SIZE = 128 * 1024
MAX_DIRECTORY_ENTRIES = 50000
MAX_SUBTITLE_BYTES = 1024 * 1024
MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024
MAX_IMAGE_PIXELS = 32_000_000
TYPE_MAP = {
    ".mp3": ("audio", "audio/mpeg"), ".flac": ("audio", "audio/flac"),
    ".wav": ("audio", "audio/wav"), ".ogg": ("audio", "audio/ogg"),
    ".opus": ("audio", "audio/ogg"), ".m4a": ("audio", "audio/mp4"),
    ".mp4": ("video", "video/mp4"), ".m4v": ("video", "video/mp4"),
    ".webm": ("video", "video/webm"), ".mkv": ("video", "video/x-matroska"),
    ".mov": ("video", "video/quicktime"), ".avi": ("video", "video/x-msvideo"),
    ".jpg": ("image", "image/jpeg"), ".jpeg": ("image", "image/jpeg"),
    ".png": ("image", "image/png"), ".webp": ("image", "image/webp"),
    ".gif": ("image", "image/gif"), ".srt": ("subtitle", "text/plain"),
    ".vtt": ("subtitle", "text/vtt"), ".pdf": ("document", "application/pdf"),
    ".txt": ("text", "text/plain"), ".md": ("text", "text/plain"),
    ".csv": ("text", "text/plain"), ".json": ("text", "text/plain"),
    ".log": ("text", "text/plain"), ".zim": ("knowledge", "application/octet-stream"),
    ".mbtiles": ("map", "application/octet-stream"), ".mwm": ("map", "application/octet-stream"),
}
OFFICE_EXTENSIONS = {".pdf", ".odt", ".ods", ".odp", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".rtf", ".txt", ".csv"}
VIDEO_FORMATS = {".mp4": "mov", ".m4v": "mov", ".mov": "mov", ".webm": "matroska", ".mkv": "matroska", ".avi": "avi"}
_NATIVE_LOCK = threading.Lock()
_NATIVE = {}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def public_path(storage, relative, *, directory=False):
    storage.validate()
    if not isinstance(relative, str) or not relative or len(relative) > 4096:
        raise OfflineError("Choose a public library path.", "invalid_path")
    path = storage.safe_path(relative)
    parts = Path(relative).parts
    allowed = bool(parts and parts[0] in PUBLIC_ROOTS)
    if len(parts) >= 5 and parts[:3] == ("apps", "cloud", "instances") and parts[4] == "files":
        identifier(parts[3])
        allowed = True
    if not allowed:
        raise OfflineError("Private state, configuration and credentials are not library files.", "forbidden")
    if directory and not path.is_dir():
        raise OfflineError("Library folder not found.", "not_found")
    return path


def file_id(storage, relative):
    return "file-" + hashlib.sha256((storage.volume_id + "\0" + relative).encode("utf-8")).hexdigest()[:48]


def _file_metadata(storage, relative):
    path = public_path(storage, relative)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise OfflineError("Only regular, non-linked library files are supported.", "unsafe_path")
    kind, mime = TYPE_MAP.get(path.suffix.lower(), ("document", "application/octet-stream"))
    return {"id": file_id(storage, relative), "path": relative, "name": path.name,
            "kind": kind, "mime": mime, "bytes": info.st_size, "mtime_ns": info.st_mtime_ns,
            "modified_at": datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat(timespec="seconds")}


@contextlib.contextmanager
def open_public(storage, relative, expected=None):
    """Validate the path and the opened descriptor; keep reads tied to that file."""
    path = public_path(storage, relative)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    handle = os.fdopen(descriptor, "rb")
    try:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise OfflineError("Only regular, non-linked library files may be opened.", "unsafe_path")
        resolved = Path(os.readlink(f"/proc/self/fd/{handle.fileno()}"))
        if resolved != path or public_path(storage, str(resolved.relative_to(storage.root))) != path:
            raise OfflineError("The opened library file changed identity.", "file_changed")
        if expected and (info.st_size != expected["bytes"] or info.st_mtime_ns != expected["mtime_ns"]):
            raise OfflineError("The file changed since indexing; refresh its entry.", "stale_index")
        storage.validate()
        yield handle, info
    finally:
        handle.close()


def verify_open_file(storage, handle, original):
    storage.validate()
    current = os.fstat(handle.fileno())
    if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns, current.st_nlink) != (
            original.st_dev, original.st_ino, original.st_size, original.st_mtime_ns, original.st_nlink):
        raise OfflineError("The file changed while it was being read.", "file_changed")


def byte_range(header, size):
    """One HTTP byte range. None means a complete representation."""
    if header is None:
        return None
    if not isinstance(header, str) or len(header) > 128:
        raise OfflineError("Invalid byte range.", "invalid_range")
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if not match or size <= 0 or not any(match.groups()):
        raise OfflineError("Unsupported or unsatisfiable byte range.", "invalid_range")
    left, right = match.groups()
    if not left:
        suffix = int(right)
        if suffix <= 0:
            raise OfflineError("Empty suffix byte range.", "invalid_range")
        return max(0, size - suffix), size - 1
    start = int(left)
    end = int(right) if right else size - 1
    if start >= size or end < start:
        raise OfflineError("Unsatisfiable byte range.", "invalid_range")
    return start, min(end, size - 1)


class _CueText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)


def subtitle_vtt(raw):
    """SRT/WebVTT text cues only: discard markup, styles and cue settings."""
    if len(raw) > MAX_SUBTITLE_BYTES:
        raise OfflineError("Subtitle file exceeds 1 MiB.", "subtitle_too_large")
    source = raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    stamp = r"(?:(\d{1,3}):)?([0-5]\d):([0-5]\d)[,.](\d{3})"
    timing = re.compile(r"^" + stamp + r"\s+-->\s+" + stamp + r"(?:\s+[^\n]*)?$")
    cues = []
    for block in re.split(r"\n\s*\n", source):
        lines = block.splitlines()
        if not lines or lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        index = 0 if "-->" in lines[0] else 1
        if index >= len(lines):
            continue
        match = timing.fullmatch(lines[index].strip())
        if not match:
            continue
        values = [int(value or 0) for value in match.groups()]
        start = ((values[0] * 60 + values[1]) * 60 + values[2]) * 1000 + values[3]
        end = ((values[4] * 60 + values[5]) * 60 + values[6]) * 1000 + values[7]
        if end <= start:
            continue
        parser = _CueText()
        parser.feed("\n".join(lines[index + 1:]))
        text = "".join(parser.parts)
        text = "".join(c for c in text if c in "\n\t" or ord(c) >= 32)
        text = html.escape(text, quote=False).replace("-->", "--&gt;").strip()
        if not text:
            continue
        def display(offset):
            h, m, s, ms = values[offset:offset + 4]
            return f"{h:02}:{m:02}:{s:02}.{ms:03}"
        cues.append(f"{len(cues)+1}\n{display(0)} --> {display(4)}\n{text}")
    if not cues:
        raise OfflineError("No valid text subtitle cues were found.", "subtitle_invalid")
    result = ("WEBVTT\n\n" + "\n\n".join(cues) + "\n").encode("utf-8")
    if len(result) > 2 * MAX_SUBTITLE_BYTES:
        raise OfflineError("Converted subtitles exceed their size limit.", "subtitle_too_large")
    return result


class MediaLibrary:
    def __init__(self, storage):
        self.storage = storage

    def _ready(self):
        status = AppPlatform(self.storage).status()
        if not status["ready"]:
            raise OfflineError("Prepare the registered application data before using the media library.", status["error_code"] or "migration_required")

    @contextlib.contextmanager
    def _index(self, write=False):
        self._ready()
        path = self.storage.safe_path(INDEX)
        if not path.exists() and not write:
            yield None
            return
        fresh = not path.exists()
        if write:
            self.storage.ensure_space(4 * 1024 * 1024)
        if fresh:
            self.storage.validate()
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor, pending = tempfile.mkstemp(prefix=".index-", suffix=".sqlite", dir=path.parent)
            os.close(descriptor)
            initial = sqlite3.connect(pending, isolation_level=None)
            try:
                initial.execute("PRAGMA journal_mode=DELETE")
                initial.execute("PRAGMA synchronous=EXTRA")
                initial.execute("PRAGMA temp_store=MEMORY")
                initial.executescript(f"""
                    PRAGMA application_id={INDEX_MAGIC}; PRAGMA user_version=1;
                    CREATE TABLE files(id TEXT PRIMARY KEY,path TEXT UNIQUE NOT NULL,name TEXT NOT NULL,
                        kind TEXT NOT NULL,mime TEXT NOT NULL,bytes INTEGER NOT NULL,mtime_ns INTEGER NOT NULL,
                        modified_at TEXT NOT NULL,generation TEXT NOT NULL,present INTEGER NOT NULL DEFAULT 1);
                    CREATE INDEX files_kind ON files(kind,present,name);
                    CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                    CREATE TABLE scan_queue(path TEXT PRIMARY KEY,after_name TEXT NOT NULL DEFAULT '');
                """)
                initial.execute("INSERT INTO settings VALUES('volume_id',?)", (self.storage.volume_id,))
                initial.close()
                with open(pending, "rb") as handle:
                    os.fsync(handle.fileno())
                self.storage.validate()
                self.storage.safe_path(INDEX)
                os.replace(pending, path)
                fsync_directory(path.parent)
            finally:
                initial.close()
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(pending)
        for suffix in ("", "-journal", "-wal", "-shm"):
            candidate = self.storage.safe_path(INDEX + suffix)
            if candidate.exists() and (not candidate.is_file() or candidate.stat().st_nlink != 1):
                raise OfflineError("Unsafe media cache path.", "unsafe_path")
        with path.open("rb") as handle:
            header = handle.read(100)
        if len(header) < 100 or not header.startswith(b"SQLite format 3\0") or header[18:20] != b"\x01\x01":
            raise OfflineError("Media cache format or journal mode is incompatible.", "database_incompatible")
        connection = sqlite3.connect(path.as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True, timeout=2, isolation_level=None)
        try:
            connection.row_factory = sqlite3.Row
            connection.enable_load_extension(False)
            connection.execute("PRAGMA trusted_schema=OFF")
            connection.execute("PRAGMA temp_store=MEMORY")
            connection.create_function("offline_casefold", 1, lambda value: value.casefold() if isinstance(value, str) else "", deterministic=True)
            if connection.execute("PRAGMA application_id").fetchone()[0] != INDEX_MAGIC or connection.execute("PRAGMA user_version").fetchone()[0] != 1:
                raise OfflineError("Media cache schema is incompatible.", "database_incompatible")
            owner = connection.execute("SELECT value FROM settings WHERE key='volume_id'").fetchone()
            if owner is None or owner[0] != self.storage.volume_id:
                raise OfflineError("Media cache belongs to another data volume.", "database_owner")
            if connection.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
                raise OfflineError("Unsupported media cache journal mode.", "database_incompatible")
            if write:
                connection.execute("PRAGMA synchronous=EXTRA")
                connection.execute("BEGIN IMMEDIATE")
            else:
                connection.execute("PRAGMA query_only=ON")
            yield connection
            self.storage.validate()
            if write:
                connection.execute("COMMIT")
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def roots(self):
        self.storage.validate()
        roots = [root for root in PUBLIC_ROOTS if self.storage.safe_path(root).is_dir()]
        instances = self.storage.safe_path("apps/cloud/instances")
        if instances.is_dir():
            with os.scandir(instances) as entries:
                for index, entry in enumerate(entries):
                    if index >= 1000:
                        break
                    if entry.is_dir(follow_symlinks=False):
                        try:
                            identifier(entry.name)
                            relative = f"apps/cloud/instances/{entry.name}/files"
                            if self.storage.safe_path(relative).is_dir():
                                roots.append(relative)
                        except OfflineError:
                            continue
        return [{"path": root, "label": root} for root in sorted(roots)]

    def browse(self, relative="library", *, limit=100, offset=0):
        if type(limit) is not int or not 1 <= limit <= 500 or type(offset) is not int or not 0 <= offset <= MAX_DIRECTORY_ENTRIES:
            raise OfflineError("Invalid directory page.", "invalid_request")
        path = public_path(self.storage, relative, directory=True)
        entries, limited = self._directory(path)
        rows = []
        for entry in entries[offset:offset + limit]:
            rel = str(Path(relative) / entry.name)
            if entry.is_dir(follow_symlinks=False):
                rows.append({"path": rel, "name": entry.name, "kind": "directory"})
            elif entry.is_file(follow_symlinks=False):
                try:
                    rows.append(_file_metadata(self.storage, rel))
                except (OSError, OfflineError):
                    continue
        return {"path": relative, "entries": rows, "offset": offset,
                "next_offset": offset + limit if offset + limit < len(entries) else None,
                "complete": not limited, "limited": limited, "roots": self.roots()}

    def _directory(self, path):
        result = []
        limited = False
        deadline = time.monotonic() + 5
        with os.scandir(path) as iterator:
            for count, entry in enumerate(iterator):
                if count >= MAX_DIRECTORY_ENTRIES or time.monotonic() > deadline:
                    limited = True
                    break
                if not entry.name.startswith(".") and not entry.is_symlink():
                    result.append(entry)
        self.storage.validate()
        return sorted(result, key=lambda entry: entry.name), limited

    @staticmethod
    def _upsert(connection, row, generation):
        connection.execute("""INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?,1)
            ON CONFLICT(id) DO UPDATE SET path=excluded.path,name=excluded.name,kind=excluded.kind,
            mime=excluded.mime,bytes=excluded.bytes,mtime_ns=excluded.mtime_ns,
            modified_at=excluded.modified_at,generation=excluded.generation,present=1""",
            tuple(row[key] for key in ("id", "path", "name", "kind", "mime", "bytes", "mtime_ns", "modified_at")) + (generation,))

    def register(self, relative):
        with self.storage.lock(), self._index(write=True) as connection:
            row = _file_metadata(self.storage, relative)
            self._upsert(connection, row, "explicit")
        return row

    @staticmethod
    def _scan_state(connection):
        row = connection.execute("SELECT value FROM settings WHERE key='scan'").fetchone()
        return json.loads(row[0]) if row else None

    def scan(self, roots=None, *, limit=1000, restart=False, cancel=False):
        if type(limit) is not int or not 1 <= limit <= 5000 or type(restart) is not bool or type(cancel) is not bool:
            raise OfflineError("Invalid scan limits.", "invalid_request")
        if roots is not None and (not isinstance(roots, list) or not 1 <= len(roots) <= 100 or any(not isinstance(root, str) for root in roots)):
            raise OfflineError("Choose a bounded list of library folders.", "invalid_request")
        with self.storage.lock(), self._index(write=True) as connection:
            state = self._scan_state(connection)
            if cancel:
                if state:
                    state.update(state="cancelled", complete=False, updated_at=now())
                    connection.execute("INSERT OR REPLACE INTO settings VALUES('scan',?)", (json.dumps(state),))
                    connection.execute("DELETE FROM scan_queue")
                return state or {"state": "idle", "complete": False}
            requested = sorted(set(roots or [entry["path"] for entry in self.roots()]))
            for relative in requested:
                public_path(self.storage, relative, directory=True)
            if state and state["state"] == "running" and roots is not None and requested != state["roots"] and not restart:
                raise OfflineError("Finish, cancel or explicitly restart the current scan first.", "busy")
            if not state or state["state"] != "running" or restart:
                state = {"id": uuid.uuid4().hex, "state": "running", "complete": False, "roots": requested,
                         "processed": 0, "warnings": [], "warning_count": 0, "started_at": now()}
                connection.execute("DELETE FROM scan_queue")
                connection.executemany("INSERT INTO scan_queue(path) VALUES(?)", [(root,) for root in requested])
            processed = 0
            deadline = time.monotonic() + 10
            def warn(relative, code):
                state["warning_count"] = state.get("warning_count", len(state["warnings"])) + 1
                if len(state["warnings"]) < 200:
                    state["warnings"].append({"path": relative, "code": code})
            while processed < limit and time.monotonic() < deadline:
                pending = connection.execute("SELECT path,after_name FROM scan_queue ORDER BY path LIMIT 1").fetchone()
                if pending is None:
                    break
                relative, after_name = pending
                try:
                    folder = public_path(self.storage, relative, directory=True)
                    entries, limited = self._directory(folder)
                except (OSError, OfflineError) as exc:
                    if isinstance(exc, OfflineError) and exc.code in ("volume_missing", "volume_changed", "wrong_volume", "volume_unavailable"):
                        raise
                    warn(relative, getattr(exc, "code", "unreadable_directory"))
                    connection.execute("DELETE FROM scan_queue WHERE path=?", (relative,))
                    continue
                if limited:
                    warn(relative, "directory_limit")
                    connection.execute("DELETE FROM scan_queue WHERE path=?", (relative,))
                    continue
                remaining = [entry for entry in entries if entry.name > after_name]
                taken = remaining[:limit - processed]
                consumed = []
                for entry in taken:
                    if time.monotonic() >= deadline:
                        break
                    consumed.append(entry)
                    child = str(Path(relative) / entry.name)
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            connection.execute("INSERT OR IGNORE INTO scan_queue(path) VALUES(?)", (child,))
                        elif entry.is_file(follow_symlinks=False):
                            self._upsert(connection, _file_metadata(self.storage, child), state["id"])
                    except (OSError, OfflineError) as exc:
                        if isinstance(exc, OfflineError) and exc.code in ("volume_missing", "volume_changed", "wrong_volume", "volume_unavailable"):
                            raise
                        warn(child, getattr(exc, "code", "unreadable_file"))
                    processed += 1
                if len(consumed) == len(remaining):
                    connection.execute("DELETE FROM scan_queue WHERE path=?", (relative,))
                elif consumed:
                    connection.execute("UPDATE scan_queue SET after_name=? WHERE path=?", (consumed[-1].name, relative))
            pending_count = connection.execute("SELECT COUNT(*) FROM scan_queue").fetchone()[0]
            state.update(processed=state["processed"] + processed, processed_in_batch=processed,
                         pending_directories=pending_count, updated_at=now())
            if pending_count == 0:
                state.update(state="complete" if not state["warnings"] else "incomplete", complete=not state["warnings"])
                if state["complete"]:
                    for root in state["roots"]:
                        connection.execute("UPDATE files SET present=0 WHERE generation!=? AND (path=? OR substr(path,1,?)=?)", (state["id"], root, len(root) + 1, root + "/"))
            connection.execute("INSERT OR REPLACE INTO settings VALUES('scan',?)", (json.dumps(state),))
            return state

    def status(self):
        with self._index() as connection:
            if connection is None:
                return {"indexed": 0, "scan": None, "ready": False, "roots": self.roots()}
            counts = {row[0]: row[1] for row in connection.execute("SELECT kind,COUNT(*) FROM files WHERE present=1 GROUP BY kind")}
            return {"indexed": sum(counts.values()), "counts": counts, "scan": self._scan_state(connection),
                    "ready": True, "roots": self.roots(), "coverage": "observed-files-not-an-atomic-volume-snapshot"}

    def list(self, *, kind=None, query="", limit=60, offset=0, prefix=None):
        if kind is not None and kind not in {"media", "audio", "video", "image", "subtitle", "text", "document", "knowledge", "map"}:
            raise OfflineError("Unknown library type.", "invalid_request")
        if not isinstance(query, str) or len(query) > 256 or type(limit) is not int or not 1 <= limit <= 200 or type(offset) is not int or offset < 0:
            raise OfflineError("Invalid library page.", "invalid_request")
        clauses, params = ["present=1"], []
        if kind == "media":
            clauses.append("kind IN ('audio','video','image')")
        elif kind:
            clauses.append("kind=?"); params.append(kind)
        if query:
            clauses.append("instr(offline_casefold(name),?)>0"); params.append(query.casefold())
        if prefix:
            public_path(self.storage, prefix, directory=True)
            clauses.append("substr(path,1,?)=?"); params.extend((len(prefix) + 1, prefix + "/"))
        with self._index() as connection:
            if connection is None:
                return {"items": [], "total": 0, "offset": offset, "next_offset": None, "indexed": False}
            where = " AND ".join(clauses)
            total = connection.execute("SELECT COUNT(*) FROM files WHERE " + where, params).fetchone()[0]
            rows = connection.execute("SELECT * FROM files WHERE " + where + " ORDER BY name,path LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
        return {"items": [self._item(dict(row)) for row in rows], "total": total, "offset": offset,
                "next_offset": offset + limit if offset + limit < total else None, "indexed": True}

    def _item(self, row):
        public_path(self.storage, row["path"])
        if row["id"] != file_id(self.storage, row["path"]):
            raise OfflineError("Media cache identity is corrupt.", "state_corrupt")
        expected_kind, expected_mime = TYPE_MAP.get(Path(row["path"]).suffix.lower(), ("document", "application/octet-stream"))
        if (row["kind"] != expected_kind or row["mime"] != expected_mime or row["name"] != Path(row["path"]).name
                or type(row["bytes"]) is not int or row["bytes"] < 0 or type(row["mtime_ns"]) is not int):
            raise OfflineError("Media cache representation metadata is corrupt.", "state_corrupt")
        return {key: row[key] for key in ("id", "path", "name", "kind", "mime", "bytes", "mtime_ns", "modified_at")}

    def get(self, identity):
        identifier(identity)
        with self._index() as connection:
            row = connection.execute("SELECT * FROM files WHERE id=? AND present=1", (identity,)).fetchone() if connection else None
        if row is None:
            raise OfflineError("File is not indexed or is no longer available.", "not_found")
        return self._item(dict(row))

    def preview(self, identity):
        row = self.get(identity)
        if row["kind"] != "text":
            raise OfflineError("Use the image/media viewer or a native application for this file.", "preview_unsupported")
        with open_public(self.storage, row["path"], row) as (handle, info):
            raw = handle.read(128 * 1024 + 1)
            verify_open_file(self.storage, handle, info)
        return {"id": identity, "text": raw[:128 * 1024].decode("utf-8-sig", errors="replace"), "truncated": len(raw) > 128 * 1024}

    def subtitles(self, identity):
        row = self.get(identity)
        if row["kind"] != "subtitle":
            raise OfflineError("The selected file is not a subtitle file.", "subtitle_invalid")
        with open_public(self.storage, row["path"], row) as (handle, info):
            raw = handle.read(MAX_SUBTITLE_BYTES + 1)
            verify_open_file(self.storage, handle, info)
        return subtitle_vtt(raw)

    def associated_subtitles(self, identity):
        row = self.get(identity)
        folder, stem = str(Path(row["path"]).parent), Path(row["path"]).stem
        choices = self.list(kind="subtitle", limit=200, prefix=folder)["items"]
        return [item for item in choices if Path(item["path"]).parent == Path(folder)
                and (Path(item["name"]).stem == stem or Path(item["name"]).stem.startswith(stem + "."))]

    def thumbnail_path(self, identity):
        row = self.get(identity)
        key = hashlib.sha256(f"{identity}:{row['bytes']}:{row['mtime_ns']}".encode()).hexdigest()
        return self.storage.safe_path(f"apps/media/cache/thumbnails/{key}.jpg"), row

    def thumbnail(self, identity):
        path, row = self.thumbnail_path(identity)
        if row["kind"] not in ("image", "video"):
            raise OfflineError("This item has no supported thumbnail.", "thumbnail_unsupported")
        with self.storage.lock():
            self.storage.validate()
            if path.exists():
                if not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size > MAX_THUMBNAIL_BYTES:
                    raise OfflineError("Invalid cached thumbnail.", "unsafe_path")
                return {"id": identity, "created": False, "url": f"/stream/{identity}?view=thumbnail"}
            self.storage.ensure_space(MAX_THUMBNAIL_BYTES)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor, pending = tempfile.mkstemp(prefix=".thumb-", suffix=".jpg", dir=path.parent)
            os.close(descriptor)
            try:
                with open_public(self.storage, row["path"], row) as (handle, info):
                    if row["kind"] == "image":
                        if info.st_size > 64 * 1024 * 1024:
                            raise OfflineError("Image exceeds the 64 MiB preview input limit.", "image_limit")
                        try:
                            from PIL import Image, ImageOps
                        except ImportError as exc:
                            raise OfflineError("Image thumbnails need the packaged Pillow library.", "tool_missing") from exc
                        try:
                            image = Image.open(handle, formats=("JPEG", "PNG", "GIF", "WEBP"))
                        except Image.DecompressionBombError as exc:
                            raise OfflineError("Image exceeds the preview pixel limit.", "image_limit") from exc
                        with image:
                            if image.width * image.height > MAX_IMAGE_PIXELS:
                                raise OfflineError("Image exceeds the 32-megapixel preview limit; open it natively.", "image_limit")
                            image.thumbnail((360, 240))
                            thumbnail = ImageOps.exif_transpose(image).convert("RGB")
                            thumbnail.save(pending, "JPEG", quality=80)
                    else:
                        executable = Path("/usr/bin/ffmpeg")
                        if not executable.is_file():
                            raise OfflineError("Video thumbnails need ffmpeg.", "tool_missing")
                        limiter = Path("/usr/bin/prlimit")
                        if not limiter.is_file():
                            raise OfflineError("Bounded video decoding needs prlimit from util-linux.", "tool_missing")
                        command = [str(limiter), "--as=1073741824", "--cpu=15", "--", str(executable), "-nostdin", "-loglevel", "error", "-threads", "1",
                                   "-protocol_whitelist", "file,pipe", "-f", VIDEO_FORMATS[Path(row["path"]).suffix.lower()],
                                   "-probesize", "8388608", "-analyzeduration", "3000000",
                                   "-i", f"/proc/self/fd/{handle.fileno()}", "-map", "0:v:0", "-frames:v", "1",
                                   "-vf", "scale=360:240:force_original_aspect_ratio=decrease", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"]
                        env = {key: value for key, value in os.environ.items() if key != "FFREPORT"}
                        env["TMPDIR"] = str(path.parent)
                        with open(pending, "wb") as output:
                            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL,
                                                       pass_fds=(handle.fileno(),), start_new_session=True, env=env)
                            deadline = time.monotonic() + 15
                            try:
                                while process.poll() is None:
                                    verify_open_file(self.storage, handle, info)
                                    if time.monotonic() > deadline or os.stat(pending).st_size > MAX_THUMBNAIL_BYTES:
                                        raise OfflineError("Thumbnail conversion exceeded its limits.", "thumbnail_limit")
                                    time.sleep(0.05)
                                if process.returncode:
                                    raise OfflineError("The installed decoder could not create a thumbnail.", "thumbnail_unsupported")
                            finally:
                                if process.poll() is None:
                                    os.killpg(process.pid, signal.SIGKILL)
                                    process.wait(timeout=5)
                    verify_open_file(self.storage, handle, info)
                if not 0 < os.stat(pending).st_size <= MAX_THUMBNAIL_BYTES:
                    raise OfflineError("Invalid generated thumbnail size.", "thumbnail_limit")
                with open(pending, "rb") as output:
                    os.fsync(output.fileno())
                self.storage.validate()
                self.storage.safe_path(str(path.relative_to(self.storage.root)))
                os.replace(pending, path)
                fsync_directory(path.parent)
            finally:
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(pending)
        return {"id": identity, "created": True, "url": f"/stream/{identity}?view=thumbnail"}

    def resume(self, identity, position=None, duration=None):
        row = self.get(identity)
        state = AppState(self.storage, "media")
        if row["kind"] not in ("audio", "video"):
            raise OfflineError("Resume positions apply to audio or video.", "invalid_request")
        fingerprint = {"bytes": row["bytes"], "mtime_ns": row["mtime_ns"]}
        if position is None:
            try:
                record = state.get_record("resume", identity)
            except OfflineError as exc:
                if exc.code != "not_found":
                    raise
                return {"position": 0, "duration": 0, "stale": False}
            stale = record["data"].get("fingerprint") != fingerprint
            return {**record["data"], "position": 0 if stale else record["data"]["position"], "stale": stale}
        if any(type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 31 * 86400 for value in (position, duration)):
            raise OfflineError("Invalid playback position.", "invalid_request")
        if duration and position > duration + 1:
            raise OfflineError("Playback position exceeds duration.", "invalid_request")
        return state.put_record("resume", identity, {"position": float(position), "duration": float(duration), "fingerprint": fingerprint})

    def collections(self, kind):
        if kind not in ("playlist", "album"):
            raise OfflineError("Unknown media collection type.", "invalid_request")
        return AppState(self.storage, "media").list_records(kind, limit=1000)

    def save_collection(self, kind, identity, title, items, *, expected_revision=None):
        if kind not in ("playlist", "album") or not isinstance(title, str) or not title.strip() or len(title) > 200:
            raise OfflineError("Give the playlist or album a short title.", "invalid_request")
        identifier(identity)
        if not isinstance(items, list) or len(items) > 500:
            raise OfflineError("A media collection accepts at most 500 entries.", "invalid_request")
        unique = list(dict.fromkeys(items)) if all(isinstance(item, str) for item in items) else items
        labels = []
        for item in unique:
            row = self.get(item)
            accepted = ("audio", "video") if kind == "playlist" else ("image", "video")
            if row["kind"] not in accepted:
                raise OfflineError("This file type does not belong in that collection.", "invalid_request")
            labels.append(row["name"].encode("utf-8")[:48].decode("utf-8", errors="ignore"))
        return AppState(self.storage, "media").put_record(kind, identity, {"title": title.strip(), "items": unique, "labels": labels}, expected_revision=expected_revision)

    def rename(self, identity, name):
        if not isinstance(name, str) or not name.strip() or len(name.encode("utf-8")) > 240 or name in (".", "..") or any(c in name for c in ("/", "\\", "\0")) or any(ord(c) < 32 for c in name):
            raise OfflineError("Choose one ordinary filename.", "invalid_path")
        row = self.get(identity)
        relative = str(Path(row["path"]).with_name(name))
        with self.storage.lock(), self._index(write=True) as connection:
            source = public_path(self.storage, row["path"])
            target = public_path(self.storage, relative)
            if target.exists():
                raise OfflineError("A file with that name already exists.", "destination_exists")
            with open_public(self.storage, row["path"], row):
                self.storage.validate()
                libc = ctypes.CDLL(None, use_errno=True)
                renameat2 = getattr(libc, "renameat2", None)
                if renameat2 is None:
                    raise OfflineError("Atomic no-overwrite rename is unavailable on this system.", "tool_missing")
                renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
                renameat2.restype = ctypes.c_int
                if renameat2(-100, os.fsencode(source), -100, os.fsencode(target), 1):
                    code = ctypes.get_errno()
                    if code == errno.EEXIST:
                        raise OfflineError("A file with that name already exists.", "destination_exists")
                    raise OSError(code, os.strerror(code))
            fsync_directory(target.parent)
            current = _file_metadata(self.storage, relative)
            self._upsert(connection, current, "explicit")
            connection.execute("UPDATE files SET present=0 WHERE id=?", (identity,))
        return {"ok": True, "item": current, "previous_id": identity,
                "collection_references": "old-id-retained-as-unavailable; update the affected playlist or album"}

    def native(self, identity, application="vlc"):
        from .memory_policy import require_private_memory
        require_private_memory()
        row = self.get(identity)
        programs = {"vlc": "/usr/bin/vlc", "office": "/usr/bin/libreoffice", "files": "/usr/bin/thunar"}
        if application not in programs:
            raise OfflineError("Unknown native application.", "invalid_request")
        if application == "vlc" and row["kind"] not in ("audio", "video"):
            raise OfflineError("VLC accepts a selected local audio or video file here.", "invalid_request")
        if application == "office" and Path(row["path"]).suffix.lower() not in OFFICE_EXTENSIONS:
            raise OfflineError("This file type is not enabled for the document launcher.", "invalid_request")
        executable = Path(programs[application])
        if not executable.is_file():
            raise OfflineError("The selected native application is not installed.", "tool_missing")
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            raise OfflineError("A desktop session is required.", "desktop_unavailable")
        key = (self.storage.volume_id, application)
        with _NATIVE_LOCK:
            if key in _NATIVE and _NATIVE[key].poll() is None:
                raise OfflineError("This managed application is already open; close it first.", "busy")
            path = public_path(self.storage, row["path"])
            with open_public(self.storage, row["path"], row):
                env = {key: value for key, value in os.environ.items() if key not in ("VLC_PLUGIN_PATH", "LUA_PATH", "LUA_CPATH")}
                for keyname, suffix in (("XDG_CONFIG_HOME", "profiles"), ("XDG_DATA_HOME", "profiles/data"), ("XDG_STATE_HOME", "profiles/state"), ("XDG_CACHE_HOME", "cache/native"), ("TMPDIR", "cache/tmp")):
                    directory = self.storage.safe_path(f"apps/media/{suffix}/{application}")
                    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                    env[keyname] = str(directory)
                if application == "vlc":
                    command = [str(executable), "--no-one-instance", "--no-metadata-network-access", "--", str(path)]
                elif application == "office":
                    profile = self.storage.safe_path("apps/media/profiles/office/user")
                    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
                    command = [str(executable), "-env:UserInstallation=" + profile.as_uri(), str(path)]
                else:
                    command = ["/usr/bin/dbus-run-session", "--", str(executable), str(path.parent)]
                self.storage.validate()
                process = subprocess.Popen(command, env=env, cwd=self.storage.root, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            _NATIVE[key] = process
        def watch():
            try:
                while process.poll() is None:
                    self.storage.validate()
                    time.sleep(0.5)
            except (OfflineError, OSError):
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            finally:
                with _NATIVE_LOCK:
                    if _NATIVE.get(key) is process:
                        _NATIVE.pop(key, None)
        threading.Thread(target=watch, daemon=True).start()
        return {"accepted": True, "application": application, "file_id": identity,
                "scope": "launch-request-not-playback-verification"}

    def stop_native(self, application="vlc"):
        if application not in ("vlc", "office", "files"):
            raise OfflineError("Unknown managed application.", "invalid_request")
        with _NATIVE_LOCK:
            process = _NATIVE.get((self.storage.volume_id, application))
        if process and process.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                raise OfflineError("The application is still closing; close it before ejecting.", "busy")
        return {"ok": True, "application": application}
