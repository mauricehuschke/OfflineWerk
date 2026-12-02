"""Corresponding-source gates shared by the PC and Raspberry Pi builders."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("collect_apt_sources", ROOT / "scripts/collect-apt-sources.py")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class AptSourceTests(unittest.TestCase):
    def setUp(self):
        # These are deliberate 0.2.0 source-identity fixtures, including an
        # independently versioned 0.2.1 binary. A product version bump must not
        # silently change their declared source identity.
        self.baseline = {name: '0.2.0' for name in collector.own_package_declarations()}

    def test_legacy_sources_keep_key_binding_and_fixed_suite(self):
        raw = "deb [arch=arm64 signed-by=/usr/share/keyrings/raspberrypi-archive-keyring.gpg] https://archive.raspberrypi.com/debian/ trixie main\n"
        source = collector.sources_from_list(raw)
        self.assertEqual(source, raw.replace("deb ", "deb-src ", 1))
        for bad in (raw.replace("trixie", "testing"), raw.replace("arch=arm64", "trusted=yes"), raw.replace("archive.raspberrypi.com", "example.invalid")):
            with self.assertRaises(ValueError):
                collector.sources_from_list(bad)

    def test_deb822_preserves_signature_key_and_adds_only_source_type(self):
        raw = "Types: deb\nURIs: https://deb.debian.org/debian\nSuites: trixie trixie-updates\nComponents: main non-free-firmware\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n"
        source = collector.sources_from_deb822(raw)
        self.assertIn("Types: deb-src", source)
        self.assertIn("Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg", source)
        with self.assertRaises(ValueError):
            collector.sources_from_deb822(raw + "Trusted: yes\n")
        with self.assertRaises(ValueError):
            collector.sources_from_deb822(raw + "Check-Valid-Until: no\n")

    def test_binary_nmu_does_not_replace_exact_source_version(self):
        raw = "installed\tlibexample:arm64\t1.2-3+b1\texample\t1.2-3\tarm64\ninstalled\tofflinewerk\t0.2.0\tofflinewerk\t0.2.0\tall\n"
        packages, sources = collector.installed_inventory(raw, own_packages=self.baseline)
        self.assertEqual(sources, [("example", "1.2-3")])
        self.assertEqual(packages[0]["binary_version"], "1.2-3+b1")
        self.assertTrue(packages[1]["own_source"])

    def test_missing_exact_source_cannot_pass_with_another_version(self):
        with tempfile.TemporaryDirectory() as temp:
            dsc = Path(temp) / "example.dsc"
            dsc.write_text("Source: example\nVersion: 1.2-4\n")
            with self.assertRaisesRegex(ValueError, "example=1.2-3"):
                collector.verify_source_versions(temp, [("example", "1.2-3")])
            dsc.write_text("-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\nSource: example\nVersion: 1.2-3\n")
            collector.verify_source_versions(temp, [("example", "1.2-3")])

    def test_split_packages_use_only_explicit_own_source_identities(self):
        raw = ("installed\tlibexample:arm64\t1.2-3+b1\texample\t1.2-3\tarm64\n"
               "installed\tofflinewerk-app-media\t0.2.1\tofflinewerk\t0.2.0\tall\n"
               "installed\tofflinewerk-connector-library\t0.2.0\tofflinewerk\t0.2.0\tall\n")
        packages, sources = collector.installed_inventory(raw, own_packages=self.baseline)
        self.assertEqual(sources, [("example", "1.2-3")])
        self.assertTrue(packages[1]["own_source"])
        self.assertTrue(packages[2]["own_source"])
        self.assertEqual(packages[1]["binary_version"], "0.2.1")
        with self.assertRaises(ValueError):
            collector.installed_inventory(raw.replace("offlinewerk-app-media", "offlinewerk-app-unlisted"), own_packages=self.baseline)
        with self.assertRaises(ValueError):
            collector.installed_inventory(raw.replace("\tofflinewerk\t0.2.0", "\tother-source\t0.2.0", 1), own_packages=self.baseline)

    def test_unknown_prefix_is_not_an_own_source_exemption(self):
        raw = ("installed\tofflinewerk-unlisted\t1.0\tunrelated-project\t1.0\tall\n"
               "installed\tofflinewerk\t0.2.0\tofflinewerk\t0.2.0\tall\n")
        packages, sources = collector.installed_inventory(raw, own_packages=self.baseline)
        self.assertFalse(packages[0]["own_source"])
        self.assertEqual(sources, [("unrelated-project", "1.0")])

    def test_source_enable_is_idempotent_in_build_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            apt = Path(temp)
            (apt / "sources.list.d").mkdir()
            (apt / "sources.list").write_text("deb https://deb.debian.org/debian trixie main\n")
            paths = collector.enable_sources(apt)
            first = [path.read_text() for path in paths]
            paths = collector.enable_sources(apt)
            self.assertEqual(first, [path.read_text() for path in paths])


if __name__ == "__main__":
    unittest.main()
