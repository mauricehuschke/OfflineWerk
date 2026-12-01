#!/bin/bash
# Explicit root-only image build, intended for a disposable Debian 13 build VM.
set -euo pipefail
build_dir=${1:?Aufruf: sudo scripts/build-iso.sh /absoluter/pfad/zum/vorbereiteten-build}
build_dir=$(cd -- "$build_dir" && pwd)
[ "$(id -u)" -eq 0 ] || { echo 'ISO-Build benötigt root in einer Debian-13-Build-VM.' >&2; exit 1; }
[ "$(cat "$build_dir/.offlinewerk-build" 2>/dev/null)" = offlinewerk-live-build-v1 ] || { echo 'Nicht als OfflineWerk-Buildverzeichnis vorbereitet.' >&2; exit 1; }
[ "$(dpkg --print-architecture)" = amd64 ] || { echo 'Dieser Build ist für einen amd64-Buildhost vorgesehen.' >&2; exit 1; }
. /etc/os-release
[ "${ID:-}" = debian ] && [ "${VERSION_CODENAME:-}" = trixie ] || { echo 'Debian 13/trixie als Buildhost erforderlich.' >&2; exit 1; }
for tool in lb debootstrap xorriso mksquashfs chroot unshare; do
    command -v "$tool" >/dev/null || { echo "Buildwerkzeug fehlt: $tool" >&2; exit 1; }
done
python3 - "$build_dir" <<'PY'
import shutil, sys
if shutil.disk_usage(sys.argv[1]).free < 40 * 1024**3:
    raise SystemExit('Weniger als 40 GiB frei. Für Build einschließlich Quellarchiv zusätzlichen Platz bereitstellen.')
PY
cd -- "$build_dir"
if [ -d chroot ]; then
    echo 'Vorhandenes chroot erkannt. Für einen überprüfbaren Neubau ein frisches Buildverzeichnis verwenden.' >&2
    exit 1
fi
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1796083200}
dpkg-query -W -f='${binary:Package}\t${Version}\n' live-build debootstrap xorriso squashfs-tools > build-toolchain.tsv
sha256sum config/packages.chroot/*.deb > build-inputs.sha256
lb config 2>&1 | tee configure.log
lb build 2>&1 | tee build.log
shopt -s nullglob
images=(./*.iso)
[ "${#images[@]}" -eq 1 ] || { echo 'Build lieferte nicht genau ein tatsächliches Installations-ISO.' >&2; exit 1; }
test -s chroot/var/lib/offlinewerk/comaps-installed.json || { echo 'CoMaps ist nicht nachweisbar im Image enthalten.' >&2; exit 1; }
artifacts=()
for artifact in ./*.iso ./*.tar ./*.tar.gz ./*.tar.xz; do
    [ -f "$artifact" ] && artifacts+=("$artifact")
done
[ "${#artifacts[@]}" -gt 0 ] || { echo 'Build lieferte keine erwarteten Image-Artefakte.' >&2; exit 1; }
sha256sum -- "${artifacts[@]}" > SHA256SUMS
printf 'Build beendet. ISO, Quellarchiv und SHA256SUMS liegen in %s\n' "$build_dir"
printf 'Installation, Offline-Betrieb und Zielhardware müssen am erzeugten Abbild geprüft werden.\n'
