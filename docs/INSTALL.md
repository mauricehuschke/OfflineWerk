# Installing and using OfflineWerk

English | [Deutsch](INSTALL.de.md)

OfflineWerk keeps your knowledge, maps, personal files and application records on a separate external data drive. The operating system and programs run on the system drive. This guide takes you from choosing an image to testing your own collection without a network connection.

**Current status:** No installation image has yet been approved through real hardware testing. The installation steps below describe the intended process for a suitable, approved image. A source archive or an individual application package is not a complete installation medium. An installed application also does not mean that its offline content is already present.

## 1. Choose the right device and image

| Your device | Intended image | What to check |
|---|---|---|
| 64-bit Intel or AMD PC or laptop | OfflineWerk PC image based on Debian 13 | Consult the device list for the specific release. A ThinkPad X270 with 8 GB RAM and a 128 GB SSD is an intended starting configuration, not yet a hardware approval. |
| Raspberry Pi 4 Model B or Raspberry Pi 5 with at least 4 GB RAM | Dedicated 64-bit OfflineWerk Raspberry Pi image based on Raspberry Pi OS 13 | The PC image does not work here. Other Pi models are not currently intended targets. |

For a PC, **8 GB RAM** and a **128 GB system SSD** are a sensible starting point. For a Pi, use at least **4 GB RAM** and a **32 GB microSD card**; **8 GB RAM** and **64 GB microSD** are recommended. Hardware acceptance remains outstanding for both families.

An **external 2 TB HDD or SSD** provides room for a larger collection. Capacity depends on the selected archives, personal files and retained editions; updates need additional working space. A Pi needs an adequate power supply and, where necessary, separate power for the data drive. Have a monitor, keyboard, mouse and internet connection ready for initial setup. Live map positioning additionally needs a compatible GPS/GNSS receiver.

## 2. Verify the system image and write it to boot media

Once an approved image is available:

1. Download the image explicitly identified for your device and its published SHA-256 checksum. Compare the downloaded file with that trusted published value using your file utility's checksum function. Do not use a file whose checksum differs.
2. Back up the target medium. In your image-writing tool, select the downloaded custom image and the correct target. Check its model and size: writing the image overwrites that medium.
3. Let writing and verification finish, then safely eject the medium.

**PC:** Use a sufficiently large USB installation stick. Keep the external data drive disconnected during operating-system installation.

**Pi:** Write the dedicated Pi image to the microSD card that will become the system drive. In Raspberry Pi Imager, skip operating-system customisation for user accounts or remote access; create your account locally at first boot. The library belongs on a second, separate drive.

## 3. Start OfflineWerk

### On a PC or laptop

1. Boot from the installation stick and follow the installer. Check language, keyboard, account and the selected system disk.
2. Confirm installation only on the disk you intend to use for the system and whose contents you have backed up. Installation can overwrite its existing operating system and files.
3. Choose a partition layout **without a disk swap partition or swap file**. OfflineWerk's intended memory policy uses compressed RAM when needed and disables hibernation and memory dumps.
4. Restart from the system drive, log in to the desktop and connect your external data drive.

### On a Raspberry Pi

1. Insert the prepared microSD card and connect the screen, keyboard, mouse, network and power.
2. Follow the local first-boot wizard to choose a username and password. There is no shared default account or default password.
3. Log in at the graphical Xfce login screen. The dashboard opens after login; connect your external data drive. This setup does not automatically enable remote access.

### Open the dashboard

Open **OfflineWerk** from the applications menu if needed. Use **Language** at the top to choose English or German. Start in **Data drive**, then use **Overview** to open applications. [Dashboard help](DASHBOARD.md) explains the status displays.

CoMaps, the local knowledge reader and the usual working applications belong in the appropriate image. A missing application or incompatible CoMaps version requires checking that image's release notes and device edition.

The private dashboard browser and vault require the supported memory policy. On an existing Debian installation, persistent swap, hibernation or memory-dump settings can block them. Have an administrator correct the reported settings and reboot before retrying. OfflineWerk does not automatically edit partitions or disable existing swap. This policy does not protect decrypted values from an administrator inspecting a running system.

