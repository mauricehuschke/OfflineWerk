"""Real tiny Debian/Ed25519 fixtures exercise package transport, not OS acceptance."""
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

from offlinewerk.components import canonical, compatible, verify_envelope
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / "scripts" / (name + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


build = load("build-components")
catalog = load("component-catalog")


@unittest.skipUnless(shutil.which("dpkg-deb"), "real dpkg-deb is required")
class ComponentPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "synthetic-source"
        self.root.mkdir()
        for name in ("scripts/build-components.py", "LICENSE", "src/offlinewerk/__init__.py", "packaging/debian/postinst", "packaging/debian/prerm", "packaging/debian/postrm"):
            target = self.root / name; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        profile = json.loads((ROOT / "profiles/component-packages.json").read_text())
        # An explicit older synthetic baseline keeps this independent-version
        # case stable while the actual product version continues to advance.
        (self.root / "src/offlinewerk/__init__.py").write_text('__version__ = "0.2.0"\n')
        profile["core_abi"]["min"] = "0.2.0"
        for item in profile["components"]:
            item["version"] = "0.2.0"
        profile["components"] = [copy.deepcopy(item) for item in profile["components"] if item["id"] in {"core", "library", "media"}]
        profile["required_image_components"] = [item["id"] for item in profile["components"]]
        for item in profile["components"]:
            if item["id"] == "media": item["version"] = "0.2.1"
        self.profile = profile
        build.write_json(self.root / "profiles/component-packages.json", profile)
        self.packages = Path(self.temp.name) / "packages"; self.packages.mkdir()
        source = build.snapshot_source(self.root, self.packages, 1796083200)
        self.index = {"schema_version": 1, "complete": True, "profile_sha256": build.digest(self.root / "profiles/component-packages.json"),
                      "required_image_components": profile["required_image_components"], "source": source, "packages": []}
        for component in profile["components"]:
            stage = Path(self.temp.name) / component["id"]; stage.mkdir()
            manifest = build.component_manifest(component, profile, source)
            manifest["files"] = [{"path": "/usr/share/explicit-test-fixture/" + component["id"], "bytes": 7, "sha256": hashlib.sha256(b"fixture").hexdigest()}]
            payload = stage / manifest["files"][0]["path"].lstrip("/"); payload.parent.mkdir(parents=True); payload.write_bytes(b"fixture")
            build.write_json(stage / "usr/share/offlinewerk/components" / (component["id"] + ".json"), manifest)
            build.controls(self.root, stage, component, profile, source)
            for script in (stage / "DEBIAN").iterdir():
                if script.name in {"postinst", "prerm", "postrm"}: script.chmod(0o755)
            deb = self.packages / f"{component['package']}_{component['version']}_all.deb"
            subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(stage), str(deb)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            self.index["packages"].append({"id": component["id"], "type": component["type"], "package": component["package"], "version": component["version"],
                                           "architecture": "all", "file": deb.name, "bytes": deb.stat().st_size, "sha256": build.digest(deb), "manifest": manifest})
        build.write_json(self.packages / "packages.json", self.index)

    def test_independent_version_and_breaks_replaces_are_real_control_fields(self):
        result = build.validate_package_set(self.packages, self.root)
        media = next(item for item in result["packages"] if item["id"] == "media")
        self.assertEqual(media["version"], "0.2.1")
        self.assertEqual(result["source"]["source_version"], "0.2.0")
        raw = subprocess.check_output(["dpkg-deb", "--field", str(self.packages / media["file"])], text=True)
        self.assertIn("Breaks: offlinewerk (<< 0.2.0)", raw)
        self.assertIn("Replaces: offlinewerk (<< 0.2.0)", raw)
        self.assertIn("offlinewerk-connector-library (>= 0.2.0)", raw)
        self.assertIn("offlinewerk (<< 0.3.0)", raw)

    def test_real_unsigned_bundle_signs_and_passes_m3_in_dependency_order(self):
        output = Path(self.temp.name) / "bundle"
        report = catalog.prepare(self.packages, output, channel="preview", sequence=12, source_root=self.root)
        self.assertFalse(report["activation_ready"])
        self.assertFalse((output / "catalog.json").exists())
        value = json.loads((output / "catalog.unsigned.json").read_text())
        self.assertEqual([item["id"] for item in value["components"]], ["core", "library", "media"])
        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        key_id = hashlib.sha256(public).hexdigest()
        envelope = {"signed": value, "signatures": [{"key_id": key_id, "signature": base64.b64encode(private.sign(canonical(value))).decode()}]}
        trust = {"keys": [{"id": key_id, "public_key": base64.b64encode(public).decode(), "roles": ["code"], "components": ["*"]}], "revoked_key_ids": []}
        checked = verify_envelope(envelope, trust)
        installed = {}
        for item in checked["components"]:
            compatible(item, installed, arch="amd64")
            compatible(item, installed, arch="arm64")
            self.assertEqual(item["core_api"], [1, 1])
            self.assertEqual(item["state_schema"]["read"], [1, 1])
            self.assertEqual(build.digest(output / item["artifact"]["file"]), item["artifact"]["sha256"])
            installed[item["id"]] = item

    def test_partial_bundle_keeps_dependencies_without_reinstalling_the_core(self):
        output = Path(self.temp.name) / "partial"
        catalog.prepare(self.packages, output, channel="preview", sequence=13, source_root=self.root, selected=["media"])
        values = json.loads((output / "catalog.unsigned.json").read_text())["components"]
        self.assertEqual([item["id"] for item in values], ["media"])
        self.assertEqual({item["id"] for item in values[0]["dependencies"]}, {"core", "library"})

    def test_tampered_missing_and_extra_packages_are_rejected_before_bundle_write(self):
        artifact = self.packages / self.index["packages"][0]["file"]
        original = artifact.read_bytes(); artifact.write_bytes(original + b"tampered")
        with self.assertRaises(ValueError): build.validate_package_set(self.packages, self.root)
        artifact.write_bytes(original)
        extra = self.packages / "offlinewerk-unlisted_1_all.deb"; extra.write_bytes(original)
        with self.assertRaises(ValueError): build.validate_package_set(self.packages, self.root)
        extra.unlink(); artifact.unlink()
        output = Path(self.temp.name) / "never-created"
        with self.assertRaises(ValueError): catalog.prepare(self.packages, output, channel="preview", sequence=1, source_root=self.root)
        self.assertFalse(output.exists())

    def test_source_snapshot_hash_and_missing_required_final_code_are_enforced(self):
        archive = self.packages / self.index["source"]["archive"]
        archive.write_bytes(b"not the original source")
        with self.assertRaises(ValueError): build.validate_package_set(self.packages, self.root)
        with self.assertRaisesRegex(ValueError, "Required core input"):
            build.assignments(self.root, self.profile)


if __name__ == "__main__":
    unittest.main()
