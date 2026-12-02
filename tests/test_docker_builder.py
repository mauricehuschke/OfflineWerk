"""Container controller tests without Docker, root, mounts or real disk writes."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


entry = load("docker_entrypoint", "docker/builder/entrypoint.py")
builder = load("docker_distribution", "scripts/build-distribution.py")


class DockerBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.work = self.base / "work"
        self.out = self.base / "output"
        self.work.mkdir()
        self.out.mkdir()

    def quiet(self):
        return mock.patch.multiple(sys, stdout=io.StringIO(), stderr=io.StringIO())

    def test_plan_needs_no_privileges_or_subprocess_and_writes_nothing(self):
        with self.quiet(), mock.patch.object(entry, "environment_preflight") as preflight, \
             mock.patch.object(entry, "run_logged") as run:
            code = entry.execute("plan", "pc-amd64", "unused", source=ROOT, work=self.work, output=self.out)
        self.assertEqual(code, 0)
        preflight.assert_not_called()
        run.assert_not_called()
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertEqual(list(self.work.iterdir()), [])

    def test_run_names_existing_data_and_symlink_paths_are_preserved(self):
        with self.assertRaises(entry.ContainerError):
            entry.create_run(self.work, self.out, "../../elsewhere")
        entry.create_run(self.work, self.out, "run-one")
        keep = self.out / "run-one/keep"
        keep.write_text("old build")
        with self.assertRaises(entry.ContainerError):
            entry.create_run(self.work, self.out, "run-one")
        self.assertEqual(keep.read_text(), "old build")
        link = self.base / "link"
        link.symlink_to(self.work, target_is_directory=True)
        with self.assertRaises(entry.ContainerError):
            entry.create_run(link, self.out, "run-two")

    def test_windows_copy_normalizes_line_endings_and_executable_bits_only_in_copy(self):
        source = self.base / "checkout"
        (source / "scripts").mkdir(parents=True)
        script = source / "scripts/build.sh"
        script.write_bytes(b"#!/bin/sh\r\necho OfflineWerk\r\n")
        script.chmod(0o644)
        (source / "scripts/asset.bin").write_bytes(b"\x00\r\n\xff")
        (source / "rclone.conf").write_text("private token")
        (source / "README.md").write_text("User guide")
        copied = self.work / "source"
        with mock.patch.object(entry, "git_metadata", return_value={"git_commit": "a" * 40, "working_tree_modified": True}):
            meta = entry.copy_source(source, copied, ["scripts", "README.md"])
        self.assertEqual(script.read_bytes(), b"#!/bin/sh\r\necho OfflineWerk\r\n")
        self.assertFalse(script.stat().st_mode & 0o111)
        self.assertEqual((copied / "scripts/build.sh").read_bytes(), b"#!/bin/sh\necho OfflineWerk\n")
        self.assertEqual((copied / "scripts/build.sh").stat().st_mode & 0o777, 0o755)
        self.assertEqual((copied / "README.md").stat().st_mode & 0o777, 0o644)
        self.assertEqual((copied / "scripts/asset.bin").read_bytes(), b"\x00\r\n\xff")
        self.assertFalse((copied / "rclone.conf").exists())
        self.assertEqual(meta["normalized_crlf_files"], ["scripts/build.sh"])

    def test_source_links_cannot_copy_arbitrary_host_files(self):
        source = self.base / "checkout"
        source.mkdir()
        secret = self.base / "secret"
        secret.write_text("not a build input")
        (source / "README.md").symlink_to(secret)
        with self.assertRaises(entry.ContainerError):
            entry.copy_source(source, self.work / "source", ["README.md"])

    def test_copied_source_keeps_git_provenance_in_distribution_inventory(self):
        copied = self.work / "source"
        copied.mkdir()
        (copied / "README.md").write_text("copied working tree")
        (copied / ".offlinewerk-snapshot.json").write_text(json.dumps({
            "schema_version": 1, "origin": "docker-readonly-checkout",
            "git_commit": "a" * 40, "working_tree_modified": True, "normalized_crlf_files": ["README.md"]}))
        build = self.work / "build"
        build.mkdir()
        with mock.patch.object(builder, "ROOT", copied), \
             mock.patch.object(builder.subprocess, "check_output", side_effect=subprocess.CalledProcessError(128, "git")):
            builder.own_source(build)
        inventory = json.loads((build / "source-inputs.json").read_text())
        self.assertEqual(inventory["git_commit"], "a" * 40)
        self.assertTrue(inventory["working_tree_modified"])
        self.assertEqual(inventory["git_metadata_origin"], "docker-readonly-checkout")
        self.assertEqual(inventory["files"][0]["path"], "README.md")

    def test_preflight_failure_is_recorded_and_never_starts_build(self):
        with self.quiet(), mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(entry, "environment_preflight", side_effect=entry.ContainerError("not enough space")), \
             mock.patch.object(entry, "run_logged") as run:
            self.assertEqual(entry.execute("build", "pc-amd64", "failed", source=ROOT, work=self.work, output=self.out), 1)
        run.assert_not_called()
        report = json.loads((self.out / "failed/run.json").read_text())
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["distribution_built"])
        self.assertIn("not enough space", (self.out / "failed/build.log").read_text())

    def test_check_runs_probe_only_and_never_claims_an_image_or_boot(self):
        with self.quiet(), mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(entry, "environment_preflight", return_value=({}, {})), \
             mock.patch.object(entry, "run_logged") as run:
            self.assertEqual(entry.execute("check", "pc-amd64", "checked", source=ROOT, work=self.work, output=self.out), 0)
        self.assertEqual(run.call_count, 1)
        self.assertIn("probe.py", " ".join(map(str, run.call_args.args[0])))
        report = json.loads((self.out / "checked/run.json").read_text())
        self.assertEqual(report["status"], "check-passed")
        self.assertFalse(report["distribution_built"])
        self.assertFalse(report["boot_validated"])
        self.assertFalse((self.out / "checked/download").exists())

    def test_exit_zero_without_artifacts_is_a_failure(self):
        with self.quiet(), mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(entry, "environment_preflight", return_value=({}, {})), \
             mock.patch.object(entry, "run_logged") as run:
            self.assertEqual(entry.execute("build", "pc-amd64", "empty-result", source=ROOT, work=self.work, output=self.out), 1)
        self.assertEqual(run.call_count, 2)
        report = json.loads((self.out / "empty-result/run.json").read_text())
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["distribution_built"])

    def test_child_error_is_not_swallowed(self):
        with self.quiet(), self.assertRaisesRegex(entry.ContainerError, "17"):
            entry.run_logged([sys.executable, "-c", "raise SystemExit(17)"])

    def test_explicit_runtime_source_input_is_forwarded_without_claiming_success(self):
        sources = self.base / "runtime-sources"
        sources.mkdir()
        (sources / "receipt.json").write_text('{"status":"draft"}\n')
        with self.quiet(), mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(entry, "environment_preflight", return_value=({}, {})), \
             mock.patch.object(entry, "run_logged") as run:
            code = entry.execute("build", "pc-amd64", "source-input", source=ROOT, work=self.work,
                                 output=self.out, runtime_sources=sources)
        self.assertEqual(code, 1)  # No image is manufactured by the command fixture.
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[-1].args[0][-2:], ["--runtime-sources", sources])
        report = json.loads((self.out / "source-input/run.json").read_text())
        self.assertFalse(report["distribution_built"])

    def test_source_input_requires_regular_receipt_before_starting_a_run(self):
        sources = self.base / "runtime-sources"
        sources.mkdir()
        with self.assertRaises(entry.ContainerError):
            entry.execute("build", "pc-amd64", "no-source-receipt", source=ROOT, work=self.work,
                          output=self.out, runtime_sources=sources)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_public_update_policy_is_validated_and_forwarded_read_only(self):
        from test_image_update_trust import public_policy
        policy = self.base / "selected-trust.json"
        policy.write_text(json.dumps(public_policy()))
        with self.quiet(), mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(entry, "environment_preflight", return_value=({}, {})), \
             mock.patch.object(entry, "run_logged") as run:
            code = entry.execute("build", "pc-amd64", "trust-input", source=ROOT, work=self.work,
                                 output=self.out, update_trust=policy)
        self.assertEqual(code, 1)  # No actual OS artifact from the subprocess fixture.
        self.assertEqual(run.call_args_list[-1].args[0][-2:], ["--update-trust", policy])
        value = json.loads(policy.read_text())
        value["private_key"] = "must not be staged"
        policy.write_text(json.dumps(value))
        with self.assertRaises(entry.ContainerError):
            entry.execute("build", "pc-amd64", "private-refused", source=ROOT, work=self.work,
                          output=self.out, update_trust=policy)
        self.assertFalse((self.out / "private-refused").exists())

    def test_owner_ids_must_be_complete_and_chown_does_not_follow_links(self):
        self.assertIsNone(entry.ownership_ids({}))
        self.assertEqual(entry.ownership_ids({"OFFLINEWERK_HOST_UID": "1000", "OFFLINEWERK_HOST_GID": "1001"}), (1000, 1001))
        for values in ({"OFFLINEWERK_HOST_UID": "1000"}, {"OFFLINEWERK_HOST_UID": "-1", "OFFLINEWERK_HOST_GID": "0"}):
            with self.assertRaises(entry.ContainerError):
                entry.ownership_ids(values)
        directory = self.out / "own-run"
        directory.mkdir()
        (directory / "regular").write_text("output")
        (directory / "link").symlink_to(self.base)
        with mock.patch.object(entry.os, "chown") as chown:
            entry.set_output_owner(directory, (1000, 1001))
        self.assertEqual({call.args[0] for call in chown.call_args_list}, {directory, directory / "regular"})
        self.assertTrue(all(call.kwargs == {"follow_symlinks": False} for call in chown.call_args_list))


if __name__ == "__main__":
    unittest.main()
