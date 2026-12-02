# OfflineWerk implementation and distribution validation

English | [Deutsch](VALIDATION.de.md)

Validation update: **December 2, 2026**. This record covers the M1–M10
implementation, local application tests, browser tests and package verification.
The image targets remain `pc-amd64` and `raspberrypi-arm64` for Pi 4 Model B and
Pi 5. No complete operating system image was built, booted or installed on a
physical target in this environment. A passing software test is not hardware
qualification or permission to publish an installable release.

## Current milestone checks

**Integrated M10 Python suite: 549 tests passed, with no skips**, for version
0.2.1. Portable PowerShell 7.6.10 ran the launcher tests on Linux, including those
previously skipped in M9. This does not establish Windows or Docker Desktop
execution. The historical M9 result was 446 discovered, 442 passed and 4 skipped;
the 166-test result below also belongs to its earlier baseline. The current
documentation check covers **43 maintained English/German pairs**.

After the complete test run, the current main branch’s three previously reviewed
planning pairs and their build-guide links were retained in an additive merge
through M0–M10. Application, runtime and test bytes remain unchanged. The
single packaging fix in `scripts/build-components.py` includes the source tree
under `usr/share/doc/offlinewerk/src` so the historical planning documents’
local source links also work in the installed documentation. The
documentation/package build gate was rerun for that combined source tree.

| Area | Checks actually exercised |
| --- | --- |
| Application state and volume boundaries | Real temporary SQLite databases, separate app ownership, revision conflicts, backups, interrupted layout migration, preserved old files, missing/wrong/replaced volume refusal and second-host rebinding with injected device identities |
| Credential vault and storage workflows | Actual encryption/decryption, wrong passphrase and tamper refusal, session expiry and private temporary credential cleanup; controlled provisioning/recovery failure paths |
| Independent component updates | Real Ed25519 signatures, role/scope/revocation checks, payload hashes, compatibility and replay gates, interrupted activation and preservation of personal databases with local fixtures |
| Media and files | Actual small Pillow/FFmpeg fixtures, local indexing and thumbnails, HTTP byte ranges, streaming refusal after volume loss, private-path refusal, browser playback/seek, resume state and playlists |
| Cloud2OfflineWerk | Saved connection persistence and controlled first/incremental-sync, queue, cancellation and recovery paths; no real cloud account was authorized |
| Interactive guides | Installation of bundled bilingual practice lessons, saved progress and notes, local search and refusal of clinical content without the required independent approvals |
| Photo imports | Actual local ZIP/TAR fixtures and a browser-driven Takeout ZIP import, preserved metadata, multipart completeness checks, repeat-import behavior and unsafe archive refusal |
| Dashboard | Real Chromium against the local Python HTTP server and SQLite; the detailed scope is below |
| Three.js | Real Chromium WebGL 2 drawing with the SwiftShader software renderer, resource budgets, context loss/restoration and complete text/2D alternatives; the detailed scope is below |
| Release evidence | Real encrypted Ed25519 key generation, signing and CLI verification; bundle/source/metadata tampering, malformed trust, scope, revocation, missing hardware candidates, fixture/VM environment refusal, source blockers and concurrent file changes |
| Separate Debian packages | Actual rootless builds produced all 17 `.deb` artifacts. Complete extraction, disjoint file ownership, wrappers/dependencies, CLI startup, real installed-manifest checking and byte-identical repeat builds passed. Runtime inventory accepted all 17 packages and 12 views using a private dpkg status fixture; no host installation |

The source-level storage tests use temporary directories and explicitly injected
mount, UUID and device information. Hardware and privileged operations are
controlled test boundaries. Real SQLite, encryption, file hashing, local HTTP,
archive parsing and the browser execute within those boundaries. Graphical
native application launches in HTTP tests are intercepted; this does not test
VLC on a target machine, a real USB/LUKS operation or a completed provider login.

## Existing-installation update acceptance

The new [maintenance interface](MAINTENANCE.md) supports automatic checks,
optional downloads/content activation and administrator-authorized code
installation. Tests cover cumulative catalogs, skipped releases, saved policies,
retries, signatures, exact artifact/source bytes, publication races and interrupted
uploads. Code replacement drains active requests, pauses application APIs and
locks the vault. New-login worker observations and fixed restart/recovery actions
are tested. GitHub writes and systemd/polkit are explicit controlled boundaries;
no actual graphical-session update, logout or power-loss recovery is claimed.

Three actual isolated APT-solver tests checked Debian 13/security selection and
exclusion of OfflineWerk/next-release packages. Modeled native installations cover
exact versions, stale plans, failed indexes and post-install verification. Real
HTTP tests protect their routes. Image tests actually extract packages and bind
public-key enrollment to image receipts. Read-only SQLite/HTTP observations omit
personal file contents, session tokens and personal swap paths.

