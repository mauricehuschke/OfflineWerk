#!/usr/bin/python3 -I
"""Verify reviewer attestations for exact release bytes; never run or invent hardware tests."""
from __future__ import annotations

import argparse
import base64
import contextlib
from datetime import datetime
import getpass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import time

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "mauricehuschke/OfflineWerk"
MAX_JSON = 4 * 1024**2
MAX_ENTRIES = 100000
MAX_TIMESTAMP = 253402300799
HEX = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
BASE_CHECKS = ("artifact-identity", "boot-and-install", "first-user-session", "graphics-and-input",
               "network-and-clock", "external-volume-identity", "volume-failure-recovery",
               "cold-offline-workflows", "data-placement", "restore-on-second-host", "power-and-suspend")
HARDWARE_EXTRA = ("media-codecs", "cloud-first-incremental", "first-aid-gating", "credential-lifecycle",
                  "package-install-upgrade-remove", "threejs-webgl2-and-2d", "memory-and-swap-policy",
                  "installed-component-manifests")
RELEASE_CHECKS = ("corresponding-source-closure", "source-receipts", "license-and-attribution",
                  "component-version-consistency", "installed-component-manifests", "offline-recovery-media",
                  "documentation-en-de", "signatures-and-checksums", "memory-and-swap-policy")
REQUIRED_METADATA = ("metadata/hardware-targets.json", "metadata/source-inputs.json", "metadata/packages.tsv",
                     "metadata/components.json", "metadata/source-closure.json", "metadata/memory-policy.json")
IDENTITY_FIELDS = ("schema_version", "repository", "kind", "release_manifest_sha256", "bundle_sha256",
                   "hardware_profile_sha256", "image_sha256", "build_target", "target")


class EvidenceError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def _text(value, maximum, *, empty=False):
    if (not isinstance(value, str) or len(value) > maximum or (not empty and not value.strip())
            or any(ord(char) < 32 or 127 <= ord(char) < 160 for char in value)):
        raise EvidenceError("Invalid or missing text field")
    value.encode("utf-8")
    return value


def _identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise EvidenceError("Invalid target or check identifier")
    return value


def _sha(value):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise EvidenceError("A lowercase SHA-256 fingerprint is required")
    return value


def _absolute(path):
    value = Path(path)
    if ".." in value.parts:
        raise EvidenceError("Parent traversal is not accepted; supply a direct path")
    _text(str(value), 4096)
    return Path(os.path.abspath(value))


def _relative(name):
    _text(name, 4096)
    relative = Path(name)
    if "\\" in name or relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name or name == ".":
        raise EvidenceError("A canonical relative evidence path is required")
    return relative


def _stamp(info):
    # atime is excluded: reading may legitimately update it. ctime catches a
    # rewrite whose author resets the original mtime and size.
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


@contextlib.contextmanager
def _directory(path):
    path = _absolute(path)
    descriptor = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
        yield descriptor
    finally:
        os.close(descriptor)


def regular(path):
    path = _absolute(path)
    with _directory(path.parent) as parent:
        info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise EvidenceError("Evidence must be a regular, non-linked file")
    return path, info


def _measure(path, *, content=False, maximum=None, observations=None):
    """Hash/read the same descriptor and reject changes to its contents or name."""
    path = _absolute(path)
    with _directory(path.parent) as parent:
        descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            before = os.fstat(descriptor)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise EvidenceError("Evidence must be a regular, non-linked file")
            if maximum is not None and before.st_size > maximum:
                raise EvidenceError("Metadata exceeds its size limit")
            result = hashlib.sha256()
            chunks = [] if content else None
            length = 0
            while chunk := os.read(descriptor, 1024**2):
                length += len(chunk)
                if maximum is not None and length > maximum:
                    raise EvidenceError("Metadata exceeds its size limit")
                result.update(chunk)
                if content:
                    chunks.append(chunk)
            after = os.fstat(descriptor)
            named = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            if length != before.st_size or _stamp(before) != _stamp(after) or _stamp(before) != _stamp(named):
                raise EvidenceError("File changed during verification")
        finally:
            os.close(descriptor)
    # Reopen the parent chain, so a renamed or replaced ancestor is detected too.
    if _stamp(regular(path)[1]) != _stamp(before):
        raise EvidenceError("Evidence path changed during verification")
    if observations is not None:
        previous = observations.get(path)
        if previous is not None and previous != _stamp(before):
            raise EvidenceError("Evidence changed between checks")
        observations[path] = _stamp(before)
    return (b"".join(chunks) if content else None), result.hexdigest(), before


