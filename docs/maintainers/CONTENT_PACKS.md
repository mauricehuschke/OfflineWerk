# Maintain instructional content packs

English | [Deutsch](CONTENT_PACKS.de.md)

The instruction engine serves data-only bilingual packs from verified content
generations on the registered HDD. It uses `ComponentUpdater.active_content()`
on every open, checks the generation identity and file digests, then checks the
current independent review policy for clinical material. It never imports code,
arbitrary 3D models or public keys from a content pack.

The user workflow is described in [the instruction guide](../INSTRUCTIONS.md).
The supplied originals contain four packs, thirteen practical guides with 78 steps and twelve species profiles.
They are not independently certified specialist material. No clinical pack or
production reviewer key is supplied.

Seven clinical drafts with 42 steps are held in `docs/maintainers/review-inputs/first-aid-field.json` outside the installable practice packs. Rebuild the 32 studies from the repository root with Blender 5 and `blender -b --factory-startup --python-exit-code 5 --python scripts/blender-field-guides.py`. Compare the native file, GLB and rendered image to the sources and specialist review before release. See the [fieldbook](../FIELD_GUIDES.md) for credits.

## Content schema and immutable editions

Use a content component ID beginning with `guide-`, one of `preparedness`,
`outdoors`, `repair`, `nature` or `first-aid` as its `app_id`, and a new version whenever
any byte of the released edition changes. Keep `pack.json` inside the component
ZIP. Its IDs and version must match the signed component catalog. Each pack
includes:

- English and German titles, summaries, safety text and practical steps;
- a material list, stable step/checklist/question IDs and answer explanations;
- references with HTTPS URLs and check dates, authorship, a complete license
  notice and a review deadline;
- `safety_class`, with `clinical` mandatory for `first-aid` and `nonclinical`
  required for the other four applications;
- `mode: learning` or, for authenticated clinical packs only, `mode: emergency`;
- optional allowlisted `scene_id`, `scene_step` and `illustration_id` values;
- for clinical packs, bilingual `clinical_context` fields: `audience`,
  `jurisdiction`, `population` including exclusions, and `source_edition`.

The complete machine schema is enforced by `validate_pack()` in
`src/offlinewerk/instructions.py`. Unknown fields, unsupported languages,
arbitrary scene IDs and executable fields fail validation. Text is rendered as
text, not HTML. No step is hidden behind a quiz in emergency mode.

Instruction ZIPs are bounded to 8 MiB, 32 entries and 2 MiB per file. Stored,
Deflate and Bzip2 ZIP members are accepted; encrypted members, links, special
files and other compression methods are refused. This layer is intended for
text and metadata. The separate installed renderer supplies fixed diagrams.

Each component version is immutable. Progress IDs include component ID,
version, exact pack SHA-256 and lesson ID. AppState stores notes and practice
records independently under `apps/<app>/state/state.sqlite`; update operations
must not reset those records. Previous versions' notes remain in history.

## Bootstrap the original practice packs

`catalogs/instructions/` contains the original JSON files copied into the Debian
package. `BUNDLED` in `instructions.py` pins their exact SHA-256, filename, app
and version. The explicit `install_bundled()` action accepts only those bytes,
original authorship and nonclinical classification. It writes deterministic
temporary ZIPs on the HDD and uses the existing immutable component activation
routine. It does not enroll release keys, accept an arbitrary source path from
the API, or advance catalog sequence floors.

An existing newer pack is retained. A known withdrawal blocks reinstallation.
A crash after generation creation can be retried using that exact generation;
existing personal notes are not restored from an earlier backup. Normal
independent content updates use the signed component release process described
in [component maintenance](COMPONENT_UPDATES.md).

After changing an original, review both languages, choose a new version and
update the packaged digest pin deliberately. Do not repair a mismatch by
relabeling altered bytes as the same immutable version. Pinned old editions are
also checked when read, so rewriting a writable HDD receipt cannot change the
bundled original silently.

## Required activation integration

The generic component updater must call:

```python
validate_instruction_payload(
    item, payload,
    review_trust="/etc/offlinewerk/instruction-trust.json",
    trust_owner=0,
    now=current_time_or_none,
    validate=storage.validate,
)
```

Call this during bundle inspection and again immediately before content
activation. It returns immediately for unrelated components. For IDs beginning
with `guide-` or `app_id == "first-aid"`, it checks bounded archive input,
schema, component identity, license and clinical approvals. Do not rely only on
a post-install reader rejection. The reader repeats the checks to enforce
later withdrawals, key revocations, expiry and changed bytes.

The authenticated HTTP adapter exports `get()` and `post()` in
`instruction_http.py`. The dashboard module has default export
`registerInstructions(kit)` and registers the four application views. It uses
the standard local UI helpers and the optional `waitJob()` helper. The installer
uses `Manager.start_action()`; progress saves use short AppState transactions
with an expected revision.

Routes are `GET /api/instructions/catalog`, `/lesson`, `/history` and
`/emergency`, plus `POST /api/instructions/install-bundled` and `/progress`.
There is no API for enrolling keys, bypassing review, uploading code or granting
clinical approval. The emergency-information endpoint needs no data drive.

## Independent clinical approval

The root-owned SSD file `/etc/offlinewerk/instruction-trust.json` is a separate
trust policy from component release signing. Package
`profiles/instruction-trust.json` there as a conffile; its default key list is
empty. The policy and its ancestors must be administrator-owned and protected
against ordinary-user writes. Do not put this trust file on the personal HDD.

