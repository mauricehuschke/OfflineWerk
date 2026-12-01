# Installing and using OfflineWerk

English | [Deutsch](INSTALL.de.md)

This guide takes you from choosing an installation image to having a collection you can actually use offline. OfflineWerk is intended for suitable computers of your own. Knowledge, maps, and personal files live on a separate external data drive. The interface currently uses German labels; this guide keeps those labels so that you can find the corresponding controls.

**Current status:** No installation image has yet been approved through testing on real hardware. The steps below describe the intended process for a suitable, approved image. A source code archive or an individual application package does not replace that complete installation medium.

## 1. Choose the right device and image

| Your device | Required image | What to check |
|---|---|---|
| 64-bit PC or laptop with an Intel or AMD processor | OfflineWerk PC image based on Debian 13 | The computer must be covered by the device list for the specific release. |
| Raspberry Pi 4 Model B or Raspberry Pi 5 with at least 4 GB RAM | Dedicated 64-bit OfflineWerk Raspberry Pi image based on Raspberry Pi OS 13 | The PC image does not work here. Other Pi models are not currently intended targets. |

Practical hardware testing is still outstanding for both device families. An intended model is therefore not yet an approved device. Always consult the notes for the specific release.

For a PC, **8 GB RAM** and a **128 GB system SSD** are a sensible starting point. For a Raspberry Pi, the intended minimum is **4 GB RAM** and a **microSD card of at least 32 GB**; **8 GB RAM** and a **64 GB microSD card** are recommended. An **external 2 TB data drive** provides room for a larger collection on either device family. A Raspberry Pi also needs an adequate power supply and, if necessary, a separate power supply for the external data drive.

Have a monitor, keyboard, mouse, and internet connection ready for initial setup. If you want to see your position on the map later, you also need a GPS/GNSS receiver that has been shown to work with your device.

## 2. Verify the system image and write it to boot media

Once an approved image is available:

1. Download the image file explicitly identified for your device and its corresponding SHA-256 checksum.
2. Compare the downloaded file's checksum with the published value. Use the checksum function of a suitable file utility. If they differ, do not use the file.
3. Back up any existing data on the medium you intend to write to.
4. Open your system image writing tool. Select the downloaded file as a custom image, then select the correct target medium.
5. Check the target's model and size before confirming the write. Writing the image overwrites that medium.
6. Let the process finish completely, including any offered verification of the written data, then safely eject the medium.

**PC:** Use a USB installation stick large enough for the image. Keep the external drive intended for your data disconnected during system installation.

**Raspberry Pi:** Write the dedicated Pi image to a sufficiently large microSD card. This medium then becomes the Pi's system drive. If you use Raspberry Pi Imager, select the downloaded custom image and skip its operating system customisation options for user accounts or remote access; you will create your account on the device at first boot. The external drive for your library is a second, separate drive.

## 3. Start OfflineWerk

### On a PC or laptop

1. Boot the computer from the installation stick. Select it in your computer's boot menu if necessary.
2. Follow the installer. Pay particular attention to language, keyboard layout, user account, and the selected system drive.
3. Installation may overwrite an existing operating system and its files. Only confirm a drive whose contents you have backed up and which you intend to use as the OfflineWerk system drive.
4. After installation, restart from the system drive and log in to the desktop.
5. Now connect your external data drive.

### On a Raspberry Pi

1. Insert the prepared microSD card into the intended Raspberry Pi.
2. Connect the monitor, keyboard, mouse, network, and power supply.
3. OfflineWerk's local first-boot wizard asks you for a new username and your own password on the connected screen. There is no shared default account or default password.
4. Log in with that account at the graphical Xfce login screen. The OfflineWerk setup wizard opens automatically after login.
5. Connect the separate external data drive and continue with the next section. This setup does not automatically enable remote access.

CoMaps, the knowledge reader, and the usual productivity applications belong in the appropriate OfflineWerk image. Installing CoMaps yourself through terminal commands is not a normal setup step. If an image reports a missing or incompatible CoMaps version, first check its release notes and the device edition you selected.

## 4. Prepare your data drive

OfflineWerk uses a **separate external HDD or SSD formatted as ext4**. The drive must be mounted and writable by your logged-in user. You can continue using an already suitable data drive without formatting it again.

