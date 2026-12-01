# Earlier integration notes

English | [Deutsch](INTEGRATION_NOTES.de.md)

These technical notes come from the original project description. For end-user installation and operation, use the current README and user guide.

A Debian-based offline system for a ThinkPad X270 with 8 GB RAM, a 128 GB system
SSD, and an external 2 TB data drive. The goal is a collection of **world maps
with offline routing and topography, knowledge archives, and personal files**
that remains usable over time. New content can be prepared while internet
access is available. Previously verified versions are preserved when updates fail.

**Status: development preview 0.2.0, not an accepted rescue or navigation system.**
The source tree contains a management application, tests, 17 buildable component
packages, and PC/Pi build configurations. Real local browser checks have passed;
a complete system-image build, the world map download, shipped desktop operation
and acceptance testing on the X270 still need to be performed. These limits are detailed in
[RELEASE_GATES](../RELEASE_GATES.md).

## No Debian fork required

Debian 13 **trixie** with Xfce supplies the kernel, desktop, Python, and standard
tools from signed Debian sources. This repository maintains the custom
integration layer, packaging, launch files, source selection, and build recipes.
The internal package and command name is `offlinewerk`. The project and
repository are now named **OfflineWerk**; these earlier notes originally used
the name PrepBerlin.

CoMaps is the justified exception among application runtimes: the native Linux
client is provided from the official Flathub release at pinned commits.
The application and its required runtime reside on the SSD. Its maps and
personal settings are on the HDD. A content download does not install a new
CoMaps application version.

## Features

| Area | Implemented approach | Evidence still required |
|---|---|---|
| Setup | Local web interface; register an already mounted external ext4 partition by its UUID and a separate identity | Actual HDD/LUKS/suspend acceptance testing |
| World maps | CoMaps MWM world archive, signed catalog, complete generation before activation, previous generation retained | Full download and practical Linux display, cross-border routing, and topography tests |
| Additional maps | Verified raster MBTiles import and local browser viewer | Check personal maps and zoom coverage |
| Knowledge | Kiwix OPDS catalog, exact Metalink size/SHA-256, ZIM verification, local Kiwix server | Download selected large archives completely once and read them without a network |
| Cloud files | `rclone copy` from the provider to the HDD; retain previous versions of changed files for each run | Configure the provider; test service-specific exports and restoration |
| Personal files | Local file browser and office/map/file-manager launchers with HDD paths | Open representative documents offline |
| Updates | Separate user services and schedules; atomic content activation; operating system updates kept separate | Test power loss and a full HDD on the target system |

The interface uses no CDNs, external fonts, or online services. Services bind
only to `127.0.0.1`: management on port 8090, Kiwix on 8091. The management API
uses a local session key. All management services run as a normal desktop user.

### World means every available region

The new requirement is a **complete world archive**, with no automatic
restriction to Germany or Europe. The CoMaps adapter includes every unique
region, plus `World` and `WorldCoasts`, from the same signed catalog.
A complete generation is the unit of activation.

On December 1, 2026, the signed manifest for series `2026.10.27`, edition
`261122`, was verified live: **1,161 unique files, 100,024,241,944 bytes**,
equivalent to 100.02 GB or 93.15 GiB. Some regions are assigned to more than
one place in the catalog; they are not downloaded multiple times.
[Verification evidence with sources and manifest hash](../evidence/comaps-manifest-2026-12-01.json).
This is a metadata analysis, not a completed 100 GB download.

To keep a complete new generation alongside the existing one, currently budget
about 200 GB of map storage plus reserve. The actual requirement is recalculated
before a download. Older versions are not removed automatically. A 2 TB HDD has
room for this in principle; cloud data, knowledge archives, and the number of
older versions determine the remaining capacity.

Worldwide OSM coverage does not mean every path or address is fully recorded.
Contour lines depend on available elevation sources; this is not a globally
complete official topographic map series. Satellite imagery, live traffic,
current closures, and external images are not part of the offline archive.
Position-based navigation requires a GNSS receiver proven to work offline with
the laptop. The Linux edition of CoMaps does not yet have the full feature set
of the mobile versions.

## Storage allocation

