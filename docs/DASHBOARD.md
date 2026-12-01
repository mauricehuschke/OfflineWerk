# Your OfflineWerk dashboard

English | [Deutsch](DASHBOARD.de.md)

Open **OfflineWerk** from the applications menu. The dashboard works locally;
you do not need an internet connection to open it. Use **Language** at the top
to switch between English and German.

## First use

1. Connect your external data drive and open **Data drive**.
2. Select **Find drives**, check the mount point and filesystem UUID, then choose
   **Use this drive** for your existing writable ext4 USB drive.
3. Choose **Prepare application data**. This creates the application databases
   and folder structure on that drive, with a recovery record of the previous
   layout. Existing maps, knowledge archives, cloud copies and work files stay
   in place.
4. Return to **Overview** and open an application.

Reading status never starts this preparation automatically. A newer unknown
layout or a different drive blocks data access. If preparation was interrupted,
repeat it with the same drive; the recorded attempt is resumed. If existing JSON
configuration changed meanwhile, preserve the old recovery snapshot and restart
the migration explicitly through the documented maintenance API.

## Drive preparation, vault and recovery

**Data drive** also offers **Inspect physical drives**, a device-bound erase
preview, verified directory imports, the portable credential vault, independent
backup/restore and safe unmount. Preview and cancellation do not format a drive.
Read [data drive setup and recovery](STORAGE_LIFECYCLE.md) before erasing or
restoring. A new backup requires a second physical ext4 USB drive.

The dashboard's browser profile and small browser downloads are temporary RAM
files. They disappear when this browser closes. Save persistent files through
the managed file tools onto your data drive. This lets the dashboard stay open
while you safely unmount that drive.

## Readiness and personal records

An application card shows its current readiness. An installed program does not
mean that its collections have been downloaded. **Not installed**, **Incomplete**
and **Unavailable** require different actions: install the application, finish
the selected collection, or reconnect/unlock the expected drive.

Knowledge and maps include personal records. Give a record a title and text, then
select **Save**. Records are stored on your registered drive. The overview search
finds these records through each application's search interface. This is not a
full-text search across every ZIM, video or cloud account; Kiwix and native maps
keep their own search functions.

## Practical guides

For practical learning, open **Preparedness**, **Outdoors** or **Repair and
energy** and select **Install bundled practice guides**. Read the steps, keep
checklists and save your notes before changing views. These work without 3D.
See [interactive guides](INSTRUCTIONS.md). **First aid** distinguishes learning
from emergency information and shows the absence of an approved clinical pack.

**3D examples** opens the local schematic viewer. Suitable guides can embed the
same viewer; a local panorama opens from **Media → Open panorama**. Text and 2D
remain available if WebGL 2 fails. See [3D illustrations](3D_GUIDES.md).

## Independent updates

Under **Updates → Show component versions**, check the software on this computer,
even when the data drive is absent. Missing or incompatible packages are listed
separately. A source checkout is labelled explicitly; it does not prove that those
versions are installed as Debian packages. Removing an application does not erase
its personal records from the data drive.

Open **Updates** to inspect signed local bundles, download an approved release,
apply compatible components or resume an interrupted transaction. The first
release requires administrator enrollment of a verified publisher key.
[Application and content updates](COMPONENT_UPDATES.md) explains the workflow.

## Existing collections

**Cloud2OfflineWerk** guides you through supported cloud and NAS connections,
first imports, scheduled checks and conflict review. Unlock the portable vault
before setup or imports. The [cloud guide](CLOUD_CONNECTIONS.md) explains the
manual authorization, Google document exports and coverage limits. Jobs survive
restarts; the vault still requires manual unlock. Existing legacy cloud jobs
and their plaintext configuration are not automatically migrated or encrypted.

**Photo imports** opens the [Google Photos archive importer](PHOTO_IMPORT.md).
Supply downloaded Takeout parts and their declared scope, inspect coverage and
retain the originals alongside their metadata. [Additional cloud and NAS services](NAS_PROVIDERS.md)
share the guided connection workflow.

**Files**, **Knowledge**, **Maps** and **Media** now have shared dashboard views.
Use [Files](FILES.md) to browse and preview your collections, and [Media](MEDIA.md)
for playback, subtitles, playlists and albums. Knowledge opens the local Kiwix
reader; Maps opens CoMaps or your local raster maps. Personal knowledge/map
records remain below their collection controls.

The **Collection and source settings** link opens the existing collection
controls, currently in German. These retain advanced source configuration,
world-map management, legacy cloud copies and the extra raster-map viewer.
Your local session carries across.

## A missing drive or connection

**Offline help** opens the English or German HTML guides included with the core
package. Reading them needs neither the data drive nor internet access. If the
private browser or credential vault is blocked, follow [memory protection](MEMORY_POLICY.md)
and run `offlinewerk memory-policy` to see the failed checks.

The dashboard and help remain reachable when the drive is absent. Personal
records and collections remain unavailable until the correct drive returns.
OfflineWerk does not save substitute personal files on the system drive.

Existing local collections can be used without the internet. Downloads and
provider authorization require the appropriate network connection. A local
readiness result does not replace testing your actual hardware offline.

See [installation and usage](INSTALL.md) for the existing tools and collection
workflow.
