#!/usr/bin/env python3
"""Prepare an unsigned, reviewable update bundle from actual component packages."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def prepare(packages, output, *, channel, sequence, valid_days=30, selected=None, source_root=ROOT, issued_at=None):
    spec = importlib.util.spec_from_file_location("offlinewerk_catalog_packages", Path(source_root) / "scripts/build-components.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    package_set = tool.validate_package_set(packages, source_root)
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", channel) or type(sequence) is not int or sequence < 1 or not 1 <= valid_days <= 366:
        raise ValueError("Choose a valid channel, positive sequence and validity of at most 366 days.")
    issued_at = int(time.time()) if issued_at is None else issued_at
    if type(issued_at) is not int or issued_at < 0:
        raise ValueError("The catalog issue time must be a nonnegative epoch timestamp.")
    by_id = {item["id"]: item for item in package_set["packages"]}
    selected = set(by_id) if selected is None else set(selected)
    if not selected or not selected <= set(by_id):
        raise ValueError("Select one or more declared component IDs.")
    ordered, visiting = [], set()

    def visit(component_id):
        if component_id in ordered:
            return
        if component_id in visiting:
            raise ValueError("The selected component dependency graph contains a cycle.")
        visiting.add(component_id)
        for dependency in by_id[component_id]["manifest"]["dependencies"]:
            if dependency["id"] in selected:
                visit(dependency["id"])
        visiting.remove(component_id)
        ordered.append(component_id)

    for component_id in sorted(selected):
        visit(component_id)
    components = []
    for component_id in ordered:
        item = by_id[component_id]
        manifest = item["manifest"]
        component = {key: manifest[key] for key in ("id", "type", "package", "version", "app_id", "base", "architectures", "source", "dependencies", "migration")}
        # Installed inventory is descriptive; M3 transport uses numeric pairs.
        for name in ("core_api", "data_layout"):
            component[name] = [manifest[name]["min"], manifest[name]["max"]]
        component["state_schema"] = {name: [manifest["state_schema"][name]["min"], manifest["state_schema"][name]["max"]] for name in ("read", "write")}
        component["state_schema"]["after"] = manifest["state_schema"]["after"]
        component["artifact"] = {"file": item["file"], "sha256": item["sha256"], "bytes": item["bytes"]}
        component["requires_capabilities"] = ["sqlite-app-state-v1", "data-layout-v2", "ed25519-components-v1"]
        components.append(component)
    catalog = {"schema_version": 1, "repository": "mauricehuschke/OfflineWerk", "channel": channel,
               "sequence": sequence, "issued_at": issued_at, "expires_at": issued_at + valid_days * 86400,
               "components": components, "revoked": []}
    # Exercise the actual compatibility checks for every emitted component.
    # A partial bundle assumes unselected dependencies already installed at
    # the declared package-set versions; activation independently checks them.
    sys.path.insert(0, str(Path(source_root) / "src"))
    from offlinewerk.components import compatible
    installed = {name: {"version": value["version"]} for name, value in by_id.items() if name not in selected}
    for component in components:
        compatible(component, installed, arch="amd64")
        compatible(component, installed, arch="arm64")
        installed[component["id"]] = component
    output, packages = Path(output).absolute(), Path(packages).absolute()
    if output != output.resolve() or output.exists():
        raise ValueError("Use a new bundle directory; existing data is preserved.")
    output.mkdir(parents=True)
    for component in components:
        shutil.copyfile(packages / component["artifact"]["file"], output / component["artifact"]["file"])
    shutil.copyfile(packages / package_set["source"]["archive"], output / package_set["source"]["archive"])
    shutil.copyfile(Path(source_root) / "LICENSE", output / "OfflineWerk-LICENSE")
    (output / "catalog.unsigned.json").write_text(json.dumps(catalog, sort_keys=True, indent=2) + "\n")
    return {"schema_version": 1, "status": "unsigned-review-required", "components": ordered,
            "unsigned_catalog": str(output / "catalog.unsigned.json"), "activation_ready": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--channel", required=True)
    parser.add_argument("--sequence", type=int, required=True)
    parser.add_argument("--valid-days", type=int, default=30)
    parser.add_argument("--component", action="append")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(prepare(args.packages, args.output, channel=args.channel, sequence=args.sequence,
                                 valid_days=args.valid_days, selected=args.component), indent=2))
        return 0
    except (OSError, ValueError) as error:
        print("OfflineWerk unsigned component bundle: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
