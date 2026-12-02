"""Media HTTP handlers called only after the server's authentication checks.

The root server owns a short-lived HttpOnly SameSite=Strict cookie restricted
to /stream/. That cookie is accepted for read-only stream requests only. Every
other endpoint still requires the existing API token and origin/host checks.
No token or credential is carried in a media URL.
"""
from __future__ import annotations

from email.utils import formatdate
import os
import stat
from urllib.parse import quote

from .errors import OfflineError
from .library import CHUNK_SIZE, MAX_THUMBNAIL_BYTES, MediaLibrary, byte_range, open_public, verify_open_file


def _one(query, key, default=None):
    values = query.get(key, [default])
    if len(values) != 1:
        raise OfflineError("Duplicate query parameter.", "invalid_request")
    return values[0]


def _number(query, key, default):
    try:
        return int(_one(query, key, str(default)))
    except (ValueError, TypeError) as exc:
        raise OfflineError("Invalid page parameter.", "invalid_request") from exc


def _keys(body, allowed):
    if not isinstance(body, dict) or set(body) - set(allowed):
        raise OfflineError("Unexpected operation arguments.", "invalid_request")


def _stream_headers(handler, row, info, selected, download=False):
    start, end = selected if selected is not None else (0, info.st_size - 1)
    length = max(0, end - start + 1)
    handler._headers(206 if selected is not None else 200, row["mime"], length)
    handler.send_header("Accept-Ranges", "bytes")
    handler.send_header("Last-Modified", formatdate(info.st_mtime, usegmt=True))
    # Metadata-only validators are deliberately weak, not claimed content hashes.
    handler.send_header("ETag", f'W/"{info.st_size:x}-{info.st_mtime_ns:x}"')
    disposition = "inline" if not download and row["kind"] in ("audio", "video", "image") else "attachment"
    handler.send_header("Content-Disposition", disposition + "; filename*=UTF-8''" + quote(row["name"], safe=""))
    if selected is not None:
        handler.send_header("Content-Range", f"bytes {start}-{end}/{info.st_size}")
    handler.end_headers()
    return start, length


def _invalid_range(handler, size):
    handler._headers(416, "text/plain; charset=utf-8", 0)
    handler.send_header("Content-Range", f"bytes */{size}")
    handler.send_header("Accept-Ranges", "bytes")
    handler.end_headers()


def stream(handler, library, identity, view="original", download=False):
    if view == "subtitles":
        data = library.subtitles(identity)
        handler._headers(200, "text/vtt; charset=utf-8", len(data))
        handler.end_headers()
        if handler.command != "HEAD":
            for offset in range(0, len(data), CHUNK_SIZE):
                library.storage.validate()
                handler.wfile.write(data[offset:offset + CHUNK_SIZE])
        return
    if view == "thumbnail":
        path, _row = library.thumbnail_path(identity)
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= MAX_THUMBNAIL_BYTES:
                raise OfflineError("Invalid thumbnail file.", "unsafe_path")
            library.storage.validate()
            handler._headers(200, "image/jpeg", info.st_size)
            handler.end_headers()
            if handler.command != "HEAD":
                while chunk := handle.read(CHUNK_SIZE):
                    verify_open_file(library.storage, handle, info)
                    handler.wfile.write(chunk)
        return
    if view != "original":
        raise OfflineError("Unknown media representation.", "invalid_request")
    row = library.get(identity)
    with open_public(library.storage, row["path"], row) as (handle, info):
        if download and info.st_size > 32 * 1024 * 1024:
            raise OfflineError("Browser download copies are limited to 32 MiB; use the native file manager for larger exports.", "download_limit")
        selected = None
        range_header = handler.headers.get("Range")
        # A weak validator cannot satisfy If-Range. Send the full current
        # representation instead of stitching bytes from uncertain versions.
        if range_header and not handler.headers.get("If-Range"):
            try:
                selected = byte_range(range_header, info.st_size)
            except OfflineError as exc:
                if exc.code != "invalid_range":
                    raise
                _invalid_range(handler, info.st_size)
                return
        start, remaining = _stream_headers(handler, row, info, selected, download)
        if handler.command == "HEAD":
            return
        handle.seek(start)
        while remaining:
            verify_open_file(library.storage, handle, info)
            chunk = handle.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                raise OfflineError("File ended before its declared length.", "file_changed")
            verify_open_file(library.storage, handle, info)
            handler.wfile.write(chunk)
            remaining -= len(chunk)


