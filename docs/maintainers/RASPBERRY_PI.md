# Build an OfflineWerk Raspberry Pi image

English | [Deutsch](RASPBERRY_PI.de.md)

The `raspberrypi-arm64` target produces a complete, compressed disk image for
**Raspberry Pi 4 Model B and Raspberry Pi 5**. It contains Xfce, OfflineWerk,
Kiwix, the file and cloud tools, QMapShack, and the CoMaps app specified in the
arm64 profile, including its Flatpak runtimes. Programs reside on the system
medium; the registered external ext4 HDD remains the storage for knowledge
archives, world maps, and personal files.

**Validation status:** The build recipe, input checks, first-user setup, and
package and source records are implemented and have been tested locally without
privileged image operations. **No Pi image was built or booted** in this
development environment. The two models form a specific target matrix, not a
completed hardware approval. A successful build produces a real `.img.xz` disk
image and records the outstanding boot and hardware validation in
`image-result.json`.

## Board base and pinned inputs

The board profile is in `profiles/raspberrypi-arm64.json`. It uses the official
**Raspberry Pi OS Lite 64-bit release of November 30, 2026**, based on Debian
13/Trixie. The full archive URL and its SHA256 are pinned:

```text
https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-11-30/2026-11-30-raspios-trixie-arm64-lite.img.xz
a1237f5d966949f753d3aa645f3470beeabe7a392e647e6479b50aae33ed809d
```

The hash was checked against the official HTTPS download page and its small
`.sha256` file. No additional, separately verified vendor signature for the base
image is claimed. The builder checks the hash again **before** extraction,
partition expansion, or package installation. An incorrect download is rejected.

The official `.info` file identifies pi-gen revision
`af8df1c0e183ad3cdf015efa2be0c874f5b07edf`. The base contains the board kernels for
`rpi-v8` and `rpi-2712`, as well as `raspi-firmware`. The builder retains the
vendor boot partition, its configuration, device files, APT keys, and first-boot
mechanisms. A full upgrade within the specified Trixie sources runs during image
construction; the resulting package versions are then inventoried.

Partition expansion on the device's actual first boot is triggered by the
retained `resize` argument in `cmdline.txt` and the vendor initramfs hook
`local-premount/resize_early`. `local-bottom/set_partuuid` then assigns the new
disk identifier and removes the argument. Within `sysinit.target`,
`rpi-resize.service` requests `systemd-growfs-root.service` and runs after that
service and `systemd-remount-fs.service` have completed. This works independently
of cloud-init, which is disabled here. The builder checks the hooks and their
enabling link; the retained MBR identifier and vendor boot code must remain
unchanged when the image file is expanded beforehand.

This board base is an explicit addition to Debian. The current Debian Raspberry
Pi documentation supports Pi 5 only with Forky/Sid. A Pi 5 target based solely on
an unmodified Debian 13 board base would therefore not meet its requirements.
No Testing or Sid sources are added to this image. Raspberry Pi's own packages
may have version strings containing `rpt` or `bpo`; this does not mean that a
Debian Backports repository has been added.

CoMaps is also a documented exception to the Debian package sources. The
`profiles/comaps-arm64.json` profile for the Debian `arm64` target pins the
Flathub `aarch64` architecture, the app commit, and every required runtime
commit. The shared installer checks official provenance, signatures, installed
commits, and map compatibility. There is no image-build option to silently omit
these runtimes.

## Build host and storage

A **native arm64 host** running Debian 13 or Raspberry Pi OS Trixie is required,
with root privileges and a kernel supporting loop devices and mount namespaces.
A Pi 5 with sufficient RAM and an SSD can serve this purpose; a suitable arm64
build server is more convenient. An amd64 host using QEMU/binfmt emulation is
explicitly outside the supported scope of this recipe.

Install the build tools on the host allocated for this purpose:

```bash
sudo apt-get update
sudo apt-get install --yes python3 curl xz-utils util-linux fdisk e2fsprogs \
  systemd-container dpkg tar ca-certificates
```

The builder checks for `curl`, `xz`, `losetup`, `sfdisk`, `e2fsck`, `resize2fs`,
`mount`, `umount`, `systemd-nspawn`, `dpkg-deb`, `dpkg`, `tar`, `unshare`, and
`findmnt`. It requires at least **80 GiB of free workspace** and **32 GiB of free
output space**. Source archives and the working image need substantially more
space than the final compressed download. Allow additional space for repeated
builds and multiple retained releases.

