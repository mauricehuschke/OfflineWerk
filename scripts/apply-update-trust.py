#!/usr/bin/env python3
"""Enroll an explicitly selected public update policy into a new image.

This never generates a signing key, downloads trust from a feed, changes the
build host, or changes an installed user's policy from a package postinst.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys

REPOSITORY = "mauricehuschke/OfflineWerk"
POLICY_PATH = "/etc/offlinewerk/components-trust.json"
RECEIPT_PATH = "/usr/share/offlinewerk/build/update-trust.json"
MAX_POLICY = 64 * 1024
ID = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field in update trust policy: " + key)
        result[key] = value
    return result


def validate_policy(value, *, require_keys=True):
    if (not isinstance(value, dict)
            or set(value) != {"schema_version", "repository", "keys", "revoked_key_ids"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["repository"] != REPOSITORY
            or not isinstance(value["keys"], list) or len(value["keys"]) > 64
            or not isinstance(value["revoked_key_ids"], list) or len(value["revoked_key_ids"]) > 1024):
        raise ValueError("Expected a public-only OfflineWerk component trust policy.")
    revoked = value["revoked_key_ids"]
    if any(not isinstance(item, str) or not DIGEST.fullmatch(item) for item in revoked) or len(set(revoked)) != len(revoked):
        raise ValueError("Invalid or duplicated revoked key fingerprint.")
    seen = set()
    for key in value["keys"]:
        if not isinstance(key, dict) or set(key) != {"id", "public_key", "roles", "components"}:
            raise ValueError("Only public signing-key identity, roles and component scopes are allowed.")
        try:
            raw = base64.b64decode(key["public_key"], validate=True)
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid Ed25519 public key.") from error
        fingerprint = hashlib.sha256(raw).hexdigest()
        if len(raw) != 32 or key["id"] != fingerprint or fingerprint in seen:
            raise ValueError("Public key fingerprint does not match or is duplicated.")
        roles, components = key["roles"], key["components"]
        if (not isinstance(roles, list) or not roles
                or any(not isinstance(role, str) or role not in {"code", "content"} for role in roles)
                or len(set(roles)) != len(roles)
                or not isinstance(components, list) or not components or len(components) > 256
                or any(not isinstance(item, str) or (item != "*" and not ID.fullmatch(item)) for item in components)
                or len(set(components)) != len(components)):
            raise ValueError("Signing-key roles and component scopes must be explicit and valid.")
        seen.add(fingerprint)
    if require_keys and not (seen - set(revoked)):
        raise ValueError("The selected policy needs at least one non-revoked public signing key.")
    return value


def load_policy(path, *, require_keys=True):
    path = Path(path).absolute()
    if path != path.resolve(strict=True):
        raise ValueError("The public trust input must not traverse symlinks.")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or not 1 <= info.st_size <= MAX_POLICY:
            raise ValueError("The public trust input must be a regular file of at most 64 KiB.")
        raw = handle.read(MAX_POLICY + 1)
    if len(raw) > MAX_POLICY:
        raise ValueError("The public trust input exceeds 64 KiB.")
    value = json.loads(raw, object_pairs_hook=no_duplicates)
    return validate_policy(value, require_keys=require_keys)


def boundary_module():
    path = Path(__file__).with_name("apply-image-branding.py")
    spec = importlib.util.spec_from_file_location("offlinewerk_trust_image_boundary", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configure(root, target, policy=None, *, context=None, apply=False):
    root = Path(root).absolute()
    if root != root.resolve(strict=True):
        raise ValueError("An image root must not traverse symlinks.")
    boundary = boundary_module()
    boundary.validate_context(root, target, context)
    base = boundary.checked_path(root, "/etc/os-release", leaf_symlink=True)
    boundary.validate_base(boundary.parse_os_release(base.read_text()), target)
    destination = boundary.checked_path(root, POLICY_PATH)
    # With no supplied policy, preserve any image-local policy already selected.
    # An empty development image stays explicitly unconfigured.
    if policy is not None:
        value = load_policy(policy)
    elif destination.exists():
        value = load_policy(destination, require_keys=False)
    else:
        value = {"schema_version": 1, "repository": REPOSITORY, "keys": [], "revoked_key_ids": []}
    payload = canonical(value)
    active = [key for key in value["keys"] if key["id"] not in value["revoked_key_ids"]]
    receipt = {"schema_version": 1, "product": "OfflineWerk OS", "target": target,
               "scope": "image-configuration-only", "policy_path": POLICY_PATH,
               "status": "configured" if active else "unconfigured",
               "policy_sha256": hashlib.sha256(payload).hexdigest(),
               "policy": value, "active_key_ids": [key["id"] for key in active],
               "repository": REPOSITORY, "default_channel": "stable",
               "public_keys_only": True, "private_key_included": False,
               "publisher_identity_independently_verified": False,
               "runtime_update_validated": False, "hardware_validated": False}
    if apply:
        boundary.atomic_write(destination, payload)
        boundary.atomic_write(boundary.checked_path(root, RECEIPT_PATH), canonical(receipt))
    return receipt


def verify_receipt(path, target):
    path = Path(path).absolute()
    if path != path.resolve(strict=True) or not path.is_file() or path.stat().st_size > MAX_POLICY * 2:
        raise ValueError("An image update-trust receipt must be a bounded regular file.")
    receipt = json.loads(path.read_bytes(), object_pairs_hook=no_duplicates)
    if not isinstance(receipt, dict):
        raise ValueError("Invalid image update-trust receipt.")
    policy = validate_policy(receipt.get("policy"), require_keys=False)
    active = [key["id"] for key in policy["keys"] if key["id"] not in policy["revoked_key_ids"]]
    if (target not in {"pc-amd64", "raspberrypi-arm64"}
            or receipt.get("schema_version") != 1 or receipt.get("product") != "OfflineWerk OS"
            or receipt.get("target") != target or receipt.get("scope") != "image-configuration-only"
            or receipt.get("repository") != REPOSITORY or receipt.get("policy_path") != POLICY_PATH
            or receipt.get("policy_sha256") != hashlib.sha256(canonical(policy)).hexdigest()
            or receipt.get("active_key_ids") != active
            or receipt.get("status") != ("configured" if active else "unconfigured")
            or receipt.get("default_channel") != "stable"
            or receipt.get("public_keys_only") is not True
            or any(receipt.get(field) is not False for field in ("private_key_included", "publisher_identity_independently_verified", "runtime_update_validated", "hardware_validated"))):
        raise ValueError("Image update trust is inconsistent or claims unperformed acceptance.")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/"))
    parser.add_argument("--target", required=True, choices=("pc-amd64", "raspberrypi-arm64"))
    parser.add_argument("--policy", type=Path, help="explicitly verified public-only update policy")
    parser.add_argument("--image-context", choices=("live-build", "systemd-nspawn"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(configure(args.root, args.target, args.policy, context=args.image_context, apply=args.apply), indent=2))
        return 0
    except (OSError, ValueError, TypeError) as error:
        print("OfflineWerk image update trust: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
