#!/bin/bash
# Build a Debian package without root, network, or installing anything.
set -euo pipefail
repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
output_dir=${1:-"$repo_dir/dist"}
mkdir -p -- "$output_dir"
output_dir=$(cd -- "$output_dir" && pwd)
command -v dpkg-deb >/dev/null || { echo 'dpkg-deb fehlt.' >&2; exit 1; }
stage_dir=$(mktemp -d "${TMPDIR:-/tmp}/offlinewerk-deb.XXXXXXXX")
trap 'rm -rf -- "$stage_dir"' EXIT
python3 - "$repo_dir" "$stage_dir" <<'PY'
from pathlib import Path
import ast, gzip, hashlib, os, re, shutil, sys

repo, stage = map(Path, sys.argv[1:])
version = None
for node in ast.parse((repo/'src/offlinewerk/__init__.py').read_text()).body:
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '__version__' for t in node.targets):
        version = ast.literal_eval(node.value)
if not isinstance(version, str) or not re.fullmatch(r'[0-9][0-9A-Za-z.+~:-]*', version):
    raise SystemExit('Ungültige Paketversion')
metadata = stage/'DEBIAN'
metadata.mkdir()
package = stage/'usr/lib/python3/dist-packages/offlinewerk'
shutil.copytree(repo/'src/offlinewerk', package, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'))
mapping = {
    'packaging/bin': 'usr/bin',
    'packaging/systemd/user': 'usr/lib/systemd/user',
    'packaging/icons': 'usr/share/icons/hicolor/scalable/apps',
    'packaging/branding': 'usr/share/offlinewerk/branding',
    'packaging/autostart': 'etc/xdg/autostart',
    'packaging/helpers': 'usr/lib/offlinewerk',
    'packaging/polkit': 'usr/share/polkit-1/actions',
}
for source, target in mapping.items():
    shutil.copytree(repo/source, stage/target, dirs_exist_ok=True)
backgrounds = stage/'usr/share/backgrounds/offlinewerk'
backgrounds.mkdir(parents=True)
shutil.copy2(repo/'packaging/branding/offlinewerk-wallpaper.svg', backgrounds/'offlinewerk-wallpaper.svg')
applications = stage/'usr/share/applications'
applications.mkdir(parents=True)
for desktop in sorted((repo/'packaging/desktop').glob('*.desktop')):
    if desktop.name != 'offlinewerk-autostart.desktop':
        shutil.copy2(desktop, applications/desktop.name)
autostart = stage/'etc/xdg/autostart'
autostart.mkdir(parents=True, exist_ok=True)
shutil.copy2(repo/'packaging/desktop/offlinewerk-autostart.desktop', autostart/'offlinewerk.desktop')
catalogs = stage/'usr/share/offlinewerk/catalogs'
if (repo/'catalogs').exists():
    shutil.copytree(repo/'catalogs', catalogs)
shutil.copytree(repo/'profiles', stage/'usr/share/offlinewerk/profiles')
installers = stage/'usr/share/offlinewerk/scripts'
installers.mkdir(parents=True)
for source in ['install-comaps.sh', 'install-comaps.py', 'apply-image-branding.py', 'component-release.py', 'instruction-review.py']:
    shutil.copy2(repo/'scripts'/source, installers/source)
docs = stage/'usr/share/doc/offlinewerk'
docs.mkdir(parents=True)
# Preserve both languages and relative documentation/evidence links offline.
for source in ['README.md', 'README.de.md', 'LICENSE', 'catalogs/README.md', 'catalogs/README.de.md']:
    target = docs/source
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(repo/source, target)
shutil.copytree(repo/'docs', docs/'docs')
shutil.copytree(repo/'src', docs/'src', ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'))
# Maintainer references must also resolve inside the installed offline guides.
shutil.copytree(repo/'profiles', docs/'profiles')
shutil.copytree(repo/'packaging', docs/'packaging')
(docs/'scripts').mkdir()
shutil.copy2(repo/'scripts/apply-image-branding.py', docs/'scripts/apply-image-branding.py')
shutil.copy2(repo/'scripts/component-release.py', docs/'scripts/component-release.py')
shutil.copy2(repo/'scripts/instruction-review.py', docs/'scripts/instruction-review.py')
trust = stage/'etc/offlinewerk/components-trust.json'
trust.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(repo/'profiles/components-trust.json', trust)
shutil.copy2(repo/'profiles/instruction-trust.json', trust.parent/'instruction-trust.json')
(metadata/'conffiles').write_text('/etc/offlinewerk/components-trust.json\n/etc/offlinewerk/instruction-trust.json\n')
if (repo/'LICENSE').is_file():
    shutil.copy2(repo/'LICENSE', docs/'copyright')
for name in ['postinst', 'prerm', 'postrm']:
    shutil.copy2(repo/'packaging/debian'/name, metadata/name)
    (metadata/name).chmod(0o755)
control = (repo/'packaging/debian/control.in').read_text().replace('@VERSION@', version)
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file())
control += f'Installed-Size: {(size + 1023) // 1024}\n'
(metadata/'control').write_text(control)
checksums = []
epoch = int(os.environ.get('SOURCE_DATE_EPOCH', '1796083200'))
for item in sorted(stage.rglob('*')):
    if item.is_symlink():
        raise SystemExit(f'Symlink im Paket nicht erwartet: {item}')
    if item.is_dir():
        item.chmod(0o755)
    else:
        executable = item.parent in (stage/'usr/bin', stage/'usr/lib/offlinewerk') or item.parent == metadata and item.name in {'postinst', 'prerm', 'postrm'}
        item.chmod(0o755 if executable else 0o644)
        if metadata not in item.parents:
            checksums.append(f'{hashlib.md5(item.read_bytes(), usedforsecurity=False).hexdigest()}  {item.relative_to(stage)}')
    os.utime(item, (epoch, epoch))
(metadata/'md5sums').write_text('\n'.join(checksums)+'\n')
os.utime(metadata/'md5sums', (epoch, epoch))
(stage/'.version').write_text(version)
PY
package_version=$(cat -- "$stage_dir/.version")
rm -- "$stage_dir/.version"
package_path="$output_dir/offlinewerk_${package_version}_all.deb"
SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1796083200} dpkg-deb --root-owner-group -Zxz --build "$stage_dir" "$package_path" >&2
printf '%s\n' "$package_path"
