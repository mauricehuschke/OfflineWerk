# OfflineWerk architecture

English | [Deutsch](ARCHITECTURE.de.md)

## Purpose and limitations

A custom integration layer connects maintained components on Debian 13.
It uses existing components: Kiwix reads ZIM files, CoMaps reads prepared MWM
maps including routing data, and rclone exports files. The Python manager
coordinates storage, sources, updates, and status.

Target hardware: ThinkPad X270, 8 GB RAM, 128 GB SSD, 2 TB USB HDD.
The laptop does not become a server for rendering worldwide OSM data or building
routing graphs. It downloads prepared data files and keeps the active portions
in memory. Raster MBTiles provide an additional map option, rather than the core
of the world map system.

## Processes and trust

| Process | Responsibility | Boundaries |
|---|---|---|
| `offlinewerk serve` | Local HTTP interface, API, and background jobs | Normal user, loopback, local token, Origin/Host validation |
| `offlinewerk kiwix` | Kiwix supervisor | Active ZIMs only; stops when the HDD is lost; reloads after version changes |
| Content/cloud/map jobs | Verified downloads and file exports | HDD identity validation, shared kernel file lock, free-space reserve |
| CoMaps | Display, search, route calculation | Pinned app/runtime commits, compatible map series, offline launch without network access |
| APT and the controlled CoMaps installer | Operating system and applications | Separate, deliberate administration; no root commands through the web API |

The local token resides in the signed-in user's private runtime directory.
The desktop launcher passes it as a URL fragment; the interface removes the
fragment and uses a request header. Logs contain no HTTP paths, personal
filenames, or tokens. The file download endpoint does not expose `config`,
`state`, or `recovery`. This does not create an additional security boundary
against an already compromised local user.

## Drive binding

The SSD file `~/.config/offlinewerk/host.json` contains only the schema,
mount path, filesystem UUID, and library UUID. Everything on the HDD resides
under `<mount>/offlinewerk/`. The `.identity.json` marker identifies the library
independently of the laptop.

1. `findmnt` and `lsblk` check the exact mount point, UUID, ext4 filesystem,
   writability, and USB/removable-device origin.
2. The verified kernel mount instance is cached.
3. During large transfers, `/proc/self/mountinfo`, the device identity, and the
   library marker are checked again. Mount changes abort ongoing access.
4. Before mutations, `flock` protects the shared data state against CLI, timer,
   and web jobs started concurrently.

Managed paths allow neither traversal nor arbitrary symbolic links.
The CoMaps launcher may create only its own verified links from its private
working profile to the active map generation, which is mounted read-only inside
Flatpak. This is an explicit application integration, not a relaxation of the
general file or download API.

Software cannot prevent physical unplugging. Open files, filesystem journaling,
and USB controllers have real failure limits. For planned removal, close the
applications first and then use the disk management utility.

## Content state and activation

Large content is stored in immutable version directories. `state/content.json`
references the active and previous versions. Downloads and format checks finish
before this small state file is replaced atomically. A crash before activation
leaves the old version authoritative; verified files that are not yet referenced
can be reused on the next run.

For Kiwix, SHA-256 comes from Metalink metadata retrieved over HTTPS. This is
not an additional independent publisher signature. For CoMaps, the region
catalog is verified with the Ed25519 key embedded in the reviewed source
revision. The published file hashes are SHA-1; OfflineWerk checks them together
with exact sizes and additionally records SHA-256 values calculated locally.
The status reports and documentation distinguish these methods.

A new world map generation is activated only after every unique file in the
signed catalog, including the world basemap and coastlines, has been obtained
and verified. A partial world archive is not a successful complete generation.
The catalog series and installed application version must match the maintained
compatibility profile. Unknown future map series are not enabled automatically.

## Cloud semantics

`rclone copy` runs only from a preconfigured remote to the HDD.
Previous local versions of changed files are placed in a separate
`history/<run>` directory. Remote deletions are not mirrored as local deletion
instructions. A cloud run is a sequence of file operations, not an atomic
snapshot of every file. Partial success does not constitute a new complete
backup state.

Cloud-native documents, email, databases, photo albums, and note-taking services
may require special export formats. Each provider needs a specific assessment.
Tokens and the rclone configuration remain on the HDD with owner-only
permissions. A separate physical backup is still required to protect against
drive loss; version directories on the same HDD do not provide that protection.

## Operating model

Services and timers are systemd user units. The stack starts only after login.
This is deliberately a desktop device, not an unattended server operating
before login. The manager can start without the HDD attached; data functions
remain blocked. Kiwix waits for a registered collection.

Content freshness and system stability are separate concerns. Debian security
fixes remain part of the maintenance plan. New application versions, map format
changes, and distribution upgrades require renewed practical acceptance testing.
A complete offline APT mirror, byte-identical ISO builds across different days,
and A/B system partitions are not implemented product features yet.

## Primary technical sources

- https://live-team.pages.debian.net/live-manual/html/live-manual.en.html
- https://manpages.debian.org/trixie/systemd/systemd.unit.5.en.html
- https://manpages.debian.org/trixie/systemd/systemd.timer.5.en.html
- https://rclone.org/commands/rclone_copy/
- https://www.comaps.app/support/how-can-i-host-a-custom-map-server-for-downloads/
- https://www.comaps.app/support/which-data-sources-does-comaps-use/
- https://github.com/comaps/comaps

Research and development status: December 1, 2026. The exact selected CoMaps
commits and metadata evidence are included in the repository.
