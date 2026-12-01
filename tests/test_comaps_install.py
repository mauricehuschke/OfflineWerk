"""Trust and pinning checks; never install Flatpak or touch the system store."""
import contextlib
import importlib.util
import io
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("offlinewerk_comaps_installer", ROOT/'scripts/install-comaps.py')
INSTALLER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INSTALLER)


class CoMapsInstallTests(unittest.TestCase):
    def profile_copy(self, directory, architecture='arm64', mutate=lambda value: None):
        shutil.copyfile(ROOT/'profiles/flathub.flatpakrepo', directory/'flathub.flatpakrepo')
        profile = json.loads(INSTALLER.target_profile(architecture).read_text())
        source_name = profile['source_lock']['embedded_manifest']
        shutil.copyfile(ROOT/'profiles'/source_name, directory/source_name)
        mutate(profile)
        path = directory/'profile.json'
        path.write_text(json.dumps(profile))
        return path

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
            for name in ('comaps.json', 'flathub.flatpakrepo', 'comaps-amd64.build-manifest.json'):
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

    def test_architecture_profiles_bind_every_runtime_and_source_manifest(self):
        profiles = []
        for architecture, expected in (('amd64', 'x86_64'), ('arm64', 'aarch64')):
            profile, _, items = INSTALLER.load_profile(INSTALLER.target_profile(architecture))
            profiles.append(profile)
            self.assertEqual(profile['debian_arch'], architecture)
            self.assertEqual(profile['flatpak_arch'], expected)
            self.assertTrue(all(item['ref'].split('/')[2] == expected for item in items))
            self.assertEqual(profile['metadata_verified']['primary_fingerprint'], profile['gpg_primary_fingerprint'])
            source = ROOT/'profiles'/profile['source_lock']['embedded_manifest']
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), profile['source_lock']['sha256'])
            manifest = json.loads(source.read_text())
            app_sources = next(m['sources'] for m in manifest['modules'] if m['name'] == 'comaps')
            self.assertTrue(any(s.get('commit') == profile['source_git_commit'] for s in app_sources))
            self.assertFalse(profile['source_lock']['corresponding_source_complete'])
        self.assertNotEqual(profiles[0]['ostree_commit'], profiles[1]['ostree_commit'])
        self.assertEqual(profiles[0]['map_series'], profiles[1]['map_series'])
        self.assertEqual(profiles[0]['base_map_version'], profiles[1]['base_map_version'])
        with self.assertRaises(ValueError):
            INSTALLER.target_profile('armhf')

    def test_mixed_architecture_runtime_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            def mutate(value):
                value['runtime_components'][1]['ref'] = value['runtime_components'][1]['ref'].replace('/aarch64/', '/x86_64/')
            path = self.profile_copy(Path(temp), mutate=mutate)
            with self.assertRaisesRegex(ValueError, 'Zielarchitektur'):
                INSTALLER.load_profile(path)

    def test_modified_bundled_source_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            path = self.profile_copy(directory)
            (directory/'comaps-arm64.build-manifest.json').write_text('{}\n')
            with self.assertRaisesRegex(ValueError, 'Quellmanifest-Beleg wurde verändert'):
                INSTALLER.load_profile(path)

    def test_target_dpkg_architecture_and_raspberry_pi_os_are_checked(self):
        arm, _, _ = INSTALLER.load_profile(INSTALLER.target_profile('arm64'))
        for system in ('debian', 'raspbian'):
            INSTALLER.validate_target_system(arm, {'ID': system, 'VERSION_CODENAME': 'trixie'}, 'arm64')
        for actual in ('amd64', 'armhf', 'i386'):
            with self.assertRaisesRegex(ValueError, 'Zielabbild'):
                INSTALLER.validate_target_system(arm, {'ID': 'raspbian', 'VERSION_CODENAME': 'trixie'}, actual)
        with self.assertRaisesRegex(ValueError, 'Trixie'):
            INSTALLER.validate_target_system(arm, {'ID': 'raspbian', 'VERSION_CODENAME': 'bookworm'}, 'arm64')

    def test_chroot_commands_do_not_inherit_host_stores_or_dbus(self):
        contaminated = {'FLATPAK_SYSTEM_DIR': '/host/store', 'OSTREE_REPO': '/host/repo',
                        'FLATPAK_TRIGGERSDIR': '/host/triggers', 'DBUS_SYSTEM_BUS_ADDRESS': 'unix:path=/host/bus',
                        'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/host/session', 'XDG_RUNTIME_DIR': '/host/run',
                        'DISPLAY': ':0', 'XDG_DATA_DIRS': '/host/data',
                        'HTTPS_PROXY': 'https://proxy.invalid', 'HOME': '/root'}
        with mock.patch.dict(os.environ, contaminated, clear=True):
            env = INSTALLER.command_environment()
        self.assertFalse(any(k.startswith(('FLATPAK_', 'OSTREE_', 'DBUS_')) for k in env))
        self.assertNotIn('XDG_RUNTIME_DIR', env)
        self.assertNotIn('DISPLAY', env)
        self.assertNotIn('XDG_DATA_DIRS', env)
        self.assertEqual(env['HOME'], '/root')
        self.assertEqual(env['HTTPS_PROXY'], 'https://proxy.invalid')
        arm, _, items = INSTALLER.load_profile(INSTALLER.target_profile('arm64'))
        for item in items:
            pull, deploy = INSTALLER.component_commands(arm, item)
            self.assertIn('--no-pull', deploy)
            self.assertEqual(pull[-1], item['ref']+'@'+item['ostree_commit'])
            self.assertFalse(any(x in pull+deploy for x in ('--no-gpg-verify', '--no-sandbox', '--no-triggers')))

    def test_explicit_arm_plan_does_not_run_mutating_commands(self):
        output = io.StringIO()
        with mock.patch.object(INSTALLER, 'run', side_effect=AssertionError('unexpected command')), contextlib.redirect_stdout(output):
            self.assertEqual(INSTALLER.main(['--profile', str(INSTALLER.target_profile('arm64'))]), 0)
        self.assertIn('/aarch64/stable', output.getvalue())
        self.assertNotIn('/x86_64/', output.getvalue())

    def test_navigation_and_world_defaults_use_dpkg_arm_profile(self):
        from offlinewerk import navigation
        from offlinewerk.worldmaps import WorldMapManager
        with mock.patch.object(navigation, 'debian_architecture', return_value='arm64'):
            profile = navigation.load_profile()
            manager = WorldMapManager(object())
        self.assertEqual(profile['flatpak_arch'], 'aarch64')
        self.assertEqual(manager._profile()['ref'], profile['ref'])
        keys = ('XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'TMPDIR', 'MWM_WRITABLE_DIR', 'MWM_RESOURCES_DIR')
        with mock.patch.object(navigation.shutil, 'which', return_value='/usr/bin/flatpak'):
            command = navigation.flatpak_command(profile, {key: '/hdd/'+key for key in keys}, Path('/hdd/writable'), Path('/hdd/maps'), [])
        self.assertIn('--arch=aarch64', command)
        self.assertNotIn('--arch=x86_64', command)
        with mock.patch.object(navigation.subprocess, 'run', return_value=SimpleNamespace(stdout='arm64\n')) as run:
            self.assertEqual(navigation.debian_architecture.__wrapped__(), 'arm64')
        self.assertEqual(run.call_args.args[0], ['/usr/bin/dpkg', '--print-architecture'])

    def test_runtime_probe_uses_full_architecture_specific_refs(self):
        from offlinewerk import navigation
        self.addCleanup(setattr, navigation, '_PROBE_CACHE', None)
        profile = navigation.load_profile('arm64')
        refs = [{'ref': profile['ref'], 'ostree_commit': profile['ostree_commit']}, *profile['runtime_components']]
        with mock.patch.object(navigation, 'load_profile', return_value=profile), \
             mock.patch.object(navigation.shutil, 'which', return_value='/usr/bin/flatpak'), \
             mock.patch.object(navigation.subprocess, 'run', side_effect=[SimpleNamespace(returncode=0, stdout=r['ostree_commit']+'\n') for r in refs]) as probe:
            status = navigation.runtime_status(force=True)
        self.assertTrue(status['compatible'])
        self.assertEqual([call.args[0][-1] for call in probe.call_args_list], [r['ref'] for r in refs])


if __name__ == '__main__':
    unittest.main()
