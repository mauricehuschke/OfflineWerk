# OfflineWerk distribution validation record

English | [Deutsch](VALIDATION.de.md)

Verification date: **December 1, 2026**. Build targets: `pc-amd64` and
`raspberrypi-arm64` for Pi 4 Model B and Pi 5. This report covers source and
package checks. No complete operating system image was built, booted, or
installed on a target device in this environment.

## Checks actually performed

| Check | Result |
| --- | --- |
| Complete Python test suite | **166 tests passed**, with no skipped tests in the documented run |
| `scripts/check-build.sh` | Shell syntax and nine package/startup checks passed |
| Debian package build without root | `offlinewerk_0.1.0_all.deb` was actually produced |
| Two package builds from the same source tree | Byte-identical in the package test |
| Actual CLI wrapper extracted from the package | Help output and import chain work |
| Complete PC and Pi build commands with `--plan` | Actually executed; no files, downloads, or privileged changes |
| Pi board plan and both CoMaps architecture plans | Actually executed, without installation |
| Docker Compose configuration | Actually resolved with official Compose v2.39.4: PC, Pi, and a fixed builder image ID; no daemon connection |
| Bash and PowerShell launchers | Both plan commands actually executed; 12 Bash and 4 PowerShell tests with captured Docker calls passed |
| Container workflow and loop allocator | 10 workflow/failure-path tests and 6 kernel API/device identity tests passed; privileged operations simulated |
| Download export | Checked using explicitly non-bootable format fixtures in a temporary test directory; real SHA256 values calculated |
| HTML user guides | Actually rendered in English and German with official Python-Markdown 3.7; local links, heading anchors and language attributes checked |
| Paired documentation | 15 existing guides and the project instructions available in both languages; pair hashes and local navigation checked |
| JavaScript syntax | Main interface, raster map viewer, and browser harness checked successfully |
| systemd unit syntax | User units and Pi first-boot unit checked; only the executable path was adjusted for the local existence check |
| Local HTTP server | Authentication, Host/Origin checks, file access, and new setup actions verified |
| Real kernel file locks | Concurrent data jobs excluded |
| Actual OpenSSL Ed25519 verification | Valid signature accepted; tampered data rejected |
| Flathub metadata for both architectures | Eight specific app/runtime commit objects and official OpenPGP signatures verified |
| Embedded CoMaps metadata | Hash chain verified through to application version, map catalog, and build manifest |
| Raspberry Pi base reference | Official archive path, SHA256, `.info`, and pi-gen revision checked against small original metadata files |

The 166 tests comprise 16 HTTP/launcher tests, 5 APT source tests,
9 package/startup tests, 12 CoMaps installer/architecture tests, 24 content/cloud
tests, 10 distribution/export tests, 6 navigation tests, 11 Pi build/first-boot
tests, 15 storage tests, 19 world map tests, 10 container workflow tests,
16 Docker launcher tests, 6 loop allocator tests, and 7 documentation tests.

Python-Markdown 3.7 from its official source tag was used for local export
verification. On the Debian 13 build host, `python3-markdown` supplies the
library; the manually triggered CI workflow installs that package as well.
No validation dependency was introduced into the runtime package.

For the Docker extension, official portable Compose and PowerShell executables
were used outside the project and verified against their published SHA256
values. PowerShell 7.6.10 actually ran on Debian 13. The launcher tests capture
arguments, context selection, architecture boundaries, and failure codes using
a purpose-built Docker test executable. They do not establish that a Docker
Engine, Windows PowerShell 5.1, or Docker Desktop on Windows works. The Compose
check resolves the actual YAML with Compose; it requires no daemon. The
container probe for mounts, filesystems, loop devices, and nspawn is implemented,
but was not run here because no engine is available.

## English and German documentation

The existing 15 guides now use English by default and have maintained German
copies named `*.de.md`. The project instructions follow the same convention,
for a total of 16 pairs. Original commands, paths, hashes, validation limits and
actual German interface labels were retained. Language links and translated
heading links were checked against the actual files.

The exporter actually rendered two download pages and six HTML user guides,
with six corresponding Markdown copies and two source notices. The export test
checked local links, language attributes and generated checksums using an
explicitly non-bootable temporary format fixture. The real Debian package was
built and extracted with both documentation languages; repeated builds remained
byte-identical. Source archive checks include the German README and project
instructions. This was document and package verification, not an image build.

