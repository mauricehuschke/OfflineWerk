# World maps, offline routing, and outdoor views

English | [Deutsch](WORLD_MAPS.de.md)

## What this component provides

The world map adapter downloads **every unique map region from the signed CoMaps manifest**, including `World.mwm` and `WorldCoasts.mwm`. The two World files alone are only overview maps. The regional MWM files contain the detailed map data and the search and routing information used by CoMaps. The adapter does not generate its own planet-wide routing graphs on the X270 and does not bulk-download tiles from public OSM raster tile servers.

CoMaps is the selected mapping application. The official application describes offline search, offline route calculation for walking, cycling, and driving, and an outdoor mode with paths, water sources, peaks, and contour lines. The Linux interface does not yet have the full feature set of the mobile versions. A complete data collection, actual map display, a cross-border route, and, where required, continuous GNSS navigation are separate acceptance tests.

**“Complete” here means complete relative to the selected published manifest.** It does not mean every road and hiking trail on Earth is recorded, contour lines have the same resolution everywhere, there is an additional global elevation raster, polar coverage is guaranteed, or satellite imagery is included. Data quality, contour resolution, and routing capabilities depend on the region, OSM coverage, and CoMaps edition. Additional files do not automatically make it possible to calculate a route across disconnected transport networks or an ocean.

## Provider data actually verified

On **1 December 2026**, only small provider metadata files were retrieved and checked with the implemented adapter. No world map archive was downloaded in the development environment.

| Property | Observed value |
|---|---|
| Verified application release | CoMaps `v2026.11.07-16` |
| Corresponding Git commit | `fd11cc6f2256443d4d69112a3c22299d4e0664ce` |
| Fixed map series | `2026.10.27` |
| Minimum map version required by the application | `261105` |
| Current edition of this series reported by the metadata server | `261122` |
| Manifest entries containing files | 1,166 |
| Unique filenames after deduplication | **1,161** |
| Exact total size of the unique files | **100,024,241,944 bytes**, approximately **93.15 GiB** |
| SHA-256 of the verified raw manifest | `b066572f0fd8ad9caa93d8930935c113f4d46cb470a3974d73be327ccb948c56` |

Five territorial IDs appear in more than one place in the country tree. The adapter downloads each identical file once and rejects conflicting information for the same ID. The sizes above are a snapshot. For a later provider release, `world plan` recalculates the exact total from the signed manifest.

The 2 TB HDD has ample capacity in principle, provided the rest of the collection leaves enough space. An update retains the complete active generation and additionally needs the new generation plus **20 GiB of free reserve space**. Other older generations are not deleted automatically. For two editions of approximately this size, allow about 206 GiB including the reserve; knowledge archives, personal files, cloud versions, and application profiles need additional space.

## Workflow

```bash
offlinewerk world plan
offlinewerk world status
offlinewerk world update
offlinewerk world status
offlinewerk app navigation
```

`plan` downloads the metadata directory for **exactly the map series specified in the installed release profile**. It then downloads and verifies `countries.txt` and its Ed25519 signature. A confirmed plan is stored on the HDD at `state/world-plan.json`. It contains the file list, file count, exact total size, version number, and integrity information.

`update` uses this saved plan. It does not silently switch to another edition that has since been published, and it does not select a subset of regions. For a new edition, run `plan` again first. A plan older than the minimum map date bundled with the application is rejected, as is a different map series. A new map series requires a newly verified application profile.

The HDD can also be prepared before the CoMaps runtime is installed. A successfully downloaded collection is marked ready only when the separately installed application and its runtimes match the approved profile. The runtime check must query the actual Flatpak commits; an outdated installation receipt alone is not sufficient.

A rollback uses the complete previous generation:

```bash
offlinewerk world rollback
```

Before rolling back, every file is checked against the published SHA-1 and the locally calculated, stored SHA-256. For about 100 GB on an HDD, this can take a while. Rollback therefore runs as a background job in the web interface. An old generation that predates the minimum map date of the currently approved application cannot be activated.

## Integrity and interruptions

The chain of trust uses an Ed25519 key published in the verified source revision. `countries.txt.sig` is a 64-byte signature. Debian OpenSSL verifies this signature before accepting a manifest; temporary verification files are stored on the HDD. The signed manifest supplies the exact byte count and a Base64-encoded SHA-1 digest for each map. The adapter verifies both in full and also calculates its own SHA-256 for subsequent local checks.

The locally calculated SHA-256 is **not presented as a SHA-256 published by the provider**. Provider verification relies on the signed SHA-1 manifest. The additional SHA-256 records the locally verified bytes and is used for later integrity checks.

Downloads run sequentially and do not require the entire map collection to fit in RAM. An interrupted download remains on the HDD as a `.part` file. Resuming accepts only a consistent HTTP range and a size that matches the signed manifest; the whole file is then verified. Partial download files that have reached their full size but are corrupt are moved to `staging/comaps-rejected/`. They remain there for traceable manual cleanup and never become part of an active generation.

Only when **all** unique manifest files are present and verified is the candidate directory moved into the snapshot area. An atomically replaced state file at `state/world.json` determines the active generation. Network errors, an incorrect checksum, a full HDD, or a failed state commit leave the previous active generation in place. A directory that has been fully written but not yet activated can be verified again and adopted on the next attempt.

