# Refresh the application screenshots

English | [Deutsch](SCREENSHOTS.de.md)

The [main README](../../README.md) introduces OfflineWerk through its real application views. Its English and German versions use separate captures of the corresponding interface language. The images belong to the repository and remain available in the offline documentation.

## What the capture runs

[scripts/capture-readme.cjs](../../scripts/capture-readme.cjs) starts the real Python application through [scripts/readme-demo.py](../../scripts/readme-demo.py), opens it in Chromium and saves 14 views in each language under docs/images/apps.

The temporary workspace contains generated text and CSV files, PNG pictures, synthesized audio, a six-second video test pattern, a supplied Takeout-style archive, disabled example cloud connections and partial practice records. The actual bundled lessons, SQLite databases, indexing, photo import, HTTP API and interface are used.

USB identity, reported capacity and the supported memory-policy host are explicit test fixtures. No physical drive is formatted, no account is authorized, no map or knowledge archive is downloaded and no native Kiwix, CoMaps or VLC window is captured. Missing clinical content and publisher trust keep their actual visible state.

Browser and Python connections outside loopback are blocked. The runner fails on an external request, an unhandled interface error or a change to the product-source fingerprint. It does not substitute API responses, edit rendered text or styles, or retouch screenshots.

## Prepare a capture environment

Use a disposable Linux development environment with Git, Node.js/npm, Python 3, Pillow, cryptography and FFmpeg. The helper uses the repository's existing test fixtures; it does not require installing OfflineWerk on the host. A suitable recent Pillow is needed for the generated image labels.

For example, install the capture browser tooling outside the checkout:

```bash
npm install --prefix /tmp/offlinewerk-capture playwright@1.62.1
/tmp/offlinewerk-capture/node_modules/.bin/playwright install chromium
```

The recorded capture used Playwright 1.62.1 with an explicitly selected Chromium 158.0.8127.0. Playwright's own browser installation may select a different Chromium revision. The provenance records the browser actually started; review new captures visually after a version change.

## Capture both languages

From the repository root:

```bash
OFFLINEWERK_PLAYWRIGHT_MODULES=/tmp/offlinewerk-capture/node_modules \
  node scripts/capture-readme.cjs
```

To select an existing compatible Chromium executable explicitly:

```bash
OFFLINEWERK_PLAYWRIGHT_MODULES=/tmp/offlinewerk-capture/node_modules \
  CHROMIUM_PATH=/absolute/path/to/chromium \
  node scripts/capture-readme.cjs
```

PYTHON can select the Python executable when dependencies are in a virtual environment. The capture uses a 1366 × 900 viewport and SwiftShader software WebGL. It replaces the existing capture files and their provenance; do not run it against personal data or replace the fixture with live credentials.

## Review and commit

Review both languages together. Check that the selected app, controls, lesson or player are visible, that captions match the picture and that any unfinished setup remains apparent. Keep use cases within the functions the product actually provides.

[The capture record](../images/apps/capture-provenance.json) contains the source revision, product fingerprint, browser, fixture boundaries, requested local paths, image hashes and capture-script hashes. It is not evidence of an installed distribution, complete archives, live-account imports or hardware qualification. Synthetic data is labelled in the README and in the captured workspace.

Update both README versions when a view or claim changes. Commit the images, provenance and any changed capture scripts together. After reviewing the bilingual text, record only the changed documentation pairs and run the documentation check:

```bash
python3 scripts/check-docs.py --record README.md
python3 scripts/check-docs.py --check
```

If this guide also changes, review its translation and additionally record docs/maintainers/SCREENSHOTS.md. Do not refresh all review hashes merely because screenshots were regenerated.

The core package includes the image directory. Rendered HTML embeds local images, and the download export also retains their relative files for the accompanying Markdown README. Verify those local image links when changing the export path.
