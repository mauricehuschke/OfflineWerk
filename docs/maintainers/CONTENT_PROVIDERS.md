# Technical content sources and trust boundary

English | [Deutsch](CONTENT_PROVIDERS.de.md)

`default.json` documents the three preconfigured **disabled** Kiwix selections. At runtime, the same reviewed definitions are loaded from `offlinewerk.catalog`; a custom file catalog can be supplied explicitly through the Python API. After the drive is registered, the selection is stored in `offlinewerk/config/sources.json` on the HDD. The templates contain no invented versions or checksums.

## Kiwix

The adapter queries the official OPDS v2 interface using the book name and language, selects the requested `flavour`, and then chooses the latest published edition. For example, the book name is `wikipedia_de_all`; `maxi` is a separate field. SHA-256 and the exact byte count come from the official publisher's `.meta4` document retrieved over HTTPS. **The OPDS file size is rounded to KiB and is not used as an exact length.**

Downloads use the fixed official host `mirror.download.kiwix.org`. HTTP and unapproved redirect destinations are rejected. If this mirror is unavailable, the active edition is preserved. There is no silent fallback to arbitrary unknown hosts and no download without a digest.

After the complete SHA-256 comparison, the ZIM header is checked and, if installed, `zimcheck --checksum` is run. These checks establish transfer integrity and perform limited structural validation. They are **not an expert review of the content** and do not replace actually opening the archive in the Kiwix viewer for the first time. Digest metadata comes from the publisher; it is not an additional independent digital signature.

Kiwix archives are downloaded in full. Interrupted downloads resume only with a consistent HTTP Range response and a fresh digest calculation over the entire file. An atomically replaced state in `state/content.json` determines the active version; previous files are retained. Old versions are not cleaned up automatically. Storage monitoring also keeps a 20 GiB reserve free.

## Custom HTTPS sources

Direct sources require `id`, `title`, `kind`, `provider: "https"`, `url`, and `sha256`; optional fields are `size_bytes`, `max_bytes`, `version`, and `enabled`. Initially, `enabled` is `false`. The download host must be included in the published trust list in `src/offlinewerk/catalog.py`. A new domain requires a deliberate change to, and review of, the source policy; there are no executable code plugins in the browser.

A direct source is bound to content with a known SHA-256 digest. It does **not automatically follow changing files behind a `latest` URL**. For a new edition, the URL and digest are updated together; if the content does not match, the previous version remains active. Providers with a trustworthy machine-readable update catalog may later be added as separate declarative adapters.

## Complete world archive

The primary map path is now the separate CoMaps adapter: it downloads every
unique file in a signed region manifest, including the world basemap and
coastlines. The native CoMaps application provides offline search, routing, and
topography within the capabilities of its Linux version. Configuration and
limitations are documented in [WORLD_MAPS.md](../WORLD_MAPS.md) and
[COMAPS.md](../COMAPS.md). This adapter is separate from the additional raster
map sources described below.

## Additional raster maps

The additional browser viewer supports **raster MBTiles** with PNG/JPEG/WebP tiles using the usual TMS scheme. The file already contains rendered tiles, so it requires no online style, web fonts, or external sprites. The supported subset requires actual `metadata` and `tiles` tables; normalized archives that use views must first be converted to this layout. This raster viewer does not handle vector MBTiles/PBF, PMTiles, or Garmin IMG and provides neither address search nor route calculation. The world archive uses the CoMaps integration described above instead.

A map archive is available only after a real, compatible file obtained in accordance with its license has been successfully verified and activated. Without an installed map, the manager must not report offline map readiness. Source attribution from the metadata must be displayed in the viewer. There is no automatic bulk downloading from public OSM tile servers.

Existing maps can be imported with `offlinewerk import-map DATEI --id region --title "Meine Region" --sha256 PRUEFSUMME`. The file must already reside on the registered HDD, must not be a symbolic link, and is neither moved nor deleted. In addition to the source file, the import requires space for the verified library copy and a 20 GiB reserve. A second edition under the same ID retains its predecessor for rollback. The catalog definition and activation are saved atomically together. Local sources appear as `provider: "local"` and can be updated only through a new verified import; the online updater does not download a supposed new edition for them. The Python API `ContentManager.import_local(..., kind="zim")` also supports existing ZIM archives.

## Cloud files

The cloud adapter uses only `rclone copy` from a previously configured remote to the local HDD. Each run creates a separate `--backup-dir` for local versions that are overwritten. Cloud deletions are not propagated to the HDD. The source configuration resides in `config/rclone.conf` with mode 0600; secrets do not appear in profile API responses.

Both `--cache-dir` and the rclone process's temporary working directory are on the HDD. The installed rclone executable remains on the SSD.

This provides **file versioning, not an atomic snapshot of the entire cloud service**. A failed run may already contain files that were successfully updated. The timestamp of the last complete success is not advanced; errors and running/interrupted states remain visible. A backup on the same HDD does not protect against HDD failure. Cloud-native documents, photo services, and note-taking services require provider-specific acceptance testing of their export coverage.

## Primary sources

- Kiwix OPDS v2 and `kiwix-serve`: https://github.com/kiwix/kiwix-tools/blob/main/docs/kiwix-serve.rst
- Published Kiwix checksums: https://hub.kiwix.org/weblog/2026/03/question-time-q1-2026/
- MBTiles specification: https://github.com/mapbox/mbtiles-spec/blob/master/1.3/spec.md
- rclone `copy`: https://rclone.org/commands/rclone_copy/
- rclone `backup-dir`: https://rclone.org/docs/#backup-dir-dir

Live provider probe on 2026-12-01: OPDS and Metalink metadata for the German computer selection were successfully read and parsed. The large content archive was not downloaded in this development environment. Offline acceptance testing of real content takes place on the target device or a representative test installation.