The working and output directories must be absolute, separate, and empty.
Symlinks in these paths are rejected. The script does not accept a target block
device and never writes an image to an SD card or HDD.

## Invocation

The plan runs without root, network access, or access to an image:

```bash
./scripts/build-raspberry-pi.sh --plan
```

Build the complete OfflineWerk component set into a new directory first. Then
pass that directory, including its receipt and source archive, to the image build:

```bash
./scripts/build-deb.sh /srv/offlinewerk/packages

sudo ./scripts/build-raspberry-pi.sh \
  --workdir /srv/offlinewerk/pi-work \
  --output /srv/offlinewerk/pi-output \
  --packages /srv/offlinewerk/packages
```

All 18 declared packages must be present and match their recorded bytes.
The old single-package `--deb` form is rejected from 0.2.0 onwards.
Optionally, `--profile /absoluter/pfad/raspberrypi-arm64.json` accepts another
board profile that you have deliberately reviewed.
`--base-image /absoluter/pfad/zur/offiziellen.img.xz` reuses an existing base-image
download; hash verification remains mandatory. This option does not make the
entire build independent of the network: APT packages, corresponding sources,
base metadata, and CoMaps payloads are still fetched from their verified origins
during the build.

The parent distribution builder can invoke this target as well. A PC ISO is
built on its own amd64 build host; the Pi builder does not replace a PC
installer.

## Build process

1. Check package identity, host architecture, tools, empty directories, and free
   space; enter a private mount namespace.
2. Download or copy the official base image and verify its complete pinned
   SHA256.
3. Extract the regular image file and check the expected MBR layout: one FAT
   boot partition and one Linux root partition. Expand only the root partition
   within this file to bring the total image size to 24 GiB. The boot partition
   and MBR identifier must remain unchanged.
4. Mount the image through a newly allocated loop device and modify it in
   `systemd-nspawn`. The host's D-Bus, home directories, and credentials are not
   mounted into the container. Service starts are blocked during the build.
5. Check the fixed Trixie sources, upgrade packages, and install the explicit Pi
   package list and OfflineWerk. Build the initramfs with `MODULES=most` so that
   driver selection does not depend on the build host using a different board.
6. Install CoMaps and all pinned arm64 runtimes completely into
   `/var/lib/flatpak`. The receipt records the architecture and commit identities
   actually installed. Programs are not downloaded on the first user launch.
7. Collect exact corresponding APT source packages and copyright files. Missing
   sources or version mismatches stop the build.
8. Remove the machine ID, random seed, SSH host keys, cloud-initialization
   remnants, and any image-configuration data. The new machine creates its own
   identity on first boot. The image must contain neither preset passwords nor
   SSH host keys before publication.
9. Check boot files, PARTUUID, wizard autostart, and the runtime receipt; unmount
   cleanly; compress to `.img.xz` and check with `xz --test`. Only then write the
   artifact checksums and result record.

A failed build may leave its working directory and partial outputs for
diagnosis. It does not receive a successful `image-result.json`. The next build
uses empty directories again. The script does not automatically remove existing
user data or another build's working directory.

## First boot on the Raspberry Pi

The intended devices are a Pi 4 Model B or Pi 5 with at least **4 GiB RAM**;
**8 GiB** is recommended. The system image is intended for a **microSD card of
at least 32 GB**, with 64 GB recommended. USB/NVMe boot also depends on bootloader
configuration, enclosure, and power supply, and is not included in the initial
hardware approval. An external data HDD remains a separate medium; it is not
part of the SD image.

Write the complete `.img.xz` as a custom image with Raspberry Pi Imager, entering
**no Imager credentials or advanced initialization customizations**. The first
boot requires a local display and keyboard:

1. OfflineWerk's console program asks for a new username and uses the standard
   `passwd` program to set the password. There is no universal username or
   default password.
2. LightDM may start only after local account creation succeeds. The
   configuration uses Xfce and does not log in automatically.
3. After login, the packaged OfflineWerk setup wizard starts automatically.
   Register the external ext4 HDD there, then configure content and cloud access
   through the normal wizard.

If first boot is interrupted, setup remembers only the selected account name
and resumes that setup. Passwords are not stored in build files, process
arguments, image metadata, or configuration templates. SSH is masked. An
administrator can explicitly enable it after local setup, using the device's
own newly generated host keys.

## Output and corresponding sources

