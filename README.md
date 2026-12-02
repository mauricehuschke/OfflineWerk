# OfflineWerk OS

English | [Deutsch](README.de.md)

**Your own offline computer for knowledge, world maps, and personal files.**

OfflineWerk OS is a Debian-based Linux system that you install on a suitable computer of your own. Download your content while an internet connection is available, then use it without one. Applications live on the system drive; your large data collection stays on a separate external HDD or SSD.

## Availability

**OfflineWerk OS 0.2.1 is a preview release. There is currently no installation image approved through testing on real hardware available to download.** Do not yet rely on this version as your only source of information or navigation during an internet outage.

A ZIP archive of the repository, or a download labelled “Source code”, is not installation media. When an installable image is released, its intended devices, validation status, and checksum will be stated explicitly. Until then, no installation download is available here.

Open your common dashboard with the OfflineWerk launcher. Switch between English and German, check your data drive and open your applications there. After registering an existing drive, choose **Prepare application data**; existing collections are preserved. The [dashboard guide](docs/DASHBOARD.md) explains the steps.

## What you can do with it

| Area | Your offline collection |
|---|---|
| Knowledge | Download selected knowledge archives and read and search them locally with Kiwix, such as the German-language Wikipedia. |
| World maps | Prepare the complete world archive offered by CoMaps and use it in CoMaps with offline search, route planning, and topographic information. |
| Additional maps | View your own compatible raster maps in the browser. This additional viewer does not calculate routes. |
| Personal files | Store documents on the data drive and open them with the included applications. |
| Cloud2OfflineWerk | Set up Google Drive/Docs, OneDrive or Synology WebDAV, keep credentials in your encrypted vault, and review scheduled imports and local-edit conflicts. |
| More cloud and NAS services | Connect Nextcloud, WebDAV, Dropbox, S3-compatible storage, SMB or SFTP through the same guided import workflow. |
| Photo exports | Import Google Takeout parts, reconcile JSON metadata and keep later exports with visible coverage and missing-part checks. |
| Updates | Download new content while connected to the internet, check its status, and return to a retained previous version of a managed archive. |
| Media | Browse local music, pictures and videos, save playlists/albums and playback positions, and open compatible files in the browser or installed VLC. |
| Practical guides | Install ten bilingual guides for preparedness, tent/tarp setup, simple knots, a permitted campfire and equipment planning; save checklists and personal notes per edition. |
| 3D illustrations | Inspect local body-orientation, shelter and knot schematics, or a supported 360° photo, with keyboard controls and a complete text/2D alternative. |

Open **Preparedness**, **Outdoors** or **Repair and energy** and select **Install bundled practice guides** to copy the included original guides to your data drive. The [instruction guide](docs/INSTRUCTIONS.md) explains exercises, updates and optional illustrations. **First aid** has separate learning and emergency-information views; no independently approved clinical pack is included.

**3D examples** uses the included Three.js runtime without network requests.
The [3D guide](docs/3D_GUIDES.md) explains controls, local panoramas and the
graphics limits. Schematics do not provide clinical or construction approval.

The applications belong in the appropriate OfflineWerk installation image. Large map and knowledge collections are downloaded separately during initial setup. Selecting a source does not, by itself, make its content available offline.

## Which devices is OfflineWerk intended for?

| Device | Intended edition | Current status |
|---|---|---|
| 64-bit PC or laptop with an Intel or AMD processor | PC installation image based on Debian 13 | In preparation; no general hardware approval yet. |
| Raspberry Pi 4 Model B or Raspberry Pi 5 with at least 4 GB RAM | Dedicated 64-bit image based on Raspberry Pi OS 13 | In preparation; no image tested on these devices yet. |

The PC image is not intended for ARM computers. Other Raspberry Pi models, arbitrary ARM devices, and Apple Silicon Macs are not covered by this list. Always check the device list for the specific release before installing it.

