# OfflineWerk platform contract v2 — staged implementation

English | [Deutsch](PLATFORM_CONTRACT.de.md)

The [active implementation contract](../CONTRACT.md) describes the currently usable behavior. The application registry, bilingual dashboard and explicit migration to layout v2 with per-application SQLite databases are implemented; see [application platform](APP_PLATFORM.md). Storage lifecycle, signed component updates, files/media, guided cloud and photo imports, interactive learning packs and local Three.js views are also implemented. This contract still distinguishes implemented mechanisms from target-hardware acceptance and approved clinical content.

The [machine-readable declaration](../../profiles/platform-contract-v2.json) uses `status: partial-implementation`, `runtime_enabled: true`, an explicit `implemented_capabilities` list and `replaces_current_contract: false`. This enables only the listed implemented capabilities. It does not replace hardware acceptance or public-release approval. Operational milestone tracking remains outside the repository.

## 1. Independent components and version dimensions

One repository may produce independently released core, application, connector
and content components. Installed executable code and approved libraries belong
on the system disk; downloaded content and authoritative personal state belong
on the registered external volume. Native VLC, CoMaps and other integrated
applications retain their own package/runtime identities.

These version dimensions are independent and must not be inferred from each other:

| Field | Meaning |
|---|---|
| `distribution_release` | A tested operating-system image and selected component combination |
| `component_version` | Version of a core, application or connector package |
| `core_api_major` | Explicitly supported shared application-interface generation |
| `state_schema_version` | Format of an application's authoritative personal state |
| `content_version` | A particular immutable edition of an instructional or reference pack |
| `content_schema_version` | Format understood by the content reader |
| `data_layout_version` | Versioned layout of the registered external volume |

Use the native package manager's version semantics for executable packages.
Content editions may have publisher-specific identifiers; compare only within
their declared scheme. A newer date, Git tag, filename or download time does not
prove compatibility. An application update can require a coordinated system
library update; independent releases do not remove dependencies.

## 2. Component manifest obligations

The following table records the original field obligations. The implemented wire format, parser limits and signing workflow are defined in [component maintenance](COMPONENT_UPDATES.md); installed package manifests are declared in [component packages](../../profiles/component-packages.json). Do not copy this conceptual table as a release catalog.

| Proposed field | Required interpretation |
|---|---|
| `manifest_schema_version` | Supported manifest format; reject unsupported mandatory semantics |
| `component_id`, `component_type` | Stable identity and one of the declared component types |
| `component_version` | Exact package or content edition, with its comparison scheme |
| `architectures` | Explicit `amd64`, `arm64` or architecture-independent `all`; do not infer compatibility from a filename |
| `requires` | OS baseline, core API range and required packaged capabilities |
| `state_schemas` | State databases owned by the component, current schema and readable/writable ranges |
| `content_schemas` | Accepted content formats, reader ranges and pack relationships |
| `artifact` | Exact byte length, digest, immutable release identity and authenticated metadata reference |
| `migration` | Identifier of a reviewed routine shipped with executable code, backup requirements and recovery behavior |
| `health_check` | Identifier of a packaged, bounded check and its defined success conditions |
| `licenses` | Source, license, attribution and corresponding-source records for the exact shipped assets |

Reject unknown required capabilities, conflicting identities, path traversal and
incompatible schema ranges before activation. Content cannot provide arbitrary
shell commands, executable installers or an extension loaded from the writable
data disk. Migration and health-check identifiers must resolve to allowed
packaged routines; they are not strings to evaluate or execute through a shell.

Separate the software release version from any privacy-sensitive local inventory.
Personal filenames, credentials, account identifiers and actual user databases
are never publication metadata. Application manifests do not grant privileges.

## 3. Data ownership and volume layout

Each application owns its authoritative state database. Each connector instance
owns a separate account inventory and change cursor. The reserved paths are
`apps/<app-id>/state/state.sqlite`,
`apps/<app-id>/packs/<pack-id>/<version>/` and
`apps/<connector-id>/instances/<connection-id>/` below the registered root.
Layout v2 creates the application and library directories only after explicit migration; later connector and pack writers use their declared subdirectories.

No application writes another application's database. Shared search uses defined
read interfaces and rebuildable indexes. Database ownership does not promise
strong process isolation for code running under the same operating-system user.
Large media remain ordinary files. Browser storage is a replaceable cache and
must not be the only copy of notes, progress or credentials.

Keep authoritative databases on the registered local filesystem, not the source
NAS share. Serialize writers per database and coordinate heavy volume operations.
Backups must use a consistent database mechanism; copying only the main file of
an active database is insufficient. Journal mode, synchronization and recovery
settings require explicit implementation decisions and failure tests.

All access retains the current volume identity and safe-path checks. A missing,
replaced or unavailable volume blocks data access without an internal-disk
fallback. Close writers and readers before a planned unmount. An interrupted
database transaction does not make associated filesystem changes atomic: record
activation steps and reconcile them after restart.