## 4. Prepare your data drive

Use a separate external **ext4 USB drive** that is mounted and writable by your desktop user. The system disk is not a substitute. Choose the path that matches your situation.

### Register an existing drive

1. Mount the external ext4 drive in the desktop file manager. Unlock it first if you already use disk encryption. Check that you can create and remove a test folder.
2. In **Data drive**, choose **Find drives**. Compare the displayed mount point, filesystem UUID and size with your drive.
3. Choose **Use this drive**. Registration preserves existing files and does not format the disk.
4. Choose **Prepare application data**. This explicitly creates or migrates the application folders and databases on the registered drive. Existing collections remain in place. If interrupted, reconnect the same drive and retry; an unknown newer layout requires a compatible OfflineWerk version.

An existing OfflineWerk collection can be registered on another compatible host. If an unrelated `offlinewerk` folder prevents adoption, follow [data drive setup and recovery](STORAGE_LIFECYCLE.md) before changing it.

### Prepare a drive that needs formatting

**This erases all partitions and data on the selected physical disk.** Open your independent backup first to check it.

1. Close applications using the target and unmount its partitions in the desktop disk utility.
2. Under **Data drive**, choose **Inspect physical drives**, then **Preview preparation** on the correct drive. Review model, serial/WWN, capacity and partitions.
3. Type the exact displayed confirmation, then choose **Erase and prepare this drive**. Complete the separate operating-system authorization prompt. The plan expires after five minutes. **Cancel without erasing** cancels the preview; it cannot undo formatting that has already started.
4. Keep the drive connected until the checks finish. Choose **Use the prepared/restored drive**, then **Prepare application data**.

Preparation creates GPT and one ext4 partition. It does not enable whole-disk encryption or securely erase every old sector. A refused, busy or ambiguously identified drive must be investigated before proceeding. See the [complete drive guide](STORAGE_LIFECYCLE.md).

### Create the credential vault

Under **Data drive → Portable credential vault**, choose **Create vault** with a unique passphrase of at least 12 characters. Store a recovery copy separately; a forgotten passphrase cannot be reset. On later visits choose **Unlock** before setting up or running cloud imports. Unlocking is manual for each new session; idle sessions lock again.

The vault protects provider credentials. It does not encrypt photos, documents, the whole drive or old cloud configuration files. You can read already imported personal files while the vault is locked.

### Bring in existing files

Under **Import existing files**, enter an **Absolute source directory** and a **New import ID**, then choose **Import and verify**. A verified copy appears in `offlinewerk/library/imports/<import-id>/`; the source is preserved. Use a separate source directory and a new ID, with enough space for the copy. This does not silently merge or replace an earlier import.

## 5. Download and open knowledge archives

1. Open **Knowledge**. For additional sources, choose **Collection and source settings**, which opens the older collection page, currently in German. Its **Wissen & Karten** section contains **Eigene geprüfte Quelle hinzufügen**. Follow [content sources](../catalogs/README.md).
2. Back in **Knowledge**, choose **Update selected archive** for one archive, or mark **Include in updates** and choose **Update enabled knowledge collections**.
3. Keep the drive connected and wait for successful download and verification.
4. Choose **Open local Kiwix**, search for familiar terms and open articles and their needed images.

Selecting an archive does not download it. Check the actual installed edition and last successful update. Failed downloads leave the previous verified edition available. The **Collection and source settings** link is for these source and world-map controls; initial drive setup uses **Data drive**.

## 6. Prepare the complete world maps

Open **Maps**. For the detailed first-download plan, choose **Collection and source settings**, then **Wissen & Karten** on the German collection page.

1. Choose **1. Plan prüfen**. Check the proposed edition, all files and total size. Leave space for the new edition in addition to the current one.
2. Choose **2. Weltarchiv laden** and let downloading and verification finish. A completed plan or progress bar alone is not a ready archive.
3. Wait for **Weltarchiv bereit**. Return to **Maps** and choose **Open CoMaps navigation**; the desktop menu also offers **OfflineWerk Navigation**.
4. Test place/address searches, the map views you need and several actual routes without a network connection.