def pairs(values):
    result = {}
    for key, value in values:
        if key in result:
            raise EvidenceError("Duplicate JSON key")
        result[key] = value
    return result


def _decode(raw):
    def invalid_number(_):
        raise EvidenceError("Non-finite JSON numbers are not supported")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid_number)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise EvidenceError("Invalid UTF-8 JSON metadata") from error
    if not isinstance(value, dict):
        raise EvidenceError("Expected a JSON object")
    stack, count = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        count += 1
        if depth > 32 or count > 200000:
            raise EvidenceError("JSON structure exceeds its limit")
        if isinstance(item, dict):
            stack.extend((entry, depth + 1) for entry in item.values())
        elif isinstance(item, list):
            stack.extend((entry, depth + 1) for entry in item)
    return value


def _read_json(path, observations=None):
    raw, fingerprint, _ = _measure(path, content=True, maximum=MAX_JSON, observations=observations)
    return _decode(raw), fingerprint


def read(path):
    return _read_json(path)[0]


def digest(path):
    return _measure(path)[1]


def within(root, name):
    return regular(_absolute(root) / _relative(name))[0]


def _scan_tree(root):
    """Inventory names and stat identities through directory descriptors."""
    root = _absolute(root)
    files, directories = {}, {}
    count = 0
    def visit(descriptor, prefix, depth):
        nonlocal count
        if depth > 64:
            raise EvidenceError("Release directory nesting exceeds its limit")
        before = os.fstat(descriptor)
        directories[prefix] = _stamp(before)
        with os.scandir(descriptor) as entries:
            for entry in entries:
                count += 1
                if count > MAX_ENTRIES:
                    raise EvidenceError("Release inventory exceeds its limit")
                name = (prefix + "/" if prefix else "") + entry.name
                _relative(name)
                info = os.stat(entry.name, dir_fd=descriptor, follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    child = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
                    try:
                        if _stamp(os.fstat(child)) != _stamp(info):
                            raise EvidenceError("Release directory changed during inventory")
                        visit(child, name, depth + 1)
                    finally:
                        os.close(child)
                elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    files[name] = _stamp(info)
                else:
                    raise EvidenceError("Release bundles cannot contain links or special files")
        if _stamp(os.fstat(descriptor)) != _stamp(before):
            raise EvidenceError("Release directory changed during inventory")
    with _directory(root) as descriptor:
        visit(descriptor, "", 0)
    return files, directories


def _timestamp(value):
    if (not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})", value)):
        raise EvidenceError("The build needs an ISO 8601 date with a timezone")
    moment = datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    if not 0 <= moment <= MAX_TIMESTAMP:
        raise EvidenceError("Build date is outside the supported range")
    return math.ceil(moment)


def _release_identity(release, rows):
    if type(release.get("schema_version")) is not int or release["schema_version"] != 1 or release.get("product_id") != "offlinewerk":
        raise EvidenceError("Unsupported release manifest")
    _identifier(release.get("target"))
    _identifier(release.get("architecture"))
    _text(release.get("version"), 100)
    _timestamp(release.get("built_at"))
    sources = release.get("sources")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 50000:
        raise EvidenceError("Corresponding source artifacts are missing")
    names = set()
    for index, item in enumerate([release.get("image"), *sources]):
        if not isinstance(item, dict) or set(item) != {"file", "sha256", "size_bytes"}:
            raise EvidenceError("Invalid release artifact")
        name = _relative(item["file"]).as_posix()
        _sha(item["sha256"])
        if name in names or (index > 0 and not name.startswith("sources/")) or (index == 0 and "/" in name):
            raise EvidenceError("Duplicate or misplaced release artifact")
        names.add(name)
        if (type(item["size_bytes"]) is not int or item["size_bytes"] <= 0 or name not in rows
                or rows[name]["size_bytes"] != item["size_bytes"] or rows[name]["sha256"] != item["sha256"]):
            raise EvidenceError("Release artifact hash or size differs")
    for name in REQUIRED_METADATA:
        if name not in rows or rows[name]["size_bytes"] == 0:
            raise EvidenceError("Required release metadata is missing: " + name)
    docs = release.get("documentation")
    if (not isinstance(docs, dict) or docs.get("default_language") != "en"
            or docs.get("languages") != ["en", "de"]):
        raise EvidenceError("The release must declare English and maintained German documentation")
    used = set()
    for group in ("download_pages", "installation_guides"):
        entries = docs.get(group)
        if not isinstance(entries, dict) or set(entries) != {"en", "de"}:
            raise EvidenceError("Bilingual release entry points are required")
        en, de = _relative(entries["en"]), _relative(entries["de"])
        if de != en.with_name(en.stem + ".de" + en.suffix):
            raise EvidenceError("German documentation must use the matching .de filename")
        for path in (en, de):
            name = path.as_posix()
            if name in used or name not in rows or rows[name]["size_bytes"] == 0:
                raise EvidenceError("A bilingual release entry point is missing or reused")
            used.add(name)


