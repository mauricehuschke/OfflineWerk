# Application state and layout migration

English | [Deutsch](APP_PLATFORM.de.md)

The M1 backend introduces a packaged application registry and separate SQLite
state for each application. It runs in the existing unprivileged manager and
uses the registered external ext4 volume. It does not qualify hardware, install
instructional content or turn every registered application into a completed
feature. The wider [platform contract](PLATFORM_CONTRACT.md) contains requirements
for later capabilities; the [active contract](../CONTRACT.md) records the current
integration boundary.

## Registry and readiness

`registry(language="en")` works without a disk. Supported languages are `en`
and `de`. Its fixed packaged declarations include the dashboard, files,
knowledge, maps, media, cloud, first aid, preparedness, outdoors and repair.
No executable registration is read from the writable data volume.

Application routes use `/dashboard#app=<app-id>`. The shared dashboard is served
at `/dashboard`; `/classic` retains the previous wizard while its operational
flows are integrated. The registry does not register additional web listeners.

Each declaration supplies its stable ID, translated title/description, route,
component version, database ownership, schema range and capabilities. The
`implemented` flag describes available application behavior, not available
content. Media and the practical-learning applications remain unimplemented in
this foundation until their own code lands. Existing cloud and map integration
does not establish complete backups or navigation coverage.

`AppPlatform(storage).status()` and `.apps(language)` are read-only.
`AppPlatform(None)` returns unavailable readiness and still exposes navigation.
An existing volume without `layout.json` is layout 1 and reports
`migration_required`. A missing, corrupt or incompatible database is an error;
it is never replaced with an empty database during a read.

Application readiness and content readiness are separate. A working state
database does not verify installed knowledge, media or clinical review.

## Explicit transition to layout 2

`AppPlatform(storage).migrate()` obtains the existing exclusive volume lock and:

1. Validates the filesystem identity and inventories the bounded, known legacy
   JSON files used by content, cloud, maps and last-job reporting.
2. Writes a durable journal at `state/layout-v2-migration.json` and preserves the
   exact JSON bytes and their SHA-256/size/count inventory below
   `recovery/layout-v2/<migration-id>/`.
3. Creates each application's database and state directories. A private
   `migration_references` table records source ownership and checked counts.
4. Verifies that the legacy inputs have not changed, then atomically writes
   `layout.json` as the authority switch for the new application state.
5. Marks the migration journal committed. A retry reconciles an interruption
   between the layout switch and the final journal write.

The layout includes `apps/<app-id>/state`, `packs`, `cache`, `profiles`, `exports`
and `logs`; `library/documents`, `music`, `pictures`, `videos` and `recordings`;
`system/catalog`, `updates`, `jobs` and `health`; and `security/vault`.
Names after the first path in each group share that parent.

Large files and existing `knowledge/`, `maps/`, `cloud/` and `work/` directories
remain in place. The existing content/cloud/world-map managers retain their JSON
authority. The new databases record migration references, not competing live
copies of those settings. Their later migration must explicitly change the
respective owner. This transition does not duplicate large collections or read
the rclone credential file into application records.

A normal retry resumes the recorded migration. If legacy JSON changed during an
interruption, `migration_source_changed` requires an explicit
`migrate(restart=True)`. Restart preserves the previous recovery snapshot and
backs up previously prepared databases before rebuilding their migration
references. Unaccepted databases containing personal records are never silently
overwritten. Repeating migration on an active layout preserves subsequent edits.

## State API and compatibility

`AppState(storage, app_id)` owns
`apps/<app-id>/state/state.sqlite`. Application IDs must belong to the packaged
registry. The database identifies its owner, application format and schema.
Schema 1 is the only supported read/write version in this implementation.
Unexpected owners, future versions, WAL mode, symlinks, hard-linked database
files and unexpected triggers/views are rejected.

The public methods are:

- `list_records(kind, limit=200, offset=0)` returns a bounded page, at most 1,000.
- `get_record(kind, record_id)` reads one record or returns `not_found`.
- `put_record(kind, record_id, payload, expected_revision=None)` writes a JSON
  object of at most 64 KiB. `expected_revision=0` means create-only; the current
  revision prevents lost edits when updating.
- `delete_record(kind, record_id, expected_revision=None)` supports the same
  conflict check. Database-wide revisions prevent reuse of an old revision
  after deletion and recreation.
- `search(query, limit=20)` performs bounded literal text search. Global
  `AppPlatform.search(query, language)` calls each application's read interface
  and returns at most 100 results with application and route context.
- `backup(destination)` creates a verified SQLite snapshot in `recovery/` or
  `exports/` on the registered disk. Existing destinations are refused.

Records return `kind`, `id`, `data`, `revision` and `updated_at`. Finite JSON
values, validated identifiers, bound SQL parameters and parser/result limits
are enforced. Each application has a 100,000-record ceiling. Databases remain
separate ownership boundaries, not process sandboxes against the same OS user.

Connections are short-lived. Writers use the shared volume lock, rollback
transactions, `journal_mode=DELETE`, `synchronous=EXTRA` and memory-only temporary
tables. The volume is checked before access and before commit. No connection or
fallback directory is opened on the SSD when the volume is missing.

## Backup, recovery and verification limits

Backups use the [SQLite backup API](https://www.sqlite.org/backup.html), exposed
by [Python's SQLite connection](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup),
followed by `integrity_check`, fsync and atomic publication. Copying a live main
database file is not the backup procedure. The configured synchronization mode
follows [SQLite's synchronous documentation](https://www.sqlite.org/pragma.html#pragma_synchronous).
The local snapshot is a staging/recovery copy on the same disk; independent
second-device backup belongs to the storage lifecycle.

The targeted tests execute real SQLite transactions, schema checks, locks,
snapshot backups, migration restart and preserved-file checks. Volume identity
and free-space probes are injected for disposable test directories. These tests
do not establish USB power-loss durability, physical device rebind, boot,
installation or hardware qualification. Those remain target-specific acceptance
work under [hardware acceptance](HARDWARE_ACCEPTANCE.md).
