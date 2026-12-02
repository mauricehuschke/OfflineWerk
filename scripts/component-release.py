#!/usr/bin/python3 -I
"""Offline signing and explicit administrator trust enrollment for OfflineWerk."""
import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

try:
    from offlinewerk.components import TRUST_PATH, REPOSITORY, _host_json, canonical, decode, read_regular, verify_envelope
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from offlinewerk.components import TRUST_PATH, REPOSITORY, _host_json, canonical, decode, read_regular, verify_envelope
from offlinewerk.errors import OfflineError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def write_new(path, data, mode=0o600):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def key_record(public):
    raw = public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return {"id": hashlib.sha256(raw).hexdigest(), "public_key": base64.b64encode(raw).decode()}


def secret_file(path):
    """Read an explicitly selected owner-only secret, never a command argument."""
    path = Path(path).absolute()
    info = path.lstat()
    if path != path.resolve() or not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise OfflineError("Secret files must be regular, owned by this user and mode 0600 or stricter.", "unsafe_secret")
    return read_regular(path)


def passphrase(path=None, *, creating=False):
    if path is not None:
        value = secret_file(path).rstrip(b"\r\n")
        if not value:
            raise OfflineError("The passphrase file is empty.")
    else:
        value = getpass.getpass("New signing-key passphrase: " if creating else "Signing-key passphrase: ").encode()
        if creating and value != getpass.getpass("Repeat passphrase: ").encode():
            raise OfflineError("The passphrases do not match.")
    if creating and len(value) < 12:
        raise OfflineError("Use a passphrase with at least 12 bytes.")
    return value


def validate_policy(trust):
    """Validate the public image/host trust format without inventing authority."""
    if (not isinstance(trust, dict) or set(trust) != {"schema_version", "repository", "keys", "revoked_key_ids"}
            or trust["schema_version"] != 1 or trust["repository"] != REPOSITORY
            or not isinstance(trust["keys"], list) or not 1 <= len(trust["keys"]) <= 64
            or not isinstance(trust["revoked_key_ids"], list)):
        raise OfflineError("A nonempty public-only OfflineWerk signing policy is required.", "unsafe_trust")
    ids = set()
    from offlinewerk.storage import identifier
    for key in trust["keys"]:
        if not isinstance(key, dict) or set(key) != {"id", "public_key", "roles", "components"}:
            raise OfflineError("Trust records must contain public key, fingerprint, roles and component scope only.", "unsafe_trust")
        raw = base64.b64decode(key["public_key"], validate=True)
        if len(raw) != 32 or hashlib.sha256(raw).hexdigest() != key["id"] or key["id"] in ids:
            raise OfflineError("An enrolled public-key fingerprint is invalid or duplicated.", "unsafe_trust")
        if (not isinstance(key["roles"], list) or not key["roles"] or len(set(key["roles"])) != len(key["roles"])
                or not set(key["roles"]) <= {"code", "content"}
                or not isinstance(key["components"], list) or not key["components"]
                or len(set(key["components"])) != len(key["components"])):
            raise OfflineError("Invalid signing role or component scope.", "unsafe_trust")
        for component in key["components"]:
            if component != "*":
                identifier(component)
        ids.add(key["id"])
    revoked = trust["revoked_key_ids"]
    if len(set(revoked)) != len(revoked) or not all(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) for value in revoked):
        raise OfflineError("Invalid revoked-key fingerprints.", "unsafe_trust")
    if not ids - set(revoked):
        raise OfflineError("At least one non-revoked public signing key is required.", "unsafe_trust")
    return trust


def public_policy(public_file, fingerprint, roles, components, *, existing=None):
    record = decode(read_regular(Path(public_file).absolute()))
    if not isinstance(record, dict) or set(record) != {"id", "public_key"}:
        raise OfflineError("Supply the public record, never a private signing key.", "unsafe_trust")
    raw = base64.b64decode(record["public_key"], validate=True)
    if len(raw) != 32 or hashlib.sha256(raw).hexdigest() != fingerprint or record["id"] != fingerprint:
        raise OfflineError("The independently obtained fingerprint does not match the public key.")
    trust = decode(read_regular(Path(existing).absolute())) if existing else {"schema_version": 1, "repository": REPOSITORY, "keys": [], "revoked_key_ids": []}
    if existing:
        validate_policy(trust)
    if any(key["id"] == fingerprint for key in trust["keys"]) or fingerprint in trust["revoked_key_ids"]:
        raise OfflineError("An existing/revoked key cannot be silently re-enrolled or gain authority.")
    trust["keys"].append({**record, "roles": sorted(set(roles)), "components": sorted(set(components))})
    return validate_policy(trust)