For a PC, **8 GB RAM** and a **128 GB system drive** are a sensible starting point. For a Raspberry Pi, the intended minimum is **4 GB RAM** and a **microSD card of at least 32 GB**; 8 GB RAM and a 64 GB microSD card are recommended. Each also needs an **external data drive**, for example **2 TB** for a larger collection. A Raspberry Pi also needs a suitable power supply, monitor, keyboard, and mouse. These specifications do not guarantee compatibility with every device or data collection. Initial setup and new downloads require an internet connection.

## How to set up your offline computer

Once a suitable, approved image is available:

1. **Choose the device edition.** Select the image for your PC or your explicitly supported Raspberry Pi model and check the supplied checksum.
2. **Install the system.** On a PC, boot from the installation USB stick and select the system drive. On a Raspberry Pi, write its dedicated image to the intended system medium. Back up existing data first; writing an image overwrites the selected medium.
3. **Connect the data drive.** Use a separate, writable external HDD or SSD formatted as ext4. Unlock an encrypted drive first. You can adopt an existing drive without formatting or explicitly prepare a different drive through a device-specific erase confirmation; see [data drive setup and recovery](docs/STORAGE_LIFECYCLE.md).
4. **Open OfflineWerk.** Launch “OfflineWerk” from the applications menu and register the prepared data drive in the setup wizard.
5. **Download your collection.** Select knowledge archives, check the world map download plan, and configure cloud accounts if needed. Wait until the downloads are actually confirmed as complete.
6. **Try it without the internet.** Disconnect the network connections, restart, and open knowledge articles, maps, and important documents. Plan a route that you would actually need later.

The [installation, setup, and usage guide](docs/INSTALL.md) walks you through these steps. The [content sources guide](catalogs/README.md) explains which content can be updated automatically.

## What to know before your first large download

**Allow space for both new and previous versions.** Before downloading, the world map plan shows the current file count and total size. An update may temporarily need space for several complete versions. Knowledge archives and cloud files need additional space. Older versions are not removed automatically.

**Cloud copies run in one direction.** OfflineWerk downloads from the provider to your data drive. Local edits are retained as conflicts and are not uploaded. Supported Google documents receive editable and PDF copies; unsupported objects remain visible exceptions. New OAuth authorization uses a second trusted computer with a browser and rclone. Follow the [cloud and NAS guide](docs/CLOUD_CONNECTIONS.md), then open important files without a network connection.

**Maps have limits.** Offline searches and routes use the stored data. They do not guarantee current traffic information, new closures, or complete coverage of every path and address. Topographic information does not replace a complete set of official maps of the world. To show your current position continuously, your computer needs a suitable GPS/GNSS receiver that actually works offline.

**One data drive is not a second backup.** Keep an additional copy of irreplaceable documents on another storage device. Close applications and safely eject the data drive before disconnecting it.

The [photo-import guide](docs/PHOTO_IMPORT.md) explains how to supply complete
or incremental Google Photos exports. OfflineWerk imports the archives you
provide; it does not automatically request Takeout exports or prove the current
account is fully backed up. See [additional cloud and NAS services](docs/NAS_PROVIDERS.md)
for provider-specific setup and limits.

## Everyday use

Open “OfflineWerk”, connect your data drive, and check **Overview**. **Knowledge**, **Maps**, **Files**, **Media**, and **Cloud2OfflineWerk** open your collections and tools. Use the language selector for English or German. Advanced source and world-map settings remain in **Collection and source settings**, whose controls currently use German labels.

Automatic updates require the computer to be on, a logged-in session and the data drive to be available. Cloud jobs additionally wait for manual vault unlock and source connectivity; a LAN NAS can work without public internet. A failed download is not shown as a newly available archive version. Repeat your practical test without a network connection after important changes.

Updates for an existing installation are explained in [keeping OfflineWerk up to date](docs/MAINTENANCE.md). Compatible app and content updates preserve your data and do not require a new installation image.

## License and sources

OfflineWerk itself is released under the [MIT License](LICENSE). Included applications, maps, knowledge archives, and other content retain their own licenses and attribution requirements. Those notices still apply when you redistribute the system or its content.
