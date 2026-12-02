# OfflineWerk — shared implementation contract

English | [Deutsch](CONTRACT.de.md)

Status: development preview 0.2.0; no claim of completed hardware or ISO acceptance testing.

Targets: Debian 13 (trixie) amd64 and the dedicated Raspberry Pi OS 13 arm64 image for Pi 4 B/Pi 5, Xfce. Applications on the internal SSD; all persistent content data on a registered external ext4 HDD. Existing-volume registration never formats. Preparing a different drive requires a fresh device-bound erase confirmation and UDisks/polkit authorization. No automatic formatting or uncontrolled self-updating plugins. Debian Stable/Security; CoMaps is an explicit, signed Flathub exception pinned to specific commits. Content updates remain separate.

Python standard library including SQLite and Debian-packaged python3-cryptography/python3-gi; no pip/npm installation for the running manager. Package: `src/offlinewerk`. The common dashboard has English/German controls; the retained collection settings at `/classic` use the existing German interface.

This contract defines the implementation boundaries. The architecture and
acceptance documentation also record what has actually been verified.

The [successor platform contract](maintainers/PLATFORM_CONTRACT.md) is being implemented in explicit stages. The active application registry, bilingual dashboard and layout-v2/per-application SQLite state are described in [application platform](maintainers/APP_PLATFORM.md). Legacy JSON content/cloud state and host binding are preserved. Confirmed drive preparation, the encrypted vault and backup/restore are described in [data drive setup](STORAGE_LIFECYCLE.md). Signed component bundles and independent activation/recovery are implemented; see [component updates](COMPONENT_UPDATES.md). Seventeen independently versioned Debian packages now have fixed ownership and dependency declarations. Production signing identity and publication still require release setup. [Hardware acceptance](maintainers/HARDWARE_ACCEPTANCE.md) still requires target-specific evidence.

## Operating model

Unprivileged local user, systemd USER units. Manager at 127.0.0.1:8090, Kiwix separately at 127.0.0.1:8091. The GUI opens a local browser with a bootstrap token in the URL fragment; the token resides only in local /run/user/UID (or a temporary fallback), not in the HDD manifest. The API requires `X-Offlinewerk-Token` and Origin/Host validation. No root web interface. Automation starts after login when the HDD is available. Operation before login requires separate acceptance testing later.

Host configuration on the SSD: `$XDG_CONFIG_HOME/offlinewerk/host.json` (default ~/.config/offlinewerk/host.json), containing only mount_path, filesystem_uuid, volume_id, and schema_version. Configurable through the `--config` CLI parameter.

HDD: `<mount>/offlinewerk/` with `.identity.json`, `config/`, `state/`, `knowledge/`, `maps/`, `cloud/`, `work/`, `recovery/`, and `staging/`. Free-space reserve: 20 GiB; no automatic deletion. Directory IDs must strictly match `[a-z0-9][a-z0-9_-]{0,63}`. The external root must be a real mount point; its UUID is checked through findmnt. An additional volume_id comes from `.identity.json`. No fallback into an empty internal mount directory. Reject symlink traversal and unsafe destination paths. Call Storage.validate() for every mutation; the lock serializes all data mutations. Test doubles may inject mount inspection; there is no unsafe production flag.

## Root API for the content agent

`Storage(mount_path: str|Path, filesystem_uuid: str, volume_id: str)`

- `.root: Path` points to `<mount>/offlinewerk`
- `.validate() -> None`, raises `OfflineError` (from errors.py)
- `.lock()` ContextManager: exclusive flock, validates the mount before and after; must not be nested
- `.ensure_space(required_bytes: int, reserve_bytes: int=20*1024**3)`
- `.atomic_json(path: Path, value: object)` performs a safe fsync+replace, with validation before commit
- `.safe_path(relative: str) -> Path` stays below root, allows no `..` or existing symlinks in the path

The root implementation provides errors.py: `OfflineError(message, code='error')`.

## Content API

`ContentManager(storage, catalog_path=None)`

- `catalog() -> list[dict]` catalog including installed sources and status
- `save_source(source: dict) -> dict` validates and saves local declarative sources; no shell commands
- `update(source_ids: list[str] | None = None) -> dict` synchronous, serialized through Storage.lock
- `rollback(source_id: str) -> dict` atomically activates the previous verified version
- `inventory() -> dict` knowledge/map inventory, versions, timestamps, size

`CloudManager(storage)`

- `list_profiles() -> list[dict]` contains no secrets
- `save_profile(profile: dict) -> dict`: id, label, remote (rclone remote:path), enabled bool
- `run(profile_ids: list[str] | None = None) -> dict` rclone COPY only from remote to local; --backup-dir per run; configuration on HDD at `config/rclone.conf`; no bidirectional synchronization; check configuration existence and executable availability before starting