class _Inventory:
    def __init__(self, bundle):
        self.root = _absolute(bundle)
        self.files, self.directories = _scan_tree(self.root)
        if ".offlinewerk-build-in-progress" in self.files or ".offlinewerk-build-in-progress" in self.directories:
            raise EvidenceError("Build is still marked incomplete")
        self.rows, self.metadata = {}, {}
        for name in sorted(self.files):
            capture = name == "release.json" or name in REQUIRED_METADATA and name.endswith(".json")
            raw, fingerprint, info = _measure(self.root / name, content=capture, maximum=MAX_JSON if capture else None)
            if _stamp(info) != self.files[name]:
                raise EvidenceError("Release file changed after inventory")
            self.rows[name] = {"file": name, "sha256": fingerprint, "size_bytes": info.st_size}
            if capture:
                self.metadata[name] = _decode(raw)
        if "release.json" not in self.metadata:
            raise EvidenceError("Release manifest is missing")
        self.release = self.metadata["release.json"]
        _release_identity(self.release, self.rows)
        for name in ("metadata/components.json", "metadata/source-closure.json", "metadata/memory-policy.json"):
            value = self.metadata[name]
            if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
                raise EvidenceError("Unsupported release metadata schema: " + name)
        self.manifest_hash = self.rows["release.json"]["sha256"]
        self.fingerprint = hashlib.sha256(canonical(list(self.rows.values()))).hexdigest()
        self.assert_unchanged()

    def assert_unchanged(self):
        if _scan_tree(self.root) != (self.files, self.directories):
            raise EvidenceError("The release bundle changed during verification")


def inventory(bundle):
    snapshot = _Inventory(bundle)
    return snapshot.release, snapshot.fingerprint


def _list_ids(values, *, maximum=128):
    if not isinstance(values, list) or not 1 <= len(values) <= maximum:
        raise EvidenceError("An explicit nonempty identifier list is required")
    result = [_identifier(value) for value in values]
    if len(set(result)) != len(result):
        raise EvidenceError("Duplicate identifier in policy")
    return result


def _profile(profile):
    if (not isinstance(profile, dict) or type(profile.get("schema_version")) is not int
            or profile["schema_version"] != 1 or profile.get("product_id") != "offlinewerk"
            or profile.get("status") != "qualification-candidates"
            or profile.get("public_release_approved") is not False):
        raise EvidenceError("Use the reviewed, unpromoted hardware candidate profile")
    gates = _list_ids(profile.get("gate_ids"))
    if not set(BASE_CHECKS).issubset(gates):
        raise EvidenceError("The hardware profile omits a required acceptance gate")
    rows = profile.get("targets")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise EvidenceError("Invalid hardware candidate list")
    targets = {}
    for row in rows:
        if not isinstance(row, dict):
            raise EvidenceError("Invalid hardware candidate")
        identity = _identifier(row.get("id"))
        if identity in targets or identity == "release":
            raise EvidenceError("Duplicate or reserved hardware candidate")
        build_target, architecture = _identifier(row.get("build_target")), _identifier(row.get("architecture"))
        if build_target not in ("pc-amd64", "raspberrypi-arm64") or {"pc-amd64": "amd64", "raspberrypi-arm64": "arm64"}[build_target] != architecture:
            raise EvidenceError("Hardware candidate architecture is incompatible")
        if (row.get("qualification_status") != "unqualified" or row.get("hardware_validated") is not False
                or row.get("artifact_sha256") is not None or row.get("evidence") != []):
            raise EvidenceError("Hardware profiles declare candidates, not an already qualified image")
        _text(row.get("model"), 200)
        checks = _list_ids(row.get("required_checks"))
        _list_ids(row.get("boot_paths_to_test"), maximum=16)
        if not set(gates).issubset(checks):
            raise EvidenceError("Hardware candidate omits a required gate")
        targets[identity] = row
    return targets


