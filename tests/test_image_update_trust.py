"""Public publisher trust in image roots; never enroll keys on the test host."""
import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("image_update_trust", ROOT / "scripts/apply-update-trust.py")
trust = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trust)


def public_policy():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    raw = Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return {"schema_version": 1, "repository": trust.REPOSITORY,
            "keys": [{"id": hashlib.sha256(raw).hexdigest(), "public_key": base64.b64encode(raw).decode(),
                      "roles": ["code", "content"], "components": ["*"]}], "revoked_key_ids": []}


class ImageUpdateTrustTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.root = self.directory / "image"
        (self.root / "etc").mkdir(parents=True)
        (self.root / "etc/os-release").write_text("ID=debian\nVERSION_ID=13\nVERSION_CODENAME=trixie\n")
        self.policy = public_policy()
        self.input = self.directory / "public.json"
        self.input.write_bytes(trust.canonical(self.policy))

    def test_explicit_policy_is_copied_with_public_receipt_for_both_targets(self):
        for target in ("pc-amd64", "raspberrypi-arm64"):
            receipt = trust.configure(self.root, target, self.input, apply=True)
            installed = self.root / trust.POLICY_PATH.lstrip("/")
            evidence = self.root / trust.RECEIPT_PATH.lstrip("/")
            self.assertEqual(installed.read_bytes(), self.input.read_bytes())
            self.assertEqual(installed.stat().st_mode & 0o777, 0o644)
            self.assertEqual(trust.verify_receipt(evidence, target), receipt)
            self.assertEqual(receipt["status"], "configured")
            self.assertEqual(receipt["active_key_ids"], [self.policy["keys"][0]["id"]])
            self.assertFalse(receipt["runtime_update_validated"])
            self.assertFalse(receipt["private_key_included"])

    def test_plan_and_unconfigured_image_never_invent_trust(self):
        receipt = trust.configure(self.root, "pc-amd64", self.input)
        self.assertEqual(receipt["status"], "configured")
        self.assertFalse((self.root / "etc/offlinewerk").exists())
        blank = trust.configure(self.root, "pc-amd64", apply=True)
        self.assertEqual(blank["status"], "unconfigured")
        self.assertEqual(blank["active_key_ids"], [])
        with self.assertRaises(ValueError):
            trust.load_policy(self.root / trust.POLICY_PATH.lstrip("/"))

    def test_existing_image_policy_is_preserved_when_no_new_policy_is_selected(self):
        first = trust.configure(self.root, "pc-amd64", self.input, apply=True)
        second = trust.configure(self.root, "pc-amd64", apply=True)
        self.assertEqual(second, first)

    def test_private_material_unknown_fields_and_wrong_repository_are_refused(self):
        for where in ("root-secret", "key-secret", "repository", "fingerprint", "role", "component", "duplicate", "revoked"):
            value = copy.deepcopy(self.policy)
            if where == "root-secret": value["private_key"] = "never copied"
            elif where == "key-secret": value["keys"][0]["private_key"] = "never copied"
            elif where == "repository": value["repository"] = "other/project"
            elif where == "fingerprint": value["keys"][0]["id"] = "0" * 64
            elif where == "role": value["keys"][0]["roles"] = ["root"]
            elif where == "component": value["keys"][0]["components"] = ["../code"]
            elif where == "duplicate": value["keys"].append(value["keys"][0])
            elif where == "revoked": value["revoked_key_ids"] = [value["keys"][0]["id"]]
            with self.subTest(where=where), self.assertRaises(ValueError):
                trust.validate_policy(value)
        self.assertFalse((self.root / "etc/offlinewerk").exists())

    def test_duplicate_json_symlink_and_oversize_inputs_are_refused(self):
        duplicate = self.directory / "duplicate.json"
        duplicate.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaises(ValueError): trust.load_policy(duplicate)
        link = self.directory / "link.json"
        link.symlink_to(self.input)
        with self.assertRaises(ValueError): trust.load_policy(link)
        large = self.directory / "large.json"
        large.write_bytes(b" " * (trust.MAX_POLICY + 1))
        with self.assertRaises(ValueError): trust.load_policy(large)

    def test_host_root_symlink_target_and_wrong_base_are_refused(self):
        with self.assertRaises(ValueError): trust.configure(Path("/"), "pc-amd64", self.input, apply=True)
        (self.root / "etc/offlinewerk").symlink_to(self.directory)
        with self.assertRaises(ValueError): trust.configure(self.root, "pc-amd64", self.input, apply=True)
        (self.root / "etc/offlinewerk").unlink()
        (self.root / "etc/os-release").write_text("ID=debian\nVERSION_ID=12\nVERSION_CODENAME=bookworm\n")
        with self.assertRaises(ValueError): trust.configure(self.root, "pc-amd64", self.input, apply=True)

    def test_receipt_rejects_changed_policy_wrong_target_and_false_acceptance(self):
        original = trust.configure(self.root, "pc-amd64", self.input, apply=True)
        path = self.root / trust.RECEIPT_PATH.lstrip("/")
        for field in ("policy_sha256", "target", "runtime_update_validated", "hardware_validated", "private_key_included", "active_key_ids"):
            changed = copy.deepcopy(original)
            changed[field] = {"policy_sha256": "0" * 64, "target": "raspberrypi-arm64", "active_key_ids": []}.get(field, True)
            path.write_bytes(trust.canonical(changed))
            with self.subTest(field=field), self.assertRaises(ValueError):
                trust.verify_receipt(path, "pc-amd64")


if __name__ == "__main__":
    unittest.main()
