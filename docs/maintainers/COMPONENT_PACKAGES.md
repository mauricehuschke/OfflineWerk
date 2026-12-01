# Component packages and image construction

English | [Deutsch](COMPONENT_PACKAGES.de.md)

OfflineWerk 0.2.0 splits the former application package into **17 independently versioned Debian packages**. The source of the package identities, versions, file ownership and image completeness requirements is [component-packages.json](../../profiles/component-packages.json). Programs remain on the system disk; this packaging change does not move or reset application databases on the external volume.

## Package ownership

| Component IDs | Debian packages | Responsibility |
|---|---|---|
| `core` | `offlinewerk` | Platform, setup, storage, vault, updates, protected helpers, system branding and all offline guides |
| `dashboard` | `offlinewerk-app-dashboard` | Shared dashboard HTML, CSS and JavaScript |
| `files`, `knowledge`, `maps`, `media`, `cloud` | `offlinewerk-app-<id>` | Fixed application entry modules, application-specific interfaces and native launchers |
| `preparedness`, `outdoors`, `repair`, `first-aid` | `offlinewerk-app-<id>` | Separate guide application entry modules; clinical content still needs the independent review gate |
| `content`, `library`, `cloud-sync`, `photo-import`, `guides`, `scene3d` | `offlinewerk-connector-<id>` | Shared content, file/media, rclone, Takeout, instruction and local Three.js engines |

Shared engines own their code once. Application entry modules register only their fixed application with that engine. An engine update can therefore affect several applications; their independent versions do not imply duplicated engines. The 3D engine depends on the library engine for panoramas.

The core recommends the complete component set. Every full PC/Pi image explicitly installs all 17 packages and verifies them. Installing only the core can expose maintenance and missing-component status, but does not constitute the full offline stack.

## Build and inspect

Use a Debian 13 build environment with `python3`, `python3-markdown`, `python3-cryptography`, `dpkg-dev`, `git` and `xz-utils`. Root and networking are not needed for this package build.

```bash
bash scripts/build-deb.sh /srv/offlinewerk/packages-0.2.0
python3 scripts/build-components.py --help
dpkg-deb --field /srv/offlinewerk/packages-0.2.0/offlinewerk-app-media_0.2.0_all.deb
```

The output directory must be new or empty. It receives all `.deb` files, `packages.json`, `source-inputs.json` and `offlinewerk-components-source.tar.xz`. Missing required M6/M7/M8 inputs fail the complete build; there is no successful placeholder package for an absent application.

Each installed component has a root-owned `/usr/share/offlinewerk/components/<id>.json` containing its package/version, compatibility, dependencies, source snapshot and installed-file hashes. It is descriptive metadata; writable HDD manifests cannot supply executable paths. Each package includes its licence notice. The Three.js package also includes the upstream MIT notice and pinned provenance.

Installed guides are rendered to `/usr/share/offlinewerk/guide/*.html`, with their index in `guide-index.json`. Reading them uses no Markdown runtime, CDN or network connection. Technical source references are escaped HTML pages, not executable file-serving routes.

## Updating one application

Change that component's version and implementation in the tracked profile/source, build a new complete package set, then select the actual changed component for a bundle:

```bash
python3 scripts/component-catalog.py \
  --packages /srv/offlinewerk/packages-0.2.0 \
  --output /srv/offlinewerk/media-update \
  --component media --channel preview --sequence 1 --valid-days 30
python3 scripts/component-release.py sign \
  --catalog /srv/offlinewerk/media-update/catalog.unsigned.json \
  --private /secure/offlinewerk-release-key.pem \
  --output /srv/offlinewerk/media-update/catalog.json
```

The example package set is 0.2.0; a later application release must use its actual higher version. Choose a sequence higher than previously accepted catalogs on that channel. The first command uses actual package hashes and creates an **unsigned** bundle; it does not activate or publish anything. The second requires your existing authorised private key. No production signing key is included or requested by the build.

Omit `--component` to prepare the whole set in dependency order. A partial bundle requires its declared dependencies already installed. The catalog tool converts installed descriptive ranges to M3's numeric range pairs and exercises the real compatibility checks. The updater revalidates signature roles, expiry, sequence, versions, dependencies and schemas, backs up databases and delegates code installation to the fixed privileged helper. See [component administration](COMPONENT_UPDATES.md).

The 0.1.x monolithic package must first move to the complete 0.2.0 set. Split packages declare `Breaks/Replaces: offlinewerk (<< 0.2.0)` and compatible core/engine dependencies. The core does not hard-depend on apps, avoiding a dependency cycle. This source/package check does not replace an actual Debian VM install/upgrade/removal test.

## PC and Pi callers

`prepare-live.sh` embeds all packages and the exact own-source snapshot. The Pi builder accepts `--packages DIR`, the complete output directory; the obsolete single `--deb` form is rejected. Both builders verify installed component bytes and exact dpkg identities with `component-inventory.py`. The download exporter includes every component `.deb` under `packages/`.

Image metadata includes `components.json`, `component-packages.json`, `component-source-inputs.json`, `memory-policy.json` and `source-closure.json`. These are bound by release evidence to the exact image, source and package bytes.

## Memory policy in an image

The core package carries templates under `/usr/share/offlinewerk/image-policy`; installing a package does **not** apply them to an existing host. The PC live-build hook and Pi nspawn customisation call `apply-memory-policy.py` only inside a verified image boundary.

The policy configures zram without writeback, disables persistent swap entries in the disposable image's fstab, disables hibernation/resume and crash-dump processing, and masks known disk-swap services. PC live boot also uses `noswap noresume`. It adds system/user core limits and a discard-only kernel core handler. Packaged services use `LimitCORE=0`; direct CLI launches harden their process limits.

The installer can create new target swap/resume settings. The runtime guard reads the running kernel, active swaps, verified zram backing state, fstab, effective systemd drop-ins and process limits. It blocks private operations until the installed host passes. Neither configuration receipt nor build tests count as runtime qualification. See the [memory guide](../MEMORY_POLICY.md) and [source intake](SOURCE_INTAKE.md).

The release evidence verifier still requires actual target boot, offline, recovery, rebind, memory and review attestations. The builder remains a development-preview exporter with `public_release_ready: false`.

## Reference

[Debian Policy: package relationships, file replacement and breaks](https://www.debian.org/doc/debian-policy/ch-relationships.html)
