"""Trust and pinning checks; never install Flatpak or touch the system store."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("prepberlin_comaps_installer", ROOT/'scripts/install-comaps.py')
INSTALLER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INSTALLER)


class CoMapsInstallTests(unittest.TestCase):
    def test_default_is_read_only_without_subprocess_or_network(self):
        output = io.StringIO()
        with mock.patch.object(INSTALLER, 'run', side_effect=AssertionError('unexpected command')), \
             mock.patch.object(INSTALLER, 'apply', side_effect=AssertionError('unexpected installation')), \
             contextlib.redirect_stdout(output):
            code = INSTALLER.main([])
        self.assertEqual(code, 0)
        self.assertIn('Nur Plan', output.getvalue())
        self.assertIn('app/app.comaps.comaps/x86_64/stable', output.getvalue())

    def test_install_and_update_never_deploy_floating_latest(self):
        profile, _, items = INSTALLER.load_profile(ROOT/'profiles/comaps.json')
        for item in items:
            for existing in (False, True):
                pull, deploy = INSTALLER.component_commands(profile, item, existing)
                self.assertEqual(pull[-1], item['ref']+'@'+item['ostree_commit'])
                self.assertIn('--no-pull', deploy)
                self.assertIn('--no-related', deploy)
                self.assertIn('--no-deps', deploy)
                self.assertIn('--system', deploy)
                self.assertEqual(deploy[-1], item['ref'])
                self.assertNotIn('--no-gpg-verify', pull + deploy)
                if existing:
                    self.assertIn('--commit='+item['ostree_commit'], deploy)

    def test_modified_repository_descriptor_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for name in ('comaps.json', 'flathub.flatpakrepo'):
                shutil.copyfile(ROOT/'profiles'/name, directory/name)
            descriptor = directory/'flathub.flatpakrepo'
            descriptor.write_text(descriptor.read_text().replace('https://dl.flathub.org/repo/', 'https://example.org/repo/'))
            with self.assertRaisesRegex(ValueError, 'Repositorybeschreibung'):
                INSTALLER.load_profile(directory/'comaps.json')

    def test_missing_commit_cannot_be_replaced_with_branch_name(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            shutil.copyfile(ROOT/'profiles/flathub.flatpakrepo', directory/'flathub.flatpakrepo')
            profile = json.loads((ROOT/'profiles/comaps.json').read_text())
            profile['ostree_commit'] = 'latest'
            (directory/'comaps.json').write_text(json.dumps(profile))
            with self.assertRaisesRegex(ValueError, 'OSTree-Commit'):
                INSTALLER.load_profile(directory/'comaps.json')


if __name__ == '__main__':
    unittest.main()
