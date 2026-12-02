# Publish application and data updates

English | [Deutsch](PUBLISHING.de.md)

An installed OfflineWerk system can receive signed application, engine and data
editions without rebuilding its operating-system image. A fresh installation
uses a newly built image. Existing installations use a cumulative update channel
and retain their personal databases. The [update guide](../COMPONENT_UPDATES.md)
describes the laptop interface and automatic checking/content options.

These commands publish **component releases**, not an approved operating-system
release or clinical curriculum. The publisher does not create reviewer approval,
qualify hardware or certify corresponding-source/license completeness.

## Set up the publisher once

Use a trusted maintainer computer with Debian packaging tools, Python 3,
`python3-cryptography` and GitHub CLI `gh`. Authenticate `gh` for
`mauricehuschke/OfflineWerk` with repository Contents write permission. Keep the
private key outside the checkout, data disk and download bundle.

```bash
python3 scripts/component-release.py keygen \
  --private /secure/offlinewerk-update-key.pem \
  --public /secure/offlinewerk-update-public.json
```

The tool asks for a passphrase and writes an encrypted Ed25519 key. Back up the
encrypted key and protect the passphrase separately. Obtain/check the printed
public fingerprint independently. Substitute that verified value below:

```bash
python3 scripts/component-release.py trust-policy \
  --public /secure/offlinewerk-update-public.json \
  --fingerprint "$VERIFIED_FINGERPRINT" \
  --role code --role content --component '*' \
  --output /secure/offlinewerk-update-trust.json
```

This example deliberately authorizes one key for all code and content. Separate
keys/scopes are supported: append another independently verified public key with
`--existing POLICY` and a new output file, then sign each release with all roles
it needs. An existing key cannot silently gain authority. A policy contains only
public keys, fingerprints, roles, scopes and revoked-key fingerprints.

Supply this public policy to the image builder with `--update-trust`. Never
include the private key or passphrase. Installing that image establishes trust
for ordinary future releases; users do not enroll a new key for every update.
See [image building](BUILD.md) and [Docker building](DOCKER_BUILD.md).

## Version the components that change

Update the selected entries in `profiles/component-packages.json`. A core version
also changes `src/offlinewerk/__init__.py`. Keep the declared API, dependency and
state ranges honest. Current code packages are architecture `all` and are checked
for both amd64 and arm64; this does not build arbitrary native binary packages.

Changed bytes require a new version. The publisher refuses changed artifacts at
the same version and refuses downgrades. Rebuilt packages contain exact source
receipts; even an unchanged app may have different package bytes when the source
snapshot changes. Select the packages you intend to release with repeated
`--component`, or advance every changed package version for a complete set.

State schema 1 remains supported. Arbitrary future schema jumps are not silently
accepted. The packaged updater may support a specifically reviewed additive
migration; downloaded SQL/scripts are never a content migration mechanism. Review
and test a packaged migration before declaring its name and compatibility range.

Build the complete input set using a new or empty output directory:

```bash
bash scripts/build-deb.sh /srv/offlinewerk/packages
```

## Prepare editable data editions

Practical guides can be released independently from their reader app:

```bash
python3 scripts/component-content.py \
  --guide catalogs/instructions/preparedness-basics.json \
  --revision "$REVIEWED_SOURCE_COMMIT" \
  --output /srv/offlinewerk/preparedness-content
```

The authoring tool uses the exact guide bytes, creates a reproducible ZIP and
records its hash/length. Change the guide version when its bytes change. Existing
checklists/notes remain edition-bound personal records; a content update does not
replace their database. A clinical guide additionally needs `--approvals` and
`--review-trust` containing actual independently reviewed statements. The tool
does not manufacture them, and ordinary publisher signatures do not replace them.

For other data packs, use `--manifest metadata.json --files DATA_DIRECTORY`
instead of `--guide`. The manifest has exactly `id`, `app_id`, `version` and
`source`, where `source` declares `license`, `url` and the matching `revision`.
Choose a content ID distinct from executable component IDs and an existing owning
app. The registered app still needs a reader for that data format. Generic packing
does not turn arbitrary files into an interactive guide or database adapter.
Executable files, links and unsafe archives are refused. Each ZIP is at most
2 GiB with at most 8 GiB expanded content; world maps/large ZIM collections
continue through their dedicated acquisition paths.