def targets_for(release, profiles=None):
    profiles = read(ROOT / "profiles/hardware-targets.json") if profiles is None else profiles
    all_targets = _profile(profiles)
    targets = {key: value for key, value in all_targets.items() if value["build_target"] == release.get("target")}
    declared = _list_ids(release.get("hardware_candidates"), maximum=64)
    if not targets or set(declared) != set(targets):
        raise EvidenceError("Release candidates must exactly match the reviewed hardware profile")
    if any(item["architecture"] != release.get("architecture") for item in targets.values()):
        raise EvidenceError("Release architecture differs from hardware candidates")
    return targets


def _context(bundle, profiles=None, observations=None):
    snapshot = _Inventory(bundle)
    profile_path = _absolute(profiles or ROOT / "profiles/hardware-targets.json")
    if profile_path.is_relative_to(snapshot.root):
        raise EvidenceError("The reviewed hardware profile must be supplied independently of the bundle")
    profile, profile_hash = _read_json(profile_path, observations)
    if snapshot.rows["metadata/hardware-targets.json"]["sha256"] != profile_hash:
        raise EvidenceError("Bundled hardware criteria differ from the independently reviewed profile bytes")
    targets = targets_for(snapshot.release, profile)
    return snapshot, profile, profile_hash, targets


def check_ids(kind, target=None):
    if kind == "release":
        return list(RELEASE_CHECKS)
    if kind != "hardware" or not isinstance(target, dict):
        raise EvidenceError("Select hardware or release review")
    return list(dict.fromkeys([*target["required_checks"], *("boot:" + item for item in target["boot_paths_to_test"]), *HARDWARE_EXTRA]))


def _expected(snapshot, profile_hash, targets, kind, target_id=None):
    if target_id is not None:
        _identifier(target_id)
    if kind not in ("hardware", "release") or kind == "hardware" and target_id not in targets or kind == "release" and target_id not in (None, "release"):
        raise EvidenceError("Select a declared hardware target or a release review")
    return {"schema_version": 1, "repository": REPOSITORY, "kind": kind,
            "release_manifest_sha256": snapshot.manifest_hash, "bundle_sha256": snapshot.fingerprint,
            "hardware_profile_sha256": profile_hash, "image_sha256": snapshot.release["image"]["sha256"],
            "build_target": snapshot.release["target"], "target": target_id if kind == "hardware" else "release",
            "checked_at": None, "reviewer": "", "environment": "not-run", "limitations": [],
            "observed_hardware": {} if kind == "hardware" else None,
            "checks": {key: {"result": "not-run", "evidence": []} for key in check_ids(kind, targets.get(target_id))}}


def template(bundle, kind, target_id=None, *, profiles=None):
    observations = {}
    snapshot, _profile_data, profile_hash, targets = _context(bundle, profiles, observations)
    result = _expected(snapshot, profile_hash, targets, kind, target_id)
    _assert_reads(observations)
    snapshot.assert_unchanged()
    return result