A separate audit built 17 version-0.2.1 packages and three nonclinical data packs,
signed a first cumulative catalog with a temporary test key and completed a
publisher dry run. The unchanged M9 verifier accepted the catalog for amd64 and
arm64; publisher/image public-policy formats matched. This audit preceded final
runtime integration; the complete suite subsequently tested the integrated code.
No production signing key was created or enrolled.

The [publishing workflow](maintainers/PUBLISHING.md) requires the
[real Debian lifecycle container](maintainers/ACCEPTANCE.md): install an older
package set, upgrade through its installed signed updater, restart the backend,
retain personal state/content and remove packages without removing personal data.
This environment has no Docker engine for that run. Orchestration and receipt
binding tests passed; the actual lifecycle remains **not run**. An unavailable
or failed gate blocks publication, including the workflow dry run.

## Executed browser checks

The [dashboard harness](../tests/dashboard_smoke.cjs) ran with an actual local
Chromium executable and the application server. It exercised preparing app data,
saving/reloading records, search, literal rendering of hostile-looking text,
vault create/lock/unlock, empty update-trust gating, all 17 declared component versions, saved cloud connections,
practice-guide installation and persistent notes/checklists, first-aid approval
status and the schematic body view. It also imported a synthetic Takeout ZIP,
played and sought through a generated audio file, restored playback position and
playlists, opened a literal text preview, switched English/German and checked a
390-pixel mobile viewport for horizontal overflow. Requests outside the local
server were intercepted and refused; the run observed none and no page errors.
A separate UI-only policy-loss fixture verified that password fields disappear;
backend tests independently verified that unsafe memory blocks secret access and locks the vault.

The M10 dashboard run additionally checked the stable/24-hour default, saved and
reloaded a different channel/mode/interval through the actual API, displayed
native maintenance and downloaded an actual local observation report as JSON.
The source checkout correctly failed installed-system acceptance; the report
kept release/hardware acceptance false and contained no session token. No native
installation or provider authorization was performed by this browser run.

The [3D harness](../tests/scene3d_smoke.cjs) performed real WebGL 2 draws for
`body-orientation`, `shelter-frame`, `knot-overhand` and `panorama-grid`. It checked
keyboard interaction and both languages, no continuous rendering while idle,
coalesced input updates, one active renderer, resource disposal, actual WebGL
context loss/restoration, and behavior when WebGL 2 is unavailable. A real local
image was converted into the bounded panorama derivative and displayed as both
a 3D panorama and a flat fallback image. It checked mobile layout and observed no
external requests or page errors.

The measured procedural scenes used 17/10/4/2 draw calls and
1,652/180/3,072/960 triangles respectively. The panorama derivative used one
2,048 × 1,024 texture. The harness asserted ceilings of 64 draw calls,
30,000 triangles and 921,600 canvas pixels, a pixel ratio of 1, disabled
antialiasing and release of geometries, materials and textures. These results
establish software behavior in Chromium with SwiftShader. They do not establish
X270 or Raspberry Pi GPU support, hardware acceleration, driver stability,
thermal behavior or target-device frame rates. The body model is schematic
orientation material and has no clinical approval.

The earlier statement that no executable browser was available is superseded by
these runs. Native Firefox as shipped in the image still needs its own target
acceptance; a Chromium run does not cover every browser or graphics stack.

## Build, source and release boundaries

The build exporter requires installed component manifests and source/memory
policy receipts. Export tests use explicitly nonbootable format fixtures,
calculate real hashes and render local English/German documentation. They test
the exporter, not an installed Debian system. Image-configuration receipts must
continue to state that runtime and physical hardware validation were not
performed. In particular, receipt presence does not demonstrate the actual
installed machine's swap, hibernation or core-dump behavior.

`metadata/source-closure.json` records source status and explicit blockers.
Without verified corresponding source intake for the pinned Flatpak app,
runtimes and Three.js, the exported bundle remains blocked. A source artifact's
hash or an exact component identity does not establish semantic license/source
completeness. An accountable review of those artifacts is still required.

The [release-evidence verifier](maintainers/RELEASE_EVIDENCE.md) binds reviewer
attestations to the exact image, full bundle, source/metadata bytes and reviewed
hardware profile. Its templates start as `not-run`. The production release trust
policy has no reviewer keys; test keys are never enrolled there. Synthetic
positive test records explicitly identify themselves as fixtures. The verifier
can check the integrity and authority of a statement, but cannot prove that a
person ran a physical test. It does not promote an image or publish a release;
`hardware_execution_verified`, `public_release_approved` and
`promotion_performed` remain false even when its attestation gate passes.

## Historical baseline: documentation and Docker work

The earlier `feat/debian-offline-stack` documentation run recorded **166 Python
tests passed with no skips**, **16 English/German pairs** and a real build of
`offlinewerk_0.1.0_all.deb`. These are historical results for that source state.
They do not describe the size of today's suite, the number of current guides or
the current split package layout. The original
[language evidence](evidence/documentation-languages-2026-12-01.json) is retained
unchanged so that its scope remains visible.