Later updates can also use **Plan world update** and **Download planned archive** under **Maps**. The archive contains all regions offered for the same edition. CoMaps uses the stored maps and profile on your data drive with its network access blocked.

Coverage and topographic detail vary by region. These maps do not supply current traffic information. Without a suitable GPS/GNSS receiver, map browsing and route planning do not provide a live position.

### Additional raster maps

**Open local raster maps** displays compatible raster MBTiles. This supplements CoMaps and does not provide address search or routing. Add approved sources through the collection settings; see [content sources](../catalogs/README.md).

## 7. Save cloud files and photo exports locally

### Cloud2OfflineWerk

Cloud sources need connectivity for new imports; a reachable LAN NAS also works without public internet.

1. Create or unlock the vault under **Data drive**.
2. In **Cloud2OfflineWerk → Add a connection**, choose the service, display name and permanent connection ID. Enter the selected rclone remote and folder, for example `family:Documents`, and choose **Save connection**. Keep scheduled imports off during the first check.
3. Choose **Open rclone setup assistant**, or **Import an existing rclone configuration** for the selected remote. New OAuth authorization uses a second trusted computer with a browser and rclone; follow the assistant and enter the returned token at its hidden prompt.
4. Choose **Import / check changes**. Review the result, exceptions and conflicts, then open representative files offline.
5. Choose **Enable schedule** after checking the import. Scheduled work needs the data drive, source connectivity, a logged-in session and a manually unlocked vault. **Resume / retry** continues interrupted jobs.

The [cloud guide](CLOUD_CONNECTIONS.md) and [additional cloud/NAS services](NAS_PROVIDERS.md) explain provider-specific setup. Supported Google Docs/Sheets/Slides receive separate editable and PDF copies. Unsupported objects remain exceptions; a file import does not prove a complete account snapshot. Local edits and previous copies are retained, and remote deletions do not delete the local archive. Allow space for that history.

Older cloud schedules and plaintext configurations are not automatically migrated or encrypted. Import the selected remote into the vault, verify the new connection and recovery, then deliberately retire the old configuration and schedule.

### Google Photos exports

Open **Photo imports**, or **Import Google Photos exports** in Cloud2OfflineWerk. This imports archives you have downloaded from Google Takeout; it does not automatically request or download your Google photo library.

Download every part of one export. Enter their absolute paths, the declared total, a stable import account ID beginning with `photos-` and a new export ID. Choose **Full baseline** for a complete starting export. Select **Preview selected parts**. Tick the scope confirmation only after checking the selected albums and all declared parts, then choose **Import and verify**. A later **Incremental export** also needs the preceding export ID and the same scope.

Missing parts, unresolved metadata or unsupported files remain visible as incomplete. Identical originals are deduplicated and local edits are preserved. Verification covers the declared export, not the current contents of your entire Google account. Follow [photo imports](PHOTO_IMPORT.md) for all fields and retry rules.

## 8. Use files, media and interactive guides

### Files and media

Use **Files** to browse the library, preview items, **Open document** or **Open containing folder**. The native menu entries **OfflineWerk Dateien** and **OfflineWerk Dokumente** currently keep these German names. Save documents under `offlinewerk/library/documents/`, and music, pictures and videos under `library/music/`, `library/pictures/` and `library/videos/` inside the same `offlinewerk/` directory.

In **Media**, choose **Index files** and continue any unfinished indexing. Search the resulting index, select files and **Save selected files** to a playlist or album. **Open in VLC** starts the installed player when the browser cannot play a format. Photos and cloud imports appear through their public file folders. See [Files](FILES.md) and [Media](MEDIA.md).

The dashboard browser uses temporary RAM storage. Small browser downloads disappear when it closes; save persistent copies through the managed file tools. Other applications can choose different save locations, so always check the destination. Do not manually edit managed archive/map editions or application databases.

### Interactive practice guides

Open **Preparedness**, **Outdoors** or **Repair and energy**, then choose **Install bundled practice guides**. This installs the supplied bilingual guides on the data drive without internet. Open a lesson, work through its steps and checklists, then **Save practice record** for your notes and progress.

