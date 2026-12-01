# Keep cloud and NAS files in OfflineWerk

English | [Deutsch](CLOUD_CONNECTIONS.de.md)

Open **Cloud2OfflineWerk** in the [OfflineWerk dashboard](DASHBOARD.md) to create a connection,
authorize it, import its files and review later changes. The downloaded files live
on your registered external data drive. You can read them with the network off;
downloading new changes still needs access to the selected source.

## Before your first connection

Prepare the application folders and create your encrypted credentials vault under
**Data drive**. Follow [Data drive and recovery](STORAGE_LIFECYCLE.md) if you have
not done this yet. Unlock the vault for setup and imports. Reading existing files
does not need the vault to be unlocked.

Keep enough space for the first download, a changed file's old and new copies,
and the data drive's 20 GiB operating reserve. Older versions and conflict copies
are retained; there is no automatic history pruning. The archive is not a second
physical backup. Include it in your separate-drive recovery routine.

## Create and authorize a connection

1. Select the service. Give the connection a recognizable name and a permanent ID,
   for example `family-drive`. IDs contain lowercase letters, digits, `_` or `-`.
   The `photos-` prefix is reserved for photo archive imports.
2. Enter the selected rclone remote and folder, for example `family:Documents`.
   `family` is the remote name in the rclone configuration, not your email address.
   Use separate connections for separate accounts or materially different scopes.
3. Set a checking interval and optional bandwidth limit. Leave the schedule off
   while testing the first import.
4. Choose **Open rclone setup assistant**. The terminal asks the supported
   provider questions. For OAuth services, follow its authorization instructions
   on a second trusted computer, then paste the returned token at the hidden
   prompt. The selected remote and backend are fixed by your connection.
   OfflineWerk encrypts the resulting configuration in its vault.
5. Alternatively, expand **Import an existing rclone configuration** and paste a
   configuration you explicitly selected. Only the matching remote section is
   retained. Unsupported options are rejected instead of silently ignored.
6. Choose **Import / check changes** and review the job and coverage exceptions.
   An accepted configuration remains **Configured — first import not verified**
   until the files themselves have been checked.

OfflineWerk does not create its own Google or Microsoft OAuth application.
Check the real consent screen and the requested account and permissions. An
organization can require administrator approval. Renew denied or revoked access
through setup, then choose **Resume / retry** for the blocked job.

