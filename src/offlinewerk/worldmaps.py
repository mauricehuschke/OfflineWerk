"""Complete CoMaps snapshots from signed upstream country manifests.

No planet generation, tile scraping, app execution, or partial activation occurs
here. The publisher currently supplies SHA-1 in an Ed25519-signed manifest;
SHA-256 is additionally recorded locally and is never labelled publisher SHA-256.
"""
from __future__ import annotations

import base64
import binascii
import contextlib
import copy
import hashlib
import http.client
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from .content import CHUNK, now, read_json
from .errors import OfflineError

PROFILE_PATH = Path("/usr/share/offlinewerk/profiles/comaps.json")
RECEIPT_PATH = Path("/var/lib/offlinewerk/comaps-installed.json")
META_URL = "https://cdn-us-1.comaps.app/meta/maps.json"
MAP_BASES = ("https://cdn-fi-1.comaps.app", "https://mapgen-fi-1.comaps.app")
TRUSTED_HOSTS = frozenset(("cdn-us-1.comaps.app", "cdn-fi-1.comaps.app", "mapgen-fi-1.comaps.app"))
PUBLIC_KEY_HEX = "91c0a9f6aa182371f047e256ab46489211acc2b51b13197fbe8c94eaa9749c7b"
SERIES_RE = re.compile(r"20\d\d\.\d\d\.\d\d\Z")
SNAPSHOT_RE = re.compile(r"20\d\d\.\d\d\.\d\d-\d{6}-[a-f0-9]{12}\Z")
SHA256_RE = re.compile(r"[a-f0-9]{64}\Z")
META_LIMIT = 4 * CHUNK
MAX_FILES = 10000
MAX_FILE_BYTES = 8 * 1024**3
MAX_WORLD_BYTES = 1024**4
IDENTITY_FIELDS = ("app_id", "ref", "ostree_commit", "runtime_ref", "runtime_commit",
                   "source_git_commit", "map_series")


def _trusted_url(url):
    try:
        parsed = urllib.parse.urlsplit(url)
        valid = (parsed.scheme == "https" and parsed.hostname in TRUSTED_HOSTS
                 and parsed.port in (None, 443) and not parsed.username and not parsed.password
                 and not parsed.fragment and not any(ord(c) < 33 for c in url))
    except (ValueError, TypeError) as exc:
        raise OfflineError("Ungültige Weltkartenadresse.", "untrusted_host") from exc
    if not valid:
        raise OfflineError("Weltkartenquelle liegt außerhalb der geprüften HTTPS-Hosts.", "untrusted_host")
    return url


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        _trusted_url(new_url)
        return super().redirect_request(request, response, code, message, headers, new_url)


class WorldHTTPClient:
    def __init__(self):
        self.opener = urllib.request.build_opener(_Redirects())

    def open(self, url, headers=None):
        request = urllib.request.Request(_trusted_url(url), headers={
            "User-Agent": "PrepBerlin/0.1 (verified offline world archive)",
            "Accept-Encoding": "identity", **(headers or {})})
        try:
            return self.opener.open(request, timeout=30)
        except (urllib.error.URLError, OSError) as exc:
            raise OfflineError("CoMaps-Quelle ist nicht erreichbar; vorhandene Karten bleiben erhalten.", "download_failed") from exc

    def read_small(self, url, limit=META_LIMIT):
        with self.open(url) as response:
            data = response.read(limit + 1)
        if len(data) > limit:
            raise OfflineError("Weltkartenmetadaten überschreiten das Größenlimit.", "invalid_manifest")
        return data


def _atomic_bytes(storage, path, data):
    storage.validate()
    path = storage.safe_path(str(path.relative_to(storage.root)))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, pending = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        storage.validate()
        os.replace(pending, path)
        _fsync_dir(path.parent)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(pending)


def _fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _read_bounded(path, limit):
    try:
        if not path.is_file() or path.stat().st_size > limit:
            raise ValueError("missing or oversized metadata")
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
        if len(data) > limit:
            raise ValueError("metadata grew while reading")
        return data
    except (OSError, ValueError) as exc:
        raise OfflineError("Weltkartenmetadaten fehlen, sind unlesbar oder überschreiten ihr Größenlimit.", "invalid_manifest") from exc