`status` checks the small metadata files for consistency: manifest identity and hash, signature evidence, a complete file list with published hashes, totals, and local SHA-256 formats. It also checks that the active files exist and have the expected sizes. It does not reread 100 GB on every UI poll. Full file checks take place during download, when `update` processes an already existing generation, and before `rollback`. A known failed integrity check of the active generation prevents it from being marked ready.

## Separating the SSD and HDD

| Location | Content |
|---|---|
| SSD: `/usr/share/offlinewerk/profiles/comaps.json` | Verified application, runtime, key, and map series requirements |
| SSD: `/var/lib/offlinewerk/comaps-installed.json` | Installation receipt, no maps |
| SSD: system-wide Flatpak installation | CoMaps application and pinned runtimes |
| HDD: `maps/comaps/plans/<Generation>/` | Verified raw manifest and signature |
| HDD: `staging/comaps/<Generation>/` | Incomplete candidate generation |
| HDD: `staging/comaps-rejected/` | Rejected partial files |
| HDD: `maps/comaps/snapshots/<Generation>/` | Complete generation with `.mwm` files in a flat directory, `countries.txt`, `countries.txt.sig`, and `verification.json` |
| HDD: `state/world*.json` | Plan, progress, activation, and error state |
| HDD: separate CoMaps profile | Settings, bookmarks, tracks, indexes, and links created by the launcher |

CoMaps must have **read-only** access to the snapshot area. Its own file manager can delete older country versions, so a shared writable directory containing all manager generations must not be passed to the application as its data path.

Instead, the launcher uses a separate writable profile path on the HDD. Within that profile's numeric map version directory, individual `.mwm` symlinks point to the active generation shared as read-only. Linux file discovery in the verified CoMaps source revision follows these file symlinks. The profile folder itself remains writable so that the application can create additional indexes alongside the maps. Settings are placed on the HDD through the XDG paths, and the map/bookmark workspace through `MWM_WRITABLE_DIR`. Protection must be enforced through Flatpak permissions; file mode 0400 alone does not prevent deliberate changes by the file owner.

## Status for the CLI and interface

`ready` is true only when there is a complete active generation, valid metadata, and a matching runtime actually installed. It does not replace practical acceptance testing of map display, navigation, or GNSS integration.

- `file_count`, `count`, `missing_count`, `total_bytes`, `present_bytes`, and `missing_bytes` refer to the active generation. If no generation is active yet, the starting point is the planned collection size and zero active files.
- `downloaded_count` and `downloaded_bytes` describe fully verified files in the prepared plan generation. They are never counted as active files.
- `plan` contains a summary of the last verified plan, notably its version, series, size, manifest hash, and verification time.
- `active_path` and `previous_path` are relative paths within the registered HDD data area.
- `reader_test_required` remains true: the adapter does not perform graphical CoMaps acceptance tests itself.

## Offline acceptance tests still required

After the complete download, tests on the target device or a representative Debian installation must cover at least map display with networking disabled, place search, a local route and a cross-border route, an outdoor view with contour lines in a suitable region, persistent bookmarks, and refusal to start when the HDD is missing. Positioning while moving requires an actual offline GNSS source; installing maps does not add a GPS receiver to an X270.

The collection can contain every published file and still have gaps in its underlying data. A promise of 100% stability, or a claim that worldwide navigation has already been tested, would be false without this acceptance testing.

## Primary sources

- Official CoMaps features: <https://www.comaps.app/>
- Hosting your own server and mirrors: <https://www.comaps.app/support/how-can-i-host-a-custom-map-server-for-downloads/>
- Compatibility series and custom download servers: <https://www.comaps.app/support/how-can-i-set-a-custom-map-server-for-downloads/>
- Series metadata: <https://cdn-us-1.comaps.app/meta/maps.json>
- Verified raw manifest: <https://cdn-fi-1.comaps.app/maps/2026.10.27/261122/countries.txt>
- Corresponding signature: <https://cdn-fi-1.comaps.app/maps/2026.10.27/261122/countries.txt.sig>
- Key and map series in the pinned source revision: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/private.h>
- Manifest verification and removal of old versions: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/storage/storage.cpp>
- Map directories and indexes: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/platform/local_country_file_utils.cpp>
- Linux directories: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/platform/platform_linux.cpp>
- File symlink detection: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/libs/platform/platform_unix_impl.cpp>
- MWM generator and embedded routing data: <https://github.com/comaps/comaps/blob/main/tools/python/maps_generator/README.md>
- Contour lines and regional source data: <https://github.com/comaps/comaps/blob/main/docs/ISOLINES.md>
- Map and additional data attributions: <https://raw.githubusercontent.com/comaps/comaps/fd11cc6f2256443d4d69112a3c22299d4e0664ce/data/copyright.html>
- Official Flathub build definition: <https://github.com/flathub/app.comaps.comaps/blob/master/app.comaps.comaps.yml>

The archive preserves the application's CoMaps/OpenStreetMap attribution notices. The published OSM-based map data is listed under ODbL in the CoMaps attributions; additional elevation, Wikipedia, and other datasets have their own attribution terms listed there. The application and runtime are installed as CoMaps and are not renamed.
