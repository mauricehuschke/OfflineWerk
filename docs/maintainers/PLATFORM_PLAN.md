# OfflineWerk platform expansion plan

English | [Deutsch](PLATFORM_PLAN.de.md)

**Status: proposed architecture and delivery plan, not implemented functionality.**
Reviewed on **1 December 2026** against `main` at
`e16b16077d3be9420726646276f360fe52b5b096` in
[mauricehuschke/OfflineWerk](https://github.com/mauricehuschke/OfflineWerk).
The repository rename cleanup is a separate, still-open
[pull request #2](https://github.com/mauricehuschke/OfflineWerk/pull/2).
This plan does not merge that change, replace the current implementation
contract, or establish that a distribution image has passed hardware acceptance.

Read this document with the [content and first-aid plan](CONTENT_PLAN.md) and
the [Cloud2OfflineWerk plan](CLOUD_PLAN.md). All three documents have maintained
German counterparts. End-user READMEs remain instructions for available features;
this proposal belongs in the maintenance documentation.

## 1. Product decision and existing foundation

Build **OfflineWerk OS**, a Debian-based distribution with a local application
platform, a common dashboard and a portable external data disk. Retain one
repository for code, build recipes, documentation, release metadata and public
content definitions. A Debian source fork is unnecessary: maintain selected
packages, configuration and reproducible build inputs above the supported Debian
release. Security updates remain necessary even when feature versions are held.

The initial supported targets remain `pc-amd64` and Raspberry Pi 4 B/5 `arm64`.
The PC recipe uses Debian 13; the current Pi recipe uses Debian-based Raspberry
Pi OS 13 and its model-specific boot path. Neither recipe promises arbitrary
laptop compatibility, all ARM boards or a universal installation image. See
[building images](BUILD.md) and [the Pi target](RASPBERRY_PI.md).

| Area | Present in the inspected source | Proposed extension |
|---|---|---|
| Distribution | PC/Pi build recipes, Docker build environment, packaged desktop and startup integration | Full OfflineWerk branding, release qualification and independently versioned application packages |
| Local interface | German local web UI, loopback access protections and setup wizard | Shared dashboard, English/German interface, application registry and accessible common controls |
| Data disk | ext4 registration, filesystem and volume identities, refusal to use an absent/wrong disk | Confirmed provisioning, optional encryption, layout migrations, safe removal and restore assistance |
| Knowledge and maps | Managed downloads, immutable versions, atomic activation and existing map integration | Curated interactive packs, application databases, coordinated quotas and independent content releases |
| Cloud | One-way `rclone copy`, retained replaced files and user-session timers | Provider-specific onboarding, persistent inventories/cursors, boot reconciliation and explicit coverage checks |
| Media | VLC already included in both package lists | Offline library, thumbnails, playlists, streaming and dashboard integration |
| State and updates | Primarily JSON state, current APT administration | Per-application SQLite state and signed, compatible component updates |

The prior source and package checks documented in the
[build guide](BUILD.md) concern the earlier implementation. They are not tests
of this proposal. Actual PC/Pi
image builds, boot and installation evidence, and complete corresponding sources
for bundled Flatpak applications/runtimes remain release work. The current
[contract](../CONTRACT.md) stays authoritative until an implementation change
explicitly introduces and migrates a successor contract.

## 2. Application portfolio and shared dashboard

Use the **OfflineWerk** product name consistently. User-facing module names may
be localized; stable technical IDs remain language independent.

| Proposed application | Main interaction | Useful optional 3D view | Delivery priority |
|---|---|---|---|
| OfflineWerk Dashboard | Search, readiness, recent items, disk health, jobs and updates | None required for the home screen | Foundation |
| OfflineWerk First Aid | Short emergency views, body navigation and a separate learning area | Reviewed anatomy and selected teaching animations | Early 2D; 3D after content approval |
| OfflineWerk Preparedness | Household plans, water/food inventories, contacts and checklists | Equipment or shelter explanations | Early |
| OfflineWerk Outdoors | Weather preparation, tent/shelter learning, knots, fire safety and navigation learning | Shelter assembly, knots, terrain examples | Expansion |
| OfflineWerk Knowledge | Kiwix/ZIM collections, documents, bookmarks and local search | Explanatory models inside selected lessons | Early integration |
| OfflineWerk Maps | Coverage, saved places/routes and native CoMaps navigation | Optional globe and regional terrain learning | Existing navigation first |
| OfflineWerk Media | Music, photo/video collections, albums, playlists and resume positions | Optional panoramas | Early |
| OfflineWerk Files | Find, preview, export and organize personal files | Preview supported local models | Early |
| Cloud2OfflineWerk | Provider setup, first import, synchronization, history and verification | None required for account management | Early core, staged providers |
| OfflineWerk Repair and Energy | Equipment records, maintenance, parts, power budgets and manuals | Exploded views and selected assembly models | Expansion |

Every application uses common navigation, job progress, errors, keyboard/touch
controls, help, search conventions and the same optional Three.js component kit.
Interactivity means useful decisions, local records and understandable feedback;
3D is used where spatial explanation helps. Native applications such as VLC,
CoMaps, LibreOffice and Kiwix remain identifiable upstream applications integrated
through controlled launchers. Their interfaces are not automatically converted
into Three.js web applications.

The home screen shows emergency access, disk status, installed collections,
search, media, cloud jobs and updates without waiting for scans or synchronization.
Readiness distinguishes **not installed**, **incomplete**, **verified locally**,
**last successful check**, **review due** and **unavailable**. A completed download
does not prove usable navigation, a complete cloud backup or medically approved
guidance. Readiness is scoped to the user's selected collections and accounts.

Global search queries supported application interfaces and rebuildable indexes;
it does not read or modify another application's private database directly.
Results retain source, edition and review context. Emergency guidance has a
direct route that never depends on search, a login, 3D initialization or video.

## 3. Runtime, application boundaries and databases

Install executable code on the SSD through Debian packages: for example
`offlinewerk-core`, `offlinewerk-app-media`, `offlinewerk-app-first-aid` and
`offlinewerk-connector-onedrive`. These are proposed package names, not currently
available packages. Each declares its launch route, API requirements, data schema,
capabilities, supported architectures, content feeds and health check.

Keep the local server unprivileged, preserve its loopback and request-origin
protections, and use narrowly scoped privileged helpers only for specific system
operations. Load application workers on demand. Share a small core for the
registry, jobs, availability, search federation and update transactions instead
of running one heavyweight service stack per application. LAN sharing is a
separate later feature requiring its own access design.

Build frontend assets in the release build and ship them locally. End users need
no Node.js development server, runtime package download, CDN, hosted font or
remote rendering service. No executable plugin is loaded from a writable data
disk. Introducing SQLite state, Three.js assets and a packaged update verifier
requires a reviewed successor to today's stdlib-only/JSON contract.

Each application owns an independent SQLite state database. Each cloud connector
instance owns an additional database for its account inventory and cursor. Keep
three kinds of information distinct:

- **Authoritative personal state:** notes, inventories, bookmarks, playlists,
  synchronization cursors and accepted local edits.
- **Rebuildable data:** search indexes, thumbnails, waveforms and caches.
- **Immutable curated packs:** versioned read-only content databases, documents,
  models and lessons. Large media remain ordinary files, not database BLOBs.

Use a controlled writer and short transactions on the registered local ext4
volume. Start with rollback journals and `synchronous=EXTRA`; adopt WAL only
after a demonstrated workload need and a verified packaged SQLite version.
[SQLite documents synchronization behavior](https://www.sqlite.org/pragma.html#pragma_synchronous)
and the [WAL sidecar and network-filesystem constraints](https://www.sqlite.org/wal.html).
Do not place active databases on SMB/NFS shares or copy a live database as though
it were an ordinary closed file. Use the
[SQLite backup API](https://www.sqlite.org/backup.html), then verify the backup.
Application database separation is an ownership boundary, not a claim that code
running as the same operating-system user is strongly sandboxed.

Migration inventories existing JSON and paths, obtains a consistent backup,
imports into a new database, validates counts/references and switches authority
with a durable journal. Preserve the old representation until acceptance. Avoid
indefinite dual writes. Prefer additive migrations and declare readable/writable
schema ranges. Reverting an application must not silently rewind a database and
discard personal changes made since the update. Browser storage is only a cache,
never the sole authoritative copy.

## 4. Portable data layout and storage contract

The registered root remains `<mount>/offlinewerk/`; `<mount>` is determined by
verified filesystem and volume identities, not an assumed `/dev/sdb` name. The
following is a proposed versioned layout, not a directory migration performed by
this planning change.

| Path below the root | Purpose |
|---|---|
| `.identity.json`, `layout.json` | Existing volume identity plus proposed layout version and migration record |
| `apps/<app-id>/state/state.sqlite` | Application-owned personal state |
| `apps/<app-id>/packs/<pack-id>/<version>/` | Immutable curated content, optional read-only `content.sqlite`, models and lesson media |
| `apps/<app-id>/cache/`, `profiles/`, `exports/`, `logs/` | Rebuildable data, native/browser profiles, user exports and bounded application logs |
| `apps/<connector_id>/instances/<connection_id>/` | Connector instance containing `state.sqlite`, `files/`, `versions/`, `staging/` and metadata exports |
| `library/documents/`, `music/`, `pictures/`, `videos/`, `recordings/` | User-managed media and document library |
| `knowledge/`, `maps/` | Existing native knowledge and map collections retained through an explicit migration |
| `system/catalog/`, `updates/`, `jobs/`, `health/` | Shared local catalogs, update evidence, job records and health summaries |
| `security/vault/` | Portable encrypted credential storage; secret references remain separate from catalogs |
| `staging/`, `recovery/`, `exports/` | Bounded shared staging, recovery generations and user exports |

For grouped rows, subsequent directory names share the preceding parent; for
example, `music/` means `library/music/`, and `jobs/` means `system/jobs/`.
The existing `cloud/<profile>/`, `config/`, `state/` and `work/` paths need an
explicit per-version migration map. Register or move existing files where safe;
do not double the disk usage or delete historical data as a side effect of setup.
Cloud files may appear in the media library through indexed references without
making another full copy.

The SSD contains the operating system, packages, runtimes, embedded trust roots,
minimal host binding and protected update anti-replay state. Personal records,
cloud credentials, content, indexes, downloads and media stay on the HDD. Move
application profiles to that volume or use volatile profiles when it is absent.
Include browser caches, crash dumps and swap in this policy: prefer zram/no
plaintext persistent swap; do not promise HDD-only personal data while allowing
it to spill into an unprotected SSD swap file.

If the HDD is absent, show its status and do not write substitute data underneath
an empty mountpoint. **An optional small reviewed emergency library on the SSD**
would require explicit consent, a declared scope/size, separate update behavior
and removal. It is disabled by default and is the only proposed content exception;
personal medical records remain on the HDD. Without that option, the detailed
first-aid content is unavailable when the HDD is unavailable.

Portability means a supported second OfflineWerk host can rebind the same volume
after identity, ownership, encryption and schema checks. It does not imply
simultaneous writers from two computers. An external disk is not its own backup:
provide backup/export and restore to a second independent device, including
encryption recovery and database validation.

## 5. Data-disk setup and confirmed provisioning

The wizard has separate paths for **use an existing compatible disk**, **import
from an existing disk** and **prepare a disk**. Discovery and previews are read-only.
For preparation, propose GPT plus ext4; offer LUKS2 encryption as an explicit
choice with its boot/unlock and recovery consequences. Unsupported filesystems
require a migration/backup plan, not a promised lossless in-place conversion.

Before formatting, display model, serial or another reliable identifier, size,
partitions, mounts and the exact operation. Require an explicit destructive-action
confirmation tied to this device and a separate privilege authorization. No
countdown, previous generic approval or automatic startup retry substitutes for
that confirmation. A user must be able to cancel before any destructive call.

Use UDisks/polkit through a restricted helper. Bind a short-lived operation plan
to the device's current identity and ancestry, and revalidate it immediately
before execution. Reject the system disk and its ancestors/descendants, active
swap, RAID/LVM members, busy filesystems, changed devices and ambiguous identities.
Do not expose a generic root shell to the web application. Preview must never call
`Format`: UDisks documents that `dry-run-first` may still run after earlier wiping
steps, so it is not a safe simulation of the complete operation. See the
[Block interface](https://storaged.org/doc/udisks2-api/2.10.0/gdbus-org.freedesktop.UDisks2.Block.html)
and [authorization actions](https://storaged.org/doc/udisks2-api/latest/udisks-polkit-actions.html).

After successful preparation, verify the filesystem, create the layout and
identities, establish ownership, register the volume and perform a small verified
write/read check. Resume after failure only from recorded safe stages; never
repeat destructive steps automatically. Safe removal stops jobs, closes database
connections, flushes writes and unmounts. If a reader or writer prevents removal,
identify it instead of forcing an unmount. Physical HDD removal or power loss
remains a failure scenario to test, not something SQLite alone can eliminate.

## 6. Three.js and media implementation plan

Ship a pinned Three.js release with matching addons and all fonts, shaders,
textures, GLB/glTF assets and any decoder/WASM dependencies locally. Validate
models against undeclared external URLs and use a restrictive content policy.
The current [WebGLRenderer requires WebGL 2](https://threejs.org/docs/pages/WebGLRenderer.html);
WebGL 1 support ended with r163. Hardware specifications alone do not prove the
actual Firefox/Mesa setup exposes a working renderer. Test the X270 and each
supported Pi model, including context loss and software-rendering conditions.

Provisional engineering budgets are one active 3D scene, an initial render buffer
around 1280×720, a 30 fps interaction target, roughly 128 MiB of geometry/textures,
and modest 1K/2K textures. These are targets to measure, not hardware results.
Load scenes on demand, use levels of detail, dispose resources and avoid expensive
shadows/postprocessing by default. Every essential operation retains a 2D/text
path and keyboard access. A 3D globe does not implement offline routing; CoMaps
remains the navigation application. Offline route calculation and live positioning
are separate: actual positioning requires a suitable offline-capable GNSS receiver
and tested driver integration. The current [integration notes](INTEGRATION_NOTES.md)
record Linux feature differences and limits of topographic coverage; no globally
complete official topographic map series is established. Whole-world detailed
terrain needs separate licensed elevation data and a separate storage/performance
plan.

OfflineWerk Media indexes supported local files, folder collections and cloud
imports; it stores albums, tags, playlists, history and thumbnails on the HDD.
Include duplicate suggestions without automatic deletion, photo metadata views,
manual corrections, subtitle selection, playback resume and controlled export.
Run metadata probing and thumbnail generation as bounded background jobs. Do not
transcode an entire library on the X270 or require online artwork lookup. VLC's
[privacy information](https://www.videolan.org/privacy/) describes optional network
metadata features; the offline profile must explicitly disable those lookups.

Use native VLC as the dependable full-player path, with validated file IDs,
resolved paths and argument arrays rather than shell commands or arbitrary URLs.
Treat network references inside playlists as unavailable unless separately
enabled. Browser playback is convenient where its actual codec support permits;
file extensions alone do not establish support. Test representative H.264/AAC,
WebM, subtitles, seek and large files on both architectures. Do not promise every
DRM format or smooth 4K/AV1 decoding on the target hardware.

The current attachment/blob endpoint is unsuitable for large video. Add bounded
streaming with authenticated `HEAD`/`Range`, correct `206`/`416` responses and
clean abort on disk loss. HTML media cannot simply attach the current custom API
token header: design a short-lived `HttpOnly`, `SameSite` playback session while
preserving Host/Origin checks and mutation protections. Do not put long-lived
API credentials in playback URLs. See
[HTTP range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests)
and [media format compatibility](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Containers).

## 7. Independent versions and trusted updates

Independently releasable components share a compatibility contract and one safe
update engine. Each application/connector owns its version and feed; this does
not require unrelated implementations of signature checking and recovery.

| Update class | Versioned unit | Installation target | Required separation |
|---|---|---|---|
| Distribution | Debian suite, kernel, firmware, desktop and tested image recipe | SSD | APT trust and system maintenance; release image remains a tested snapshot |
| OfflineWerk core/apps/connectors | Debian package and application manifest | SSD | Own component version, architecture and core/API dependencies |
| Public knowledge/maps/lesson packs | Immutable pack plus content/schema revision | HDD | Content review, licensing and reader compatibility; no executable installer |
| Personal cloud/NAS imports | Provider object revision and local acquisition state | HDD | Account synchronization and retention, never a public software release |

A release manifest records exact versions, hashes, sizes, architectures, minimum
OS/core versions, readable/writable schema ranges, content formats, migrations,
health checks, recovery policy, source/license evidence and security floors.
The distribution pins a tested combination. An application can update without
rebuilding the ISO while its dependencies remain compatible; a new system
library requirement can still require a coordinated system update.

Adopt an established verifier for
[The Update Framework](https://theupdateframework.github.io/specification/latest/),
using the [Debian-packaged implementation](https://packages.debian.org/trixie/python3-tuf)
after compatibility review. Do not invent cryptography or download Python
dependencies on the deployed host. Embed initial trust roots, keep root/recovery
keys offline, separate application and content signing roles, and require
independent release approval for the stable channel. A content signer must not
authorize executable code. Keep highest trusted versions/security floors in
protected host state as well as a coherent recovery record.

An update verifies metadata, clock assumptions, signatures, hashes, lengths,
architecture, dependencies and space before activation. Stage downloads, stop
affected jobs, back up authoritative databases consistently, record transaction
stages, install compatible packages/packs, run health checks and commit activation.
The privileged installer must recheck inputs in protected staging so writable HDD
files cannot change between verification and installation. Interruption resumes
or rolls back from the journal; the previous content generation stays usable.

Expired metadata blocks acceptance of a new update, not use of installed offline
applications and approved content. An offline device with an untrusted clock
cannot prove that a cached signed release is the latest. Handle clock recovery
explicitly; do not disable expiry or anti-replay checks. An authorized recovery
rollback is distinct from accepting an old replayed release and must respect
database compatibility and known-bad version withdrawals.

Retain normal [APT signature verification](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html).
Use [apt-offline](https://manpages.debian.org/trixie/apt-offline/apt-offline.8.en.html)
or a validated equivalent for transported system updates, with the complete
dependency set; its request file is not a publisher signature. GitHub and USB
are transports, not trust authorities. Do not run `git pull` as a production
updater. Existing APT installation is not an atomic A/B operating-system update:
the initial recovery promise is a tested reinstall/rebind procedure and saved
inventories, not an automatic kernel/filesystem rollback. A/B belongs in a later,
separately qualified boot/storage design.

## 8. One repository, releases and distribution identity

Keep source code, component manifests, lock files, migration definitions, review
records and both documentation languages in `mauricehuschke/OfflineWerk`.
Publish project application payloads and legally redistributable public packs
as signed release artifacts, with per-component catalogs and immutable versions.
Never commit personal cloud files, OAuth secrets or a user's database to GitHub.

Introduce explicit component catalogs such as `catalogs/apps/<app-id>.json` and
`catalogs/content/<pack-id>.json`, backed by signed release metadata. The current
source/package/build directories remain the migration starting point; any future
split into app directories must preserve a single build and documentation entry
point. Each app owns its manifest, schema migrations, UI/help and tests; shared
platform code owns the update verifier and job protocol. These catalog paths are
proposals, not existing update endpoints.

GitHub blocks ordinary Git files above 100 MiB. Release assets must be under
2 GiB and releases have an asset-count limit, so an ISO or large content archive
cannot be assumed to fit one asset. Use signed, resumable chunks, preferably
about 1 GiB, with both chunk and complete-artifact hashes and a verified assembler.
Choose release grouping within the documented 1,000-asset limit. See
[large-file limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
and [release limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).
A static download website or object-storage mirror may distribute the same
signed artifacts; the repository remains the project's authoritative catalog.

For third-party world maps, Wikipedia/ZIM and similar collections, the repository
records approved source versions, hashes and acquisition instructions. Mirroring
the actual payload into project releases requires applicable redistribution
rights and an operational size/bandwidth decision. Do not imply that changing a
manifest moves somebody else's entire archive into this GitHub project. Imported
cloud/NAS files always come from the user's configured service.

Branding work includes the distribution display name, boot/menu entries,
installer and first-boot screens, default desktop wallpaper, icons, application
titles, local help, download pages and image filenames. Store editable wallpaper
and icon sources with their licenses; ship finished assets in both images.
Preserve Debian and other upstream attribution, trademark restrictions, package
identities and diagnostic compatibility. Branding must not falsify the base
distribution's identity or erase third-party authorship. PR #2 addresses existing
rename references; it does not complete this broader visual identity work.

## 9. Startup checks and job behavior

Introduce a lightweight boot reconciliation stage: identify the expected data
disk, check mount/encryption/readability, inspect layout and schema compatibility,
and identify interrupted jobs or update transactions. The desktop must remain
available while this runs. Missing or unfamiliar disks are reported, never
formatted. No content writer starts before successful identity and space checks.

User-session workers start after login and required unlocks. Optional unattended
operation needs a separately configured service account, mount and credential
unlock policy; current user services do not establish that capability. Use
persistent timers plus debounced network/mount events and bounded retries. A NAS
reachable on the local network is usable even when the public internet is down;
check the configured destination rather than a universal internet test URL.

Jobs have durable states such as queued, running, paused, blocked by disk,
blocked by authorization, offline, insufficient space, failed and verified.
Persist checkpoints only after local commits. Expired authorization prompts for
renewal in the dashboard and does not open a browser during boot. A previous
successful import remains available while the remote service is unreachable.
Cloud provider-specific behavior is defined in the [cloud plan](CLOUD_PLAN.md).

Begin with one heavy disk-writing job, small bounded network concurrency and
configurable bandwidth. Pause costly indexing during playback or interactive
3D, defer large updates on low battery, and allow explicit scheduling and
metered-network limits. Never delete old personal versions automatically just
to make a failed download turn green. Show quota, retained-history size and the
space required for a safe replacement before starting.

## 10. Hardware and capacity planning

The X270 target has 8 GB RAM, a nominal 128 GB SSD and a nominal 2 TB external
HDD. Those disks provide about 119.2 GiB and 1,862.6 GiB before formatting overhead.
The following are provisional budgets, not measured installed sizes.

| SSD allocation | Planning range |
|---|---|
| Debian desktop and native applications | 18–25 GiB |
| CoMaps and Flatpak runtimes | 6–12 GiB |
| OfflineWerk assets and packaged libraries | 1–2 GiB |
| Protected package/update staging | 5–10 GiB |
| Bounded nonpersonal host logs | 1–2 GiB |
| Free-space target | 30–40 GiB |

Prefer zram initially; any persistent swap needs an explicit data-protection
policy. Measure browser and worker memory under real workloads; an idle dashboard
target below 600 MiB is a provisional goal. Avoid loading all applications or all
3D assets together. A 4 GB Pi can be a qualification candidate, with 8 GB preferred
for richer concurrent use; neither is an acceptance claim before testing.

| HDD allocation example | Budget |
|---|---|
| Active and previous world-map generations | 200 GiB |
| Knowledge and curated instructional content | 500 GiB |
| Cloud files including retained history | 400 GiB |
| Personal media | 300 GiB |
| Databases, thumbnails and indexes | 40 GiB |
| Shared update/import staging | 150 GiB |
| Operational free-space reserve | 150 GiB |
| Total allocation | 1,740 GiB |

An earlier inspected CoMaps manifest listed 1,161 files totaling
100,024,241,944 bytes, approximately 93.15 GiB per world generation; see the
[recorded metadata evidence](../evidence/comaps-manifest-2026-12-01.json). This is a
dated metadata measurement, not a completed world download or a permanent size
guarantee. Active, previous and candidate generations together need roughly
279.5 GiB before additional assets. The example's map and staging budgets must
be enforced together; streaming a replacement does not make staging free.
All knowledge, all personal cloud storage and all video cannot fit an arbitrary
2 TB disk. Offer selectable collections, quotas and a larger-disk migration.
The system SSD is also not a suitable default full-image build workspace;
the existing builder calls for at least 100 GiB free on a separate build host.

## 11. Delivery milestones and acceptance

Editorial rights and medical review start alongside platform work because they
can determine whether a feature is publishable. The sequence below establishes
dependencies and release evidence rather than promising calendar dates.

| Milestone | Concrete deliverable | Acceptance gate |
|---|---|---|
| M0 — Baseline and identity | Merge reviewed rename work, prepare branding assets, document successor contracts and exact supported hardware | Existing behavior preserved; real build and source-license gaps recorded |
| M1 — Application platform | Registry, dashboard, EN/DE controls, database ownership and layout migration | Legacy data preserved, missing HDD handled, search/readiness accurate |
| M2 — Data-disk lifecycle | Provisioning helper, vault, import, safe removal and recovery | Cancellation and system-disk refusal verified; device-change race rejected; restored disk rebinds |
| M3 — Component updates | Signed catalogs, package/content compatibility, recovery journal and USB import | Tampered/replayed/incompatible updates rejected; interrupted migration recovered without lost edits |
| M4 — Everyday applications | Files, knowledge, media library, VLC integration and existing map launchers | Large media seek without full-file buffering; all selected content usable offline |
| M5 — Cloud foundations | Guided Drive/Docs, OneDrive and Synology access with persistent jobs | First import and changes verified; missing authorization/disk/network remain truthful states |
| M6 — Reviewed practical packs | Household preparedness and approved first-aid text/2D curriculum | Rights, qualified review, bilingual equivalence and accessibility signed off |
| M7 — Broader imports | Google Photos export importer, Nextcloud, Dropbox and other supported protocols | Repeated exports, sidecars, duplicates, partial failures and retention verified |
| M8 — Spatial learning | Shared Three.js kit, approved body guide, shelter/knot lessons and panoramas | Hardware budgets measured; context loss and 2D fallback work; each visual reviewed |
| M9 — Public release | Tested PC/Pi images, public download artifacts, corresponding sources and end-user guides | Cold offline boot, installation, restore and release evidence for each claimed target |

Use a tracked acceptance matrix covering these concrete failures and journeys:

- Cold boot with no network, blocked DNS, LAN-only NAS, no previous browser cache
  and no remote assets; launch each installed application and open its help.
- Absent/wrong/read-only/full HDD, USB removal, power interruption and reconnect;
  no writes to the SSD as a substitute and no misleading success indicators.
- Consistent database backup/restore, migration interruption, application rollback
  after new user edits and rebinding the data disk on another supported host.
- Disk-format cancellation, protected-system-device rejection, changed device
  identity, busy storage and authorization failure, first using disposable images.
- Invalid signature/hash/length, wrong architecture, incompatible schemas,
  expired metadata, incorrect clock, revoked versions and incomplete USB bundles.
- Large cloud files, unsupported Workspace exports, provider pagination, rate
  limits, revoked tokens, deletion tombstones and repeated Photos export imports.
- Large video seek and pause/resume, subtitles, offline VLC startup, bounded
  thumbnails, unsupported codecs, 3D context loss and essential 2D accessibility.
- Clinical/editorial approval, source/license notices, EN/DE parity, emergency
  navigation usability and known-harmful content withdrawal.
- Actual BIOS/UEFI PC installation and supported Pi cold boots, including target
  graphics, storage, power behavior and complete offline recovery.

Record exact artifacts, hardware, evidence and limitations. Unit tests, a package
build or a rendered screenshot cannot replace these acceptance results.

## 12. Defaults and decisions still needing evidence

Proceed with a Debian-based single repository, independent component versions,
HDD-owned data, accessible 2D first, optional local Three.js, native VLC/CoMaps,
one-way cloud acquisition and explicit formatting consent. None requires a new
Debian fork or cloud infrastructure to use the installed system offline.

Before the corresponding release, resolve responsible clinical reviewers and
content rights, supported OAuth client ownership/verification, hosting of large
redistributable artifacts, actual Pi memory/GPU baselines and encryption recovery.
Keep the SSD emergency copy opt-in and defer automatic OS A/B rollback, unrestricted
plugin execution and whole-world detailed 3D terrain until separately justified.
The plan is complete enough to split into implementation work; those publication
and hardware gates remain visible instead of being treated as completed work.
