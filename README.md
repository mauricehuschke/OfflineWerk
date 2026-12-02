# OfflineWerk OS

English | [Deutsch](README.de.md)

**Your knowledge, maps and personal files — together on your own offline computer.**

OfflineWerk brings your collections into one local dashboard. Prepare them while you have a connection, then read, listen, watch and work without public internet. The programs live on the system drive; your documents, downloaded collections, app records and media stay on a separate external HDD or SSD.

> **Preview 0.2.1:** there is currently no installation image approved through testing on real hardware available to download. The screenshots below show the actual running preview with generated demonstration data; their collections and device state belong to that demonstration.

![OfflineWerk overview in English, with data-drive status, saved-record search and application cards](docs/images/apps/dashboard.png)

**One starting point:** check your data drive, see the current job, open an app and switch between English and German. The search finds your saved app records; knowledge archives have their own search in Kiwix. See [using the dashboard](docs/DASHBOARD.md).

## A few ways to use OfflineWerk

| When you need it | What you prepare | Apps you use |
| --- | --- | --- |
| Your home internet connection fails | Manuals, household notes, downloaded reading and a local media collection | Files, Knowledge, Preparedness and Media |
| You are travelling beyond reliable coverage | Downloaded maps, your trip notes and the instructions for your own equipment | Maps, Outdoors, Files and 3D examples |
| You want your documents available outside a cloud service | Selected cloud folders, supported document exports and supplied photo-export archives | Cloud2OfflineWerk, Photo imports and Files |
| You are setting up an offline computer for your household | A shared collection, a household outage plan, contact notes and a second backup | Overview, Preparedness and Data drive |

The collection you actually download determines what is available offline. Large world-map and knowledge archives are acquired separately; choosing a source is not the same as completing its download.

## Explore the apps

Each language has genuine captures of its own interface, using synthetic files, practice notes and photo archives. The knowledge, map and media pages show their local controls; Kiwix, CoMaps and VLC open separately. The captures show collection-management and launch controls, including any visible missing content or setup.

### Files and media

| **Files** | **Media** |
| --- | --- |
| ![Files application showing the local demonstration library](docs/images/apps/files.png) | ![Media application showing generated local media and playback controls](docs/images/apps/media.png) |
| Browse library folders, find indexed filenames and preview supported text, pictures and media. Open office documents with the installed application or continue in the file manager. | Browse your music, pictures and videos. Create playlists or albums, play supported files, jump to another position and resume playback later. VLC is available for native playback when installed. |
| **Try it:** keep the manual for your radio and a household checklist on the data drive, then find and open them with the network disconnected. | **Try it:** make a playlist for a long journey or keep family videos available without a streaming subscription. |
| [Find and open your files](docs/FILES.md) | [Build and use your media collection](docs/MEDIA.md) |

Your originals stay on the data drive. Playlists and albums refer to those files; they do not create another copy. Browser playback depends on the file format and codec. Filename search is not a full-text search of every document.

### Knowledge and maps

| **Knowledge** | **Maps** |
| --- | --- |
| ![Knowledge application with local archive controls and the actual uninstalled archive state](docs/images/apps/knowledge.png) | ![Maps application with world-archive controls and the actual local availability state](docs/images/apps/maps.png) |
| Choose knowledge archives such as a Wikipedia edition, check their local state and open downloaded ZIM archives in Kiwix. Keep your own notes alongside your reading. | Plan and download the complete world archive offered by the selected CoMaps manifest. Open CoMaps for offline place search, route planning and available topographic information; keep your own tour notes. |
| **Try it:** download a suitable encyclopedia edition before a trip and use Kiwix to look up an article when there is no connection. | **Try it:** prepare your map collection at home, then plan the route to your next stop in CoMaps without public internet. |
| [Choose knowledge sources](catalogs/README.md) | [Prepare the world archive](docs/WORLD_MAPS.md) · [Use CoMaps](docs/COMAPS.md) |

These captures show the collection-management pages, not an already downloaded Wikipedia or a running navigation session. The included browser viewer also opens compatible raster maps, but does not calculate routes. Continuous location tracking needs a suitable working GPS/GNSS receiver. Stored maps cannot confirm current traffic, closures or every path and address.

### Cloud2OfflineWerk and photo imports

