#!/usr/bin/env python3
"""Apply OfflineWerk's identity only to an explicit, verified build image."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PRODUCT = 'OfflineWerk OS'
ASSET_DIR = '/usr/share/offlinewerk/branding'
WALLPAPER = '/usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg'
RECEIPT = '/usr/share/offlinewerk/build/branding.json'
BASE_COPY = '/usr/share/offlinewerk/build/base-os-release'
GREETER = '/etc/lightdm/lightdm-gtk-greeter.conf.d/90-offlinewerk.conf'
ALTERNATIVE_LINK = '/usr/share/images/desktop-base/desktop-background'
ALTERNATIVE_NAME = 'desktop-background'
TARGET_CONTEXT = {'pc-amd64': 'live-build', 'raspberrypi-arm64': 'systemd-nspawn'}
MANAGED_HEADER = '# Managed by OfflineWerk image construction.\n'


class BrandingError(ValueError):
    pass


def checked_path(root: Path, absolute: str, *, leaf_symlink: bool = False) -> Path:
    """Keep staged-image writes out of the host, including through symlinks."""
    relative = Path(absolute.lstrip('/'))
    if '..' in relative.parts or not absolute.startswith('/'):
        raise BrandingError('Expected an absolute image path without parent traversal')
    path = root / relative
    # A leaf /etc/os-release link may be read, then replaced atomically. Parent
    # links escaping a staged root must never be followed for reads or writes.
    if not path.parent.resolve().is_relative_to(root):
        raise BrandingError(f'Image path escapes its root: {absolute}')
    if path.is_symlink():
        if not leaf_symlink or not path.resolve().is_relative_to(root):
            raise BrandingError(f'Unexpected image symlink: {absolute}')
    return path


def parse_os_release(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if '=' not in line:
            raise BrandingError('Malformed base os-release assignment')
        key, value = line.split('=', 1)
        if not re.fullmatch(r'[A-Z][A-Z0-9_]*', key) or key in values:
            raise BrandingError('Invalid or duplicate base os-release key')
        try:
            words = shlex.split(value, comments=False, posix=True)
        except ValueError as exc:
            raise BrandingError('Malformed base os-release value') from exc
        if len(words) != 1 or any(ord(char) < 32 for char in words[0]):
            raise BrandingError('Unsupported base os-release value')
        values[key] = words[0]
    return values


def quoted(value: str) -> str:
    return '"' + ''.join('\\' + char if char in '\\"$`' else char for char in value) + '"'


def validate_base(values: dict[str, str], target: str) -> None:
    accepted = {'debian'} if target == 'pc-amd64' else {'debian', 'raspbian'}
    if values.get('ID') not in accepted:
        raise BrandingError('Image base does not match the selected target')
    if values.get('VERSION_ID') != '13' or values.get('VERSION_CODENAME') != 'trixie':
        raise BrandingError('Only the configured Debian-family 13/trixie build recipes are accepted')


def validate_context(root: Path, target: str, context: str | None) -> None:
    if context is not None and context != TARGET_CONTEXT[target]:
        raise BrandingError('The build context does not match the selected target')
    if root != Path('/'):
        try:
            staged, current = root.stat(), Path('/').stat()
        except OSError as exc:
            raise BrandingError('Cannot prove the staged-image boundary') from exc
        if (staged.st_dev, staged.st_ino) == (current.st_dev, current.st_ino):
            raise BrandingError('Refusing to brand a staged-root alias of the running host')
        return
    if context != TARGET_CONTEXT[target] or os.geteuid() != 0:
        raise BrandingError('Host-root application requires the target-specific verified image context')
    if context == 'live-build':
        try:
            current, init = root.stat(), Path('/proc/1/root').stat()
        except OSError as exc:
            raise BrandingError('Cannot prove the live-build chroot boundary') from exc
        if (current.st_dev, current.st_ino) == (init.st_dev, init.st_ino):
            raise BrandingError('Refusing to brand the running host instead of a live-build chroot')
    else:
        try:
            container_marker = Path('/run/systemd/container').read_text().strip()
        except OSError as exc:
            raise BrandingError('Cannot prove the systemd-nspawn image boundary') from exc
        if os.environ.get('container') != 'systemd-nspawn' or container_marker != 'systemd-nspawn':
            raise BrandingError('Refusing to brand a host outside the systemd-nspawn image')


def validate_svg(data: bytes, name: str) -> None:
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise BrandingError(f'External/document entities are forbidden in {name}')
    try:
        element = ET.fromstring(data)
    except ET.ParseError as exc:
        raise BrandingError(f'Malformed SVG asset: {name}') from exc
    if element.tag != '{http://www.w3.org/2000/svg}svg':
        raise BrandingError(f'Expected an SVG document: {name}')
    for node in element.iter():
        if node.tag.rsplit('}', 1)[-1] in {'script', 'foreignObject', 'image'}:
            raise BrandingError(f'Active or embedded image content is forbidden in {name}')
        for attribute, value in node.attrib.items():
            local = attribute.rsplit('}', 1)[-1]
            if local.lower().startswith('on') or (local == 'href' and not value.startswith('#')):
                raise BrandingError(f'External/active SVG reference in {name}')
    text = data.decode('utf-8')
    if '@import' in text or '@font-face' in text or re.search(r'url\(\s*[\"\']?(?!#)[^)]', text):
        raise BrandingError(f'External SVG resource in {name}')


def read_assets(root: Path) -> tuple[dict, dict[str, bytes], str]:
    manifest_path = checked_path(root, ASSET_DIR + '/manifest.json')
    raw_manifest = manifest_path.read_bytes()
    manifest = json.loads(raw_manifest)
    if manifest.get('schema_version') != 1 or manifest.get('product') != PRODUCT:
        raise BrandingError('Unexpected brand asset manifest')
    expected = {'offlinewerk-wallpaper.svg': 'desktop-background',
                'offlinewerk-wordmark.svg': 'wordmark', 'offlinewerk-mark.svg': 'mark',
                'LICENSE': 'license'}
    assets: dict[str, bytes] = {}
    for entry in manifest.get('assets', []):
        name = entry.get('path')
        if name not in expected or name in assets or entry.get('role') != expected[name]:
            raise BrandingError('Unexpected or duplicate brand asset')
        data = checked_path(root, ASSET_DIR + '/' + name).read_bytes()
        if len(data) > 256 * 1024 or len(data) != entry.get('size'):
            raise BrandingError(f'Incorrect brand asset size: {name}')
        if hashlib.sha256(data).hexdigest() != entry.get('sha256'):
            raise BrandingError(f'Incorrect brand asset hash: {name}')
        if name.endswith('.svg'):
            validate_svg(data, name)
        assets[name] = data
    if assets.keys() != expected.keys():
        raise BrandingError('Brand asset manifest is incomplete')
    return manifest, assets, hashlib.sha256(raw_manifest).hexdigest()


def atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), 0o644)
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)


def configure(root: Path, target: str, version: str, context: str | None, apply: bool) -> dict:
    if not re.fullmatch(r'[0-9][0-9A-Za-z.+~:-]{0,79}', version):
        raise BrandingError('Invalid OfflineWerk version')
    if not root.is_absolute() or not root.is_dir():
        raise BrandingError('The image root must be an existing absolute directory')
    root = root.resolve()
    if apply:
        validate_context(root, target, context)
    elif context is not None and context != TARGET_CONTEXT[target]:
        raise BrandingError('The build context does not match the selected target')
    os_release = checked_path(root, '/etc/os-release', leaf_symlink=True)
    current_text = os_release.read_text()
    current = parse_os_release(current_text)
    base_copy = checked_path(root, BASE_COPY)
    base_text = base_copy.read_text() if base_copy.exists() else current_text
    base = parse_os_release(base_text)
    validate_base(base, target)
    protected = {key: value for key, value in base.items()
                 if key in {'ID', 'ID_LIKE'} or key.startswith('VERSION')}
    if any(current.get(key) != value for key, value in protected.items()):
        raise BrandingError('Base OS identity changed since branding was recorded')
    manifest, assets, manifest_hash = read_assets(root)
    changes = {
        'NAME': PRODUCT,
        'PRETTY_NAME': f'{PRODUCT} {version} development preview ({base.get("PRETTY_NAME", base["ID"])})',
        'VARIANT': PRODUCT,
        'VARIANT_ID': 'offlinewerk',
        'IMAGE_ID': 'offlinewerk',
        'IMAGE_VERSION': version,
        'LOGO': 'offlinewerk',
    }
    # Keep upstream assignments verbatim, including ID/ID_LIKE and VERSION*.
    rendered = [MANAGED_HEADER.rstrip()]
    for line in base_text.splitlines():
        key = line.split('=', 1)[0].strip()
        if key not in changes:
            rendered.append(line)
    rendered.extend(key + '=' + quoted(value) for key, value in changes.items())
    rendered_os = '\n'.join(rendered).rstrip() + '\n'
    greeter = (MANAGED_HEADER + '[greeter]\nbackground=' + WALLPAPER
               + '\ndefault-user-image=/usr/share/offlinewerk/branding/offlinewerk-mark.svg\n')
    destinations = [WALLPAPER, RECEIPT, GREETER, BASE_COPY, '/etc/alternatives',
                    '/var/lib/dpkg/alternatives', '/var/lib/dpkg/alternatives/desktop-background',
                    '/var/lib/dpkg/alternatives/desktop-background.dpkg-tmp',
                    '/var/log/offlinewerk-alternatives.log',
                    '/usr/share/images/desktop-base']
    for destination in destinations:
        checked_path(root, destination)
    alternative_link = root / ALTERNATIVE_LINK.lstrip('/')
    if alternative_link.is_symlink():
        link_target = alternative_link.readlink()
        resolved_target = os.path.normpath(str(Path(ALTERNATIVE_LINK).parent / link_target))
        if resolved_target != '/etc/alternatives/desktop-background':
            raise BrandingError('Refusing to overwrite an unmanaged wallpaper link')
    elif alternative_link.exists():
        raise BrandingError('Refusing to overwrite an unmanaged wallpaper file')
    greeter_path = checked_path(root, GREETER)
    if greeter_path.exists() and not greeter_path.read_text().startswith(MANAGED_HEADER):
        raise BrandingError('Refusing to overwrite an unmanaged greeter configuration')
    receipt = {'schema_version': 1, 'product': PRODUCT, 'target': target, 'version': version,
               'scope': 'image-configuration-only', 'base_os_release': base,
               'base_os_release_sha256': hashlib.sha256(base_text.encode()).hexdigest(),
               'brand_revision': manifest['revision'], 'manifest_sha256': manifest_hash,
               'asset_sha256': {entry['path']: entry['sha256'] for entry in manifest['assets']},
               'wallpaper': WALLPAPER, 'wallpaper_selection': 'desktop-background alternative',
               'user_wallpaper_preferences': 'unchanged', 'receipt': RECEIPT}
    if not apply:
        return {'applied': False, 'root': str(root), **receipt}
    alternatives = Path('/usr/bin/update-alternatives')
    if not alternatives.is_file():
        raise BrandingError('update-alternatives is required in the build environment')
    for directory in ['/etc/alternatives', '/var/lib/dpkg/alternatives', '/var/log',
                      '/usr/share/images/desktop-base']:
        checked_path(root, directory).mkdir(parents=True, exist_ok=True)
    if not base_copy.exists():
        atomic_write(base_copy, base_text.encode())
    atomic_write(checked_path(root, WALLPAPER), assets['offlinewerk-wallpaper.svg'])
    command = [str(alternatives), '--root', str(root), '--log',
               '/var/log/offlinewerk-alternatives.log']
    environment = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C'}
    for arguments in [
        ['--install', ALTERNATIVE_LINK, ALTERNATIVE_NAME, WALLPAPER, '90'],
        ['--set', ALTERNATIVE_NAME, WALLPAPER],
    ]:
        subprocess.run(command + arguments, check=True, capture_output=True, text=True,
                       timeout=30, env=environment)
    selection = root / 'etc/alternatives/desktop-background'
    if (not alternative_link.is_symlink()
            or not selection.is_symlink() or selection.readlink() != Path(WALLPAPER)):
        raise BrandingError('The wallpaper alternative did not activate correctly')
    atomic_write(os_release, rendered_os.encode())
    atomic_write(greeter_path, greeter.encode())
    atomic_write(checked_path(root, RECEIPT), (json.dumps(receipt, indent=2, sort_keys=True) + '\n').encode())
    return {'applied': True, 'root': str(root), **receipt}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('/'), help='Explicit staged image root; / requires a verified image context.')
    parser.add_argument('--target', required=True, choices=TARGET_CONTEXT)
    parser.add_argument('--version', required=True)
    parser.add_argument('--image-context', choices=set(TARGET_CONTEXT.values()))
    parser.add_argument('--apply', action='store_true', help='Apply to the verified image; without this option only show a read-only plan.')
    args = parser.parse_args(argv)
    try:
        result = configure(args.root, args.target, args.version, args.image_context, args.apply)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (BrandingError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'Image branding failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
