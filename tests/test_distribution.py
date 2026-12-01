"""Exercise build boundaries and the real release exporter without building an OS."""
import importlib.util
import copy
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("distribution", ROOT / "scripts/build-distribution.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class DistributionTests(unittest.TestCase):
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
        packages = self.base / "packages.tsv"
        packages.write_text("offlinewerk\t0.1.0\tall\n")
        source = self.base / "fixture-source.tar.xz"
        with tarfile.open(source, "w:xz") as archive:
            info = tarfile.TarInfo("fixture.txt")
            info.size = 7
            archive.addfile(info, io.BytesIO(b"fixture"))
        (self.base / "source-inputs.json").write_text('{}\n')
        apt_inventory = self.base / "apt-source-inventory.json"
        apt_inventory.write_text('{"complete": true}\n')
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
                  "branding_receipt": str(branding),
                  "source_inventory": str(apt_inventory), "source_artifacts": []}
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
        result["source_artifacts"] = [str(self.base / "missing-source.tar")]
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
        self.assertEqual(len(guides), len(builder.GUIDES))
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
            for link in parser.links:
                url = urlsplit(link)
                if not url.scheme and not url.netloc:
                    target = (page.parent / url.path).resolve() if url.path else page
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