Migration from existing JSON and paths requires an inventory, consistent backup,
new state import, reference/count validation and a durable authority switch.
Preserve the accepted previous state until recovery is proven; avoid indefinite
dual writes. A software rollback must never silently rewind personal state and
discard changes made since the update. A format or schema that cannot be read
must be reported as incompatible, not treated as an empty collection.

## 4. Host state, secrets and explicit exceptions

The minimal volume binding remains separate from administrator-owned publisher trust and anti-replay state. Runtime code and built-in documentation belong on the system disk. Personal records, profiles, downloads, caches and encrypted credentials stay on the registered external drive.

The portable encrypted vault is implemented. A passphrase is entered manually; active credentials and short-lived configuration leases use private RAM. The memory-policy guard checks persistent swap, hibernation and crash-dump settings before admitting credentials. No host-stored unlock secret is enabled. Legacy rclone configurations are not automatically migrated or encrypted. See [storage lifecycle](../STORAGE_LIFECYCLE.md), [cloud connections](../CLOUD_CONNECTIONS.md) and [memory protection](../MEMORY_POLICY.md).

An optional small reviewed emergency library on the SSD likewise needs explicit
consent, a declared scope and size, update behavior and removal. It is not enabled
here. Personal medical records are excluded from that exception. If no such
option is active and the HDD is missing, the detailed content is unavailable;
the interface must state that accurately.

## 5. Update and recovery boundary

Each component has its own release channel while sharing verification,
compatibility and recovery logic. Preserve APT signature verification for system
packages. GitHub releases and offline bundles are transports; the trust decision
comes from authenticated metadata, approved keys and the compatibility contract.
A content signing role cannot authorize executable code.

Before activation, verify metadata, time assumptions, signatures, hashes, byte
lengths, architecture, dependency closure, schema ranges and reserved free space.
Copy executable update inputs into protected staging and verify them there again
before privileged installation. Stop affected work, back up authoritative state,
record transaction stages, install the compatible combination and run bounded
health checks before recording success.

Download failure preserves the active content generation. Metadata expiry blocks
new update acceptance, not use of installed offline content. An unreliable clock
requires an explicit recovery path; expiry and replay protection must not simply
be disabled. Authorized rollback respects compatibility and withdrawn versions.
Review expiry and a known-harmful content withdrawal are distinct cases; medical
content requires its own approved withdrawal and fallback process.

No atomic A/B operating-system rollback is implemented. Its later introduction
would require another boot/storage contract and target-specific evidence.
Current recovery claims remain limited to what the
[release gates](../RELEASE_GATES.md) and [validation record](../VALIDATION.md)
actually establish.

## 6. Services, interactivity and privileges

Keep the local web service unprivileged with its existing token and Host/Origin
checks. Application workers should start on demand; data jobs must wait for the
correct disk, compatible schema, unlocked credentials and relevant source.
Missing public internet must not prevent use of local data or a reachable LAN
NAS. Persistent jobs need explicit interrupted, blocked, failed and verified
states; transport completion alone is not proof of collection completeness.

User-session services remain the active operating model. Before-login operation
needs its own service-account, mounting and credential design. An interactive
dashboard must not wait for synchronization before displaying available local
functions. Unknown counts and untested features remain visible as unknown.

Drive provisioning now implements a read-only preview, device-bound explicit
confirmation, UDisks/polkit authorization and immediate identity/ancestry
revalidation. It rejects system devices and ambiguous or busy storage. Its
adapter exposes fixed operations, never a root shell or arbitrary commands.
The portable encrypted vault, verified import, independent backup/restore and
nonforced unmount are implemented; [drive setup](../STORAGE_LIFECYCLE.md)
states their limits and outstanding hardware acceptance.

The shared UI and future Three.js resources must work without remote fonts,
scripts, models, license lookups or decoders. Essential functions retain an
accessible 2D/text path. Native applications remain separate integrations.
Instructional content, 3D geometry, animation and translations each need their
own provenance and appropriate review; successful rendering is not a clinical
approval. These requirements do not enable a renderer or a first-aid curriculum.

## 7. Conditions for activation

An implementation adopting any part of this design must provide:

1. Reviewed code and an explicit update to the affected active contract.
2. Defined manifest/API/schema versions and bounded parser behavior.
3. Migration and recovery evidence for existing personal data and layouts.
4. Failure-path tests for the actual changed behavior, including interrupted
   activation and incompatible readers.
5. Matching English/German end-user instructions for functions that now exist.
6. Exact target/artifact evidence according to
   [hardware acceptance](HARDWARE_ACCEPTANCE.md), without claiming untested
   devices or optional features.

Partial implementation must state which capabilities are active and which remain
unqualified for public release. Merely changing `runtime_enabled` in a declaration cannot satisfy
these conditions. Product identity and appearance are described separately in
the [branding guide](BRANDING.md); neither branding nor a successful package
build establishes platform or hardware qualification.