The assistant always uses rclone's manual/headless authorization and never opens
the default browser on OfflineWerk. Its terminal configuration is temporary and
private. You need a second trusted computer with an internet-connected browser
and a compatible rclone version for a new OAuth login. Run the exact authorization
command displayed by the assistant there. Treat the returned authorization token
as a password. Existing configuration import remains available if you have already
completed authorization. The official
[rclone remote setup guide](https://rclone.org/remote_setup/) describes this flow.

## Google Drive, Docs, Sheets and Slides

Choose the **drive** backend and the **drive.readonly** scope. Select the intended
personal folder or shared-drive root. Granting access does not prove that every
shared file is visible; check the selected scope and sample files yourself.

Ordinary files retain their file format. Supported Google documents receive two
separate downloads:

| Source | Editable copy | Reading copy |
| --- | --- | --- |
| Google Docs | DOCX | PDF |
| Google Sheets | XLSX | PDF |
| Google Slides | PPTX | PDF |

The copies are associated by source object ID. OfflineWerk checks the source
before and after copying. If it changes during the run, the result stays
incomplete. PDF signatures and Office container structure are checked, but you
must still open representative documents to verify rendering, formulas and page
layout. This is not an atomic Google account snapshot.

Forms and other unsupported native objects appear as coverage exceptions. Missing
or invalid exports do not become empty successful files. Google documents can
also exceed the export service's limit: Google's `files.export` documentation
specifies a 10 MB exported-content limit. Comments, sharing permissions and full
revision history are outside this file import. See
[rclone's Drive export documentation](https://rclone.org/drive/) and
[Google's export API limits](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/export).

## Microsoft OneDrive

Choose **onedrive** and select the intended Personal, Business or document-library
scope in rclone. Confirm the account, drive and tenant shown by the provider.
The connection uses file reading and listing operations; it never uploads your
local edits or deletes remote files. Provider authorization may still request
broader permissions: inspect the consent screen.

OneNote notebooks are explicitly requested in listings and reported as unsupported
where exposed. They are not converted into usable offline notebooks. Shared and
organizational libraries need their own verified scope; visibility cannot be
inferred from a personal root. Consult the current
[rclone OneDrive limitations](https://rclone.org/onedrive/).

## Synology NAS

Enable HTTPS in **WebDAV Server** on the NAS. Create a dedicated account limited
to reading the intended shared folders. Use the **webdav** backend with vendor
**other**. Enter the exact NAS HTTPS address and configured port in rclone. The
certificate must match that hostname and be trusted by the OfflineWerk host.
Disabling certificate checks is not supported.

A reachable NAS on your LAN can still supply files when the public internet is
down. OfflineWerk checks the configured source directly; it does not first demand
a successful public-internet test. QuickConnect is not a WebDAV endpoint. See
[Synology's WebDAV access instructions](https://kb.synology.com/en-sg/DSM/tutorial/How_to_access_files_on_Synology_NAS_with_WebDAV)
and [its connection troubleshooting guide](https://kb.synology.com/en-my/DSM/tutorial/How_to_fix_WebDAV_connection_issues).

This connection imports files. NAS applications, system settings and restoring a
Hyper Backup archive need their own tools and recovery procedure.

## Later runs, edits and deletion

Enable the schedule after reviewing the first import. A login check still waits
for you to unlock the vault. Jobs and checkpoints survive a restart, but credentials
are not automatically unlocked at boot. An unavailable source is retried with a
delay, up to three automatic job attempts. Other failed runs wait for the configured
interval or your explicit retry. You can pause queued or running work.

Each run obtains a full metadata inventory, with provider pagination handled by
rclone, then copies changed files. There is no stored Google or Microsoft delta
cursor. If a provider supplies no usable content hash, apparently unchanged
ordinary files are read again to detect changes that their size or timestamp
would miss. Changed ordinary files are read a second time for byte verification;
budget roughly two downloads for those files. Hashless sources can require more
traffic. Google exports use the separate structural/source-observation checks
described above.

Remote deletion creates a tombstone in the local database. Your downloaded file
remains. If your local file differs from its last recorded copy, the incoming
remote version is kept separately as a conflict. **Keep local edit** retains your
edit as the active copy and continues to show incomplete coverage; **Use remote
version** preserves the edit in history before activating the verified remote
copy. A later remote change conflicts again with a retained local override.
Nothing is silently uploaded or deleted remotely.

| Job status | What to do |
| --- | --- |
| Queued / Running | Wait or pause the job. |
| Paused / Interrupted | Resume when ready; verified file commits are recovered first. |
| Source unreachable | Restore source connectivity; old downloads remain available. |
| Unlock or renew authorization | Unlock the vault or renew the provider login, then retry. |
| Data drive unavailable | Reconnect the registered drive and unlock again. |
| More free space needed | Review retained history and other data; no automatic deletion occurs. |
| Incomplete | Review exceptions, unsupported objects and local conflicts. |
| Selected scope verified | This observed scope passed its checks; open sample files offline. |

The last verified time is retained when a later run fails, while the current
status shows the failure. A successful old import is never presented as a fresh
successful download.

## Where your files are

Paths below are relative to the OfflineWerk data root on your HDD:

| Path | Contents |
| --- | --- |
| `apps/cloud/instances/<id>/files/originals/` | Imported ordinary files |
| `apps/cloud/instances/<id>/files/exports/editable/` | Editable Google exports |
| `apps/cloud/instances/<id>/files/exports/pdf/` | Google PDF exports |
| `apps/cloud/instances/<id>/versions/` | Previous versions, local edits and conflicts |
| `apps/cloud/instances/<id>/exports/last-run.json` | Bounded coverage report |
| `apps/cloud/instances/<id>/state.sqlite` | Private connection inventory and recovery journal |

Only the `files` subtree is intended for ordinary browsing and media indexing.
Do not delete `state.sqlite`, `staging` or `versions` to clear an error. After an
interrupted final rename, the previous copy can be in history until the next
worker recovers the pending commit. An interrupted individual download can be
restarted from its beginning; byte-offset resume is not promised.

## Capacity and verification limits

One selected root is bounded to 100,000 listed objects and 64 MiB per inventory
response. Split larger trees into separate connections. A file is bounded to 2 TiB
and actual free space plus the operating reserve; your 2 TB drive will reach its
space limit earlier. One source command has an eight-hour limit. These bounds
prevent an unlimited job from consuming the host indefinitely.

This implementation has automated evidence from actual local-rclone file
transfers, SQLite persistence, encrypted credential handling, interrupted commits,
conflicts and controlled Google export fixtures. Those fixtures do not establish
live Google/Microsoft account compatibility, NAS acceptance, OAuth browser behavior
or full-image hardware acceptance. Test your own selected sources and a cold
offline read before relying on them.
