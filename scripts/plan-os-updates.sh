#!/bin/sh
# Read-only package simulation. This does not refresh lists or install anything.
set -eu
. /etc/os-release
if [ "${ID:-}" != debian ] || [ "${VERSION_CODENAME:-}" != trixie ]; then
    echo 'Dieses Profil unterstützt ausschließlich Debian 13/trixie.' >&2
    exit 1
fi
printf '%s\n' 'Simulation anhand der aktuell vorhandenen Paketlisten.'
printf '%s\n' 'Online vorher bewusst sudo apt-get update ausführen. Keine Änderungen werden hier installiert.'
apt-get --simulate --with-new-pkgs upgrade
printf '%s\n' 'Vor Anwendung: Paketquellen prüfen, Wiederherstellbarkeit und Stromversorgung sicherstellen.'
printf '%s\n' 'Geplante Anwendung erfolgt gesondert: sudo apt-get --with-new-pkgs upgrade'
printf '%s\n' 'Danach neu starten und OfflineWerk sowie Offline-Inhalte prüfen. Kein automatischer Neustart.'