def sign_catalog(catalog_file, private_file, password, output):
    key = serialization.load_pem_private_key(secret_file(private_file), password=password)
    if not isinstance(key, Ed25519PrivateKey):
        raise OfflineError("Only encrypted Ed25519 signing keys are supported.")
    catalog = decode(read_regular(Path(catalog_file).absolute()))
    envelope = catalog if isinstance(catalog, dict) and "signed" in catalog else {"signed": catalog, "signatures": []}
    public = key_record(key.public_key())
    signature = {"key_id": public["id"], "signature": base64.b64encode(key.sign(canonical(envelope["signed"]))).decode()}
    envelope["signatures"] = [s for s in envelope["signatures"] if s.get("key_id") != public["id"]] + [signature]
    verify_envelope(envelope, {"keys": [{**public, "roles": ["code", "content"], "components": ["*"]}], "revoked_key_ids": []})
    write_new(output, canonical(envelope) + b"\n", 0o644)
    return {"signed": str(output), "fingerprint": public["id"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description="OfflineWerk release signing and explicit host trust enrollment")
    commands = parser.add_subparsers(dest="action", required=True)
    generate = commands.add_parser("keygen")
    generate.add_argument("--private", type=Path, required=True)
    generate.add_argument("--public", type=Path, required=True)
    generate.add_argument("--passphrase-file", type=Path)
    sign = commands.add_parser("sign")
    sign.add_argument("--catalog", type=Path, required=True)
    sign.add_argument("--private", type=Path, required=True)
    sign.add_argument("--output", type=Path, required=True)
    sign.add_argument("--passphrase-file", type=Path)
    policy = commands.add_parser("trust-policy", help="Create a public-only policy for an image builder")
    policy.add_argument("--public", type=Path, required=True)
    policy.add_argument("--fingerprint", required=True)
    policy.add_argument("--role", choices=("code", "content"), action="append", required=True)
    policy.add_argument("--component", action="append", required=True)
    policy.add_argument("--existing", type=Path)
    policy.add_argument("--output", type=Path, required=True)
    enroll = commands.add_parser("enroll")
    enroll.add_argument("--public", type=Path, required=True)
    enroll.add_argument("--fingerprint", required=True)
    enroll.add_argument("--role", choices=("code", "content"), action="append", required=True)
    enroll.add_argument("--component", action="append", required=True)
    revoke = commands.add_parser("revoke")
    revoke.add_argument("--fingerprint", required=True)
    args = parser.parse_args(argv)
    if args.action == "keygen":
        password = passphrase(args.passphrase_file, creating=True)
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(password))
        record = key_record(key.public_key())
        write_new(args.private, pem)
        write_new(args.public, canonical(record) + b"\n", 0o644)
        print(json.dumps({"fingerprint": record["id"], "public_file": str(args.public)}))
    elif args.action == "sign":
        print(json.dumps(sign_catalog(args.catalog, args.private, passphrase(args.passphrase_file), args.output)))
    elif args.action == "trust-policy":
        trust = public_policy(args.public, args.fingerprint, args.role, args.component, existing=args.existing)
        write_new(args.output, canonical(trust) + b"\n", 0o644)
        print(json.dumps({"policy": str(args.output), "keys": [key["id"] for key in trust["keys"]], "private_key_included": False}))
    else:
        if os.getuid() != 0:
            raise OfflineError("Trust enrollment and revocation require an administrator.", "authorization_required")
        trust = decode(read_regular(TRUST_PATH)) if TRUST_PATH.exists() else {"schema_version": 1, "repository": REPOSITORY, "keys": [], "revoked_key_ids": []}
        if trust.get("schema_version") != 1 or trust.get("repository") != REPOSITORY:
            raise OfflineError("Existing trust configuration is unsupported.")
        if args.action == "enroll":
            record = decode(read_regular(args.public.absolute()))
            raw = base64.b64decode(record["public_key"], validate=True)
            if len(raw) != 32 or hashlib.sha256(raw).hexdigest() != args.fingerprint or record.get("id") != args.fingerprint:
                raise OfflineError("The independently obtained fingerprint does not match the public key.")
            from offlinewerk.storage import identifier
            for component in args.component:
                if component != "*":
                    identifier(component)
            if any(k["id"] == args.fingerprint for k in trust["keys"]):
                raise OfflineError("This key is already enrolled; do not silently expand its authority.")
            trust["keys"].append({"id": args.fingerprint, "public_key": record["public_key"], "roles": sorted(set(args.role)), "components": sorted(set(args.component))})
        else:
            if not any(k["id"] == args.fingerprint for k in trust["keys"]):
                raise OfflineError("No enrolled key has this fingerprint.")
            if args.fingerprint not in trust["revoked_key_ids"]:
                trust["revoked_key_ids"].append(args.fingerprint)
        _host_json(TRUST_PATH, trust)
        print(json.dumps({"ok": True, "action": args.action, "fingerprint": args.fingerprint}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OfflineError, OSError, ValueError, KeyError, TypeError) as error:
        print("OfflineWerk: " + str(error), file=sys.stderr)
        raise SystemExit(1)
