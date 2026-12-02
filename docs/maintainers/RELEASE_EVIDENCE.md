# Verify release review evidence

English | [Deutsch](RELEASE_EVIDENCE.de.md)

`scripts/release-evidence.py` checks reviewer signatures, their current authority,
required review cases and the integrity of supporting files for one exact release
bundle. It does **not** run hardware tests, prove that a reviewer performed them,
certify source completeness, approve medical content or publish a release.

The repository's `profiles/release-trust.json` deliberately contains no trusted
reviewer keys. Verification with that policy fails. Do not populate it with test
keys or infer release-review authority from a component publisher key.

## Prepare a completed, unchanged bundle

Run the commands below from an independently trusted OfflineWerk checkout on
Linux with Python 3 and Debian's `python3-cryptography` package available. The
verifier and hardware criteria must come from that trusted checkout, rather than
from an untrusted download you are trying to assess.

Finish the [distribution build](BUILD.md) first. Its bundle must contain:

- `release.json`, its declared image and every declared source artifact;
- English/German download pages and installation pages at the declared paths;
- `metadata/hardware-targets.json`, matching the independently reviewed profile
  byte for byte;
- `metadata/source-inputs.json`, `packages.tsv`, `components.json`,
  `source-closure.json` and `memory-policy.json`, all under `metadata/`.

The build-in-progress marker must be absent. Symlinks, hard links and special
files are refused. Keep the bundle unchanged throughout review and verification.
The verifier hashes all its files, including unlisted metadata, documentation,
checksums and signatures. Adding a file or changing JSON whitespace changes the
bundle identity. It rechecks directory membership and file identities to detect
changes during verification.

Keep evidence and reports outside the bundle. Evidence and bundle directories
must not contain one another. Use direct paths with no symlink ancestors or `..`.
For example, prepare a review workspace after entering the real bundle path:

```bash
read -r -p "Absolute path to the completed bundle: " BUNDLE
REVIEW_BASE="$HOME/offlinewerk-release-review"
umask 077
mkdir -p "$REVIEW_BASE/records/proofs" "$REVIEW_BASE/reports" "$REVIEW_BASE/keys"
```

This directory name is an example, not a prescribed location for private keys.
Signing keys belong on the responsible reviewer's protected signing machine.
The tool never modifies the bundle or creates missing output directories. It
writes complete JSON through an atomic, exclusive publication: an existing file
or symlink is an error. Choose a new output name for every replacement report.

## Create real reviewer keys and an explicit trust policy

Use the existing signing-key generator. It creates a real Ed25519 key encrypted
with a passphrase; it does not enroll release authority:

```bash
python3 -I scripts/component-release.py keygen \
  --private "$REVIEW_BASE/keys/hardware-reviewer.pem" \
  --public "$REVIEW_BASE/keys/hardware-reviewer.public.json"
```

The release reviewer runs the same command on their own signing machine with
`release-reviewer.pem` and `release-reviewer.public.json`. Transfer only public
records to the verification machine. If one person is explicitly authorized for
both roles, separate keys still do not establish independent human review. Keep
private keys owner-only and outside source archives, bundles and evidence logs.

Check each public-key fingerprint through an independently trusted channel. The
fingerprint is the SHA-256 of the raw 32-byte public key, not of its JSON file.
The following authoring example reads the real public records, checks the
fingerprints you supply, and writes a new policy. It grants the hardware key only
`thinkpad-x270`, the release key only `release`, and expires both after 30 days.
For a Pi bundle, authorize `raspberry-pi-4b` and `raspberry-pi-5` explicitly only
when those scopes have been approved. Do not extend scopes automatically.

