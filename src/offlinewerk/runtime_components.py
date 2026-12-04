"""Read protected installed component declarations; never discover code on a data disk.

The runtime check verifies package identity/version, compatibility and protected
critical files. It deliberately does not rehash the full image on each status
request; scripts/component-inventory.py performs that separate image check.

Debian's authoritative query/version semantics:
https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html
https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html
"""
from __future__ import annotations

from contextlib import contextmanager
import copy
import errno
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

from . import __version__ as CORE_VERSION

CORE_API = 1
DATA_LAYOUT = 2
STATE_SCHEMA = 1
REPOSITORY = "https://github.com/mauricehuschke/OfflineWerk"
# These are installation constants, never environment/HTTP configuration.
_SYSTEM_ROOT = Path("/")
_SYSTEM_OWNER = 0
_PYTHON = "/usr/lib/python3/dist-packages/offlinewerk/"
_MANIFESTS = "/usr/share/offlinewerk/components/"
_MAX_JSON = 2 * 1024 * 1024
_MAX_FILES = 20000
_VERSION = re.compile(r"[0-9][0-9A-Za-z.+~:-]{0,127}\Z")
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_REVISION = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64}|sha256:[a-f0-9]{64})\Z")


def _spec(kind, app, *, dependencies=(), register=None, entrypoint=None,
          files=(), standalone=False, extras=()):
    return {"type": kind, "app_id": app, "dependencies": tuple(dependencies),
            "register": register, "entrypoint": entrypoint,
            "files": tuple(files), "standalone": standalone, "extras": tuple(extras)}


# Code entrypoints and critical code paths are compiled into the core. Neither
# installed JSON nor a writable library may add a URL, module or application.
_COMPONENTS = {
    "core": _spec("core", "dashboard", files=(
        "__init__.py", "runtime_components.py", "server.py", "manager.py",
        "platform.py", "field_art.py", "field-scenes.json", "components.py", "memory_policy.py")),
    "dashboard": _spec("application", "dashboard", entrypoint="/dashboard.js",
        standalone=True, files=("static/dashboard.html", "static/dashboard.css", "static/dashboard.js")),
    "files": _spec("application", "files", dependencies=("library",), register="media-view.js"),
    "knowledge": _spec("application", "knowledge", dependencies=("content", "library"), register="media-view.js"),
    "maps": _spec("application", "maps", dependencies=("content", "library"), register="media-view.js",
        files=("maps.py", "worldmaps.py", "navigation.py", "static/map.html", "static/map.js", "static/map.css")),
    "media": _spec("application", "media", dependencies=("library",), register="media-view.js"),
    "cloud": _spec("application", "cloud", dependencies=("cloud-sync", "photo-import"),
        register="cloud-view.js", files=("cloud_http.py", "static/cloud-view.js", "static/import-view.js"),
        extras=(("/import-view.js", "imports"),)),
    "preparedness": _spec("application", "preparedness", dependencies=("guides",), register="instructions-view.js"),
    "outdoors": _spec("application", "outdoors", dependencies=("guides",), register="instructions-view.js"),
    "repair": _spec("application", "repair", dependencies=("guides",), register="instructions-view.js"),
    "nature": _spec("application", "nature", dependencies=("guides",), register="instructions-view.js"),
    "first-aid": _spec("application", "first-aid", dependencies=("guides",), register="instructions-view.js"),
    "content": _spec("connector", "knowledge", files=("content.py", "catalog.py")),
    "library": _spec("connector", "media", files=("library.py", "media_http.py", "static/media-view.js")),
    "cloud-sync": _spec("connector", "cloud", dependencies=("content",),
        files=("cloud.py", "connectors.py", "cloud_setup.py", "cloud_providers_extra.py")),
    "photo-import": _spec("connector", "cloud", files=("photo_import.py", "import_http.py")),
    "guides": _spec("connector", "preparedness", files=("instructions.py", "instruction_http.py", "static/instructions-view.js")),
    "scene3d": _spec("connector", "dashboard", dependencies=("library",), entrypoint="/scene3d-view.js",
        files=("scene3d.py", "static/scene3d-view.js", "static/scene3d-models.js", "static/field-model.js", "static/scene3d.css",
               "static/vendor/three/0.180.0/PROVENANCE.json", "static/vendor/three/0.180.0/LICENSE",
               "static/vendor/three/0.180.0/three.module.min.js", "static/vendor/three/0.180.0/three.core.min.js")),
}
COMPONENT_IDS = tuple(_COMPONENTS)


