#!/bin/bash
# Fetch corresponding package sources after the binary ISO is already closed.
# The temporary source directory therefore never enlarges the installed system.
set -euo pipefail
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
build_dir=${1:?Vorbereitetes live-build-Verzeichnis angeben}
output=${2:?Absoluten Pfad zum Quellarchiv angeben}
build_dir=$(realpath -- "$build_dir")
[[ "$output" = /* && ! -e "$output" ]] || { echo 'Neuen absoluten Ausgabepfad wählen.' >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || { echo 'Nur im root-Build verwenden.' >&2; exit 1; }
[ "$(cat "$build_dir/.offlinewerk-build" 2>/dev/null)" = offlinewerk-live-build-v1 ] || exit 1
[ -f "$build_dir/chroot/var/lib/dpkg/status" ] || exit 1
if [ "${OFFLINEWERK_SOURCE_NAMESPACE:-}" != 1 ]; then
    exec unshare --mount --propagation private env OFFLINEWERK_SOURCE_NAMESPACE=1 "$0" "$build_dir" "$output"
fi
root_dir="$build_dir/chroot"
mount --bind /dev "$root_dir/dev"
cleanup() { umount -- "$root_dir/dev" || true; }
trap cleanup EXIT
install -m 0644 "$script_dir/collect-apt-sources.py" "$root_dir/tmp/offlinewerk-collect-sources.py"
# Resolve names for this build-only collection. The ISO has already been made.
if [ -L "$root_dir/etc/resolv.conf" ]; then rm -- "$root_dir/etc/resolv.conf"; fi
cp -- /etc/resolv.conf "$root_dir/etc/resolv.conf"
chroot "$root_dir" /usr/bin/python3 /tmp/offlinewerk-collect-sources.py \
    --output /var/tmp/offlinewerk-apt-sources --enable-sources
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@${SOURCE_DATE_EPOCH:-1796083200}" \
    -cJf "$output" -C "$root_dir/var/tmp" offlinewerk-apt-sources
test -s "$output"