def verify_ed25519(manifest, signature, public_key_hex, work_directory):
    """Use Debian OpenSSL, with all temporary metadata on the external HDD."""
    if len(signature) != 64 or not SHA256_RE.fullmatch(public_key_hex):
        raise OfflineError("Ungültige CoMaps-Signatur oder öffentlicher Schlüssel.", "invalid_signature")
    executable = shutil.which("openssl")
    if not executable:
        raise OfflineError("OpenSSL fehlt für die obligatorische Manifest-Signaturprüfung.", "tool_missing")
    work_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="signature-", dir=work_directory) as directory:
        root = Path(directory)
        (root / "manifest").write_bytes(manifest)
        (root / "signature").write_bytes(signature)
        (root / "public.der").write_bytes(bytes.fromhex("302a300506032b6570032100" + public_key_hex))
        env = {key: value for key, value in os.environ.items() if key not in ("OPENSSL_CONF", "OPENSSL_MODULES")}
        result = subprocess.run([executable, "pkeyutl", "-verify", "-pubin", "-inkey", str(root / "public.der"),
                                 "-keyform", "DER", "-rawin", "-in", str(root / "manifest"),
                                 "-sigfile", str(root / "signature")], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, env=env)
        if result.returncode:
            raise OfflineError("Die CoMaps-Manifest-Signatur ist ungültig; kein Kartenstand wird übernommen.", "invalid_signature")
    return True


def parse_manifest(raw, series, version):
    """Return every unique downloadable leaf, including both world base files."""
    if len(raw) > META_LIMIT:
        raise OfflineError("Weltkartenmanifest ist zu groß.", "invalid_manifest")
    try:
        document = json.loads(raw)
        if (not isinstance(document, dict) or document.get("id") != "Countries"
                or document.get("map_series") != series or document.get("v") != version
                or isinstance(document.get("v"), bool)):
            raise ValueError("series/version mismatch")
        files = {}
        def walk(node, depth=0):
            if not isinstance(node, dict) or depth > 12:
                raise ValueError("invalid country tree")
            children = node.get("g")
            if children is not None:
                if not isinstance(children, list) or not children or "s" in node:
                    raise ValueError("ambiguous group")
                for child in children:
                    walk(child, depth + 1)
                return
            name, size, checksum = node.get("id"), node.get("s"), node.get("sha1_base64")
            if (not isinstance(name, str) or not name or not name[0].isalnum()
                    or name != name.strip() or len(name.encode("utf-8")) > 240
                    or any(ord(c) < 32 or ord(c) == 127 or c in "/\\" for c in name)):
                raise ValueError("unsafe map name")
            if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= MAX_FILE_BYTES:
                raise ValueError("unsafe map size")
            if not isinstance(checksum, str) or len(base64.b64decode(checksum, validate=True)) != 20:
                raise ValueError("invalid SHA-1")
            entry = {"id": name, "filename": name + ".mwm", "size_bytes": size, "sha1_base64": checksum}
            if name in files and files[name] != entry:
                raise ValueError("conflicting duplicated map")
            files[name] = entry
            if len(files) > MAX_FILES:
                raise ValueError("too many maps")
        walk(document)
        if not {"World", "WorldCoasts"}.issubset(files) or len(files) < 3:
            raise ValueError("world base or regional maps missing")
        if sum(item["size_bytes"] for item in files.values()) > MAX_WORLD_BYTES:
            raise ValueError("world too large")
        return sorted(files.values(), key=lambda item: item["id"])
    except (ValueError, TypeError, RecursionError, binascii.Error) as exc:
        raise OfflineError("CoMaps-Manifest ist ungültig, widersprüchlich oder passt nicht zur freigegebenen App-Serie.", "invalid_manifest") from exc


