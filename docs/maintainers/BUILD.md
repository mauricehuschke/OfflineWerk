# Build and publish OfflineWerk images

English | [Deutsch](BUILD.de.md)

This guide covers maintaining and publishing the distribution. The user guide
is available under [Installation](../INSTALL.md).

[Building with Docker](DOCKER_BUILD.md) describes the prepared Debian build
environment for Docker on Linux and Docker Desktop with WSL 2.

The [platform expansion plan](PLATFORM_PLAN.md) describes proposed applications,
independent updates, data-disk provisioning, content and cloud integration. It is
a future design and does not change the available features or release status
described in this build guide.

The image build applies the [OfflineWerk OS identity](BRANDING.md), including the
default background and sign-in appearance, while preserving the Debian-family
base identifiers. Installing the application package onto an existing desktop
does not apply these image settings. The [hardware acceptance matrix](HARDWARE_ACCEPTANCE.md)
contains unqualified candidates; the [successor platform contract](PLATFORM_CONTRACT.md)
records the explicitly implemented preview capabilities.

## One entry point, two device classes

`scripts/build-distribution.sh` creates an installable image and a matching
download directory from the current project tree. The current version is a
development release: a successful build does not yet demonstrate hardware
compatibility, successful installation, or complete offline operation.

| Target | Build host | Output | Base |
| --- | --- | --- | --- |
| `pc-amd64` | Debian 13, amd64 | Hybrid ISO for Intel/AMD PCs, BIOS and UEFI | Debian 13 / trixie |
| `raspberrypi-arm64` | Debian 13, native arm64 | `.img.xz` for Raspberry Pi 4 B and 5 | Raspberry Pi OS 13 / trixie, based on Debian |

The targets deliberately use different boot paths. The Pi image is not a
general ARM installation medium. There is no approved cross-build, no 32-bit
image, and no claim of support for Apple Silicon or arbitrary ARM boards.
The Pi base image and its checksum are defined in `profiles/raspberrypi*.json`;
see [Raspberry Pi](RASPBERRY_PI.md) for details.

## Requirements

Use a dedicated Debian 13 build environment with at least 100 GiB of free space
for the working directory and output; 150–200 GiB is preferable. The build
downloads operating system packages, sources, CoMaps, and its runtimes.
It requires root for chroot and mount operations. It does not install a system
onto physical disks and does not accept target devices such as `/dev/sda`.

Python 3 and Bash must already be installed. With `--install-build-deps`, the
script installs the remaining build tools through APT inside the build
environment. Its package sources must provide `trixie`, `trixie-updates`, and
`trixie-security`, including the required firmware components. Signature
verification remains enabled.

## Building

A plan is available without root or network access and writes no files:

```bash
./scripts/build-distribution.sh --target pc-amd64 --plan
```

Build a PC ISO on the amd64 build host:

```bash
sudo ./scripts/build-distribution.sh \
  --target pc-amd64 \
  --workdir /srv/offlinewerk/pc-build \
  --output /srv/offlinewerk/pc-download \
  --install-build-deps
```

Build a Pi image on the arm64 build host:

```bash
sudo ./scripts/build-distribution.sh \
  --target raspberrypi-arm64 \
  --workdir /srv/offlinewerk/pi-build \
  --output /srv/offlinewerk/pi-download \
  --install-build-deps
```

The working and output directories must be new or empty and must not be nested
inside one another. Existing builds are not deleted automatically. Choose new
directory names for another build. A failed build retains its logs and the
`.offlinewerk-build-in-progress` marker; do not publish that output as a finished
download.

Optionally, `--signing-key FINGERPRINT` signs the generated `SHA256SUMS` with an
already configured GPG key. Private keys belong neither in the repository nor
in the image. A published checksum alone detects damaged downloads; verifying
their origin also requires obtaining the signing key through a trusted channel.

## Embed the publisher's public update policy

Complete the one-time signing setup in [publishing updates](PUBLISHING.md), then
pass only its independently verified public policy to the image builder:

```bash
sudo bash scripts/build-distribution.sh --target pc-amd64 \
  --workdir /srv/offlinewerk/work-pc --output /srv/offlinewerk/download-pc \
  --update-trust /srv/offlinewerk/publisher-public.json
```

The same `--update-trust` option is supported for `raspberrypi-arm64` and by the
lower-level Pi builder. `prepare-live.sh BUILD_DIR PUBLIC_POLICY` accepts the
public input as its optional second argument. No private signing key belongs in
an image or source archive. The image hook validates the policy, installs it as
an administrator-owned conffile, and records its public key identities and hash
in `metadata/update-trust.json`. The component inventory records this one
verified configuration difference while retaining exact checks for code files.

Without a selected nonempty public policy, a development image stays explicitly
unconfigured for component updates. This is visible in `release.json` and the
UI. Ordinary `.deb` upgrades preserve the administrator's enrolled policy.
See [maintaining an installed system](../MAINTENANCE.md) for the UI workflow;
new image builds and updates to existing installations are separate operations.

## What the image contains

The build freezes the current source tree, including local changes. Every
subsequent step uses that snapshot. It includes the project's programs, static
interface, wizard, catalogs, architecture profiles, startup scripts, desktop
entries, and user services. Personal files, credentials, `.git`, local output,
and content collections are excluded. `metadata/source-inputs.json` records the
commit reference, modification status, and checksums of the files actually
included.