1. Open **“OfflineWerk”** from the applications menu and switch to **“Einrichtung”** (setup).
2. If needed, choose **“Laufwerksverwaltung öffnen”** to open the disk management utility.
3. Identify your external drive by its model, size, and serial number if available. Do not confuse it with the system drive.
4. If the drive is already formatted as ext4, mount it. First unlock an encrypted drive with its password.
5. If the drive needs preparation, verify an independent backup first. In the dashboard open **Data drive → Inspect physical drives**, review the selected drive and enter its exact erase confirmation. Follow [data drive setup and recovery](STORAGE_LIFECYCLE.md). Formatting erases all partitions on that physical drive; it never starts in the background without this confirmation.
6. In the file manager, check that you can create and remove a folder on the drive. If you cannot write to it, resolve the access permissions before continuing.
7. Return to OfflineWerk and click **“Neu suchen”** to scan again.

Additional encryption is optional. Keep its password and any required recovery information securely, separately from both the computer and this drive. An ext4 drive is intended for Linux use; this does not automatically make it readable under Windows.

### Register the drive

Select the appropriate data drive offered by the wizard. Read the displayed name and path, tick the confirmation, and click **“Datenträger registrieren”**.

OfflineWerk checks the drive and creates its folders. Registration does not format the drive. An internal system drive is not accepted as a substitute. If no suitable drive is offered, the interface explains the detected obstacles.

If the registered drive is later missing or locked, the collection remains marked as unavailable. Connect the same drive, unlock it if necessary, and refresh the status.

## 5. Download and open knowledge archives

1. Open **“Wissen & Karten”**.
2. Select the knowledge archives you want. Start with a manageable selection whose usefulness you can assess.
3. Click **“Ausgewählte aktualisieren”** to update the selected sources, or **“Jetzt laden”** on an individual source.
4. Wait for the download and verification to succeed. Keep the data drive connected and the computer on.
5. Click **“Wissen öffnen”**. The local Kiwix library opens in a separate browser window or tab.
6. Search for familiar terms and open a few articles, including any images you need.

An archive is not present merely because you selected it. The interface shows the actual collection and the last successful run. A new edition replaces the previous verified version only after verification succeeds.

## 6. Prepare the complete world maps

The CoMaps world map manager is at the top of **“Wissen & Karten”**.

1. Click **“1. Plan prüfen”**. OfflineWerk determines the available edition, all its files, and the planned total size.
2. Check the size and your data drive's free space. An update needs space for the new version in addition to the existing edition.
3. Click **“2. Weltarchiv laden”** and let the job finish. Downloading a complete world map can take a long time.
4. Treat the active collection and the prepared files for the next edition separately. Even a completely filled progress bar does not yet mean the collection is ready.
5. Wait for **“Weltarchiv bereit”**, then click **“CoMaps öffnen”**. You can also use the **“OfflineWerk Navigation”** menu entry.
6. Test place and address search, the map views you need, and several actual routes without a network connection.

The world archive includes every region offered for the same edition. OfflineWerk does not silently reduce it to a single region. CoMaps starts with the stored maps and your profile on the data drive; the application's network access is blocked.

The Linux application and stored maps do not replace current traffic information. Map coverage and topographic information can vary by region. Without a suitable GPS/GNSS receiver, you can view maps and plan routes, but you will not automatically get a live position display.

### Additional raster maps

The **“Rasterkarten im Browser”** section supplements CoMaps with compatible raster MBTiles of your own. It provides neither address search nor route calculation. See [content sources](../catalogs/README.md) for your own download sources and the limits of local imports.

## 7. Save cloud files locally

Open **Cloud2OfflineWerk** in the dashboard. Cloud sources need internet for new
imports; a reachable LAN NAS also works without public internet.

1. Under **Data drive**, prepare application data and create or unlock your
   encrypted credentials vault.
2. In **Cloud2OfflineWerk**, choose the service, a recognizable display name and
   a permanent connection ID. Enter the selected rclone remote and folder, for
   example `family:Documents`.
3. Keep scheduling disabled while testing. Choose **Open rclone setup assistant**
   or explicitly import an existing selected rclone configuration. A new OAuth
   login uses a second trusted computer with a browser and rclone; the terminal
   asks for the returned token with hidden input.
4. Choose **Import / check changes**, review the actual job result and any
   exceptions, then open representative files offline.
5. Enable scheduled imports after verification. They wait for manual vault
   unlock and source connectivity; jobs and checkpoints survive a restart.

The [cloud and NAS guide](CLOUD_CONNECTIONS.md) covers Google Drive/Docs, OneDrive,
Synology, authorization, retries and conflict resolution. Supported Google
Docs/Sheets/Slides receive separate editable and PDF copies. Unsupported objects
remain exceptions; importing files does not establish a complete account snapshot.

