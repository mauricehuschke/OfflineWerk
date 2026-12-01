"""Package and startup wiring checks, without installing to the test host."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BuildContractTests(unittest.TestCase):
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
            self.assertEqual(len(list((prepared/'config/packages.chroot').glob('*.deb'))), 1)
            with tarfile.open(prepared/'config/includes.binary/sources/prepBerlin-source.tar.xz') as source:
                names = source.getnames()
            self.assertIn('prepBerlin/src/offlinewerk/__init__.py', names)
            self.assertIn('prepBerlin/scripts/build-deb.sh', names)
            self.assertIn('prepBerlin/README.de.md', names)
            self.assertIn('prepBerlin/AGENTS.md', names)
            self.assertIn('prepBerlin/AGENTS.de.md', names)
            self.assertFalse(any('/.git/' in name or '/__pycache__/' in name for name in names))

    @unittest.skipUnless(shutil.which('dpkg-deb'), 'dpkg-deb not available')
    def test_deb_contains_code_static_ui_and_unprivileged_units(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)/'out'
            run = subprocess.run(['bash', str(ROOT/'scripts/build-deb.sh'), str(output)], text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            packages = list(output.glob('*.deb'))
            self.assertEqual(len(packages), 1)
            unpacked = Path(temp)/'unpacked'
            subprocess.run(['dpkg-deb', '--extract', str(packages[0]), str(unpacked)], check=True)
            for path in [
                'usr/bin/offlinewerk',
                'usr/bin/offlinewerk-session',
                'usr/lib/python3/dist-packages/offlinewerk/__init__.py',
                'usr/lib/python3/dist-packages/offlinewerk/cli.py',
                'usr/lib/python3/dist-packages/offlinewerk/__main__.py',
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
                'etc/xdg/autostart/offlinewerk.desktop',
                'usr/share/doc/offlinewerk/README.md',
                'usr/share/doc/offlinewerk/README.de.md',
                'usr/share/doc/offlinewerk/docs/INSTALL.md',
                'usr/share/doc/offlinewerk/docs/INSTALL.de.md',
                'usr/share/doc/offlinewerk/docs/maintainers/DOCKER_BUILD.md',
                'usr/share/doc/offlinewerk/docs/maintainers/DOCKER_BUILD.de.md',
                'usr/share/doc/offlinewerk/docs/COMAPS.md',
                'usr/share/doc/offlinewerk/catalogs/README.md',
                'usr/share/doc/offlinewerk/catalogs/README.de.md',
            ]:
                self.assertTrue((unpacked/path).is_file(), path)
            control = subprocess.run(['dpkg-deb', '--field', str(packages[0])], text=True, capture_output=True, check=True).stdout
            self.assertIn('Architecture: all', control)
            self.assertIn('Depends: python3', control)
            self.assertFalse(any(unpacked.rglob('*.pyc')))
            self.assertFalse((unpacked/'etc/fstab').exists())
            self.assertFalse((unpacked/'etc/crypttab').exists())
            runtime_env = dict(os.environ, PYTHONPATH=str(unpacked/'usr/lib/python3/dist-packages'))
            help_run = subprocess.run(['python3', str(unpacked/'usr/bin/offlinewerk'), '--help'],
                                      env=runtime_env, text=True, capture_output=True)
            self.assertEqual(help_run.returncode, 0, help_run.stderr)
            for command in ['storage-ready', 'rclone-config', 'import-map']:
                self.assertIn(command, help_run.stdout)

    @unittest.skipUnless(shutil.which('dpkg-deb'), 'dpkg-deb not available')
    def test_deb_build_is_repeatable_for_same_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            outputs = []
            for i in range(2):
                out = Path(temp)/str(i)
                run = subprocess.run(['bash', str(ROOT/'scripts/build-deb.sh'), str(out)], text=True, capture_output=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                outputs.append(next(out.glob('*.deb')).read_bytes())
            self.assertEqual(outputs[0], outputs[1])


if __name__ == '__main__':
    unittest.main()