def _package(component_id):
    kind = _COMPONENTS[component_id]["type"]
    return "offlinewerk" if kind == "core" else "offlinewerk-" + ("app-" if kind == "application" else "connector-") + component_id


def _dependencies(component_id):
    return (() if component_id == "core" else ("core",)) + _COMPONENTS[component_id]["dependencies"]


def _entrypoint(component_id):
    spec = _COMPONENTS[component_id]
    return "/apps/" + component_id + ".js" if spec["register"] else spec["entrypoint"]


def _critical(component_id, *, source=False):
    spec = _COMPONENTS[component_id]
    values = list(spec["files"])
    if spec["register"] and not source:
        values.append("static/apps/" + component_id + ".js")
    return tuple(dict.fromkeys(values))


class _Unavailable(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code, self.reason = code, reason


def _reject(code, reason):
    raise _Unavailable(code, reason)


def _parts(path):
    if (not isinstance(path, str) or not path.startswith("/") or "\\" in path
            or any(ord(char) < 32 or ord(char) == 127 for char in path)):
        _reject("unsafe_component_path", "Component paths must be fixed absolute local paths.")
    value = PurePosixPath(path)
    if path != value.as_posix() or any(part in ("", ".", "..") for part in path.split("/")[1:]):
        _reject("unsafe_component_path", "Component paths must be canonical and cannot traverse directories.")
    return value.parts[1:]


def _check_stat(info, *, directory, protected):
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        _reject("unsafe_component_path", "A component path is not a regular file or directory.")
    if protected and (info.st_uid != _SYSTEM_OWNER or info.st_mode & 0o022):
        _reject("unsafe_component_permissions", "Installed component files and ancestors must be root-owned and not writable by users.")


@contextmanager
def _open_at(root, path, *, protected, directory=False):
    """Walk every ancestor with openat/O_NOFOLLOW; never resolve through links."""
    parts = _parts(path)
    opened = []
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        opened.append(fd)
        _check_stat(os.fstat(fd), directory=True, protected=protected)
        for number, name in enumerate(parts):
            is_directory = number < len(parts) - 1 or directory
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
            if is_directory:
                flags |= os.O_DIRECTORY
            fd = os.open(name, flags, dir_fd=fd)
            opened.append(fd)
            _check_stat(os.fstat(fd), directory=is_directory, protected=protected)
        yield fd
    except OSError as exc:
        if exc.errno == errno.ENOENT:
            raise _Unavailable("component_file_missing", "A required installed component file is missing.") from exc
        raise _Unavailable("unsafe_component_path", "A component path cannot be opened safely.") from exc
    finally:
        for fd in reversed(opened):
            os.close(fd)


def _read(root, path, *, protected, limit=_MAX_JSON):
    with _open_at(root, path, protected=protected) as fd:
        info = os.fstat(fd)
        if info.st_size > limit:
            _reject("invalid_component_manifest", "Component metadata exceeds its size limit.")
        chunks, count = [], 0
        while data := os.read(fd, min(65536, limit + 1 - count)):
            chunks.append(data)
            count += len(data)
            if count > limit:
                _reject("invalid_component_manifest", "Component metadata exceeds its size limit.")
        after = os.fstat(fd)
        if (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            _reject("component_changed", "Component metadata changed during inspection; refresh after package installation finishes.")
    return b"".join(chunks)


def _json(raw):
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                _reject("invalid_component_manifest", "Duplicate component metadata keys are not accepted.")
            result[key] = value
        return result
    try:
        value = json.loads(raw, object_pairs_hook=pairs,
            parse_constant=lambda value: _reject("invalid_component_manifest", "Non-finite metadata is not accepted."))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise _Unavailable("invalid_component_manifest", "Component metadata is not valid bounded JSON.") from exc
    if not isinstance(value, dict):
        _reject("invalid_component_manifest", "Component metadata must be an object.")
    return value


def _version(value):
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        _reject("invalid_component_manifest", "The declared component version is invalid.")
    return value


def _range(value, actual):
    return (isinstance(value, dict) and set(value) == {"min", "max"}
            and type(value["min"]) is int and type(value["max"]) is int
            and 0 <= value["min"] <= actual <= value["max"] <= 65535)


def _identity(component_id, value, *, source=False):
    spec = _COMPONENTS[component_id]
    if any(value.get(key) != expected for key, expected in (
        ("id", component_id), ("type", spec["type"]), ("package", _package(component_id)), ("app_id", spec["app_id"]))):
        _reject("component_identity_mismatch", "Component identity does not match the fixed installed application registry.")
    _version(value.get("version"))
    if source:
        expected_entry = spec["entrypoint"]
        if value.get("register") != spec["register"]:
            _reject("invalid_component_entrypoint", "The source registration module is not approved by the core.")
    else:
        expected_entry = _entrypoint(component_id)
    if value.get("entrypoint") != expected_entry:
        _reject("invalid_component_entrypoint", "The application entrypoint is not approved by the core.")
    if value.get("standalone", False) is not spec["standalone"]:
        _reject("invalid_component_entrypoint", "The standalone application declaration is invalid.")
    if value.get("extra_entrypoints", []) != [url for url, _ in spec["extras"]]:
        _reject("invalid_component_entrypoint", "Additional application entrypoints are not approved by the core.")


def _manifest(component_id, value):
    allowed = {"schema_version", "id", "type", "package", "version", "app_id", "base", "architectures", "core_api",
               "data_layout", "state_schema", "migration", "dependencies", "core_package_range", "source", "files",
               "entrypoint", "standalone", "extra_entrypoints"}
    if set(value) - allowed or type(value.get("schema_version")) is not int or value.get("schema_version") != 1:
        _reject("invalid_component_manifest", "The installed component manifest schema is unsupported.")
    _identity(component_id, value)
    if value.get("base") != "debian-13" or value.get("architectures") != ["all"]:
        _reject("component_incompatible", "The component targets a different system baseline or package architecture.")
    if not _range(value.get("core_api"), CORE_API) or not _range(value.get("data_layout"), DATA_LAYOUT):
        _reject("component_incompatible", "The component does not support this core API or data layout.")
    schema = value.get("state_schema")
    if (not isinstance(schema, dict) or set(schema) != {"read", "write", "after"}
            or not _range(schema.get("read"), STATE_SCHEMA) or not _range(schema.get("write"), STATE_SCHEMA)
            or type(schema.get("after")) is not int or schema.get("after") != STATE_SCHEMA
            or value.get("migration") not in ('none', 'app-state-index-v1')):
        _reject("component_incompatible", "The component state schema or migration is unsupported.")
    bounds = value.get("core_package_range")
    if not isinstance(bounds, dict) or set(bounds) != {"minimum", "maximum_exclusive"}:
        _reject("invalid_component_manifest", "The core package compatibility range is missing.")
    _version(bounds["minimum"])
    _version(bounds["maximum_exclusive"])
    dependencies = value.get("dependencies")
    if not isinstance(dependencies, list) or len(dependencies) != len(_dependencies(component_id)):
        _reject("invalid_component_dependencies", "The component dependency declaration is incomplete.")
    seen = set()
    for dep in dependencies:
        if (not isinstance(dep, dict) or set(dep) - {"id", "minimum", "maximum"}
                or dep.get("id") not in _dependencies(component_id) or dep.get("id") in seen):
            _reject("invalid_component_dependencies", "The component dependency is unknown or duplicated.")
        seen.add(dep["id"])
        _version(dep.get("minimum"))
        if "maximum" in dep:
            _version(dep["maximum"])
    if seen != set(_dependencies(component_id)):
        _reject("invalid_component_dependencies", "The component dependency declaration is incomplete.")
    source = value.get("source")
    if (not isinstance(source, dict) or set(source) != {"license", "url", "revision", "archive", "archive_sha256", "tree_sha256", "source_package", "source_version"}
            or source.get("license") != "MIT" or source.get("url") != REPOSITORY
            or source.get("source_package") != "offlinewerk"
            or not isinstance(source.get("revision"), str) or not _REVISION.fullmatch(source["revision"])
            or not isinstance(source.get("archive"), str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}", source["archive"])
            or any(not isinstance(source.get(key), str) or not _DIGEST.fullmatch(source[key]) for key in ("archive_sha256", "tree_sha256"))):
        _reject("invalid_component_manifest", "The component source attribution is invalid.")
    _version(source.get("source_version"))
    files = value.get("files")
    if not isinstance(files, list) or not 1 <= len(files) <= _MAX_FILES:
        _reject("invalid_component_manifest", "The component file inventory is missing or oversized.")
    inventory = {}
    prefixes = (_PYTHON, "/usr/share/doc/" + _package(component_id) + "/", "/usr/share/offlinewerk/",
                "/usr/lib/offlinewerk/", "/usr/lib/systemd/user/", "/usr/share/applications/",
                "/usr/share/icons/hicolor/scalable/apps/", "/usr/share/backgrounds/offlinewerk/",
                "/usr/share/polkit-1/actions/", "/etc/offlinewerk/", "/etc/xdg/autostart/", "/usr/bin/")
    for entry in files:
        if not isinstance(entry, dict) or set(entry) != {"path", "sha256", "bytes"}:
            _reject("invalid_component_manifest", "Invalid component file inventory entry.")
        path = entry["path"]
        _parts(path)
        if not path.startswith(prefixes) or path in inventory:
            _reject("unsafe_component_path", "Component files must have unique protected system paths.")
        if path.startswith(_PYTHON):
            relative = path[len(_PYTHON):]
            if component_id != "core" and relative not in _critical(component_id):
                _reject("unsafe_component_path", "Component code is outside its fixed application files.")
            if component_id == "core" and any(relative in _critical(other) for other in COMPONENT_IDS if other != "core"):
                _reject("unsafe_component_path", "The core manifest cannot take ownership of another component's entrypoint.")
        if (type(entry["bytes"]) is not int or not 0 <= entry["bytes"] <= 8 * 1024**3
                or not isinstance(entry["sha256"], str) or not _DIGEST.fullmatch(entry["sha256"])):
            _reject("invalid_component_manifest", "Invalid component file length or digest.")
        inventory[path] = entry
    for relative in _critical(component_id):
        if _PYTHON + relative not in inventory:
            _reject("component_file_missing", "The manifest does not declare a required fixed code entrypoint.")
    return inventory


def _command(command):
    try:
        return subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
            text=True, timeout=10, check=False,
            env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "DPKG_COLORS": "never"})
    except (OSError, subprocess.SubprocessError) as exc:
        raise _Unavailable("package_query_failed", "The local Debian package inventory could not be checked.") from exc


