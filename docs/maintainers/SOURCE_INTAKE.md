# Corresponding source intake

English | [Deutsch](SOURCE_INTAKE.de.md)

A preview image can be built before all external source archives are collected, but public release remains blocked. `metadata/source-closure.json` records the actual state. A project URL, a source tag or a successful binary download is not a collected source archive.

## What is already collected

The component builder creates the exact `offlinewerk-components-source.tar.xz` used by all 17 packages, with file hashes, source version and source-tree hash. The image exporter checks every installed component against that receipt and copies the actual archive.

The APT collector fetches the exact source package versions corresponding to installed Debian/Raspberry Pi packages and preserves their copyright notices. Only the explicitly declared OfflineWerk binary packages are excluded from APT fetching; their exact own-source receipt is required instead. An unknown package cannot claim that exclusion by using an `offlinewerk-` prefix.

The bundled Three.js files retain their upstream licence and provenance. The full pinned upstream archive is a separate source-intake requirement.

## Prepare the external sources

After a real preview build has produced its verified CoMaps installation receipt, create a draft in a separate source-input directory:

```bash
mkdir -p /srv/offlinewerk/runtime-sources
python3 scripts/runtime-source-bundle.py template \
  --runtime-receipt /srv/offlinewerk/preview/metadata/comaps-installed.json \
  --three-provenance src/offlinewerk/static/vendor/three/0.180.0/PROVENANCE.json \
  --output /srv/offlinewerk/runtime-sources/receipt.json
python3 scripts/runtime-source-bundle.py fetch-three \
  --three-provenance src/offlinewerk/static/vendor/three/0.180.0/PROVENANCE.json \
  --output /srv/offlinewerk/runtime-sources/three-0.180.0.tgz
```

The fetch command accepts only the tracked npm archive URL and SHA-256 pin. Its output supplies the verified byte length for the draft. No source download is treated as a runtime or hardware test.

For **every** app/runtime ref and exact OSTree commit in `runtime_sources`, collect the corresponding source archives, upstream licence notices and build instructions. Use the pinned CoMaps build manifest/source lock and the exact upstream runtime build declarations; preserve required patches, generated-source inputs and other material necessary under the relevant licences. Record HTTPS source origins as provenance. This work requires substantive review: matching a filename or declaring a commit does not establish that an archive is adequate corresponding source.

All supplied files live directly in the source-input directory and use plain filenames. Each entry in `archives`, `licenses` and `build_instructions` has this form:

```json
{"file":"actual-source.tar.xz","sha256":"<actual SHA-256>","bytes":12345}
```

Replace the illustrative hash and byte length with the real values. Archives must be nonempty readable tar/ZIP files; notices and instructions must be readable UTF-8 text. A single archive can be explicitly associated with more than one ref if review establishes the coverage. Nothing is executed or unpacked into the system.

Complete the pinned Three.js `archive.bytes` field from the fetch result, then change the draft's `status` to `ready-for-review`. Keep `semantic_review_required: true`. The original draft has empty source lists and cannot pass.

## Verify and include

```bash
python3 scripts/runtime-source-bundle.py verify \
  --runtime-receipt /srv/offlinewerk/preview/metadata/comaps-installed.json \
  --three-provenance src/offlinewerk/static/vendor/three/0.180.0/PROVENANCE.json \
  --receipt /srv/offlinewerk/runtime-sources/receipt.json \
  --source-dir /srv/offlinewerk/runtime-sources

sudo python3 scripts/build-distribution.py --target pc-amd64 \
  --workdir /srv/offlinewerk/rebuild-work \
  --output /srv/offlinewerk/rebuild-download \
  --runtime-sources /srv/offlinewerk/runtime-sources
```

Both build destinations must be new or empty. The supplied sources must match the actual installation receipt of this build, including architecture. The exporter verifies file lengths/hashes again when copying, includes source archives/notices/instructions under `sources/runtime/`, and binds the intake receipt and verification record into metadata.

For Docker, build/check the appropriate native builder first, then mount the source inputs read-only when running its controller:

```bash
docker compose -f docker-compose.build.yml run --rm --no-deps \
  --volume /srv/offlinewerk/runtime-sources:/runtime-sources:ro \
  builder build --runtime-sources /runtime-sources
```

Use the existing target/platform configuration for a Pi build; an amd64 source receipt cannot cover arm64 runtime commits. The controller forwards the explicit input to the same distribution exporter.

Without these inputs, source closure remains `incomplete`, with `comaps-flatpak-sources` and `three-corresponding-source` blockers. Successful intake makes byte/identity closure `complete`; it does not replace the independent corresponding-source/licence/build-instruction review.

## Public-release boundary

The exporter always sets `public_release_ready: false`. The release-evidence verifier additionally requires trusted reviewer signatures and actual target evidence bound to the final bundle's exact bytes. Incomplete source closure blocks that gate even if attestations are otherwise valid. Templates, source test fixtures, browser-only tests and image-format checks cannot satisfy physical hardware acceptance.

Rebuilding or modifying a release bundle changes its evidence binding. Keep the final image, components, source artifacts, metadata and supporting evidence immutable during review. See [component packages](COMPONENT_PACKAGES.md) and the release-evidence maintainer guide supplied with the project.
