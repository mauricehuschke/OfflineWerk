# Find, preview and organize your files

English | [Deutsch](FILES.de.md)

Open **Files** in the OfflineWerk dashboard after connecting your registered data
drive and preparing its application data. Your files stay as ordinary files on
that drive, so they remain usable with native applications and on another
compatible OfflineWerk host.

## Where to put files

All paths below start inside the drive's `offlinewerk/` directory.

| Folder | Intended use |
|---|---|
| `library/documents/` | Personal documents and manuals |
| `library/music/` | Music and other audio |
| `library/pictures/` | Photos and pictures |
| `library/videos/` | Videos |
| `library/recordings/` | Your recordings |
| `work/` | Existing personal working files |
| `knowledge/` | Managed knowledge archives |
| `maps/` | Managed map collections |
| `cloud/` | Existing cloud import files and retained versions |
| `apps/cloud/instances/<id>/files/` | Public files imported by an individual connector |

Configuration, database state, credentials and recovery material are not exposed
as library files. A connector's account database beside its `files/` folder is
also private to the application. Do not edit managed map/archive generations
with the file manager; use the corresponding collection controls.

## Browse and search

Choose a library folder, then **Open folder** or **Up one folder**. Directory
pages contain at most 100 displayed entries. **Refresh** reads the directory
again without copying its contents. Hidden files and symbolic links are not
listed; managed file access also rejects hard links.

**Find indexed filenames in this folder** searches the media-owned index through
its public interface. If a new file does not appear in search, choose **Index
this folder** and continue any remaining scan in **Media**. Indexing has explicit
limits; an incomplete scan can leave files absent from search even though the
native file manager can see them.

## Open and export

**Open** shows a bounded text preview, an image preview or audio/video controls
where supported. Text previews stop after 128 KiB and display text literally;
HTML within a document is not executed. Other file types offer their applicable
native application or containing folder.

**Open document** starts installed LibreOffice for supported document formats.
**Open containing folder** starts the native file manager with its profile on
the HDD. Close native readers before safely removing the drive; unsaved documents
must be saved or deliberately discarded in that application.

Small browser downloads use **Download temporary copy (up to 32 MiB)**. Save the
copy explicitly to the desired drive if you need to keep it. For larger exports,
open the containing folder and copy files to your chosen target with the native
file manager. The library does not buffer a complete large video in memory to
produce a browser download.

## Rename and collection references

Choose **Rename**, enter one filename and check the warning about existing media
collections. Renaming stays in the same folder and refuses to replace an existing
destination. A renamed file receives a new path-based reference. Existing
playlists/albums retain the old reference rather than silently selecting another
file; edit the affected collection under **Media** and choose the new entry.

If a file changes during reading, or the disk disappears, the read stops. A stale
index entry must be refreshed before the updated file is streamed. Missing files
are not replaced with empty content, and private application paths cannot be
opened through the file or media endpoints.

See [media](MEDIA.md) for playlists, albums, subtitles and playback positions,
and [installation](INSTALL.md) for the initial drive setup.