def _packages():
    # Fixed binary, database and package list; DPKG_ROOT/ADMINDIR from a caller's
    # environment cannot redirect the evidence to a writable substitute database.
    for path in ("/usr/bin/dpkg-query", "/usr/bin/dpkg", "/var/lib/dpkg/status"):
        with _open_at(_SYSTEM_ROOT, path, protected=True):
            pass
    expected = {_package(component_id) for component_id in COMPONENT_IDS}
    result = _command(["/usr/bin/dpkg-query", "--admindir=/var/lib/dpkg", "--show",
        "--showformat=${Status}\\t${binary:Package}\\t${Version}\\t${Architecture}\\t${source:Package}\\t${source:Version}\\n",
        *sorted(expected)])
    if result.returncode not in (0, 1) or not isinstance(result.stdout, str) or len(result.stdout) > 65536:
        _reject("package_query_failed", "The Debian package query did not produce bounded valid results.")
    packages = {}
    for line in result.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) != 6:
            _reject("package_query_failed", "The Debian package query returned an invalid record.")
        status_value, package, version, architecture, source_package, source_version = fields
        if package not in expected or package in packages:
            _reject("package_query_failed", "The Debian package identity is unexpected or ambiguous.")
        packages[package] = {"status": status_value, "version": version, "architecture": architecture,
                             "source_package": source_package, "source_version": source_version}
    return packages