def validate_trust(trust, known_targets):
    if (not isinstance(trust, dict) or set(trust) != {"schema_version", "repository", "keys", "revoked_key_ids"}
            or type(trust["schema_version"]) is not int or trust["schema_version"] != 1 or trust["repository"] != REPOSITORY):
        raise EvidenceError("Invalid reviewer trust policy")
    keys, revoked = trust["keys"], trust["revoked_key_ids"]
    if not isinstance(keys, list) or not 1 <= len(keys) <= 256:
        raise EvidenceError("No release reviewers are trusted, or the key limit is exceeded")
    if not isinstance(revoked, list) or len(revoked) > 4096:
        raise EvidenceError("Invalid reviewer revocation list")
    revoked_ids = [_sha(value) for value in revoked]
    if len(set(revoked_ids)) != len(revoked_ids):
        raise EvidenceError("Duplicate revoked reviewer key")
    identities = set()
    for record in keys:
        if not isinstance(record, dict) or set(record) != {"id", "public_key", "roles", "targets", "expires_at"}:
            raise EvidenceError("Invalid reviewer trust record")
        identity = _sha(record["id"])
        if identity in identities:
            raise EvidenceError("Duplicate reviewer key")
        identities.add(identity)
        raw = _base64(record["public_key"], 32)
        if hashlib.sha256(raw).hexdigest() != identity:
            raise EvidenceError("Reviewer key fingerprint differs")
        roles = _list_ids(record["roles"], maximum=2)
        scopes = _list_ids(record["targets"], maximum=65)
        if not set(roles).issubset({"hardware", "release"}) or not set(scopes).issubset(set(known_targets) | {"release"}):
            raise EvidenceError("Reviewer roles and target scopes must be explicit and known")
        if ("release" in roles) != ("release" in scopes) or ("hardware" in roles) != bool(set(scopes) - {"release"}):
            raise EvidenceError("Reviewer roles and target scopes do not match")
        if type(record["expires_at"]) is not int or not 0 < record["expires_at"] <= MAX_TIMESTAMP:
            raise EvidenceError("Reviewer keys require an integer expiry timestamp")
    return trust