class WorldMapManager:
    def __init__(self, storage, *, http=None, profile_path=None, receipt_path=None, verifier=None, runtime_probe=None):
        self.storage = storage
        self.http = http or WorldHTTPClient()
        source_profile = Path(__file__).resolve().parents[2] / "profiles/comaps.json"
        self.profile_path = Path(profile_path) if profile_path is not None else (PROFILE_PATH if PROFILE_PATH.exists() else source_profile)
        self.receipt_path = Path(receipt_path) if receipt_path is not None else RECEIPT_PATH
        self.verifier = verifier or verify_ed25519
        self.runtime_probe = runtime_probe

    def _profile(self):
        profile = read_json(self.profile_path, None)
        if (not isinstance(profile, dict) or profile.get("schema_version") != 1
                or profile.get("app_id") != "app.comaps.comaps"
                or not SERIES_RE.fullmatch(str(profile.get("map_series", "")))
                or isinstance(profile.get("base_map_version"), bool)
                or not isinstance(profile.get("base_map_version"), int)
                or not 100000 <= profile["base_map_version"] <= 991231
                or profile.get("countries_public_key_hex") != PUBLIC_KEY_HEX
                or any(not isinstance(profile.get(key), str) or not profile[key] for key in IDENTITY_FIELDS)
                or not isinstance(profile.get("runtime_components"), list)):
            raise OfflineError("Das geprüfte CoMaps-Installationsprofil fehlt oder ist ungültig.", "world_profile_missing")
        return profile

    def _compatibility(self, profile=None):
        try:
            profile = profile or self._profile()
            if self.runtime_probe is None:
                from .navigation import runtime_status
                report = runtime_status()
            else:
                report = self.runtime_probe()
            if not isinstance(report, dict):
                return False, "Die installierte CoMaps-Laufzeit konnte nicht geprüft werden."
            return report.get("compatible") is True, str(report.get("reason", "Laufzeitprüfung ohne Begründung."))
        except (OfflineError, OSError, ImportError) as exc:
            return False, str(exc)

    def _state(self):
        state = read_json(self.storage.safe_path("state/world.json"), {"schema_version": 1, "active": None, "previous": None})
        if not isinstance(state, dict) or state.get("schema_version") != 1:
            raise OfflineError("Weltkarten-Zustandsdatei ist beschädigt.", "state_corrupt")
        for field in ("active", "previous"):
            if state.get(field) is not None and not SNAPSHOT_RE.fullmatch(str(state[field])):
                raise OfflineError("Ungültige Weltkarten-Generation.", "state_corrupt")
        if not isinstance(state.get("invalid_snapshots", {}), dict):
            raise OfflineError("Ungültiger Weltkarten-Prüfzustand.", "state_corrupt")
        return state

    def _plan(self):
        plan = read_json(self.storage.safe_path("state/world-plan.json"), None)
        if plan is not None and (not isinstance(plan, dict) or plan.get("schema_version") != 1
                                 or not SNAPSHOT_RE.fullmatch(str(plan.get("id", "")))
                                 or not SERIES_RE.fullmatch(str(plan.get("series", "")))
                                 or not SHA256_RE.fullmatch(str(plan.get("manifest_sha256", "")))
                                 or any(isinstance(plan.get(key), bool) or not isinstance(plan.get(key), int)
                                        or plan[key] <= 0 for key in ("version", "file_count", "total_bytes"))):
            raise OfflineError("Gespeicherter Weltkartenplan ist beschädigt.", "state_corrupt")
        return plan

    def _snapshot(self, identity):
        if not isinstance(identity, str) or not SNAPSHOT_RE.fullmatch(identity):
            raise OfflineError("Ungültige Weltkarten-Generation.", "state_corrupt")
        return self.storage.safe_path("maps/comaps/snapshots/" + identity)

    def _raw_plan(self, plan, profile):
        root = self.storage.safe_path("maps/comaps/plans/" + plan["id"])
        raw = _read_bounded(self.storage.safe_path(str((root / "countries.txt").relative_to(self.storage.root))), META_LIMIT)
        signature = _read_bounded(self.storage.safe_path(str((root / "countries.txt.sig").relative_to(self.storage.root))), 64)
        if len(raw) > META_LIMIT or len(signature) != 64 or hashlib.sha256(raw).hexdigest() != plan.get("manifest_sha256"):
            raise OfflineError("Gespeicherte Manifestdaten wurden verändert.", "invalid_manifest")
        if plan.get("series") != profile["map_series"] or plan.get("version", 0) < profile["base_map_version"]:
            raise OfflineError("Der Kartenplan gehört nicht zur freigegebenen App-Serie.", "incompatible_maps")
        self.storage.validate()
        if not self.verifier(raw, signature, PUBLIC_KEY_HEX, self.storage.safe_path("staging/comaps-signature")):
            raise OfflineError("Die Manifest-Signatur wurde zurückgewiesen.", "invalid_signature")
        files = parse_manifest(raw, profile["map_series"], plan["version"])
        if (plan.get("file_count") != len(files) or plan.get("total_bytes") != sum(f["size_bytes"] for f in files)
                or plan["id"] != self._identity(plan["series"], plan["version"], raw)):
            raise OfflineError("Kartenplan und signiertes Manifest widersprechen sich.", "invalid_manifest")
        return raw, signature, files

    @staticmethod
    def _identity(series, version, raw):
        return f"{series}-{version}-{hashlib.sha256(raw).hexdigest()[:12]}"

    @staticmethod
    def _summary(plan):
        if not plan:
            return None
        return {key: plan.get(key) for key in ("id", "series", "version", "file_count", "total_bytes", "manifest_sha256", "created_at")}

    def plan(self):
        with self.storage.lock():
            profile = self._profile()
            try:
                catalog = json.loads(self.http.read_small(META_URL))
                entry = catalog["map-series"][profile["map_series"]]
                version = entry["latest"]
                if entry.get("status") != "active" or isinstance(version, bool) or not isinstance(version, int) or not 100000 <= version <= 991231:
                    raise ValueError("unsupported series or version")
                if version < profile["base_map_version"]:
                    raise ValueError("older than application catalog")
            except (ValueError, TypeError, KeyError) as exc:
                raise OfflineError("Für die freigegebene CoMaps-Serie ist kein aktiver Kartenstand veröffentlicht. App-Profil manuell prüfen.", "world_series_unavailable") from exc
            state = self._state()
            old_plan = self._plan()
            if old_plan and old_plan.get("series") == profile["map_series"] and version < old_plan.get("version", 0):
                raise OfflineError("Der Anbieter meldet einen älteren Kartenstand; automatische Rückstufung wird abgelehnt.", "world_downgrade")
            raw = signature = None
            last_error = None
            for base in MAP_BASES:
                prefix = f"{base}/maps/{profile['map_series']}/{version}/"
                try:
                    raw = self.http.read_small(prefix + "countries.txt")
                    signature = self.http.read_small(prefix + "countries.txt.sig", 64)
                    self.storage.validate()
                    if not self.verifier(raw, signature, PUBLIC_KEY_HEX, self.storage.safe_path("staging/comaps-signature")):
                        raise OfflineError("Die Manifest-Signatur wurde zurückgewiesen.", "invalid_signature")
                    break
                except (OfflineError, OSError, http.client.HTTPException) as exc:
                    last_error = exc
                    raw = signature = None
            if raw is None or signature is None:
                raise last_error or OfflineError("Kein signiertes Weltkartenmanifest verfügbar.", "download_failed")
            files = parse_manifest(raw, profile["map_series"], version)
            identity = self._identity(profile["map_series"], version, raw)
            root = self.storage.safe_path("maps/comaps/plans/" + identity)
            self.storage.ensure_space(len(raw) + len(signature) + CHUNK)
            _atomic_bytes(self.storage, root / "countries.txt", raw)
            _atomic_bytes(self.storage, root / "countries.txt.sig", signature)
            plan = {"schema_version": 1, "provider": "comaps", "id": identity, "series": profile["map_series"],
                    "version": version, "file_count": len(files), "total_bytes": sum(f["size_bytes"] for f in files),
                    "manifest_sha256": hashlib.sha256(raw).hexdigest(), "signature_verified": True,
                    "public_key_hex": PUBLIC_KEY_HEX, "created_at": now(),
                    "manifest_path": str((root / "countries.txt").relative_to(self.storage.root)),
                    "signature_path": str((root / "countries.txt.sig").relative_to(self.storage.root)),
                    "manifest_url": prefix + "countries.txt", "meta_url": META_URL,
                    "files": files, "profile_identity": {key: profile[key] for key in IDENTITY_FIELDS}}
            self.storage.atomic_json(self.storage.safe_path("state/world-plan.json"), plan)
            compatible, reason = self._compatibility(profile)
            return {"ok": True, **plan, "compatible": compatible, "compatibility_reason": reason,
                    "active_id": state.get("active")}

    def _hash_file(self, path, item, expected_sha256=None):
        path = self.storage.safe_path(str(path.relative_to(self.storage.root)))
        if not path.is_file() or path.stat().st_size != item["size_bytes"]:
            raise OfflineError(f"Kartenregion fehlt oder hat eine falsche Größe: {item['id']}", "world_file_missing")
        sha1, sha256 = hashlib.sha1(), hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(4 * CHUNK), b""):
                self.storage.validate()
                sha1.update(chunk)
                sha256.update(chunk)
        calculated = sha256.hexdigest()
        if base64.b64encode(sha1.digest()).decode("ascii") != item["sha1_base64"] or (expected_sha256 is not None and calculated != expected_sha256):
            raise OfflineError(f"Integritätsprüfung der Kartenregion fehlgeschlagen: {item['id']}", "checksum_mismatch")
        return calculated

    def _download(self, plan, item, folder):
        final = self.storage.safe_path(str((folder / item["filename"]).relative_to(self.storage.root)))
        if final.exists():
            return self._hash_file(final, item)
        partial = self.storage.safe_path(str((folder / (item["filename"] + ".part")).relative_to(self.storage.root)))
        offset = partial.stat().st_size if partial.exists() else 0
        size = item["size_bytes"]
        if offset > size:
            raise OfflineError("Ein vorhandener Teildownload überschreitet die veröffentlichte Kartengröße.", "invalid_partial")
        if offset == size:
            try:
                digest = self._hash_file(partial, item)
            except OfflineError as exc:
                if exc.code != "checksum_mismatch":
                    raise
                self._quarantine(partial)
            else:
                os.replace(partial, final)
                _fsync_dir(folder)
                return digest
        last_error = None
        for base in MAP_BASES:
            # Only a published map name from a verified manifest reaches the URL.
            url = f"{base}/maps/{plan['series']}/{plan['version']}/" + urllib.parse.quote(item["filename"], safe="")
            offset = partial.stat().st_size if partial.exists() else 0
            try:
                with self.http.open(url, headers={"Range": f"bytes={offset}-"} if offset else {}) as response:
                    status = getattr(response, "status", 200)
                    resumed = offset > 0 and status == 206
                    if status not in (200, 206) or (status == 206 and not resumed):
                        raise OfflineError("Unerwarteter HTTP-Status beim Weltkartendownload.", "download_failed")
                    if resumed:
                        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                        if not match or tuple(map(int, match.groups())) != (offset, size - 1, size):
                            raise OfflineError("Ungültiger Fortsetzungsbereich beim Weltkartendownload.", "invalid_partial")
                    else:
                        offset = 0
                    length = response.headers.get("Content-Length")
                    if length is not None and int(length) != size - offset:
                        raise OfflineError("HTTP-Größe stimmt nicht mit dem signierten Kartenmanifest überein.", "size_mismatch")
                    self.storage.ensure_space(size - offset)
                    flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | (os.O_APPEND if resumed else os.O_TRUNC)
                    fd = os.open(partial, flags, 0o600)
                    count = offset
                    with os.fdopen(fd, "ab" if resumed else "wb") as handle:
                        while True:
                            self.storage.validate()
                            chunk = response.read(CHUNK)
                            if not chunk:
                                break
                            count += len(chunk)
                            if count > size:
                                raise OfflineError("Weltkartendownload überschreitet die veröffentlichte Größe.", "size_mismatch")
                            self.storage.ensure_space(len(chunk))
                            handle.write(chunk)
                        handle.flush()
                        os.fsync(handle.fileno())
                    if count != size:
                        raise OfflineError("Weltkartendownload wurde unterbrochen; die aktive Generation bleibt erhalten.", "incomplete_download")
                digest = self._hash_file(partial, item)
                self.storage.validate()
                os.replace(partial, final)
                _fsync_dir(folder)
                return digest
            except (OfflineError, OSError, ValueError, http.client.HTTPException) as exc:
                self.storage.validate()
                last_error = exc
                if getattr(exc, "code", "") in ("checksum_mismatch", "invalid_partial", "size_mismatch"):
                    # Preserve evidence but prevent endless resumption of corrupt bytes.
                    if partial.exists():
                        self._quarantine(partial)
                    raise
        raise last_error or OfflineError("Kartenregion konnte nicht geladen werden.", "download_failed")

    def _quarantine(self, partial):
        self.storage.validate()
        folder = self.storage.safe_path("staging/comaps-rejected")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        destination = folder / (uuid.uuid4().hex + ".rejected")
        os.replace(partial, destination)
        _fsync_dir(folder)
        _fsync_dir(partial.parent)

    def _snapshot_metadata(self, identity):
        root = self._snapshot(identity)
        receipt = read_json(self.storage.safe_path(str((root / "verification.json").relative_to(self.storage.root))), None)
        if (not isinstance(receipt, dict) or receipt.get("schema_version") != 1 or receipt.get("id") != identity
                or not isinstance(receipt.get("files"), list) or len(receipt["files"]) > MAX_FILES
                or not isinstance(receipt.get("file_count"), int) or receipt["file_count"] != len(receipt["files"])
                or not SERIES_RE.fullmatch(str(receipt.get("series", "")))
                or any(isinstance(receipt.get(key), bool) or not isinstance(receipt.get(key), int)
                       or receipt[key] <= 0 for key in ("version", "file_count", "total_bytes"))):
            raise OfflineError("Der Beleg der Weltkartengeneration fehlt oder ist beschädigt.", "state_corrupt")
        raw = _read_bounded(self.storage.safe_path(str((root / "countries.txt").relative_to(self.storage.root))), META_LIMIT)
        signature = _read_bounded(self.storage.safe_path(str((root / "countries.txt.sig").relative_to(self.storage.root))), 64)
        if (len(signature) != 64 or hashlib.sha256(raw).hexdigest() != receipt.get("manifest_sha256")
                or hashlib.sha256(signature).hexdigest() != receipt.get("signature_sha256")
                or identity != self._identity(receipt["series"], receipt["version"], raw)
                or receipt.get("signature_verified") is not True):
            raise OfflineError("Manifest oder Signatur widersprechen dem geprüften Weltkartenbeleg.", "invalid_manifest")
        files = parse_manifest(raw, receipt["series"], receipt["version"])
        known = {item.get("id"): item for item in receipt["files"] if isinstance(item, dict)}
        if (len(known) != len(files) or len(known) != len(receipt["files"])
                or receipt["total_bytes"] != sum(item["size_bytes"] for item in files)):
            raise OfflineError("Der Weltkartenbeleg enthält nicht genau alle veröffentlichten Regionen.", "state_corrupt")
        for item in files:
            expected = known.get(item["id"], {})
            if (any(expected.get(key) != item[key] for key in item)
                    or not SHA256_RE.fullmatch(str(expected.get("sha256", "")))):
                raise OfflineError("Ungültiger Integritätsbeleg für eine Kartenregion.", "state_corrupt")
        return receipt, raw, signature, files

    def _read_receipt(self, identity):
        return self._snapshot_metadata(identity)[0]

    def _verify_snapshot(self, identity, profile):
        root = self._snapshot(identity)
        receipt, raw, signature, files = self._snapshot_metadata(identity)
        if receipt.get("series") != profile["map_series"] or receipt.get("version", 0) < profile["base_map_version"]:
            raise OfflineError("Diese Weltkartengeneration ist nicht mit der freigegebenen App-Serie kompatibel.", "incompatible_maps")
        if hashlib.sha256(raw).hexdigest() != receipt.get("manifest_sha256") or identity != self._identity(receipt["series"], receipt["version"], raw):
            raise OfflineError("Manifestbeleg der Weltkartengeneration passt nicht.", "invalid_manifest")
        if not self.verifier(raw, signature, PUBLIC_KEY_HEX, self.storage.safe_path("staging/comaps-signature")):
            raise OfflineError("Die Manifest-Signatur wurde zurückgewiesen.", "invalid_signature")
        known = {item["id"]: item for item in receipt["files"]}
        for item in files:
            expected = known[item["id"]]
            self._hash_file(root / item["filename"], item, expected["sha256"])
        return receipt

    def update(self):
        with self.storage.lock():
            profile = self._profile()
            compatible, reason = self._compatibility(profile)
            plan = self._plan()
            if plan is None:
                raise OfflineError("Zuerst den vollständigen Weltkartenplan laden und dessen Umfang prüfen.", "world_plan_required")
            raw, signature, files = self._raw_plan(plan, profile)
            state = self._state()
            if state.get("active") and state["active"] != plan["id"]:
                active = self._read_receipt(state["active"])
                if active["series"] == plan["series"] and plan["version"] < active["version"]:
                    raise OfflineError("Ein älterer Plan wird nicht automatisch aktiviert; dafür Rückkehr verwenden.", "world_downgrade")
            candidate = copy.deepcopy(state)
            try:
                final = self._snapshot(plan["id"])
                if final.exists():
                    try:
                        self._verify_snapshot(plan["id"], profile)
                    except OfflineError as exc:
                        if exc.code in ("checksum_mismatch", "world_file_missing", "invalid_manifest", "invalid_signature", "state_corrupt"):
                            state.setdefault("invalid_snapshots", {})[plan["id"]] = str(exc)
                        raise
                else:
                    stage = self.storage.safe_path("staging/comaps/" + plan["id"])
                    folder = stage
                    remaining = 0
                    for item in files:
                        full = self.storage.safe_path(str((folder / item["filename"]).relative_to(self.storage.root)))
                        partial = self.storage.safe_path(str((folder / (item["filename"] + ".part")).relative_to(self.storage.root)))
                        existing = full if full.is_file() else partial
                        present = existing.stat().st_size if existing.is_file() else 0
                        remaining += max(0, item["size_bytes"] - min(present, item["size_bytes"]))
                    self.storage.ensure_space(remaining + len(raw) + 2 * CHUNK)
                    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                    # Recover a crash between making a finished candidate
                    # read-only and renaming it into the snapshot directory.
                    folder.chmod(0o700)
                    verified = []
                    for item in files:
                        digest = self._download(plan, item, folder)
                        verified.append({**item, "sha256": digest})
                        self.storage.atomic_json(self.storage.safe_path("state/world-progress.json"), {
                            "schema_version": 1, "id": plan["id"], "version": plan["version"], "series": plan["series"],
                            "downloaded_count": len(verified), "downloaded_bytes": sum(x["size_bytes"] for x in verified),
                            "file_count": len(files), "total_bytes": plan["total_bytes"], "updated_at": now(),
                            "last_file": item["id"]})
                    _atomic_bytes(self.storage, stage / "countries.txt", raw)
                    _atomic_bytes(self.storage, stage / "countries.txt.sig", signature)
                    receipt = {"schema_version": 1, **self._summary(plan), "verified_at": now(), "files": verified,
                               "publisher_integrity": "Ed25519 manifest signature + published SHA-1 per file",
                               "local_integrity": "SHA-256 per downloaded file", "signature_verified": True,
                               "signature_sha256": hashlib.sha256(signature).hexdigest(),
                               "public_key_hex": PUBLIC_KEY_HEX, "profile_identity": plan["profile_identity"],
                               "reader_test_required": True}
                    self.storage.atomic_json(stage / "verification.json", receipt)
                    self.storage.validate()
                    final.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    # The application receives read-only access via Flatpak. These
                    # modes additionally prevent accidental normal file writes.
                    for item in files:
                        (folder / item["filename"]).chmod(0o400)
                    for name in ("countries.txt", "countries.txt.sig", "verification.json"):
                        (stage / name).chmod(0o400)
                    _fsync_dir(stage)
                    os.replace(stage, final)
                    final.chmod(0o500)
                    _fsync_dir(final.parent)
                changed = candidate.get("active") != plan["id"]
                if changed:
                    candidate["previous"] = candidate.get("active")
                candidate["active"] = plan["id"]
                candidate.setdefault("invalid_snapshots", {}).pop(plan["id"], None)
                candidate["last_success"] = now()
                candidate["last_error"] = None
                self.storage.atomic_json(self.storage.safe_path("state/world.json"), candidate)
                return {"ok": True, "status": "updated" if changed else "current", **self._summary(plan),
                        "active_path": str(final.relative_to(self.storage.root)), "ready": compatible,
                        "compatible": compatible, "compatibility_reason": reason}
            except (OfflineError, OSError, ValueError, http.client.HTTPException, subprocess.SubprocessError) as exc:
                self.storage.validate()
                state["last_error"] = str(exc)
                state["last_attempt"] = now()
                self.storage.atomic_json(self.storage.safe_path("state/world.json"), state)
                return {"ok": False, "error": str(exc), "code": getattr(exc, "code", "world_update_failed"),
                        "active_id": state.get("active"), "ready": False}

    def rollback(self):
        with self.storage.lock():
            profile = self._profile()
            compatible, reason = self._compatibility(profile)
            state = self._state()
            previous = state.get("previous")
            if previous is None:
                raise OfflineError("Keine vorherige vollständige Weltkartengeneration vorhanden.", "no_previous_version")
            receipt = self._verify_snapshot(previous, profile)
            state["active"], state["previous"] = previous, state.get("active")
            state.setdefault("invalid_snapshots", {}).pop(previous, None)
            state["last_rollback"] = now()
            state["last_error"] = None
            self.storage.atomic_json(self.storage.safe_path("state/world.json"), state)
            return {"ok": True, "version": receipt["version"], "series": receipt["series"],
                    "active_path": str(self._snapshot(previous).relative_to(self.storage.root)), "ready": compatible,
                    "compatible": compatible, "compatibility_reason": reason}

    def status(self):
        self.storage.validate()
        state, plan = self._state(), self._plan()
        compatible, reason = self._compatibility()
        progress = read_json(self.storage.safe_path("state/world-progress.json"), {})
        if not isinstance(progress, dict) or progress.get("id") != (plan or {}).get("id"):
            progress = {}
        receipt = self._read_receipt(state["active"]) if state.get("active") else None
        basis = receipt or plan or {}
        count = present_bytes = 0
        active_path = None
        if receipt:
            root = self._snapshot(state["active"])
            active_path = str(root.relative_to(self.storage.root))
            for item in receipt["files"]:
                if not isinstance(item, dict) or not isinstance(item.get("filename"), str) or not isinstance(item.get("size_bytes"), int):
                    raise OfflineError("Ungültiger Weltkarten-Dateibeleg.", "state_corrupt")
                path = self.storage.safe_path(str((root / item["filename"]).relative_to(self.storage.root)))
                if path.is_file() and path.stat().st_size == item["size_bytes"]:
                    count += 1
                    present_bytes += item["size_bytes"]
            try:
                profile = self._profile()
                if receipt.get("series") != profile["map_series"] or receipt["version"] < profile["base_map_version"]:
                    compatible, reason = False, "Aktives Archiv gehört zu einer anderen App-Serie."
            except OfflineError as exc:
                compatible, reason = False, str(exc)
        total, file_count = basis.get("total_bytes", 0), basis.get("file_count", 0)
        return {"ok": True, "provider": "comaps", "series": basis.get("series"), "version": (receipt or {}).get("version"),
                "active_path": active_path,
                "previous_path": str(self._snapshot(state["previous"]).relative_to(self.storage.root)) if state.get("previous") else None,
                "compatible": compatible, "compatibility_reason": reason, "file_count": file_count, "count": count,
                "missing_count": file_count - count, "total_bytes": total, "present_bytes": present_bytes,
                "missing_bytes": total - present_bytes, "downloaded_count": progress.get("downloaded_count", 0),
                "downloaded_bytes": progress.get("downloaded_bytes", 0), "plan": self._summary(plan),
                "last_success": state.get("last_success"), "last_error": state.get("last_error"),
                "verified_at": (receipt or {}).get("verified_at"), "reader_test_required": True,
                "ready": bool(receipt and count == file_count and file_count > 0 and compatible
                              and state.get("active") not in state.get("invalid_snapshots", {}))}