def _compare(left, operator, right, cache):
    _version(left)
    _version(right)
    key = (left, operator, right)
    if key not in cache:
        # Operators originate in this module only, not in manifest arguments.
        result = _command(["/usr/bin/dpkg", "--compare-versions", left, operator, right])
        if result.returncode not in (0, 1):
            _reject("package_query_failed", "Debian could not compare the component versions.")
        cache[key] = result.returncode == 0
    return cache[key]


def _source_root():
    module = Path(__file__).absolute()
    if len(module.parents) < 3:
        return None
    root = module.parents[2]
    if module != root / "src/offlinewerk/runtime_components.py" or root != root.resolve():
        return None
    try:
        for path in ("/src/offlinewerk/runtime_components.py", "/src/offlinewerk/__init__.py", "/LICENSE", "/README.md",
                     "/profiles/component-packages.json", "/scripts/build-components.py", "/packaging/bin/offlinewerk"):
            with _open_at(root, path, protected=False):
                pass
    except _Unavailable:
        return None
    return root


def _profile(root):
    profile = _json(_read(root, "/profiles/component-packages.json", protected=False))
    if (type(profile.get("schema_version")) is not int or profile.get("schema_version") != 1
            or profile.get("repository") != REPOSITORY or profile.get("source_package") != "offlinewerk"
            or profile.get("license") != "MIT" or profile.get("data_layout") != DATA_LAYOUT
            or profile.get("state_schema") != {"read": [STATE_SCHEMA, STATE_SCHEMA], "write": [STATE_SCHEMA, STATE_SCHEMA]}):
        _reject("invalid_source_profile", "The source checkout does not declare this OfflineWerk platform.")
    rows = profile.get("components")
    required = profile.get("required_image_components")
    if (not isinstance(rows, list) or len(rows) != len(COMPONENT_IDS)
            or not isinstance(required, list) or len(required) != len(COMPONENT_IDS)
            or any(not isinstance(value, str) for value in required) or set(required) != set(COMPONENT_IDS)):
        _reject("invalid_source_profile", "The source checkout component inventory is incomplete.")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or row["id"] not in _COMPONENTS or row["id"] in result:
            _reject("invalid_source_profile", "The source checkout component identity is invalid.")
        component_id = row["id"]
        _identity(component_id, row, source=True)
        if row.get('migration', 'none') not in ('none', 'app-state-index-v1'):
            _reject('component_incompatible', 'The source profile names an unsupported packaged migration.')
        if row.get("components", []) != list(_COMPONENTS[component_id]["dependencies"]):
            _reject("invalid_source_profile", "The source checkout component dependencies are not approved.")
        for field in ("files", "required"):
            patterns = row.get(field, [])
            if not isinstance(patterns, list) or len(patterns) > 200:
                _reject("invalid_source_profile", "The source file declaration is invalid.")
            for pattern in patterns:
                if (not isinstance(pattern, str) or not pattern or pattern.startswith("/") or "\\" in pattern
                        or any(part in ("", ".", "..") for part in pattern.split("/"))
                        or any(ord(char) < 32 for char in pattern)):
                    _reject("invalid_source_profile", "Source files must stay within the fixed checkout.")
        result[component_id] = row
    if result["core"]["version"] != CORE_VERSION:
        _reject("invalid_source_profile", "The source profile and running core version differ.")
    bounds = profile.get("core_abi")
    if not isinstance(bounds, dict) or set(bounds) != {"min", "max_exclusive"}:
        _reject("invalid_source_profile", "The source core compatibility declaration is missing.")
    _version(bounds["min"])
    _version(bounds["max_exclusive"])
    return profile, result


