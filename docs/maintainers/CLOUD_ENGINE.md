# Cloud engine integration

English | [Deutsch](CLOUD_ENGINE.de.md)

The [user guide](../CLOUD_CONNECTIONS.md) covers connection setup and the actual
coverage limits. This document describes the fixed SSD runtime and HDD state
boundary for packaging and integration.

## Runtime and entry points

Install `connectors.py`, `jobs.py`, `cloud_http.py`, `cloud_setup.py` and the cloud
view as protected package files. Use Debian's `/usr/bin/rclone`, Python 3 and the
Xfce terminal. The vault dependency is Debian `python3-cryptography`; credentials
are never a dependency downloaded by an application at runtime.

Construct `ConnectorManager(storage, manager.vault())` with the manager's singleton
vault for the verified bound volume. Do not construct a fresh locked vault per
HTTP request. The service exposes:

| Method | Purpose |
| --- | --- |
| `providers(language)` / `connections()` | Localized provider guidance and sanitized connection status |
| `save_connection(record)` | Create or revision-check metadata; scope changes require a new ID |
| `import_config(id, text)` / `configure(id)` | Encrypt an explicitly selected configuration or run fixed setup |
| `enqueue(id)` / `run_pending(limit=10)` | Durable queued work and a bounded sequential worker |
| `reconcile(on_login=False)` | Queue due work and unblock manual vault-unlock failures |
| `conflicts(id)` / `resolve_conflict(id, key, choice)` | Retained conflicts and journaled resolution |

`cloud_http.get(handler, path, query)` and `.post(handler, path, body)` return
whether they handled the route. Call them only after the existing loopback
Host/Origin/token checks. Blocking setup, import work and conflict resolution use
`Manager.start_action`; its callback result is the job's actual result.

`static/cloud-view.js` exports `registerCloud(kit)`. Load this local module from
the dashboard and register it with the shared kit. It does not import the
dashboard entry module. Configuration text is cleared after submission and is
never written to browser storage. The existing HTTP request-size bound also
applies to configuration imports.

## Login scheduling and exclusion

The persistent user timer must call the authenticated running manager, where the
unlocked vault lives. A standalone timer process cannot reuse decrypted keys.
Check on manager startup and after explicit unlock, and defer while another fixed
manager action is active. No account login is initiated by startup reconciliation.

`JobQueue.worker_lease()` holds an exclusive process flock and an open root
directory descriptor for the whole worker lifetime. Only inside that lease does
`recover_running()` convert abandoned running rows to interrupted. Config import,
setup and conflict resolution take the same lease. This avoids overwriting newly
entered credentials with an older worker's token refresh. Storage writer locks
cover short commits and are never nested with AppState or vault writes.

The queue uses SQLite rollback journals and EXTRA synchronous mode. Pause state
cannot be overwritten by a stale running checkpoint or success. Source-offline
attempts use bounded delay and stop after three automatic attempts. Fatal failures
wait for the configured interval or an explicit retry. The worker checks the
actual source, allowing a LAN NAS to work without public internet.

## Manual authorization boundary

The only interactive launch is the fixed command:

```text
/usr/bin/xfce4-terminal --disable-server --title=OfflineWerk cloud setup --execute /usr/bin/python3 -I -m offlinewerk.cloud_setup ...
```

Its configuration, data, state and cache XDG directories are private children of
the active tmpfs credential lease. Python isolated mode prevents a writable HDD
or `PYTHONPATH` from supplying the assistant. The assistant uses rclone's
`config update --non-interactive --all` protocol, always supplies
`config_is_local=false`, and automatically answers a local-browser question
`false`. Tokens use hidden input. Answers and continuation state use documented
`RCLONE_RESULT` / `RCLONE_STATE` child environment variables, never argv; all other
inherited `RCLONE_*` values are removed. Debug logging is forbidden because rclone
can include environment option values in debug output. Child stderr is discarded
by setup and sanitized into error classes by transfers.

The assistant never launches a browser or RC listener. New OAuth authorization
uses the displayed command on a second trusted computer. Cancellation preserves
the previous saved configuration. Configuration responses, question count and
execution time have explicit bounds. Real rclone 1.60.1 reached the manual token
question in the tests without authenticating an account. See
[the config protocol](https://rclone.org/commands/rclone_config_create/) and
[rclone environment-option mapping](https://rclone.org/docs/#environment-variables).

Verified tmpfs alone is not proof against persistent swap or hibernation.
Privacy-qualified images must additionally satisfy the distribution's memory and
swap policy and hardware evidence gates. These tests do not establish that gate.

## Data ownership and recovery

The shared cloud AppState database stores only connection metadata. Each ordinary
connection owns `apps/cloud/instances/<id>/state.sqlite`, application ID
`0x4F574331`, schema 1. The queue owns `system/jobs/jobs.sqlite`, application ID
`0x4F574A31`, schema 1. Each connection DB records its own ID; incompatible,
misowned, WAL-mode, corrupt or missing established databases are rejected.
`photos-*` IDs are reserved and ignored by connection enumeration, so the photo
importer's separate schema is never treated as a cloud connection.

The public subtree is `files/`; DB, `staging/`, `versions/` and `exports/` siblings
are private. Executable packages or plugins are never loaded from these locations.
SFTP `known_hosts_file` is normalized to a managed-root relative path; the fixed
rclone cwd is that root, preserving the reference after host rebinding. External
SSH keys, SSH agents and shell/hash command overrides are rejected.

Transfers first copy into private staging, verify bytes or supported export
structure, fsync, then commit a durable transfer record. Previous bytes are moved
to history before destination activation. A restart replays that record, including
the case where rename completed before the database transaction committed. Local
edits divert the remote version into a conflict. Accepting a conflict uses the
same transfer journal and retains the edited version. No remote deletion or upload
command is used. Retained history is not automatically pruned.

Inventory responses are bounded to 64 MiB/100,000 objects; detailed error reports
are shortened to fit a 32 KiB budget while retaining counts. Native Google exports
have independent editable/PDF inventories and ID association. The show-all-Google-
objects flag is listing-only, never a download flag. A full before/after source
observation is required; it remains a non-atomic observation, not an account snapshot.

## Verification

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p test_jobs.py -v
PYTHONPATH=src python3 -m unittest discover -s tests -p test_connectors.py -v
node --input-type=module --check < src/offlinewerk/static/cloud-view.js
```

Tests exercise actual SQLite, flock, AEAD credentials, local-rclone first and
incremental imports, tombstones, edits, conflict resolution, interruption after
rename, token-refresh persistence, output redaction, forced headless authorization
and bounded provider fixtures. Local-rclone tests skip if the Debian binary is
missing; such a skip is not acceptance. Real cloud account scopes, NAS servers,
desktop terminal lifecycle, Pi performance, memory policy and cold offline
restoration still require target evidence.
