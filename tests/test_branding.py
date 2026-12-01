"""Image branding: preserve the base, stay inside a fixture, fail closed."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('offlinewerk_image_branding', ROOT / 'scripts/apply-image-branding.py')
branding = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(branding)
BASE = ('PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nNAME="Debian GNU/Linux"\n'
        'VERSION_ID="13"\nVERSION="13 (trixie)"\nVERSION_CODENAME=trixie\nID=debian\n'
        'HOME_URL="https://www.debian.org/"\n')


class BrandingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'image'
        (self.root / 'etc').mkdir(parents=True)
        (self.root / 'usr/lib').mkdir(parents=True)
        (self.root / 'usr/lib/os-release').write_text(BASE)
        (self.root / 'etc/os-release').symlink_to('../usr/lib/os-release')
        shutil.copytree(ROOT / 'packaging/branding', self.root / 'usr/share/offlinewerk/branding')
        self.user_config = self.root / 'home/person/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml'
        self.user_config.parent.mkdir(parents=True)
        self.user_config.write_text('<channel><property name="last-image" value="/home/person/photo.jpg"/></channel>\n')

    def apply(self, target='pc-amd64'):
        return branding.configure(self.root, target, '0.1.0', None, True)

    def snapshot(self):
        return {str(p.relative_to(self.root)): ('link', str(p.readlink())) if p.is_symlink()
                else ('file', p.read_bytes()) for p in self.root.rglob('*') if p.is_file() or p.is_symlink()}

    def test_plan_is_read_only(self):
        before = self.snapshot()
        plan = branding.configure(self.root, 'pc-amd64', '0.1.0', None, False)
        self.assertFalse(plan['applied'])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(plan['base_os_release']['ID'], 'debian')

    @unittest.skipUnless(Path('/usr/bin/update-alternatives').is_file(), 'Debian alternatives tool needed')
    def test_apply_preserves_base_and_personal_choices_and_sets_real_alternative(self):
        personal = self.user_config.read_bytes()
        receipt = self.apply()
        display = branding.parse_os_release((self.root / 'etc/os-release').read_text())
        self.assertEqual(display['NAME'], 'OfflineWerk OS')
        self.assertEqual(display['IMAGE_ID'], 'offlinewerk')
        self.assertEqual(display['VERSION_ID'], '13')
        self.assertEqual(display['VERSION'], '13 (trixie)')
        self.assertEqual(display['ID'], 'debian')
        self.assertIn('Debian GNU/Linux', display['PRETTY_NAME'])
        self.assertEqual((self.root / 'usr/lib/os-release').read_text(), BASE)
        self.assertEqual((self.root / branding.BASE_COPY.lstrip('/')).read_text(), BASE)
        self.assertEqual(self.user_config.read_bytes(), personal)
        query = subprocess.run(['/usr/bin/update-alternatives', '--root', str(self.root),
                                '--log', '/var/log/offlinewerk-alternatives.log',
                                '--query', 'desktop-background'], capture_output=True, text=True, check=True)
        self.assertIn('Value: ' + branding.WALLPAPER, query.stdout)
        self.assertEqual((self.root / 'etc/alternatives/desktop-background').readlink(), Path(branding.WALLPAPER))
        self.assertEqual(receipt['scope'], 'image-configuration-only')
        stored = json.loads((self.root / branding.RECEIPT.lstrip('/')).read_text())
        self.assertEqual(stored['asset_sha256'], receipt['asset_sha256'])
        self.assertEqual(stored['base_os_release'], branding.parse_os_release(BASE))
        self.assertTrue((self.root / 'var/log/offlinewerk-alternatives.log').is_file())

    @unittest.skipUnless(Path('/usr/bin/update-alternatives').is_file(), 'Debian alternatives tool needed')
    def test_reapply_keeps_original_base_and_receipt(self):
        self.apply()
        base_before = (self.root / branding.BASE_COPY.lstrip('/')).read_bytes()
        receipt_before = (self.root / branding.RECEIPT.lstrip('/')).read_bytes()
        display_before = (self.root / 'etc/os-release').read_bytes()
        self.apply()
        self.assertEqual((self.root / branding.BASE_COPY.lstrip('/')).read_bytes(), base_before)
        self.assertEqual((self.root / branding.RECEIPT.lstrip('/')).read_bytes(), receipt_before)
        self.assertEqual((self.root / 'etc/os-release').read_bytes(), display_before)

    @unittest.skipUnless(Path('/usr/bin/update-alternatives').is_file(), 'Debian alternatives tool needed')
    def test_pi_preserves_raspberry_base_identity(self):
        source = BASE.replace('ID=debian\n', 'ID=raspbian\nID_LIKE=debian\n')
        (self.root / 'usr/lib/os-release').write_text(source)
        self.apply('raspberrypi-arm64')
        display = branding.parse_os_release((self.root / 'etc/os-release').read_text())
        self.assertEqual(display['ID'], 'raspbian')
        self.assertEqual(display['ID_LIKE'], 'debian')

    def test_wrong_base_or_context_rejected_before_writes(self):
        (self.root / 'usr/lib/os-release').write_text(BASE.replace('VERSION_ID="13"', 'VERSION_ID="14"'))
        before = self.snapshot()
        with self.assertRaises(branding.BrandingError):
            self.apply()
        self.assertEqual(self.snapshot(), before)
        with self.assertRaises(branding.BrandingError):
            branding.configure(self.root, 'pc-amd64', '0.1.0', 'systemd-nspawn', True)
        self.assertEqual(self.snapshot(), before)

    def test_running_host_without_image_proof_rejected(self):
        with self.assertRaises(branding.BrandingError):
            branding.validate_context(Path('/'), 'pc-amd64', None)
        with mock.patch.object(branding.os, 'geteuid', return_value=0):
            with mock.patch.object(Path, 'stat', return_value=type('Stat', (), {'st_dev': 1, 'st_ino': 2})()):
                with self.assertRaisesRegex(branding.BrandingError, 'running host'):
                    branding.validate_context(Path('/'), 'pc-amd64', 'live-build')
        with mock.patch.object(branding.os, 'geteuid', return_value=0):
            with mock.patch.object(Path, 'read_text', return_value='docker\n'):
                with self.assertRaises(branding.BrandingError):
                    branding.validate_context(Path('/'), 'raspberrypi-arm64', 'systemd-nspawn')

    def test_staged_root_alias_of_running_host_rejected(self):
        # A bind mount of / resolves to a distinct pathname, but the same inode.
        before = self.snapshot()
        with mock.patch.object(Path, 'stat', return_value=type('Stat', (), {'st_dev': 1, 'st_ino': 2})()):
            with self.assertRaisesRegex(branding.BrandingError, 'alias of the running host'):
                branding.validate_context(self.root, 'pc-amd64', None)
        self.assertEqual(self.snapshot(), before)

    def test_bad_asset_hash_does_not_change_image(self):
        asset = self.root / 'usr/share/offlinewerk/branding/offlinewerk-wallpaper.svg'
        asset.write_text(asset.read_text().replace('evergreen landscape', 'changed landscape'))
        before = self.snapshot()
        with self.assertRaises(branding.BrandingError):
            self.apply()
        self.assertEqual(self.snapshot(), before)

    def test_external_svg_reference_is_rejected(self):
        for svg in [b'<svg xmlns="http://www.w3.org/2000/svg"><script>doSomething()</script></svg>',
                    b'<svg xmlns="http://www.w3.org/2000/svg"><use href="https://example.invalid/icon.svg"/></svg>',
                    b'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(https://example.invalid/paint)"/></svg>']:
            with self.subTest(svg=svg), self.assertRaises(branding.BrandingError):
                branding.validate_svg(svg, 'fixture.svg')
        branding.read_assets(self.root)

    def test_staged_root_symlink_escape_is_rejected(self):
        outside = Path(self.temporary.name) / 'outside'
        outside.mkdir()
        (outside / 'os-release').write_text(BASE)
        shutil.rmtree(self.root / 'etc')
        (self.root / 'etc').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(branding.BrandingError, 'escapes'):
            self.apply()
        self.assertEqual((outside / 'os-release').read_text(), BASE)
        self.assertEqual(list(outside.iterdir()), [outside / 'os-release'])

    def test_unmanaged_greeter_is_preserved(self):
        path = self.root / branding.GREETER.lstrip('/')
        path.parent.mkdir(parents=True)
        path.write_text('[greeter]\nbackground=/custom/background.svg\n')
        before = self.snapshot()
        with self.assertRaisesRegex(branding.BrandingError, 'unmanaged greeter'):
            self.apply()
        self.assertEqual(self.snapshot(), before)

    def test_unmanaged_wallpaper_file_is_preserved(self):
        path = self.root / branding.ALTERNATIVE_LINK.lstrip('/')
        path.parent.mkdir(parents=True)
        path.write_text('an existing real wallpaper file')
        before = self.snapshot()
        with self.assertRaisesRegex(branding.BrandingError, 'unmanaged wallpaper'):
            self.apply()
        self.assertEqual(self.snapshot(), before)

    def test_alternatives_administration_symlink_is_rejected(self):
        outside = Path(self.temporary.name) / 'outside-alternative'
        outside.write_text('not image state')
        path = self.root / 'var/lib/dpkg/alternatives/desktop-background'
        path.parent.mkdir(parents=True)
        path.symlink_to(outside)
        with self.assertRaises(branding.BrandingError):
            self.apply()
        self.assertEqual(outside.read_text(), 'not image state')

    def test_invalid_version_rejected_without_writes(self):
        before = self.snapshot()
        with self.assertRaises(branding.BrandingError):
            branding.configure(self.root, 'pc-amd64', '1.0;touch /tmp/invalid', None, True)
        self.assertEqual(self.snapshot(), before)

    def test_alternative_failure_does_not_claim_success_or_change_os_identity(self):
        with mock.patch.object(branding.subprocess, 'run', side_effect=subprocess.CalledProcessError(2, ['update-alternatives'])):
            with self.assertRaises(subprocess.CalledProcessError):
                self.apply()
        self.assertFalse((self.root / branding.RECEIPT.lstrip('/')).exists())
        self.assertEqual((self.root / 'etc/os-release').read_text(), BASE)
        self.assertEqual(self.user_config.read_text(), '<channel><property name="last-image" value="/home/person/photo.jpg"/></channel>\n')


if __name__ == '__main__':
    unittest.main()
