# Build and validate CoMaps in an OfflineWerk image

English | [Deutsch](COMAPS_BUILD.de.md)

This guide is for image maintainers. Users receive CoMaps and all required
runtimes fully included in the image and do not run a CoMaps installer.
Instructions for using the app are in [COMAPS.md](../COMAPS.md).

## Architecture profiles

| Debian userland | Flatpak architecture | Maintained profile | App OSTree commit |
|---|---|---|---|
| amd64 | x86_64 | `profiles/comaps-amd64.json` | `e5bb4ce694618aa10dec9bafcf48f33736238045c60354dd0d96cf1ce63e981f` |
| arm64 | aarch64 | `profiles/comaps-arm64.json` | `81c5baf0edd50fc22ae4062862a2ca4681c486a7393b8addd73d1c9a80a31b2a` |

Both profiles contain CoMaps **2026.11.07**, source commit
`fd11cc6f2256443d4d69112a3c22299d4e0664ce`, map series **2026.10.27**, and built-in
base catalog **261105**. KDE Platform 6.11, its locale extension, and GL.default
25.08 each have their own pinned commits for each architecture. A source Git
commit is not a Flatpak OSTree commit.

`comaps.json` remains an amd64 compatibility copy for existing packaging
workflows. New builds and runtime checks use the explicit architecture names.
The installer's `target_profile(architecture)` maps Debian architecture names
to these files. `navigation.debian_architecture()` queries
`dpkg --print-architecture`; `profile_path_for_architecture()` selects the named
profile. The map format itself is independent of architecture. Complete map
collections can be used across systems with a compatible map series.

The two `comaps-*.build-manifest.json` files are the actual `/app/manifest.json`
files contained in the respective app commits, not build recipes reconstructed
afterward. Their SHA256 values and the corresponding canonical OSTree file
hashes are recorded in the respective profiles.

## Evidence for the pins

On December 1, 2026, all eight app and runtime commit objects were fetched from
the official Flathub repository through small, targeted requests. The checks
covered:

- the full SHA256 of each commit object against its object name;
- binding the contained `xa.ref` to the expected architecture ref;
- actual OpenPGP verification of the detached `ostree.gpgsigs` signatures;
- the SHA256 of the required directory objects and canonical file contents,
  tracing through to the metainfo, `countries.txt`, and embedded app build
  manifest.

The signatures use Flathub primary key
`6E5C05D979C76DAF93C081354184DD4D907A7CAE`, with verified signing subkey
`54A6CDDD8919FB204200D8AC562702E9E3ED7EE8`. The supplied original
`flathub.flatpakrepo` and its embedded key are additionally bound by SHA256. The
profile JSON files are reviewed project configuration; this does not claim that
OfflineWerk has separately signed those JSON files.

The `countries.txt` files contained in both architectures are identical:
SHA256 `3313f6d86fcb4cd98f605bbc92d89b4b6a3dc3079f187ea999e0e1cbbd354998`.
They confirm the same map series and minimum version. The metainfo confirms app
version 2026.11.07. No programs were installed, and no world-map payloads or
complete runtimes were downloaded for this verification.

## Installation in the target image

Run the installer **inside** the target chroot, which must already contain the
Debian tools. It therefore writes directly to the image's eventual
`/var/lib/flatpak`. Example for a prepared arm64 target:

```bash
chroot "$IMAGE_ROOT" /usr/bin/python3 \
  /usr/share/offlinewerk/scripts/install-comaps.py \
  --profile /usr/share/offlinewerk/profiles/comaps-arm64.json --apply
```

`IMAGE_ROOT` is the target filesystem prepared by the parent builder. To display
the plan only, run the same command without `--apply`. Without `--profile`, the
plan uses the Python userland as its default; `--apply` always checks the actual
dpkg architecture independently.

Requirements in the target:

- Debian 13/Trixie or Raspberry Pi OS based on Trixie; accepted system IDs are
  `debian` and `raspbian`;
- a native amd64 or arm64 build environment; this pipeline does not claim that
  QEMU or cross-builds have been tested;
- Debian packages `flatpak`, `ostree`, and `gnupg`, CA certificates, and network
  access for the initial package download;
- `/usr` and `/var/lib/flatpak` on the same system filesystem, with no `/var`
  symlink redirection; at least 10 GiB of available workspace;
- `/proc`, `/dev`, `/sys`, and a writable `/run/lock` provided by the builder.
  No desktop session is started.

Root installation does not require a system or session D-Bus. In the reviewed
Flatpak 1.16.1 source code, `flatpak_dir_use_system_helper()` normally returns
`FALSE` for `getuid() == 0`. The optional D-Bus configuration reload returns if
no session bus exists. This statement is based on that version's code; a complete
installation in the target chroot is an additional release test. Neither
signature verification nor the Flatpak sandbox is disabled.

The installer removes inherited `FLATPAK_*`, `OSTREE_*`, and `DBUS_*` variables,
and unrelated XDG working directories, from the tools' environment. This
prevents accidentally targeting a host store or host bus. Proxy variables
remain available. Normal Flatpak export triggers remain enabled.

### Process and failure handling

1. Check the profile, architecture, repository descriptor, and key.
2. Create the official `offlinewerk-flathub` remote, or check its existing URL,
   enabled commit and summary signature verification, and key fingerprint.
3. Download all specified app and runtime commits using OSTree `pull REF@COMMIT`
   and check that each local ref resolves to the intended commit.
