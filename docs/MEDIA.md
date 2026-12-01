# Your offline music, pictures and videos

English | [Deutsch](MEDIA.de.md)

Open **Media** in the OfflineWerk dashboard to browse your local collection,
play compatible audio/video, view picture previews, and save playlists, albums
and playback positions. Your original files, collection records and generated
previews stay on the registered data drive.

## Add your files

1. Connect your OfflineWerk data drive and complete **Prepare application data**
   under **Data drive** if requested.
2. Copy your files into `offlinewerk/library/music/`, `pictures/` or `videos/`
   on that drive. The latter two names share the `offlinewerk/library/` parent.
   [Files](FILES.md) explains the other public collection folders.
3. Open **Media**, choose a folder and select **Index files**. Indexing records
   file metadata; it does not duplicate your recordings or download artwork.
4. If indexing remains active, choose **Continue indexing**. Each request handles
   a bounded batch, and progress survives closing the page or restarting the
   manager. **Cancel scan** preserves files and existing index entries.

An incomplete scan is not a complete library check. Very large directories,
unreadable files and unsupported links are not silently reported as verified.
Listings and scans are bounded to 50,000 entries per directory; use smaller
folders or the native file manager when this limit is reached. Hidden files,
symbolic links and hard-linked files are excluded from managed indexing.
After changing files outside OfflineWerk, index their folder again.

## Listen and watch

Choose **Open** on an item. Audio/video controls provide playback, seeking,
volume and speed. Playback positions are saved on the data drive approximately
every 15 seconds and when paused. Reopening the item resumes near that position.
Replacing the file resets the offered resume position instead of applying an
old timestamp to different content.

The browser reads media in bounded chunks and can request a chosen byte range;
it does not first load the complete video into memory. Codec support still
depends on the installed browser. If a file will not play, select **Open in VLC**.
VLC is a separate native application, with its profile and cache on the HDD.
The managed launcher disables network metadata lookup and accepts only your
selected local media file. Close VLC before safely removing the drive.

Subtitles may be UTF-8 SRT or WebVTT files beside the video, named for example
`film.srt` or `film.en.vtt` beside `film.mp4`. Index the folder, open the video
and choose the subtitle file. Text and timing are preserved; embedded markup,
styles and positioning are removed. A subtitle file is limited to 1 MiB.

## Picture and video previews

**Create preview** generates a small local thumbnail. Opening a picture also
creates its preview when needed. No online cover service is required.
Image previews accept JPEG, PNG, GIF and WebP up to 32 megapixels and 64 MiB input.
Video preview generation uses a time- and memory-bounded local decoder; unsupported
or damaged content can fail without changing the original file.

If a preview is unavailable, use **Open containing folder** to open or copy the
original with a native application. The preview limits are not deletion rules.

## Playlists and albums

Select items, enter a collection title, choose **Playlist** or **Album**, and
select **Save selected files**. Playlists accept audio/video; albums accept
pictures/video. Collections contain references to files, not another copy.
Each collection accepts up to 500 items, subject to the record-size limit.

Use **Edit selection** to change an existing collection. Its current selections
are listed separately, so a missing or renamed item can be removed from the
selection. **Remove collection** removes only that collection record. The original
files remain on the drive. If another view has already changed a collection,
reload it before saving to avoid losing the newer edit.

**Open collection** provides previous/next controls. A playlist advances to its
next item when playback ends. Renaming or moving a file changes its reference;
edit affected collections and select the new entry. Connecting the same drive
to another supported OfflineWerk host preserves references because its mount
directory is not part of the stored identity.

## Downloads and availability

**Download temporary copy (up to 32 MiB)** is for small browser downloads. Treat
that copy as temporary until you explicitly save it to the desired drive.
For large files, choose **Open containing folder** and copy them using the native
file manager. Playback itself is not restricted to 32 MiB.

If the data drive is missing, replaced, full or unavailable, OfflineWerk blocks
the affected operation. It does not create a replacement personal library on
the system disk. Running native readers may keep the drive busy; close them
before removal. An index records observed files, not a simultaneous snapshot of
the whole drive and not proof that every codec or output device works.

## Knowledge and maps

**Knowledge** shows configured archives and their installed versions. **Open local
Kiwix** deliberately opens the separate local reader; no remote site is embedded.
Source selection and archive updates remain available in the collection settings.

**Maps** shows the local world-archive state and provides the native CoMaps
navigation launcher, world-update controls and local raster-map viewer. See
[world maps](WORLD_MAPS.md) for coverage and update details.

This development version has source, filesystem, HTTP and decoder checks. Native
VLC/browser codec support, audio output and cold offline use still need acceptance
on the actual target laptop or Pi; they are not established by a successful index.
