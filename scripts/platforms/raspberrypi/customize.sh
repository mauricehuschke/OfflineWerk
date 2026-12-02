#!/bin/bash
# Runs exclusively inside the verified image, under systemd-nspawn.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
export LC_ALL=C
[ "${container:-}" = systemd-nspawn ] || { echo 'Nur im Image-Buildcontainer ausführen.' >&2; exit 1; }
[ "$(dpkg --print-architecture)" = arm64 ] || exit 1
. /etc/os-release
[ "${VERSION_CODENAME:-}" = trixie ] || exit 1
case "${ID:-}" in debian|raspbian) ;; *) exit 1 ;; esac

# Block all service starts during image construction. No host D-Bus is mounted.
install -d -m 755 /usr/sbin
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d
chmod 755 /usr/sbin/policy-rc.d
# The build host may have another arm64 kernel/board. Dependency-only initramfs
# generation would otherwise capture the build host's storage drivers.
sed -i 's/^MODULES=.*/MODULES=most/' /etc/initramfs-tools/initramfs.conf

python3 /opt/offlinewerk-build/collect-apt-sources.py --help >/dev/null
python3 - <<'PY'
import importlib.util
spec = importlib.util.spec_from_file_location('apt_sources', '/opt/offlinewerk-build/collect-apt-sources.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.enable_sources()
PY
apt-get -o APT::Get::AllowUnauthenticated=false -o Acquire::AllowInsecureRepositories=false -o Acquire::Check-Valid-Until=true update
# The vendor recommends full-upgrade within this fixed major release. This is
# an image build step, never an unattended update of a user's installation.
apt-get --yes -o APT::Get::AllowUnauthenticated=false full-upgrade
mapfile -t packages < <(sed '/^[[:space:]]*#/d; /^[[:space:]]*$/d' /opt/offlinewerk-build/packages)
apt-get --yes -o APT::Get::AllowUnauthenticated=false install "${packages[@]}" /opt/offlinewerk-build/debs/*.deb

python3 /usr/share/offlinewerk/scripts/apply-image-branding.py \
    --target raspberrypi-arm64 --version "$(dpkg-query -W -f='${Version}' offlinewerk)" \
    --image-context systemd-nspawn --apply
cp /usr/share/offlinewerk/build/branding.json /opt/offlinewerk-evidence/branding.json
python3 /usr/share/offlinewerk/scripts/apply-memory-policy.py \
    --target raspberrypi-arm64 --image-context systemd-nspawn --apply
cp /usr/share/offlinewerk/build/memory-policy.json /opt/offlinewerk-evidence/memory-policy.json
if [ -f /opt/offlinewerk-build/components-trust.json ]; then
    python3 /usr/share/offlinewerk/scripts/apply-update-trust.py \
        --target raspberrypi-arm64 --image-context systemd-nspawn --apply \
        --policy /opt/offlinewerk-build/components-trust.json
else
    python3 /usr/share/offlinewerk/scripts/apply-update-trust.py \
        --target raspberrypi-arm64 --image-context systemd-nspawn --apply
fi
cp /usr/share/offlinewerk/build/update-trust.json /opt/offlinewerk-evidence/update-trust.json
cp /opt/offlinewerk-build/component-packages.json /usr/share/offlinewerk/build/component-packages.json
cp /opt/offlinewerk-build/component-source-inputs.json /usr/share/offlinewerk/build/component-source-inputs.json

install -d -m 755 /usr/lib/offlinewerk /etc/lightdm/lightdm.conf.d /etc/systemd/system/lightdm.service.d
install -m 755 /opt/offlinewerk-build/firstboot.py /usr/lib/offlinewerk/raspberrypi-firstboot
install -m 644 /opt/offlinewerk-build/offlinewerk-firstboot.service /etc/systemd/system/offlinewerk-firstboot.service
cat > /etc/systemd/system/lightdm.service.d/10-offlinewerk-firstboot.conf <<'EOF'
[Unit]
Requires=offlinewerk-firstboot.service
After=offlinewerk-firstboot.service
ConditionPathExists=/var/lib/offlinewerk/firstboot-complete
EOF
cat > /etc/lightdm/lightdm.conf.d/90-offlinewerk.conf <<'EOF'
[Seat:*]
user-session=xfce
greeter-session=lightdm-gtk-greeter
autologin-user=
allow-guest=false
EOF

# The image has its own local first-user flow. Do not mix it with vendor
# cloud-init / Imager credentials, the rename-user wizard, or automatic login.
mkdir -p /etc/cloud
touch /etc/cloud/cloud-init.disabled
systemctl --root=/ mask cloud-init-local.service cloud-init.service cloud-config.service cloud-final.service userconfig.service
systemctl --root=/ mask ssh.service ssh.socket sshswitch.service
rm -f /etc/xdg/autostart/piwiz.desktop /etc/sudoers.d/010_pi-nopasswd /etc/sudoers.d/010_wiz-nopasswd
rm -f /etc/systemd/system/getty@tty1.service.d/autologin.conf
python3 - <<'PY'
from pathlib import Path
import re
for path in Path('/etc/lightdm').rglob('*.conf'):
    text = path.read_text()
    path.write_text(re.sub(r'^\s*autologin-user\s*=.*$', 'autologin-user=', text, flags=re.MULTILINE))
PY
python3 - <<'PY'
import pwd, subprocess
for account in pwd.getpwall():
    if account.pw_name in {'pi', 'rpi-first-boot-wizard'}:
        subprocess.run(['/usr/sbin/userdel', '--remove', account.pw_name], check=True)
    elif 1000 <= account.pw_uid < 60000:
        raise SystemExit('Unerwartetes Benutzerkonto im Basisabbild: ' + account.pw_name)
PY
usermod --lock root
systemctl --root=/ enable offlinewerk-firstboot.service lightdm.service NetworkManager.service
systemctl --root=/ set-default graphical.target
install -m 644 /opt/offlinewerk-build/20auto-upgrades /etc/apt/apt.conf.d/20auto-upgrades
install -m 644 /opt/offlinewerk-build/52offlinewerk-unattended /etc/apt/apt.conf.d/52offlinewerk-unattended
install -m 644 /opt/offlinewerk-build/90offlinewerk /etc/apt/preferences.d/90offlinewerk
printf 'de_DE.UTF-8 UTF-8\nen_GB.UTF-8 UTF-8\n' > /etc/locale.gen
locale-gen
update-locale LANG=de_DE.UTF-8
printf 'XKBMODEL="pc105"\nXKBLAYOUT="de"\nXKBVARIANT=""\nXKBOPTIONS=""\nBACKSPACE="guess"\n' > /etc/default/keyboard
dpkg-reconfigure --frontend=noninteractive keyboard-configuration console-setup
ln -sfn /usr/share/zoneinfo/Europe/Berlin /etc/localtime
printf 'Europe/Berlin\n' > /etc/timezone
printf 'offlinewerk\n' > /etc/hostname
sed -i 's/^127\.0\.1\.1.*/127.0.1.1\tofflinewerk/' /etc/hosts

# Every application and runtime is embedded now; the installed image does not
# need a first-login network download to start CoMaps.
apt-get clean
install -d -m 1777 /run/lock
python3 /usr/share/offlinewerk/scripts/install-comaps.py --profile /usr/share/offlinewerk/profiles/comaps-arm64.json --apply
cp /var/lib/offlinewerk/comaps-installed.json /opt/offlinewerk-evidence/runtime-receipt.json
/usr/bin/offlinewerk --help >/dev/null
python3 /usr/share/offlinewerk/scripts/component-inventory.py --output /opt/offlinewerk-evidence/components.json
cp /opt/offlinewerk-evidence/components.json /usr/share/offlinewerk/build/components.json
python3 /opt/offlinewerk-build/collect-apt-sources.py --output /opt/offlinewerk-evidence/apt-sources

update-initramfs -u -k all
apt-get clean
rm -f /etc/apt/sources.list.d/offlinewerk-build-sources.list /etc/apt/sources.list.d/offlinewerk-build-sources.sources
rm -f /usr/sbin/policy-rc.d
