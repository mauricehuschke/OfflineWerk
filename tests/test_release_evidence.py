"""Synthetic attestation-contract fixtures, never hardware or release approvals.

Keys are generated in disposable directories. Images are plainly labelled test
bytes, reviewers are non-person fixture labels, and no production trust changes.
The positive tests prove signature/verifier behavior only.
"""
import base64
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("release_evidence", ROOT / "scripts/release-evidence.py")
evidence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evidence)
FIXTURE = "AUTOMATED CONTRACT FIXTURE; NO PHYSICAL HARDWARE OR HUMAN REVIEW"


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def key_record(key, roles, targets, expires):
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return {"id": hashlib.sha256(raw).hexdigest(), "public_key": base64.b64encode(raw).decode(),
            "roles": roles, "targets": targets, "expires_at": expires}


class EvidenceFixture(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="offlinewerk-evidence-fixture-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.bundle, self.proofs, self.reports = self.root / "bundle", self.root / "evidence", self.root / "reports"
        for path in (self.bundle, self.proofs, self.reports):
            path.mkdir()
        (self.bundle / "sources").mkdir()
        (self.bundle / "metadata").mkdir()
        (self.bundle / "guide").mkdir()
        (self.proofs / "proofs").mkdir()
        self.proof = self.proofs / "proofs/fixture-only.txt"
        self.proof.write_text(FIXTURE + "\n")
        self.now = int(time.time())
        self.profile_bytes = (ROOT / "profiles/hardware-targets.json").read_bytes()
        (self.bundle / "metadata/hardware-targets.json").write_bytes(self.profile_bytes)
        write_json(self.bundle / "metadata/source-inputs.json", {"fixture": FIXTURE, "git_commit": None, "files": []})
        (self.bundle / "metadata/packages.tsv").write_text("fixture-only\t0.0.0\tall\n")
        write_json(self.bundle / "metadata/components.json", {"schema_version": 1, "fixture": FIXTURE})
        write_json(self.bundle / "metadata/memory-policy.json", {"schema_version": 1, "fixture": FIXTURE, "scope": "synthetic-contract-only"})
        self.closure = {"schema_version": 1, "fixture": FIXTURE, "status": "complete", "blockers": [],
                        "own_source": {"status": "complete", "fixture": FIXTURE},
                        "apt_sources": {"status": "complete", "fixture": FIXTURE},
                        "third_party": [{"id": "runtime/org.offlinewerk.Fixture/x86_64/test-only", "status": "complete", "fixture": FIXTURE}]}
        write_json(self.bundle / "metadata/source-closure.json", self.closure)
        for name, text in (("index.html", "Test fixture, not a release."), ("index.de.html", "Testdaten, keine Veröffentlichung."),
                           ("guide/INSTALL.html", "Test fixture, no installation instructions."),
                           ("guide/INSTALL.de.html", "Testdaten, keine Installationsanleitung.")):
            (self.bundle / name).write_text(text)
        image = self.bundle / "fixture-not-bootable.iso"
        image.write_bytes(b"OFFLINEWERK TEST FIXTURE; NOT A BOOTABLE IMAGE\n")
        source = self.bundle / "sources/fixture-source.txt"
        source.write_text("Synthetic source-contract bytes; not corresponding OS sources.\n")
        self.release = {"schema_version": 1, "product_id": "offlinewerk", "version": "0.0.0-fixture",
                        "fixture": FIXTURE, "channel": "development-preview", "public_release_ready": False,
                        "built_at": datetime.fromtimestamp(self.now - 100, timezone.utc).isoformat(timespec="seconds"),
                        "target": "pc-amd64", "architecture": "amd64", "hardware_candidates": ["thinkpad-x270"],
                        "image": self.artifact(image), "sources": [self.artifact(source)],
                        "documentation": {"default_language": "en", "languages": ["en", "de"],
                                          "download_pages": {"en": "index.html", "de": "index.de.html"},
                                          "installation_guides": {"en": "guide/INSTALL.html", "de": "guide/INSTALL.de.html"}}}
        self.save_release()
        self.hardware_key, self.release_key = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
        self.policy = {"schema_version": 1, "repository": evidence.REPOSITORY,
                       "keys": [key_record(self.hardware_key, ["hardware"], ["thinkpad-x270", "raspberry-pi-4b", "raspberry-pi-5"], self.now + 86400),
                                key_record(self.release_key, ["release"], ["release"], self.now + 86400)],
                       "revoked_key_ids": []}
        self.trust = self.root / "fixture-reviewer-trust.json"
        self.save_trust()

    def artifact(self, path):
        return {"file": path.relative_to(self.bundle).as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size_bytes": path.stat().st_size}

    def save_release(self):
        write_json(self.bundle / "release.json", self.release)

    def save_trust(self):
        write_json(self.trust, self.policy)

    def claim(self, kind, target=None):
        record = evidence.template(self.bundle, kind, target)
        record.update(checked_at=self.now - 10, reviewer=FIXTURE, environment="physical-hardware" if kind == "hardware" else "release-review",
                      limitations=["Synthetic verifier contract fixture only; no actual hardware or release review occurred."])
        if kind == "hardware":
            record["observed_hardware"] = {key: FIXTURE for key in ("model", "memory", "system_medium", "data_medium", "firmware", "graphics", "usb_enclosure")}
        for check in record["checks"].values():
            check.update(result="passed", evidence=[{"file": "proofs/fixture-only.txt", "sha256": hashlib.sha256(self.proof.read_bytes()).hexdigest()}])
        return record

    def envelope(self, record, key=None):
        key = key or (self.hardware_key if record["kind"] == "hardware" else self.release_key)
        public = key_record(key, [], [], 1)
        return {"signed": record, "signatures": [{"key_id": public["id"], "signature": base64.b64encode(key.sign(evidence.canonical(record))).decode()}]}

    def issue(self, record, key=None):
        value = self.envelope(record, key)
        write_json(self.proofs / (record["target"] + ".json"), value)
        return value

    def complete(self):
        for target in self.release["hardware_candidates"]:
            self.issue(self.claim("hardware", target))
        self.issue(self.claim("release"))

    def verify(self):
        return evidence.verify(self.bundle, self.proofs, self.trust, now=self.now)

    def encrypted_private(self, key=None):
        path = self.root / "fixture-private.pem"
        password = "fixture passphrase, not a real signing credential"
        key = key or self.hardware_key
        path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.BestAvailableEncryption(password.encode())))
        path.chmod(0o600)
        return path, password

    def cli(self, *args, input=None):
        return subprocess.run([sys.executable, "-I", str(ROOT / "scripts/release-evidence.py"), *map(str, args)],
                              cwd=ROOT, input=input, text=True, capture_output=True, timeout=30)