That run also checked byte-identical repeat builds, the extracted CLI wrapper,
PC/Pi/CoMaps plan commands, systemd and JavaScript syntax, local server guards,
real kernel file locks and OpenSSL signature verification. Its export check
rendered two download pages and six HTML user guides with official
Python-Markdown 3.7, plus the corresponding Markdown copies and source notices.
The documents came from nonbootable test exports, not an installation image.

The earlier [Docker evidence](evidence/docker-build-2026-12-01.json) retains its
own 159-test baseline. Official Compose v2.39.4 resolved the real configuration
without a daemon. Portable PowerShell 7.6.10 ran on Linux; 12 Bash and four
PowerShell launcher tests captured Docker invocations. Ten container workflow
and six loop-device tests exercised simulated privileged/failure paths. These
checks did not run Docker Engine, Docker Desktop/WSL 2, Windows PowerShell 5.1
or a privileged container build. The implemented mount/loop/nspawn probe remains
a separate execution requirement on a suitable builder.

## Historical world-map metadata verification

The earlier actual adapter probe confirmed the signed CoMaps world manifest with
**1,161 unique files** and **100,024,241,944 bytes**. It fetched and verified
metadata, not the complete map packages. Its mount information came from an
explicit test double; production volume checks were not disabled. Later map
editions may differ in count and size. Eight pinned app/runtime commit objects
and their official OpenPGP signatures were checked across both architectures;
that is not evidence of a complete Flatpak installation or offline navigation.

## Documentation maintenance

English remains the default, with maintained German `*.de.md` counterparts.
Each changed pair is reviewed together for meaning, commands, limitations and
navigation before its hashes are recorded. The documentation checker finds
missing counterparts, local link/heading errors and changes since review; it
cannot prove translation quality. The old 16-pair figure above is intentionally
not reused as a current inventory. Exported HTML and packaged user guides also
need to remain readable without network access.

## Acceptance still outstanding

- The actual Docker package lifecycle and live GitHub publishing workflow,
  followed by desktop polkit/systemd update, logout and recovery tests. The
  publisher must complete the one-time production signing setup.
- A complete Debian Live ISO build and native arm64 Pi image build using a
  suitable builder; actual Docker image build and privileged container probe.
- Actual Flatpak pulls and application/runtime deployment in the resulting
  image, together with complete corresponding sources and their review.
- Boot and installation of the exact image using BIOS/UEFI and the intended
  Secure Boot configuration, plus first boot on Pi 4 B and Pi 5.
- Physical X270/Pi checks for graphics, input, USB enclosures, encrypted drives,
  unplug/remount, power loss, suspend, memory/swap policy and recovery onto a
  second physical host. The current hardware profile remains unqualified.
- Native Firefox and VLC behavior, actual codecs, local media performance and
  Three.js/WebGL behavior on each target's real GPU/driver stack.
- Complete world-map and large knowledge downloads, followed by offline CoMaps
  rendering, search, routing, contours, GNSS and speech on the target device.
- Real cloud/NAS authorization, selected personal file exports and incremental
  jobs against live providers; a saved fixture connection is not a successful
  account sync or a provider-wide completeness claim.
- Independently approved clinical material, translation and legal/editorial
  review. Practice lessons and schematic body orientation do not provide this.
- Real accountable release/hardware reviewer attestations and an independently
  approved trust policy. No public release approval has been created.
- GitHub Actions and the intended public download delivery path were not
  exercised for this record.

## Evidence and next steps

- [Update an installed system](MAINTENANCE.md)
- [Installation observations and real package lifecycle](maintainers/ACCEPTANCE.md)
- [Publish signed app and data updates](maintainers/PUBLISHING.md)
- [Build and download package](maintainers/BUILD.md)
- [Docker build environment](maintainers/DOCKER_BUILD.md)
- [Raspberry Pi build](maintainers/RASPBERRY_PI.md)
- [Hardware acceptance cases](maintainers/HARDWARE_ACCEPTANCE.md)
- [Release evidence workflow](maintainers/RELEASE_EVIDENCE.md)
- [3D guides and their limits](3D_GUIDES.md)
- [CoMaps profiles, sources and build verification](maintainers/COMAPS_BUILD.md)
- [Flathub metadata verification](evidence/comaps-multiarch-2026-12-01.json)
- [World manifest and OpenSSL verification](evidence/comaps-manifest-2026-12-01.json)
- [Actual adapter world-plan evidence](evidence/comaps-adapter-plan-2026-12-01.json)
- [Release acceptance requirements](RELEASE_GATES.md)

Large images, map/knowledge archives, personal files and private keys do not
belong in this repository. Disposable test images are never offered as
installable downloads.
