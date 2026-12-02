# Release approval and evidence of offline operation

English | [Deutsch](RELEASE_GATES.de.md)

A successful automated check establishes only what it tested. It does not
confirm working hardware, complete cartographic coverage, or a completed backup.
Missing evidence is never presented as completed work.

## Current claims

- Source code, 17 independently versioned component packages, and PC/Pi build recipes are available.
- Automated tests exercise critical failure and transaction paths using real
  files, file locks, and HTTP sockets, together with deliberately injected device
  and network failures.
- The CoMaps world manifest signature has been checked against actual published metadata.
- A complete world archive has **not been downloaded** in this development environment.
- Real Chromium browser tests have exercised the dashboard, media, guided cloud
  setup, local 3D views, language switching and mobile layouts against the local
  test backend. Their screenshots and revision-specific results are development
  evidence. This does not qualify the shipped Firefox desktop or physical hardware.
- No complete ISO, installation, Secure Boot, or X270 test has been performed.

Current test results are documented in the commit or PR. A manually triggered
CI workflow is prepared; only an actual run produces a CI status.

## Before the first system release

| Gate | Procedure | Success criterion |
|---|---|---|
| Package | Install, upgrade, and remove the package in a fresh Debian 13 VM | Interface and services work; removal does not delete HDD data |
| Independent components | Upgrade the full 0.1.x package to all 17 split packages, then update one app and one engine through signed bundles | No conflicting file ownership; actual dpkg versions, dependencies, app databases and rollback boundaries agree |
| Sources | Verify exact own, APT, Flatpak and Three.js source artifacts and review licences/build instructions | Source closure is complete for the offered bytes; no URL-only or missing-source exemption |
| Private memory | Cold-boot the installed target and inspect swap, zram backing, resume, crash dumps and managed process limits | The running guard passes; introducing persistent swap blocks private operations and locks the vault |
| ISO | Build in a dedicated VM; boot UEFI, Secure Boot, and legacy modes separately | Every intended boot path and installer demonstrably works |
| SSD/HDD separation | Trace application profiles, caches, downloads, and personal files | Managed user data is stored on the HDD; the SSD holds the OS, applications, and host binding |
| Missing HDD | Cold-boot without the HDD, then mount the correct and an incorrect HDD | The OS starts; data jobs do not write to the SSD; incorrect identities are rejected |
| Data integrity | Interrupt a download, supply an incorrect hash, and fall below the free-space reserve | The previous active version remains unchanged; the error is visible |
| Power loss | Cut power during staging and activation, using only an expendable test drive | After a filesystem check, the old or new state is consistent; partial content is never reported as complete |
| Hardware | Use the X270 with its actual USB enclosure, battery, and Wi-Fi hardware | Cold boot, graphics, USB, suspend/resume, and battery behavior are usable |
| Moving data | Attach the HDD to a second Debian computer | Identity and content are preserved; suitable applications are installed on the new host |
| Offline operation | Disconnect both the internet and the home network, then reboot | No externally hosted fonts, maps, search indexes, or license checks are required |

## Additional gates for the complete world archive

1. Every file in the signed region manifest is present and its size and hash
   have been verified; `World` and `WorldCoasts` are included; no regions are missing.
2. Download the complete world generation, then cold-boot the hardware without a network.
3. Open stored regions in at least Europe, Africa, Asia, North and South America,
   and Oceania; zoom in and search for a known place.
4. Calculate walking, cycling, and driving routes entirely offline. Test suitable
   local and cross-border journeys. Extremely long routes or routes between
   unconnected continents are not useful completeness tests.
5. Check topography in several mountain regions: contour lines, elevation values,
   outdoor-style rendering, and route elevation profiles where available.
6. Test the GNSS receiver offline: a real fix, movement, and recalculation without
   Wi-Fi positioning. Document text and speech output in the Linux version
   separately; a mobile feature does not automatically apply to Linux.
7. Download a new world generation, verify use of the old collection during the
   download, activate the complete new generation, and roll back to the previous one.
8. An update with a missing individual file must not report the world collection
   as complete. The free-space reserve and remaining HDD capacity must be visible.

“Complete world archive” means complete relative to this approved provider
catalog. It does not supply missing OSM objects, local closures, gaps in elevation
sources, or unavailable platform features.

## Knowledge, personal files, and recovery

- Download a real large ZIM; use search and read several articles with images without internet access.
- Test the cloud provider with representative file types. Pay particular attention
  to cloud office documents, shared folders, photo metadata, and encrypted areas.
- Check local files after remote changes and deletions. Copy a previous version
  back into a separate working directory.
- Create an independent second backup and restore it onto another physical drive.
  Until this is done, there is only one physical copy.
- Check offline installation and recovery media for completeness, including the
  required CoMaps/runtime bundles and matching system packages. The presence of
  `recovery/` alone does not demonstrate recoverability.

## Running automated checks

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
bash scripts/check-build.sh
node --check src/offlinewerk/static/app.js
node --check src/offlinewerk/static/map.js
bash scripts/build-deb.sh dist
```

The [release-evidence verifier](maintainers/RELEASE_EVIDENCE.md) binds scoped
reviewer signatures and supporting files to the exact final image, packages,
sources and metadata. Its default trust store is empty; templates remain
not-run. A source or browser test cannot satisfy the required physical checks.

The optional browser smoke test at `tests/ui_smoke.cjs` requires a real
Playwright/Chromium installation on the test host. It uses a controlled API
harness and therefore does not replace an end-to-end test of the actual HDD,
backend, and desktop applications either.