def handle_get(handler, path, query):
    if not (path.startswith("/api/library/") or path == "/api/media" or path.startswith("/api/media/") or path.startswith("/stream/")):
        return False
    library = MediaLibrary(handler.server.manager.storage())
    if path.startswith("/stream/"):
        identity = path.removeprefix("/stream/")
        if "/" in identity:
            raise OfflineError("Unknown stream.", "not_found")
        requested_download = _one(query, "download", "0")
        if requested_download not in ("0", "1"):
            raise OfflineError("Invalid download option.", "invalid_request")
        stream(handler, library, identity, _one(query, "view", "original"), requested_download == "1")
        return True
    if path == "/api/library/browse":
        value = library.browse(_one(query, "path", "library"), limit=_number(query, "limit", 100), offset=_number(query, "offset", 0))
    elif path == "/api/media/status":
        value = library.status()
    elif path == "/api/media":
        value = library.list(kind=_one(query, "kind"), query=_one(query, "q", ""), limit=_number(query, "limit", 60), offset=_number(query, "offset", 0), prefix=_one(query, "prefix"))
    elif path == "/api/media/collections":
        value = {"collections": library.collections(_one(query, "kind", "playlist"))}
    else:
        pieces = path.strip("/").split("/")
        if len(pieces) not in (3, 4) or pieces[:2] != ["api", "media"]:
            return False
        identity = pieces[2]
        if len(pieces) == 3:
            value = {"item": library.get(identity)}
        elif pieces[3] == "resume":
            value = library.resume(identity)
        elif pieces[3] == "subtitles":
            value = {"items": library.associated_subtitles(identity)}
        elif pieces[3] == "preview":
            value = library.preview(identity)
        else:
            return False
    handler._json(200, value)
    return True


def handle_post(handler, path, body):
    if not path.startswith(("/api/media/", "/api/library/")):
        return False
    library = MediaLibrary(handler.server.manager.storage())
    if path == "/api/media/register":
        _keys(body, ("path",))
        value = {"item": library.register(body.get("path"))}
    elif path == "/api/media/scan":
        _keys(body, ("roots", "limit", "restart", "cancel"))
        value = library.scan(body.get("roots"), limit=body.get("limit", 1000), restart=body.get("restart", False), cancel=body.get("cancel", False))
    elif path == "/api/media/thumbnail":
        _keys(body, ("id",))
        value = library.thumbnail(body.get("id"))
    elif path == "/api/media/resume":
        _keys(body, ("id", "position", "duration"))
        if "position" not in body or "duration" not in body:
            raise OfflineError("Playback position and duration are required.", "invalid_request")
        value = library.resume(body.get("id"), body["position"], body["duration"])
    elif path == "/api/media/collection":
        _keys(body, ("kind", "id", "title", "items", "expected_revision"))
        value = library.save_collection(body.get("kind"), body.get("id"), body.get("title"), body.get("items"), expected_revision=body.get("expected_revision"))
    elif path == "/api/media/native":
        _keys(body, ("id", "application"))
        value = library.native(body.get("id"), body.get("application", "vlc"))
    elif path == "/api/media/native/stop":
        _keys(body, ("application",))
        value = library.stop_native(body.get("application", "vlc"))
    elif path == "/api/library/rename":
        _keys(body, ("id", "name"))
        value = library.rename(body.get("id"), body.get("name"))
    else:
        return False
    handler._json(200, value)
    return True
