"""Verified content downloads with an atomic activation record on the data disk.

Successful downloads are immutable files. A crash before state replacement leaves
the previously active version intact; an orphaned verified file can be reused.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import struct
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from .catalog import default_sources, identifier, trusted_url, validate_source, SHA_RE, MAX_SOURCE_BYTES
from .errors import OfflineError

ATOM = "{http://www.w3.org/2005/Atom}"
METALINK = "{urn:ietf:params:xml:ns:metalink}"
OPDS_URL = "https://opds.library.kiwix.org/catalog/v2/entries"
CHUNK = 1024 * 1024
META_LIMIT = 2 * CHUNK


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_json(path: Path, default):
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = handle.read(8 * CHUNK + 1)
        if len(data) > 8 * CHUNK:
            raise ValueError("state too large")
        return json.loads(data)
    except FileNotFoundError:
        return copy.deepcopy(default)
    except (OSError, ValueError) as exc:
        raise OfflineError(f"Zustandsdatei {path.name} ist nicht lesbar; keine Änderung vorgenommen.", "state_corrupt") from exc


class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        trusted_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class HTTPClient:
    """HTTPS-only. Redirects may not escape the compiled source trust list."""
    def __init__(self):
        self.opener = urllib.request.build_opener(RestrictedRedirect())

    def open(self, url: str, headers=None):
        trusted_url(url)
        request = urllib.request.Request(url, headers={
            "User-Agent": "OfflineWerk/0.1 (+offline library manager)",
            "Accept-Encoding": "identity", **(headers or {})})
        try:
            return self.opener.open(request, timeout=30)
        except (urllib.error.URLError, OSError) as exc:
            raise OfflineError("Quelle ist nicht erreichbar oder TLS-/HTTP-Prüfung fehlgeschlagen.", "download_failed") from exc

    def read_small(self, url: str) -> bytes:
        with self.open(url) as response:
            data = response.read(META_LIMIT + 1)
        if len(data) > META_LIMIT:
            raise OfflineError("Quellenmetadaten überschreiten das Größenlimit.", "metadata_too_large")
        return data


def _xml(data: bytes):
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise OfflineError("Unzulässige XML-Deklaration im Quellenkatalog.", "invalid_catalog")
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise OfflineError("Der Quellenkatalog enthält kein gültiges XML.", "invalid_catalog") from exc


def resolve_kiwix(source: dict, http: HTTPClient) -> dict:
    query = {"name": source["name"], "count": "100"}
    if source.get("language"):
        query["lang"] = source["language"]
    feed = _xml(http.read_small(OPDS_URL + "?" + urllib.parse.urlencode(query)))
    candidates = []
    for entry in feed.findall(ATOM + "entry"):
        if entry.findtext(ATOM + "name") != source["name"]:
            continue
        if (entry.findtext(ATOM + "flavour") or "") != source["flavour"]:
            continue
        for link in entry.findall(ATOM + "link"):
            if link.get("type") != "application/x-zim" or "acquisition" not in link.get("rel", ""):
                continue
            url = link.get("href", "")
            parsed = urllib.parse.urlsplit(url)
            if parsed.hostname not in ("download.kiwix.org", "lb.download.kiwix.org", "mirror.download.kiwix.org"):
                raise OfflineError("Kiwix liefert einen unerwarteten Download-Host.", "invalid_catalog")
            path = parsed.path.removesuffix(".meta4")
            if not path.startswith("/zim/") or not path.endswith(".zim") or ".." in path.split("/"):
                raise OfflineError("Kiwix liefert einen ungültigen Archivpfad.", "invalid_catalog")
            filename = Path(path).name
            # The fixed official mirror avoids opaque redirects to changing mirrors.
            download_url = "https://mirror.download.kiwix.org" + path
            try:
                size = int(link.get("length", "0"))
            except ValueError as exc:
                raise OfflineError("Kiwix meldet keine gültige Archivgröße.", "invalid_catalog") from exc
            if not 0 < size <= source["max_bytes"]:
                raise OfflineError("Kiwix-Archiv überschreitet das gewählte Größenlimit.", "size_limit")
            published = entry.findtext(ATOM + "updated") or ""
            candidates.append({"url": download_url, "filename": filename, "size_bytes": size,
                               "published_at": published, "format": "zim", "version_label": published,
                               "metalink_url": "https://lb.download.kiwix.org" + path + ".meta4"})
    if not candidates:
        raise OfflineError("Für diese Kiwix-Auswahl ist derzeit kein passendes Archiv veröffentlicht.", "source_unavailable")
    candidate = max(candidates, key=lambda x: (x["published_at"], x["filename"]))
    # OPDS length is rounded to KiB. Metalink carries the exact byte count.
    # SHA-256 is obtained through the publisher's authenticated HTTPS metadata.
    metadata = _xml(http.read_small(candidate["metalink_url"]))
    files = metadata.findall(METALINK + "file")
    if len(files) != 1 or files[0].get("name") != candidate["filename"]:
        raise OfflineError("Kiwix-Metalink und Archivname passen nicht zusammen.", "invalid_digest")
    try:
        exact_size = int(files[0].findtext(METALINK + "size", "0"))
    except ValueError as exc:
        raise OfflineError("Ungültige Kiwix-Metalinkgröße.", "invalid_catalog") from exc
    if not 0 < exact_size <= source["max_bytes"]:
        raise OfflineError("Kiwix-Archiv überschreitet das gewählte Größenlimit.", "size_limit")
    checksum = next((h.text.strip().lower() for h in files[0].findall(METALINK + "hash")
                     if h.get("type") == "sha-256" and h.text), "")
    if not SHA_RE.fullmatch(checksum):
        raise OfflineError("Kiwix liefert keine gültige SHA-256-Prüfsumme.", "invalid_digest")
    candidate["sha256"] = checksum
    candidate["size_bytes"] = exact_size
    candidate["checksum_url"] = candidate["metalink_url"]
    return candidate


def _sha256(path: Path, validate=lambda: None) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(4 * CHUNK), b""):
            validate()
            digest.update(chunk)
    return digest.hexdigest()


def validate_artifact(path: Path, format_name: str) -> dict:
    """Reject wrong formats; raster MBTiles must be fully usable without assets/CDNs."""
    size = path.stat().st_size
    if size == 0:
        raise OfflineError("Die heruntergeladene Datei ist leer.", "invalid_artifact")
    if format_name == "zim":
        with path.open("rb") as handle:
            header = handle.read(80)
        if len(header) != 80 or header[:4] != b"ZIM\x04":
            raise OfflineError("Kein gültiger ZIM-Header.", "invalid_artifact")
        checksum_position = struct.unpack_from("<Q", header, 72)[0]
        if checksum_position + 16 != size:
            raise OfflineError("ZIM-Archiv ist abgeschnitten oder der Header ist inkonsistent.", "invalid_artifact")
        checker = shutil.which("zimcheck")
        if checker:
            checked = subprocess.run([checker, "--checksum", str(path)], stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, timeout=6 * 3600, check=False)
            if checked.returncode:
                raise OfflineError("zimcheck hat das Archiv zurückgewiesen.", "invalid_artifact")
        return {"format": "zim", "structural_check": "header+zimcheck" if checker else "header",
                "reader_test_required": True}
    if format_name == "mbtiles":
        try:
            uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
            with contextlib.closing(sqlite3.connect(uri, uri=True)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                integrity = db.execute("PRAGMA quick_check").fetchone()
                if integrity != ("ok",):
                    raise ValueError("invalid sqlite structure")
                # Views, triggers and virtual tables are not part of this restricted format.
                tables = dict(db.execute("SELECT name,type FROM sqlite_master WHERE name IN ('metadata','tiles')"))
                if tables != {"metadata": "table", "tiles": "table"}:
                    raise ValueError("metadata/tiles physical tables required")
                metadata = dict(db.execute("SELECT name,value FROM metadata LIMIT 1000"))
                fmt = metadata.get("format", "")
                if fmt not in ("png", "jpg", "jpeg", "webp"):
                    raise ValueError("raster tiles required")
                sample_size = db.execute("SELECT length(tile_data) FROM tiles LIMIT 1").fetchone()
                if not sample_size or not isinstance(sample_size[0], int) or not 1 <= sample_size[0] <= 16 * CHUNK:
                    raise ValueError("missing or excessive tile")
                tile = db.execute("SELECT zoom_level,tile_column,tile_row,tile_data FROM tiles LIMIT 1").fetchone()
                if not tile or not isinstance(tile[3], bytes):
                    raise ValueError("missing or excessive tile")
                z, x, y, image = tile
                if not all(isinstance(v, int) for v in (z, x, y)) or not 0 <= z <= 22 or not 0 <= x < (1 << z) or not 0 <= y < (1 << z):
                    raise ValueError("tile coordinates")
                if not (image.startswith(b"\x89PNG\r\n\x1a\n") or image.startswith(b"\xff\xd8\xff")
                        or (image.startswith(b"RIFF") and image[8:12] == b"WEBP")):
                    raise ValueError("tile format")
                if metadata.get("scheme", "tms") != "tms":
                    raise ValueError("unsupported tile scheme")
                return {"format": "mbtiles", "tile_format": fmt, "structural_check": "sqlite+tile",
                        "attribution": str(metadata.get("attribution", ""))[:2000],
                        "bounds": str(metadata.get("bounds", ""))[:200],
                        "minzoom": str(metadata.get("minzoom", z)),
                        "maxzoom": str(metadata.get("maxzoom", z))}
        except (sqlite3.Error, ValueError, TypeError, OSError) as exc:
            raise OfflineError("Kein unterstütztes Raster-MBTiles-Archiv: Tabellen, Bildkacheln und TMS-Schema prüfen.", "invalid_artifact") from exc
    if format_name != "file":
        raise OfflineError("Unbekanntes Dateiformat.", "invalid_artifact")
    return {"format": "file", "structural_check": "sha256-only", "reader_test_required": True}


class ContentManager:
    def __init__(self, storage, catalog_path=None, *, http=None):
        self.storage = storage
        self.defaults = default_sources(catalog_path)
        self.http = http or HTTPClient()

    def _state(self):
        state = read_json(self.storage.safe_path("state/content.json"), {"schema_version": 1, "sources": {}})
        if not isinstance(state, dict) or state.get("schema_version") != 1 or not isinstance(state.get("sources"), dict):
            raise OfflineError("Unbekanntes Inhaltszustandsformat.", "state_corrupt")
        return state

    def _sources(self):
        local = read_json(self.storage.safe_path("config/sources.json"), {"schema_version": 1, "sources": []})
        if not isinstance(local, dict) or local.get("schema_version") != 1 or not isinstance(local.get("sources"), list):
            raise OfflineError("Unbekanntes Quellenformat.", "state_corrupt")
        merged = {source["id"]: copy.deepcopy(source) for source in self.defaults}
        for source in local["sources"]:
            source = validate_source(source)
            merged[source["id"]] = source
        # A local import's source definition and activation live in one atomic
        # state record. A power loss cannot publish a source without its version.
        for source_id, entry in self._state()["sources"].items():
            if entry.get("local_source") is not None:
                source = validate_source(entry["local_source"])
                if source["id"] != source_id or source["provider"] != "local":
                    raise OfflineError("Lokaler Inhaltszustand ist inkonsistent.", "state_corrupt")
                merged[source_id] = source
        return merged

    def catalog(self):
        self.storage.validate()
        state = self._state()
        output = []
        for source in self._sources().values():
            entry = state["sources"].get(source["id"], {})
            active = next((v for v in entry.get("versions", []) if v["version"] == entry.get("active")), None)
            present = False
            if active:
                path = self.storage.safe_path(active['path'])
                present = path.is_file() and path.stat().st_size == active['size_bytes']
            output.append({**source, "installed": active is not None, "present": present,
                           "active_version": entry.get("active"), "previous_version": entry.get("previous"),
                           "last_success": entry.get("last_success"), "last_error": entry.get("last_error"),
                           "last_checked": entry.get("last_checked"),
                           "size_bytes": active["size_bytes"] if active else 0,
                           "active_path": active["path"] if active else None})
        return output

    def save_source(self, source):
        with self.storage.lock():
            known = self._sources()
            source_id = identifier(source.get("id")) if isinstance(source, dict) else identifier(None)
            merged = {**known.get(source_id, {}), **source}
            validated = validate_source(merged)
            if validated["provider"] == "local" or known.get(source_id, {}).get("provider") == "local":
                state = self._state()
                entry = state["sources"].get(source_id, {})
                old = entry.get("local_source")
                if not old:
                    raise OfflineError("Lokale Quellen zuerst mit dem Importbefehl prüfen und übernehmen.", "local_source")
                if any(validated.get(key) != old.get(key) for key in ("provider", "kind", "format", "sha256", "size_bytes")):
                    raise OfflineError("Eine lokale Fassung nur durch einen neuen geprüften Import ändern.", "local_source")
                entry["local_source"] = validated
                self.storage.atomic_json(self.storage.safe_path("state/content.json"), state)
                return validated
            known[source_id] = validated
            target = self.storage.safe_path("config/sources.json")
            target.parent.mkdir(parents=True, exist_ok=True)
            self.storage.atomic_json(target, {"schema_version": 1, "sources": list(known.values())})
            return validated

    def import_local(self, path, source_id, title, expected_sha256, kind="map"):
        """Copy and verify a local HDD archive; never move or delete the original.

        Imports share the download activation journal, so the Kiwix launcher and
        map viewer see exactly the same inventory and rollback mechanism.
        """
        identifier(source_id)
        if kind not in ("map", "zim"):
            raise OfflineError("Import unterstützt Raster-MBTiles und ZIM.", "invalid_source")
        if not isinstance(expected_sha256, str) or not SHA_RE.fullmatch(expected_sha256.lower()):
            raise OfflineError("Für den Import ist die erwartete SHA-256-Prüfsumme erforderlich.", "invalid_digest")
        digest = expected_sha256.lower()
        try:
            original = Path(os.path.abspath(os.path.expanduser(os.fspath(path))))
        except (TypeError, ValueError) as exc:
            raise OfflineError("Ungültiger Importpfad.", "unsafe_path") from exc
        with self.storage.lock():
            mount = self.storage.mount_path
            try:
                relative_original = original.relative_to(mount)
            except ValueError as exc:
                raise OfflineError("Die Importdatei muss auf der registrierten externen HDD liegen.", "unsafe_path") from exc
            current = mount
            for component in relative_original.parts:
                current = current / component
                if current.is_symlink():
                    raise OfflineError("Der Importpfad darf keine symbolischen Links enthalten.", "unsafe_path")
            try:
                original_info = original.stat()
            except OSError as exc:
                raise OfflineError("Die Importdatei ist nicht lesbar.", "content_missing") from exc
            if not stat.S_ISREG(original_info.st_mode) or original_info.st_dev != self.storage.root.stat().st_dev:
                raise OfflineError("Import erwartet eine reguläre Datei auf der registrierten HDD.", "unsafe_path")
            size = original_info.st_size
            if not 0 < size <= MAX_SOURCE_BYTES:
                raise OfflineError("Importdatei ist leer oder überschreitet 1 TiB.", "size_limit")
            source = validate_source({"id": source_id, "title": title, "provider": "local", "kind": kind,
                                      "format": "mbtiles" if kind == "map" else "zim", "enabled": False,
                                      "sha256": digest, "size_bytes": size, "max_bytes": size,
                                      "description": "Lokaler geprüfter Import; Aktualisierung durch erneuten Import."})
            known = self._sources().get(source_id)
            if known and (known["provider"] != "local" or known["kind"] != kind):
                raise OfflineError("Diese Kennung gehört zu einer anderen Quelle; für den Import eine eigene Kennung wählen.", "source_conflict")
            state = copy.deepcopy(self._state())
            entry = state["sources"].setdefault(source_id, {"versions": []})
            previous_artifact = next((v for v in entry["versions"] if v["version"] == digest), None)
            filename = source_id + (".mbtiles" if kind == "map" else ".zim")
            category = "maps" if kind == "map" else "knowledge"
            relative = previous_artifact["path"] if previous_artifact else f"{category}/{source_id}/{digest}/{filename}"
            final = self.storage.safe_path(relative)
            # A second import still verifies the supplied source, even if a
            # checked version with this digest already exists in the library.
            copy_required = not final.exists()
            self.storage.ensure_space(size if copy_required else 0)
            stage = self.storage.safe_path(f"staging/import-{source_id}-{uuid.uuid4().hex}.part")
            stage.parent.mkdir(parents=True, exist_ok=True)
            hasher = hashlib.sha256()
            input_fd = os.open(original, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(input_fd, "rb") as reader:
                opened_info = os.fstat(reader.fileno())
                if ((opened_info.st_dev, opened_info.st_ino) != (original_info.st_dev, original_info.st_ino)
                        or not stat.S_ISREG(opened_info.st_mode)):
                    raise OfflineError("Importdatei hat sich vor dem Öffnen geändert.", "source_changed")
                writer_context = (os.fdopen(os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb")
                                  if copy_required else contextlib.nullcontext(None))
                count = 0
                with writer_context as writer:
                    for chunk in iter(lambda: reader.read(CHUNK), b""):
                        self.storage.validate()
                        count += len(chunk)
                        if count > size:
                            raise OfflineError("Importdatei hat sich während des Kopierens geändert.", "source_changed")
                        if writer is not None:
                            self.storage.ensure_space(len(chunk))
                            writer.write(chunk)
                        hasher.update(chunk)
                    if writer is not None:
                        writer.flush()
                        os.fsync(writer.fileno())
                finished_info = os.fstat(reader.fileno())
                if (count != size or (finished_info.st_size, finished_info.st_mtime_ns, finished_info.st_ctime_ns)
                        != (original_info.st_size, original_info.st_mtime_ns, original_info.st_ctime_ns)):
                    raise OfflineError("Importdatei hat sich während des Kopierens geändert.", "source_changed")
            if hasher.hexdigest() != digest:
                raise OfflineError("SHA-256-Prüfung des Imports fehlgeschlagen; vorhandene Fassung bleibt aktiv.", "checksum_mismatch")
            if not copy_required and _sha256(final, self.storage.validate) != digest:
                raise OfflineError("Die vorhandene Bibliotheksfassung ist beschädigt.", "checksum_mismatch")
            validation = validate_artifact(stage if copy_required else final, source["format"])
            self.storage.validate()
            if copy_required:
                final.parent.mkdir(parents=True, exist_ok=True)
                os.replace(stage, final)
                directory_fd = os.open(final.parent, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            record = {"version": digest, "sha256": digest, "path": relative, "size_bytes": size,
                      "filename": Path(relative).name, "source_url": None,
                      "imported_from": relative_original.as_posix(), "published_at": None,
                      "version_label": "Lokaler Import", "verified_at": now(), "validation": validation}
            entry["versions"] = [v for v in entry["versions"] if v["version"] != digest] + [record]
            changed = entry.get("active") != digest
            if changed:
                entry["previous"] = entry.get("active")
            entry["active"] = digest
            entry["local_source"] = source
            entry["last_checked"] = now()
            entry["last_success"] = now()
            entry["last_error"] = None
            state["last_success"] = entry["last_success"]
            self.storage.atomic_json(self.storage.safe_path("state/content.json"), state)
            return {"ok": True, "id": source_id, "status": "updated" if changed else "current",
                    "version": digest, "size_bytes": size, "path": relative, "active_path": relative}

    def inventory(self):
        self.storage.validate()
        state = self._state()
        items = []
        for source in self.catalog():
            entry = state["sources"].get(source["id"], {})
            versions = copy.deepcopy(entry.get("versions", []))
            items.append({**source, "versions": versions})
        return {"items": items, "total_bytes": sum(v["size_bytes"] for item in items for v in item["versions"]),
                "last_update": state.get("last_success")}

    def _resolve(self, source):
        if source["provider"] == "kiwix":
            return resolve_kiwix(source, self.http)
        url = trusted_url(source["url"])
        filename = urllib.parse.unquote(Path(urllib.parse.urlsplit(url).path).name)
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,199}", filename) or ".." in filename:
            raise OfflineError("Die Download-Datei benötigt einen einfachen sicheren Dateinamen.", "invalid_filename")
        return {"url": url, "filename": filename, "sha256": source["sha256"],
                "size_bytes": source.get("size_bytes"), "format": source["format"],
                "version_label": source.get("version", ""), "published_at": None}

    def _download(self, source, resolved):
        digest = resolved["sha256"]
        stage = self.storage.safe_path(f"staging/{source['id']}-{digest}.part")
        stage.parent.mkdir(parents=True, exist_ok=True)
        maximum = source["max_bytes"]
        expected = resolved.get("size_bytes")
        offset = stage.stat().st_size if stage.exists() else 0
        if offset > maximum or (expected is not None and offset > expected):
            raise OfflineError("Vorhandener Teildownload überschreitet das Quellenlimit; manuell prüfen.", "invalid_partial")
        if expected and offset == expected and _sha256(stage, self.storage.validate) == digest:
            return stage, offset
        if expected and offset == expected:
            self.storage.validate()
            quarantine = self.storage.safe_path(f"staging/{source['id']}-{uuid.uuid4().hex}.rejected")
            os.replace(stage, quarantine)
            offset = 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        with self.http.open(resolved["url"], headers=headers) as response:
            status = getattr(response, "status", 200)
            resumed = offset > 0 and status == 206
            if status not in (200, 206) or (status == 206 and not resumed):
                raise OfflineError("Unerwarteter HTTP-Status beim Download.", "download_failed")
            if resumed:
                content_range = response.headers.get("Content-Range", "")
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
                if not match or int(match[1]) != offset or int(match[2]) < offset:
                    raise OfflineError("Server liefert keinen konsistenten fortgesetzten Download.", "invalid_partial")
                declared_total = int(match[3])
                if expected is not None and declared_total != expected:
                    raise OfflineError("Archivgröße hat sich beim Fortsetzen geändert.", "invalid_partial")
                expected = expected or declared_total
            else:
                offset = 0
            length = response.headers.get("Content-Length")
            if length is not None:
                try:
                    advertised = int(length) + offset
                except ValueError as exc:
                    raise OfflineError("Ungültige Downloadgröße.", "download_failed") from exc
                if expected is not None and expected != advertised:
                    raise OfflineError("Downloadgröße stimmt nicht mit dem Katalog überein.", "size_mismatch")
                expected = expected or advertised
            if expected is not None and not 0 < expected <= maximum:
                raise OfflineError("Download überschreitet das Größenlimit.", "size_limit")
            self.storage.ensure_space((expected or maximum) - offset)
            # Verify the full resumed file, not just newly transferred bytes.
            hasher = hashlib.sha256()
            if resumed:
                with stage.open("rb") as old:
                    for chunk in iter(lambda: old.read(CHUNK), b""):
                        self.storage.validate()
                        hasher.update(chunk)
            flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
            flags |= os.O_APPEND if resumed else os.O_TRUNC
            fd = os.open(stage, flags, 0o600)
            count = offset
            with os.fdopen(fd, "ab" if resumed else "wb") as handle:
                while True:
                    self.storage.validate()
                    chunk = response.read(CHUNK)
                    if not chunk:
                        break
                    count += len(chunk)
                    if count > maximum or (expected is not None and count > expected):
                        raise OfflineError("Download hat das angekündigte Größenlimit überschritten.", "size_limit")
                    self.storage.ensure_space(len(chunk))
                    handle.write(chunk)
                    hasher.update(chunk)
                handle.flush()
                os.fsync(handle.fileno())
            if expected is not None and count != expected:
                raise OfflineError("Download ist unvollständig; vorherige Fassung bleibt aktiv.", "incomplete_download")
            if hasher.hexdigest() != digest:
                # Keep corrupt bytes out of future resume attempts without deleting a good version.
                self.storage.validate()
                quarantine = self.storage.safe_path(f"staging/{source['id']}-{uuid.uuid4().hex}.rejected")
                os.replace(stage, quarantine)
                raise OfflineError("SHA-256-Prüfung fehlgeschlagen; Datei wurde nicht aktiviert.", "checksum_mismatch")
            return stage, count

    def _update_one(self, source, state):
        self.storage.validate()
        candidate_state = copy.deepcopy(state)
        resolved = self._resolve(source)
        source_id = source["id"]
        digest = resolved["sha256"]
        entry = candidate_state["sources"].setdefault(source_id, {"versions": []})
        entry["last_checked"] = now()
        previous_artifact = next((v for v in entry["versions"] if v["version"] == digest), None)
        if entry.get("active") == digest and previous_artifact:
            current = self.storage.safe_path(previous_artifact["path"])
            if current.is_file() and current.stat().st_size == previous_artifact["size_bytes"]:
                entry["last_error"] = None
                state.clear()
                state.update(candidate_state)
                return {"id": source_id, "status": "current", "version": digest}
            raise OfflineError("Aktive Datei fehlt oder ihre Größe hat sich geändert.", "content_missing")
        category = "knowledge" if source["kind"] == "zim" else "maps" if source["kind"] == "map" else "knowledge"
        relative = (previous_artifact["path"] if previous_artifact
                    else f"{category}/{source_id}/{digest}/{resolved['filename']}")
        final = self.storage.safe_path(relative)
        if final.exists():
            if _sha256(final, self.storage.validate) != digest:
                raise OfflineError("Bereits vorhandene Version ist beschädigt.", "checksum_mismatch")
            validation = validate_artifact(final, resolved["format"])
            size = final.stat().st_size
        else:
            stage, size = self._download(source, resolved)
            validation = validate_artifact(stage, resolved["format"])
            self.storage.validate()
            final.parent.mkdir(parents=True, exist_ok=True)
            os.replace(stage, final)
            directory_fd = os.open(final.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        record = {"version": digest, "sha256": digest, "path": relative, "size_bytes": size,
                  "filename": Path(relative).name, "source_url": resolved["url"],
                  "published_at": resolved.get("published_at"), "version_label": resolved.get("version_label"),
                  "verified_at": now(), "validation": validation}
        entry["versions"] = [v for v in entry["versions"] if v["version"] != digest] + [record]
        entry["previous"] = entry.get("active")
        entry["active"] = digest
        entry["last_success"] = now()
        entry["last_error"] = None
        candidate_state["last_success"] = entry["last_success"]
        self.storage.atomic_json(self.storage.safe_path("state/content.json"), candidate_state)
        state.clear()
        state.update(candidate_state)
        return {"id": source_id, "status": "updated", "version": digest, "size_bytes": size, "path": relative}

    def update(self, source_ids=None):
        with self.storage.lock():
            sources = self._sources()
            if source_ids is not None and (not isinstance(source_ids, list) or len(source_ids) > 500):
                raise OfflineError("Ungültige Quellenliste.", "invalid_source")
            selected = source_ids if source_ids is not None else [key for key, value in sources.items() if value["enabled"]]
            for source_id in selected:
                identifier(source_id)
                if source_id not in sources:
                    raise OfflineError("Unbekannte Inhaltsquelle.", "source_not_found")
            state = self._state()
            self.storage.safe_path("state").mkdir(parents=True, exist_ok=True)
            results = []
            for source_id in dict.fromkeys(selected):
                source = sources[source_id]
                if source["provider"] == "local":
                    results.append({"id": source_id, "status": "local",
                                    "message": "Lokale Quelle wird durch erneuten geprüften Import aktualisiert."})
                    continue
                if not source["enabled"]:
                    results.append({"id": source_id, "status": "disabled"})
                    continue
                try:
                    results.append(self._update_one(source, state))
                except (OfflineError, OSError, ValueError, subprocess.SubprocessError) as exc:
                    self.storage.validate()  # Disk loss must abort the complete operation.
                    entry = state["sources"].setdefault(source_id, {"versions": []})
                    entry["last_checked"] = now()
                    entry["last_error"] = str(exc)
                    results.append({"id": source_id, "status": "failed", "error": str(exc),
                                    "code": getattr(exc, "code", "update_failed")})
                self.storage.atomic_json(self.storage.safe_path("state/content.json"), state)
            report = {"ok": not any(row["status"] == "failed" for row in results),
                      "results": results, "completed_at": now()}
            self.storage.atomic_json(self.storage.safe_path("state/last-content-run.json"), report)
            return report

    def rollback(self, source_id):
        identifier(source_id)
        with self.storage.lock():
            state = self._state()
            entry = state["sources"].get(source_id, {})
            previous = entry.get("previous")
            version = next((v for v in entry.get("versions", []) if v["version"] == previous), None)
            if version is None:
                raise OfflineError("Keine vorherige geprüfte Version vorhanden.", "no_previous_version")
            path = self.storage.safe_path(version["path"])
            if not path.is_file():
                raise OfflineError("Die vorherige Fassung fehlt auf dem Datenträger.", "content_missing")
            if _sha256(path, self.storage.validate) != version["sha256"]:
                raise OfflineError("Die vorherige Fassung ist beschädigt und wird nicht aktiviert.", "checksum_mismatch")
            validate_artifact(path, version["validation"]["format"])
            entry["active"], entry["previous"] = previous, entry.get("active")
            entry["last_rollback"] = now()
            entry["last_error"] = None
            self.storage.atomic_json(self.storage.safe_path("state/content.json"), state)
            return {"ok": True, "id": source_id, "active_version": previous, "active_path": version["path"]}