```bash
read -r -p "Independently verified hardware reviewer fingerprint: " HW_FINGERPRINT
read -r -p "Independently verified release reviewer fingerprint: " RELEASE_FINGERPRINT
python3 -I - "$REVIEW_BASE/keys/hardware-reviewer.public.json" "$HW_FINGERPRINT" \
  "$REVIEW_BASE/keys/release-reviewer.public.json" "$RELEASE_FINGERPRINT" \
  "$REVIEW_BASE/reviewer-trust.json" <<'PY'
import importlib.util
import time
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location("evidence", "scripts/release-evidence.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
keys = []
for path, expected, role, targets in (
    (sys.argv[1], sys.argv[2], "hardware", ["thinkpad-x270"]),
    (sys.argv[3], sys.argv[4], "release", ["release"]),
):
    public = helper.read(path)
    if set(public) != {"id", "public_key"} or public["id"] != expected:
        raise SystemExit("The independently verified fingerprint does not match")
    keys.append({**public, "roles": [role], "targets": targets,
                 "expires_at": int(time.time()) + 30 * 86400})
policy = {"schema_version": 1, "repository": helper.REPOSITORY,
          "keys": keys, "revoked_key_ids": []}
known = {row["id"] for row in helper.read("profiles/hardware-targets.json")["targets"]}
helper.validate_trust(policy, known)
helper.write_new(Path(sys.argv[5]), policy)
print("New policy written for independent review; repository trust was not changed.")
PY
```

Review the resulting policy before choosing it with `--trust`. This command does
not change the repository policy or an installed system's update trust. Scope
lists must be nonempty, unique and explicit; wildcards and unknown targets are
refused. Roles are `hardware` and `release`. Expiry is an integer Unix timestamp.
The public key must match its fingerprint. Malformed records anywhere in the
policy invalidate it, even when another key would otherwise verify.

To revoke a reviewer, add their exact fingerprint to `revoked_key_ids` in a new
reviewed policy revision and use that revision for subsequent verification.
Keep revocations when removing old key records. Expired and revoked keys cannot
qualify old attestations under the current policy. This is a current-trust gate,
not an archival validation service. Review expiry and scope changes deliberately.

## Prepare and complete attestations

Generate unsigned templates. Every case starts as `not-run`; the reviewer and
review time are empty, and no observed device is invented:

```bash
python3 -I scripts/release-evidence.py template --bundle "$BUNDLE" \
  --kind hardware --target thinkpad-x270 \
  --output "$REVIEW_BASE/records/thinkpad-x270-draft.json"
python3 -I scripts/release-evidence.py template --bundle "$BUNDLE" \
  --kind release --output "$REVIEW_BASE/records/release-draft.json"
```

For `raspberrypi-arm64`, generate one hardware template for each of
`raspberry-pi-4b` and `raspberry-pi-5`, plus a release template. Candidate IDs must
exactly match the reviewed hardware profile for the bundle's architecture. A
missing candidate is a blocking omission; another model's evidence is not a
substitute. `--profiles /absolute/path/to/reviewed-profile.json` can select an
independently reviewed profile, but its exact bytes must match the bundled copy.

Perform the [hardware acceptance cases](HARDWARE_ACCEPTANCE.md) and the additional
cases in each template. Capture the actual observed model, memory, system medium,
data medium, firmware, graphics and USB enclosure without private serial numbers.
Additional cases cover codecs/VLC, first and incremental cloud sync, first-aid
review gating, credential lifecycle, package installation/upgrade/removal,
Three.js WebGL 2 and its 2D alternative, installed component manifest hashes and
memory policy. For memory policy, verify persistent swap, hibernation and core
dumps on the installed target, including `LimitCORE=0`; an image configuration
receipt is insufficient evidence of runtime behavior.

The release review separately covers corresponding-source closure and receipts,
licenses/attribution, component/version consistency, recovery media, both
languages, signatures/checksums and memory policy. Check the actual installed
component manifests against `metadata/components.json`, and inspect the source
and memory-policy receipts. Do not treat their presence as a completed review.

Edit each draft using the actual observations:

- Set `reviewer` to the responsible real reviewer and `checked_at` to the actual
  review time as integer Unix seconds. It must not predate the build or exceed
  the verifier's current clock by more than five minutes.
- Use `physical-hardware` for hardware records and `release-review` for release
  records. Fixture, simulator, VM and `not-run` environments are refused.
- Set a required case to `passed` only after performing and reviewing it. Attach
  one or more nonempty supporting files using paths relative to `records/` and
  their exact lowercase SHA-256. Use `sha256sum` on those real files.
- Record limitations candidly. The verifier preserves this text but cannot decide
  whether it makes a public claim inappropriate. A missing or failed required
  case cannot be waived through a limitation or omitted from the template.