`image-result.json` is the interface contract for the distribution and website
package. It contains:

| Field | Contents |
| --- | --- |
| `target`, `architecture`, `models` | Specific Pi target, `arm64`, and the two intended models |
| `image` | Absolute path to the `.img.xz` file actually produced |
| `image_path` | Compatibility alias for the same path |
| `image_sha256`, `image_bytes`, `raw_image_bytes` | Checksum and both sizes |
| `base_source` | Vendor archive, pinned checksum, and metadata/source references |
| `packages_inventory` | Actual installed dpkg inventory |
| `runtime_receipt` | Actual CoMaps and runtime installation in the target image |
| `component_receipt`, `component_package_receipt`, `component_source_receipt` | Installed component/file verification, the complete package set and its exact source snapshot |
| `component_packages_dir`, `memory_policy_receipt` | Actual independently releasable packages and image-only memory configuration evidence |
| `source_artifacts` | Separate APT and OfflineWerk source archives |
| `source_inventory` | Exact source versions, copyright files, and SHA256 inventory |
| `hardware_validated`, `boot_validated` | Remain `false` until separate validation evidence exists |

`scripts/collect-apt-sources.py` can also be used by the PC build. It explicitly
runs **inside the build chroot**, not as a content updater on an installed user
device:

```bash
python3 /tmp/collect-apt-sources.py \
  --output /var/tmp/offlinewerk-apt-sources --enable-sources
```

It adds `deb-src` entries only for the approved official, fixed Trixie sources,
enforces APT signature and validity checks, and reads `${source:Package}` and
`${source:Version}` from dpkg. For example, this prevents a binary rebuild
suffix such as `+b1` from being mistaken for part of the source version. The
matching `.dsc` must then be present for every required version. Missing source
versions are not replaced with newer versions. Only the 18 explicitly declared
OfflineWerk packages are excluded, with their exact corresponding source
archive and receipt required. A prefix alone cannot exempt an unknown package.

`raspberrypi-apt-sources.tar.xz` also includes the source packages for the
Raspberry Pi kernels and firmware actually installed, together with the binary
packages' copyright records. Non-free firmware components retain their
respective vendor terms; this project's MIT license does not change them.
CoMaps and Flatpak provenance, along with the associated build and license
records, is additionally recorded through the runtime profiles and parent
release export. For public downloads, the image, checksums, corresponding
sources, and license records must remain available together.

The pinned board base and Flatpak commits make the inputs traceable. During the
build, APT fetches the current signed state of the fixed Trixie suites. Without
fully pinned repository snapshots, timestamps, and a build environment, no
byte-identical image is promised.

## Validation still required

On **both** models, test at least cold boot, HDMI/Xfce, first-user creation,
subsequent login, network off/on, loss of a USB data drive, reboot without the
HDD, Kiwix, Office, CoMaps graphics, and offline route planning. Use freshly
written media without a prepared user account. Also verify unique machine IDs
and SSH host keys across two fresh installations, and the available space after
first boot. GNSS receivers and Linux speech output require their own physical
functional tests; see the CoMaps documentation.

## Primary sources

- [Raspberry Pi OS: official downloads and compatibility list](https://www.raspberrypi.com/software/operating-systems/)
- [Pinned official SHA256 record](https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-11-30/2026-11-30-raspios-trixie-arm64-lite.img.xz.sha256)
- [Base inventory and pi-gen revision](https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-11-30/2026-11-30-raspios-trixie-arm64-lite.info)
- [Official pi-gen build of the base](https://github.com/RPi-Distro/pi-gen/tree/af8df1c0e183ad3cdf015efa2be0c874f5b07edf)
- [Debian RaspberryPiImages: Debian 13's Pi 5 limitation](https://wiki.debian.org/RaspberryPiImages)
- [Raspberry Pi: operating system and firmware maintenance](https://www.raspberrypi.com/documentation/computers/os.html)
- [Raspberry Pi: hardware and boot media](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)
- [Raspberry Pi: systemd first boot and key generation](https://github.com/RPi-Distro/raspberrypi-sys-mods/tree/pios/trixie)
- [Raspberry Pi Imager: current initialization formats](https://github.com/raspberrypi/rpi-imager/blob/main/doc/os_customisation_formats.md)
- [Debian 13: systemd-nspawn](https://manpages.debian.org/trixie/systemd-container/systemd-nspawn.1.en.html)
- [Debian 13: apt-get, source versions, and signature verification](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)
