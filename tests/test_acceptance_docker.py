"""Container orchestration boundaries; no mocked run is called OS acceptance."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT/path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


docker = load('acceptance_docker', 'scripts/acceptance-docker.py')
inner = load('acceptance_inner', 'docker/acceptance/lifecycle.py')


class DockerAcceptanceContracts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.baseline = self.root/'older packages'; self.baseline.mkdir()
        self.bundle = self.root/'new bundle'; self.bundle.mkdir()
        self.trust = self.root/'public-trust.json'; self.trust.write_text('{}')
        self.args = SimpleNamespace(baseline=self.baseline, bundle=self.bundle, trust=self.trust,
                                    output=self.root/'report', image='offlinewerk-acceptance:local')
        self.image = 'sha256:' + 'a'*64

    def test_isolated_invocation_uses_immutable_image_no_network_and_readonly_inputs(self):
        self.args.output.mkdir()
        args = docker.arguments(self.args, self.image)
        self.assertIn('--network=none', args)
        self.assertIn('--security-opt=no-new-privileges', args)
        self.assertIn('--cap-drop=ALL', args)
        self.assertNotIn('--privileged', args)
        self.assertNotIn('/var/run/docker.sock', ' '.join(args))
        mounts = [args[i+1] for i,v in enumerate(args) if v == '--mount']
        self.assertEqual(len([s for s in mounts if s.endswith(',readonly')]), 4)
        self.assertEqual([s for s in mounts if not s.endswith(',readonly')],
                         [f'type=bind,src={self.args.output},dst=/results'])
        self.assertEqual(args[-5:], [self.image, '/usr/bin/python3', '-I', '/acceptance/lifecycle.py', 'run'])

    def test_missing_docker_records_unavailable_without_running_any_host_package_command(self):
        runner = mock.Mock()
        with mock.patch.object(docker.shutil, 'which', return_value=None), mock.patch('builtins.print'):
            self.assertEqual(docker.run(self.args, runner=runner), 2)
        runner.assert_not_called()
        report = json.loads((self.args.output/'runner.json').read_text())
        self.assertEqual(report['status'], 'unavailable')
        self.assertFalse(report['host_packages_modified'])
        self.assertFalse(report['public_release_approved'])

    def test_remote_context_refused_before_any_container_run(self):
        runner = mock.Mock(return_value=SimpleNamespace(stdout='"ssh://remote-host"'))
        with mock.patch.object(docker.shutil, 'which', return_value='/usr/bin/docker'), \
             mock.patch.dict(os.environ, {}, clear=True), mock.patch('builtins.print'):
            self.assertEqual(docker.run(self.args, runner=runner), 2)
        self.assertEqual(runner.call_count, 1)
        self.assertIn('local Docker', json.loads((self.args.output/'runner.json').read_text())['reason'])

    def test_changed_image_label_is_rejected(self):
        runner = mock.Mock(return_value=SimpleNamespace(stdout=json.dumps([{'Id': self.image, 'Config': {'Labels': {}}}])))
        with mock.patch.object(docker.shutil, 'which', return_value='/usr/bin/docker'), \
             mock.patch.dict(os.environ, {'DOCKER_HOST': 'unix:///var/run/docker.sock'}), mock.patch('builtins.print'):
            self.assertEqual(docker.run(self.args, runner=runner), 2)
        self.assertEqual(runner.call_count, 1)

    def test_modelled_container_success_requires_matching_result_and_zero_exit(self):
        calls = []
        def runner(args, **kwargs):
            calls.append(args)
            if args[:3] == ['docker', 'image', 'inspect']:
                return SimpleNamespace(stdout=json.dumps([{'Id': self.image, 'Config': {'Labels': {'org.offlinewerk.acceptance': 'package-lifecycle-v1'}}}]))
            (self.args.output/'lifecycle.json').write_text(json.dumps({'status': 'passed', 'scope': 'explicit-unit-test-fixture'}))
            return SimpleNamespace(returncode=0)
        with mock.patch.object(docker.shutil, 'which', return_value='/usr/bin/docker'), \
             mock.patch.dict(os.environ, {'DOCKER_HOST': 'unix:///var/run/docker.sock'}), mock.patch('builtins.print'):
            self.assertEqual(docker.run(self.args, runner=runner), 0)
        report = json.loads((self.args.output/'runner.json').read_text())
        self.assertEqual(report['status'], 'passed')
        self.assertFalse(report['physical_hardware_tested'])
        self.assertTrue(report['lifecycle_report_sha256'])
        self.assertEqual(len(calls), 2)

    def test_existing_output_symlinks_mount_separators_and_bundle_owned_trust_refused(self):
        self.args.output.mkdir()
        with self.assertRaises(FileExistsError): docker.run(self.args)
        linked = self.root/'linked'; linked.symlink_to(self.baseline)
        with self.assertRaises(ValueError): docker.canonical_path(linked, directory=True)
        comma = self.root/'comma,path'; comma.mkdir()
        with self.assertRaises(ValueError): docker.canonical_path(comma, directory=True)
        self.args.trust = self.bundle/'trust.json'; self.args.trust.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'outside'): docker.arguments(self.args, self.image)

    def test_inner_refuses_direct_host_execution_without_disposable_contract(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, 'disposable Docker'): inner.guard()


if __name__ == '__main__':
    unittest.main()
