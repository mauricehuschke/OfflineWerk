# Update OfflineWerk applications and content

English | [Deutsch](COMPONENT_UPDATES.de.md)

Existing OfflineWerk installations can receive compatible application, engine,
core and content updates without reinstalling the operating system. New
installation images are built separately. Personal records, collections and
update staging stay on the registered data drive; software is installed on the
system disk.

## Use the Updates page

Connect your registered data drive and open **Updates** in the dashboard.
OfflineWerk checks the installed package versions and shows the approved release
publisher keys. The normal online workflow needs no catalog URL, bundle path or
terminal command:

1. Choose **Check for updates**. OfflineWerk reads the signed stable-channel
   catalog for this computer's architecture from the OfflineWerk GitHub project.
2. Review the available component versions and any compatibility refusals.
   **Download updates** stages and verifies the required files on the HDD.
3. Choose **Install available updates**. This also downloads any required files
   that are still missing. Software installation opens the desktop's
   administrator authentication prompt; content-only updates do not need root.
4. After software activation, OfflineWerk pauses other application requests.
   Choose **Restart interface** on the update screen to load the new core and
   engines. The browser reconnects to the local session; your vault stays locked
   until you unlock it again. A complete OS reinstall is not required.

Current or newer installed versions are retained. The channel catalog is
cumulative, so skipping a release does not hide an earlier independent app
update. Only needed artifacts are downloaded, while the complete catalog
signature remains intact. A published version with different bytes is refused
when an earlier accepted receipt identifies that version.

A development build may have no enrolled publisher key or no published channel.
In that case the page reports the missing trust/release and refuses installation.
It does not invent an available version. An administrator must provide the
independently verified publisher policy when building or configuring the system.

## Choose automatic behavior

The default is **Check automatically**, every 24 hours. The logged-in manager
checks due work after startup and while it runs; the schedule survives restarts
on the data drive. Changing the settings takes effect at the next idle check.

| Setting | Automatic action |
|---|---|
| **Only when I check** | No scheduled network requests; use the buttons yourself. |
| **Check automatically** | Fetch and verify due catalog metadata; show available updates. |
| **Check and download** | Also download and verify needed software/content artifacts. Installation remains your action. |
| **Automatically update approved content** | Check and activate compatible signed content editions. Software changes stay available for your explicit installation action. |

Choose an interval between 1 and 168 hours. **Stable** is the normal channel;
**Preview** is for deliberately testing preview releases. Switching channels
never permits downgrading an already installed component.

Automatic content updates still enforce source/license declarations, signing
roles, compatibility and any required clinical reviews. A normal publisher
signature does not replace medical approval. Neither automatic mode enters an
administrator password, bypasses polkit nor silently installs executable code.

Without a network connection, installed collections remain available. Failed
checks/downloads retain their state and retry after a bounded delay, initially
five minutes and at most six hours. An absent/wrong data drive causes waiting,
not substitute writes to the SSD. Interrupted artifact downloads resume and must
pass their complete signed length and hash before activation. Work pauses when
another manager operation is running. An interrupted activation requires the
explicit recovery action described below.

## Preserve records and load new software

Before activation, OfflineWerk makes consistent backups of the affected app's
SQLite state, including connector instances. Content uses immutable editions;
older editions and personal notes/progress are retained. Software packages are
rechecked by a fixed privileged helper after protected copying. A system service
owns the APT operation so it is independent of the dashboard process and
logged-in user service. Keep the computer powered and the drive connected.

If you log in again while that system operation is still running, OfflineWerk
opens the maintenance screen and keeps application actions and interface restarts
blocked. It checks the fixed system service and its administrator-owned receipt,
not just the new dashboard process's job list. A stale unfinished operation after
a power loss is shown as recovery work: resume the verified component transaction
or recheck native/system software. An unreadable protected report remains blocked
and needs local administrator inspection; it is never reported as a successful
installation.

Administrative trust files are preserved as Debian configuration files. The
component installer refuses package removals and unavailable dependencies; it
uses approved packages already installed or present in APT's local cache rather
than silently changing system package sources. Native/system maintenance is a
separate operation in Updates.