A trusted key record has `id` equal to SHA-256 of its raw 32-byte Ed25519 public
key, `public_key` as base64, one `role` (`clinical`, `editorial` or `translation`),
a stable `reviewer_id`, allowed `components` and allowed `languages`. Enrollment
must verify the person's identity, relevant qualifications, assigned role,
independence and public-key fingerprint through an authenticated channel.
The software cannot establish professional qualifications from a key alone.

A clinical ZIP also contains `approvals.json`:

```json
{
  "schema_version": 1,
  "statements": [
    {
      "signed": {
        "schema_version": 1,
        "domain": "offlinewerk.clinical-approval.v1",
        "component_id": "guide-first-aid-example",
        "version": "1.0.0",
        "pack_sha256": "EXACT_64_CHARACTER_SHA256",
        "languages": ["de", "en"],
        "modes": ["learning", "emergency"],
        "role": "clinical",
        "reviewer_id": "ENROLLED_REVIEWER_ID",
        "issued_at": 0,
        "expires_at": 0,
        "license": "CC-BY-4.0"
      },
      "key_id": "ENROLLED_PUBLIC_KEY_SHA256",
      "signature": "BASE64_SIGNATURE"
    }
  ]
}
```

This is a nonfunctional shape example, not approval evidence. A valid package
needs three valid statements, one for each role, with three distinct enrolled
reviewer identities. Signatures cover canonical UTF-8 JSON with sorted keys,
compact separators, no ASCII escaping and no non-finite numbers, using the
vetted `cryptography` Ed25519 implementation. See its
[official signing documentation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

Every accepted statement binds the exact pack bytes, component/version,
languages, use modes, license, reviewer identity and role. Approval lasts at
most 366 days and cannot authorize a different edition. A missing role,
incomplete language scope, changed digest, revoked key, invalid signature,
expired statement or reached pack review deadline blocks use. A clock earlier
than signed evidence also blocks use. An ordinary content-release signature
cannot substitute for these independent approvals.

## Produce review statements without sharing private keys

Each independently enrolled reviewer reviews the complete frozen bilingual
pack, its source edition, intended population, emergency/learning modes,
exclusions and reuse rights. Review must happen before signing. Keep each
reviewer's encrypted Ed25519 PEM key separate; never collect all private keys
in the release job or generate production approvals from test identities.

After recording the exact reviewed file SHA-256, a reviewer can run:

```bash
python3 scripts/instruction-review.py \
  --pack /absolute/path/pack.json \
  --key /absolute/path/reviewer-encrypted.pem \
  --reviewer-id actual-enrolled-reviewer \
  --role clinical \
  --valid-until YYYY-MM-DD \
  --confirm-digest EXACT_REVIEWED_SHA256 \
  --output /absolute/path/new-clinical-statement.json
```

Replace every placeholder. The expiry is 00:00 UTC on the supplied date. The
utility prompts for the private-key passphrase without putting it in arguments
or logs. The key must be encrypted, owned by the reviewer and readable only by
that account. The output must be a new file. The tool neither creates/enrolls
keys nor installs content; it proves use of a key, not that review occurred.

The editorial and translation reviewers produce their own statements using
their separately enrolled keys and roles. Combine the three statement objects
under `statements` in `approvals.json`, package it beside the exact `pack.json`,
and perform the normal signed component release. Retain the review evidence
and enrollment records outside the public pack where appropriate. Any content
change requires a new version and new exact-byte approvals.

## Licensing and release gates

Accepted license IDs are MIT, CC0-1.0, CC-BY-4.0 and CC-BY-SA-4.0. The allowlist
does not prove that the claimed license applies. The editorial reviewer must
check the exact source edition, attribution, adaptations and redistribution
terms. Public availability of a guideline is not redistribution permission.
For example, the current [OpenStax licensing information](https://help.openstax.org/s/article/Licensing-information-of-OpenStax-textbooks)
states CC BY-NC-SA; that is outside this unrestricted redistribution allowlist.
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) permits commercial
reuse subject to its attribution and other terms. Do not copy restricted
guidelines or diagrams into a pack merely by assigning another license string.

Clinical classification also needs editorial inspection. A schema validator
cannot recognize every medical procedure disguised as nonclinical text. Only
release reviewed source classifications, and do not use a nonclinical app to
avoid the first-aid approval process. Actual clinical and translation signoff
remains an external release gate; this implementation does not supply it.

Known component withdrawals are enforced through the component updater. Review
key withdrawals use `revoked_key_ids` in the protected review policy. Offline
devices cannot learn a new withdrawal until updated. A correct clock and a
maintained revocation delivery process are operational requirements.

## Verification

`PYTHONPATH=src:tests python3 -m unittest test_instructions -v` exercises actual
ZIP content activation, SQLite notes, version changes, interruption recovery,
digest checks, withdrawals, absent storage and real Ed25519 signatures. The
signer utility is tested with encrypted temporary PEM keys. All reviewer names
and signatures in these tests are fixtures with no clinical authority.

The integrated release must additionally test the generic updater's activation
hook, dashboard routes, offline operation, keyboard navigation, optional 3D
failure, package contents and real hardware. Record actual clinical approval,
license provenance and device acceptance separately; do not infer them from a
passing software test.