No provided command bulk-converts cases to `passed`. Template generation is not
test execution. The signing command refuses incomplete claims and cannot sign a
passing release review while the immutable source-closure record is blocked.

## Sign the completed claims

Each reviewer signs their completed claim on their own signing machine after
checking the bundle and supporting evidence. The key must be encrypted PKCS8
Ed25519, owned by the current user, with no group/other permissions. The passphrase
is prompted interactively; do not put it in a command-line argument or log.

```bash
python3 -I scripts/release-evidence.py sign --bundle "$BUNDLE" \
  --evidence "$REVIEW_BASE/records" \
  --attestation "$REVIEW_BASE/records/thinkpad-x270-draft.json" \
  --private "$REVIEW_BASE/keys/hardware-reviewer.pem" \
  --output "$REVIEW_BASE/records/thinkpad-x270.json"
python3 -I scripts/release-evidence.py sign --bundle "$BUNDLE" \
  --evidence "$REVIEW_BASE/records" \
  --attestation "$REVIEW_BASE/records/release-draft.json" \
  --private "$REVIEW_BASE/keys/release-reviewer.pem" \
  --output "$REVIEW_BASE/records/release.json"
```

Hardware envelope filenames are the exact candidate ID plus `.json`; the release
review envelope is `release.json` in the evidence directory. Keep both separate
from the bundle's `release.json` manifest. The signer rechecks the bundle identity,
profile, required cases and supporting hashes before publishing an envelope. A
signature grants no trust by itself; the selected independent policy decides
which role and target the key may represent.

## Verify and interpret the report

```bash
python3 -I scripts/release-evidence.py verify --bundle "$BUNDLE" \
  --evidence "$REVIEW_BASE/records" \
  --trust "$REVIEW_BASE/reviewer-trust.json" \
  --output "$REVIEW_BASE/reports/verification-1.json"
```

Exit status 0 means the attestation/integrity gate passed without a recorded
source blocker. Exit status 2 means blocked or invalid input. A complete run with
missing or invalid attestations writes a blocked report. Malformed inputs, an
empty/invalid trust policy, changed bundle files or unsafe output paths can stop
before a report is written; read standard error. Existing output files are never
overwritten. Keep reports outside the bundle and rerun after any trust change.

The report distinguishes `attestation_gate_passed` from `release_gate_passed`.
The latter also requires complete source closure, empty source blockers and
complete own/APT/third-party source receipt statuses. A signature cannot override
an explicit missing Flatpak source bundle. All required targets and the release
review need at least one valid, currently authorized signature for their exact
role and target. Extra unknown signatures add no authority; malformed or duplicate
signatures are rejected.

The report records hashes of the release manifest, full bundle, hardware profile,
trust policy and each accepted attestation. Supporting files are rehashed, and
input identities are checked again before completion. Verification does not
freeze the filesystem afterward; preserve the verified files or verify a copy
again before using it. Signatures use the script's sorted, compact UTF-8 JSON
serialization of the `signed` object, not the presentation whitespace of its
envelope. The release manifest and bundle files are bound by their exact bytes.

`hardware_execution_verified`, `public_release_approved` and `promotion_performed`
remain false. The tool cannot establish who controlled a key, whether a log is
truthful, whether hardware was actually exercised, semantic translation quality,
medical approval, source/license completeness or adequate real-world performance.
Those require accountable review. Successful verification does not alter image
metadata, hardware qualification, download pages or any GitHub release.

## Verification of this tool

Run its focused tests with:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -p test_release_evidence.py -v
```

The tests generate real temporary Ed25519 keys and execute key generation, signing
and verification through the CLI. They exercise tampering, scope, revocation,
missing hardware, fixture/VM rejection, bilingual entry points, source blockers,
concurrent file changes and exclusive output publication. All device records,
reviewer labels and nonbootable image bytes in these tests explicitly say they
are synthetic fixtures. They are deleted afterward and never enter production
trust. No physical hardware or release approval is established by these tests.

The cryptographic operations follow the upstream
[Ed25519 API](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/ed25519/)
and [encrypted key serialization](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/serialization/).
The file handling uses Python's
[directory-descriptor operations and synchronization](https://docs.python.org/3/library/os.html).
See [component updates](COMPONENT_UPDATES.md) for the separate code/content update
trust boundary.
