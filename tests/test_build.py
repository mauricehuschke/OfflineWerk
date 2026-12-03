"""Package and startup wiring checks, without installing to the test host."""
from __future__ import annotations

import os
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
DOC_SPEC = importlib.util.spec_from_file_location('offlinewerk_build_docs', ROOT/'scripts/check-docs.py')
DOCS = importlib.util.module_from_spec(DOC_SPEC)
DOC_SPEC.loader.exec_module(DOCS)
EXPECTED_COMPONENTS = {
    'core', 'dashboard', 'files', 'knowledge', 'maps', 'media', 'cloud',
    'preparedness', 'outdoors', 'repair', 'first-aid', 'nature', 'content', 'library',
    'cloud-sync', 'photo-import', 'guides', 'scene3d',
}


def package_profile():
    return json.loads((ROOT / 'profiles/component-packages.json').read_text())


class BuildContractTests(unittest.TestCase):
    def assert_real_runtime_inventory(self, unpacked, controls):
        """Use actual dpkg-query over a private database of the built controls."""
        from offlinewerk import runtime_components as runtime

        database = unpacked / 'var/lib/dpkg'
        database.mkdir(parents=True)
        (database / 'status').write_text('\n'.join(
            control.rstrip() + '\nStatus: install ok installed\n'
            for control in controls.values()))
        for name in ('dpkg', 'dpkg-query'):
            # The inventory verifies these fixed system paths too. The copies
            # and private status database exist only in the temporary image.
            shutil.copyfile('/usr/bin/' + name, unpacked / 'usr/bin' / name)
        real_run = subprocess.run
        queries = []

        def isolated_commands(command, **kwargs):
            if command[0] == '/usr/bin/dpkg-query':
                self.assertIn('--admindir=/var/lib/dpkg', command)
                queries.append(command)
                command = [('--admindir=' + str(database)) if part == '--admindir=/var/lib/dpkg' else part
                           for part in command]
            else:
                self.assertEqual(command[:2], ['/usr/bin/dpkg', '--compare-versions'])
            return real_run(command, **kwargs)

        module = unpacked / 'usr/lib/python3/dist-packages/offlinewerk/runtime_components.py'
        with mock.patch.object(runtime, '_SYSTEM_ROOT', unpacked), \
             mock.patch.object(runtime, '_SYSTEM_OWNER', os.getuid()), \
             mock.patch.object(runtime, '__file__', str(module)), \
             mock.patch.object(runtime.subprocess, 'run', side_effect=isolated_commands):
            inventory = runtime.ComponentInventory()
            state = inventory.snapshot()
            self.assertEqual(state['mode'], 'installed')
            self.assertEqual(state['unavailable'], [])
            self.assertEqual({item['id'] for item in state['components']}, EXPECTED_COMPONENTS)
            self.assertEqual(len(state['components']), 18)
            self.assertTrue(all(item['package_installed'] and item['mode'] == 'installed'
                                for item in state['components']))
            frontend = inventory.frontend()
            self.assertEqual(len(frontend), 13)
            by_view = {item['view_id']: item for item in frontend}
            self.assertEqual(set(by_view), {
                'dashboard', 'files', 'knowledge', 'maps', 'media', 'cloud',
                'preparedness', 'outdoors', 'repair', 'first-aid', 'nature', 'imports', 'three',
            })
            self.assertTrue(by_view['dashboard']['standalone'])
            self.assertEqual(by_view['imports']['entrypoint'], '/import-view.js')
            self.assertEqual(by_view['three']['entrypoint'], '/scene3d-view.js')
            self.assertIsNone(inventory.source_wrapper('/apps/files.js'))
        self.assertTrue(queries, 'The real private dpkg database must be queried.')

    def test_live_config_pins_codename_and_keeps_signature_checks(self):
        config = (ROOT / 'live/auto/config').read_text()
        for value in ['--distribution trixie', '-a amd64', '--security true', '--backports false', '--apt-secure true', '--debian-installer live', '--source true']:
            self.assertIn(value, config)
        self.assertNotRegex(config, r'--distribution\s+(stable|testing|sid)\b')
        self.assertNotIn('Check-Valid-Until=false', config)

    def test_services_are_user_services_and_require_storage(self):
        units = ROOT / 'packaging/systemd/user'
        for name in ['content', 'cloud', 'world']:
            service = (units / f'offlinewerk-{name}.service').read_text()
            self.assertIn('ExecCondition=/usr/bin/offlinewerk storage-ready', service)
            self.assertIn('NoNewPrivileges=true', service)
            self.assertNotIn('User=root', service)
        kiwix = (units / 'offlinewerk-kiwix.service').read_text()
        self.assertIn('ExecStart=/usr/bin/offlinewerk kiwix', kiwix)
        self.assertNotIn('ExecCondition=', kiwix)
        for name in ['content', 'cloud', 'world']:
            timer = (units / f'offlinewerk-{name}.timer').read_text()
            self.assertIn('Persistent=true', timer)
            self.assertIn('RandomizedDelaySec=', timer)

    def test_security_updates_never_reboot(self):
        text = (ROOT / 'live/config/includes.chroot/etc/apt/apt.conf.d/52offlinewerk-unattended').read_text()
        self.assertIn('codename=trixie-security', text)
        self.assertIn('Unattended-Upgrade::Automatic-Reboot "false"', text)
        self.assertIn('Unattended-Upgrade::OnlyOnACPower "true"', text)

    @unittest.skipUnless(shutil.which('systemd-analyze'), 'systemd-analyze not available')
    def test_systemd_unit_syntax_with_existing_entrypoint(self):
        # Source validation must not install a binary to the host's /usr/bin.
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            for unit in (ROOT / 'packaging/systemd/user').iterdir():
                text = unit.read_text().replace('/usr/bin/offlinewerk ', str(ROOT/'packaging/bin/offlinewerk')+' ')
                (target/unit.name).write_text(text)
            run = subprocess.run(['systemd-analyze', 'verify', '--man=no', *map(str, sorted(target.iterdir()))], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_package_list_uses_literal_names(self):
        lines = (ROOT / 'live/config/package-lists/offlinewerk.list.chroot').read_text().splitlines()
        names = [line for line in lines if line and not line.startswith('#')]
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            self.assertRegex(name, r'^[a-z0-9][a-z0-9+.-]*$')
        for required in ['task-xfce-desktop', 'kiwix-tools', 'zim-tools', 'qmapshack', 'routino', 'rclone', 'restic', 'firmware-iwlwifi']:
            self.assertIn(required, names)

    def test_prepare_refuses_nonempty_target(self):
        with tempfile.TemporaryDirectory() as temp:
            marker = Path(temp)/'important.txt'
            marker.write_text('leave me alone')
            run = subprocess.run(['bash', str(ROOT/'scripts/prepare-live.sh'), temp], text=True, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(marker.read_text(), 'leave me alone')

    @unittest.skipUnless(shutil.which('dpkg-deb'), 'dpkg-deb not available')
    def test_prepare_bundles_package_and_own_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            run = subprocess.run(['bash', str(ROOT/'scripts/prepare-live.sh'), temp], text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            prepared = Path(temp)
            self.assertTrue((prepared/'.offlinewerk-build').is_file())
            definition = package_profile()
            self.assertEqual(set(definition['required_image_components']), EXPECTED_COMPONENTS)
            expected = {f"{item['package']}_{item['version']}_all.deb" for item in definition['components']}
            self.assertEqual({path.name for path in (prepared/'config/packages.chroot').glob('*.deb')}, expected)
            receipt = json.loads((prepared/'component-packages/packages.json').read_text())
            self.assertTrue(receipt['complete'])
            self.assertEqual({item['id'] for item in receipt['packages']}, EXPECTED_COMPONENTS)
            for name in ('component-packages.json', 'component-source-inputs.json'):
                self.assertTrue((prepared/'config/includes.chroot/usr/share/offlinewerk/build'/name).is_file())
            self.assertEqual(
                (prepared/'config/includes.binary/sources/offlinewerk-components-source.tar.xz').read_bytes(),
                (prepared/'component-packages/offlinewerk-components-source.tar.xz').read_bytes())
            with tarfile.open(prepared/'config/includes.binary/sources/offlinewerk-source.tar.xz') as source:
                names = source.getnames()
            self.assertIn('offlinewerk/src/offlinewerk/__init__.py', names)
            self.assertIn('offlinewerk/scripts/build-deb.sh', names)
            self.assertIn('offlinewerk/README.de.md', names)
            self.assertIn('offlinewerk/AGENTS.md', names)
            self.assertIn('offlinewerk/AGENTS.de.md', names)
            self.assertIn('offlinewerk/packaging/branding/offlinewerk-wallpaper.svg', names)
            self.assertIn('offlinewerk/packaging/branding/LICENSE', names)
            self.assertIn('offlinewerk/profiles/hardware-targets.json', names)
            self.assertFalse(any('/.git/' in name or '/__pycache__/' in name for name in names))

    @unittest.skipUnless(shutil.which('dpkg-deb'), 'dpkg-deb not available')
    def test_deb_contains_code_static_ui_and_unprivileged_units(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)/'out'
            run = subprocess.run(['bash', str(ROOT/'scripts/build-deb.sh'), str(output)], text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            packages = list(output.glob('*.deb'))
            declaration = package_profile()
            expected = {item['package']: item for item in declaration['components']}
            self.assertEqual({item['id'] for item in expected.values()}, EXPECTED_COMPONENTS)
            self.assertEqual(len(packages), len(EXPECTED_COMPONENTS))
            unpacked = Path(temp)/'unpacked'
            owners, controls = {}, {}
            for package in sorted(packages):
                control = subprocess.run(['dpkg-deb', '--field', str(package)], text=True,
                                         capture_output=True, check=True).stdout
                fields = dict(line.split(': ', 1) for line in control.splitlines() if ': ' in line and not line.startswith(' '))
                component = expected[fields['Package']]
                controls[component['id']] = control
                self.assertEqual(fields['Version'], component['version'])
                self.assertEqual(fields['Architecture'], 'all')
                self.assertEqual(fields['Source'], 'offlinewerk (' + next(item['version'] for item in expected.values() if item['id'] == 'core') + ')')
                self.assertIn('Maintainer: OfflineWerk Contributors', control)
                self.assertIn('Homepage: https://github.com/mauricehuschke/OfflineWerk', control)
                members = subprocess.run(['dpkg-deb', '--fsys-tarfile', str(package)], capture_output=True, check=True).stdout
                with tarfile.open(fileobj=io.BytesIO(members), mode='r:') as archive:
                    for member in archive:
                        self.assertFalse(member.issym() or member.islnk(), (component['id'], member.name))
                        self.assertEqual((member.uid, member.gid), (0, 0))
                        if member.isfile():
                            name = member.name.removeprefix('./')
                            self.assertNotIn(name, owners, (name, owners.get(name), component['id']))
                            owners[name] = component['id']
                subprocess.run(['dpkg-deb', '--extract', str(package), str(unpacked)], check=True)
            for component in declaration['components']:
                manifest_path = unpacked/'usr/share/offlinewerk/components'/(component['id']+'.json')
                manifest = json.loads(manifest_path.read_text())
                self.assertEqual({key: manifest[key] for key in ('id', 'type', 'package', 'version', 'app_id')},
                                 {key: component[key] for key in ('id', 'type', 'package', 'version', 'app_id')})
                self.assertEqual(manifest['source']['source_package'], 'offlinewerk')
                for item in manifest['files']:
                    self.assertEqual(owners[item['path'].lstrip('/')], component['id'])
                if component.get('register'):
                    path = 'usr/lib/python3/dist-packages/offlinewerk/static/apps/' + component['id'] + '.js'
                    self.assertEqual(owners[path], component['id'])
                    self.assertIn("if (id === '"+component['app_id']+"') kit.register(id, view)", (unpacked/path).read_text())
                    self.assertIn('offlinewerk (>= ', controls[component['id']])
                for dependency in component.get('components', []):
                    target = next(item['package'] for item in declaration['components'] if item['id'] == dependency)
                    self.assertIn(target + ' (>= ', controls[component['id']])
            self.assertEqual(owners['usr/lib/python3/dist-packages/offlinewerk/library.py'], 'library')
            self.assertEqual(owners['usr/lib/python3/dist-packages/offlinewerk/instructions.py'], 'guides')
            self.assertEqual(owners['usr/lib/python3/dist-packages/offlinewerk/photo_import.py'], 'photo-import')
            self.assertEqual(owners['usr/lib/python3/dist-packages/offlinewerk/scene3d.py'], 'scene3d')
            self.assertEqual(owners['usr/lib/systemd/user/offlinewerk-connectors.service'], 'cloud-sync')
            self.assertEqual(owners['usr/lib/systemd/user/offlinewerk-connectors.timer'], 'cloud-sync')
            for path in [
                'usr/bin/offlinewerk',
                'usr/bin/offlinewerk-session',
                'usr/bin/offlinewerk-components',
                'usr/lib/offlinewerk/offlinewerk-component-install',
                'usr/share/polkit-1/actions/org.offlinewerk.components.policy',
                'etc/offlinewerk/components-trust.json',
                'etc/xdg/autostart/offlinewerk-polkit.desktop',
                'usr/lib/python3/dist-packages/offlinewerk/__init__.py',
                'usr/lib/python3/dist-packages/offlinewerk/cli.py',
                'usr/lib/python3/dist-packages/offlinewerk/__main__.py',
                'usr/lib/python3/dist-packages/offlinewerk/runtime_components.py',
                'usr/lib/python3/dist-packages/offlinewerk/memory_policy.py',
                'usr/share/offlinewerk/guide/INSTALL.html',
                'usr/share/offlinewerk/guide/INSTALL.de.html',
                'usr/share/offlinewerk/guide/guide-index.json',
                'usr/share/offlinewerk/profiles/component-packages.json',
                'usr/share/offlinewerk/scripts/component-inventory.py',
                'usr/share/offlinewerk/scripts/apply-memory-policy.py',
                'usr/share/offlinewerk/scripts/instruction-review.py',
                'etc/offlinewerk/instruction-trust.json',
                'usr/lib/python3/dist-packages/offlinewerk/static/index.html',
                'usr/lib/python3/dist-packages/offlinewerk/static/app.js',
                'usr/lib/python3/dist-packages/offlinewerk/static/style.css',
                'usr/lib/systemd/user/offlinewerk-content.timer',
                'usr/share/applications/offlinewerk.desktop',
                'usr/share/applications/offlinewerk-office.desktop',
                'usr/share/applications/offlinewerk-maps.desktop',
                'usr/share/applications/offlinewerk-files.desktop',
                'usr/share/applications/offlinewerk-navigation.desktop',
                'usr/share/applications/offlinewerk-cloud.desktop',
                'usr/share/offlinewerk/profiles/comaps.json',
                'usr/share/offlinewerk/profiles/comaps-amd64.json',
                'usr/share/offlinewerk/profiles/comaps-arm64.json',
                'usr/share/offlinewerk/profiles/comaps-amd64.build-manifest.json',
                'usr/share/offlinewerk/profiles/comaps-arm64.build-manifest.json',
                'usr/share/offlinewerk/profiles/flathub.flatpakrepo',
                'usr/share/offlinewerk/scripts/install-comaps.sh',
                'usr/share/offlinewerk/scripts/install-comaps.py',
                'usr/share/offlinewerk/scripts/apply-image-branding.py',
                'usr/share/offlinewerk/branding/manifest.json',
                'usr/share/offlinewerk/branding/LICENSE',
                'usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg',
                'usr/share/offlinewerk/profiles/hardware-targets.json',
                'usr/share/offlinewerk/profiles/platform-contract-v2.json',
                'etc/xdg/autostart/offlinewerk.desktop',
                'usr/share/doc/offlinewerk/README.md',
                'usr/share/doc/offlinewerk/README.de.md',
                'usr/share/doc/offlinewerk/docs/INSTALL.md',
                'usr/share/doc/offlinewerk/docs/INSTALL.de.md',
                'usr/share/doc/offlinewerk/docs/maintainers/DOCKER_BUILD.md',
                'usr/share/doc/offlinewerk/docs/maintainers/DOCKER_BUILD.de.md',
                'usr/share/doc/offlinewerk/docs/COMAPS.md',
                'usr/share/doc/offlinewerk/catalogs/instructions/nature-europe.json',
                'usr/share/offlinewerk/catalogs/instructions/nature-europe.json',
                'usr/share/doc/offlinewerk/catalogs/README.md',
                'usr/share/doc/offlinewerk/catalogs/README.de.md',
            ]:
                self.assertTrue((unpacked/path).is_file(), path)
            control = controls['core']
            self.assertIn('Architecture: all', control)
            self.assertIn('Depends: python3', control)
            self.assertIn('Maintainer: OfflineWerk Contributors', control)
            self.assertIn('Homepage: https://github.com/mauricehuschke/OfflineWerk', control)
            self.assertFalse(any(unpacked.rglob('*.pyc')))
            self.assertFalse((unpacked/'etc/fstab').exists())
            self.assertFalse((unpacked/'etc/systemd/zram-generator.conf.d/90-offlinewerk.conf').exists())
            self.assertFalse((unpacked/'etc/systemd/sleep.conf.d/90-offlinewerk.conf').exists())
            self.assertTrue((unpacked/'usr/share/offlinewerk/image-policy/etc/systemd/zram-generator.conf.d/90-offlinewerk.conf').is_file())
            self.assertFalse((unpacked/'etc/crypttab').exists())
            self.assertFalse((unpacked/'etc/os-release').exists())
            self.assertFalse((unpacked/'etc/alternatives/desktop-background').exists())
            self.assertFalse((unpacked/'etc/lightdm/lightdm-gtk-greeter.conf.d/90-offlinewerk.conf').exists())
            self.assertEqual(DOCS.structure_errors(unpacked/'usr/share/doc/offlinewerk'), [])
            runtime_env = dict(os.environ, PYTHONPATH=str(unpacked/'usr/lib/python3/dist-packages'))
            help_run = subprocess.run(['python3', str(unpacked/'usr/bin/offlinewerk'), '--help'],
                                      env=runtime_env, text=True, capture_output=True)
            self.assertEqual(help_run.returncode, 0, help_run.stderr)
            for command in ['storage-ready', 'rclone-config', 'import-map']:
                self.assertIn(command, help_run.stdout)
            # Exercise the builder/runtime boundary using these exact extracted
            # manifests and code, not hand-written runtime manifest fixtures.
            self.assert_real_runtime_inventory(unpacked, controls)

    def test_wallpaper_alternative_cleanup_runs_only_on_removal(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            calls = directory/'calls'
            helper = directory/'update-alternatives'
            helper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$OFFLINEWERK_TEST_CALLS"\n')
            helper.chmod(0o755)
            script = directory/'postrm'
            script.write_text((ROOT/'packaging/debian/postrm').read_text().replace(
                'case "$1" in', 'cleanup_greeter() { :; }\ncase "$1" in', 1))
            environment = dict(os.environ, PATH=str(directory), OFFLINEWERK_TEST_CALLS=str(calls))
            for operation in ['upgrade', 'failed-upgrade', 'abort-install', 'disappear']:
                subprocess.run(['/bin/sh', str(script), operation], env=environment, check=True)
            self.assertFalse(calls.exists())
            for operation in ['remove', 'purge']:
                subprocess.run(['/bin/sh', str(script), operation], env=environment, check=True)
            self.assertEqual(calls.read_text().splitlines(), [
                '--remove desktop-background /usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg'] * 2)

    def test_removal_preserves_edited_or_symlinked_greeter_configuration(self):
        # Exercise the actual cleanup function against temporary configuration,
        # without invoking a maintainer script on the test host's /etc.
        function = (ROOT/'packaging/debian/postrm').read_text().split('case "$1" in', 1)[0]
        command = function + '\ncleanup_greeter "$1"\n'
        managed = ('# Managed by OfflineWerk image construction.\n[greeter]\n'
                   'background=/usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg\n'
                   'default-user-image=/usr/share/offlinewerk/branding/offlinewerk-mark.svg\n')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'greeter.conf'
            path.write_text(managed + '# my preference\n')
            subprocess.run(['/bin/sh', '-c', command, 'cleanup', str(path)], check=True)
            self.assertTrue(path.is_file())
            original = Path(temp)/'owned.conf'
            original.write_text(managed)
            path.unlink()
            path.symlink_to(original)
            subprocess.run(['/bin/sh', '-c', command, 'cleanup', str(path)], check=True)
            self.assertTrue(path.is_symlink())
            self.assertTrue(original.is_file())
            subprocess.run(['/bin/sh', '-c', command, 'cleanup', str(original)], check=True)
            self.assertFalse(original.exists())

    @unittest.skipUnless(shutil.which('dpkg-deb'), 'dpkg-deb not available')
    def test_deb_build_is_repeatable_for_same_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            outputs = []
            for i in range(2):
                out = Path(temp)/str(i)
                run = subprocess.run(['bash', str(ROOT/'scripts/build-deb.sh'), str(out)], text=True, capture_output=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                payloads = {path.name: path.read_bytes() for path in out.glob('*.deb')}
                self.assertEqual(len(payloads), len(EXPECTED_COMPONENTS))
                payloads['offlinewerk-components-source.tar.xz'] = (out/'offlinewerk-components-source.tar.xz').read_bytes()
                payloads['packages.json'] = (out/'packages.json').read_bytes()
                payloads['source-inputs.json'] = (out/'source-inputs.json').read_bytes()
                outputs.append(payloads)
            self.assertEqual(set(outputs[0]), set(outputs[1]))
            for filename, data in outputs[0].items():
                self.assertEqual(data, outputs[1][filename], filename)


if __name__ == '__main__':
    unittest.main()
