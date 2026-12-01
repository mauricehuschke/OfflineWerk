"""Source intake uses actual archive bytes; these fixtures are not release evidence."""
import copy
import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("runtime_sources", ROOT / "scripts/runtime-source-bundle.py")
sources = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sources)


def archive(path, files):
    with tarfile.open(path, "w:gz") as output:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            output.addfile(info, io.BytesIO(data))


def identity(path):
    return {"file": path.name, "bytes": path.stat().st_size, "sha256": sources.digest(path)}


class RuntimeSourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.runtime = {"signatures_verified": True, "ref": "app/test.fixture/x86_64/stable", "ostree_commit": "a" * 64,
                        "runtime_components": [{"ref": "runtime/test.runtime/x86_64/1", "ostree_commit": "b" * 64}]}
        code = {"package/src/Three.js": b"// explicitly synthetic source\n", "package/LICENSE": b"fixture license\n",
                "package/build/three.module.min.js": b"export const fixture = 1;", "package/build/three.core.min.js": b"export const fixture = 2;"}
        self.three = self.root / "three-fixture.tgz"
        archive(self.three, code)
        self.provenance = {"version": "0.180.0", "tarball_sha256": sources.digest(self.three), "files": {}}
        for path in ("LICENSE", "build/three.module.min.js", "build/three.core.min.js"):
            data = code["package/" + path]
            self.provenance["files"][Path(path).name] = {"upstream_path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.receipt = sources.template(self.runtime, self.provenance)
        self.receipt["status"] = "ready-for-review"
        self.receipt["bundled_libraries"][0]["archive"] = identity(self.three)
        for index, entry in enumerate(self.receipt["runtime_sources"]):
            source = self.root / f"source-{index}.tar.gz"
            archive(source, {"source.c": b"// synthetic source fixture\n"})
            notice = self.root / f"license-{index}.txt"
            notice.write_text("Synthetic fixture notice, not upstream source coverage.\n")
            instructions = self.root / f"build-{index}.txt"
            instructions.write_text("Synthetic fixture, not release instructions.\n")
            entry.update(source_urls=["https://example.invalid/explicit-test-fixture"], archives=[identity(source)],
                         licenses=[identity(notice)], build_instructions=[identity(instructions)])

    def test_actual_archives_are_bound_to_all_exact_runtime_identities(self):
        result = sources.verify(self.receipt, self.root, self.runtime, self.provenance)
        self.assertEqual(result["status"], "complete")
        self.assertTrue(result["semantic_review_required"])
        self.assertEqual(len(result["third_party"]), 3)
        self.assertEqual(len(result["files"]), 7)
        self.assertTrue(all(entry["status"] == "complete" for entry in result["third_party"]))

    def test_templates_and_missing_build_material_cannot_pass(self):
        for field in ("archives", "licenses", "build_instructions", "source_urls"):
            receipt = copy.deepcopy(self.receipt)
            receipt["runtime_sources"][0][field] = []
            with self.subTest(field=field), self.assertRaises(ValueError):
                sources.verify(receipt, self.root, self.runtime, self.provenance)
        with self.assertRaises(ValueError):
            sources.verify(sources.template(self.runtime, self.provenance), self.root, self.runtime, self.provenance)

    def test_missing_duplicate_wrong_architecture_and_wrong_commits_are_rejected(self):
        variants = []
        missing = copy.deepcopy(self.receipt); missing["runtime_sources"].pop(); variants.append(missing)
        duplicate = copy.deepcopy(self.receipt); duplicate["runtime_sources"].append(duplicate["runtime_sources"][0]); variants.append(duplicate)
        wrong = copy.deepcopy(self.receipt); wrong["runtime_sources"][0]["ostree_commit"] = "0" * 64; variants.append(wrong)
        arch = copy.deepcopy(self.receipt); arch["runtime_sources"][0]["ref"] = "app/test.fixture/aarch64/stable"; variants.append(arch)
        for receipt in variants:
            with self.assertRaises(ValueError):
                sources.verify(receipt, self.root, self.runtime, self.provenance)

    def test_length_hash_and_symlink_substitution_are_rejected(self):
        path = self.root / self.receipt["runtime_sources"][0]["licenses"][0]["file"]
        original = path.read_bytes()
        path.write_bytes(original.replace(b"Synthetic", b"Malicious", 1))
        with self.assertRaises(ValueError):
            sources.verify(self.receipt, self.root, self.runtime, self.provenance)
        path.unlink()
        (self.root / "substitute.txt").write_bytes(original)
        path.symlink_to(self.root / "substitute.txt")
        with self.assertRaises(ValueError):
            sources.verify(self.receipt, self.root, self.runtime, self.provenance)

    def test_three_archive_must_contain_the_deployed_files_and_exact_pin(self):
        pin = copy.deepcopy(self.provenance)
        pin["files"]["LICENSE"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            sources.verify(self.receipt, self.root, self.runtime, pin)
        pin = copy.deepcopy(self.provenance); pin["tarball_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            sources.verify(self.receipt, self.root, self.runtime, pin)

    def test_source_archives_are_not_extracted_and_reject_traversal(self):
        path = self.root / "traversal.tar.gz"
        archive(path, {"../../must-not-exist": b"not extracted"})
        receipt = copy.deepcopy(self.receipt)
        receipt["runtime_sources"][0]["archives"] = [identity(path)]
        with self.assertRaises(ValueError):
            sources.verify(receipt, self.root, self.runtime, self.provenance)
        self.assertFalse((self.root.parent / "must-not-exist").exists())


if __name__ == "__main__":
    unittest.main()
