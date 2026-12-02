#!/bin/bash
# Prepare a fresh build directory. No root and no network are required.
set -euo pipefail
repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
build_dir=${1:-"$repo_dir/build/live"}
update_trust=${2:-}
if [ -n "$update_trust" ]; then
    # Validate before building packages; no private key can enter the image.
    python3 - "$repo_dir" "$update_trust" <<'PY'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location('image_trust', pathlib.Path(sys.argv[1])/'scripts/apply-update-trust.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.load_policy(sys.argv[2])
PY
fi
mkdir -p -- "$build_dir"
build_dir=$(cd -- "$build_dir" && pwd)
if [ -n "$(ls -A -- "$build_dir")" ]; then
    echo "Buildverzeichnis ist nicht leer: $build_dir. Bitte ein neues Verzeichnis wählen; es wird nichts gelöscht." >&2
    exit 1
fi
cp -a -- "$repo_dir/live/." "$build_dir/"
mkdir -p -- "$build_dir/config/packages.chroot"
"$repo_dir/scripts/build-deb.sh" "$build_dir/component-packages" >/dev/null
cp -- "$build_dir"/component-packages/*.deb "$build_dir/config/packages.chroot/"
mkdir -p -- "$build_dir/config/includes.binary/sources" "$build_dir/config/includes.chroot/usr/share/offlinewerk/build"
cp -- "$build_dir/component-packages/offlinewerk-components-source.tar.xz" "$build_dir/config/includes.binary/sources/"
cp -- "$build_dir/component-packages/packages.json" "$build_dir/config/includes.chroot/usr/share/offlinewerk/build/component-packages.json"
cp -- "$build_dir/component-packages/source-inputs.json" "$build_dir/config/includes.chroot/usr/share/offlinewerk/build/component-source-inputs.json"
if [ -n "$update_trust" ]; then
    mkdir -p -- "$build_dir/config/includes.chroot/usr/share/offlinewerk/build-inputs"
    python3 - "$repo_dir" "$update_trust" "$build_dir" <<'PY'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location('image_trust', pathlib.Path(sys.argv[1])/'scripts/apply-update-trust.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
destination = pathlib.Path(sys.argv[3])/'config/includes.chroot/usr/share/offlinewerk/build-inputs/components-trust.json'
destination.write_bytes(module.canonical(module.load_policy(sys.argv[2])))
destination.chmod(0o644)
PY
fi
python3 - "$repo_dir" "$build_dir" <<'PY'
from pathlib import Path
import os, tarfile, sys
repo, target = map(Path, sys.argv[1:])
dest = target/'config/includes.binary/sources'
dest.mkdir(parents=True, exist_ok=True)
epoch = int(os.environ.get('SOURCE_DATE_EPOCH', '1796083200'))
with tarfile.open(dest/'offlinewerk-source.tar.xz', 'w:xz') as archive:
    for name in ['README.md', 'README.de.md', 'AGENTS.md', 'AGENTS.de.md', 'LICENSE', 'pyproject.toml', 'src', 'catalogs', 'profiles', 'docs', 'scripts', 'packaging', 'live', 'tests', 'docker', 'docker-compose.build.yml', '.dockerignore', '.gitattributes', '.gitignore']:
        source = repo/name
        files = sorted(source.rglob('*')) if source.is_dir() else [source]
        for path in files:
            if not path.is_file() or path.is_symlink() or '__pycache__' in path.parts or path.suffix in {'.pyc', '.pyo'}:
                continue
            info = archive.gettarinfo(str(path), arcname='offlinewerk/'+str(path.relative_to(repo)))
            info.uid = info.gid = 0
            info.uname = info.gname = 'root'
            info.mtime = epoch
            with path.open('rb') as stream:
                archive.addfile(info, stream)
PY
printf 'offlinewerk-live-build-v1\n' > "$build_dir/.offlinewerk-build"
printf '%s\n' "$build_dir"