**Show optional 3D illustration** opens the local schematic viewer where available. Text, checklists and notes remain usable without 3D support. The guides cover household outage planning, tent/tarp practice, knots, permitted outdoor fire practice and equipment safety; their limits and source/review dates are part of each lesson.

**First aid** separates **Learning** and **Emergency information**. No approved clinical pack is bundled. A body schematic is not treatment guidance; clinical editions remain unavailable until independent approvals pass. See [interactive guides](INSTRUCTIONS.md).

## 9. Update and keep track of storage space

Knowledge and map controls update their selected collections. Their default schedules check knowledge weekly and a configured world archive monthly. Cloud2OfflineWerk checks due connections against the intervals you set. A powered-off computer, unavailable drive, locked vault or unreachable source cannot complete the corresponding work. Review failures and retry when prerequisites return.

**Updates** manages separately versioned applications, connectors and content. For an approved release, use **Download to data drive**, or enter the absolute directory of a complete bundle brought on USB. Choose **Inspect without installing** before **Apply verified bundle**. Software installation requests administrator authorization; follow any request to restart the session.

This development version supplies no project release key or promise of published signed bundles. `trust_unconfigured` means an administrator must first enroll an independently verified publisher key. The operating-system image remains a separate release. See [application and content updates](COMPONENT_UPDATES.md).

Keep space for active content, candidate editions, retained versions and independent backups. Failed downloads do not activate incomplete editions. **Use previous archive** under **Maps** can reactivate a retained world edition; old editions continue occupying space. Do not delete collection files during a job.

## 10. Test your collection without a network connection

After initial setup and important changes:

1. Disconnect Wi-Fi, network cables and other network connections, then restart the computer.
2. Connect and mount the registered data drive. Open **OfflineWerk** and check **Overview** and the individual applications. The credential vault is needed for new authenticated imports, not to read existing files.
3. Open knowledge articles, important documents, cloud copies and imported photos. Play music/video, including a file in VLC.
4. Open a practice guide, save a note and reopen it. Try any optional 3D illustration you intend to use.
5. Start CoMaps, search relevant places and plan a needed route. Check the actual GPS/GNSS receiver if you use one.
6. Test a separate recovery copy of an important file from your independent backup.

A local readiness result proves only the checks it performs. What matters is whether your content and devices work in this actual offline test. Keep the system date correct for update and review-expiry checks.

## Common problems

| Status or problem | Next step |
|---|---|
| Drive missing or cannot be selected | Check the correct external drive, ext4, mount status and write access, then **Find drives**. Never format an existing library to resolve a missing mount. |
| Application asks for preparation | Under **Data drive**, choose **Prepare application data** on the registered drive. |
| Vault/private browser blocked by memory policy | Have an administrator correct the reported swap, hibernation or memory-dump settings and reboot; do not bypass the check. |
| Knowledge library is empty | Download and verify an archive, then **Open local Kiwix**. |
| World archive or CoMaps unavailable | Check missing files, compatibility and the selected device edition. A completed plan is not a completed download. |
| Cloud job or photo import is incomplete | Read the exceptions. Unlock or renew cloud authorization, provide missing export parts, or use the documented retry procedure. |
| Media search misses files | Choose **Index files** and continue an incomplete scan; check the selected folder and filter. |
| Storage is running low | Stop starting large downloads and review retained versions and backups after current jobs finish. |

## Disconnect the data drive or use it on a replacement computer

Finish jobs and close native applications using the drive, including VLC and unsaved documents. Under **Data drive**, choose **Lock and safely unmount** and wait for success before unplugging. A busy drive is refused; resolve the reported use instead of forcing removal.

For backups, use **Independent backup and restore** with a new directory on a **second physical ext4 USB drive**. **Create backup**, then **Verify backup**. **Restore separately** creates a separate recovered collection without overwriting newer edits. Whole-library recovery onto an empty replacement drive has an additional confirmation; follow [data drive setup and recovery](STORAGE_LIFECYCLE.md).

A replacement computer needs a compatible OfflineWerk system and applications. Register the existing data drive there without formatting; preserve its library identity and use the original vault passphrase. Keep installation media and irreplaceable files on an independent second device. One data drive cannot protect against its own failure.