| **Cloud2OfflineWerk** | **Photo imports** |
| --- | --- |
| ![Cloud2OfflineWerk with provider setup and a demonstration connection](docs/images/apps/cloud.png) | ![Photo imports with a supplied synthetic photo-export archive](docs/images/apps/imports.png) |
| Set up selected folders from Google Drive/Docs, Microsoft OneDrive, Synology or other supported services. Run a first import, schedule later imports and inspect jobs, coverage exceptions and conflicts with local edits. | Supply Google Takeout archive parts, check the declared export scope and import photos with their accompanying JSON metadata. Keep later exports and see missing parts or unresolved coverage. |
| **Try it:** retain local copies of selected documents from Drive or a NAS so you can open them during an internet outage. | **Try it:** request a photo export yourself, download every part and import it into your offline collection. |
| [Connect cloud accounts](docs/CLOUD_CONNECTIONS.md) · [Other cloud and NAS services](docs/NAS_PROVIDERS.md) | [Import Google Photos exports](docs/PHOTO_IMPORT.md) |

Supported connections also include Nextcloud, WebDAV, Dropbox, S3-compatible storage, SMB and SFTP. Cloud imports copy **from the provider to OfflineWerk**; local edits are not uploaded. Supported Google documents receive editable and PDF copies. Credentials are kept in the encrypted vault, which you unlock manually before credential-dependent jobs can run. A reachable LAN NAS can work without public internet.

A new OAuth authorization uses a second trusted computer with a browser and rclone. Photo imports use the archives you provide: OfflineWerk does not request Takeout exports or provide a live Google Photos sync. The demonstration connection is not an authorized personal account.

### Preparedness and outdoors

| **Preparedness** | **Outdoors** |
| --- | --- |
| ![Preparedness application with an interactive household lesson and demonstration practice progress](docs/images/apps/preparedness.png) | ![Outdoors application with an interactive equipment lesson](docs/images/apps/outdoors.png) |
| Work through a household outage plan, contact cards and meeting points, or a stock-rotation exercise. Use the material lists, step checklists, questions and personal notes. | Practise choosing a permitted campsite, setting up a tent or low tarp, a simple tabletop knot and the steps for a small campfire where it is expressly permitted. Selected lessons offer optional 3D illustrations. |
| **Try it:** agree where your household will meet during a disruption, then record your own arrangements while working through the lesson. | **Try it:** go through your own tent equipment before a trip, tick off practised steps and record what you still need to pack. |
| [Read and practise the lessons](docs/INSTRUCTIONS.md) | [Use the outdoor lessons and illustrations](docs/INSTRUCTIONS.md) |

Choose **Install bundled practice guides** in Preparedness, Outdoors or Repair and energy. This installs the **three included packs with ten bilingual lessons and 44 steps** onto your data drive, without a download. You can search within the current app, answer questions, save your progress and revisit notes from previous editions.

The included lessons are original drafts awaiting independent subject-matter review. A saved checklist records your practice; it does not certify a safe structure or permission to light a fire. The stock-rotation lesson helps you organise your own checks and notes.

### Repair and energy, and first aid

| **Repair and energy** | **First aid** |
| --- | --- |
| ![Repair and energy application with a practical equipment or energy lesson](docs/images/apps/repair.png) | ![First aid application showing its actual content-approval state](docs/images/apps/firstaid.png) |
| Read lessons on light and warmth, external equipment checks and estimating a small-device energy budget. Keep equipment notes and references to manuals stored in Files. | Open separate learning and emergency-information views, see the general emergency-call information and inspect the approval state of clinical content. A schematic body-orientation view is available for learning. |
| **Try it:** work through the flashlight or battery-equipment checklist and keep a note of your own measurements and service documents. | **Current scope:** explore the interface and body-area labels. There is no independently approved clinical pack or treatment sequence included. |
| [Equipment and energy exercises](docs/INSTRUCTIONS.md) | [First-aid content and its current limits](docs/INSTRUCTIONS.md) |

Repair and energy explains the calculations and checks as learning exercises; you record your own results. The first-aid interface and schematic body do not replace qualified first-aid training or an approved medical guide.

### Local 3D illustrations

![OfflineWerk 3D examples with a real locally rendered schematic body and its explanatory controls](docs/images/apps/three.png)