class ReleaseEvidenceTests(EvidenceFixture):
    def test_templates_are_always_not_run_and_preserve_every_bundle_byte(self):
        before = evidence.inventory(self.bundle)[1]
        for kind, target in (("hardware", "thinkpad-x270"), ("release", None)):
            record = evidence.template(self.bundle, kind, target)
            self.assertEqual(record["environment"], "not-run")
            self.assertIsNone(record["checked_at"])
            self.assertEqual(record["reviewer"], "")
            self.assertTrue(all(value == {"result": "not-run", "evidence": []} for value in record["checks"].values()))
            self.assertEqual(record["hardware_profile_sha256"], hashlib.sha256(self.profile_bytes).hexdigest())
        self.assertEqual(evidence.inventory(self.bundle)[1], before)
        with self.assertRaises(evidence.EvidenceError):
            evidence.template(self.bundle, "hardware", "invented-device")

    def test_real_signatures_bind_exact_manifest_bundle_profile_and_trust_bytes(self):
        self.complete()
        result = self.verify()
        self.assertTrue(result["release_gate_passed"])
        self.assertTrue(result["attestation_gate_passed"])
        self.assertFalse(result["hardware_execution_verified"])
        self.assertFalse(result["public_release_approved"])
        self.assertFalse(result["promotion_performed"])
        self.assertEqual(result["trust_policy_sha256"], hashlib.sha256(self.trust.read_bytes()).hexdigest())
        self.assertEqual(result["release_manifest_sha256"], hashlib.sha256((self.bundle / "release.json").read_bytes()).hexdigest())
        self.assertEqual(len(result["checks"]), 2)
        # Whitespace is part of the immutable release manifest identity.
        (self.bundle / "release.json").write_text(json.dumps(self.release, separators=(",", ":")))
        self.assertFalse(self.verify()["release_gate_passed"])

    def test_image_source_and_unlisted_metadata_tampering_are_detected(self):
        self.complete()
        image = self.bundle / self.release["image"]["file"]
        original = image.read_bytes()
        image.write_bytes(b"tampered")
        with self.assertRaises(evidence.EvidenceError):
            self.verify()
        image.write_bytes(original)
        source = self.bundle / self.release["sources"][0]["file"]
        source.write_text("changed source fixture\n")
        self.release["sources"] = [self.artifact(source)]
        self.save_release()
        self.assertFalse(self.verify()["release_gate_passed"])
        self.complete()
        (self.bundle / "metadata/unlisted-extra.txt").write_text("a newly added file changes the full bundle identity")
        self.assertFalse(self.verify()["release_gate_passed"])
        self.complete()
        write_json(self.bundle / "metadata/components.json", {"schema_version": 1, "fixture": "changed component metadata"})
        self.assertFalse(self.verify()["release_gate_passed"])

    def test_signature_tampering_unknown_keys_and_role_replay_fail(self):
        self.complete()
        record = self.claim("hardware", "thinkpad-x270")
        forged = self.envelope(record)
        forged["signed"]["reviewer"] = "Changed fixture attribution"
        write_json(self.proofs / "thinkpad-x270.json", forged)
        self.assertFalse(self.verify()["release_gate_passed"])
        self.issue(record, Ed25519PrivateKey.generate())
        self.assertFalse(self.verify()["release_gate_passed"])
        self.issue(record)
        write_json(self.proofs / "release.json", self.envelope(record))
        self.assertFalse(self.verify()["release_gate_passed"])

    def test_complete_trust_policy_types_are_validated_before_use(self):
        valid = copy.deepcopy(self.policy)
        variants = [[], {**valid, "schema_version": True}, {**valid, "keys": []},
                    {**valid, "keys": ["not a record"]}, {**valid, "revoked_key_ids": ""},
                    {**valid, "revoked_key_ids": ["not a fingerprint"]},
                    {**valid, "revoked_key_ids": [valid["keys"][0]["id"]] * 2},
                    {**valid, "unexpected": "ignored policy fields are not accepted"}]
        for field, value in (("roles", "hardware"), ("targets", "thinkpad-x270"), ("roles", ["unknown"]),
                             ("targets", ["*"]), ("targets", ["thinkpad-x270-prefix"]), ("roles", ["hardware", "hardware"]),
                             ("expires_at", True), ("public_key", "not-base64"), ("id", "0" * 64)):
            changed = copy.deepcopy(valid)
            changed["keys"][0][field] = value
            variants.append(changed)
        duplicate = copy.deepcopy(valid); duplicate["keys"].append(duplicate["keys"][0]); variants.append(duplicate)
        for policy in variants:
            with self.subTest(policy=policy):
                write_json(self.trust, policy)
                with self.assertRaises(evidence.EvidenceError):
                    self.verify()
        self.assertEqual(json.loads((ROOT / "profiles/release-trust.json").read_text())["keys"], [])

    def test_revocation_expiry_and_exact_target_scope_block_valid_signatures(self):
        self.complete()
        original = copy.deepcopy(self.policy)
        changes = [lambda p: p["revoked_key_ids"].append(p["keys"][0]["id"]),
                   lambda p: p["keys"][0].update(expires_at=self.now),
                   lambda p: p["keys"][0].update(targets=["raspberry-pi-4b"]),
                   lambda p: p["keys"][0].update(roles=["release"], targets=["release"])]
        for change in changes:
            self.policy = copy.deepcopy(original); change(self.policy); self.save_trust()
            result = self.verify()
            self.assertFalse(result["release_gate_passed"])
            self.assertIn("thinkpad-x270", [item["target"] for item in result["blocked"]])
            self.assertIn("release", [item["target"] for item in result["checks"]])

    def test_every_hardware_candidate_and_separate_release_review_are_required(self):
        self.issue(self.claim("release"))
        self.assertIn("thinkpad-x270", [item["target"] for item in self.verify()["blocked"]])
        self.complete()
        (self.proofs / "release.json").unlink()
        self.assertIn("release", [item["target"] for item in self.verify()["blocked"]])
        self.release.update(target="raspberrypi-arm64", architecture="arm64", hardware_candidates=["raspberry-pi-4b", "raspberry-pi-5"])
        self.save_release()
        self.issue(self.claim("hardware", "raspberry-pi-4b")); self.issue(self.claim("release"))
        result = self.verify()
        self.assertEqual([item["target"] for item in result["blocked"]], ["raspberry-pi-5"])
        self.release["hardware_candidates"] = ["raspberry-pi-4b"]; self.save_release()
        with self.assertRaises(evidence.EvidenceError):
            self.verify()

    def test_fixture_simulator_and_unperformed_environments_are_never_accepted(self):
        self.complete()
        for environment in ("fixture", "mock", "simulator", "virtual-machine", "not-run"):
            with self.subTest(environment=environment):
                record = self.claim("hardware", "thinkpad-x270"); record["environment"] = environment; self.issue(record)
                self.assertFalse(self.verify()["release_gate_passed"])
        record = self.claim("release"); record["environment"] = "physical-hardware"; self.issue(record)
        self.assertFalse(self.verify()["release_gate_passed"])

    def test_dates_observations_and_required_cases_cannot_be_omitted_or_retyped(self):
        self.complete()
        base = self.claim("hardware", "thinkpad-x270")
        variants = [lambda r: r.update(checked_at=self.now - 101), lambda r: r.update(checked_at=self.now + 301),
                    lambda r: r.update(checked_at=True), lambda r: r.update(schema_version=True),
                    lambda r: r.update(reviewer=""), lambda r: r.update(observed_hardware={}),
                    lambda r: r["checks"].pop("boot:bios"),
                    lambda r: r["checks"]["cold-offline-workflows"].update(result="not-run"),
                    lambda r: r["checks"]["cold-offline-workflows"].update(evidence=[])]
        for change in variants:
            record = copy.deepcopy(base); change(record); self.issue(record)
            self.assertFalse(self.verify()["release_gate_passed"])

    def test_supporting_evidence_tamper_traversal_links_and_empty_files_fail(self):
        self.complete()
        self.proof.write_text("tampered log")
        self.assertFalse(self.verify()["release_gate_passed"])
        self.proof.write_text(FIXTURE + "\n"); self.complete()
        for name in ("../outside", "/etc/passwd", "proofs/../proofs/fixture-only.txt", "proofs//fixture-only.txt"):
            record = self.claim("hardware", "thinkpad-x270")
            next(iter(record["checks"].values()))["evidence"][0]["file"] = name
            self.issue(record)
            self.assertFalse(self.verify()["release_gate_passed"])
        self.complete()
        outside = self.root / "outside-proof.txt"; outside.write_bytes(self.proof.read_bytes())
        self.proof.unlink(); self.proof.symlink_to(outside)
        self.assertFalse(self.verify()["release_gate_passed"])
        self.proof.unlink(); os.link(outside, self.proof)
        self.assertFalse(self.verify()["release_gate_passed"])
        self.proof.unlink(); self.proof.write_bytes(b"")
        self.complete()
        self.assertFalse(self.verify()["release_gate_passed"])

    def test_profile_bytes_exact_candidate_set_and_architecture_must_match(self):
        self.complete()
        for field, value in (("hardware_candidates", ["thinkpad-x270", "thinkpad-x270"]),
                             ("hardware_candidates", ["raspberry-pi-5"]), ("hardware_candidates", [True]),
                             ("architecture", "arm64")):
            previous = self.release[field]; self.release[field] = value; self.save_release()
            with self.assertRaises(evidence.EvidenceError):
                self.verify()
            self.release[field] = previous
        self.save_release()
        profile = json.loads(self.profile_bytes)
        (self.bundle / "metadata/hardware-targets.json").write_text(json.dumps(profile))
        with self.assertRaises(evidence.EvidenceError):
            self.verify()

    def test_bilingual_pages_are_required_and_cannot_share_the_english_path(self):
        for mutation in (lambda d: d.update(languages=["en"]),
                         lambda d: d["download_pages"].update(de="index.html"),
                         lambda d: d["installation_guides"].update(de="guide/INSTALL-missing.de.html")):
            original = copy.deepcopy(self.release["documentation"])
            mutation(self.release["documentation"]); self.save_release()
            with self.assertRaises(evidence.EvidenceError):
                evidence.template(self.bundle, "release")
            self.release["documentation"] = original
        self.save_release(); (self.bundle / "index.de.html").unlink()
        with self.assertRaises(evidence.EvidenceError):
            evidence.inventory(self.bundle)

    def test_source_blockers_cannot_be_overridden_by_valid_reviewer_signatures(self):
        self.closure.update(status="incomplete", blockers=[{"id": "fixture-missing-sources", "reason": "Fixture deliberately models a source blocker."}])
        self.closure["third_party"][0]["status"] = "incomplete"
        write_json(self.bundle / "metadata/source-closure.json", self.closure)
        self.complete()  # Direct fixture signing deliberately tests a contradictory claim.
        result = self.verify()
        self.assertTrue(result["attestation_gate_passed"])
        self.assertFalse(result["release_gate_passed"])
        self.assertIn("fixture-missing-sources", [row["id"] for row in result["artifact_blockers"]])
        private, password = self.encrypted_private(self.release_key)
        draft = self.proofs / "release-draft.json"; write_json(draft, self.claim("release"))
        with self.assertRaises(evidence.EvidenceError):
            evidence.sign_attestation(self.bundle, self.proofs, draft, private, password=password)

    def test_directory_and_descriptor_changes_during_inventory_are_detected(self):
        original = evidence._measure
        changed = False
        def mutate(path, **kwargs):
            nonlocal changed
            value = original(path, **kwargs)
            if not changed and Path(path).name == self.release["image"]["file"]:
                changed = True
                (self.bundle / "added-during-hashing.txt").write_text("late addition")
            return value
        with mock.patch.object(evidence, "_measure", side_effect=mutate):
            with self.assertRaises(evidence.EvidenceError):
                evidence.inventory(self.bundle)
        (self.bundle / "added-during-hashing.txt").unlink()
        target = self.bundle / self.release["image"]["file"]
        before = target.stat(); changed = False
        def rewrite(path, **kwargs):
            nonlocal changed
            value = original(path, **kwargs)
            if not changed and Path(path) == target:
                changed = True
                target.write_bytes(b"X" * before.st_size)
                os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
            return value
        with mock.patch.object(evidence, "_measure", side_effect=rewrite):
            with self.assertRaises(evidence.EvidenceError):
                evidence.inventory(self.bundle)

    def test_metadata_replacement_during_read_and_late_trust_changes_fail(self):
        target = self.root / "changing.json"; target.write_text('{"before":true}')
        original_read = evidence.os.read
        replaced = False
        def replace(descriptor, size):
            nonlocal replaced
            result = original_read(descriptor, size)
            if not replaced and result:
                replaced = True
                replacement = self.root / "replacement.json"; replacement.write_text('{"after":true}')
                os.replace(replacement, target)
            return result
        with mock.patch.object(evidence.os, "read", side_effect=replace):
            with self.assertRaises(evidence.EvidenceError):
                evidence.read(target)
        self.complete()
        original = evidence.validate_attestation
        def change_trust(*args, **kwargs):
            result = original(*args, **kwargs)
            self.trust.write_bytes(self.trust.read_bytes())
            return result
        with mock.patch.object(evidence, "validate_attestation", side_effect=change_trust):
            with self.assertRaises(evidence.EvidenceError):
                self.verify()

    def test_symlink_bundle_special_files_and_overlapping_evidence_are_rejected(self):
        link = self.root / "linked-bundle"; link.symlink_to(self.bundle, target_is_directory=True)
        with self.assertRaises((evidence.EvidenceError, OSError)):
            evidence.inventory(link)
        special = self.bundle / "not-a-regular-file"; os.mkfifo(special)
        with self.assertRaises(evidence.EvidenceError):
            evidence.inventory(self.bundle)
        special.unlink()
        with self.assertRaises(evidence.EvidenceError):
            evidence.verify(self.bundle, self.root, self.trust)
        with self.assertRaises(evidence.EvidenceError):
            evidence.verify(self.bundle, self.proofs, self.bundle / "reviewer-trust.json")
        (self.bundle / ".offlinewerk-build-in-progress").write_text("unfinished")
        with self.assertRaises(evidence.EvidenceError):
            evidence.inventory(self.bundle)

    def test_outputs_are_exclusive_atomic_and_do_not_follow_links(self):
        target = self.reports / "report.json"
        evidence.write_new(target, {"fixture": FIXTURE})
        original = target.read_bytes()
        with self.assertRaises(FileExistsError):
            evidence.write_new(target, {"overwrite": True})
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(target.stat().st_nlink, 1)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        link = self.reports / "linked.json"; link.symlink_to(target)
        with self.assertRaises(FileExistsError):
            evidence.write_new(link, {"overwrite": True})
        self.assertEqual(target.read_bytes(), original)
        parent_link = self.root / "linked-reports"; parent_link.symlink_to(self.reports, target_is_directory=True)
        with self.assertRaises(OSError):
            evidence.write_new(parent_link / "new.json", {})
        with mock.patch.object(evidence.os, "link", side_effect=OSError("injected publication failure")):
            with self.assertRaises(OSError):
                evidence.write_new(self.reports / "failed.json", {})
        self.assertFalse((self.reports / "failed.json").exists())
        self.assertEqual(list(self.reports.glob(".release-evidence-*")), [])
        result = self.cli("template", "--bundle", self.bundle, "--kind", "release", "--output", self.bundle / "forbidden.json")
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.bundle / "forbidden.json").exists())

    def test_signing_requires_completed_claim_and_encrypted_owner_only_key(self):
        draft = self.proofs / "draft.json"
        write_json(draft, evidence.template(self.bundle, "hardware", "thinkpad-x270"))
        private, password = self.encrypted_private()
        with mock.patch.object(evidence.getpass, "getpass") as prompt:
            with self.assertRaises(evidence.EvidenceError):
                evidence.sign_attestation(self.bundle, self.proofs, draft, private)
            prompt.assert_not_called()
        write_json(draft, self.claim("hardware", "thinkpad-x270"))
        envelope = evidence.sign_attestation(self.bundle, self.proofs, draft, private, password=password)
        write_json(self.proofs / "thinkpad-x270.json", envelope)
        self.issue(self.claim("release"))
        self.assertTrue(self.verify()["release_gate_passed"])
        private.chmod(0o644)
        with self.assertRaises(evidence.EvidenceError):
            evidence.sign_attestation(self.bundle, self.proofs, draft, private, password=password)
        private.write_bytes(self.hardware_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())); private.chmod(0o600)
        with self.assertRaises(evidence.EvidenceError):
            evidence.sign_attestation(self.bundle, self.proofs, draft, private, password=password)

    def test_json_duplicate_keys_nonfinite_numbers_and_oversize_metadata_fail(self):
        path = self.root / "malformed.json"
        for value in ('{"a":1,"a":2}', '{"expires_at":NaN}', '[1,2,3]'):
            path.write_text(value)
            with self.assertRaises(evidence.EvidenceError):
                evidence.read(path)
        path.write_bytes(b"x" * (evidence.MAX_JSON + 1))
        with self.assertRaises(evidence.EvidenceError):
            evidence.read(path)

    def test_documented_policy_authoring_executes_with_real_fixture_keys_in_both_languages(self):
        hardware_public, release_public = self.root / "hardware.public.json", self.root / "release.public.json"
        for path, key in ((hardware_public, self.policy["keys"][0]), (release_public, self.policy["keys"][1])):
            write_json(path, {"id": key["id"], "public_key": key["public_key"]})
        for suffix in ("", ".de"):
            text = (ROOT / f"docs/maintainers/RELEASE_EVIDENCE{suffix}.md").read_text()
            program = text.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
            output = self.root / ("documented-policy" + suffix + ".json")
            result = subprocess.run([sys.executable, "-I", "-", str(hardware_public), self.policy["keys"][0]["id"],
                                     str(release_public), self.policy["keys"][1]["id"], str(output)],
                                    cwd=ROOT, input=program, text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            policy = evidence.read(output)
            evidence.validate_trust(policy, {"thinkpad-x270", "raspberry-pi-4b", "raspberry-pi-5"})
            self.assertEqual([row["roles"] for row in policy["keys"]], [["hardware"], ["release"]])
            self.assertEqual([row["targets"] for row in policy["keys"]], [["thinkpad-x270"], ["release"]])
        self.assertEqual(evidence.read(ROOT / "profiles/release-trust.json")["keys"], [])

    def test_real_keygen_sign_and_verify_cli_end_to_end_remain_fixture_only(self):
        key_directory = self.root / "fixture-keys"; key_directory.mkdir(mode=0o700)
        private, public = key_directory / "reviewer.pem", key_directory / "reviewer.public.json"
        password = "disposable fixture signing passphrase"
        generated = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/component-release.py"), "keygen",
                                    "--private", str(private), "--public", str(public)], cwd=ROOT,
                                   input=password + "\n" + password + "\n", text=True, capture_output=True, timeout=30)
        self.assertEqual(generated.returncode, 0, generated.stderr)
        public_record = json.loads(public.read_text())
        policy = {"schema_version": 1, "repository": evidence.REPOSITORY,
                  "keys": [{**public_record, "roles": ["hardware", "release"], "targets": ["thinkpad-x270", "release"], "expires_at": self.now + 86400}], "revoked_key_ids": []}
        write_json(self.trust, policy)
        for kind, target in (("hardware", "thinkpad-x270"), ("release", "release")):
            draft = self.proofs / (target + "-draft.json")
            args = ["template", "--bundle", self.bundle, "--kind", kind, "--output", draft]
            if kind == "hardware":
                args += ["--target", target]
            prepared = self.cli(*args)
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            self.assertEqual(json.loads(draft.read_text())["environment"], "not-run")
            # Synthetic statements explicitly labelled as fixtures exercise the
            # cryptographic contract, never attest that a real device was run.
            write_json(draft, self.claim(kind, target if kind == "hardware" else None))
            signed = self.cli("sign", "--bundle", self.bundle, "--evidence", self.proofs, "--attestation", draft,
                              "--private", private, "--output", self.proofs / (target + ".json"), input=password + "\n")
            self.assertEqual(signed.returncode, 0, signed.stderr)
        output = self.reports / "fixture-verification-only.json"
        verified = self.cli("verify", "--bundle", self.bundle, "--evidence", self.proofs, "--trust", self.trust, "--output", output)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        report = json.loads(output.read_text())
        self.assertTrue(report["release_gate_passed"])
        self.assertFalse(report["hardware_execution_verified"])
        self.assertFalse(report["public_release_approved"])
        self.assertFalse(report["promotion_performed"])
        self.proof.write_text("tampered fixture evidence")
        blocked = self.reports / "fixture-blocked.json"
        verified = self.cli("verify", "--bundle", self.bundle, "--evidence", self.proofs, "--trust", self.trust, "--output", blocked)
        self.assertEqual(verified.returncode, 2, verified.stderr)
        self.assertFalse(json.loads(blocked.read_text())["release_gate_passed"])
        empty = self.cli("verify", "--bundle", self.bundle, "--evidence", self.proofs,
                         "--trust", ROOT / "profiles/release-trust.json", "--output", self.reports / "empty-trust.json")
        self.assertEqual(empty.returncode, 2)
        self.assertIn("No release reviewers are trusted", empty.stderr)
        self.assertEqual(json.loads((ROOT / "profiles/release-trust.json").read_text())["keys"], [])


if __name__ == "__main__":
    unittest.main()