Updates support the declared Debian 13 baseline, core API, data layout and app
state schemas. The current generic SQLite schema keeps application data in JSON
records, so many feature updates need no schema change. The optional packaged
`app-state-index-v1` migration adds a per-kind record index in a transaction,
retaining schema 1 and existing records. It can resume safely after interruption.
Unknown migration names and unsupported schema jumps are refused. No SQL or
migration program from a writable content archive is executed. Future breaking
schema changes need an explicitly supported package/migration path; they cannot
be made safe merely by assigning a higher version number.

Restarting the interface closes its credential vault. The local browser session
token may survive service restarts within the same boot in a protected runtime
file; it is replaced after reboot. Software activation suspends other app API
requests until a new process loads the installed code. Native programs you
opened separately should be closed before their packages are updated.

## Install an offline bundle

Obtain the complete bundle from an approved OfflineWerk release. Keep its
`catalog.json` and all named payloads together on your USB or data drive. In
**Offline update from USB**, enter that directory, choose **Inspect without
installing**, then **Apply verified bundle**. Inspection alone installs nothing.

The equivalent commands, run as your desktop user, are:

```bash
offlinewerk-components inspect /media/you/TRANSFER/offlinewerk-bundle
offlinewerk-components apply /media/you/TRANSFER/offlinewerk-bundle
```

Close the affected applications before a command-line software update and
restart the OfflineWerk interface afterwards. The dashboard path coordinates
its own maintenance screen. Every path checks signatures, key roles, expiry,
exact bytes, architecture, dependencies and data compatibility.

The advanced **Download a specific signed release** section still accepts an
approved catalog URL for a specific release. The corresponding command is:

```bash
offlinewerk-components fetch "$CATALOG_URL"
```

Set `CATALOG_URL` to the actual HTTPS catalog URL under this project's GitHub
releases. It reports a complete staged bundle for inspection and application.
The ordinary channel buttons do not require this manual step.

## Recover an interrupted update

Reconnect the same drive and keep the original bundle available. The Updates
page shows the unfinished transaction; choose **Resume verified transaction**.
Recovery rechecks the signature, expiry, bytes and compatibility. It preserves
the original backup and never overwrites later personal edits with old data.

```bash
offlinewerk-components recover
```

A missing drive, invalid signature, withdrawn version or expired catalog stops
further activation. To abandon remaining work when the original bundle is no
longer usable, enter the exact transaction ID on the Updates page and choose
**Abandon remaining steps**, or use:

```bash
offlinewerk-components cancel --transaction "$TRANSACTION_ID"
```

Already applied changes are retained. This action neither uninstalls software
nor restores an old database. Obtain a fresh approved bundle afterwards. A
failed system package transaction can still require administrator repair of
APT/dpkg; OfflineWerk never labels that condition as a successful update.

## Understand refusals

| State | What to do |
|---|---|
| `trust_unconfigured` | Enroll the publisher's independently verified public policy. |
| `invalid_signature`, `artifact_integrity` | Obtain the approved release again; do not disable verification. |
| `catalog_expired`, `clock_invalid` | Check the date/time and obtain current metadata. Existing content is not deleted. |
| `catalog_replay`, `unsafe_rollback` | Use a newer compatible release or a supported recovery path. |
| `version_conflict` | The publisher reused a version for different bytes; obtain a correctly versioned release. |
| `schema_incompatible`, `migration_unsupported` | Keep your data/backups and use a supported package/migration path. |
| `dependency_missing` | Install the required compatible engine/package through the supported update route. |
| `insufficient_space` | Provide room for the active edition, candidate, backups and reserve. |
| `component_revoked` | Stop using the withdrawn edition and obtain an approved replacement. |
| `update_pending` | Resume or explicitly abandon the unfinished transaction. |
| `restart_required` | Finish the operation and use **Restart interface**. |

The implementation has signed-content, persistent-state, controlled-failure and
real local HTTP tests. The desktop administrator prompt, systemd worker and
actual installed-host upgrade need validation on the built distribution. An
external drive is not its own backup; keep an independent copy of personal data
and recovery material.

Administrator/publisher details are in the
[component update maintenance guide](maintainers/COMPONENT_UPDATES.md).
