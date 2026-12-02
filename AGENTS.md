# Working on OfflineWerk

English | [Deutsch](AGENTS.de.md)

These instructions apply throughout this repository. Follow the user's current
instructions when they change the requested scope.

## Repository

The canonical repository is [mauricehuschke/OfflineWerk](https://github.com/mauricehuschke/OfflineWerk).
Use the current `main` branch as the base for new work. Keep historical
verification records tied to the revision at which they were recorded.

## Keep documentation in both languages

English is the default documentation language. Each Markdown guide has a German
counterpart beside it, with `.de` before the extension: `README.md` and
`README.de.md`, or `INSTALL.md` and `INSTALL.de.md`.

For every addition or change to instructions, update both language versions in
the same change. A German copy is a maintained translation, not an archived
older edition. Preserve the same features, commands, prerequisites, limitations
and verification status in both versions.

Place a link to the other language directly below the title. Local document
links stay in the current language; the explicit language switch links to the
counterpart. Check heading fragments when translating headings. Keep script
names, option names, paths, identifiers, hashes and executable examples valid.
Use inline Markdown links and `#` headings (ATX). The checker explicitly
rejects reference-style links, HTML links and Setext headings instead of silently
skipping them. Put literal link examples inside fenced code blocks.
Translate explanatory text and comments where appropriate. Quote the actual
interface labels: translating documentation does not translate the application.

Every README is for end users. Put build, integration and maintenance
instructions in `docs/maintainers/`. Keep source references and clearly state
which tests were performed; a successful source or package check is not a
completed image build, installation or hardware test.

## Review and check documentation changes

1. Update the English document and its German counterpart.
2. Review their meaning, examples, limitations and local links together.
3. Record only the pair or pairs you reviewed, using repository-relative English
   paths, for example:

   ```bash
   python3 scripts/check-docs.py --record docs/maintainers/DOCKER_BUILD.md
   ```

4. Run the complete documentation check:

   ```bash
   python3 scripts/check-docs.py --check
   ```

Commit both documents and `docs/translation-status.json` together. The check
covers the root Markdown files and Markdown files below `docs/` and `catalogs/`.
It detects missing counterparts, missing language switches, broken local file
or heading links, unintended language changes, and content changed since the
recorded review. It does **not** establish semantic equivalence. Do not refresh
hashes merely to hide an unreviewed translation.

`--record` can be repeated for several reviewed pairs. `--record-all` is for an
initial inventory or a deliberate review of every pair. The existing manual CI
workflow and `scripts/check-build.sh` run the read-only documentation check;
recording hashes must never be an automatic validation step.

## Keep offline documentation usable

The distribution exporter provides English and German download pages, user
guides and source notices. The Debian package contains both documentation
languages. When changing the exported guides or generated text in
`scripts/build-distribution.py`, update both languages and verify the actual
rendered local links. Keep the German README and these instructions in source
archives as well as in the repository. Do not introduce network dependencies
for reading the exported guides.
