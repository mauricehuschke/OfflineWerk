"""Real file/permission checks with synthetic dpkg inventory and real dpkg ordering."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import offlinewerk.runtime_components as runtime

_REAL_RUN = subprocess.run


class InventoryFixture(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="offlinewerk-runtime-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "system"
        self.root.mkdir()
        self.packages = {}
        self.queries = []
        for relative in ("usr/bin/dpkg", "usr/bin/dpkg-query", "var/lib/dpkg/status"):
            self.write(relative, b"fixed local fixture\n")
        self.patch("_SYSTEM_ROOT", self.root)
        # No chown privilege or real package installation is used. The expected
        # system owner is substituted, while modes, links and openat are real.
        self.patch("_SYSTEM_OWNER", os.getuid())
        self.patch("CORE_VERSION", "0.2.0")
        self.patch("__file__", str(self.root / runtime._PYTHON.lstrip("/") / "runtime_components.py"))
        patch = mock.patch.object(runtime.subprocess, "run", side_effect=self.runner)
        patch.start()
        self.addCleanup(patch.stop)

    def patch(self, key, value):
        patch = mock.patch.object(runtime, key, value)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, relative, data):
        path = self.root / relative.lstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o644)
        return path

    def runner(self, command, **kwargs):
        if command[0] == "/usr/bin/dpkg-query":
            self.queries.append((command, kwargs))
            lines = []
            for package, values in self.packages.items():
                lines.append("\t".join([values["status"], package, values["version"], values["architecture"],
                                         values["source_package"], values["source_version"]]))
            return SimpleNamespace(returncode=0 if len(lines) == len(runtime.COMPONENT_IDS) else 1,
                                   stdout="\n".join(lines) + ("\n" if lines else ""), stderr="")
        self.assertEqual(command[0:2], ["/usr/bin/dpkg", "--compare-versions"])
        return _REAL_RUN(command, **kwargs)

    def install(self, *component_ids):
        for component_id in component_ids:
            for dependency in runtime._dependencies(component_id):
                if runtime._package(dependency) not in self.packages:
                    self.install(dependency)
            spec = runtime._COMPONENTS[component_id]
            entries = []
            for relative in runtime._critical(component_id):
                path = runtime._PYTHON + relative
                data = ("// fixture for " + component_id + ":" + relative + "\n").encode()
                self.write(path, data)
                entries.append({"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            value = {"schema_version": 1, "id": component_id, "type": spec["type"],
                "package": runtime._package(component_id), "version": "0.2.0", "app_id": spec["app_id"],
                "base": "debian-13", "architectures": ["all"], "core_api": {"min": 1, "max": 1},
                "data_layout": {"min": 2, "max": 2},
                "state_schema": {"read": {"min": 1, "max": 1}, "write": {"min": 1, "max": 1}, "after": 1},
                "migration": "none", "dependencies": [{"id": dep, "minimum": "0.2.0"} for dep in runtime._dependencies(component_id)],
                "core_package_range": {"minimum": "0.2.0", "maximum_exclusive": "0.3.0"},
                "source": {"license": "MIT", "url": runtime.REPOSITORY, "revision": "a" * 40,
                           "archive": "offlinewerk-components-source.tar.xz", "archive_sha256": "b" * 64,
                           "tree_sha256": "c" * 64, "source_package": "offlinewerk", "source_version": "0.2.0"},
                "files": entries}
            if runtime._entrypoint(component_id):
                value["entrypoint"] = runtime._entrypoint(component_id)
            if spec["standalone"]:
                value["standalone"] = True
            if spec["extras"]:
                value["extra_entrypoints"] = [entry for entry, _ in spec["extras"]]
            self.save(component_id, value)
            self.packages[value["package"]] = {"status": "install ok installed", "version": "0.2.0", "architecture": "all",
                                              "source_package": "offlinewerk", "source_version": "0.2.0"}

    def manifest_path(self, component_id):
        return self.root / runtime._MANIFESTS.lstrip("/") / (component_id + ".json")

    def read(self, component_id):
        return json.loads(self.manifest_path(component_id).read_text())

    def save(self, component_id, value):
        self.write(runtime._MANIFESTS + component_id + ".json", json.dumps(value).encode())

    def state(self):
        value = runtime.snapshot()
        return {entry["id"]: entry for entry in value["components"]}, {entry["id"]: entry for entry in value["unavailable"]}

    def unavailable(self, component_id, code):
        usable, missing = self.state()
        self.assertNotIn(component_id, usable)
        self.assertEqual(missing[component_id]["code"], code)
        return missing

    def source(self):
        source = Path(self.temporary.name) / "checkout"
        source.mkdir()
        for relative in ("src/offlinewerk/runtime_components.py", "src/offlinewerk/__init__.py", "LICENSE", "README.md",
                         "scripts/build-components.py", "packaging/bin/offlinewerk"):
            path = source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("recognized source fixture\n")
        rows = []
        for component_id, spec in runtime._COMPONENTS.items():
            row = {"id": component_id, "type": spec["type"], "package": runtime._package(component_id),
                   "app_id": spec["app_id"], "version": "0.2.0", "components": list(spec["dependencies"]), "files": []}
            if spec["register"]:
                row["register"] = spec["register"]
            if spec["entrypoint"]:
                row["entrypoint"] = spec["entrypoint"]
            if spec["standalone"]:
                row["standalone"] = True
            if spec["extras"]:
                row["extra_entrypoints"] = [entry for entry, _ in spec["extras"]]
            rows.append(row)
            for relative in runtime._critical(component_id, source=True):
                path = source / "src/offlinewerk" / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("source fixture for " + relative + "\n")
        declaration = {"schema_version": 1, "repository": runtime.REPOSITORY, "core_abi": {"min": "0.2.0", "max_exclusive": "0.3.0"},
                       "data_layout": 2, "state_schema": {"read": [1, 1], "write": [1, 1]}, "source_package": "offlinewerk",
                       "license": "MIT", "required_image_components": list(runtime.COMPONENT_IDS), "components": rows}
        path = source / "profiles/component-packages.json"
        path.parent.mkdir()
        path.write_text(json.dumps(declaration))
        self.patch("__file__", str(source / "src/offlinewerk/runtime_components.py"))
        return source, path


class InstalledInventoryTests(InventoryFixture):
    def test_core_only_is_usable_and_optional_apps_are_missing(self):
        self.install("core", "dashboard")
        state = runtime.snapshot()
        self.assertEqual(state["mode"], "installed")
        self.assertEqual({entry["id"] for entry in state["components"]}, {"core", "dashboard"})
        self.assertEqual(len(state["unavailable"]), 15)
        self.assertTrue(all(entry["package_installed"] for entry in state["components"]))
        frontend = runtime.frontend()
        self.assertEqual([(entry["view_id"], entry["standalone"]) for entry in frontend], [("dashboard", True)])

    def test_complete_fixed_frontend_and_independently_updated_app(self):
        self.install(*runtime.COMPONENT_IDS)
        value = self.read("files")
        value["version"] = "0.2.9-1"
        self.save("files", value)
        self.packages["offlinewerk-app-files"]["version"] = "0.2.9-1"
        versions = runtime.installed_versions()
        self.assertEqual(len(versions), 17)
        self.assertEqual(versions["files"]["version"], "0.2.9-1")
        entries = {row["view_id"]: row for row in runtime.frontend()}
        self.assertEqual(entries["files"]["entrypoint"], "/apps/files.js")
        self.assertEqual(entries["imports"]["entrypoint"], "/import-view.js")
        self.assertEqual(entries["imports"]["id"], "cloud")
        self.assertEqual(entries["three"]["entrypoint"], "/scene3d-view.js")
        self.assertEqual(entries["three"]["id"], "scene3d")
        self.assertIsNone(runtime.source_wrapper("/apps/files.js"))

    def test_query_uses_fixed_packages_database_and_clean_environment(self):
        self.install("core")
        with mock.patch.dict(os.environ, {"DPKG_ADMINDIR": "/tmp/untrusted", "DPKG_ROOT": "/media/disk"}):
            runtime.snapshot()
        command, arguments = self.queries[0]
        self.assertIn("--admindir=/var/lib/dpkg", command)
        self.assertNotIn("DPKG_ADMINDIR", arguments["env"])
        self.assertNotIn("DPKG_ROOT", arguments["env"])
        self.assertEqual(set(command[4:]), {runtime._package(item) for item in runtime.COMPONENT_IDS})
        self.assertFalse(arguments.get("shell", False))

    def test_dpkg_missing_unconfigured_version_source_and_architecture(self):
        self.install("files", "dashboard")
        package = self.packages["offlinewerk-app-files"]
        for key, new, code in (
            ("version", "0.2.1", "package_version_mismatch"),
            ("status", "install ok unpacked", "package_not_configured"),
            ("architecture", "amd64", "package_identity_mismatch"),
            ("source_package", "foreign", "package_identity_mismatch"),
            ("source_version", "0.9.0", "package_identity_mismatch"),
        ):
            with self.subTest(key=key):
                before = package[key]
                package[key] = new
                self.unavailable("files", code)
                package[key] = before
        del self.packages["offlinewerk-app-files"]
        self.unavailable("files", "package_not_installed")
        self.assertIn("dashboard", runtime.installed_versions())

    def test_unconfigured_engine_only_disables_its_dependants(self):
        self.install("files", "dashboard", "outdoors")
        self.packages["offlinewerk-connector-library"]["status"] = "install reinstreq half-installed"
        self.unavailable("library", "package_not_configured")
        self.unavailable("files", "component_dependency_missing")
        self.assertIn("outdoors", runtime.installed_versions())
        self.assertIn("dashboard", runtime.installed_versions())

    def test_manifest_malformed_duplicate_keys_unknown_fields_and_types(self):
        self.install("files")
        original = self.manifest_path("files").read_bytes()
        for raw in (b"{", b"[]", b'{"schema_version":1,"schema_version":1}', b'{"schema_version":NaN}'):
            with self.subTest(raw=raw):
                self.manifest_path("files").write_bytes(raw)
                self.unavailable("files", "invalid_component_manifest")
        self.manifest_path("files").write_bytes(original)
        value = self.read("files")
        value["schema_version"] = True
        self.save("files", value)
        self.unavailable("files", "invalid_component_manifest")
        value["schema_version"] = 1
        value["shell"] = "/bin/sh"
        self.save("files", value)
        self.unavailable("files", "invalid_component_manifest")

    def test_fixed_identity_and_entrypoints_reject_alternate_code(self):
        self.install("files")
        original = self.read("files")
        for key, new, code in (
            ("id", "evil", "component_identity_mismatch"),
            ("type", "connector", "component_identity_mismatch"),
            ("package", "offlinewerk-app-media", "component_identity_mismatch"),
            ("app_id", "dashboard", "component_identity_mismatch"),
            ("entrypoint", "https://attacker.invalid/code.js", "invalid_component_entrypoint"),
            ("entrypoint", "/apps/../private.js", "invalid_component_entrypoint"),
            ("extra_entrypoints", ["/media/disk/code.js"], "invalid_component_entrypoint"),
        ):
            with self.subTest(key=key, value=new):
                value = copy.deepcopy(original)
                value[key] = new
                self.save("files", value)
                self.unavailable("files", code)

    def test_manifest_and_code_permissions_and_owners(self):
        self.install("files")
        for path in (self.manifest_path("files"), self.root / runtime._PYTHON.lstrip("/") / "static/apps/files.js"):
            with self.subTest(path=path):
                path.chmod(0o666)
                self.unavailable("files", "unsafe_component_permissions")
                path.chmod(0o644)
        ancestor = self.manifest_path("files").parent
        ancestor.chmod(0o777)
        self.unavailable("core", "unsafe_component_permissions")
        ancestor.chmod(0o755)
        with mock.patch.object(runtime, "_SYSTEM_OWNER", os.getuid() + 1):
            self.unavailable("core", "unsafe_component_permissions")

    def test_manifest_and_ancestor_symlinks_are_not_followed(self):
        self.install("files")
        manifest = self.manifest_path("files")
        saved = manifest.with_suffix(".saved")
        manifest.rename(saved)
        manifest.symlink_to(saved.name)
        self.unavailable("files", "unsafe_component_path")
        manifest.unlink()
        saved.rename(manifest)
        static = self.root / runtime._PYTHON.lstrip("/") / "static"
        alternate = static.with_name("static-real")
        static.rename(alternate)
        static.symlink_to(alternate.name, target_is_directory=True)
        self.unavailable("files", "unsafe_component_path")

    def test_missing_changed_and_unlisted_critical_code(self):
        self.install("files")
        entry = self.root / runtime._PYTHON.lstrip("/") / "static/apps/files.js"
        original = entry.read_bytes()
        entry.write_bytes(original + b"changed")
        self.unavailable("files", "component_file_changed")
        entry.unlink()
        self.unavailable("files", "component_file_missing")
        entry.write_bytes(original)
        value = self.read("files")
        value["files"] = [{"path": "/usr/share/doc/offlinewerk-app-files/copyright", "sha256": "a" * 64, "bytes": 1}]
        self.save("files", value)
        self.unavailable("files", "component_file_missing")

    def test_file_metadata_rejects_traversal_hdd_duplicate_and_unknown_code(self):
        self.install("files")
        original = self.read("files")
        for path in ("/media/data/evil.js", "/usr/share/offlinewerk/../code.js", "/usr/lib/python3/dist-packages/offlinewerk/evil.js"):
            with self.subTest(path=path):
                value = copy.deepcopy(original)
                value["files"].append({"path": path, "sha256": "a" * 64, "bytes": 1})
                self.save("files", value)
                self.unavailable("files", "unsafe_component_path")
        value = copy.deepcopy(original)
        value["files"].append(value["files"][0])
        self.save("files", value)
        self.unavailable("files", "unsafe_component_path")

    def test_core_api_layout_schema_and_core_range(self):
        self.install("files")
        original = self.read("files")
        for key, value in (("core_api", {"min": 2, "max": 2}), ("data_layout", {"min": 3, "max": 3}),
                           ("state_schema", {"read": {"min": 1, "max": 1}, "write": {"min": 1, "max": 1}, "after": 2})):
            with self.subTest(key=key):
                changed = copy.deepcopy(original)
                changed[key] = value
                self.save("files", changed)
                self.unavailable("files", "component_incompatible")
        changed = copy.deepcopy(original)
        changed["core_package_range"]["minimum"] = "0.2.5"
        self.save("files", changed)
        self.unavailable("files", "component_core_incompatible")

    def test_missing_altered_and_too_new_dependency_requirements(self):
        self.install("files")
        original = self.read("files")
        for dependencies in ([], [{"id": "core", "minimum": "0.2.0"}, {"id": "unknown", "minimum": "0.2.0"}]):
            changed = copy.deepcopy(original)
            changed["dependencies"] = dependencies
            self.save("files", changed)
            self.unavailable("files", "invalid_component_dependencies")
        changed = copy.deepcopy(original)
        changed["dependencies"][1]["minimum"] = "0.2.7"
        self.save("files", changed)
        self.unavailable("files", "component_dependency_incompatible")
        self.save("files", original)
        self.manifest_path("library").unlink()
        self.unavailable("files", "component_dependency_missing")

    def test_query_errors_duplicates_and_malformed_output_fail_closed(self):
        self.install("core")
        for result in (SimpleNamespace(returncode=2, stdout="", stderr="fatal"),
                       SimpleNamespace(returncode=0, stdout="wrong record\n", stderr=""),
                       SimpleNamespace(returncode=0, stdout="install ok installed\tofflinewerk\t0.2.0\tall\tofflinewerk\t0.2.0\n" * 2, stderr="")):
            with self.subTest(result=result), mock.patch.object(runtime, "_command", return_value=result):
                self.unavailable("core", "package_query_failed")
        with mock.patch.object(runtime.subprocess, "run", side_effect=subprocess.TimeoutExpired("dpkg-query", 10)):
            self.unavailable("core", "package_query_failed")

    def test_status_refresh_observes_removed_and_restored_code(self):
        self.install("files")
        self.assertIn("files", runtime.installed_versions())
        path = self.root / runtime._PYTHON.lstrip("/") / "static/apps/files.js"
        data = path.read_bytes()
        path.unlink()
        self.unavailable("files", "component_file_missing")
        path.write_bytes(data)
        self.assertIn("files", runtime.installed_versions())

    def test_unknown_manifests_are_never_discovered_as_plugins(self):
        self.install("core")
        self.write(runtime._MANIFESTS + "evil.json", b'{"entrypoint":"/media/disk/evil.js"}')
        self.assertEqual(set(runtime.installed_versions()), {"core"})
        self.assertEqual(runtime.frontend(), [])


class SourceCheckoutTests(InventoryFixture):
    def test_fixed_source_checkout_is_explicitly_not_apt_installed(self):
        source, _ = self.source()
        state = runtime.snapshot()
        self.assertEqual(state["mode"], "source-checkout")
        self.assertEqual(len(state["components"]), 17)
        self.assertFalse(any(entry["package_installed"] for entry in state["components"]))
        self.assertEqual(self.queries, [])
        self.assertTrue(all(entry["source"]["revision"] is None for entry in state["components"]))
        text = runtime.source_wrapper("/apps/files.js")
        self.assertIn("import registerShared from '/media-view.js';", text)
        self.assertIn("if (id === 'files') kit.register(id, view);", text)
        self.assertFalse((source / "src/offlinewerk/static/apps/files.js").exists())
        for path in ("/apps/evil.js", "/apps/files.js?x", "/apps/../files.js", "/apps/%66iles.js", "/import-view.js", None):
            self.assertIsNone(runtime.source_wrapper(path))

    def test_source_profile_cannot_add_entrypoints_or_change_core_identity(self):
        _, path = self.source()
        original = json.loads(path.read_text())
        for change in ("register", "core-version", "dependencies", "unknown", "path"):
            with self.subTest(change=change):
                value = copy.deepcopy(original)
                row = next(row for row in value["components"] if row["id"] == "files")
                if change == "register":
                    row["register"] = "../../media/evil.js"
                elif change == "core-version":
                    value["components"][0]["version"] = "0.1.0"
                elif change == "dependencies":
                    row["components"] = []
                elif change == "unknown":
                    row["id"] = "custom-plugin"
                else:
                    row["files"] = ["/media/drive/evil.py"]
                path.write_text(json.dumps(value))
                self.assertEqual(runtime.frontend(), [])
                self.assertIsNone(runtime.source_wrapper("/apps/files.js"))

    def test_missing_source_engine_disables_only_dependent_apps(self):
        source, _ = self.source()
        (source / "src/offlinewerk/library.py").unlink()
        self.unavailable("library", "component_file_missing")
        self.unavailable("files", "component_dependency_missing")
        self.assertIsNone(runtime.source_wrapper("/apps/files.js"))
        self.assertIn("outdoors", runtime.installed_versions())
        self.assertIsNotNone(runtime.source_wrapper("/apps/outdoors.js"))

    def test_source_symlink_cannot_supply_required_backend(self):
        source, _ = self.source()
        target = source / "src/offlinewerk/library.py"
        target.unlink()
        target.symlink_to(source / "src/offlinewerk/catalog.py")
        self.unavailable("library", "unsafe_component_path")
        self.assertIsNone(runtime.source_wrapper("/apps/files.js"))

    def test_unrecognized_location_or_profile_never_uses_environment_override(self):
        source, profile = self.source()
        profile.unlink()
        with mock.patch.dict(os.environ, {"OFFLINEWERK_COMPONENTS": str(source), "OFFLINEWERK_SOURCE": str(source)}):
            self.unavailable("core", "unrecognized_installation")
            self.assertIsNone(runtime.source_wrapper("/apps/files.js"))
        with mock.patch.object(runtime, "__file__", "/media/library/runtime_components.py"):
            self.unavailable("core", "unrecognized_installation")


if __name__ == "__main__":
    unittest.main()