Catalog sources have id, title, kind (`zim`, `map`, `file`), enabled, and a URL/digest or an explicitly declarative provider (`kiwix`, `https`). HTTPS and trusted domains only, size limits, no executable plugin files. Do not execute third-party data as code. Actual integrity checks and reported status must never be fabricated. Direct sources require SHA256; no invented catalog digests.

## HTTP API for the UI

- GET `/api/status` => `{version,configured,storage:{available,mount_path,filesystem_uuid,total_bytes,free_bytes,error},job:{running,kind,started_at,result,error},tools:[{id,name,available}],last_update}`
- GET `/api/volumes` => `{volumes:[{mount_path,filesystem_uuid,fstype,size_bytes,free_bytes,label,writable,eligible,reason}]}`
- POST `/api/setup` `{mount_path,filesystem_uuid}` => `{ok:true,...}` binds an already mounted, writable external ext4 partition; formats nothing.
- GET `/api/catalog` => `{sources:[...]}`
- POST `/api/sources` saves a declarative source (schema above); preset sources can be changed through `{id,enabled}`.
- POST `/api/update` `{ids?:[...]}` => 202 `{accepted:true}` background job; 409 when busy.
- POST `/api/rollback` `{id}` => result
- GET `/api/inventory` => inventory
- GET `/api/cloud` => `{profiles:[...],config_present:boolean}`
- POST `/api/cloud` => save profile
- POST `/api/cloud/run` `{ids?:[...]}` => 202 background job
- GET `/api/files?path=work/` => `{path,entries:[{name,path,is_dir,size_bytes}]}`; expose only knowledge/maps/cloud/work, never config/recovery/state.
- GET `/files/<safe relative path>` => file download from permitted areas, authentication required; UI fetch+blob (no token in the URL).
- GET `/api/health` => readiness report; missing content must not be marked ready.
- GET `/api/world` => active complete CoMaps generation, separate download plan, missing files, runtime compatibility.
- POST `/api/world/plan`, `/api/world/update`, `/api/world/rollback` => 202 background job; rollback verifies the entire previous generation.
- POST `/api/navigation/open` => 202 launch of the unprivileged CoMaps starter, only with a complete compatible archive.

World maps comprise all unique files in the signed region manifest, including
World/WorldCoasts. Activation is atomic for each complete generation.
`offlinewerk world refresh` updates only an already started collection on a
monthly schedule; the initial download is started through the interface or CLI.
The application itself is not updated by this operation. `navigation.py` checks
the actual deployed Flatpak commits and separates the writable HDD profile from
the snapshot mounted read-only inside the sandbox.

Every error response is `{error: str, code: str}`. The UI must not present invented demo content as available; an empty first launch shows setup and concrete next steps. No external fonts/CDNs/telemetry. CSP self; external links open only through deliberate user action. No shell commands from the browser.

Build scripts must not install or format anything in the current container. They produce reproducible configuration, a .deb, and instructions. ISO builds require Debian 13, root, live-build/debootstrap, and network access or a local APT mirror. No claim of byte-identical builds without snapshot and lock evidence. A build container/VM is recommended; the internal SSD has only 128 GB, so the complete ISO build belongs on another computer.

## Application platform endpoints

The authenticated dashboard uses `GET /api/platform/status`, `GET /api/apps?lang=en|de`, `GET /api/search?q=...&lang=en|de`, and explicit `POST /api/platform/migrate` with an optional boolean `restart`. Records use `GET/POST /api/apps/<id>/records` and `POST /api/apps/<id>/records/delete`; writes carry `kind`, `id`, `data` and `expected_revision`. Reads never create application state. Unknown/newer schemas block data writes.

## Installed components, memory policy and local help

The package split is declared in [component packages](../profiles/component-packages.json). The core starts without optional engines. `GET /api/components/runtime` reports protected installed manifests checked against the actual configured dpkg versions; `GET /api/frontend` lists compatible packaged views. A source checkout is explicitly marked and never counts as an installed Debian dependency. An unavailable component disables its dependent views without creating replacement state. Historical update receipts still enforce downgrade protection after package removal. Content and executable component IDs must be distinct.

`offlinewerk memory-policy` and `GET /api/status` report the running host's swap, hibernation and dump policy. Vault creation, unlock and plaintext leases, managed private browser launch and native application launches require that policy. The encrypted vault stays on the registered HDD. Publisher trust and anti-replay receipts are separate administrator-owned state under `/etc/offlinewerk/` and `/var/lib/offlinewerk/component-updates/`; they do not contain a vault unlock key. See [memory protection](MEMORY_POLICY.md).

`GET /api/help/index` lists built-in HTML help. `/guide/<name>.html` serves only packaged read-only help with scripts disabled. It does not expose arbitrary source files or personal HDD content. The [release evidence process](maintainers/RELEASE_EVIDENCE.md) binds sign-offs to an exact image and bundle; a template or a successful source test does not grant release approval.
