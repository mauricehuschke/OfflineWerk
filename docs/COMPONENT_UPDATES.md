# Update OfflineWerk applications and content

English | [Deutsch](COMPONENT_UPDATES.de.md)

OfflineWerk can verify signed component bundles, update compatible content on
your data drive, and request administrator authentication for application
packages on the system disk. Applications, connectors and content have their own
versions. An operating-system image is still a separate release.

This development version supplies the updater and signing tools. It does not
ship a project signing key or claim that independently published application
packages are already available. Until an administrator enrolls an independently
verified public key, the updater reports `trust_unconfigured` and refuses new
components. Existing offline collections remain readable.

## Check your system

Open **Updates** in the dashboard. It shows release trust, component versions
and any unfinished transaction. Enter a complete bundle directory and choose
**Inspect without installing**. Successful inspection enables **Apply verified
bundle**. Downloads and long checks run as visible background jobs. For an
approved online release, paste its catalog URL and use **Download to data drive**;
inspect the resulting directory before applying it.

Connect and unlock your registered data drive. Open the OfflineWerk dashboard
and check the drive status. The command-line view is:

```bash
offlinewerk-components status
```

The result reports enrolled trust, installed components, withdrawn editions and
any unfinished transaction. A component's version is not evidence that all its
content, accounts or hardware have passed acceptance testing.

## Install an offline bundle

Obtain the complete bundle from an approved OfflineWerk release. Keep its
`catalog.json` and all named payloads in the same directory on your USB drive or
data drive. Inspect the complete directory first:

```bash
offlinewerk-components inspect /media/you/TRANSFER/offlinewerk-bundle
```

Inspection reads the files and verifies signatures, publisher authority, expiry,
exact lengths and hashes, architecture, dependencies and data compatibility.
It performs no installation. A content key cannot authorize an application.

Apply the inspected bundle when ready:

```bash
offlinewerk-components apply /media/you/TRANSFER/offlinewerk-bundle
```

Content is activated as an immutable edition on the HDD. Previous editions and
personal records are retained. Before compatible updates, OfflineWerk creates
consistent backups of the affected application's databases, including connector
instances. Application packages require the desktop's administrator prompt;
cancelling that prompt leaves the job visibly interrupted. Dependency packages
must already be installed or available in APT's local cache. The component
installer does not silently download missing system packages.

If the result says `restart_required`, close the affected applications and
restart the OfflineWerk session before using their new code. No reboot is
performed automatically. A component update never restores an old personal
database over your newer edits.

## Fetch a release while online

Use the exact signed catalog URL supplied with the approved release:

```bash
offlinewerk-components fetch "$CATALOG_URL"
```

Set `CATALOG_URL` to that real HTTPS URL under the OfflineWerk repository's
GitHub releases. No default release URL or fabricated current version is shipped.
The command stores a complete bundle in HDD staging and reports its path. Run
`inspect` and `apply` on that reported path. Interrupted artifact downloads can
resume; the complete bytes must still pass the signed hash and length checks.
A partially downloaded bundle never replaces the active edition.

## Recover an interrupted update

Reconnect the same drive and keep the original bundle available:

```bash
offlinewerk-components recover
```

Recovery verifies the bundle again and resumes compatible steps. It keeps the
original pre-update backup and does not erase personal edits made after the
interruption. A missing drive, invalid signature, withdrawn version or expired
catalog prevents further activation.

If the bundle has expired or is no longer available, inspect `status`. To abandon
its remaining steps, use the exact pending transaction ID:

```bash
offlinewerk-components cancel --transaction "$TRANSACTION_ID"
```

This preserves already applied changes and reconciles verified active content;
it does not uninstall a package or restore a database. Obtain a fresh approved
bundle afterwards. A failed system package installation may still need an
administrator to repair the APT/dpkg state before another software update.

## Understand refusals

| State | What to do |
|---|---|
| `trust_unconfigured` | Ask the administrator to enroll the release publisher's independently verified public key. |
| `invalid_signature`, `artifact_integrity` | Obtain the bundle again from the approved release; do not disable verification. |
| `catalog_expired`, `clock_invalid` | Check the system date and time; obtain current signed metadata. Installed content is not deleted because metadata expired. |
| `catalog_replay`, `unsafe_rollback` | Use a newer compatible release. Older software must not silently rewind your personal data. |
| `schema_incompatible`, `migration_unsupported` | Use a supported release/migration path; keep your data and backups. |
| `insufficient_space` | Provide room for the active edition, candidate, backups and reserve. Existing data are not automatically deleted. |
| `component_revoked` | Stop using that withdrawn edition and obtain an approved replacement. |
| `update_pending` | Recover or explicitly abandon the current transaction first. |

An external drive is not its own backup. Keep an independent backup of personal
data and recovery material. Public-release and real hardware acceptance remain
separate from these source-level update checks.

Administrator and publisher details are in the
[component update maintenance guide](maintainers/COMPONENT_UPDATES.md).
