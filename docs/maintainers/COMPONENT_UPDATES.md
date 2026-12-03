# Component update format and administration

English | [Deutsch](COMPONENT_UPDATES.de.md)

## Implemented boundary

The updater implements independent signed component catalogs, local/USB bundles,
resumable GitHub release downloads, compatibility checks, SQLite backups,
immutable content editions, replay floors and interrupted-transaction recovery.
The [user guide](../COMPONENT_UPDATES.md) contains operational commands.

Code remains packaged on the system disk. Content and personal state remain on
the registered external volume. Content archives cannot install Python,
JavaScript, shell scripts, HTML, native executables or arbitrary migration hooks.
`migration: none` preserves the database. The reviewed code-only
`app-state-index-v1` selector adds an index without changing schema 1. An unknown
selector or incompatible schema change is rejected. Recovery
resumes activation; it never restores an old personal database automatically.

The [component package pipeline](COMPONENT_PACKAGES.md) produces 18 independent
Debian packages with disjoint ownership. The [publisher](PUBLISHING.md) prepares
cumulative app/engine/content catalogs, signs them with explicitly configured
keys and publishes immutable GitHub assets plus stable channel aliases. No
production signing key or release is created merely by installing this software.

## Packaging integration

The running manager requires Debian's `python3-cryptography`; executable update
authorization requires `pkexec` and the user systemd manager. Install these
root-owned resources with the package:

| Repository path | Installed path | Mode |
|---|---|---|
| `packaging/bin/offlinewerk-components` | `/usr/bin/offlinewerk-components` | `0755` |
| `packaging/helpers/offlinewerk-component-install` | `/usr/lib/offlinewerk/offlinewerk-component-install` | `0755` |
| `packaging/polkit/org.offlinewerk.components.policy` | `/usr/share/polkit-1/actions/org.offlinewerk.components.policy` | `0644` |
| `profiles/components-trust.json` | `/etc/offlinewerk/components-trust.json` | `0644`, preserved conffile |
| `scripts/component-release.py` | `/usr/share/offlinewerk/scripts/component-release.py` | `0644` |

Never replace enrolled trust with the empty template during an upgrade. No test
key belongs in the shipped trust file. The privileged helper has exactly one
positional input: an absolute bundle-directory path. A selected update also binds
`--catalog-sha256` and `--components` to the complete signed catalog; neither can
change signed metadata or select an undeclared package. It provides no command,
trust-path, state-path or staging-path override.

The hardened web service retains `NoNewPrivileges=true`. It invokes a fixed
`systemd-run --user --wait --pipe --collect --quiet` command, which asks the user
manager to execute `pkexec` with the fixed helper. The helper independently
checks root-owned trust and replay state, copies payloads into protected SSD
staging, verifies hashes again, checks Debian control fields, simulates dependency
resolution, installs with `apt-get --no-download --no-remove`, and verifies
`dpkg-query` reports the exact configured version. `auth_admin` is required for
an active desktop session. No broad root shell is exposed.

## Signed format

A bundle directory contains `catalog.json` and the named regular artifact files.
No outer archive extraction is required. The envelope has exactly `signed` and
`signatures`. Each signature has `key_id` and base64 `signature`. The Ed25519 key
ID is the lowercase SHA-256 of its 32 raw public-key bytes.

Sign precisely the UTF-8 bytes produced by Python's
`json.dumps(signed, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
allow_nan=False)`. Duplicate JSON keys and unsupported catalog fields are
rejected. The catalog limit is 2 MiB. The `signed` object contains:

| Field | Contract |
|---|---|
| `schema_version` | Integer `1` |
| `repository` | Exact `mauricehuschke/OfflineWerk` |
| `channel` | Stable lowercase identifier; each channel has its own increasing sequence |
| `sequence` | Positive integer; equal sequence is accepted only for byte-equivalent canonical signed metadata |
| `issued_at`, `expires_at` | UTC Unix seconds; issuance may not exceed local time by more than five minutes; maximum validity 366 days |
| `components` | Ordered installation list, at most 256 items; dependency order matters |
| `revoked` | List of `{id, type, version}` withdrawals, at most 1,024 entries |

Each component declares:

| Field | Contract |
|---|---|
| `id`, `app_id` | Valid stable identifiers; app_id selects the owning database/pack directory |
| `type` | `core`, `application`, `connector` or `content` |
| `version` | Bounded filename-safe version token, compared by Debian version semantics |
| `architectures` | Nonempty subset of `amd64`, `arm64`, `all` |
| `base` | `debian-13` |
| `core_api`, `data_layout` | Inclusive `[minimum, maximum]` ranges; implemented baseline is core API 1, layout 2 |
| `state_schema` | `read`, `write` ranges and `after`; current per-app baseline is 1 and no automatic schema change is supported |
| `content_schema` | Required integer `1` for content containers; app readers still validate their own lesson/database formats |
| `dependencies` | Ordered prerequisites `{id, minimum, maximum?}`; missing/incompatible dependencies fail before activation |
| `requires_capabilities` | Optional subset of `sqlite-app-state-v1`, `data-layout-v2`, `ed25519-components-v1`, `local-http-v1` |
| `migration` | `none` or omitted, or the reviewed code-only `app-state-index-v1`; arbitrary code, content-triggered migrations and unknown selectors are rejected |
| `artifact` | Unique basename `file`, exact `bytes`, lowercase SHA-256 `sha256`, optional GitHub release HTTPS `url` |
| `source` | Nonempty `license`, `url` and exact `revision`; a publisher declaration, not automatic license/legal clearance |
| `package` | Required exact Debian identity for executable components |

