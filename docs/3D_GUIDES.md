# Explore local 3D illustrations and panoramas

English | [Deutsch](3D_GUIDES.de.md)

Open **3D examples** in the OfflineWerk dashboard to inspect a schematic body,
shelter frame, cord path or panorama. Everything needed for these illustrations
is included with OfflineWerk. No model, font, decoder or graphics library is
downloaded while you view them.

The examples help you inspect shapes and named parts. They do not replace a
reviewed practical or medical guide. An installed guide can open the same viewer
for a supported illustration; the guide remains responsible for its sources,
license, review status and instructions.

The [offline fieldbook](FIELD_GUIDES.md) describes 32 additional Blender studies covering every practical guide, species profile and the seven clinical review drafts. Four studies use registered anatomical surfaces from an adult reference body. Rotate, inspect the underside and select labeled parts in those four models. The rendered picture remains available without WebGL.

## Choose an illustration

Use **Choose an illustration**, then select one of the inspection buttons below
the picture. The selected part is highlighted where applicable, the view changes,
and the corresponding explanation remains available as text.

| Illustration | What you can inspect | Its limits |
|---|---|---|
| Body orientation | Front and back, head, trunk, arms and legs | Deliberately simplified proportions. No organs, diagnosis, treatment or CPR instructions; no clinical review. |
| Shelter parts | A-frame, cover panels and ground footprint | No dimensions, load ratings, fastenings, site assessment, weather resistance or construction approval. |
| Overhand knot study | A schematic unloaded cord, loop, crossing and ends | A shape study, not a tying or safety check. Do not use it to secure people or loads, for climbing, rescue or restraints. |
| 360° panorama | A reference sphere or your supported local panorama photo | Directions refer to the picture; they are not compass bearings or evidence of your location. |

Only one 3D viewer runs at a time. Opening another illustration returns the
previous one to text and 2D. Its explanation stays available.

## Move around the picture

Drag the picture to turn it, or use **Turn left**, **Turn right**, **Look up** and
**Look down**. **Zoom in** and **Zoom out** change the viewing distance or panorama
field of view. **Reset view** returns to the first inspection view.

The viewer also works from the keyboard. First focus the picture with Tab or
click it.

| Key | Action |
|---|---|
| Arrow keys | Turn left/right or look up/down |
| `+` / `-` | Zoom in/out |
| Home | Reset to the first view |
| Escape | Return to text and 2D and focus **Enable 3D** |

Every inspection choice is also an ordinary keyboard-accessible button. The
picture never spins automatically. OfflineWerk draws a new frame when you change
the view or its size, rather than continuously drawing an unchanged picture.

## Open your own 360° photo

1. Put a complete equirectangular panorama in a public media folder on your
   registered drive, for example `offlinewerk/library/pictures/`.
2. Index that folder in **Media**, then open the picture and choose **Open panorama**.
3. Use the panorama direction buttons or drag the view. Choose **Use text and 2D**
   to see the complete flat picture.

An equirectangular panorama covers the full sphere and has an exact 2:1 width to
height ratio, for example 4096 × 2048 pixels. Ordinary wide photos and incomplete
panoramas are not automatically converted into a full sphere.

Supported originals are JPEG, PNG and WebP, up to 64 MiB and 32 million pixels.
OfflineWerk creates a JPEG copy no larger than 2048 × 1024 pixels and 2 MiB. Its
smaller size limits graphics memory and loading time. Fine detail will therefore
be lower than in a large original. The original file is preserved.

The derived copy is stored below
`offlinewerk/apps/media/cache/panoramas/` on the registered drive. No personal
panorama copy is written to the system disk. Its decoded image and graphics
texture are temporary memory resources, released when you leave the viewer.
Closing 3D while keeping the flat photo open releases the graphics texture and
keeps the bounded flat image available.

Only an indexed local image can be selected. The viewer does not accept a website
address, remote panorama service or arbitrary application file. If you replace
an original outside OfflineWerk, index it again before reopening its panorama.
Missing or changed files and an unavailable data drive stop the operation.
See [media](MEDIA.md) and [files](FILES.md) for indexing and supported folders.

## Use text and 2D on any supported browser

**Use text and 2D** closes the graphics view. The explanation and a labeled
schematic remain usable. For a personal panorama, the bounded flat picture is
shown instead. **Enable 3D** opens the graphics view again when the browser can
provide WebGL 2.

If WebGL 2 is unavailable or the device cannot meet the viewer's limits,
OfflineWerk shows text and 2D automatically. It does not silently switch to a
different downloaded renderer. The bundled schematics remain readable without
the data drive; your own photographs still require that drive.

A graphics driver can lose its rendering context, for example during a device
reset. OfflineWerk stops drawing and displays the text/2D view. If the browser
restores the context, the current inspection view returns. After repeated
failures, use text and 2D or deliberately try **Enable 3D** again. The viewer does
not restart the browser or change driver settings.

## Performance and availability

The default settings favor modest laptops and single-board computers: one active
viewer, no shadows or antialiasing, at most 30 requested frames per second during
interaction, and a pixel ratio of 1. The drawing surface is capped at 921,600
pixels and 1,280 pixels on either side. Each frame has a limit of 64 draw calls
and 30,000 triangles; a panorama uses at most one 2,097,152-pixel texture.

These are enforced software limits, not a guarantee of a particular frame rate
or battery life. The **Local rendering** panel shows the current draw counts.
A browser test with software graphics verified local drawing, keyboard controls,
English/German labels, mobile layout, actual context loss and recovery, resource
release, bounded panoramas and the no-WebGL alternative. It made no external
requests. Physical ThinkPad/Pi graphics, driver stability, energy consumption and
cold offline operation still require acceptance on the target device.

The viewer ships a fixed Three.js version, 0.180.0, under the MIT license. Its
license and file provenance are included with the installed runtime. Changes to
the viewer follow the OfflineWerk application update path; opening a scene does
not check the internet for a new graphics library. The schematics are original
OfflineWerk illustrations and carry no external clinical or engineering approval.

For further background, the upstream documentation describes
[WebGL 2 requirements](https://threejs.org/docs/pages/WebGLRenderer),
[rendering on demand](https://threejs.org/manual/pages/rendering-on-demand.html)
and [graphics resource cleanup](https://threejs.org/manual/pages/cleanup.html).
Those links are optional online references; the instructions on this page and
the supplied viewer are usable offline.