The documentation checker detects missing counterparts, broken local links and
changes since the last recorded pair review. Its hashes do not prove semantic
equivalence; reviewing both texts remains required. The Docker evidence file
retains its earlier 159-test result; the complete run after this documentation
change passed 166 tests. See the [language verification record](evidence/documentation-languages-2026-12-01.json).

## Key failure paths tested

- Missing, incorrect, read-only, or replaced drives; symbolic links, path traversal,
  and an insufficient free-space reserve.
- Interrupted and corrupted downloads, invalid resume ranges, an incomplete
  world archive, and failed atomic activation.
- Incorrect architecture, mismatched runtime commits, a modified repository
  descriptor, and a tampered embedded source manifest.
- Existing build data is preserved. Working directories inside the included
  source directories, overlapping output directories, and symbolic-link paths
  are rejected. An error message or a missing image is not turned into a release.
- Export requires matching installation receipts, complete and exact APT source
  evidence, and source archives that actually exist. Hardware tests are not
  marked as performed even when export succeeds.
- Pi partition layout and boundaries, native architecture, removal of image
  identities, and creation of a personal user account without a default password.
- First-user names are checked against existing user accounts and groups. If
  account creation is interrupted after reserving a group of the same name,
  another name can be chosen; login is not permanently blocked.
- Docker launchers reject remote daemons, Windows containers, incorrect native
  architectures, and incompatible builder images. Failure codes are preserved;
  existing output and working volumes are not overwritten.
- The container workflow separates prerequisite checks from image building,
  copies sources into its own Linux working tree, and reports missing export
  artifacts as errors. Loop management verifies kernel device identities and
  preserves other mappings even during a simulated allocation race.
- Disk management can be requested before binding a drive; cloud sign-in requires
  the data drive. Foreign websites and additional command arguments are rejected
  before an application is started.

Storage and hardware information is deliberately injected in the source-level
tests. Launches of graphical applications are intercepted in the HTTP tests.
This is not a physical USB/LUKS test or an actually completed cloud sign-in dialog.

## Verification of real world archive metadata

The actual adapter probe performed earlier confirmed the signed CoMaps world
manifest with **1,161 unique files** and **100,024,241,944 bytes**.
Only metadata was downloaded and verified, not complete map packages. The probe's
mount information came from an explicitly identified test double; production
rules were not disabled. Later releases may have different sizes.

## Still outstanding

- The first complete Debian Live ISO build and native arm64 Pi image build.
  This environment has no usable root/build toolchain and only about 17 GiB of
  free space; the complete builder requires at least 100 GiB.
- An actual Docker builder image build and privileged container run, including
  the small mount/loop/nspawn probe. No Docker Engine is available here.
  Docker Desktop/WSL 2 and Windows PowerShell 5.1 are not covered by this Linux
  verification.
- Actual Flatpak pulls and deployment of all applications/runtimes in the image.
- Booting and installing the specific ISO using BIOS/UEFI and Secure Boot,
  plus the first boot on Pi 4 B and Pi 5.
- A graphical end-to-end/Playwright run. No executable browser is available here;
  the earlier Chromium download failed with HTTP 403.
- Complete world map and large knowledge archive downloads; CoMaps rendering,
  search, routing, contour lines, GNSS, and speech output without a network on
  the target hardware.
- Actual cloud sign-in, personal file exports, and restoration onto a second
  physical drive.
- Complete corresponding source for the bundled Flatpak application and its
  runtimes. The specific findings are documented in the CoMaps build guide;
  `release.json` explicitly does not constitute approval for a public release.
- GitHub Actions was not run for this report.

## Evidence and next acceptance tests

- [Build and download package](maintainers/BUILD.md)
- [Docker build environment](maintainers/DOCKER_BUILD.md)
- [Docker/Compose/PowerShell verification evidence](evidence/docker-build-2026-12-01.json)
- [Raspberry Pi build](maintainers/RASPBERRY_PI.md)
- [CoMaps profiles, sources, and build verification](maintainers/COMAPS_BUILD.md)
- [Flathub metadata verification across architectures](evidence/comaps-multiarch-2026-12-01.json)
- [Independent world manifest and OpenSSL verification](evidence/comaps-manifest-2026-12-01.json)
- [World plan verification with the actual adapter](evidence/comaps-adapter-plan-2026-12-01.json)
- [Acceptance requirements](RELEASE_GATES.md)

Large binary images, map/knowledge archives, and private cloud files do not
belong in this repository. The tests do not create placeholder images that are
presented as installable downloads.