Package mapping is fixed:

| Component | Debian package |
|---|---|
| `type: core` | `offlinewerk` |
| `type: application`, `id: media` | `offlinewerk-app-media` |
| `type: connector`, `id: onedrive` | `offlinewerk-connector-onedrive` |
| `type: content` | No Debian package; validated `.zip` on the HDD |

For executable artifacts, the control `Package`, `Version` and `Architecture`
fields must match signed metadata. Independent software release numbers are not
image release numbers. A package dependency on content cannot be asserted solely
from root-owned code state; keep executable dependency closure in Debian/code
packages and check content readiness in the app.

An artifact is smaller than 2 GiB. Content ZIP expansion is bounded to 8 GiB and
a bounded file inventory; symlinks, path traversal, duplicate names, unsupported
extensions and executable members are rejected. This transport does not turn a
world-map archive into one small artifact: the existing world-map acquisition
path remains separate. Larger component collections need multiple reviewed packs
or a future signed chunk format.

## Keys and explicit trust enrollment

Use the supplied signing tool on an isolated publisher workstation. It creates
an encrypted Ed25519 private key; no passphrase is put in command arguments:

```bash
python3 scripts/component-release.py keygen --private "$SIGNING_KEY_PATH" --public release-public.json
```

Set `SIGNING_KEY_PATH` to a private absolute path outside the repository.
Keep the private key offline and backed up. Transfer only the public record to
hosts. Obtain its fingerprint through an independently trusted channel. An
administrator enrolls only the required role and component scope:

```bash
sudo python3 /usr/share/offlinewerk/scripts/component-release.py enroll --public /media/you/TRANSFER/release-public.json --fingerprint "$VERIFIED_FINGERPRINT" --role content --component preparedness
```

Use a separate key and `--role code` for software. `--component '*'` grants a
role across all component IDs and should be a deliberate administrative choice.
An already enrolled key cannot silently gain additional roles. Revocation is:

```bash
sudo python3 /usr/share/offlinewerk/scripts/component-release.py revoke --fingerprint "$VERIFIED_FINGERPRINT"
```

A publisher signs a prepared catalog only after all referenced artifacts and
source/license records are final:

```bash
python3 scripts/component-release.py sign --catalog unsigned-catalog.json --private "$SIGNING_KEY_PATH" --output catalog.json
```

To add a second role's signature, pass the first envelope as `--catalog` and use
a different output filename. Publish the resulting envelope and its exact
artifacts together. No invented artifact hashes or release URLs are acceptable.
Trust is administrator-owned at `/etc/offlinewerk/components-trust.json`; a
writable HDD catalog cannot modify it. Revoked keys cannot authorize new updates.

## State and recovery

The HDD state is `system/updates/components.json`; its durable journal is
`system/updates/transaction.json`. Immutable editions live at
`apps/<app-id>/packs/<component-id>/<version>/`, with a separate `active.json`
pointer and per-file receipt. App readers use
`ComponentUpdater.active_content(component_id)` to reject withdrawn editions.
Expiry of update metadata alone does not remove installed content.

Before activation, SQLite's backup API captures the owning application's main
database and its connector-instance databases under
`recovery/components/<transaction>/<app-id>/`. Backups pass integrity checks and
are atomically finalized. Repeated recovery preserves the original backup, even
if the user has since added new personal data. No automatic backup pruning occurs.

The root helper stores only minimal software receipt and anti-replay data at
`/var/lib/offlinewerk/component-updates/`. User-editable HDD state cannot lower
that code-update floor. APT itself is not transactional across arbitrary package
maintainer scripts; interrupted installations can require explicit package
repair. The helper records success only after exact package-state checks.

Recovery revalidates the original bundle. An expired bundle cannot activate new
steps. Explicit cancellation with the transaction ID preserves applied changes,
reconciles verified active content, and allows a fresh approved catalog. It does
not reinstall old code or rewind personal databases. Old content generations
and backups require a deliberate retention decision; the updater never deletes
them to conceal insufficient space.

## Validation and remaining acceptance

The targeted suite exercises real Ed25519 verification, SQLite backup, bounded
ZIP extraction, activation interruption, preservation of subsequent user edits,
replay, signer roles, expiry, incompatible schemas/dependencies, withdrawal,
full-disk refusal and resumed-byte verification. The privileged-transaction test
builds a real Debian package and inspects its control data, but mocks APT,
privilege and host-base probes inside private temporary directories. It does not
install software on the test host.

Independent package ownership is exercised by actual package builds/extraction.
Publication uses real signed artifacts with a controlled GitHub API double;
actual project publication and polkit desktop prompts still require their own
acceptance. Live Debian installation and PC/Pi hardware evidence are distinct
from these checks. Missing production trust is visible and blocks component
updates; tests do not establish a release identity.

Primary references:

- [Ed25519 verification and serialization](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/ed25519/)
- [Debian trixie apt-get options](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)
- [SQLite Online Backup API](https://www.sqlite.org/backup.html)
- [pkexec authorization](https://www.freedesktop.org/software/polkit/docs/latest/pkexec.1.html)
