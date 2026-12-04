#!/usr/bin/env python3
"""Build disjoint, independently versioned OfflineWerk Debian packages.

No package is installed, no credential is read and no network request is made.
The complete source snapshot and its receipt accompany every package set.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOTS = ("README.md", "README.de.md", "AGENTS.md", "AGENTS.de.md", "LICENSE", "pyproject.toml", "src", "artwork", "catalogs", "profiles", "docs", "scripts", "packaging", "live", "tests", "docker", "docker-compose.build.yml", ".dockerignore", ".gitattributes", ".gitignore")
VERSION = re.compile(r"[0-9][0-9A-Za-z.+~:-]*\Z")
IDENTIFIER = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
INSTALLED_SCRIPTS = {"apply-image-branding.py", "component-release.py", "apply-memory-policy.py", "apply-update-trust.py", "component-inventory.py", "runtime-source-bundle.py", "accept-installed.py"}


def load_script(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as source:
        for data in iter(lambda: source.read(1024 * 1024), b""):
            value.update(data)
    return value.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def core_version(root):
    for node in ast.parse((root / "src/offlinewerk/__init__.py").read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(name, ast.Name) and name.id == "__version__" for name in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, str) and VERSION.fullmatch(value):
                return value
    raise ValueError("The core package version is missing or invalid.")


def profile(root):
    path = root / "profiles/component-packages.json"
    value = json.loads(path.read_text())
    if value.get("schema_version") != 1 or value.get("source_package") != "offlinewerk":
        raise ValueError("Unsupported component package declaration.")
    ids, packages = set(), set()
    for component in value.get("components", []):
        component_id = component.get("id", "")
        kind = component.get("type")
        expected = "offlinewerk" if kind == "core" else "offlinewerk-" + ("app-" if kind == "application" else "connector-") + component_id
        if (not IDENTIFIER.fullmatch(component_id) or kind not in {"core", "application", "connector"}
                or component_id in ids or component.get("package") != expected or expected in packages
                or not VERSION.fullmatch(component.get("version", ""))):
            raise ValueError("Invalid, duplicate or unassigned component package identity.")
        if component.get("migration", "none") not in {"none", "app-state-index-v1"}:
            raise ValueError("Only fixed packaged state migrations may be declared.")
        ids.add(component_id)
        packages.add(expected)
    if ids != set(value.get("required_image_components", [])) or "core" not in ids:
        raise ValueError("Every declared component must be included in the complete image package set.")
    for component in value["components"]:
        if not set(component.get("components", [])) <= ids - {component["id"]}:
            raise ValueError("Unknown/self-referential component dependency.")
        for pattern in component.get("files", []) + component.get("required", []):
            if pattern.startswith("/") or ".." in Path(pattern).parts or "\\" in pattern:
                raise ValueError("Package source patterns must stay inside the checkout.")
    core = next(item for item in value["components"] if item["id"] == "core")
    if core["version"] != core_version(root):
        raise ValueError("The core profile and Python core version disagree.")
    return value


def source_files(root):
    files = []
    for name in SOURCE_ROOTS:
        source = root / name
        paths = sorted(source.rglob("*")) if source.is_dir() else [source]
        for path in paths:
            if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            if path.is_symlink():
                raise ValueError(f"Source snapshots reject symbolic links: {path.relative_to(root)}")
            if path.is_file():
                files.append(path)
            elif path.exists() and not path.is_dir():
                raise ValueError("Source snapshot contains a non-regular file.")
    return files


def snapshot_source(root, output, epoch):
    archive_path = output / "offlinewerk-components-source.tar.xz"
    files = source_files(root)
    inventory = [{"path": path.relative_to(root).as_posix(), "sha256": digest(path), "bytes": path.stat().st_size,
                  "mode": 0o755 if path.stat().st_mode & 0o111 else 0o644} for path in files]
    with tarfile.open(archive_path, "w:xz", format=tarfile.PAX_FORMAT) as archive:
        for path, entry in zip(files, inventory):
            info = archive.gettarinfo(str(path), arcname="offlinewerk/" + entry["path"])
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mtime, info.mode, info.pax_headers = epoch, entry["mode"], {}
            with path.open("rb") as stream:
                archive.addfile(info, stream)
    revision = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=False).stdout.strip()
    if not re.fullmatch(r"[a-f0-9]{40,64}", revision):
        revision = None
    tree_hash = hashlib.sha256(canonical(inventory)).hexdigest()
    result = {"schema_version": 1, "source_package": "offlinewerk", "source_version": core_version(root),
              "archive": archive_path.name, "sha256": digest(archive_path), "bytes": archive_path.stat().st_size,
              "tree_sha256": tree_hash, "git_revision": revision, "files": inventory}
    write_json(output / "source-inputs.json", result)
    return result


def target_for(relative):
    mapping = (("src/offlinewerk/", "usr/lib/python3/dist-packages/offlinewerk/"),
               ("packaging/bin/", "usr/bin/"), ("packaging/helpers/", "usr/lib/offlinewerk/"),
               ("packaging/systemd/user/", "usr/lib/systemd/user/"),
               ("packaging/icons/", "usr/share/icons/hicolor/scalable/apps/"),
               ("packaging/branding/", "usr/share/offlinewerk/branding/"),
               ("packaging/autostart/", "etc/xdg/autostart/"),
               ("packaging/polkit/", "usr/share/polkit-1/actions/"),
               ("packaging/image-policy/", "usr/share/offlinewerk/image-policy/"),
               ("catalogs/", "usr/share/offlinewerk/catalogs/"),
               ("profiles/", "usr/share/offlinewerk/profiles/"),
               ("scripts/", "usr/share/offlinewerk/scripts/"))
    if relative == "packaging/desktop/offlinewerk-autostart.desktop":
        return "etc/xdg/autostart/offlinewerk.desktop"
    if relative.startswith("packaging/desktop/"):
        return "usr/share/applications/" + Path(relative).name
    for source, target in mapping:
        if relative.startswith(source):
            return target + relative[len(source):]
    raise ValueError(f"No installed path for component source: {relative}")


def assignments(root, definition):
    selected, owners = {}, {}
    for component in definition["components"]:
        selected[component["id"]] = {}
        for required in component.get("required", []):
            if not (root / required).is_file() or (root / required).is_symlink():
                raise ValueError(f"Required {component['id']} input is missing: {required}")
        for pattern in component.get("files", []):
            paths = [path for path in sorted(root.glob(pattern)) if path.is_file()]
            if not paths:
                raise ValueError(f"Required {component['id']} input is missing: {pattern}")
            for path in paths:
                relative = path.relative_to(root).as_posix()
                if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
                    raise ValueError("Component input must not traverse symbolic links.")
                if relative in owners and owners[relative] != component["id"]:
                    raise ValueError(f"Two components own the same input: {relative}")
                owners[relative] = component["id"]
                selected[component["id"]][target_for(relative)] = path
    # Unassigned platform files remain core-owned. Component-specific files
    # above are exact declarations and required in a complete build.
    for directory in ("src/offlinewerk", "packaging/bin", "packaging/helpers", "packaging/systemd/user", "packaging/icons", "packaging/branding", "packaging/autostart", "packaging/polkit", "packaging/desktop", "packaging/image-policy", "profiles", "catalogs"):
        for path in sorted((root / directory).rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            relative = path.relative_to(root).as_posix()
            if relative not in owners:
                selected["core"][target_for(relative)] = path
    for name in INSTALLED_SCRIPTS:
        path = root / "scripts" / name
        if not path.is_file():
            raise ValueError(f"Required image/administration tool is missing: {name}")
        selected["core"][target_for("scripts/" + name)] = path
    selected["core"]["usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg"] = root / "packaging/branding/offlinewerk-wallpaper.svg"
    selected["core"]["etc/offlinewerk/components-trust.json"] = root / "profiles/components-trust.json"
    selected["guides"]["etc/offlinewerk/instruction-trust.json"] = root / "profiles/instruction-trust.json"
    return selected


def copy_file(source, destination):
    if source.is_symlink() or not source.is_file():
        raise ValueError(f"Package inputs must be regular files: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def validate_package_set(directory, root=ROOT):
    """Reject partial, substituted or surplus input packages before image work."""
    directory = Path(directory).absolute()
    if directory != directory.resolve() or not directory.is_dir():
        raise ValueError("A regular component package directory is required.")
    definition = profile(Path(root))
    index = directory / "packages.json"
    if index.is_symlink() or not index.is_file() or index.stat().st_size > 32 * 1024**2:
        raise ValueError("The complete package-set receipt is missing.")
    value = json.loads(index.read_text())
    expected = {entry["id"]: entry for entry in definition["components"]}
    if (value.get("schema_version") != 1 or value.get("complete") is not True
            or value.get("profile_sha256") != digest(Path(root) / "profiles/component-packages.json")
            or set(value.get("required_image_components", [])) != set(expected)):
        raise ValueError("The component package set does not match the reviewed complete image profile.")
    names, ids = set(), set()
    for entry in value.get("packages", []):
        component_id = entry.get("id")
        if component_id not in expected or component_id in ids:
            raise ValueError("Unknown or duplicated package in the image package set.")
        declared = expected[component_id]
        filename = f"{declared['package']}_{declared['version']}_all.deb"
        path = directory / filename
        if (entry.get("file") != filename or entry.get("package") != declared["package"] or entry.get("version") != declared["version"]
                or path.is_symlink() or not path.is_file() or path.stat().st_size != entry.get("bytes") or digest(path) != entry.get("sha256")):
            raise ValueError("A component package is missing or does not match its exact bytes.")
        fields = subprocess.check_output(["dpkg-deb", "--field", str(path), "Package", "Version", "Architecture", "Source"], text=True, timeout=30)
        metadata = dict(line.split(": ", 1) for line in fields.splitlines() if ": " in line)
        if metadata != {"Package": declared["package"], "Version": declared["version"], "Architecture": "all", "Source": f"offlinewerk ({core_version(Path(root))})"}:
            raise ValueError("Debian package identity does not match the component receipt.")
        ids.add(component_id)
        names.add(filename)
    if ids != set(expected) or {path.name for path in directory.glob("*.deb")} != names:
        raise ValueError("The image package directory has missing or unlisted Debian packages.")
    source = value.get("source", {})
    if source.get("archive") != "offlinewerk-components-source.tar.xz":
        raise ValueError("The exact own source snapshot is missing.")
    archive = directory / source["archive"]
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size != source.get("bytes") or digest(archive) != source.get("sha256"):
        raise ValueError("The package set's corresponding source snapshot does not match.")
    return value


def component_manifest(component, definition, source):
    deps = (["core"] if component["id"] != "core" else []) + component.get("components", [])
    manifest = {"schema_version": 1, "id": component["id"], "type": component["type"], "package": component["package"],
                "version": component["version"], "app_id": component["app_id"], "base": "debian-13", "architectures": ["all"],
                "core_api": {"min": 1, "max": 1}, "data_layout": {"min": 2, "max": 2},
                "state_schema": {"read": {"min": 1, "max": 1}, "write": {"min": 1, "max": 1}, "after": 1},
                "migration": component.get("migration", "none"), "dependencies": [{"id": name, "minimum": definition["core_abi"]["min"]} for name in deps],
                "core_package_range": {"minimum": definition["core_abi"]["min"], "maximum_exclusive": definition["core_abi"]["max_exclusive"]},
                "source": {"license": definition["license"], "url": definition["repository"],
                           "revision": source["git_revision"] or "sha256:" + source["tree_sha256"],
                           "archive": source["archive"], "archive_sha256": source["sha256"], "tree_sha256": source["tree_sha256"],
                           "source_package": "offlinewerk", "source_version": source["source_version"]}}
    if component.get("register"):
        manifest["entrypoint"] = "/apps/" + component["id"] + ".js"
    elif component.get("entrypoint"):
        manifest["entrypoint"] = component["entrypoint"]
    for key in ("standalone", "extra_entrypoints"):
        if key in component:
            manifest[key] = component[key]
    return manifest


def controls(root, stage, component, definition, source):
    metadata = stage / "DEBIAN"
    metadata.mkdir()
    package = component["package"]
    by_id = {entry["id"]: entry for entry in definition["components"]}
    dependencies = list(component.get("depends", []))
    if component["id"] != "core":
        dependencies = ["python3 (>= 3.11)", f"offlinewerk (>= {definition['core_abi']['min']})", f"offlinewerk (<< {definition['core_abi']['max_exclusive']})", *dependencies]
    for name in component.get("components", []):
        dependencies.extend([f"{by_id[name]['package']} (>= {definition['core_abi']['min']})", f"{by_id[name]['package']} (<< {definition['core_abi']['max_exclusive']})"])
    fields = {"Package": package, "Source": f"offlinewerk ({source['source_version']})", "Version": component["version"],
              "Section": "utils", "Priority": "optional", "Architecture": "all",
              "Maintainer": "OfflineWerk Contributors <maintainers@example.invalid>", "Homepage": definition["repository"],
              "Depends": ", ".join(dict.fromkeys(dependencies))}
    if component["id"] == "core":
        fields["Recommends"] = ", ".join([entry["package"] for entry in definition["components"] if entry["id"] != "core"] + component.get("recommends", []))
    else:
        fields["Breaks"] = "offlinewerk (<< 0.2.0)"
        fields["Replaces"] = "offlinewerk (<< 0.2.0)"
    fields["Description"] = component["summary"] + "\n Separately versioned OfflineWerk component with protected system-disk code,\n application-owned external-volume data and signed update support.\n .\n This package is a development preview. It does not qualify hardware,\n provision a data disk, enroll a signing key or change host swap policy."
    fields["Installed-Size"] = str((sum(path.stat().st_size for path in stage.rglob("*") if path.is_file()) + 1023) // 1024)
    (metadata / "control").write_text("".join(f"{key}: {value}\n" for key, value in fields.items()))
    conffiles = ["/" + path.relative_to(stage).as_posix() for path in sorted((stage / "etc").rglob("*")) if path.is_file()]
    if conffiles:
        (metadata / "conffiles").write_text("\n".join(conffiles) + "\n")
    for name in ("postinst", "prerm"):
        script = (root / "packaging/debian" / name).read_text().replace("-p offlinewerk", "-p " + package)
        (metadata / name).write_text(script)
    if component["id"] == "core":
        copy_file(root / "packaging/debian/postrm", metadata / "postrm")


def build(root, output):
    root = Path(root).absolute()
    output = Path(output).absolute()
    if any(path.is_symlink() for path in (root, *root.parents, output, *output.parents)):
        raise ValueError("Source and output paths must not traverse symbolic links.")
    if output == root or any(output.is_relative_to(root / name) for name in SOURCE_ROOTS):
        raise ValueError("Package output must not overwrite packaged source inputs.")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Use a new or empty package output directory; existing artifacts are preserved.")
    definition = profile(root)
    selected = assignments(root, definition)  # Fail on missing final inputs before writing output.
    if not shutil.which("dpkg-deb"):
        raise ValueError("dpkg-deb is required.")
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1796083200"))
    if epoch < 0:
        raise ValueError("SOURCE_DATE_EPOCH must be nonnegative.")
    output.mkdir(parents=True, exist_ok=True)
    source = snapshot_source(root, output, epoch)
    result = {"schema_version": 1, "complete": False, "source": source, "packages": [],
              "required_image_components": definition["required_image_components"], "profile_sha256": digest(root / "profiles/component-packages.json")}
    installed_owners = {}
    try:
        with tempfile.TemporaryDirectory(prefix="offlinewerk-components-") as temporary:
            for component in definition["components"]:
                stage = Path(temporary) / component["id"]
                stage.mkdir()
                for target, path in sorted(selected[component["id"]].items()):
                    copy_file(path, stage / target)
                if component.get("register"):
                    entry = stage / "usr/lib/python3/dist-packages/offlinewerk/static/apps" / (component["id"] + ".js")
                    entry.parent.mkdir(parents=True, exist_ok=True)
                    entry.write_text("// Packaged OfflineWerk application entry; shared engines are system-disk code.\n"
                                     + f"import registerShared from '/{component['register']}';\n"
                                     + "export default function registerApp(kit) {\n"
                                     + f"  registerShared({{...kit, register: (id, view) => {{ if (id === '{component['app_id']}') kit.register(id, view); }} }});\n}}\n")
                docs = stage / "usr/share/doc" / component["package"]
                docs.mkdir(parents=True, exist_ok=True)
                copy_file(root / "LICENSE", docs / "copyright")
                if component["id"] in {"core", "scene3d"}:
                    for name in ("LICENSE.txt", "sources.json"):
                        copy_file(root / "artwork/anatomy" / name, docs / ("bodyparts3d-" + name))
                    copy_file(root / "artwork/botanical-plates.json", docs / "botanical-plates.json")
                    with (docs / "copyright").open("a", encoding="utf-8") as text:
                        text.write("\n" + (root / "artwork/anatomy/LICENSE.txt").read_text(encoding="utf-8"))
                        text.write("Botanical comparison plates: Edward Step, Wayside and Woodland Blossoms (1895), public domain.\n")
                if component["id"] == "scene3d":
                    vendor = root / "src/offlinewerk/static/vendor/three/0.180.0"
                    copy_file(vendor / "LICENSE", docs / "three-LICENSE")
                    with (docs / "copyright").open("a") as text:
                        text.write("\nBundled Three.js 0.180.0 (MIT):\n" + (vendor / "LICENSE").read_text())
                    copy_file(vendor / "PROVENANCE.json", docs / "three-PROVENANCE.json")
                if component["id"] == "core":
                    for name in ("README.md", "README.de.md", "LICENSE", "AGENTS.md", "AGENTS.de.md"):
                        copy_file(root / name, docs / name)
                    for name in ("docs", "profiles", "packaging", "scripts", "tests", "src"):
                        shutil.copytree(root / name, docs / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
                    shutil.copytree(root / "catalogs", docs / "catalogs")
                    guide_module = load_script(root / "scripts/offline-guides.py", "offlinewerk_build_guides")
                    guide_module.render(root, stage / "usr/share/offlinewerk/guide")
                manifest = component_manifest(component, definition, source)
                manifest["files"] = [{"path": "/" + path.relative_to(stage).as_posix(), "sha256": digest(path), "bytes": path.stat().st_size}
                                     for path in sorted(stage.rglob("*")) if path.is_file()]
                manifest_path = stage / "usr/share/offlinewerk/components" / (component["id"] + ".json")
                write_json(manifest_path, manifest)
                controls(root, stage, component, definition, source)
                sums = []
                for path in sorted(stage.rglob("*")):
                    relative = path.relative_to(stage).as_posix()
                    if path.is_symlink():
                        raise ValueError("Package output unexpectedly contains a symbolic link.")
                    if path.is_dir():
                        path.chmod(0o755)
                    else:
                        executable = relative.startswith(("usr/bin/", "usr/lib/offlinewerk/")) or relative in {"DEBIAN/postinst", "DEBIAN/prerm", "DEBIAN/postrm"}
                        path.chmod(0o755 if executable else 0o644)
                        if not relative.startswith("DEBIAN/"):
                            if relative in installed_owners:
                                raise ValueError(f"Duplicate installed file ownership: {relative}")
                            installed_owners[relative] = component["id"]
                            sums.append(hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest() + "  " + relative)
                    os.utime(path, (epoch, epoch))
                (stage / "DEBIAN/md5sums").write_text("\n".join(sums) + "\n")
                os.utime(stage / "DEBIAN/md5sums", (epoch, epoch))
                for path in [*stage.rglob("*"), stage]:
                    if path.is_dir():
                        os.utime(path, (epoch, epoch))
                destination = output / f"{component['package']}_{component['version']}_all.deb"
                subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(stage), str(destination)], check=True,
                               stdout=sys.stderr, env=dict(os.environ, SOURCE_DATE_EPOCH=str(epoch)))
                result["packages"].append({"id": component["id"], "type": component["type"], "package": component["package"],
                                           "version": component["version"], "architecture": "all", "file": destination.name,
                                           "bytes": destination.stat().st_size, "sha256": digest(destination),
                                           "manifest": manifest, "manifest_sha256": digest(manifest_path)})
                print(destination)
        result["complete"] = True
    finally:
        write_json(output / "packages.json", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args(argv)
    try:
        build(args.source_root, args.output)
        return 0
    except (OSError, ValueError, ImportError, subprocess.SubprocessError) as error:
        print("OfflineWerk package build: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
