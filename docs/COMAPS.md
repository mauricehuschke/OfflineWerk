# OfflineWerk: worldwide maps and routes

English | [Deutsch](COMAPS.de.md)

CoMaps is already included in the intended OfflineWerk images. On a PC, the
application and runtimes live on the internal system drive; on a Raspberry Pi,
they live on the system medium. The complete map archive, settings, and personal
bookmarks live on the connected data drive.

## Set up and launch

1. Set up or reconnect the data drive using the OfflineWerk wizard.
2. In the **“Weltkarten”** (world maps) section, first plan the download. The
   displayed file count and total size come from the verified CoMaps catalogue.
3. Download the complete archive. An interrupted transfer can be resumed.
   The new collection is activated only after every file has been verified.
4. Open **“OfflineWerk Navigation”** from the applications menu. The launcher
   checks the drive, map collection, and CoMaps runtime actually installed.

Downloading initially requires an internet connection. Afterwards, map display,
address and POI search, and route calculation use the locally available data.
The OfflineWerk launcher blocks CoMaps from accessing the network directly.
For a reliable functional test, actually turn off Wi-Fi and Ethernet.

The launcher is also available as a command:

```bash
offlinewerk app navigation
```

The general CoMaps menu entry does not automatically use the managed OfflineWerk
profile. Use the OfflineWerk entry point for the portable data drive.

## Coverage and limitations

| Feature | What this setup provides |
|---|---|
| Detailed world map | Every regional MWM file published in the compatible CoMaps catalogue, including the world overview. Actual coverage depends on the underlying data. |
| Search and routes | Local address/POI search and walking, cycling, and driving routes. Very long routes need enough RAM and a separate practical test. |
| Topographic information | The terrain/outdoor views and contour lines included in CoMaps. The archive is not a collection of complete raw elevation models or satellite imagery. |
| Current position | Requires a GNSS receiver that works under Linux without an internet connection. Installing the software does not give a ThinkPad or Raspberry Pi GPS hardware. |
| Voice guidance | Available voice guidance is not promised for the Linux desktop version. Mobile feature lists do not establish desktop text-to-speech support. |
| Current closures and traffic | Without the internet, only previously stored map data is available. |

The desktop version of CoMaps does not yet have every feature of the mobile
applications. Approval of a specific OfflineWerk image must therefore include
actually launching it offline, displaying maps, searching, and calculating
routes on the intended hardware. Profiles and automated tests do not replace
that device test.

## Update and restore

OfflineWerk keeps the existing map collection usable during a download. A new
collection is verified in full and then activated as a whole. The previous
generation is retained so that you can return to it. The drive must therefore
have room for both generations plus a reserve during the update.

The monthly map job only updates an already configured world collection within
the verified map series. The application and runtimes are updated through a
system image whose versions are deliberately maintained; a map update does not
replace them. If the drive or connection is missing, the old collection remains.

The map archive can be used across supported PC and ARM systems, provided their
approved profiles support the same map series. The applications themselves are
architecture-specific and belong in the corresponding system image. For
recovery, also keep the appropriate complete OfflineWerk image. A JSON profile
alone does not contain any applications.

## Attribution and further information

CoMaps remains identifiable as an unmodified third-party application with its
official application ID, `app.comaps.comaps`. CoMaps itself is licensed under
Apache-2.0; OpenStreetMap data is licensed under ODbL. Included libraries and
additional data have their own license and copyright notices.

- [CoMaps: official download](https://www.comaps.app/download/)
- [CoMaps on Flathub](https://flathub.org/apps/app.comaps.comaps)
- [OfflineWerk: world map verification](WORLD_MAPS.md)
- [Technical build, profile, and source package documentation](maintainers/COMAPS_BUILD.md)

Documentation as of 1 December 2026. The architecture profiles developed here
were checked using small signed package metadata files; complete builds and
device validation are documented in the evidence for each release.