4. Only then deploy the local objects using `flatpak install --system --no-pull
   --no-deps --no-related`. Existing deployments are updated to the specific
   version with `flatpak update --commit=…`.
5. Mask every ref against general automatic updates; recheck the actual
   installed commit, requested main runtime, map series, and SHA256 of the
   embedded app build manifest.
6. Write an atomic installation receipt to
   `/var/lib/offlinewerk/comaps-installed.json`.

Debian 13 does not provide a `--commit` option for the initial `flatpak install`
deployment. The exact OSTree pull beforehand and the local `--no-pull`
deployment are therefore deliberately separate. An arbitrary current version
is not installed as an intermediate step. Signature verification remains
active.

The complete deployment must exist before the image is packaged. CoMaps itself
does not need a connection on the user's first launch. The pipeline must
propagate installation-step failures and must not report a successful image if
the receipt is missing. Aborting the overall process does not provide an atomic
rollback of multiple runtime components that have already been changed; a
failed build target must therefore not be published.

## Runtime and offline validation

The controlled launch checks the actual system-wide commits with
`flatpak info --show-commit` and the full architecture refs. A receipt alone is
insufficient. The active map archive is exposed read-only inside the sandbox;
the separate profiles and working directories on the data drive are writable.
The launcher explicitly sets XDG paths inside the sandbox and uses
`--unshare=network`, `--nofilesystem=host:reset`, and `--die-with-parent`.

Automated checks verify architecture selection, pinning, and path separation.
Before a device class is approved, it still requires a real boot of the finished
image, launching CoMaps without a network, map display, local search, routes
across regions, and working graphics on each claimed device class. A successful
installation does not validate GNSS, long routes, or desktop voice guidance.
`hardware_validated` explicitly remains `false` until separate physical
acceptance testing is complete.

## Source packages for redistribution

**A build manifest and a Git link are not a complete source provision.** In
addition to the OfflineWerk source tree, the image release must retain the
actual required third-party sources, patches, licenses, and build definitions.

Flathub publishes an actual Sources ref for the app:

```text
runtime/app.comaps.comaps.Sources/x86_64/stable
d43cd62c0af63dd80bd38661e7bfef8a4206d018d67d8cc6917e1733a54de19e
```

Flathub generally publishes Sources extensions from x86_64 pipelines, so the
absence of an arm64 Sources ref is initially expected. The embedded app
manifests contain the same source modules for both architectures: the OptiPNG
archive, Protobuf archive, CoMaps Git commit with submodules, and hashed
World/WorldCoasts data. A source export must actually contain these files and
document the associated license and data obligations.
`flatpak-builder --download-only` is one possible collection method for this
resolved app manifest; it does not replace a verified, complete export of the
runtime sources.

For the KDE runtimes pinned here, the small metadata retrieval reveals a
specific additional limitation: `/usr/manifest.json` is a generated BuildStream
manifest and explicitly states that it cannot be used directly with
`flatpak-builder`. It contains 473 modules, including local `dir` and `patch`
paths and project-specific URL aliases. KDE Platform/SDK Sources refs for 6.11
were absent at the time of verification. The GL.default extension also contains
no `/usr/manifest.json` of its own. Its signed commit subject identifies
Freedesktop SDK source revision
`2115980fc5ac9dcbe10665f4caf95a6a304434af`.

The KDE manifest is identical for both architectures, is 742803 bytes long, and
has SHA256 `827b58f9a935bd78b1e929111c1358dd9db140a547ba0d9b92d2a87da0c8d90c`.
It must be archived together with the precisely matched BuildStream project,
junctions, patches, and all sources. One possible technical export path is
`bst source fetch`/`bst source checkout` after unambiguously identifying the
BuildStream project revision; an arbitrary current checkout must not be
presented as evidence for an older binary commit.

The profiles therefore explicitly mark full corresponding-source provision as
**incomplete** for now. This does not claim that the software is non-free: it
describes the distribution's current evidence and package coverage. A public
release needs the actual source-bundle evidence or a documented, permitted
source-provision method for every included component. The collector may report
completeness only after actually downloading and verifying the sources.

## Primary sources

- [CoMaps: downloads and Linux](https://www.comaps.app/download/)
- [Official Flathub app manifest](https://github.com/flathub/app.comaps.comaps/blob/master/app.comaps.comaps.yml)
- [Flathub: finding sources](https://docs.flathub.org/docs/for-users/finding-sources)
- [Flathub: Sources extensions and their architecture limitation](https://docs.flathub.org/docs/for-users/rebuilding)
- [Flatpak Builder: sources and download options](https://docs.flatpak.org/en/latest/flatpak-builder-command-reference.html)
- [Debian Trixie: flatpak install](https://manpages.debian.org/trixie/flatpak/flatpak-install.1.en.html)
- [Debian Trixie: ostree pull](https://manpages.debian.org/trixie/ostree/ostree-pull.1.en.html)
- [Flatpak 1.16.1: system helper and trigger code](https://github.com/flatpak/flatpak/blob/1.16.1/common/flatpak-dir.c)
- [BuildStream: source commands](https://docs.buildstream.build/master/using_commands.html)
- [KDE BuildStream project](https://invent.kde.org/packaging/kde-buildstream)
- [Freedesktop SDK project](https://gitlab.com/freedesktop-sdk/freedesktop-sdk)

Profile and research status: December 1, 2026. No large payload download,
complete chroot installation, or device acceptance test was performed in this
development environment.
