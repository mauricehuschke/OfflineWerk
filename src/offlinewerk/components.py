"""Signed component transport and activation; writable content is never executable.

Canonical JSON envelopes and narrowly scoped Ed25519 roles authenticate updates.
Code activation is delegated to a fixed privileged helper that verifies again.
"""
from __future__ import annotations

import base64
import contextlib
import copy
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

from .errors import OfflineError
from .storage import fsync_directory, identifier

REPOSITORY = "mauricehuschke/OfflineWerk"
TRUST_PATH = Path("/etc/offlinewerk/components-trust.json")
HOST_STATE = Path("/var/lib/offlinewerk/component-updates/state.json")
HOST_STAGING = Path("/var/lib/offlinewerk/component-updates/staging")
WORKER_REPORTS = (
    ('components', 'offlinewerk-component-install.service', Path('/var/lib/offlinewerk/component-updates/transaction.json')),
    ('native', 'offlinewerk-native-maintenance.service', Path('/var/lib/offlinewerk/native-updates/status.json')),
)
INSTALL_HELPER = "/usr/lib/offlinewerk/offlinewerk-component-install"
MAX_METADATA = 2 * 1024**2
MAX_ARTIFACT = 2 * 1024**3 - 1
MAX_UNPACKED = 8 * 1024**3
CHUNK = 1024**2
CODE_TYPES = {"core", "application", "connector"}
PACKAGED_MIGRATIONS = {"none", "app-state-index-v1"}
CONTENT_SUFFIXES = {".json", ".txt", ".md", ".pdf", ".epub", ".zim", ".mbtiles", ".sqlite", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp3", ".ogg", ".opus", ".wav", ".flac", ".mp4", ".webm", ".m4a", ".glb", ".gltf", ".bin", ".vtt", ".srt"}
VERSION = re.compile(r"[0-9][0-9A-Za-z.+~:_-]{0,127}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def fail(message, code="invalid_component"):
    raise OfflineError(message, code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            fail("Duplicate JSON keys are not accepted.")
        result[key] = value
    return result


def decode(data):
    if len(data) > MAX_METADATA:
        fail("Update metadata exceeds the size limit.")
    try:
        return json.loads(data, object_pairs_hook=_pairs, parse_constant=lambda _: fail("Non-finite JSON value."))
    except (ValueError, UnicodeError) as exc:
        raise OfflineError("Update metadata is not valid JSON.", "invalid_component") from exc


def read_regular(path, limit=MAX_METADATA):
    path = Path(path)
    if path != path.absolute().resolve():
        fail("Update input may not contain symbolic links.", "unsafe_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            fail("Invalid update input file.")
        data = handle.read(limit + 1)
    if len(data) > limit:
        fail("Update input exceeds the size limit.")
    return data


def digest_file(path, validate=lambda: None):
    digest = hashlib.sha256()
    size = 0
    path = Path(path)
    if path != path.absolute().resolve():
        fail("Symbolic update paths are not accepted.", "unsafe_path")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            fail("The artifact must be a regular file.")
        while data := source.read(CHUNK):
            validate()
            size += len(data)
            if size > MAX_ARTIFACT:
                fail("The artifact exceeds the supported size.")
            digest.update(data)
    return digest.hexdigest(), size


def _integer(value, minimum=0, maximum=2**53-1):
    return type(value) is int and minimum <= value <= maximum


def _version(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        fail("Invalid component version.")
    return value


def _range(value, actual):
    return isinstance(value, list) and len(value) == 2 and all(_integer(v) for v in value) and value[0] <= actual <= value[1]


def architecture():
    value = platform.machine().lower()
    return {"x86_64": "amd64", "aarch64": "arm64"}.get(value, value)


def _secure_location(path, owner=0, exists=True):
    path = Path(path).absolute()
    if path != path.resolve():
        fail("Trust or host state contains a symbolic link.", "unsafe_trust")
    current = path if exists else path.parent
    while current != current.parent:
        if not current.exists():
            current = current.parent
            continue
        info = current.stat()
        # A protected child beneath sticky /tmp is useful for isolated tests;
        # production paths live under /etc and /var/lib.
        sticky_ancestor = current != path and stat.S_ISDIR(info.st_mode) and info.st_mode & stat.S_ISVTX
        if info.st_uid not in ({owner} if current == path else {0, owner}) or info.st_mode & 0o022 and not sticky_ancestor:
            fail("Trust and code update state must be administrator-owned and not writable by users.", "unsafe_trust")
        current = current.parent


def load_trust(path=TRUST_PATH, *, owner=0):
    path = Path(path).absolute()
    if not path.exists():
        fail("No administrator-enrolled component signing keys are configured.", "trust_unconfigured")
    _secure_location(path, owner)
    trust = decode(read_regular(path))
    if not isinstance(trust, dict) or trust.get("schema_version") != 1 or trust.get("repository") != REPOSITORY or not isinstance(trust.get("keys"), list):
        fail("Unsupported component trust configuration.", "unsafe_trust")
    if not trust["keys"]:
        fail("No administrator-enrolled component signing keys are configured.", "trust_unconfigured")
    return trust


def verify_envelope(envelope, trust, *, now=None):
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
    except ImportError as exc:
        raise OfflineError("Install the Debian python3-cryptography package.", "tool_missing") from exc
    if not isinstance(envelope, dict) or set(envelope) != {"signed", "signatures"}:
        fail("Expected a signed component catalog.")
    signed, signatures = envelope["signed"], envelope["signatures"]
    if not isinstance(signed, dict) or not isinstance(signatures, list) or not 1 <= len(signatures) <= 64:
        fail("Malformed signed catalog.")
    if set(signed) - {"schema_version", "repository", "channel", "sequence", "issued_at", "expires_at", "components", "revoked"}:
        fail("Unknown catalog fields require a newer supported schema.")
    if type(signed.get("schema_version")) is not int or signed.get("schema_version") != 1 or signed.get("repository") != REPOSITORY:
        fail("The catalog does not belong to this project.")
    identifier(signed.get("channel"))
    if not _integer(signed.get("sequence"), 1):
        fail("Catalog sequence must be a positive integer.")
    current = int(time.time() if now is None else now)
    issued, expires = signed.get("issued_at"), signed.get("expires_at")
    if not _integer(issued) or not _integer(expires) or not issued < expires or expires - issued > 366 * 86400:
        fail("Invalid catalog validity interval.")
    if issued > current + 300:
        fail("The clock is earlier than the signed catalog; correct it before updating.", "clock_invalid")
    if current >= expires:
        fail("The update catalog has expired; installed offline content remains available.", "catalog_expired")
    components, revoked = signed.get("components"), signed.get("revoked", [])
    if not isinstance(components, list) or len(components) > 256 or not isinstance(revoked, list) or len(revoked) > 1024 or not components and not revoked:
        fail("Invalid component or revocation list.")
    keys = {}
    revoked_keys = trust.get("revoked_key_ids", [])
    if not isinstance(revoked_keys, list):
        fail("Invalid key revocation list.", "unsafe_trust")
    for key in trust["keys"]:
        if not isinstance(key, dict) or not isinstance(key.get("roles"), list) or not all(isinstance(role, str) for role in key["roles"]) or not set(key["roles"]) <= {"content", "code"}:
            fail("Invalid signing-key role.", "unsafe_trust")
        try:
            raw = base64.b64decode(key["public_key"], validate=True)
            expected = hashlib.sha256(raw).hexdigest()
            if len(raw) != 32 or key["id"] != expected or expected in keys:
                raise ValueError("key identity")
            if not isinstance(key.get("components"), list) or not key["components"]:
                raise ValueError("key scope")
            keys[expected] = (key, Ed25519PublicKey.from_public_bytes(raw))
        except (KeyError, ValueError, TypeError) as exc:
            raise OfflineError("Invalid enrolled Ed25519 key.", "unsafe_trust") from exc
    valid = []
    payload = canonical(signed)
    for signature in signatures:
        if not isinstance(signature, dict):
            fail("Invalid signature entry.")
        key_id = signature.get("key_id")
        if not isinstance(key_id, str) or key_id not in keys or key_id in revoked_keys:
            continue
        key, public = keys[key_id]
        try:
            public.verify(base64.b64decode(signature["signature"], validate=True), payload)
            valid.append(key)
        except (KeyError, ValueError, TypeError, InvalidSignature):
            continue
    if not valid:
        fail("No valid signature from an enrolled, non-revoked key.", "invalid_signature")
    ids, files = set(), set()
    for item in [*components, *revoked]:
        if not isinstance(item, dict):
            fail("Invalid component identity.")
        identifier(item.get("id"))
        _version(item.get("version"))
        kind = item.get("type")
        if not isinstance(kind, str) or kind not in CODE_TYPES | {"content"}:
            fail("Unknown component type.")
        role = "code" if kind in CODE_TYPES else "content"
        if not any(role in key["roles"] and ("*" in key["components"] or item["id"] in key["components"]) for key in valid):
            fail("The signing role cannot authorize this component.", "signer_role")
    for item in components:
        if item["id"] in ids:
            fail("Duplicate component identity.")
        ids.add(item["id"])
        identifier(item.get("app_id"))
        if not isinstance(item.get("architectures"), list) or not item["architectures"] or not all(isinstance(arch, str) for arch in item["architectures"]) or not set(item["architectures"]) <= {"amd64", "arm64", "all"}:
            fail("Unsupported architecture declaration.")
        artifact = item.get("artifact")
        if not isinstance(artifact, dict) or not isinstance(artifact.get("file"), str) or Path(artifact["file"]).name != artifact["file"] or artifact["file"] in {".", "..", "catalog.json"} or "\\" in artifact["file"] or artifact["file"] in files:
            fail("Invalid or duplicated artifact filename.")
        files.add(artifact["file"])
        if not isinstance(artifact.get("sha256"), str) or not DIGEST.fullmatch(artifact["sha256"]) or not _integer(artifact.get("bytes"), 1, MAX_ARTIFACT):
            fail("An exact bounded artifact hash and length are required.")
        if not isinstance(item.get('migration', 'none'), str) or item.get("migration", "none") not in PACKAGED_MIGRATIONS:
            fail("No supported packaged schema migration matches this component.", "migration_unsupported")
        if item.get("migration", "none") != "none" and item["type"] not in CODE_TYPES:
            fail("Content cannot request executable database migrations.", "migration_unsupported")
        source = item.get("source")
        if not isinstance(source, dict) or not all(isinstance(source.get(k), str) and 0 < len(source[k]) <= 2048 for k in ("license", "url", "revision")):
            fail("The exact source revision and license must be declared.")
        if any(r["id"] == item["id"] and r["version"] == item["version"] for r in revoked):
            fail("The catalog attempts to install a withdrawn version.", "component_revoked")
        if item["type"] in CODE_TYPES:
            expected = "offlinewerk" if item["type"] == "core" else "offlinewerk-" + ("app-" if item["type"] == "application" else "connector-") + item["id"]
            if item.get("package") != expected or not artifact["file"].endswith(".deb"):
                fail("Executable components must use their assigned Debian package identity.")
        elif not artifact["file"].endswith(".zip"):
            fail("Content components use bounded ZIP payloads.")
    return signed


def _empty_state():
    return {"schema_version": 1, "catalogs": {}, "installed": {}, "revoked": []}


def _state(path):
    path = Path(path)
    if not path.exists():
        return _empty_state()
    value = decode(read_regular(path))
    if not isinstance(value, dict) or value.get("schema_version") != 1 or not all(isinstance(value.get(k), dict) for k in ("catalogs", "installed")) or not isinstance(value.get("revoked"), list):
        fail("Update state is damaged; no activation was attempted.", "state_corrupt")
    return value


def _sequence_check(signed, state):
    previous = state["catalogs"].get(signed["channel"])
    fingerprint = hashlib.sha256(canonical(signed)).hexdigest()
    if previous and (signed["sequence"] < previous["sequence"] or signed["sequence"] == previous["sequence"] and fingerprint != previous["sha256"]):
        fail("An older or conflicting catalog was rejected.", "catalog_replay")
    return fingerprint


def _accept_sequence(signed, state):
    fingerprint = _sequence_check(signed, state)
    state["catalogs"][signed["channel"]] = {"sequence": signed["sequence"], "sha256": fingerprint, "issued_at": signed["issued_at"]}
    for item in signed.get("revoked", []):
        if item not in state["revoked"]:
            state["revoked"].append(item)
    return state


def version_compare(a, operator, b):
    _version(a)
    _version(b)
    result = subprocess.run(["/usr/bin/dpkg", "--compare-versions", a, operator, b], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    return result.returncode == 0


def installed_components(local=None, host=None):
    """Use actual configured Debian packages, not historical install receipts.

    A source checkout is deliberately not an installed dependency. Receipts
    retain rollback/replay authority even when the corresponding package has
    since been removed by the administrator.
    """
    from .runtime_components import installed_versions
    result = {key: dict(value) for key, value in (local or {}).get('installed', {}).items()
              if value.get('type') == 'content'}
    for key, value in installed_versions().items():
        if not value.get('package_installed'):
            continue
        if key in result:
            fail('Content and executable component IDs must be distinct.', 'component_identity')
        receipt = (host or {}).get('installed', {}).get(key, {})
        current = dict(value)
        if receipt.get('version') == value['version'] and receipt.get('package') == value['package']:
            current = {**receipt, **current}
        result[key] = current
    return result


def historical_floor(item, *states):
    for state in states:
        previous = state.get('installed', {}).get(item['id'])
        if previous:
            if previous.get('type') != item['type']:
                fail('A component ID cannot change between content and executable types.', 'component_identity')
            if version_compare(item['version'], 'lt', previous['version']):
                fail('Automatic component downgrade is prohibited.', 'unsafe_rollback')
            if (item['version'] == previous['version'] and previous.get('artifact_sha256')
                    and previous['artifact_sha256'] != item['artifact']['sha256']):
                fail('An immutable component version has different signed bytes.', 'version_conflict')


def compatible(item, installed, *, arch, core_api=1, layout=2, schema=1):
    if arch not in item["architectures"] and "all" not in item["architectures"]:
        fail("The component targets a different processor architecture.", "component_incompatible")
    if not _range(item.get("core_api"), core_api) or not _range(item.get("data_layout"), layout):
        fail("The component is incompatible with the installed core or data layout.", "component_incompatible")
    if item.get("base") != "debian-13":
        fail("The component requires a different operating-system baseline.", "component_incompatible")
    if item["type"] == "content" and (type(item.get("content_schema")) is not int or item.get("content_schema") != 1):
        fail("The content reader does not support this schema.", "content_incompatible")
    state_schema = item.get("state_schema")
    if not isinstance(state_schema, dict) or not _range(state_schema.get("read"), schema) or not _range(state_schema.get("write"), schema) or state_schema.get("after") != schema:
        fail("State schemas are incompatible; personal data will not be rewound.", "schema_incompatible")
    capabilities = item.get("requires_capabilities", [])
    if not isinstance(capabilities, list) or not all(isinstance(value, str) for value in capabilities) or not set(capabilities) <= {"sqlite-app-state-v1", "data-layout-v2", "ed25519-components-v1", "local-http-v1"}:
        fail("A required component capability is unavailable.", "component_incompatible")
    previous = installed.get(item["id"])
    if previous and previous.get('type') != item['type']:
        fail('A component ID cannot change between content and executable types.', 'component_identity')
    if previous and version_compare(item["version"], "lt", previous["version"]):
        fail("Automatic component downgrade is prohibited.", "unsafe_rollback")
    dependencies = item.get("dependencies", [])
    if not isinstance(dependencies, list) or len(dependencies) > 128:
        fail("Invalid dependency list.")
    for dep in dependencies:
        if not isinstance(dep, dict):
            fail("Invalid dependency.")
        identifier(dep.get("id"))
        if dep["id"] not in installed or not version_compare(installed[dep["id"]]["version"], "ge", dep.get("minimum")):
            fail("A required component version is missing.", "dependency_missing")
        if dep.get("maximum") and not version_compare(installed[dep["id"]]["version"], "le", dep["maximum"]):
            fail("A required component is too new for this release.", "dependency_incompatible")


def _validate_payload(path, item, validate=lambda: None):
    digest, size = digest_file(path, validate)
    if digest != item["artifact"]["sha256"] or size != item["artifact"]["bytes"]:
        fail("Artifact hash or byte length does not match signed metadata.", "artifact_integrity")


def _archive_members(path):
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        if not members or len(members) > 100000:
            fail("Content archive has an unsupported entry count.")
        names, total, receipt_bytes = set(), 0, 0
        for member in members:
            name = member.filename
            rel = PurePosixPath(name)
            mode = (member.external_attr >> 16) & 0o170000
            if not name or "\\" in name or "\x00" in name or rel.is_absolute() or ".." in rel.parts or name in names or mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                fail("Unsafe content archive member.", "unsafe_archive")
            names.add(name)
            receipt_bytes += len(name.encode("utf-8")) + 160
            if receipt_bytes > MAX_METADATA - 32768:
                fail("Content file inventory exceeds the receipt limit.")
            if not member.is_dir() and rel.suffix.lower() not in CONTENT_SUFFIXES:
                fail("Content archives cannot install executable or unsupported files.", "content_executable")
            if member.flag_bits & 1:
                fail("Encrypted ZIP members are not supported.")
            total += member.file_size
            if total > MAX_UNPACKED:
                fail("Expanded content exceeds its limit.")
        return members, total


def _database_schema(storage, app_id):
    path = storage.safe_path(f"apps/{app_id}/state/state.sqlite")
    if not path.exists():
        return 1
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        # App databases use PRAGMA user_version as their format discriminator.
        version = db.execute("PRAGMA user_version").fetchone()[0]
        return version or 1


def _selected_components(signed, selected=None):
    """Select authenticated records without rewriting their signed envelope."""
    if selected is None:
        return signed['components']
    if (not isinstance(selected, list) or len(selected) > 256
            or any(not isinstance(value, str) for value in selected)
            or len(set(selected)) != len(selected)
            or not set(selected) <= {item['id'] for item in signed['components']}):
        fail('The component selection does not match the signed catalog.', 'invalid_selection')
    return [item for item in signed['components'] if item['id'] in selected]


def process_started_at():
    """Linux process birth time, including code imported lazily after an update."""
    try:
        boot = time.time() - time.clock_gettime(time.CLOCK_BOOTTIME)
        ticks = int(Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
        return boot + ticks / os.sysconf('SC_CLK_TCK')
    except (OSError, ValueError, IndexError, StopIteration, AttributeError):
        return None


def restart_needed(record):
    started = process_started_at()
    installed = record.get('installed_at')
    if not record.get('restart_required'):
        return False
    # Legacy receipts can use the protected, matching installed manifest's
    # inode change time. A writable HDD acknowledgment is never authority.
    if installed is None:
        try:
            identifier(record.get('id'))
            manifest = Path('/usr/share/offlinewerk/components') / (record['id'] + '.json')
            _secure_location(manifest)
            value = decode(read_regular(manifest))
            if all(value.get(key) == record.get(key) for key in ('id', 'package', 'version')):
                installed = manifest.stat().st_ctime
        except (OfflineError, OSError):
            pass
    return not (started is not None and type(installed) in (int, float) and installed < started)


def protected_update_jobs(*, runner=None):
    """Observe fixed system workers even after the desktop process was lost.

    A writable drive cannot clear these receipts. An unfinished receipt with an
    inactive unit means recovery, while an unobservable worker remains blocked.
    No process ID or command is accepted from a receipt or browser request.
    """
    runner = runner or subprocess.run
    jobs = []
    systemd = Path('/run/systemd/system').is_dir()
    for kind, unit, path in WORKER_REPORTS:
        record, invalid = None, False
        try:
            if path.exists() or path.is_symlink():
                _secure_location(path)
                record = decode(read_regular(path))
                if not isinstance(record, dict) or record.get('schema_version') != 1:
                    invalid = True
                    record = None
                elif kind == 'components' and record.get('stage') not in ('installing', 'interrupted', 'completed'):
                    invalid, record = True, None
                elif kind == 'native' and (record.get('state') not in ('running', 'failed', 'checked', 'completed')
                                           or record.get('action') not in ('check', 'apply-system', 'apply-maps')):
                    invalid, record = True, None
        except (OfflineError, OSError, ValueError):
            invalid = True
        activity = 'inactive'
        if systemd or record is not None or invalid:
            try:
                result = runner(['/usr/bin/systemctl', '--system', 'show', '--property=ActiveState', '--value', unit],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5, check=False)
                raw = result.stdout.strip()
                activity = ('running' if raw in {'active', 'activating', 'reloading', 'deactivating'}
                            else 'inactive' if result.returncode == 0 and raw in {'inactive', 'failed'} else 'unknown')
            except (OSError, subprocess.SubprocessError):
                activity = 'unknown'
        if activity == 'running':
            state = 'running'
        elif invalid:
            state = 'unavailable'
        elif record is not None and (record.get('stage') in ('installing', 'interrupted')
                                    or record.get('state') == 'running'
                                    or record.get('state') == 'failed' and record.get('action') in ('apply-system', 'apply-maps')):
            state = 'interrupted' if activity == 'inactive' else 'unknown'
        elif activity == 'unknown' and systemd:
            state = 'unknown'
        else:
            continue
        jobs.append({'kind': kind, 'state': state,
                     'action': (record or {}).get('action') if (record or {}).get('action') in ('check', 'apply-system', 'apply-maps') else None})
    return {'blocked': bool(jobs), 'running': any(job['state'] in {'running', 'unknown', 'unavailable'} for job in jobs),
            'recovery': [job['kind'] for job in jobs if job['state'] == 'interrupted'], 'jobs': jobs}


class ComponentUpdater:
    def __init__(self, storage, trust_store=TRUST_PATH, host_state=HOST_STATE, *, now=None, arch=None, trust_owner=0, runner=None,
                 instruction_trust='/etc/offlinewerk/instruction-trust.json'):
        self.storage = storage
        self.trust_store = Path(trust_store).absolute()
        self.host_state = Path(host_state).absolute()
        self.now = now
        self.arch = arch or architecture()
        self.trust_owner = trust_owner
        self.runner = runner or subprocess.run
        self.instruction_trust = Path(instruction_trust).absolute()

    def _local_state(self):
        self.storage.validate()
        return _state(self.storage.safe_path("system/updates/components.json"))

    def _host_state(self):
        if self.host_state.exists():
            _secure_location(self.host_state, self.trust_owner)
        return _state(self.host_state)

    def status(self):
        state = self._local_state()
        try:
            trust = load_trust(self.trust_store, owner=self.trust_owner)
            trust_status = "configured"
            key_count = len(trust["keys"])
        except OfflineError as exc:
            trust_status, key_count = exc.code, 0
        host = self._host_state()
        installed = installed_components(state, host)
        revoked = [*state["revoked"], *host["revoked"]]
        for item in installed.values():
            item["withdrawn"] = any(r["id"] == item["id"] and r["version"] == item["version"] for r in revoked)
        journal = self.storage.safe_path("system/updates/transaction.json")
        pending = decode(read_regular(journal)) if journal.exists() else None
        return {"schema_version": 1, "repository": REPOSITORY, "trust": trust_status, "enrolled_keys": key_count, "installed": list(installed.values()), "pending": pending, "restart_required": any(restart_needed(v) for v in [*installed.values(), *host['installed'].values()])}

    def inspect_bundle(self, bundle_dir, *, selected=None):
        self.storage.validate()
        bundle = Path(bundle_dir).absolute()
        envelope = decode(read_regular(bundle / "catalog.json"))
        signed = verify_envelope(envelope, load_trust(self.trust_store, owner=self.trust_owner), now=self.now)
        local, host = self._local_state(), self._host_state()
        _sequence_check(signed, local)
        if any(item["type"] in CODE_TYPES for item in [*signed["components"], *signed.get("revoked", [])]):
            _sequence_check(signed, host)
        installed = installed_components(local, host)
        items = _selected_components(signed, selected)
        # Manifest order defines a supported dependency installation order.
        for item in items:
            historical_floor(item, local, host)
            compatible(item, installed, arch=self.arch, schema=_database_schema(self.storage, item["app_id"]))
            if any(r["id"] == item["id"] and r["version"] == item["version"] for r in [*local["revoked"], *host["revoked"]]):
                fail("This component version has been withdrawn.", "component_revoked")
            _validate_payload(bundle / item["artifact"]["file"], item, self.storage.validate)
            if item["type"] == "content":
                _archive_members(bundle / item["artifact"]["file"])
                self._validate_instruction_content(item, bundle / item["artifact"]["file"])
            installed[item["id"]] = item
        return {"ok": True, "channel": signed["channel"], "sequence": signed["sequence"], "components": items, "revoked": signed.get("revoked", []), "code_authorization_required": any(i["type"] in CODE_TYPES for i in items), "catalog_sha256": hashlib.sha256(canonical(signed)).hexdigest()}

    def plan_catalog(self, envelope, *, content_only=False):
        """Determine needed versions using real packages and active content.

        Cumulative channels retain older immutable artifacts; current/newer
        components are not reinstalled. Dependencies are evaluated in signed
        order against the current plus selected versions.
        """
        self.storage.validate()
        signed = verify_envelope(envelope, load_trust(self.trust_store, owner=self.trust_owner), now=self.now)
        local, host = self._local_state(), self._host_state()
        _sequence_check(signed, local)
        _sequence_check(signed, host)
        installed = installed_components(local, host)
        selected, skipped, blocked = [], [], []
        for item in signed['components']:
            current = installed.get(item['id'])
            if current and current.get('type') != item['type']:
                fail('A component ID cannot change its type.', 'component_identity')
            if current and version_compare(item['version'], 'le', current['version']):
                known = current.get('artifact_sha256')
                if item['version'] == current['version'] and known and known != item['artifact']['sha256']:
                    fail('The same component version has different signed bytes.', 'version_conflict')
                skipped.append({'id': item['id'], 'version': item['version'], 'reason': 'already-current-or-newer'})
                continue
            if content_only and item['type'] != 'content':
                continue
            try:
                historical_floor(item, local, host)
                compatible(item, installed, arch=self.arch, schema=_database_schema(self.storage, item['app_id']))
                if any(r['id'] == item['id'] and r['version'] == item['version'] for r in [*local['revoked'], *host['revoked']]):
                    fail('This component version has been withdrawn.', 'component_revoked')
            except OfflineError as exc:
                blocked.append({'id': item['id'], 'version': item['version'], 'reason': exc.code})
                continue
            selected.append(item)
            installed[item['id']] = item
        return {'ok': True, 'components': selected, 'skipped': skipped, 'blocked': blocked,
                'channel': signed['channel'], 'sequence': signed['sequence'],
                'catalog_sha256': hashlib.sha256(canonical(signed)).hexdigest(),
                'download_bytes': sum(item['artifact']['bytes'] for item in selected)}

    def _backup_one(self, source_relative, destination_relative):
        source = self.storage.safe_path(source_relative)
        if not source.exists():
            return None
        destination = self.storage.safe_path(destination_relative)
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if destination.exists():
            with sqlite3.connect(destination.as_uri() + "?mode=ro", uri=True) as db:
                if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    fail("An earlier recovery backup is incomplete.", "backup_failed")
            with destination.open("rb") as handle:
                return {"path": str(destination.relative_to(self.storage.root)), "sha256": hashlib.file_digest(handle, "sha256").hexdigest()}
        self.storage.ensure_space(source.stat().st_size)
        partial = self.storage.safe_path(str(destination.relative_to(self.storage.root)) + ".partial")
        if partial.exists():
            partial.unlink()
        with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as original, sqlite3.connect(partial) as backup:
            deadline = time.monotonic() + 60
            def progress(status, remaining, total):
                self.storage.validate()
                if time.monotonic() > deadline:
                    fail("The database backup exceeded its time budget.", "backup_failed")
            original.backup(backup, pages=128, progress=progress, sleep=0.01)
            if backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                fail("The pre-update database backup failed its integrity check.", "backup_failed")
        with partial.open("rb") as handle:
            os.fsync(handle.fileno())
        self.storage.validate()
        os.replace(partial, destination)
        fsync_directory(destination.parent)
        with destination.open("rb") as handle:
            return {"path": str(destination.relative_to(self.storage.root)), "sha256": hashlib.file_digest(handle, "sha256").hexdigest()}

    def _backup(self, app_id, transaction):
        records = []
        main = self._backup_one(f"apps/{app_id}/state/state.sqlite", f"recovery/components/{transaction}/{app_id}/state.sqlite")
        if main:
            records.append(main)
        instances = self.storage.safe_path(f"apps/{app_id}/instances")
        if instances.exists():
            children = list(instances.iterdir())
            if len(children) > 1024:
                fail("Too many connector instances for one bounded update.")
            for child in sorted(children):
                identifier(child.name)
                instance = self.storage.safe_path(f"apps/{app_id}/instances/{child.name}")
                if not instance.is_dir():
                    fail("Invalid connector instance directory.")
                record = self._backup_one(f"apps/{app_id}/instances/{child.name}/state.sqlite", f"recovery/components/{transaction}/{app_id}/instances/{child.name}.sqlite")
                if record:
                    records.append(record)
        return records

    def _write_journal(self, value):
        self.storage.atomic_json(self.storage.safe_path("system/updates/transaction.json"), value)

    def _stage_content(self, bundle, item, transaction):
        target = self.storage.safe_path(f"staging/components/{transaction}/artifacts/{item['artifact']['file']}")
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if target.exists():
            _validate_payload(target, item, self.storage.validate)
            return target
        self.storage.ensure_space(item['artifact']['bytes'])
        source = bundle / item['artifact']['file']
        if source != source.resolve():
            fail("Unsafe content source path.", "unsafe_path")
        partial = target.with_name(target.name + '.copying')
        self.storage.safe_path(str(partial.relative_to(self.storage.root)))
        with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as original, partial.open('wb') as output:
            if not stat.S_ISREG(os.fstat(original.fileno()).st_mode):
                fail("Content artifact must be a regular file.")
            size = 0
            while chunk := original.read(CHUNK):
                self.storage.validate()
                size += len(chunk)
                if size > item['artifact']['bytes']:
                    fail("Content artifact exceeds its signed size.", "artifact_integrity")
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        _validate_payload(partial, item, self.storage.validate)
        self.storage.validate()
        os.replace(partial, target)
        fsync_directory(target.parent)
        return target

    def _validate_instruction_content(self, item, payload):
        if item.get('app_id') == 'first-aid' or item.get('id', '').startswith('guide-'):
            from .optional import load_module
            load_module('instructions').validate_instruction_payload(item, payload, review_trust=self.instruction_trust, trust_owner=self.trust_owner,
                                         now=self.now, validate=self.storage.validate)

    def _activate_content(self, item, payload, transaction):
        self._validate_instruction_content(item, payload)
        base = f"apps/{item['app_id']}/packs/{item['id']}"
        generation = self.storage.safe_path(f"{base}/{item['version']}")
        active = self.storage.safe_path(f"{base}/active.json")
        staged = self.storage.safe_path(f"staging/components/{transaction}/{item['id']}")
        members, total = _archive_members(payload)
        evidence = {"id": item["id"], "app_id": item["app_id"], "type": "content", "version": item["version"], "artifact_sha256": item["artifact"]["sha256"], "path": str(generation.relative_to(self.storage.root)), "source": item["source"], "files": []}
        if generation.exists():
            saved = decode(read_regular(generation / "offlinewerk-receipt.json"))
            if saved.get("artifact_sha256") != item["artifact"]["sha256"]:
                fail("The same immutable content version has different bytes.", "version_conflict")
            evidence = saved
            for record in saved["files"]:
                path = generation / record["path"]
                digest, size = digest_file(path, self.storage.validate)
                if digest != record["sha256"] or size != record["bytes"]:
                    fail("An existing content generation was modified.", "artifact_integrity")
        else:
            self.storage.ensure_space(total)
            if staged.exists():
                shutil.rmtree(staged)
            staged.mkdir(mode=0o700, parents=True)
            with zipfile.ZipFile(payload) as archive:
                for member in members:
                    self.storage.validate()
                    dest = staged.joinpath(*PurePosixPath(member.filename).parts)
                    if member.filename == "offlinewerk-receipt.json":
                        fail("Content may not supply its own verification receipt.", "unsafe_archive")
                    if member.is_dir():
                        dest.mkdir(mode=0o700, parents=True, exist_ok=True)
                        continue
                    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    digest, size = hashlib.sha256(), 0
                    with archive.open(member) as source, dest.open("xb") as output:
                        while chunk := source.read(CHUNK):
                            self.storage.validate()
                            size += len(chunk)
                            if size > member.file_size:
                                fail("Expanded archive member exceeds its declared length.")
                            digest.update(chunk)
                            output.write(chunk)
                        output.flush()
                        os.fsync(output.fileno())
                    if size != member.file_size:
                        fail("Content archive was truncated.", "artifact_integrity")
                    evidence["files"].append({"path": member.filename, "sha256": digest.hexdigest(), "bytes": size})
            self.storage.atomic_json(staged / "offlinewerk-receipt.json", evidence)
            for path in staged.rglob("*"):
                if path.is_file():
                    path.chmod(0o444)
            generation.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.storage.validate()
            os.replace(staged, generation)
            fsync_directory(generation.parent)
        # Recovery can finish this small pointer switch without touching personal DBs.
        self.storage.atomic_json(active, {"schema_version": 1, **evidence})
        return evidence

    def _migrate(self, item):
        """Only fixed SSD-owned migrations, never SQL/code from a content pack."""
        migration = item.get('migration', 'none')
        if migration == 'none':
            return
        if migration != 'app-state-index-v1' or item['type'] not in CODE_TYPES:
            fail('The packaged migration is not supported.', 'migration_unsupported')
        path = self.storage.safe_path(f"apps/{item['app_id']}/state/state.sqlite")
        if not path.exists():
            return
        # The named migration adds an index used by per-kind records, preserving
        # schema1 readers and every existing payload/revision. Core validates
        # owner, rollback journal, schema and executable objects before writes.
        from .platform import _connect
        with contextlib.closing(_connect(self.storage, item['app_id'], write=True)) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                db.execute('CREATE INDEX IF NOT EXISTS records_kind_updated ON records(kind,updated_at DESC)')
                if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    fail('The database migration failed its integrity check.', 'migration_failed')
                self.storage.validate()
                db.execute('COMMIT')
            except BaseException:
                db.execute('ROLLBACK')
                raise

    def apply_bundle(self, bundle_dir, *, selected=None, authorize_code=True):
        bundle = Path(bundle_dir).absolute()
        with self.storage.lock():
            inspection = self.inspect_bundle(bundle, selected=selected)
            state = self._local_state()
            envelope = decode(read_regular(bundle / "catalog.json"))
            signed = verify_envelope(envelope, load_trust(self.trust_store, owner=self.trust_owner), now=self.now)
            items = _selected_components(signed, selected)
            if any(item.get('migration', 'none') != 'none' for item in items):
                # Import the packaged migration's database validator before
                # APT can replace any core module in this running process.
                from . import platform as _migration_platform
            if type(authorize_code) is not bool or not authorize_code and any(i['type'] in CODE_TYPES for i in items):
                fail('Automatic content updates cannot authorize software installation.', 'authorization_required')
            if hashlib.sha256(canonical(signed)).hexdigest() != inspection["catalog_sha256"]:
                fail("Catalog changed during inspection.", "artifact_integrity")
            transaction = uuid.uuid4().hex
            journal = {"schema_version": 1, "id": transaction, "stage": "prepared", "bundle": str(bundle), "catalog_sha256": inspection["catalog_sha256"], "selection": [i['id'] for i in items], 'authorize_code': authorize_code, "completed": [], "backups": [], "components": [{"id": i["id"], "app_id": i["app_id"], "type": i["type"], "version": i["version"], "artifact_sha256": i["artifact"]["sha256"]} for i in items]}
            pending_path = self.storage.safe_path("system/updates/transaction.json")
            if pending_path.exists():
                pending = decode(read_regular(pending_path))
                if pending.get("stage") not in ("completed", "cancelled") and pending.get("catalog_sha256") != inspection["catalog_sha256"]:
                    fail("Recover the unfinished update before starting another.", "update_pending")
                if pending.get("stage") not in ("completed", "cancelled"):
                    if pending.get('selection', [i['id'] for i in pending['components']]) != journal['selection']:
                        fail('The unfinished transaction has a different component selection.', 'update_pending')
                    journal = pending
                    transaction = journal["id"]
            # Check pending work before advancing the replay floor.
            _accept_sequence(signed, state)
            self.storage.atomic_json(self.storage.safe_path("system/updates/components.json"), state)
            self._write_journal(journal)
            try:
                for item in items:
                    if item["id"] not in journal["completed"]:
                        for backup in self._backup(item["app_id"], transaction):
                            if backup not in journal["backups"]:
                                journal["backups"].append(backup)
                                self._write_journal(journal)
                code_items = [i for i in items if i["type"] in CODE_TYPES]
                code_revocations = [i for i in signed.get("revoked", []) if i["type"] in CODE_TYPES] if authorize_code else []
                if code_items or code_revocations:
                    command = ["/usr/bin/systemd-run", "--user", "--wait", "--pipe", "--collect", "--quiet", "/usr/bin/pkexec", INSTALL_HELPER, str(bundle)]
                    if selected is not None:
                        command += ['--catalog-sha256', inspection['catalog_sha256'], '--components', ','.join(selected)]
                    result = self.runner(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=3600, check=False)
                    if result.returncode:
                        fail("Privileged component installation failed or was cancelled; inspect the local package state before retrying.", "code_install_failed")
                    installed_host = self._host_state()
                    for item in code_items:
                        installed = installed_host["installed"].get(item["id"], {})
                        if installed.get("version") != item["version"] or installed.get("artifact_sha256") != item["artifact"]["sha256"]:
                            fail("The privileged installer supplied no matching installed-package receipt.", "code_receipt_missing")
                for item in items:
                    self.storage.validate()
                    self._migrate(item)
                    if item["type"] == "content":
                        payload = self._stage_content(bundle, item, transaction)
                        record = self._activate_content(item, payload, transaction)
                        state["installed"][item["id"]] = record
                    if item["id"] not in journal["completed"]:
                        journal["completed"].append(item["id"])
                    journal["stage"] = "activating"
                    self._write_journal(journal)
                    self.storage.atomic_json(self.storage.safe_path("system/updates/components.json"), state)
                journal["stage"] = "completed"
                journal.pop("error", None)
                self._write_journal(journal)
                return {"ok": True, "transaction": transaction, "installed": journal["completed"], "restart_required": bool(code_items)}
            except BaseException as exc:
                journal["stage"] = "interrupted"
                journal["error"] = getattr(exc, "code", "interrupted")
                with contextlib.suppress(OfflineError, OSError):
                    self._write_journal(journal)
                raise

    def recover(self):
        self.storage.validate()
        path = self.storage.safe_path("system/updates/transaction.json")
        if not path.exists():
            return {"ok": True, "state": "nothing-to-recover"}
        journal = decode(read_regular(path))
        if journal.get("stage") in ("completed", "cancelled"):
            return {"ok": True, "state": journal["stage"], "transaction": journal["id"]}
        # Re-verify signatures, expiry, bytes and compatibility; never replay saved shell commands.
        return self.apply_bundle(journal["bundle"], selected=journal.get('selection'), authorize_code=journal.get('authorize_code', True))

    def cancel_pending(self, transaction_id):
        """Abandon remaining work, preserving/reconciling already activated data."""
        with self.storage.lock():
            path = self.storage.safe_path("system/updates/transaction.json")
            if not path.exists():
                fail("No update transaction is pending.", "not_found")
            journal = decode(read_regular(path))
            if transaction_id != journal.get("id"):
                fail("The pending transaction changed; review its current identity.", "update_changed")
            state = self._local_state()
            for item in journal.get("components", []):
                if item["type"] != "content":
                    continue
                identifier(item["id"])
                identifier(item["app_id"])
                _version(item["version"])
                active = self.storage.safe_path(f"apps/{item['app_id']}/packs/{item['id']}/active.json")
                if not active.exists():
                    continue
                record = decode(read_regular(active))
                if all(record.get(k) == item[k] for k in ("id", "app_id", "type", "version", "artifact_sha256")):
                    generation = self.storage.safe_path(record["path"])
                    for entry in record["files"]:
                        file = self.storage.safe_path(str(generation.relative_to(self.storage.root)) + "/" + entry["path"])
                        digest, size = digest_file(file, self.storage.validate)
                        if digest != entry["sha256"] or size != entry["bytes"]:
                            fail("An activated generation failed recovery verification.", "artifact_integrity")
                    state["installed"][item["id"]] = record
            self.storage.atomic_json(self.storage.safe_path("system/updates/components.json"), state)
            journal["stage"] = "cancelled"
            journal["preserved_applied_changes"] = True
            self._write_journal(journal)
            return {"ok": True, "state": "cancelled", "transaction": transaction_id, "preserved_applied_changes": True}

    def active_content(self, component_id):
        identifier(component_id)
        state = self._local_state()
        record = state["installed"].get(component_id)
        if not record or record.get("type") != "content":
            fail("This content component is not installed.", "not_found")
        if any(r["id"] == component_id and r["version"] == record["version"] for r in state["revoked"]):
            fail("This content edition has been withdrawn; use a reviewed replacement.", "component_revoked")
        generation = self.storage.safe_path(record["path"])
        if not generation.is_dir():
            fail("The installed content generation is unavailable.", "not_found")
        return copy.deepcopy(record)

    def download_catalog(self, url):
        self.storage.validate()
        trust = load_trust(self.trust_store, owner=self.trust_owner)
        with _http_open(url) as response:
            data = response.read(MAX_METADATA + 1)
        envelope = decode(data)
        signed = verify_envelope(envelope, trust, now=self.now)
        _sequence_check(signed, self._local_state())
        return envelope

    def download_component(self, envelope, destination, *, selected=None):
        self.storage.validate()
        signed = verify_envelope(envelope, load_trust(self.trust_store, owner=self.trust_owner), now=self.now)
        _sequence_check(signed, self._local_state())
        items = _selected_components(signed, selected)
        dest = Path(destination).absolute()
        try:
            rel = dest.relative_to(self.storage.root)
        except ValueError:
            fail("Download staging must be on the registered data disk.", "unsafe_path")
        dest = self.storage.safe_path(str(rel))
        with self.storage.lock():
            self.storage.ensure_space(sum(c["artifact"]["bytes"] for c in items))
            dest.mkdir(mode=0o700, parents=True, exist_ok=True)
            for item in items:
                artifact = item["artifact"]
                target = dest / artifact["file"]
                if target.exists():
                    _validate_payload(target, item, self.storage.validate)
                    continue
                partial = dest / (artifact["file"] + ".part")
                if partial.is_symlink():
                    fail("Unsafe download staging path.", "unsafe_path")
                offset = partial.stat().st_size if partial.exists() else 0
                if offset > artifact["bytes"]:
                    fail("Existing partial download exceeds the signed length.", "artifact_integrity")
                if offset < artifact["bytes"]:
                    with _http_open(artifact.get("url"), {"Range": f"bytes={offset}-"} if offset else {}) as response:
                        mode = "ab" if offset and response.status == 206 else "wb"
                        if mode == "ab" and response.headers.get("Content-Range") != f"bytes {offset}-{artifact['bytes']-1}/{artifact['bytes']}":
                            fail("The server returned a mismatched download range.", "download_failed")
                        size = offset if mode == "ab" else 0
                        with partial.open(mode) as output:
                            while chunk := response.read(CHUNK):
                                self.storage.validate()
                                size += len(chunk)
                                if size > artifact["bytes"]:
                                    fail("Download exceeds its signed size.", "artifact_integrity")
                                output.write(chunk)
                            output.flush()
                            os.fsync(output.fileno())
                _validate_payload(partial, item, self.storage.validate)
                self.storage.validate()
                os.replace(partial, target)
                fsync_directory(dest)
            self.storage.atomic_json(dest / "catalog.json", envelope)
        return {"ok": True, "bundle": str(dest), "files": [c["artifact"]["file"] for c in items], 'selection': [i['id'] for i in items]}


def _http_url(url, *, redirect=False):
    if not isinstance(url, str):
        fail("The signed artifact has no download URL.", "download_unconfigured")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.fragment or parsed.port not in (None, 443):
        fail("Update downloads require HTTPS without embedded credentials.", "unsafe_url")
    if parsed.hostname == "github.com" and parsed.path.startswith("/" + REPOSITORY + "/releases/"):
        return url
    if redirect and parsed.hostname == "release-assets.githubusercontent.com":
        return url
    fail("Component downloads must originate from OfflineWerk GitHub releases.", "unsafe_url")


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _http_url(newurl, redirect=True)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _http_open(url, headers=None):
    _http_url(url)
    try:
        opener = urllib.request.build_opener(_Redirect())
        return opener.open(urllib.request.Request(url, headers={"Accept-Encoding": "identity", "User-Agent": "OfflineWerk component updater", **(headers or {})}), timeout=30)
    except (OSError, urllib.error.URLError) as exc:
        raise OfflineError("The component release could not be downloaded.", "download_failed") from exc


def _host_json(path, value):
    path = Path(path)
    _secure_location(path, exists=path.exists())
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, pending = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(canonical(value) + b"\n")
            output.flush()
            os.fsync(output.fileno())
            os.fchmod(output.fileno(), 0o644)
        os.replace(pending, path)
        fsync_directory(path.parent)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(pending)


def install_code_bundle(bundle_dir, *, trust_store=TRUST_PATH, host_state=HOST_STATE, staging=HOST_STAGING, runner=subprocess.run, selected=None, expected_catalog=None):
    """Fixed root helper: signature verification is repeated after protected copying.

    Keyword injection exists for isolated tests; production CLI has no overrides.
    """
    if os.getuid() != 0:
        fail("Administrator authorization is required for executable updates.", "authorization_required")
    os_release = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            os_release[key] = value.strip('"')
    if os_release.get("ID") not in {"debian", "raspbian"} or os_release.get("VERSION_ID") != "13":
        fail("Executable updates require the declared Debian 13 base.", "component_incompatible")
    bundle = Path(bundle_dir).absolute()
    trust = load_trust(trust_store)
    envelope = decode(read_regular(bundle / "catalog.json"))
    signed = verify_envelope(envelope, trust)
    if expected_catalog is not None and (not isinstance(expected_catalog, str) or not DIGEST.fullmatch(expected_catalog) or hashlib.sha256(canonical(signed)).hexdigest() != expected_catalog):
        fail('The catalog changed after update selection.', 'update_changed')
    code = [i for i in _selected_components(signed, selected) if i["type"] in CODE_TYPES]
    if not code and not any(i["type"] in CODE_TYPES for i in signed.get("revoked", [])):
        fail("The privileged installer accepts only executable component operations.")
    state_path, staging = Path(host_state).absolute(), Path(staging).absolute()
    _secure_location(state_path, exists=state_path.exists())
    _secure_location(staging, exists=staging.exists())
    state_path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    lock_path = state_path.parent / "install.lock"
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock_fd, "w") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fail("Another code installation is running.", "busy")
        state = _state(state_path)
        _sequence_check(signed, state)
        arch_result = runner(["/usr/bin/dpkg", "--print-architecture"], check=True, capture_output=True, text=True, timeout=15)
        arch = arch_result.stdout.strip()
        installed = installed_components(host=state)
        protected = staging / uuid.uuid4().hex
        protected.mkdir(mode=0o700, parents=True)
        env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "DEBIAN_FRONTEND": "noninteractive"}
        artifacts = []
        transaction = None
        try:
            for item in code:
                historical_floor(item, state)
                compatible(item, installed, arch=arch)
                if any(r["id"] == item["id"] and r["version"] == item["version"] for r in state["revoked"]):
                    fail("The requested executable version is withdrawn.", "component_revoked")
                source = bundle / item["artifact"]["file"]
                if source != source.resolve():
                    fail("Unsafe source artifact path.", "unsafe_path")
                target = protected / item["artifact"]["file"]
                with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW), "rb") as input_file, target.open("xb") as output:
                    if not stat.S_ISREG(os.fstat(input_file.fileno()).st_mode):
                        fail("Executable artifact is not a regular file.")
                    size = 0
                    while chunk := input_file.read(CHUNK):
                        size += len(chunk)
                        if size > item["artifact"]["bytes"]:
                            fail("Executable artifact exceeds its signed length.", "artifact_integrity")
                        output.write(chunk)
                    output.flush()
                    os.fsync(output.fileno())
                _validate_payload(target, item)
                fields = runner(["/usr/bin/dpkg-deb", "--field", str(target), "Package", "Version", "Architecture"], check=True, capture_output=True, text=True, timeout=30)
                values = dict(line.split(": ", 1) for line in fields.stdout.strip().splitlines())
                if values != {"Package": item["package"], "Version": item["version"], "Architecture": "all" if item["architectures"] == ["all"] else arch}:
                    fail("Debian control identity does not match signed metadata.", "package_identity")
                artifacts.append(str(target))
                installed[item["id"]] = item
            # APT validates actual Debian dependencies offline before any install.
            base = ["/usr/bin/apt-get", "--no-download", "--no-remove", "--no-install-recommends", "-o", "APT::Get::AllowUnauthenticated=false", "-o", "Acquire::Retries=0",
                    '-o', 'Dpkg::Options::=--force-confold']
            if artifacts:
                runner([*base, "--simulate", "install", *artifacts], check=True, capture_output=True, text=True, timeout=120, env=env, stdin=subprocess.DEVNULL)
            _accept_sequence(signed, state)
            _host_json(state_path, state)
            transaction = {"schema_version": 1, "stage": "installing", 'started_at': int(time.time()),
                           "catalog_sha256": hashlib.sha256(canonical(signed)).hexdigest(),
                           "components": [{"id": i["id"], "package": i["package"], "version": i["version"]} for i in code]}
            _host_json(state_path.parent / "transaction.json", transaction)
            if artifacts:
                runner([*base, "--yes", "install", *artifacts], check=True, capture_output=True, text=True, timeout=3600, env=env, stdin=subprocess.DEVNULL)
            for item in code:
                query = runner(["/usr/bin/dpkg-query", "--show", "--showformat=${Status}\t${Version}\t${Architecture}", item["package"]], check=True, capture_output=True, text=True, timeout=30)
                status_value, version, installed_arch = query.stdout.strip().split("\t")
                if status_value != "install ok installed" or version != item["version"] or installed_arch not in (arch, "all"):
                    fail("The package is not configured at the expected version.", "package_health")
                state["installed"][item["id"]] = {"id": item["id"], "app_id": item["app_id"], "type": item["type"], "version": item["version"], "package": item["package"], "artifact_sha256": item["artifact"]["sha256"], "source": item["source"], "restart_required": True, 'installed_at': time.time()}
            _host_json(state_path, state)
            _host_json(state_path.parent / "transaction.json", {"schema_version": 1, "stage": "completed", "catalog_sha256": hashlib.sha256(canonical(signed)).hexdigest()})
            return {"ok": True, "installed": [i["id"] for i in code], "restart_required": bool(code)}
        except (OfflineError, OSError, ValueError, subprocess.SubprocessError) as error:
            if transaction is not None:
                transaction.update(stage='interrupted', error_code=getattr(error, 'code', 'installation_failed'))
                with contextlib.suppress(OfflineError, OSError):
                    _host_json(state_path.parent / 'transaction.json', transaction)
            raise
        finally:
            shutil.rmtree(protected)


def main(argv=None):
    import argparse
    from .config import get_storage
    parser = argparse.ArgumentParser(prog="offlinewerk-components", description="Verify and update independent OfflineWerk components")
    parser.add_argument("--config", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("status")
    commands.add_parser("recover")
    for action in ('check', 'download', 'install-latest', 'reconcile', 'policy'):
        commands.add_parser(action)
    policy = commands.add_parser('configure')
    policy.add_argument('--channel', choices=('stable', 'preview'), default='stable')
    policy.add_argument('--mode', choices=('manual', 'check', 'download', 'auto-content'), default='check')
    policy.add_argument('--interval-hours', type=int, default=24)
    for action in ("inspect", "apply"):
        command = commands.add_parser(action)
        command.add_argument("bundle", type=Path)
    cancel = commands.add_parser("cancel")
    cancel.add_argument("--transaction", required=True)
    fetch = commands.add_parser("fetch")
    fetch.add_argument("url")
    args = parser.parse_args(argv)
    try:
        if os.getuid() == 0:
            fail("Run the component manager as the desktop user; code updates request authorization separately.", "root_forbidden")
        updater = ComponentUpdater(get_storage(args.config))
        from .update_channel import UpdateChannel
        channel = UpdateChannel(updater)
        if args.action == "status": result = updater.status()
        elif args.action == 'policy': result = channel.status()
        elif args.action == 'configure': result = channel.configure({'channel': args.channel, 'mode': args.mode, 'interval_hours': args.interval_hours})
        elif args.action == 'check': result = channel.check()
        elif args.action == 'download': result = channel.download()
        elif args.action == 'install-latest': result = channel.install()
        elif args.action == 'reconcile': result = channel.reconcile()
        elif args.action == "inspect": result = updater.inspect_bundle(args.bundle)
        elif args.action == "apply": result = updater.apply_bundle(args.bundle)
        elif args.action == "recover": result = updater.recover()
        elif args.action == "cancel": result = updater.cancel_pending(args.transaction)
        else:
            envelope = updater.download_catalog(args.url)
            digest = hashlib.sha256(canonical(envelope["signed"])).hexdigest()
            result = updater.download_component(envelope, updater.storage.safe_path("staging/components/download-" + digest))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OfflineError, OSError, ValueError, subprocess.SubprocessError) as error:
        import sys
        print(json.dumps({"ok": False, "code": getattr(error, "code", "update_failed"), "error": str(error)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