def _base64(value, size):
    if not isinstance(value, str) or len(value) != ((size + 2) // 3) * 4:
        raise EvidenceError("Invalid signature or public-key encoding")
    try:
        raw = base64.b64decode(value, validate=True)
    except ValueError as error:
        raise EvidenceError("Invalid signature or public-key encoding") from error
    if len(raw) != size or base64.b64encode(raw).decode() != value:
        raise EvidenceError("Invalid signature or public-key length")
    return raw


def _envelope(envelope):
    if (not isinstance(envelope, dict) or set(envelope) != {"signed", "signatures"}
            or not isinstance(envelope["signed"], dict) or not isinstance(envelope["signatures"], list)
            or not 1 <= len(envelope["signatures"]) <= 16):
        raise EvidenceError("A signed attestation envelope is required")
    seen = set()
    for signature in envelope["signatures"]:
        if not isinstance(signature, dict) or set(signature) != {"key_id", "signature"}:
            raise EvidenceError("Invalid reviewer signature")
        identity = _sha(signature["key_id"])
        _base64(signature["signature"], 64)
        if identity in seen:
            raise EvidenceError("Duplicate signer in attestation")
        seen.add(identity)


def trusted_signers(envelope, trust, kind, target, now, known_targets=None):
    _envelope(envelope)
    if known_targets is None:
        known_targets = _profile(read(ROOT / "profiles/hardware-targets.json"))
    validate_trust(trust, known_targets)
    authorized = set()
    for signature in envelope["signatures"]:
        record = next((key for key in trust["keys"] if key["id"] == signature["key_id"]), None)
        if (record is None or signature["key_id"] in trust["revoked_key_ids"] or kind not in record["roles"]
                or target not in record["targets"] or record["expires_at"] <= now):
            continue
        try:
            Ed25519PublicKey.from_public_bytes(_base64(record["public_key"], 32)).verify(
                _base64(signature["signature"], 64), canonical(envelope["signed"]))
        except InvalidSignature as error:
            raise EvidenceError("Invalid reviewer signature") from error
        authorized.add(record["id"])
    if not authorized:
        raise EvidenceError("No valid reviewer signature with this role, target scope and current trust")
    return sorted(authorized)


def _claim(record, expected, evidence_root, *, now, built_at, observations=None):
    if not isinstance(record, dict) or set(record) != set(expected):
        raise EvidenceError("Attestation fields differ from the current contract")
    if type(record["schema_version"]) is not int:
        raise EvidenceError("Invalid attestation schema")
    for field in IDENTITY_FIELDS:
        if record[field] != expected[field]:
            raise EvidenceError("Attestation identity differs: " + field)
    if type(record["checked_at"]) is not int or not built_at <= record["checked_at"] <= now + 300:
        raise EvidenceError("Review date is missing, predates the build or lies in the future")
    _text(record["reviewer"], 200)
    required_environment = "physical-hardware" if record["kind"] == "hardware" else "release-review"
    if record["environment"] != required_environment:
        raise EvidenceError("Mock, simulator, fixture or unperformed results cannot qualify a release")
    if not isinstance(record["limitations"], list) or len(record["limitations"]) > 100:
        raise EvidenceError("Invalid limitations record")
    for limitation in record["limitations"]:
        _text(limitation, 2000)
    hardware = record["observed_hardware"]
    if record["kind"] == "hardware":
        required = {"model", "memory", "system_medium", "data_medium", "firmware", "graphics", "usb_enclosure"}
        if not isinstance(hardware, dict) or set(hardware) != required:
            raise EvidenceError("Record the hardware actually tested, without private serial numbers")
        for value in hardware.values():
            _text(value, 500)
    elif hardware is not None:
        raise EvidenceError("Release review does not claim a hardware observation")
    if not isinstance(record["checks"], dict) or set(record["checks"]) != set(expected["checks"]):
        raise EvidenceError("Required acceptance cases differ")
    for name, check in record["checks"].items():
        if (not isinstance(check, dict) or set(check) != {"result", "evidence"} or check["result"] != "passed"
                or not isinstance(check["evidence"], list) or not 1 <= len(check["evidence"]) <= 64):
            raise EvidenceError("Required case is not supported by passing evidence: " + name)
        seen = set()
        for proof in check["evidence"]:
            if not isinstance(proof, dict) or set(proof) != {"file", "sha256"}:
                raise EvidenceError("Evidence requires a relative path and exact SHA-256")
            _sha(proof["sha256"])
            path = within(evidence_root, proof["file"])
            if path in seen:
                raise EvidenceError("Duplicate supporting evidence for one check")
            seen.add(path)
            _raw, actual, info = _measure(path, observations=observations)
            if info.st_size == 0 or actual != proof["sha256"]:
                raise EvidenceError("Supporting evidence differs or is empty: " + name)


def validate_attestation(envelope, expected, trust, evidence_root, *, now=None, built_at=0,
                         known_targets=None, observations=None):
    now = _now(now)
    _envelope(envelope)
    record = envelope["signed"]
    signers = trusted_signers(envelope, trust, expected["kind"], expected["target"], now, known_targets)
    _claim(record, expected, evidence_root, now=now, built_at=built_at, observations=observations)
    return {"kind": record["kind"], "target": record["target"], "checked_at": record["checked_at"],
            "reviewer": record["reviewer"], "signers": signers, "limitations": record["limitations"]}


def _now(now=None):
    value = int(time.time()) if now is None else now
    if type(value) is not int or not 0 < value <= MAX_TIMESTAMP:
        raise EvidenceError("A valid verification clock is required")
    return value


def _assert_reads(observations):
    for path, before in observations.items():
        if _stamp(regular(path)[1]) != before:
            raise EvidenceError("A reviewed input changed before verification completed")


def _independent(bundle, evidence, trust=None):
    bundle, evidence = _absolute(bundle), _absolute(evidence)
    if evidence.is_relative_to(bundle) or bundle.is_relative_to(evidence):
        raise EvidenceError("Evidence and release bundles must be separate, non-nested directories")
    with _directory(evidence):
        pass
    if trust is not None and _absolute(trust).is_relative_to(bundle):
        raise EvidenceError("Reviewer trust must be supplied independently of the release bundle")
    return bundle, evidence


def _artifact_blockers(snapshot):
    closure = snapshot.metadata["metadata/source-closure.json"]
    if closure.get("status") not in ("complete", "incomplete") or not isinstance(closure.get("blockers"), list) or len(closure["blockers"]) > 256:
        raise EvidenceError("Invalid corresponding-source closure record")
    blockers = []
    seen = set()
    for row in closure["blockers"]:
        if not isinstance(row, dict) or set(row) != {"id", "reason"}:
            raise EvidenceError("Invalid corresponding-source blocker")
        identity = _identifier(row["id"])
        _text(row["reason"], 2000)
        if identity in seen:
            raise EvidenceError("Duplicate corresponding-source blocker")
        seen.add(identity)
        blockers.append(dict(row))
    if closure["status"] != "complete" and not blockers:
        blockers.append({"id": "source-closure-incomplete", "reason": "The bundle explicitly records incomplete corresponding sources."})
    for field in ("own_source", "apt_sources"):
        value = closure.get(field)
        if not isinstance(value, dict) or value.get("status") not in ("complete", "incomplete"):
            raise EvidenceError("Invalid source receipt status: " + field)
        if value["status"] != "complete":
            blockers.append({"id": field.replace("_", "-") + "-incomplete", "reason": "Source receipt is incomplete: " + field})
    third_party = closure.get("third_party")
    if not isinstance(third_party, list) or not 1 <= len(third_party) <= 256:
        raise EvidenceError("Third-party corresponding-source receipts are required")
    identities = set()
    for item in third_party:
        if not isinstance(item, dict) or item.get("status") not in ("complete", "incomplete"):
            raise EvidenceError("Invalid third-party source status")
        # A receipt ID can be an opaque Flatpak ref, not a local path or a
        # reviewer scope. Never use it to locate or execute content.
        identity = _text(item.get("id"), 300)
        if identity in identities:
            raise EvidenceError("Duplicate third-party source receipt")
        identities.add(identity)
        if item["status"] != "complete":
            blockers.append({"id": "third-party-" + identity, "reason": "Third-party corresponding sources are incomplete: " + identity})
    if snapshot.release.get("flatpak_source_status") == "corresponding-source-bundle-required-before-public-redistribution":
        blockers.append({"id": "flatpak-source-status", "reason": "The release manifest still declares the Flatpak corresponding-source bundle missing."})
    return blockers


def verify(bundle, evidence, trust_path, *, now=None, profiles=None):
    now = _now(now)
    bundle, evidence = _independent(bundle, evidence, trust_path)
    observations = {}
    snapshot, profile, profile_hash, targets = _context(bundle, profiles, observations)
    artifact_blockers = _artifact_blockers(snapshot)
    trust, trust_hash = _read_json(trust_path, observations)
    known_targets = _profile(profile)
    validate_trust(trust, known_targets)
    built_at = _timestamp(snapshot.release["built_at"])
    results, missing = [], []
    for kind, target_id in [("hardware", key) for key in targets] + [("release", "release")]:
        expected = _expected(snapshot, profile_hash, targets, kind, target_id)
        try:
            envelope, envelope_hash = _read_json(evidence / (target_id + ".json"), observations)
            result = validate_attestation(envelope, expected, trust, evidence, now=now, built_at=built_at,
                                          known_targets=known_targets, observations=observations)
            results.append({**result, "attestation_sha256": envelope_hash})
        except (OSError, ValueError, KeyError, TypeError) as error:
            missing.append({"target": target_id, "reason": str(error)})
    snapshot.assert_unchanged()
    _assert_reads(observations)
    return {"schema_version": 1, "repository": REPOSITORY, "verified_at": now,
            "release_manifest_sha256": snapshot.manifest_hash, "bundle_sha256": snapshot.fingerprint,
            "hardware_profile_sha256": profile_hash, "trust_policy_sha256": trust_hash,
            "bundle_files_checked": len(snapshot.rows), "attestation_gate_passed": not missing,
            "release_gate_passed": not missing and not artifact_blockers,
            "checks": results, "blocked": missing + [{"target": "artifact:" + row["id"], "reason": row["reason"]} for row in artifact_blockers],
            "artifact_blockers": artifact_blockers, "hardware_execution_verified": False,
            "meaning": "Signature and evidence-integrity verification of reviewer attestations; this verifier does not execute or prove physical tests, source completeness or medical review.",
            "public_release_approved": False, "promotion_performed": False}


def write_new(path, value):
    """Publish complete JSON atomically; refuse existing files and all symlinks."""
    path = _absolute(path)
    data = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    if len(data) > MAX_JSON:
        raise EvidenceError("Output metadata exceeds its size limit")
    with _directory(path.parent) as parent:
        temporary = ".release-evidence-" + secrets.token_hex(16)
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        created = os.fstat(descriptor)
        published = False
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            # link() atomically fails if the destination already exists. The
            # temporary hard link is removed before the durable directory sync.
            os.link(temporary, path.name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
            published = True
            os.unlink(temporary, dir_fd=parent)
            os.fsync(parent)
            actual_path, actual = regular(path)
            if (actual.st_dev, actual.st_ino) != (created.st_dev, created.st_ino):
                raise EvidenceError("Output destination changed during publication")
            return actual_path
        except BaseException:
            if published:
                with contextlib.suppress(FileNotFoundError):
                    current = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
                    if (current.st_dev, current.st_ino) == (created.st_dev, created.st_ino):
                        os.unlink(path.name, dir_fd=parent)
            raise
        finally:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(temporary, dir_fd=parent)


def _outside_output(bundle, output):
    output = _absolute(output)
    if output.is_relative_to(_absolute(bundle)):
        raise EvidenceError("Write attestations and reports outside the immutable release bundle")
    with _directory(output.parent) as parent:
        try:
            os.stat(output.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return output
    raise EvidenceError("Output already exists; choose a new filename")


def sign_attestation(bundle, evidence, attestation, private, *, profiles=None, password=None):
    bundle, evidence = _independent(bundle, evidence)
    if _absolute(attestation).is_relative_to(bundle) or _absolute(private).is_relative_to(bundle):
        raise EvidenceError("Attestations and signing keys must remain outside the release bundle")
    observations = {}
    snapshot, _profile_data, profile_hash, targets = _context(bundle, profiles, observations)
    record, _ = _read_json(attestation, observations)
    expected = _expected(snapshot, profile_hash, targets, record.get("kind"), record.get("target"))
    _claim(record, expected, evidence, now=_now(), built_at=_timestamp(snapshot.release["built_at"]), observations=observations)
    if record["kind"] == "release" and _artifact_blockers(snapshot):
        raise EvidenceError("Corresponding sources are blocked; a passing release review cannot be signed")
    pem, _key_hash, permissions = _measure(private, content=True, maximum=16384, observations=observations)
    if permissions.st_uid != os.getuid() or permissions.st_mode & 0o077 or not pem.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----\n"):
        raise EvidenceError("Use an owner-only encrypted PKCS8 Ed25519 private key")
    password = getpass.getpass("Reviewer signing-key passphrase: ") if password is None else password
    if not isinstance(password, str) or not password:
        raise EvidenceError("A signing-key passphrase is required")
    key = serialization.load_pem_private_key(pem, password=password.encode())
    if not isinstance(key, Ed25519PrivateKey):
        raise EvidenceError("An encrypted Ed25519 reviewer key is required")
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    result = {"signed": record, "signatures": [{"key_id": hashlib.sha256(raw).hexdigest(),
               "signature": base64.b64encode(key.sign(canonical(record))).decode()}]}
    snapshot.assert_unchanged()
    _assert_reads(observations)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    draft = commands.add_parser("template")
    draft.add_argument("--kind", choices=("hardware", "release"), required=True)
    draft.add_argument("--target")
    check = commands.add_parser("verify")
    check.add_argument("--evidence", type=Path, required=True)
    check.add_argument("--trust", type=Path, default=ROOT / "profiles/release-trust.json")
    sign = commands.add_parser("sign")
    sign.add_argument("--evidence", type=Path, required=True)
    sign.add_argument("--attestation", type=Path, required=True)
    sign.add_argument("--private", type=Path, required=True)
    for command in (draft, check, sign):
        command.add_argument("--bundle", type=Path, required=True)
        command.add_argument("--profiles", type=Path, default=ROOT / "profiles/hardware-targets.json")
        command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        _outside_output(args.bundle, args.output)
        if args.action == "template":
            result = template(args.bundle, args.kind, args.target, profiles=args.profiles)
        elif args.action == "verify":
            result = verify(args.bundle, args.evidence, args.trust, profiles=args.profiles)
        else:
            result = sign_attestation(args.bundle, args.evidence, args.attestation, args.private, profiles=args.profiles)
        write_new(args.output, result)
        print(json.dumps({"output": str(args.output), "release_gate_passed": result.get("release_gate_passed", False),
                          "promotion_performed": False}))
        return 2 if args.action == "verify" and not result["release_gate_passed"] else 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError, UnsupportedAlgorithm) as error:
        print("Release evidence: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
