# Maintain the OfflineWerk OS identity

English | [Deutsch](BRANDING.de.md)

OfflineWerk OS uses the existing evergreen book mark and a quiet contour-line
wallpaper. This guide describes the implemented asset and image-configuration
path. It does not certify an image boot, the installed desktop or particular
hardware. Installation and publication checks remain in the
[build guide](BUILD.md).

## Assets and rights

The editable sources are in [the branding directory](../../packaging/branding).

| Source | Use |
|---|---|
| `offlinewerk-wallpaper.svg` | 1920 × 1080 desktop and login background, with a quiet left-hand area for icons |
| `offlinewerk-wordmark.svg` | Transparent product wordmark |
| `offlinewerk-mark.svg` | Accessible variant of the existing application book icon |
| `manifest.json` | Asset revision, palette, exact byte sizes and SHA-256 values |
| `LICENSE` | MIT terms and retained original book-mark attribution |

The palette uses evergreen `#173d35`, deep green `#102724`, mint `#8ac9af` and
paper `#d5eddf`. SVGs contain local vector geometry and text, with no external
images, scripts, fonts or stylesheets. Text uses installed DejaVu Sans or a
local sans-serif fallback; the font itself is not bundled in these assets.
Rendering can therefore differ slightly with the installed font version.

The book mark derives from the existing
[application icon](../../packaging/icons/offlinewerk.svg). Its original notice
is preserved alongside the new asset notice. Upstream product names, Debian and
Raspberry Pi identity, and third-party licenses remain intact. These graphics do
not provide rights to replace another project's logo or attribution.

After an intentional asset change, review it and update only the affected
manifest hashes and sizes. The image helper verifies the manifest before writing
image configuration; changed bytes with old hashes fail. The manifest is build
integrity evidence, not a publisher signature or an independent update channel.

## Package installation and image activation

The Debian package installs the asset tree under
`/usr/share/offlinewerk/branding/`, the wallpaper under
`/usr/share/backgrounds/offlinewerk/offlinewerk-wallpaper.svg`, and the helper
under `/usr/share/offlinewerk/scripts/apply-image-branding.py`. The package owns
these files. An ordinary package installation or upgrade does not run the helper,
change the host's operating-system display identity or select a new wallpaper.