Rotate, zoom and focus selected parts of the **body-orientation, shelter and knot schematics**, or view a supported local 360° photograph. Three.js and the required assets are included locally. Full text and 2D alternatives remain available when 3D is switched off or the graphics system cannot provide it.

**Try it:** focus the cover or supports in a shelter illustration while reading the corresponding practice step. The models explain selected parts; they do not assess real materials, structural strength or medical conditions. See [3D controls and accessible alternatives](docs/3D_GUIDES.md).

### Your data drive and updates

| **Data drive** | **Updates** |
| --- | --- |
| ![Data-drive view with the demonstration workspace and setup controls](docs/images/apps/storage.png) | ![Updates view showing channel settings and the actual publisher-trust state](docs/images/apps/updates.png) |
| Register a suitable drive, prepare the common folder structure and app databases, manage your credential vault and reach backup or recovery actions. Existing drives can be adopted without formatting. | Check for compatible app and content updates, download them and install through the interface. Debian maintenance and the pinned CoMaps/runtime installation have their own controls in the same area. |
| **Try it:** collect the files you need on the external drive, then make an additional backup to a second device. Formatting, if required, is a separate action with a device-specific confirmation. | **Try it:** allow automatic update checks while online, then install a compatible app update and continue using your existing collection. |
| [Prepare, back up and recover your drive](docs/STORAGE_LIFECYCLE.md) | [Keep an installed system up to date](docs/MAINTENANCE.md) |

Compatible app and content updates preserve your personal data and **do not require reinstalling the operating system**. Automatic checks, optional downloads and approved-content activation are separate from executable-code installation, which requires your action and administrator authentication. A working signed channel must first be configured by the image publisher; an unconfigured channel stays visibly unconfigured.

## Your first offline collection

Once a suitable, approved installation image is available:

1. **Install the correct edition.** Check the release's device list and checksum. The PC uses an ISO; a supported Raspberry Pi uses its dedicated disk image. Back up the selected system medium before overwriting it.
2. **Connect your data drive.** Use a separate, writable ext4 HDD or SSD. Unlock an encrypted drive first, then register it in the wizard and prepare the application data.
3. **Choose a useful first collection.** Add a few important documents, one knowledge archive, your required maps and some media. Install the bundled practice guides and set up only the cloud folders you actually want.
4. **Wait for completion.** Check the real archive and import state, available space and any unresolved exceptions.
5. **Practise offline.** Disconnect the network, restart and open an article, a manual and a media file. Try a route in CoMaps and check that your own notes are present.

The [installation and first-use guide](docs/INSTALL.md) walks through the process. A repository ZIP or a download labelled “Source code” is not installation media. The [current validation status](docs/VALIDATION.md) records which parts have actually been tested.

## Suitable devices and storage

| Device | Intended system | Starting point |
| --- | --- | --- |
| 64-bit Intel/AMD PC or laptop | Debian 13-based PC ISO | 8 GB RAM and a 128 GB system drive |
| Raspberry Pi 4 Model B or Raspberry Pi 5 | Dedicated 64-bit Raspberry Pi OS 13-based disk image | At least 4 GB RAM and 32 GB microSD; 8 GB RAM and 64 GB microSD recommended |

Both need a separate data drive; **2 TB is an example for a larger collection, not a promise that every desired archive will fit**. Allow room for new and retained previous versions, imports, media and backups. A world-map plan shows the current file count and size before downloading. Older managed archive versions are not removed automatically.

These are intended configurations, not hardware approvals. Other Pi models, arbitrary ARM devices and Apple Silicon Macs are not covered. A Pi also needs a suitable power supply, monitor, keyboard and mouse.

## Keep your offline collection useful

- **Check what is really local.** A configured source or connected account does not prove a complete download. Open important files with the network disconnected.
- **Plan when updates can run.** The computer must be on, a desktop session logged in and the registered data drive available. Cloud jobs also need the manually unlocked vault and a reachable source.
- **Keep a second backup.** One external drive is not another copy of irreplaceable files. Close applications and safely eject the drive before disconnecting it.

## License and sources

OfflineWerk itself is released under the [MIT License](LICENSE). Included applications, maps, knowledge archives and other content retain their own licenses and attribution requirements. Those notices also apply when you redistribute the system or its content.
