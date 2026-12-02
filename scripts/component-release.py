#!/usr/bin/python3 -I
"""Offline signing and explicit administrator trust enrollment for OfflineWerk."""
import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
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


def main(argv=None):
    parser = argparse.ArgumentParser(description="OfflineWerk release signing and explicit host trust enrollment")
    commands = parser.add_subparsers(dest="action", required=True)
    generate = commands.add_parser("keygen")
    generate.add_argument("--private", type=Path, required=True)
    generate.add_argument("--public", type=Path, required=True)
    sign = commands.add_parser("sign")
    sign.add_argument("--catalog", type=Path, required=True)
    sign.add_argument("--private", type=Path, required=True)
    sign.add_argument("--output", type=Path, required=True)
    enroll = commands.add_parser("enroll")
    enroll.add_argument("--public", type=Path, required=True)
    enroll.add_argument("--fingerprint", required=True)
    enroll.add_argument("--role", choices=("code", "content"), action="append", required=True)
    enroll.add_argument("--component", action="append", required=True)
    revoke = commands.add_parser("revoke")
    revoke.add_argument("--fingerprint", required=True)
    args = parser.parse_args(argv)
    if args.action == "keygen":
        password = getpass.getpass("New signing-key passphrase: ")
        if len(password) < 12 or password != getpass.getpass("Repeat passphrase: "):
            raise OfflineError("Use a matching passphrase with at least 12 characters.")
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(password.encode()))
        record = key_record(key.public_key())
        write_new(args.private, pem)
        write_new(args.public, canonical(record) + b"\n", 0o644)
        print(json.dumps({"fingerprint": record["id"], "public_file": str(args.public)}))
    elif args.action == "sign":
        password = getpass.getpass("Signing-key passphrase: ").encode()
        key = serialization.load_pem_private_key(read_regular(args.private.absolute()), password=password)
        if not isinstance(key, Ed25519PrivateKey):
            raise OfflineError("Only Ed25519 signing keys are supported.")
        catalog = decode(read_regular(args.catalog.absolute()))
        envelope = catalog if isinstance(catalog, dict) and "signed" in catalog else {"signed": catalog, "signatures": []}
        public = key_record(key.public_key())
        signature = {"key_id": public["id"], "signature": base64.b64encode(key.sign(canonical(envelope["signed"]))).decode()}
        envelope["signatures"] = [s for s in envelope["signatures"] if s.get("key_id") != public["id"]] + [signature]
        # Validate structure and signature using a temporary local authoring scope.
        verify_envelope(envelope, {"keys": [{**public, "roles": ["code", "content"], "components": ["*"]}], "revoked_key_ids": []})
        write_new(args.output, canonical(envelope) + b"\n", 0o644)
        print(json.dumps({"signed": str(args.output), "fingerprint": public["id"]}))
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
    except (OfflineError, OSError, ValueError, KeyError) as error:
        print("OfflineWerk: " + str(error), file=sys.stderr)
        raise SystemExit(1)
