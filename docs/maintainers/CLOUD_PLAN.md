# Cloud2OfflineWerk: connector and synchronization plan

English | [Deutsch](CLOUD_PLAN.de.md)

**Status: proposal, not implemented. Research checked on 1 December 2026.** This
document specifies a possible expansion of OfflineWerk. It does not announce
working provider integrations, an approved OAuth application, or a tested backup
of a real account. No account was connected and no private files were downloaded
for this plan. Read it alongside the [platform plan](PLATFORM_PLAN.md) and
[content plan](CONTENT_PLAN.md).

## 1. Goal and existing baseline

Cloud2OfflineWerk should turn selected cloud and NAS content into ordinary,
locally usable files on the registered external drive. Applications and their
approved runtime versions stay on the system drive. An initial import establishes
the collection; subsequent runs fetch changes. Browsing downloaded files must
work without the provider, its sign-in service, or the source NAS.

The existing [CloudManager](../../src/offlinewerk/cloud.py) invokes one-way
`rclone copy`, preserves overwritten files with `--backup-dir`, and records runs
in JSON. It does not delete local files when they disappear remotely. This is
useful file versioning, but not a consistent account-wide snapshot. There is no
connector-owned SQLite inventory, durable provider change cursor, or managed
Google Photos import in that implementation. The plan retains these conservative
copy semantics while adding explicit inventories, export rules, and recovery.

“Incremental” needs two visible meanings: **changed-file copying after a fresh
listing**, and **provider change tracking from a durable cursor**. Neither means
that only changed blocks within a large file are transferred. The interface must
state which method each connection actually uses.

## 2. Provider scope and delivery order

The entries below are planned capabilities. A connector is enabled only after
its authentication, data coverage, and offline acceptance tests pass.