Transfers run from the source to the data drive. Local edits become retained
conflicts; remote deletions produce local records without deleting the archive.
Old copies are retained, so allow space for history as well as new files.

Existing cloud jobs under **Collection and source settings** remain available
with their old configuration. They are not automatically migrated or encrypted.
Import only the selected remote into the new vault, verify the new connection
and its recovery, then deliberately retire the old schedule and configuration.

## 8. Use your own files

Under **“Eigene Dateien”**, you can browse working files, cloud copies, knowledge archives, and maps. Small files can be downloaded through the browser. For large files, OfflineWerk shows the local path so that the browser does not create another large copy.

Use the **“OfflineWerk Dateien”** menu entry and your usual applications to add and edit files. **“OfflineWerk Dokumente”** opens the intended office application. Deliberately save your personal work on the data drive.

The provided native OfflineWerk launchers use the data drive for their profiles and workspaces. The dashboard browser instead uses a private temporary RAM profile so it can safely unmount the data drive. Small browser downloads disappear when that browser closes; save persistent copies through managed file tools. Applications you install separately, or launch directly through general system menu entries, may use their own storage locations. Check the selected folder when saving.

## 9. Update and keep track of storage space

The default schedule checks selected knowledge sources weekly and a configured world archive monthly. Cloud2OfflineWerk checks due connections roughly every five minutes against their individual intervals; selected login/manual-unlock checks also run then. Legacy cloud schedules remain daily. A computer that is switched off cannot update anything. A logged-in session, available data drive and reachable source are required; new cloud jobs also need the unlocked vault.

If a scheduled job is missed because the drive is missing or locked, you can update manually after connecting it. Simply plugging it in later does not necessarily start the missed job immediately.

While a large job is running, further write actions are blocked. Errors remain visible. A failed archive download does not replace a previously verified version.

**“Vorversion”** on a source and **“Vorversion aktivieren”** for the world archive make a retained edition available again. Verifying a large world archive can take a long time. Older versions continue to occupy space and are not removed automatically.

The content update buttons apply to your library. The operating system and applications follow the system update process and release notes for your OfflineWerk edition. Retest your most important offline functions after major changes.

## 10. Test your collection without a network connection

Run this test after initial setup and after important changes:

1. Disconnect Wi-Fi, network cables, and any other internet connections.
2. Restart the computer completely.
3. Connect and unlock the data drive.
4. Open “OfflineWerk” and run **“Bereitschaft prüfen”**.
5. Open knowledge articles, important personal documents, and some cloud copies.
6. Start CoMaps, search for relevant places, and plan at least one route you need.
7. If required, check actual reception from your GPS/GNSS device.
8. Try a retained previous version, or restore an important file from an independent backup.

The technical readiness check and **“Weltarchiv bereit”** each confirm a limited set of prerequisites. What matters in everyday use is whether your own content and devices work without a network connection.

## Common problems

| Status or problem | Next step |
|---|---|
| Data drive is missing | Connect it, unlock and mount it if necessary, then refresh the status. |
| Drive cannot be selected | Check the external connection, ext4 format, mount status, and write access. The system drive is not accepted as the data drive. |
| World archive is not ready yet | Check the missing files, last error, and displayed CoMaps compatibility. A completed plan is not a download. |
| “CoMaps öffnen” remains disabled | Check that the collection is complete and the correct device edition is installed. If the application is missing, consult the notes for the installed OfflineWerk edition. |
| Download failed | Check the internet connection, available storage, and error message, then try again. The previous verified archive version stays active. |
| Cloud sign-in no longer works | In Cloud2OfflineWerk, unlock the vault, reopen the rclone assistant if needed, and resume the blocked job. |
| Knowledge library contains no books | Fully download and verify at least one selected archive, then use “Wissen öffnen”. |
| Storage is running low | Stop starting large downloads. Review existing and older versions, along with your personal backups; do not delete files while a job is running. |

## Disconnect the data drive or use it on a replacement computer

Finish running jobs and close applications that use the data drive. Then safely eject it through the desktop before disconnecting it.

A replacement computer needs a suitable OfflineWerk system with the required applications. Connect and unlock the existing drive there and register it again. Reformatting is not part of adopting the existing collection. Access permissions and supported data formats must match the previous setup.

Keep suitable installation media available independently of the internet for this reason. A single data drive cannot protect against its own failure; keep an additional copy of irreplaceable files on a second storage device.
