# Content for your OfflineWerk library

English | [Deutsch](README.de.md)

In **“Wissen & Karten”** (knowledge and maps), choose what you want to keep on your data drive. A newly configured library does not contain any downloaded knowledge or map archives. Content is shown as **“Offline verfügbar”** (available offline) only after a successful download and verification.

For setting up your data drive and making your first downloads, see the [installation and usage guide](../docs/INSTALL.md).

## Selecting knowledge archives

The prepared selection includes German-language Wikipedia archives: a comprehensive edition, an edition without images, and a smaller computing selection. None of these sources is initially selected for download. You decide which ones you need and how much storage to use.

1. Open **“Wissen & Karten”** and select the sources you want.
2. Click **“Ausgewählte aktualisieren”** to update the selected sources, or **“Jetzt laden”** on an individual source to download it now.
3. Keep the data drive connected and wait for the job to finish successfully.
4. Open **“Wissen öffnen”** and search for some articles that matter to you.

The prepared Kiwix sources can find newly published editions. A failed or incomplete download does not replace a previously verified version. Even when a file is shown as present, open it in the reader at least once: download verification does not assess the factual accuracy of its content.

## World maps with CoMaps

The world archive has its own section above the individual sources. It includes every region offered for the selected CoMaps edition, along with its world overview maps. You do not need to select countries individually.

**“Plan prüfen”** shows the edition, number of files, and planned total size. **“Weltarchiv laden”** then downloads that collection. Downloading can take a long time and requires enough space for the new version alongside any existing edition.

The active collection and files already prepared for the next edition are shown separately. **“Weltarchiv bereit”** (world archive ready) appears only when the complete collection and a matching CoMaps version have been confirmed. Only then is **“CoMaps öffnen”** enabled. The matching CoMaps application belongs in the OfflineWerk image; you do not need to install it yourself from the command line during normal initial setup.

Before travelling, test the regions, place names, and routes you need without a network connection. Stored data does not include live traffic reports. Coverage and available topographic information can vary by region.

## Adding your own download sources

Use **“Eigene geprüfte Quelle hinzufügen”** to add a direct download source with a checksum. You need:

- a unique identifier and a display name;
- the correct content type: knowledge archive, raster map, or file;
- an HTTPS download URL from a supported provider;
- the **SHA-256 checksum** for that specific file, obtained from a trusted source;
- a suitable file size limit.

SHA-256 is a long checksum that lets OfflineWerk check whether the downloaded file matches the expected content. Do not guess a missing checksum. If the provider is not allowed or the format is unsuitable, the interface explains why.

Your own direct sources do not automatically follow every new edition. For a new version, use **“Quelle bearbeiten”** and update both the download URL and the checksum together. The existing version stays active until the new download has been verified successfully.

## Additional raster maps and local imports

Alongside CoMaps, you can view compatible **raster MBTiles** in the browser. These maps contain ready-made image tiles. They supplement the main maps for particular regions or styles; the raster viewer does not provide address search or calculate routes.

Vector MBTiles, PMTiles, and Garmin maps cannot simply be opened as raster maps. Check the format and included zoom levels with the provider. A regional archive is not an additional complete world map.

Archives that have already been imported and verified on the data drive appear as **“Lokaler Import”** (local import). They do not receive automatic online updates. A new edition must be imported and verified again. This preview does not yet include a graphical file import wizard; download sources and the CoMaps world archive can be managed through the interface.

## Previous versions and storage space

Managed knowledge and map archives retain a previous verified edition. Use **“Vorversion”** on a source, or **“Vorversion aktivieren”** for the world archive, to return to it. Rechecking the world archive can take a long time.

Older editions still occupy storage and are not cleaned up automatically. If space is running low, stop starting further large downloads. Do not delete managed files while a job is running. Also keep an independent backup of important personal files.

## Your cloud files

Configure cloud copies in their own **“Cloud-Abzüge”** section. **“Cloudzugang einrichten”** opens a text-based account setup wizard. You then choose which folders to copy from the provider to the data drive.

Cloud deletions are not automatically applied to the local copy; overwritten local versions are retained. An interrupted job may already have updated individual files. Check the last successful run and actually open your important documents to assess the state of your copy.

A file copy does not automatically reproduce every feature of a cloud service. Special document formats, notes, and photo collections may need additional exports.

## Respect attribution requirements

Providers' licenses and attribution requirements also apply to content stored offline. Pay particular attention to them when passing a data drive to someone else or republishing content. Use archives intended for download; do not bulk-download tiles from public online tile servers.