Only image construction activates the defaults. The helper registers and selects
the `desktop-background` alternative at
`/usr/share/images/desktop-base/desktop-background`. Debian's
[desktop-base documentation](https://sources.debian.org/src/desktop-base/13.0.4/debian/README.Debian/)
describes this default for Xfce and MATE. The helper does not enumerate displays
or modify a user's Xfconf files, so an explicit personal desktop wallpaper
continues to override the system default.

The helper also writes an image-owned LightDM GTK greeter drop-in at
`/etc/lightdm/lightdm-gtk-greeter.conf.d/90-offlinewerk.conf`, setting a default
background and default user image. It leaves user backgrounds enabled and does
not replace other administrators' configuration. An existing unmanaged file at
that exact path is an error. Later user or administrator overrides retain their
normal priority. See the [greeter's supported configuration](https://github.com/Xubuntu/lightdm-gtk-greeter/blob/master/data/lightdm-gtk-greeter.conf).

On package removal or purge, the package's
[removal script](../../packaging/debian/postrm) removes only the OfflineWerk
wallpaper alternative and the byte-identical generated greeter drop-in. Edited
or symbolic-link greeter configurations are preserved. Ordinary upgrades
preserve the selected theme. Selecting another background is independent of
deleting personal files.

## Preserve the base operating system

The [image helper](../../scripts/apply-image-branding.py) accepts the current
Debian-family 13/trixie recipes: `pc-amd64` uses Debian, and
`raspberrypi-arm64` accepts the Debian or Raspbian identifier of the configured Pi
base. A different suite or unrelated base fails instead of receiving misleading
product labels.

`ID`, `ID_LIKE` when present, and every `VERSION*` assignment remain unchanged.
The original `/usr/lib/os-release` is not overwritten. The helper saves the
original `/etc/os-release` bytes in
`/usr/share/offlinewerk/build/base-os-release` and creates a display overlay at
`/etc/os-release`. It sets `NAME`, `PRETTY_NAME`, `VARIANT`, `VARIANT_ID`,
`IMAGE_ID`, `IMAGE_VERSION` and `LOGO`. The displayed name includes OfflineWerk OS,
its development version and the upstream base name. `VERSION_ID` continues to
identify the base release; `IMAGE_VERSION` identifies the OfflineWerk image.

This follows the separation between display fields and machine-readable base
fields in the [os-release specification](https://www.freedesktop.org/software/systemd/man/latest/os-release.html).
Reapplying to the same image preserves the original base record. A changed base
identity is rejected rather than silently accepting a stale record.

## Invocation inside image construction

The PC live-build hook invokes:

```bash
python3 /usr/share/offlinewerk/scripts/apply-image-branding.py \
  --target pc-amd64 \
  --version "$(dpkg-query -W -f='${Version}' offlinewerk)" \
  --image-context live-build --apply
```

The Pi customization process invokes:

```bash
python3 /usr/share/offlinewerk/scripts/apply-image-branding.py \
  --target raspberrypi-arm64 \
  --version "$(dpkg-query -W -f='${Version}' offlinewerk)" \
  --image-context systemd-nspawn --apply
```

These are build-context commands, not commands for changing a normal installed
computer. With the root path `/`, the PC path requires a demonstrable chroot
boundary against `/proc/1/root`; the Pi path requires both the nspawn environment
and `/run/systemd/container` marker. Missing context proof fails closed. Build
contexts also retain their existing image/source verification. A marker or this
helper alone does not establish that the image was built from trusted sources.

An explicit `--root /absolute/staged-image` permits a prepared image tree or a
disposable test fixture. It must contain valid base metadata and the installed
branding assets. Paths escaping through symlinks and staged roots sharing the
running root's device and inode are rejected. The helper uses
`update-alternatives --root` and an image-local log. Omitting `--apply` produces
a read-only JSON plan after validating the inputs; it writes nothing.

The normal image build supplies package ownership and invokes this helper. It
never partitions a disk, modifies bootloader kernel arguments or migrates user
data. Boot-menu integration remains part of the relevant image recipe rather
than an application-login action. The PC recipe sets only
`GRUB_DISTRIBUTOR="OfflineWerk OS"` in `/etc/default/grub.d/90-offlinewerk.cfg`
for the installed system's GRUB label. Live ISO boot-menu labels and theme remain
upstream defaults pending an actual image build and boot review.

## Configuration evidence and failure behavior

A successful application writes
`/usr/share/offlinewerk/build/branding.json`. It records the product, target,
OfflineWerk version, preserved `base_os_release`, original-base checksum,
asset-manifest checksum, per-asset checksums and selected wallpaper path. Its
scope is `image-configuration-only`; it makes no hardware qualification claim.
The distribution exporter carries this receipt as `metadata/branding.json`.

Inputs are checked before changes. Individual configuration files are replaced
atomically. The complete operation is not an operating-system transaction:
failed alternatives configuration can leave prepared asset files in the build
tree, and a later error can leave earlier configuration steps applied. Any such
failure aborts the build. Do not publish that partial image or interpret a
previous receipt as success for the failed run. Correct the cause and rerun the
validated image step. No user-data cleanup is performed.

## Verification and remaining acceptance

The targeted suite is:

```bash
python3 -m unittest discover -s tests -p test_branding.py -v
```

The M0 run passed 15 cases covering the real alternatives tool in an isolated
image root, base identity, unchanged personal Xfce configuration, repeatability,
read-only planning, context rejection, staged-root aliases, symlink boundaries,
bad assets and partial failure reporting. Wallpaper and wordmark sources were
rendered with Inkscape and visually inspected, including a 4:3 wallpaper crop.
These are source, fixture and rendering checks.

An actual image build and boot must still verify Xfce's default selection,
LightDM configuration precedence, SVG decoding, installed fonts, display cropping,
existing user choices, image-context detection and PC/Pi installation. No desktop
or hardware acceptance is claimed by this document. The
[Debian Live customization manual](https://live-team.pages.debian.net/live-manual/html/live-manual/customizing-binary.en.html)
and [alternatives manual](https://manpages.debian.org/trixie/dpkg/update-alternatives.1.en.html)
are the maintenance references for the underlying integration points.
