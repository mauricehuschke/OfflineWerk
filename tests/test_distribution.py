"""Exercise build boundaries and the real release exporter without building an OS."""
import importlib.util
import base64
import copy
import io
import json
import re
import shutil
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("distribution", ROOT / "scripts/build-distribution.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory(prefix="offlinewerk-export-build-")
        cls.addClassCleanup(cls.shared.cleanup)
        cls.package_evidence = None

    def real_package_evidence(self):
        """Build/extract real packages once; no package is installed on the host."""
        cls = type(self)
        if cls.package_evidence is not None:
            return cls.package_evidence
        if not shutil.which("dpkg-deb") or importlib.util.find_spec("markdown") is None:
            self.skipTest("dpkg-deb and python3-markdown are required for actual package/export tests")
        directory = Path(cls.shared.name)
        output, image_root = directory / "packages", directory / "image"
        run = subprocess.run(["bash", str(ROOT / "scripts/build-deb.sh"), str(output)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        package_set = json.loads((output / "packages.json").read_text())
        declarations = json.loads((ROOT / "profiles/component-packages.json").read_text())
        self.assertTrue(package_set["complete"])
        self.assertEqual(len(package_set["packages"]), 18)
        self.assertEqual({item["id"] for item in package_set["packages"]}, set(declarations["required_image_components"]))
        rows = []
        for package in package_set["packages"]:
            artifact = output / package["file"]
            control = subprocess.run(["dpkg-deb", "--field", str(artifact)], capture_output=True, text=True, check=True).stdout
            fields = dict(line.split(": ", 1) for line in control.splitlines() if ": " in line and not line.startswith(" "))
            source = re.fullmatch(r"([^ ]+) \(([^)]+)\)", fields["Source"])
            self.assertIsNotNone(source)
            rows.append("\t".join(["installed", fields["Package"], fields["Version"], fields["Architecture"], source[1], source[2]]))
            subprocess.run(["dpkg-deb", "--extract", str(artifact), str(image_root)], check=True)
        raw_packages = "\n".join(rows) + "\n"
        # The dpkg records describe these extracted packages. File checks,
        # hashes and metadata checks use the real extraction, not fabricated
        # component receipts or a monkeypatched verification result.
        installed = builder.load_script("component-inventory").collect(image_root, raw_packages=raw_packages)
        self.assertTrue(installed["complete"])
        (image_root / "etc").mkdir(exist_ok=True)
        (image_root / "etc/os-release").write_text("ID=debian\nVERSION_ID=13\nVERSION_CODENAME=trixie\n")
        (image_root / "etc/fstab").write_text("# Disposable image fixture; no real mount.\n")
        memory = builder.load_script("apply-memory-policy").configure(image_root, "pc-amd64", apply=True)
        update_trust = builder.load_script("apply-update-trust").configure(image_root, "pc-amd64", apply=True)
        self.assertFalse(memory["host_swap_commands_executed"])
        own_dir = directory / "distribution-source"
        own_dir.mkdir()
        source_archive = builder.own_source(own_dir)
        cls.package_evidence = {"directory": output, "package_set": package_set, "installed": installed,
                                "memory": memory, "update_trust": update_trust, "image_root": image_root, "raw_packages": raw_packages, "source_archive": source_archive,
                                "source_inputs": own_dir / "source-inputs.json"}
        return cls.package_evidence

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def test_plans_are_native_distinct_and_read_only(self):
        for target, arch, suffix in [("pc-amd64", "amd64", ".iso"), ("raspberrypi-arm64", "arm64", ".img.xz")]:
            work, output = self.base / target, self.base / (target + "-out")
            result = subprocess.run(["python3", str(ROOT / "scripts/build-distribution.py"), "--target", target,
                                     "--workdir", str(work), "--output", str(output), "--plan"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["architecture"], arch)
            self.assertTrue(plan["image"].endswith(suffix))
            self.assertEqual(plan["product"], "OfflineWerk OS")
            self.assertEqual(plan["hardware_qualification"], "unqualified")
            self.assertTrue(plan["successor_contract"]["runtime_enabled"])
            self.assertFalse(work.exists())
            self.assertFalse(output.exists())

    def test_existing_data_symlinks_and_nested_output_are_refused(self):
        important = self.base / "important"
        important.mkdir()
        (important / "notes").write_text("keep")
        with self.assertRaises(builder.BuildError):
            builder.empty_destination(important)
        link = self.base / "link"
        link.symlink_to(important, target_is_directory=True)
        with self.assertRaises(builder.BuildError):
            builder.empty_destination(link / "new")
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(builder.main(["--target", "pc-amd64", "--plan", "--workdir", str(self.base / "new"),
                                           "--output", str(self.base / "new/inside")]), 1)
        self.assertEqual((important / "notes").read_text(), "keep")
        with self.assertRaises(builder.BuildError):
            builder.empty_destination(ROOT / "src/build-recursion")

    def test_no_root_fails_before_network_or_build(self):
        with mock.patch.object(builder.os, "geteuid", return_value=1000), \
             mock.patch.object(builder.subprocess, "run") as run:
            with self.assertRaises(builder.BuildError):
                builder.host_preflight("pc-amd64", self.base / "work", self.base / "out")
            run.assert_not_called()

    def test_source_freeze_captures_changes_and_excludes_secrets_and_outputs(self):
        source_root = self.base / "repo"
        (source_root / "scripts").mkdir(parents=True)
        (source_root / "scripts/build.sh").write_text("#!/bin/sh\necho changed\n")
        (source_root / "scripts/build.sh").chmod(0o755)
        (source_root / "rclone.conf").write_text("secret")
        (source_root / "dist").mkdir()
        (source_root / "dist/private").write_text("private")
        work = self.base / "work"
        work.mkdir()
        with mock.patch.object(builder, "ROOT", source_root):
            archive = builder.own_source(work)
            frozen = builder.freeze_source(archive, work)
        (source_root / "scripts/build.sh").write_text("changed after snapshot")
        self.assertIn("echo changed", (frozen / "scripts/build.sh").read_text())
        self.assertTrue((frozen / "scripts/build.sh").stat().st_mode & 0o111)
        self.assertFalse((frozen / "rclone.conf").exists())
        self.assertFalse((frozen / "dist").exists())

    def test_source_extraction_rejects_traversal(self):
        archive = self.base / "bad.tar.xz"
        with tarfile.open(archive, "w:xz") as tar:
            info = tarfile.TarInfo("offlinewerk/../../escaped")
            info.size = 3
            tar.addfile(info, io.BytesIO(b"bad"))
        with self.assertRaises(builder.BuildError):
            builder.freeze_source(archive, self.base)
        self.assertFalse((self.base / "escaped").exists())

    def image_fixture(self, target="pc-amd64"):
        # Sparse format fixture, deliberately not a bootable or deliverable image.
        path = self.base / "test-format-fixture"
        with path.open("wb") as handle:
            handle.truncate(32 * 1024 * 1024)
            if target == "pc-amd64":
                handle.seek(16 * 2048 + 1)
                handle.write(b"CD001")
            else:
                handle.write(b"\xfd7zXZ\x00")
        return path

    def test_image_presence_and_format_are_required(self):
        path = self.base / "missing"
        with self.assertRaises(builder.BuildError):
            builder.check_image(path, "pc-amd64")
        path = self.image_fixture()
        builder.check_image(path, "pc-amd64")
        with self.assertRaises(builder.BuildError):
            builder.check_image(path, "raspberrypi-arm64")
        path.write_text("an error message is not an ISO")
        with self.assertRaises(builder.BuildError):
            builder.check_image(path, "pc-amd64")

    def export_fixture(self):
        profile = json.loads((ROOT / "profiles/comaps-amd64.json").read_text())
        receipt = self.base / "receipt.json"
        receipt.write_text(json.dumps({**profile, "signatures_verified": True,
                                       "embedded_manifest_sha256": profile["source_lock"]["sha256"]}))
        evidence = self.real_package_evidence()
        packages = self.base / "packages.tsv"
        packages.write_text(evidence["raw_packages"])
        source = evidence["source_archive"]
        shutil.copyfile(evidence["source_inputs"], self.base / "source-inputs.json")
        own = evidence["package_set"]["source"]
        component_receipt, memory_receipt = self.base / "components.json", self.base / "memory-policy.json"
        component_receipt.write_text(json.dumps(evidence["installed"]))
        memory_receipt.write_text(json.dumps(evidence["memory"]))
        trust_receipt = self.base / "update-trust.json"
        trust_receipt.write_text(json.dumps(evidence["update_trust"]))
        own_receipt, package_receipt = self.base / "component-source.json", self.base / "component-packages.json"
        own_receipt.write_text(json.dumps(own))
        package_receipt.write_text(json.dumps(evidence["package_set"]))
        apt_inventory = self.base / "apt-source-inventory.json"
        apt_inventory.write_text(json.dumps({"complete": True, "own_source_receipt": own,
            "excluded_own_source_packages": [item["package"] for item in evidence["package_set"]["packages"]]}))
        brand_manifest = ROOT / "packaging/branding/manifest.json"
        brand = json.loads(brand_manifest.read_text())
        branding = self.base / "branding.json"
        # A receipt fixture exercises export verification, not real boot/display.
        branding.write_text(json.dumps({
            "schema_version": 1, "product": "OfflineWerk OS", "target": "pc-amd64",
            "version": builder.version(), "scope": "image-configuration-only",
            "brand_revision": brand["revision"], "manifest_sha256": builder.sha256(brand_manifest),
            "asset_sha256": {item["path"]: item["sha256"] for item in brand["assets"]},
            "base_os_release": {"ID": "debian", "VERSION_ID": "13", "VERSION_CODENAME": "trixie"},
            "base_os_release_sha256": "a" * 64,
            "wallpaper": "/usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg",
            "user_wallpaper_preferences": "unchanged"}))
        result = {"image": str(self.image_fixture()), "architecture": "amd64",
                  "packages_inventory": str(packages), "runtime_receipt": str(receipt),
                  "branding_receipt": str(branding), "component_receipt": str(component_receipt),
                  "memory_policy_receipt": str(memory_receipt), "component_source_receipt": str(own_receipt),
                  "update_trust_receipt": str(trust_receipt),
                  "component_package_receipt": str(package_receipt), "component_packages_dir": str(evidence["directory"]),
                  "source_inventory": str(apt_inventory),
                  "source_artifacts": [str(evidence["directory"] / own["archive"])]}
        output = self.base / "output"
        output.mkdir()
        return result, output, source

    def test_export_checks_receipt_before_publishing(self):
        result, output, source = self.export_fixture()
        receipt = Path(result["runtime_receipt"])
        data = json.loads(receipt.read_text())
        data["ostree_commit"] = "0" * 64
        receipt.write_text(json.dumps(data))
        with self.assertRaises(builder.BuildError):
            builder.export_download("pc-amd64", result, self.base, output, source)
        self.assertEqual(list(output.iterdir()), [])

    def test_real_packages_allow_only_receipt_bound_public_trust_configuration(self):
        from test_image_update_trust import public_policy
        evidence = self.real_package_evidence()
        image = self.base / "configured-image"
        shutil.copytree(evidence["image_root"], image, symlinks=True)
        policy = self.base / "selected-trust.json"
        trust = builder.load_script("apply-update-trust")
        policy.write_bytes(trust.canonical(public_policy()))
        trust.configure(image, "pc-amd64", policy, apply=True)
        inventory = builder.load_script("component-inventory")
        receipt = inventory.collect(image, raw_packages=evidence["raw_packages"])
        core = next(item for item in receipt["components"] if item["manifest"]["id"] == "core")
        self.assertEqual(len(core["configuration_overrides"]), 1)
        self.assertEqual(core["configuration_overrides"][0]["path"], trust.POLICY_PATH)
        inventory.verify_receipt(receipt, json.loads((ROOT / "profiles/component-packages.json").read_text()))
        installed_policy = image / trust.POLICY_PATH.lstrip("/")
        changed = json.loads(installed_policy.read_text())
        changed["keys"][0]["roles"] = ["content"]
        installed_policy.write_bytes(trust.canonical(changed))
        with self.assertRaisesRegex(ValueError, "differs"):
            inventory.collect(image, raw_packages=evidence["raw_packages"])

    def test_export_refuses_unbound_or_missing_image_update_trust(self):
        result, output, source = self.export_fixture()
        path = Path(result["update_trust_receipt"])
        value = json.loads(path.read_text())
        value["policy_sha256"] = "0" * 64
        path.write_text(json.dumps(value))
        with self.assertRaises(builder.BuildError):
            builder.export_download("pc-amd64", result, self.base, output, source)
        self.assertEqual(list(output.iterdir()), [])
        path.unlink()
        with self.assertRaises(builder.BuildError):
            builder.export_download("pc-amd64", result, self.base, output, source)

    def test_export_generates_real_checksums_and_never_claims_boot_testing(self):
        result, output, source = self.export_fixture()
        with mock.patch.object(builder, "render_guides"):
            manifest = builder.export_download("pc-amd64", result, self.base, output, source)
        builder.checksums(output)
        for line in (output / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ", 1)
            self.assertEqual(builder.sha256(output / name), digest)
        self.assertEqual(manifest["validation"]["boot"], "not-performed-by-builder")
        self.assertFalse(manifest["public_release_ready"])
        self.assertEqual(manifest["product"], "OfflineWerk OS")
        self.assertEqual(manifest["hardware_candidates"], ["thinkpad-x270"])
        self.assertTrue(manifest["successor_contract"]["runtime_enabled"])
        self.assertEqual(manifest["validation"]["branding_receipt"], "checked")
        self.assertEqual(len(manifest["components"]), 18)
        self.assertEqual(manifest["component_updates"]["trust_status"], "unconfigured")
        self.assertEqual(json.loads((output / "metadata/update-trust.json").read_text()), json.loads(Path(result["update_trust_receipt"]).read_text()))
        expected = json.loads(Path(result["component_package_receipt"]).read_text())["packages"]
        self.assertEqual({item["id"] for item in manifest["components"]}, {item["id"] for item in expected})
        for package in manifest["components"]:
            artifact = output / package["file"]
            self.assertEqual(builder.sha256(artifact), package["sha256"])
            self.assertEqual(artifact.stat().st_size, package["size_bytes"])
        for name, source_key in (("components.json", "component_receipt"), ("memory-policy.json", "memory_policy_receipt"),
                                 ("component-source-inputs.json", "component_source_receipt")):
            self.assertEqual(json.loads((output / "metadata" / name).read_text()), json.loads(Path(result[source_key]).read_text()))
        closure = json.loads((output / "metadata/source-closure.json").read_text())
        self.assertEqual(closure["own_source"]["status"], "complete")
        self.assertEqual(closure["status"], "incomplete")
        self.assertEqual({item["id"] for item in closure["blockers"]}, {"comaps-flatpak-sources", "three-corresponding-source"})
        self.assertFalse(json.loads((output / "metadata/memory-policy.json").read_text())["runtime_validated"])
        for name in ("hardware-targets.json", "platform-contract-v2.json"):
            self.assertEqual((output / "metadata" / name).read_bytes(), (ROOT / "profiles" / name).read_bytes())
        self.assertEqual((output / "metadata/branding.json").read_bytes(), Path(result["branding_receipt"]).read_bytes())
        self.assertIn(manifest["image"]["file"], (output / "index.html").read_text())
        self.assertTrue((output / "sources" / source.name).is_file())
        self.assertEqual(manifest["documentation"]["default_language"], "en")
        self.assertEqual(manifest["documentation"]["languages"], ["en", "de"])
        self.assertIn('<html lang="en">', (output / "index.html").read_text())
        self.assertIn('<html lang="de">', (output / "index.de.html").read_text())
        self.assertIn('Download OfflineWerk', (output / "index.html").read_text())
        self.assertIn('OfflineWerk OS herunterladen', (output / "index.de.html").read_text())
        self.assertIn('[Deutsch](SOURCES.de.md)', (output / "SOURCES.md").read_text())
        self.assertIn('[English](SOURCES.md)', (output / "SOURCES.de.md").read_text())
        for relative, _, _ in builder.GUIDES:
            self.assertEqual((output / "guide" / relative).read_bytes(), (ROOT / relative).read_bytes())

    @unittest.skipUnless(importlib.util.find_spec("markdown"), "python3-markdown is a build-host dependency")
    def test_exported_markdown_readme_images_resolve_to_identical_local_bytes(self):
        import markdown

        class Images(HTMLParser):
            def __init__(self):
                super().__init__()
                self.sources = []

            def handle_starttag(self, tag, attrs):
                if tag == "img":
                    self.sources.extend(value for key, value in attrs if key == "src")

        result, output, source = self.export_fixture()
        snapshot = builder.freeze_source(source, self.base)
        relative = Path("docs/images/apps/export-regression.png")
        image = snapshot / relative
        image.parent.mkdir(parents=True, exist_ok=True)
        image.write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="))
        for name in ("README.md", "README.de.md"):
            readme = snapshot / name
            readme.write_text(readme.read_text() + "\n![Export image fixture](" + relative.as_posix() + ")\n")
        with mock.patch.object(builder, "ROOT", snapshot):
            builder.export_download("pc-amd64", result, self.base, output, source)
        for name in ("README.md", "README.de.md"):
            readme = output / "guide" / name
            parser = Images()
            parser.feed(markdown.markdown(readme.read_text()))
            self.assertIn(relative.as_posix(), parser.sources)
            for address in parser.sources:
                url = urlsplit(address)
                if url.scheme or url.netloc:
                    continue
                target = (readme.parent / unquote(url.path)).resolve()
                self.assertTrue(target.is_relative_to(output / "guide"), address)
                self.assertTrue(target.is_file(), (name, address))
                self.assertEqual(target.read_bytes(), (snapshot / unquote(url.path)).read_bytes(), (name, address))

    def test_export_rejects_missing_or_mismatched_branding_before_writing(self):
        result, output, source = self.export_fixture()
        path = Path(result["branding_receipt"])
        original = json.loads(path.read_text())
        changes = [{"target": "raspberrypi-arm64"}, {"product": "Debian"}, {"version": "999"},
                   {"manifest_sha256": "0" * 64}, {"asset_sha256": {}},
                   {"base_os_release": {"ID": "other", "VERSION_ID": "13", "VERSION_CODENAME": "trixie"}}]
        for change in changes:
            with self.subTest(change=change):
                path.write_text(json.dumps({**original, **change}))
                with self.assertRaises(builder.BuildError):
                    builder.export_download("pc-amd64", result, self.base, output, source)
                self.assertEqual(list(output.iterdir()), [])
        path.unlink()
        with self.assertRaises(builder.BuildError):
            builder.export_download("pc-amd64", result, self.base, output, source)
        self.assertEqual(list(output.iterdir()), [])

    def test_export_rejects_incomplete_component_receipts_before_writing(self):
        result, output, source = self.export_fixture()
        path = Path(result["component_receipt"])
        original = json.loads(path.read_text())
        for change in ("missing", "duplicate", "wrong-version", "hardware-claim"):
            with self.subTest(change=change):
                value = copy.deepcopy(original)
                if change == "missing":
                    value["components"].pop()
                elif change == "duplicate":
                    value["components"].append(value["components"][0])
                elif change == "wrong-version":
                    value["components"][0]["manifest"]["version"] = "999"
                else:
                    value["hardware_validated"] = True
                path.write_text(json.dumps(value))
                with self.assertRaises((builder.BuildError, ValueError)):
                    builder.export_download("pc-amd64", result, self.base, output, source)
                self.assertEqual(list(output.iterdir()), [])

    def test_export_rejects_unqualified_memory_and_unbound_own_sources(self):
        result, output, source = self.export_fixture()
        for key, field, new in (("memory_policy_receipt", "runtime_validated", True),
                                ("memory_policy_receipt", "swap_policy", "persistent-swap"),
                                ("memory_policy_receipt", "configuration", []),
                                ("component_source_receipt", "tree_sha256", "0" * 64),
                                ("source_inventory", "excluded_own_source_packages", [])):
            with self.subTest(key=key, field=field):
                path = Path(result[key])
                original = path.read_bytes()
                value = json.loads(original)
                value[field] = new
                path.write_text(json.dumps(value))
                try:
                    with self.assertRaises(builder.BuildError):
                        builder.export_download("pc-amd64", result, self.base, output, source)
                    self.assertEqual(list(output.iterdir()), [])
                finally:
                    path.write_bytes(original)
        result["source_artifacts"] = []
        with self.assertRaises(builder.BuildError):
            builder.export_download("pc-amd64", result, self.base, output, source)
        self.assertEqual(list(output.iterdir()), [])

    def test_export_rejects_changed_real_debian_package_before_writing(self):
        result, output, source = self.export_fixture()
        altered = self.base / "altered-packages"
        shutil.copytree(result["component_packages_dir"], altered)
        package = sorted(altered.glob("*.deb"))[0]
        with package.open("ab") as stream:
            stream.write(b"unexpected changed bytes")
        result["component_packages_dir"] = str(altered)
        with self.assertRaises(builder.BuildError):
            builder.export_download("pc-amd64", result, self.base, output, source)
        self.assertEqual(list(output.iterdir()), [])

    def test_candidate_profiles_cannot_activate_future_runtime_or_claim_acceptance(self):
        original_hardware = json.loads((ROOT / "profiles/hardware-targets.json").read_text())
        original_contract = json.loads((ROOT / "profiles/platform-contract-v2.json").read_text())
        root = self.base / "candidate"
        profiles = root / "profiles"
        profiles.mkdir(parents=True)
        mutations = [("hardware", "public_release_approved", True), ("target", "hardware_validated", True),
                     ("target", "artifact_sha256", "a" * 64), ("target", "qualification_status", "qualified"),
                     ("contract", "runtime_enabled", False), ("contract", "implemented_capabilities", []), ("contract", "replaces_current_contract", True)]
        for kind, field, value in mutations:
            with self.subTest(kind=kind, field=field):
                hardware, contract = copy.deepcopy(original_hardware), copy.deepcopy(original_contract)
                item = hardware if kind == "hardware" else hardware["targets"][0] if kind == "target" else contract
                item[field] = value
                (profiles / "hardware-targets.json").write_text(json.dumps(hardware))
                (profiles / "platform-contract-v2.json").write_text(json.dumps(contract))
                with mock.patch.object(builder, "ROOT", root), self.assertRaises(builder.BuildError):
                    builder.foundation_metadata("pc-amd64")

    def test_missing_source_does_not_finish_release(self):
        result, output, source = self.export_fixture()
        result["source_artifacts"].append(str(self.base / "missing-source.tar"))
        with mock.patch.object(builder, "render_guides"), self.assertRaises(builder.BuildError):
            builder.export_download("pc-amd64", result, self.base, output, source)
        self.assertFalse((output / "release.json").exists())
        self.assertFalse((output / "index.html").exists())

    @unittest.skipUnless(importlib.util.find_spec("markdown"), "python3-markdown is a build-host dependency")
    def test_rendered_guides_have_working_local_links(self):
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.links = []
                self.ids = set()
                self.language = None

            def handle_starttag(self, tag, attrs):
                self.links.extend(value for key, value in attrs if key in {"href", "src"})
                self.ids.update(value for key, value in attrs if key == "id")
                if tag == "html":
                    self.language = dict(attrs).get("lang")

        result, output, source = self.export_fixture()
        builder.export_download("pc-amd64", result, self.base, output, source)
        builder.checksums(output)
        guides = list((output / "guide").glob("*.html"))
        guide_index = json.loads((output / "guide/guide-index.json").read_text())
        self.assertFalse(guide_index["runtime_network_required"])
        self.assertEqual({row["source"] for row in guide_index["guides"]}, {row[0] for row in builder.GUIDES})
        self.assertEqual({path.name for path in guides}, {row["file"] for row in guide_index["html_files"]})
        for row in guide_index["html_files"]:
            self.assertEqual(builder.sha256(output / "guide" / row["file"]), row["sha256"])
        pages = [*guides, output / "index.html", output / "index.de.html"]
        for page in pages:
            parser = Links()
            text = page.read_text()
            parser.feed(text)
            language = "de" if page.name.endswith(".de.html") else "en"
            self.assertEqual(parser.language, language)
            self.assertIn("<h1", text)
            other = page.name.replace(".de.html", ".html") if language == "de" else page.name.replace(".html", ".de.html")
            self.assertIn(other, parser.links, (page, "missing language switch"))
            self.assertNotIn('<script', text.lower())
            for link in parser.links:
                url = urlsplit(link)
                if not url.scheme and not url.netloc:
                    target = (page.parent / url.path).resolve() if url.path else page
                    self.assertTrue(target.is_relative_to(output.resolve()), (page, "link escapes export", link))
                    self.assertTrue(target.exists(), (page, link))
                    if target.suffix == ".html":
                        other_parser = Links()
                        other_parser.feed(target.read_text())
                        if url.fragment:
                            self.assertIn(url.fragment, other_parser.ids, (page, link))
                        if target.name != other:
                            self.assertEqual(other_parser.language, language, (page, link))



if __name__ == "__main__":
    unittest.main()