## Prepare a cumulative release

Fetch the current signed channel and all its referenced artifacts/sources. This
preserves updates for laptops that missed several releases:

```bash
python3 scripts/component-publish.py fetch \
  --channel stable --trust /secure/offlinewerk-update-trust.json \
  --output /srv/offlinewerk/previous
```

For the first release only, use `--allow-missing`; an absent channel then creates
no output directory. An expired catalog can be a signature-verified historical
baseline, but cannot authorize a new installation. Current key revocations still
apply. Set a new positive sequence greater than the previous channel sequence.

```bash
python3 scripts/component-publish.py prepare \
  --packages /srv/offlinewerk/packages \
  --component library --component media \
  --content /srv/offlinewerk/preparedness-content \
  --previous /srv/offlinewerk/previous \
  --channel stable --sequence 2 --valid-days 90 \
  --trust /secure/offlinewerk-update-trust.json \
  --output /srv/offlinewerk/update-2
```

Omit `--previous` for the first release. Its catalog needs the dependency closure,
so normally omit `--component` then to include all code packages. For a data-only
edition omit `--packages` and `--component`. Repeat `--content` for several data
directories. The result retains unchanged components and their immutable URLs,
orders dependencies, copies all required bytes for USB use and includes exact
corresponding-source archives. It is still unsigned.

To renew catalog validity without changing installed components, supply only
`--previous`, channel, a higher sequence, trust and output. Sign and publish that
new catalog normally; retained artifact bytes and versions do not change.

Withdraw exact unsafe versions with `--revocations withdrawals.json`, a JSON list
of `{id, type, version}` records. Publish required replacements in the same
catalog. Withdrawals accumulate; they are not erased by the next release.

## Sign, verify and publish

```bash
python3 scripts/component-release.py sign \
  --catalog /srv/offlinewerk/update-2/catalog.unsigned.json \
  --private /secure/offlinewerk-update-key.pem \
  --output /srv/offlinewerk/update-2/catalog.json

python3 scripts/component-publish.py verify \
  --bundle /srv/offlinewerk/update-2 \
  --trust /secure/offlinewerk-update-trust.json

python3 scripts/component-publish.py publish --dry-run \
  --bundle /srv/offlinewerk/update-2 \
  --trust /secure/offlinewerk-update-trust.json
```

Signing asks for the passphrase. For controlled automation, `--passphrase-file`
reads an owner-only regular file (0600 or stricter); never put a passphrase in
arguments or the repository. Add another signature by signing the first envelope
into a new filename, then make that fully signed envelope the final `catalog.json`.

Before a local publication, run the actual Debian lifecycle with an independently
selected older complete package build and the signed candidate:

```bash
docker build --tag offlinewerk-acceptance:local --file docker/acceptance/Dockerfile .
python3 scripts/acceptance-docker.py \
  --baseline /srv/offlinewerk/baseline-packages \
  --bundle /srv/offlinewerk/update-2 \
  --trust /secure/offlinewerk-update-trust.json \
  --output /srv/offlinewerk/update-2-acceptance
```

This must report success for real install, signed upgrade, fresh process,
personal-state retention and removal. The dedicated container has no network
during the lifecycle run. It is not a physical disk or desktop/polkit test. Use a
baseline older than the candidate core, app and engine versions and include
signed nonclinical data. An incomplete/failed run is not release acceptance.

After reviewing the artifacts and passing that gate, run the publish command
without `--dry-run`. The standalone publisher verifies artifacts but does not
itself launch Docker; the workflow below makes this lifecycle gate mandatory.
The publisher verifies signatures, role scopes, source/artifact hashes, Debian
control identities, dependency order and both architectures before a GitHub write.
It then:

1. Acquires `refs/tags/offlinewerk-publish-lock-stable` atomically and rechecks the
   channel baseline. Another publisher or a newer baseline stops this attempt.
2. Uploads and checks `updates-stable-2` as a draft. Existing immutable assets are
   checked and never overwritten. Only the complete release is made public.
3. Switches `catalog-amd64.json` and `catalog-arm64.json` in `updates-stable`, then
   the canonical `catalog.json`. Each alias contains a complete signed catalog.
