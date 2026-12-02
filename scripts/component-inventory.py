#!/usr/bin/env python3
"""Verify installed component bytes against dpkg and emit an image-build receipt."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(data)
    return value.hexdigest()


def safe_path(root, relative):
    path = Path(relative)
    if path.is_absolute():
        path = Path(*path.parts[1:])
    if ".." in path.parts or not path.parts:
        raise ValueError("Invalid installed component path.")
    target = root / path
    if any(item.is_symlink() for item in (target, *target.parents)):
        raise ValueError("Installed component paths must not traverse symlinks.")
    return target


def package_inventory(raw):
    packages = {}
    for line in raw.splitlines():
        fields = line.split("\t")
        if len(fields) != 6:
            raise ValueError("Expected the six-field exact installed dpkg inventory.")
        state, package, version, architecture, source, source_version = fields
        if state != "installed":
            continue
        package = package.split(":", 1)[0]
        if package in packages:
            # Multiarch duplicates may exist among upstream packages; only
            # OfflineWerk's Architecture: all package identities are unique.
            if package.startswith("offlinewerk"):
                raise ValueError("Duplicate installed OfflineWerk package identity.")
            continue
        packages[package] = {"package": package, "version": version, "architecture": architecture,
                             "source_package": source or package, "source_version": source_version or version}
    return packages


def collect(root=Path("/"), *, raw_packages=None):
    root = Path(root).absolute()
    declaration = safe_path(root, "usr/share/offlinewerk/profiles/component-packages.json")
    profile = json.loads(declaration.read_text())
    if profile.get("schema_version") != 1:
        raise ValueError("Unsupported installed package profile.")
    if raw_packages is None:
        command = ["/usr/bin/dpkg-query"]
        if root != Path("/"):
            command += ["--admindir=" + str(safe_path(root, "var/lib/dpkg"))]
        command += ["-W", "-f=${db:Status-Status}\t${binary:Package}\t${Version}\t${Architecture}\t${source:Package}\t${source:Version}\n"]
        raw_packages = subprocess.check_output(command, text=True, timeout=60)
    packages = package_inventory(raw_packages)
    entries, owners = [], set()
    for component in profile["components"]:
        path = safe_path(root, "usr/share/offlinewerk/components/" + component["id"] + ".json")
        if not path.is_file():
            raise ValueError("A required installed component manifest is missing: " + component["id"])
        manifest = json.loads(path.read_text())
        installed = packages.get(component["package"], {})
        if (manifest.get("schema_version") != 1 or any(manifest.get(key) != component[key] for key in ("id", "type", "package", "version", "app_id"))
                or installed.get("version") != component["version"] or installed.get("architecture") != "all"
                or installed.get("source_package") != "offlinewerk"
                or installed.get("source_version") != manifest.get("source", {}).get("source_version")):
            raise ValueError("Installed component manifest, profile and dpkg identity disagree: " + component["id"])
        overrides = []
        for entry in manifest.get("files", []):
            target = safe_path(root, entry.get("path", ""))
            if entry["path"] in owners or not target.is_file():
                raise ValueError("Installed component bytes are missing, changed or multiply owned: " + str(entry.get("path")))
            actual_hash, actual_bytes = digest(target), target.stat().st_size
            if actual_bytes != entry.get("bytes") or actual_hash != entry.get("sha256"):
                # The only image-selected package conffile exception is the
                # public update policy, independently validated and recorded.
                # Executable bytes and every other file retain exact matching.
                if entry["path"] != "/etc/offlinewerk/components-trust.json" or component["id"] != "core":
                    raise ValueError("Installed component bytes changed: " + entry["path"])
                spec = importlib.util.spec_from_file_location("inventory_update_trust", Path(__file__).with_name("apply-update-trust.py"))
                trust = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(trust)
                receipt_path = safe_path(root, trust.RECEIPT_PATH)
                receipt_value = json.loads(receipt_path.read_text())
                receipt = trust.verify_receipt(receipt_path, receipt_value.get("target"))
                policy = trust.load_policy(target, require_keys=False)
                if actual_hash != receipt["policy_sha256"] or policy != receipt["policy"]:
                    raise ValueError("The installed public policy differs from its image receipt.")
                overrides.append({"path": entry["path"], "bytes": actual_bytes, "sha256": actual_hash,
                                  "packaged_sha256": entry["sha256"], "receipt_sha256": digest(receipt_path)})
            owners.add(entry["path"])
        if not manifest.get("files"):
            raise ValueError("An installed component has no file inventory.")
        entries.append({"manifest": manifest, "manifest_sha256": digest(path), "dpkg": installed,
                        "configuration_overrides": overrides})
    if {entry["manifest"]["id"] for entry in entries} != set(profile["required_image_components"]):
        raise ValueError("The complete image component set was not installed.")
    return {"schema_version": 1, "complete": True, "scope": "image-installed-files-and-dpkg",
            "profile_sha256": digest(declaration), "required_image_components": profile["required_image_components"],
            "components": entries, "runtime_validated": False, "hardware_validated": False}


def verify_receipt(value, profile):
    """Validate the structure/identities before exporting an image receipt.

    File verification occurred inside collect(); this function does not claim
    to mount, boot or repeat physical checks of the exported image.
    """
    if (value.get("schema_version") != 1 or value.get("complete") is not True
            or value.get("scope") != "image-installed-files-and-dpkg"
            or value.get("runtime_validated") is not False or value.get("hardware_validated") is not False):
        raise ValueError("Installed component receipt is absent or not a build receipt.")
    expected = {entry["id"]: entry for entry in profile["components"]}
    seen = set()
    for entry in value.get("components", []):
        manifest = entry.get("manifest", {})
        component_id = manifest.get("id")
        if component_id not in expected or component_id in seen:
            raise ValueError("Unexpected or duplicate installed component receipt.")
        component = expected[component_id]
        if (any(manifest.get(key) != component[key] for key in ("package", "version", "type", "app_id"))
                or entry.get("dpkg", {}).get("package") != component["package"]
                or entry.get("dpkg", {}).get("version") != component["version"]
                or entry.get("dpkg", {}).get("source_package") != "offlinewerk"
                or not re.fullmatch(r"[a-f0-9]{64}", entry.get("manifest_sha256", ""))):
            raise ValueError("Component receipt does not match the reviewed package declaration.")
        overrides = entry.get("configuration_overrides", [])
        if not isinstance(overrides, list) or len(overrides) > 1:
            raise ValueError("Invalid image configuration override list.")
        for override in overrides:
            original = next((item for item in manifest.get("files", []) if item["path"] == override.get("path")), {})
            if (component_id != "core" or override.get("path") != "/etc/offlinewerk/components-trust.json"
                    or not original or override.get("packaged_sha256") != original["sha256"]
                    or type(override.get("bytes")) is not int or not 1 <= override["bytes"] <= 65536
                    or any(not isinstance(override.get(field), str) or not re.fullmatch(r"[a-f0-9]{64}", override[field]) for field in ("sha256", "receipt_sha256"))):
                raise ValueError("Only the separately verified public update policy may differ from packaged bytes.")
        seen.add(component_id)
    if seen != set(profile["required_image_components"]) or set(value.get("required_image_components", [])) != seen:
        raise ValueError("Installed component receipt is incomplete.")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        receipt = collect(args.root)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
        print(args.output)
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("OfflineWerk installed component verification: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