| SSD | External HDD |
|---|---|
| Debian, Xfce, Python, installed applications | Knowledge archives, world maps, and additional maps |
| CoMaps/Flatpak application and runtimes | Cloud exports and working files |
| systemd user units and desktop launchers | Content configuration, state, and previous versions |
| Small host mapping at `~/.config/offlinewerk/host.json` | Managed application profiles and caches |
| Ephemeral session key in the runtime directory | Recovery information and download staging |

The HDD is not identified by a changing `/dev/sdX` name. Before access, its
filesystem UUID, actual mount instance, and library identity are checked.
If the drive is missing, there is no replacement directory on the SSD.
Initial validation identifies the USB/removable-device relationship;
subsequent file transfers check the kernel mount instance without launching
thousands of additional device-query processes.

The installation system does not format a data drive automatically. The
supported data filesystem is **ext4**, optionally after manually unlocking LUKS.
One HDD separates the data from the laptop, but does not provide a second backup.
`restic` is included as a planned tool; an external backup destination and an
automatic Restic policy have not yet been configured.

## Development quick start

With the declared Debian Python dependencies installed, without installing the
project package or using sudo:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m offlinewerk --config /tmp/offlinewerk-host.json serve
```

The server initially shows the actual, unconfigured setup. It does not create
a simulated HDD. For graphical access, run the following in a second terminal
as the same desktop user:

```bash
PYTHONPATH=src python3 -m offlinewerk --config /tmp/offlinewerk-host.json open
```

The launcher reads the short-lived session key and opens Firefox with a private
profile on verified temporary RAM storage. Private launches require the current
memory-policy check to pass. The configuration file in this
example is only a local drive mapping, not a database.

## Building and installing

```bash
bash scripts/build-deb.sh dist
```

Use a new or empty `dist` directory. This creates all 17 separately versioned
packages, `packages.json` and their exact source archive without root or network
access. See [component packages](COMPONENT_PACKAGES.md) for ownership and signed
independent-update bundles.
Installation, first launch, and services: [INSTALL](../INSTALL.md).
ISO build in a separate Debian 13 VM: [BUILD](BUILD.md).
CoMaps deployment and world archive: [WORLD_MAPS](../WORLD_MAPS.md).

Useful commands after installation:

```bash
offlinewerk status
offlinewerk doctor
offlinewerk update
offlinewerk rclone-config
offlinewerk cloud-sync
offlinewerk world plan
offlinewerk world update
offlinewerk world status
offlinewerk app navigation
```

Sources and cloud jobs are selected in the local interface. The world map plan
shows the file count and total size before downloading. Cloud credentials are
stored on the data drive only through the interactive rclone setup wizard.
Secrets, private files, map archives, and ISOs do not belong in Git.

## Stability and maintenance

- A fixed Debian codename prevents an unintended distribution change.
- Debian security updates remain part of the plan. The live profile installs
  them when online without automatically rebooting; regular system updates are planned.
- Data updates do not replace installed applications. Application and map format
  compatibility are checked separately.
- Failed, incomplete, or incorrectly hashed downloads are not activated.
- New executable plugins are not loaded from content catalogs.
- Content rollback is implemented. An atomic A/B rollback of the entire operating
  system is not part of this version.
- Timers run after user login. Powered-off devices do not update anything.

A promise of “100% stable” would not be credible. Release approval depends on
concrete checks with the network disconnected, real hardware, and a verifiable
content inventory.

## Documentation and licensing

- [Architecture](../ARCHITECTURE.md)
- [Build and reproducible inputs](BUILD.md)
- [Installation and operation](../INSTALL.md)
- [World maps, topography, and navigation](../WORLD_MAPS.md)
- [Release and acceptance criteria](../RELEASE_GATES.md)
- [Source catalog and integrity](../../catalogs/README.md)

The custom integration code is licensed under the [MIT license](../../LICENSE).
Debian packages, CoMaps, OpenStreetMap, and knowledge archives retain their own
licenses and source/attribution requirements. CoMaps keeps its name and identity.
Git holds source code, configuration, and verification evidence; the large and
personal data collection remains on the external HDD.