4. Verifies all aliases and removes only its own lock.

The interface discovers updates at these fixed URLs:

```text
https://github.com/mauricehuschke/OfflineWerk/releases/download/updates-stable/catalog-amd64.json
https://github.com/mauricehuschke/OfflineWerk/releases/download/updates-stable/catalog-arm64.json
```

GitHub has no atomic replacement for all three assets. A short missing alias is
a retryable availability error; no incomplete catalog becomes trusted. A failed
upload leaves the previous channel or a resumable partial publication. Retry the
same verified bundle. If another release advanced the channel, fetch it and
prepare a newer sequence instead. If a crashed publisher leaves its lock, inspect
the run and ensure no publisher is active before an administrator deletes that
specific lock ref; never auto-break another publisher's lock.

The whole verified directory can also be transferred by USB. Publishing does not
install anything on a laptop. Code installation retains its administrator
authorization; automatic data updates follow the user's configured policy.

## Optional GitHub Actions workflow

The manual `Publish signed OfflineWerk components` workflow uses the same tools.
Configure the `offlinewerk-publishing` environment once, with a reviewer and:

| Setting | Contents |
|---|---|
| Variable `OFFLINEWERK_UPDATE_TRUST_JSON` | The same independently verified public trust policy used by image builders |
| Secret `OFFLINEWERK_SIGNING_KEY_PEM` | Encrypted PEM private key; never the public record |
| Secret `OFFLINEWERK_SIGNING_PASSPHRASE` | Its passphrase |

Run only reviewed repository revisions. Choose the channel, next sequence,
selected component IDs (`all`, an explicit list, or `none` for data-only updates)
and whether to include bundled nonclinical guide editions. `baseline_commit` is
an exact independently reviewed older source commit; it defaults to the complete
M9/0.2.0 baseline. That baseline is built separately and the real offline Debian
package lifecycle must pass before any release write. The initial candidate must
upgrade core, an app and an engine and contain data; later cumulative candidates
retain these upgrades, including when only a data edition changes. Changing the
oldest supported baseline is an explicit compatibility decision.

`first_release` must be explicit; `dry_run` defaults to true. A dry run still
builds/signs/verifies, executes the mandatory lifecycle gate and retains artifacts,
but publishes no GitHub Release. Docker unavailability or a failed lifecycle
blocks both modes; it is not converted into a successful skipped check. An
ordinary run uses bounded Contents write permission and both
workflow concurrency and the repository lock. No workflow runs on a push or PR.

Private key files exist only in a private temporary directory and are removed
after the step. The signing environment is removed before child git/gh commands;
no private material enters the artifact. Missing secrets/trust fail explicitly.
Keeping both encrypted key and passphrase in one CI environment entrusts that
environment with signing authority; use the local offline-signing route when
that is not an acceptable publisher policy.

## Rotate or revoke keys without reinstalling

Ordinary releases reuse established trust. A new trust root is never accepted
from an untrusted/self-signed feed. For rotation, create and independently verify
the new public key, then enroll it on existing hosts with the administrator
`component-release.py enroll` command from the [component integration guide](COMPONENT_UPDATES.md).
Ship new images with the overlap policy and sign transition catalogs with both
authorized keys. Only after the overlap period, revoke the old key on hosts and
in the publisher/image policy. A host that missed enrollment needs the verified
public record and administrator enrollment (USB is sufficient), not an OS
reinstallation. Remote unattended trust-root rotation is not implemented.

## Verification scope

The publication tests use actual encrypted Ed25519 signatures, real small Debian
packages and editable ZIP data. They exercise skipped-release catch-up,
same-version/downgrade refusal, missing/tampered sources, secret permissions,
channel races, exclusive locks, interrupted uploads and retry. GitHub mutations
use an explicit API double; no production release/key or live workflow execution
is claimed. The workflow's Docker gate is executable but has not been run merely
by checking in this workflow. Physical hardware and full image installation have
their own acceptance.

Primary API references: [GitHub releases](https://docs.github.com/en/rest/releases/releases),
[release assets](https://docs.github.com/en/rest/releases/assets) and
[Git references](https://docs.github.com/en/rest/git/refs).