| Source | Planned first import and updates | Boundary and priority |
| --- | --- | --- |
| Google Drive, Docs, Sheets, Slides | Download ordinary files; create explicit document exports; later own the [Drive changes feed](https://developers.google.com/workspace/drive/api/guides/manage-changes). | First cloud release. Personal drives first; shared drives and delegated access need separate fixtures and consent checks. |
| OneDrive | Ordinary files through a tested transport, followed by durable [Graph delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta?view=graph-rest-1.0). | First cloud release. Qualify Personal and Business/SharePoint separately; copying files does not establish support for OneNote or every Microsoft 365 object. |
| Synology | Read selected folders through [SMB](https://kb.synology.com/en-global/DSM/help/DSM/AdminCenter/file_winmacnfs_win), [SFTP](https://kb.synology.com/en-global/DSM/help/DSM/AdminCenter/file_ftp_sftp), or [HTTPS WebDAV](https://kb.synology.com/en-global/DSM/help/WebDAVServer/webdav_server); compare later inventories. | First protocol release. Use a dedicated read-only account. NAS applications and backup repositories are separate formats. |
| Nextcloud | [WebDAV with an app password](https://docs.nextcloud.com/server/stable/user_manual/en/files/access_webdav.html), selected folders, then inventory comparisons. | First protocol release. Files do not automatically include calendars, contacts, conversations, or server configuration. |
| Generic WebDAV, SFTP, SMB3 | Reusable protocol adapters, explicit roots, metadata scans and changed-file downloads. | First protocol release. A protocol name does not promise a durable change feed or identical metadata on every server. |
| Google Photos | Import a full Takeout baseline, then scheduled exports of new/updated content; optionally collect delivered archives through another approved connector. | Early archive-import workstream. No promise of unrestricted live-library API synchronization. |
| Dropbox | File import, followed by a persisted [folder cursor](https://docs.dropboxapi.com/dropbox-api/docs/detecting-changes). | Second cloud release. Paper, shortcuts, team spaces, and other nonstandard objects need explicit handling. |
| S3-compatible storage | Read a selected bucket/prefix; compare keys, versions and available metadata; retrieve changed objects. | Second cloud release. Test each service; listing pagination is not automatically a durable change log. |
| QNAP and TrueNAS | Reuse qualified file protocols and read-only shares; test the actual model and server version. | Second NAS qualification. [QNAP permissions](https://docs.qnap.com/operating-system/qts/5.1.x/en-us/conflicts-in-shared-folder-permissions-54363A37.html) and [TrueNAS SMB configuration](https://www.truenas.com/docs/scale/26/systemsettings/services/smbservice/) are setup references, not blanket compatibility claims. |
| iCloud and Proton Drive | Evaluate authentication, export completeness, recovery, and supported client versions first. | Optional research only. Do not list as supported because a third-party backend exists. |

Synology multi-version `.hbk` repositories require Synology's backup tools;
they are not ordinary document trees. Preserve such a repository as an archive
only with a tested offline restoration route, or import files extracted through
an approved restoration workflow. Do not mark the underlying documents readable
merely because the container was copied. See [Synology Hyper Backup](https://kb.synology.com/en-global/DSM/tutorial/Quick_Start_Hyper_Backup).

## 3. Google documents need an export policy

Store binary Drive files as delivered. For native Google documents, plan two
separate variants: a PDF reading copy and an editable ODF or Office copy. Select
supported formats by document type; CSV is not a complete spreadsheet substitute
because Google's export covers only the first sheet. Available formats must be
checked against [Google's export table](https://developers.google.com/workspace/drive/api/guides/ref-export-formats).

An rclone list such as `--drive-export-formats pdf,odt` chooses the **first
supported format**, not both. Dual exports therefore need distinct jobs and
destinations, for example `exports/pdf/` and `exports/editable/`, tied to the same
remote object and export policy. See [rclone's export behavior](https://rclone.org/drive/#import-export-of-google-documents).

The [Drive `files.export` endpoint](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/export)
limits exported content to 10 MB. Oversized or unsupported exports must remain
visible as incomplete, with a provider-approved alternative or manual export
workflow. Do not silently substitute an online shortcut, empty PDF, or a preview.

Record remote ID, observed revision/version metadata, source MIME type, export
MIME type, time, local hash, and converter policy. Recheck the remote version
around paired exports; if it changes, retry or label the variants inconsistent.
Google comments, revision history, formulas, embedded links, and layout fidelity
need their own coverage declaration. PDF does not imply PDF/A. Test converted
documents in the installed reader and editor without the network.

## 4. Google Photos: supported export routes and limits

Since 31 March 2025, the Library API has been restricted to app-created content;
the Picker API provides user-selected items. [Google's API changes](https://developers.google.com/photos/support/updates)
and [rclone's Photos limitations](https://rclone.org/googlephotos/) rule out using
that backend as a full-library downloader for an existing personal collection.

Takeout is a different route. Its current help describes scheduled exports every
two months for one year and, when Photos is the only selected product, exports
of new and updated data. Scheduled exports are unavailable under Advanced
Protection. Archives can be delivered through supported cloud destinations or
download links. See [Google Takeout Help](https://support.google.com/accounts/answer/3024190?hl=en-GB).

The proposed assistant should explain the selection, schedule, destination,
required destination capacity, and renewal date. The user authorizes the export
at Google. OfflineWerk then watches an explicitly configured delivery folder,
or accepts archive files the user downloads. It must not scrape credentials,
read the mailbox without separate authorization, or pretend that scheduling an
export guarantees unattended local delivery. Two-month exports are not daily
freshness, and a one-year schedule needs renewal.

Import all archive parts before confirming an export set. Keep original
archives, media bytes, JSON sidecars, album relationships, and export provenance;
reject unsafe archive paths. Separate original media from thumbnails and
generated viewing copies. Reserve space for archives, extracted data, variants,
and history, not just compressed download sizes. Match duplicates without losing
distinct album
membership or edited variants. Do not infer identity from filenames alone.
Missing parts, unpaired metadata, and uncertain duplicate matches remain visible.
Preserve the quality supplied by the provider; an importer cannot recreate
original pixels or metadata already lost upstream.

Track the export identity, coverage period, and expected parts when the provider
supplies them. If a reliable completion list is unavailable, require explicit
confirmation and retain an unknown-coverage status; consecutive archive names
are not proof. A missed or incomplete incremental export leaves a gap. Do not
assume a later export repeats it: recover the missing set or establish a new
full baseline before claiming continuous coverage.

### Data Portability is not a Photos workaround

The [current complete scope list](https://developers.google.com/data-portability/user-guide/scopes)
does not list a Google Photos library scope. `dataportability.maps.photos_videos`
means contributions to Google Maps. We therefore do **not** base the Photos plan
on this API.

For supported data categories, [time-based access](https://developers.google.com/data-portability/user-guide/time-based)
permits recurring exports with consent for 30 or 180 days and an interval of at
least 24 hours. [Time filters](https://developers.google.com/data-portability/user-guide/time-filter)
apply only to listed resource groups. This is a later connector candidate, not
a universal incremental API.

Availability depends on Google's [country and account eligibility list](https://support.google.com/accounts/answer/14452558?hl=en);
Germany is listed, while some organizational, under-18, and Advanced Protection
accounts are excluded. [OAuth configuration](https://developers.google.com/data-portability/user-guide/configure-oauth)
requires separate portability consent: its scopes cannot be mixed with other
Google scopes, and refresh tokens issued in testing mode expire after seven
days despite a longer selected access period. Public availability
also depends on [application verification](https://developers.google.com/data-portability/user-guide/overview),
including any applicable security assessment. A verified scope and account
test would be required before adding any supported category to the product.

## 5. Separate connector databases in one repository

Keep one repository and shared interfaces for jobs, storage leases, credentials,
and status reporting. Each connector owns its implementation, tests, migration
history, and release version. Use a separate SQLite database per connector
instance/account, on the external drive. A broken or migrating Dropbox inventory
must not prevent access to Drive files or the knowledge library.

The platform plan owns final paths. A proposed instance layout is
`apps/<connector_id>/instances/<connection_id>/`, containing `state.sqlite`,
`files/`, `versions/`, `staging/`, and metadata exports. This is a future layout,
not an existing migration instruction. Store secret references, not credentials,
in the inventory.

| Inventory area | Required records |
| --- | --- |
| Connection | Provider/account identity, selected roots, permissions, capability and export-policy versions |
| Objects and variants | Stable remote IDs where available, original names/parents, revision evidence, local paths, hashes, byte counts, export format, metadata provenance |
| Work and progress | Jobs, attempts, pending pages, durable work items, completed cursor, cancellation state, last successful import, errors and coverage exceptions |
| Retention and recovery | Remote absence observations, previous local versions, user edits, schema version, migration and restoration evidence |

Use bounded transactions and one writer per instance, with the shared platform
arbitrating heavy writes to the HDD. Keep live databases on local ext4, not on
the source network share. Start with a conservative journal configuration;
adopting WAL requires explicit recovery/ejection tests and keeping its companion
files intact. [SQLite's WAL rules](https://www.sqlite.org/wal.html) matter here.
Use the [SQLite backup API](https://www.sqlite.org/backup.html) for consistent
database backups before migrations; copying only an open database file is not
the proposed backup procedure.

Migration from today's JSON/rclone layout should be opt-in: inventory existing
`cloud/<profile_id>/` files in place, preserve their history, record unknown
remote identities, and
avoid redownloading or moving everything on first startup. Export readable
manifests so that recovery is not entirely dependent on one database.

## 6. Initial import and durable incremental work

1. **Preflight:** verify the registered drive, ownership, free-space reservation,
   unlocked credentials, target reachability, and selected scope. Enumerate
   without writing to the provider.
2. **Inventory:** page through the selected source. Store stable IDs and exact
   scope boundaries; detect name collisions, shortcuts, inaccessible items, and
   objects requiring export. A failed listing is not an empty source.
3. **Plan:** persist work before downloading. Use an idempotency key consisting
   of connection, object identity, observed revision, and export policy. A
   repeated page or retried job must not create spurious versions.
4. **Transfer and verify:** stream into an instance-owned staging file. Resume
   only when the remote version and range semantics still match. Verify available
   provider checksums, calculate a local SHA-256, and validate the format.
5. **Commit:** flush and atomically replace the individual local variant, then
   commit its database record. Journal this boundary for crash reconciliation;
   a database transaction alone cannot make arbitrary filesystem writes atomic.
   An older retried job must not replace a newer completed version.
6. **Checkpoint:** retain intermediate page state with the durable work queue.
   Advance the completed source cursor only when its required work has been
   materialized, or report explicit unresolved exclusions. Show partially
   imported collections honestly; this is not an account-wide atomic snapshot.

For Drive, capture the start token before initial enumeration, reconcile changes
after that scan, and retain the new completed token only at the commit boundary.
Use the official [changes protocol](https://developers.google.com/workspace/drive/api/guides/manage-changes)
rather than a timestamp-only cutoff.

For OneDrive, initialize with delta enumeration, follow `@odata.nextLink`, then
retain `@odata.deltaLink`. A `410 Gone` requires a fresh enumeration. Keep local
versions while rebuilding the inventory; do not apply the documentation's
bidirectional upload/delete examples to this one-way archive. [Graph delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta?view=graph-rest-1.0)
documents that recovery. Rclone's [`--onedrive-delta`](https://rclone.org/onedrive/#onedrive-delta)
optimizes recursive listing; it does not establish our durable checkpoint model.

Dropbox cursors can require a rescan after a `409 reset`, as described in its
[change tracking guide](https://docs.dropboxapi.com/dropbox-api/docs/detecting-changes).
NAS/WebDAV/S3 adapters without an approved durable feed perform complete metadata
reconciliation and skip unchanged files. Periodic rescans remain available even
for cursor-based adapters. Scope changes invalidate the old coverage claim.

## 7. Setup, authentication, and portable secrets

Extend the existing setup experience with a provider-specific assistant: explain
coverage and permissions, authenticate, select roots and export formats, estimate
space, perform a small readable-file import, then offer the first full job and
schedule. Include provider-specific help for tenant consent, app passwords, NAS
read-only users, host keys, and certificate errors. Do not tell users to disable
TLS checks or install arbitrary web scripts.

Request the least read access that covers the chosen collection. Drive's
[`drive.readonly`](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
is broad and restricted; a folder choice narrows our behavior, not that token's
authority. Microsoft delegated file-read permissions and narrowly scoped NAS or
object-storage credentials should be qualified per operation. A backend that
requires broader grants must not be presented as technically read-only.

The public distribution needs a maintained OAuth application, published privacy
information, approved redirect flows, required provider verification, and a
revocation/reconnection path. Rclone currently warns that its shared Google
client ID is being retired during 2026; relying on it is not a release strategy.
See [rclone client configuration](https://rclone.org/drive/#making-your-own-client-id).

Plan an encrypted vault on the external drive. By default, the user enters a
passphrase manually; it is held only in RAM for the unlocked session and is not
persisted. Storing an unlock secret in a local credential service is a separately
enabled exception to the HDD storage rule. Before enabling it, explain the exact
host storage location, its protection, and the portability consequence: this
unlock method stays on that computer and does not travel with the data drive.
Provide a way to delete the saved host secret without deleting the vault or
archived files, and retain manual unlocking and offline recovery instructions.

The same rule applies to unattended jobs. Without the separately enabled host
storage exception, they can use an already unlocked vault but must otherwise
wait for the user; scheduling must not silently persist an unlock secret. Keep
the unlock secret separate from the vault. Temporarily decrypted credentials
belong in private RAM or RAM-backed runtime storage, not command lines or logs.
Use owner-only directories/files and verify ownership after moving the drive
to another computer. Permissions such as `0600` do not encrypt a stolen drive.

Connection databases, filenames, tokens, export URLs, private keys, and real
account fixtures must never enter GitHub, release archives, or support bundles.
Support exports are local, opt-in, and redacted. Disconnecting an account revokes
or removes its credentials separately from deleting archived files.

## 8. Startup checks and background jobs

The desktop must open promptly with cached status. Schedule bounded background
checks after login, drive unlock, and source connectivity changes. Missing
internet must not block boot or disable reading local files. Reachability is
source-specific: a LAN NAS can be reachable during an internet outage.

Before a job, check disk identity/space, connector/database compatibility,
credential availability, and a plausible clock for TLS/OAuth. Report clock
problems rather than bypassing verification. Use monotonic time for running-job
timeouts. Coalesce missed schedules into one catch-up attempt; do not replay
every missed day. Allow quiet hours, metered-network and battery policies.

Respect provider retry delays; use bounded exponential backoff with jitter for
transient failures. Authentication rejection should request reconnection, not
loop indefinitely. Cap concurrent transfers and share the platform's storage
budget with maps and knowledge downloads. Keep schedules per connection: daily
checks are a reasonable proposal for files, but Photos delivery follows its
actual export schedule.

Each connection's status should show its selected scope, scan/cursor/archive
method, last completed local capture, last attempt, next action, pending or
unsupported items, and space occupied by current files and history. Unknown
counts remain unknown. Distinguish waiting for the drive, missing connectivity,
expired authorization, required rescan, and unreadable content. Do not equate
a recent successful attempt with proven remote freshness. Required unresolved
items prevent a complete-collection claim; already downloaded files remain
available for reading.

Cancellation stops new work, terminates transfers within a bounded grace period,
persists resumable state, and leaves completed files readable. Shutdown and safe
ejection flush jobs and databases. After unplugging, reconnect by registered
drive identity; never fall back to writing into an empty system-drive mount
directory. A crashed job becomes interrupted, not successful.

## 9. Retention, edits, and evidence

Remote deletion, lost permission, an unavailable share, and an intentionally
excluded folder are different observations. Record them without automatically
deleting the last local copy. Explicit cleanup should preview affected versions,
respect user retention rules and protected items, and require sufficient evidence
that another required copy is not being removed. Low space pauses transfers;
it must not silently erase the safety history.

Open downloaded originals for reading. Editing creates a fork in the user's
working-files area, linked to its source version. Also detect unexpected edits
inside managed directories and preserve them before replacement. Cloud2OfflineWerk
does not upload those changes or infer a merge policy.

Keep separate evidence for transport completion, provider checksum comparison,
local integrity, format readability, and user acceptance. A local SHA-256 is
useful for later corruption checks but does not prove equivalence to a remote
original when the provider supplies no comparable digest. An S3 ETag is not
universally an MD5 checksum; [AWS documents the exceptions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html).
Declare the actual evidence level and remaining exceptions.

## 10. Acceptance and implementation sequence

First implement the inventory/job contract and legacy adoption with NAS/WebDAV
fixtures. Next qualify Drive document exports and OneDrive file import, then
their durable cursors. Develop the Photos archive importer alongside this work;
automatic retrieval of delivered archives follows only after complete multipart
imports pass. Add Dropbox/S3 and additional NAS models afterwards. iCloud,
Proton, and eligible Data Portability categories remain separate evaluations.

Each connector release must pass restart/cancellation, full-drive, unplugging,
duplicate pages, stale cursors, scope changes, credential expiry, renamed files,
remote deletion, and local-edit preservation cases. Test bounded memory on the
8 GB laptop profile and migration/rollback of that connector's own database.
Use synthetic or explicitly authorized test accounts; no private datasets in CI.

Offline acceptance must cold-start the actual readers: PDF search/pages; editable
documents, spreadsheets and slides in LibreOffice; images at meaningful resolution
with timestamps and sidecars; videos with working codecs; archives by extraction;
and provider-specific exceptions such as shortcuts or notebooks. Record failed
or untested types rather than claiming that a successful copy made them usable.

Publish connector code and migrations through reviewed, signed update packages
compatible with the platform contract. Keep connector versions independent of
content freshness, preserve the previous executable and database backup, and
test reversal before activation. Content downloads must never execute new
connector code. API changes require maintained releases even when the Debian
base deliberately remains conservative. Final acceptance is a readable,
recoverable offline collection, not a green transfer counter.