The shared desktop includes Xfce, Firefox ESR, LibreOffice, Kiwix, rclone,
QMapShack, and the utilities in the package list. CoMaps is installed inside
the image chroot from the pinned, signed Flathub commits. A missing or mismatched
runtime deployment aborts the build. End users do not need a separate manual
CoMaps installation step.

On PCs, the Debian Live installer copies the prepared live filesystem to the
system disk. The installer creates the user account and password. On the Pi,
the local first-boot process creates the personal account. The wizard opens
after desktop login. Users can open disk management from the wizard and confirm
any disk changes there.

Maps, knowledge archives, and cloud files are downloaded to the external data
disk after installation. The installation image itself therefore does not yet
contain a complete world map and knowledge collection. Offline operation uses
the content already downloaded; it cannot complete a pending download without
internet access.

## Including your own changes

- Application and wizard: `src/offlinewerk/`.
- Desktop menu, session startup, and jobs: `packaging/`.
- PC application packages: `live/config/package-lists/offlinewerk.list.chroot`.
- System files for the PC image: `live/config/includes.chroot/`.
- Pi-specific packages and boot configuration: the Pi profile and build script.
- Default knowledge sources: `catalogs/`.
- Approved CoMaps versions by architecture: `profiles/comaps-amd64.json` and
  `profiles/comaps-arm64.json`.

Do not download arbitrary installation scripts during the user's first boot.
New packages and runtime versions belong in a reviewed build. Content updates
are deliberately separate and do not replace system programs.

## The download directory

A successful run produces the actual ISO or Pi image together with:

| File / directory | Purpose |
| --- | --- |
| `index.html` | Default English download page, self-contained without a CDN or web framework |
| `index.de.html` | German version of the download page |
| `SHA256SUMS` | SHA-256 checksums of all published files |
| `SHA256SUMS.asc` | Optional signature of the checksums |
| `release.json` | Version, architecture, model scope, size, origin, and validation status |
| `guide/` | English and German user guides in HTML and Markdown |
| `metadata/` | Package inventory, runtime evidence, and build inputs |
| `sources/` | Project sources and collected operating system sources |
| `packages/` | All 18 independently versioned component Debian packages |
| `SOURCES.md`, `SOURCES.de.md` | License and source status in English and German |

`metadata/branding.json` records image configuration and asset hashes, not a
visual or boot acceptance result. Export requires a receipt matching the target,
package version and included branding sources. The exported hardware and
successor-contract declarations retain their unqualified/staged-implementation state. The
PC source archive uses `offlinewerk-source.tar.xz` and the `offlinewerk/` prefix.

After completing the checks below, the entire output directory can be copied
unchanged to a static HTTPS web server. No Node.js, Python, or PHP backend is
required. The script does not sign in to a website or publish files
automatically. The download is an operating system image, not GitHub's
automatically generated ZIP of the source code.

## Sources and publication

`collect-apt-sources.py` collects the exact sources of the APT packages actually
installed, together with their copyright notices. A missing source package of
the same version aborts the build. The 18 explicitly declared OfflineWerk
packages are bound to their exact included component source snapshot. For PCs, this
additional collection runs after the ISO is complete and therefore does not
enlarge the installed system. The source archives generated by live-build are
also retained.

**Release requirement:** The corresponding sources for every bundled Flatpak
app/runtime commit and the pinned Three.js archive must be supplied and
reviewed. The [source intake](SOURCE_INTAKE.md) provides an executable path to
collect, verify and include them using `--runtime-sources`. Without those
artifacts, `metadata/source-closure.json` contains explicit blockers. Manifests,
version lists and URLs alone cannot close them. The exporter always produces a
development preview; trusted release evidence must additionally bind the final
image, component packages, source artifacts and actual hardware checks.

The [component package guide](COMPONENT_PACKAGES.md) explains separate versions,
signed bundle preparation, installed guide HTML and the image-only memory
policy. Configuration receipts do not prove the installed computer is safe:
the running memory guard must pass after installation, with no persistent swap,
resume target or crash-dump processing.

Before a stable release, the exact binary images offered for download must be
booted and installed: PCs with BIOS/UEFI, the Pi on every claimed model, initial
desktop startup, data-disk binding, opening maps, search and routing, knowledge
search, and cloud files after a cold start without internet access. Secure Boot
is configured, but support is not claimed without a practical test. The tests,
target hardware, and image checksum must be recorded together as release
evidence. Source tests do not replace these checks. There is no guarantee for
every laptop or for complete map data.

## Development checks

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
bash scripts/check-build.sh
bash scripts/build-deb.sh dist/package-check
```

Use a new or empty package output directory. The complete package set can be
built without root or network access; byte equality of every package is tested
for the same source tree. No bit-for-bit
reproducibility is claimed for complete images: the signed Trixie repositories
may contain new security updates and point releases. A strictly repeatable
release additionally requires archived package versions and a maintained APT
snapshot. The existing GitHub Actions workflow runs source and package tests;
it does not build a complete installation image.

## Primary sources

- [Debian Live Manual: installer and customization](https://live-team.pages.debian.net/live-manual/html/live-manual.en.html)
- [Debian Pi images and model limitations](https://raspi.debian.net/)
- [Raspberry Pi OS and package sources](https://www.raspberrypi.com/documentation/computers/os.html)
- [Flathub: rebuilding from sources](https://docs.flathub.org/docs/for-users/rebuilding)
