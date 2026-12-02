# Keep Google Photos exports offline

English | [Deutsch](PHOTO_IMPORT.de.md)

OfflineWerk imports downloaded Google Takeout archives into your data drive. You
can import a complete starting collection, add later exports, and open the saved
originals without Google or an internet connection. Each import account has its
own database, originals and metadata.

Google's current Library API does not provide general access to an existing
photo library. Since 31 March 2025 its library-reading operations are limited to
content created by the requesting app; the Picker API grants access to selected
items. OfflineWerk therefore uses your downloaded Takeout exports for this
workflow. See [Google's API changes](https://developers.google.com/photos/support/updates).

## Before your first import

1. Connect your OfflineWerk data drive, register it in **Data drive**, and prepare
   the application data. See [installation](INSTALL.md).
2. While online, open [Google Takeout](https://takeout.google.com/), select Google
   Photos and check the included albums. For a full starting collection, select
   the entire photo library. Record the account and scope you selected.
3. Request an export, preferably ZIP or TGZ. Download **every numbered archive
   part** belonging to that export. Record the total number shown by Google.
4. Keep these archives in a clearly named export folder. They may be on your data
   drive or another mounted drive. Do not mix parts from different export dates,
   accounts or album selections. Do not unpack or rename the contained files.
5. Leave room for the original archives, imported originals, metadata and working
   space. During import OfflineWerk stages one file at a time and keeps the
   storage safety reserve. The archives are never deleted automatically.

Google can split one export into several archives. Changes made while an export
is being prepared may be absent from it. Follow the current
[Takeout download instructions](https://support.google.com/accounts/answer/3024190?hl=en-GB)
and keep the downloaded export until you have checked your local collection and
made an independent backup.

## Import a starting collection

Open **Photo imports** from the OfflineWerk dashboard to reach **Google Photos exports**.

| Field | What to enter |
| --- | --- |
| Import account ID | A stable local name beginning with `photos-`, for example `photos-personal`. Use a separate ID for each Google account. |
| Export ID | A new name for this particular export, for example `takeout-20261201`. Reuse it only when completing or retrying the same export. |
| Absolute archive paths | One existing archive path per line. These are paths on the OfflineWerk computer. |
| Total parts declared by the export | The total shown for the export, including parts you have not downloaded yet. Leave it empty if unknown; coverage then remains incomplete. |
| Export type | **Full baseline** for a complete starting export. |
| Selected Google Photos scope | **Entire library selected** or **Selected albums only**, matching your Takeout selection. |
| Previous export ID | Leave empty for a baseline. |
| Scope confirmation | Check only after checking the scope and downloading all declared parts. It starts unchecked. |

The usual numbered filenames, such as `takeout-20261201-001.zip`, are recognized
automatically. If your filenames do not contain part numbers, enter them
explicitly. Replace these examples with your own existing absolute paths:

```text
1|/media/moe/OfflineData/exports/takeout-20261201-001.zip
2|/media/moe/OfflineData/exports/takeout-20261201-002.zip
```

Select **Preview selected parts** to check the paths, sizes and numbering. This
preview does not yet verify the archive contents. Then select **Import and
verify**. You can use other dashboard views while the import runs. Refresh the
import state to see the result.

The importer reads originals and metadata in bounded chunks. It rejects unsafe
paths, archive links, special files, corrupt members and excessive expansion.
It does not run exported HTML, scripts or other archive content.

## Add missing parts or later exports

For a missing part or interrupted import, keep the same import account, export
ID, type and scope. Supply the missing archive parts or repeat the original
selection. A repeat verifies the supplied bytes again and deduplicates unchanged
originals. The same part number cannot silently acquire different bytes. If you
downloaded a replacement export, give that export a new ID.

For a later **complete** export, create a new export ID and select **Full
baseline** again. Existing identical originals share the same stored copy. This
is also the simplest way to establish a fresh starting point after a gap.

For an export containing **only new or updated data**, select **Incremental
export** and enter the immediately preceding export ID. Keep the same import
account and scope. Each earlier export in the declared chain must be locally
verified. If an intervening export is missing, import it first or create a new
full baseline. OfflineWerk cannot infer an export that was never declared.

Google documents an option for scheduled Google Photos exports containing new
or updated data when Google Photos is the only selected product. Check the
options actually offered for your account in the
[Takeout instructions](https://support.google.com/accounts/answer/3024190?hl=en-GB).
OfflineWerk imports archives you supply; this importer does not sign in to Google,
request exports or automatically download every scheduled export. A cloud
connection can separately download a delivery folder, after which you select
the downloaded archives here. See [cloud and NAS connections](NAS_PROVIDERS.md).

## Understand the result

**Declared export verified locally** means that all declared parts were read,
their contents were checked, the selected scope was confirmed, and supported
media metadata could be reconciled. For an incremental export, its declared
predecessor chain must also pass those checks. It does **not** prove that the
current Google account is completely backed up.

| Result or warning | What you should do |
| --- | --- |
| Archive parts missing | Download and import the listed part numbers using the same export ID. |
| Total part count unknown | Find the export's declared part count and repeat the import with that count. |
| Export scope not confirmed | Check your actual Takeout selection before confirming it. |
| Metadata needs review | Check the original archives for missing, invalid or ambiguous JSON sidecars. Keep the archives; do not treat this as complete. |
| Some originals have no resolved metadata | The originals are retained, but their metadata coverage is incomplete. Check for additional sidecar-containing parts. |
| Unsupported files retained privately | The bytes are preserved outside the media folder, but OfflineWerk cannot verify their meaning. |
| Previous export is incomplete | Complete the earlier export or start a fresh full baseline. |
| Import interrupted, cancelled or failed | Review the error, reconnect the correct drive if needed, and retry the same export. Completed originals remain. |

Cancellation is cooperative: select **Request cancellation** and wait for the
job to stop before ejecting a drive. Disk loss stops the operation instead of
creating substitute personal data on the system SSD. After reconnecting the
same registered data drive, repeat the import. An unfinished run remains
incomplete until a successful retry.

## Originals, dates and your own edits

Original media bytes remain unchanged. Identical originals found in several
albums, parts or exports are deduplicated by SHA-256. Different files with the
same name remain separate. The original filenames, archive member paths and
archive time information remain in the import database; raw JSON sidecars are
preserved separately.

Google capture timestamps are recorded when a sidecar can be matched
unambiguously. This does not rewrite EXIF data. TAR modification times are kept
when representable. ZIP headers contain a date and time without a timezone;
OfflineWerk retains that raw value and uses a UTC interpretation for the local
file's modification time. That local file time is not proof of the capture
timezone or capture date.

If you edit a stored original, a later import preserves your edited file and
stores the clean imported original separately. The import state reports the
preserved local edits. No cloud deletion removes a local original. Album
metadata is retained, but this importer does not recreate Google's complete
album, sharing, face-recognition or editing experience.

Within your registered `offlinewerk` folder, each import account uses:

| Location | Contents |
| --- | --- |
| `apps/cloud/instances/photos-personal/files/` | Imported original media, available to the media application. |
| `apps/cloud/instances/photos-personal/metadata/` | Private sidecars and retained unsupported export files. |
| `apps/cloud/instances/photos-personal/state.sqlite` | Import history, hashes, member paths, relationships and coverage. |
| `apps/cloud/instances/photos-personal/staging/` | Temporary work for an active or interrupted import. |

Use the dashboard for imports and do not manually edit the database. Back up the
whole registered library to a second device so that the originals, metadata and
database stay together. Copying only the media folder loses import history and
metadata relationships.

## Supported formats and limits

Supported containers are ZIP, TAR, TGZ, TAR.GZ and TAR.BZ2. Standard ZIP storage,
Deflate and Bzip2 compression are accepted. Encrypted archives, spanned ZIP
containers, TAR.XZ, ZIP-LZMA, links, device entries and sparse TAR files are
rejected. Takeout's separately numbered complete ZIP files are supported; a
single ZIP split into `.z01` segments is a different format.

The current import limits are 1,000 selected parts, 250,000 file members and
2 TiB of expanded file data per run, 32 GiB per member, a maximum expansion ratio
of 1,000 with a small-file allowance, and bounded archive directories and path
lengths. JSON interpretation is limited to 2 MiB per sidecar. Larger sidecars
remain preserved but unresolved. Very long incremental chains require a fresh
baseline after 128 predecessor levels. The data drive's available space and
safety reserve may stop an import sooner.

Photo recognition covers common JPEG, PNG, GIF, WebP, HEIC/HEIF, AVIF, TIFF, BMP
and raw-camera suffixes; video recognition covers common MP4, MOV, M4V, MKV, AVI,
MTS/M2TS, WebM and 3GP suffixes. Recognition preserves the bytes; actual playback
depends on the installed media software and supported codecs.

Automated checks use real temporary ZIP/TAR/PAX/gzip archives, real SQLite
databases and file copies. They cover multipart completion, repeated and later
exports, filename collisions, sidecar variants, local edits, corrupt and unsafe
archives, cancellation and simulated disk loss. These checks do not replace a
test with your own downloaded Google export, real USB disconnection, media
playback or a full 2 TB library on your hardware.