def _problem(component_id, error):
    return {"id": component_id, "type": _COMPONENTS[component_id]["type"], "package": _package(component_id),
            "app_id": _COMPONENTS[component_id]["app_id"], "code": error.code, "reason": error.reason}


def _wrapper(component_id):
    spec = _COMPONENTS[component_id]
    return ("// Packaged OfflineWerk application entry; shared engines are system-disk code.\n"
            + f"import registerShared from '/{spec['register']}';\n"
            + "export default function registerApp(kit) {\n"
            + f"  registerShared({{...kit, register: (id, view) => {{ if (id === '{spec['app_id']}') kit.register(id, view); }} }});\n}}\n")


class ComponentInventory:
    """Zero-configuration inventory of this installation or its own source tree."""

    def snapshot(self):
        root = _source_root()
        mode = "source-checkout" if root is not None else "installed"
        candidates, unavailable, versions = {}, {}, {}
        try:
            if root is not None:
                profile, rows = _profile(root)
                for component_id, row in rows.items():
                    spec = _COMPONENTS[component_id]
                    candidates[component_id] = {"id": component_id, "type": spec["type"], "package": _package(component_id),
                        "version": row["version"], "app_id": spec["app_id"], "entrypoint": _entrypoint(component_id),
                        "dependencies": [{"id": name, "minimum": profile["core_abi"]["min"]} for name in _dependencies(component_id)],
                        "core_package_range": {"minimum": profile["core_abi"]["min"], "maximum_exclusive": profile["core_abi"]["max_exclusive"]},
                        "source": {"license": "MIT", "url": REPOSITORY, "source_package": "offlinewerk",
                                   "source_version": CORE_VERSION, "revision": None}}
            else:
                expected_module = _SYSTEM_ROOT / _PYTHON.lstrip("/") / "runtime_components.py"
                if Path(__file__).absolute() != expected_module:
                    _reject("unrecognized_installation", "This module is outside the fixed installed path or a recognized source checkout.")
                packages = _packages()
                for component_id in COMPONENT_IDS:
                    try:
                        value = _json(_read(_SYSTEM_ROOT, _MANIFESTS + component_id + ".json", protected=True))
                        inventory = _manifest(component_id, value)
                        package = packages.get(_package(component_id))
                        if package is None:
                            _reject("package_not_installed", "The corresponding Debian package is not installed.")
                        if package["status"] not in ("install ok installed", "hold ok installed"):
                            _reject("package_not_configured", "The Debian package is not fully configured.")
                        if package["version"] != value["version"]:
                            _reject("package_version_mismatch", "The component manifest and installed Debian version differ.")
                        if (package["architecture"] != "all" or package["source_package"] != "offlinewerk"
                                or package["source_version"] != value["source"]["source_version"]):
                            _reject("package_identity_mismatch", "Debian architecture or source attribution differs from the component manifest.")
                        for relative in _critical(component_id):
                            path = _PYTHON + relative
                            with _open_at(_SYSTEM_ROOT, path, protected=True) as fd:
                                info = os.fstat(fd)
                                if info.st_size == 0 or info.st_size != inventory[path]["bytes"]:
                                    _reject("component_file_changed", "A required component code file is empty or has a different length.")
                        candidates[component_id] = value
                    except _Unavailable as error:
                        unavailable[component_id] = _problem(component_id, error)
        except _Unavailable as error:
            return {"schema_version": 1, "mode": mode, "components": [],
                    "unavailable": [_problem(component_id, error) for component_id in COMPONENT_IDS],
                    "integrity_scope": "protected-metadata-package-versions-and-critical-files" if mode == "installed" else "declared-source-checkout"}

        if root is not None:
            for component_id in list(candidates):
                try:
                    for relative in _critical(component_id, source=True):
                        with _open_at(root, "/src/offlinewerk/" + relative, protected=False) as fd:
                            if os.fstat(fd).st_size == 0:
                                _reject("component_file_missing", "A required source file is empty.")
                except _Unavailable as error:
                    unavailable[component_id] = _problem(component_id, error)
                    del candidates[component_id]

        # A fixed dependency graph permits optional omissions. Removing one
        # engine only disables its dependants, never unrelated applications.
        changed = True
        while changed:
            changed = False
            for component_id, value in list(candidates.items()):
                try:
                    core = candidates.get("core")
                    if core is None:
                        _reject("component_dependency_missing", "The compatible OfflineWerk core is unavailable.")
                    bounds = value["core_package_range"]
                    if (not _compare(core["version"], "ge", bounds["minimum"], versions)
                            or not _compare(core["version"], "lt", bounds["maximum_exclusive"], versions)):
                        _reject("component_core_incompatible", "The installed core version is outside this component's supported range.")
                    for dependency in value["dependencies"]:
                        candidate = candidates.get(dependency["id"])
                        if candidate is None:
                            _reject("component_dependency_missing", "A required component is unavailable: " + dependency["id"])
                        if (not _compare(candidate["version"], "ge", dependency["minimum"], versions)
                                or (dependency.get("maximum") and not _compare(candidate["version"], "le", dependency["maximum"], versions))):
                            _reject("component_dependency_incompatible", "A required component version is incompatible: " + dependency["id"])
                except _Unavailable as error:
                    unavailable[component_id] = _problem(component_id, error)
                    del candidates[component_id]
                    changed = True

        components = []
        for component_id in COMPONENT_IDS:
            if component_id not in candidates:
                continue
            value = candidates[component_id]
            # Do not expose the large package file list as browser status data.
            record = {key: copy.deepcopy(value[key]) for key in ("id", "type", "package", "version", "app_id", "source")}
            record.update({"mode": mode, "package_installed": mode == "installed", "entrypoint": _entrypoint(component_id),
                "standalone": _COMPONENTS[component_id]["standalone"],
                "extra_entrypoints": [url for url, _ in _COMPONENTS[component_id]["extras"]]})
            if component_id == "core":
                record["running_version"] = CORE_VERSION
                record["restart_required"] = mode == "installed" and value["version"] != CORE_VERSION
            components.append(record)
        return {"schema_version": 1, "mode": mode, "components": components,
                "unavailable": [unavailable[component_id] for component_id in COMPONENT_IDS if component_id in unavailable],
                "integrity_scope": "protected-metadata-package-versions-and-critical-files" if mode == "installed" else "declared-source-checkout"}

    def installed_versions(self):
        """Dependency baselines with explicit package_installed/mode evidence."""
        return {value["id"]: value for value in self.snapshot()["components"]}

    def frontend(self):
        result = []
        for value in self.snapshot()["components"]:
            if not value["entrypoint"]:
                continue
            view = "three" if value["id"] == "scene3d" else value["app_id"]
            common = {key: value[key] for key in ("id", "app_id", "version", "mode", "package_installed")}
            result.append({**common, "view_id": view, "entrypoint": value["entrypoint"], "standalone": value["standalone"]})
            for url, view in _COMPONENTS[value["id"]]["extras"]:
                result.append({**common, "view_id": view, "entrypoint": url, "standalone": False})
        return result

    def source_wrapper(self, url):
        if not isinstance(url, str):
            return None
        allowed = {"/apps/" + component_id + ".js": component_id
                   for component_id, spec in _COMPONENTS.items() if spec["register"]}
        component_id = allowed.get(url)
        if component_id is None:
            return None
        state = self.snapshot()
        if state["mode"] != "source-checkout" or component_id not in {value["id"] for value in state["components"]}:
            return None
        return _wrapper(component_id)


def snapshot():
    return ComponentInventory().snapshot()


def installed_versions():
    return ComponentInventory().installed_versions()


def frontend():
    return ComponentInventory().frontend()


def source_wrapper(url):
    return ComponentInventory().source_wrapper(url)
