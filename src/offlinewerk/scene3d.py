"""Packaged schematic scenes and bounded, HDD-owned panorama previews.

These handlers are called after the local server's host, origin and token
checks. /stream/3d/ may use the server's read-only media cookie. Scene programs
are shipped code, never executable code or URLs supplied by a guide pack.
"""
from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path
import stat
import tempfile

from .errors import OfflineError
from .field_art import ILLUSTRATIONS
from .storage import fsync_directory, identifier

THREE_VERSION = "0.180.0"
SCENE_VERSION = "1.0.0"
MAX_SOURCE_BYTES = 64 * 1024 * 1024
MAX_SOURCE_PIXELS = 32_000_000
MAX_PANORAMA_BYTES = 2 * 1024 * 1024
PANORAMA_SIZE = (2048, 1024)
BUDGETS = {
    "active_viewers": 1, "draw_calls": 64, "triangles": 30000,
    "canvas_pixels": 921600, "canvas_dimension": 1280, "pixel_ratio": 1,
    "texture_pixels": 2097152, "texture_count": 1, "max_fps": 30,
    "shadows": False, "antialias": False, "continuous_animation": False,
}
STATIC_FILES = {
    "/field-model.js": "field-model.js",
    **{f"/field/{key}.glb": f"field/{key}.glb" for key in ILLUSTRATIONS},
    "/scene3d-view.js": "scene3d-view.js", "/scene3d-models.js": "scene3d-models.js",
    "/scene3d.css": "scene3d.css",
    **{f"/vendor/three/{THREE_VERSION}/{name}": f"vendor/three/{THREE_VERSION}/{name}"
       for name in ("three.module.min.js", "three.core.min.js", "LICENSE", "PROVENANCE.json")},
}


def _step(identity, en_title, de_title, en_text, de_text):
    return {"id": identity, "title": {"en": en_title, "de": de_title},
            "text": {"en": en_text, "de": de_text}}


_SCENES = {
    "body-orientation": {
        "title": {"en": "Body orientation", "de": "Orientierung am Körper"},
        "summary": {"en": "Explore a deliberately simplified body outline and its named regions.",
                    "de": "Erkunde einen bewusst vereinfachten Körperumriss und seine benannten Bereiche."},
        "notice": {"en": "Unreviewed schematic for naming body regions. No diagnosis, treatment or CPR instructions are available here.",
                   "de": "Ungeprüftes Schema zur Benennung von Körperbereichen. Anleitungen zur Diagnose, Behandlung oder Wiederbelebung sind hier nicht verfügbar."},
        "review": "unreviewed-schematic", "clinical_instruction": False,
        "steps": [
            _step("overview", "Front view", "Vorderansicht", "The figure faces you. Its proportions are symbolic; use the region names rather than measurements.", "Die Figur schaut dich an. Ihre Proportionen sind symbolisch; orientiere dich an den Bereichsnamen statt an Maßen."),
            _step("head", "Head", "Kopf", "The round upper shape marks the head. It is not a map of the skull, brain or airways.", "Die runde obere Form kennzeichnet den Kopf. Sie ist keine Darstellung von Schädel, Gehirn oder Atemwegen."),
            _step("trunk", "Trunk", "Rumpf", "The central shape marks the trunk. Internal anatomy is intentionally absent.", "Die mittlere Form kennzeichnet den Rumpf. Innere Anatomie ist bewusst nicht dargestellt."),
            _step("arms", "Arms", "Arme", "The two side shapes mark the upper limbs. No joint manipulation or treatment is demonstrated.", "Die beiden seitlichen Formen kennzeichnen die oberen Gliedmaßen. Gelenkbewegungen oder Behandlungen werden nicht vorgeführt."),
            _step("legs", "Legs", "Beine", "The two lower shapes mark the lower limbs. Their geometry is schematic.", "Die beiden unteren Formen kennzeichnen die unteren Gliedmaßen. Ihre Geometrie ist schematisch."),
            _step("back", "Back view", "Rückansicht", "Rotate to the back of the same figure. This is a change of view, not an instruction to move an injured person.", "Drehe die Ansicht zur Rückseite derselben Figur. Das ist ein Ansichtswechsel, keine Aufforderung, eine verletzte Person zu bewegen."),
        ],
    },
    "shelter-frame": {
        "title": {"en": "Shelter parts", "de": "Bestandteile eines Unterstands"},
        "summary": {"en": "Inspect a schematic A-frame, cover and ground footprint.",
                    "de": "Betrachte einen schematischen A-Rahmen, die Abdeckung und die Grundfläche."},
        "notice": {"en": "An orientation diagram, not a construction plan. It specifies no safe loads, dimensions, anchoring, weather resistance or suitable site. Follow a separately reviewed guide for a real shelter.",
                   "de": "Eine Übersicht, kein Bauplan. Sie legt keine sicheren Lasten, Maße, Verankerungen, Wetterfestigkeit oder geeigneten Standorte fest. Nutze für einen echten Unterstand eine gesondert geprüfte Anleitung."},
        "review": "unreviewed-schematic", "clinical_instruction": False,
        "steps": [
            _step("overview", "Overview", "Übersicht", "The diagram separates a frame, two cover panels and a ground footprint. These parts are shown without material specifications.", "Das Schema unterscheidet einen Rahmen, zwei Abdeckungsflächen und eine Grundfläche. Materialvorgaben fehlen bewusst."),
            _step("frame", "Frame", "Rahmen", "The highlighted poles form two end triangles and a ridge. Their joints are schematic, not fastening instructions.", "Die markierten Stangen bilden zwei Stirndreiecke und einen First. Die Verbindungen sind schematisch und keine Befestigungsanleitung."),
            _step("cover", "Cover", "Abdeckung", "Two panels indicate the position of a cover. No waterproofness, ventilation or fire protection is implied.", "Zwei Flächen zeigen die Lage einer Abdeckung. Daraus folgen keine Aussagen zu Wasserdichtheit, Belüftung oder Brandschutz."),
            _step("ground", "Ground footprint", "Grundfläche", "The lower rectangle shows the footprint. Its color is a visual aid, not a recommendation for ground conditions.", "Das untere Rechteck zeigt die Grundfläche. Seine Farbe dient der Orientierung und empfiehlt keine Bodenbeschaffenheit."),
        ],
    },
    "knot-overhand": {
        "title": {"en": "Overhand knot study", "de": "Überhandknoten betrachten"},
        "summary": {"en": "Turn an open, schematic cord path to inspect its loop, crossing and ends.",
                    "de": "Drehe einen offenen, schematischen Schnurverlauf und betrachte Schlaufe, Kreuzung und Enden."},
        "notice": {"en": "Visual practice with an unloaded cord only. This is not a tying, testing or load-bearing instruction. Do not use this schematic for climbing, rescue, restraints or securing people or loads.",
                   "de": "Nur zur Betrachtung mit unbelasteter Schnur. Dies ist keine Anleitung zum Knüpfen, Prüfen oder Belasten. Verwende dieses Schema nicht zum Klettern, Retten, Fesseln oder Sichern von Personen oder Lasten."},
        "review": "unreviewed-schematic", "clinical_instruction": False,
        "steps": [
            _step("overview", "Whole cord", "Ganze Schnur", "The open curve illustrates the shape of an overhand knot without tension. It is not a simulation of rope behavior.", "Die offene Kurve veranschaulicht die Form eines unbelasteten Überhandknotens. Sie simuliert kein Seilverhalten."),
            _step("loop", "Loop", "Schlaufe", "Inspect the central loop from several directions. The displayed gap is enlarged for visibility.", "Betrachte die mittlere Schlaufe aus mehreren Richtungen. Der sichtbare Abstand ist zur besseren Erkennbarkeit vergrößert."),
            _step("crossing", "Crossing", "Kreuzung", "Rotate the view to distinguish the front and back sections at the crossing. Color alone is not a tying sequence.", "Drehe die Ansicht, um vordere und hintere Abschnitte an der Kreuzung zu unterscheiden. Die Farben geben keine Knüpffolge vor."),
            _step("ends", "Ends", "Enden", "The two ends remain visible. Their shown lengths are arbitrary and do not specify a safe tail length.", "Beide Enden bleiben sichtbar. Ihre dargestellten Längen sind beliebig und geben keine sichere Endlänge vor."),
        ],
    },
    "panorama-grid": {
        "title": {"en": "360° panorama", "de": "360°-Panorama"},
        "summary": {"en": "Look around a local reference sphere or an approved 2:1 panorama from your media library.",
                    "de": "Sieh dich in einer lokalen Referenzkugel oder einem freigegebenen 2:1-Panorama deiner Medienbibliothek um."},
        "notice": {"en": "Directions refer to the image, not geographic north. The reference grid is original demonstration content. A photo is a reduced local copy; its original file is preserved.",
                   "de": "Richtungen beziehen sich auf das Bild, nicht auf geografisch Nord. Das Referenzraster ist eigens erstellter Demonstrationsinhalt. Ein Foto ist eine verkleinerte lokale Kopie; seine Originaldatei bleibt erhalten."},
        "review": "demonstration", "clinical_instruction": False,
        "steps": [_step(identity, en, de,
                        f"Look {direction} from the image's initial view. No location or compass reading is inferred.",
                        f"Blicke {de_direction} relativ zur Ausgangsansicht des Bildes. Standort und Kompassrichtung werden nicht abgeleitet.")
                  for identity, en, de, direction, de_direction in (
                      ("front", "Front", "Vorn", "forward", "nach vorn"),
                      ("right", "Right", "Rechts", "right", "nach rechts"),
                      ("back", "Back", "Hinten", "backward", "nach hinten"),
                      ("left", "Left", "Links", "left", "nach links"),
                      ("up", "Up", "Oben", "upward", "nach oben"),
                      ("down", "Down", "Unten", "downward", "nach unten"))],
    },
}
SCENE_IDS = (*_SCENES, *ILLUSTRATIONS)


def scene(identity, language="en"):
    if language not in ("en", "de"):
        raise OfflineError("Choose English or German.", "invalid_request")
    if not isinstance(identity, str) or identity not in SCENE_IDS:
        raise OfflineError("This scene is not part of the installed renderer.", "not_found")
    if identity in ILLUSTRATIONS:
        entry = ILLUSTRATIONS[identity]
        summary = entry['summary'][language]
        title = entry['title'][language]
        notice = ("Original study model. Dimensions and colours vary. No clinical or species-identification approval."
                  if language == "en" else "Eigenes Studienmodell. Maße und Farben variieren. Keine medizinische oder bestimmungskundliche Freigabe.")
        if entry.get('credit'):
            notice = entry['credit'] + " · " + ("Adult reference anatomy; clinical review pending." if language == "en" else "Erwachsene Referenzanatomie; klinische Prüfung ausstehend.")
        return {"id": identity, "title": title, "summary": summary, "notice": notice, "review": "unreviewed-study",
                "version": SCENE_VERSION, "language": language, "asset_kind": "blender", "clinical_instruction": False,
                "steps": [{"id": key, "title": en if language == "en" else de, "text": summary}
                          for key, en, de in (("overview", "Oblique view", "Schrägansicht"),
                                              ("side", "Side view", "Seitenansicht"), ("below", "Underside", "Unterseite"))] +
                          [{"id": part["id"], "title": part["title"][language], "text": part["title"][language] + ". " + summary,
                            "materials": part["materials"]} for part in entry.get("parts", [])]}
    value = copy.deepcopy(_SCENES[identity])
    for key in ("title", "summary", "notice"):
        value[key] = value[key][language]
    for step in value["steps"]:
        step["title"], step["text"] = step["title"][language], step["text"][language]
    return {"id": identity, "language": language, "version": SCENE_VERSION,
            "asset_kind": "procedural", "clinical_instruction": False, **value}


def catalog(language="en"):
    return {"scenes": [scene(identity, language) for identity in SCENE_IDS],
            "renderer_version": SCENE_VERSION, "three_version": THREE_VERSION,
            "requires_webgl": 2, "text_and_2d_available": True,
            "hardware_acceptance": False, "budgets": dict(BUDGETS)}


def panorama_path(storage, identity):
    from .library import MediaLibrary, open_public
    identifier(identity)
    row = MediaLibrary(storage).get(identity)
    if row["kind"] != "image" or Path(row["path"]).suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        raise OfflineError("Choose an indexed JPEG, PNG or WebP panorama.", "invalid_request")
    # A cached copy must not silently represent a replaced or missing original.
    with open_public(storage, row["path"], row):
        pass
    digest = hashlib.sha256(f'panorama-1:{identity}:{row["bytes"]}:{row["mtime_ns"]}'.encode()).hexdigest()
    return storage.safe_path(f"apps/media/cache/panoramas/{digest}.jpg"), row


def _panorama_info(handle):
    from PIL import Image
    info = os.fstat(handle.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= MAX_PANORAMA_BYTES:
        raise OfflineError("The local panorama copy is invalid.", "unsafe_path")
    with Image.open(handle, formats=("JPEG",)) as picture:
        width, height = picture.size
        if not 0 < width <= PANORAMA_SIZE[0] or not 0 < height <= PANORAMA_SIZE[1] or width != height * 2:
            raise OfflineError("The local panorama exceeds its image budget.", "image_limit")
    return info, width, height


def prepare_panorama(storage, identity):
    from PIL import Image, ImageOps
    from .library import open_public, verify_open_file
    with storage.lock():
        target, row = panorama_path(storage, identity)
        if target.exists():
            with os.fdopen(os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as cached:
                info, width, height = _panorama_info(cached)
                storage.validate()
            return {"id": identity, "url": f"/stream/3d/{identity}", "width": width, "height": height,
                    "bytes": info.st_size, "created": False}
        if row["bytes"] > MAX_SOURCE_BYTES:
            raise OfflineError("Panorama originals are limited to 64 MiB.", "image_limit")
        storage.ensure_space(MAX_PANORAMA_BYTES + 1024 * 1024)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor, pending = tempfile.mkstemp(prefix=".panorama-", suffix=".jpg", dir=target.parent)
        try:
            with os.fdopen(descriptor, "wb") as destination, open_public(storage, row["path"], row) as (source, original):
                try:
                    with Image.open(source, formats=("JPEG", "PNG", "WEBP")) as picture:
                        if picture.width * picture.height > MAX_SOURCE_PIXELS:
                            raise OfflineError("Panorama originals are limited to 32 million pixels.", "image_limit")
                        with ImageOps.exif_transpose(picture) as oriented:
                            if oriented.width != oriented.height * 2:
                                raise OfflineError("Choose a complete equirectangular image with an exact 2:1 aspect ratio.", "panorama_ratio")
                            height = min(oriented.height, PANORAMA_SIZE[1])
                            width = height * 2
                            with oriented.convert("RGB") as rgb:
                                with rgb.resize((width, height), Image.Resampling.LANCZOS) as reduced:
                                    reduced.save(destination, "JPEG", quality=82, optimize=False)
                except Image.DecompressionBombError as exc:
                    raise OfflineError("The panorama exceeds the decoder limit.", "image_limit") from exc
                verify_open_file(storage, source, original)
                destination.flush()
                if not 0 < destination.tell() <= MAX_PANORAMA_BYTES:
                    raise OfflineError("The panorama preview exceeds 2 MiB.", "image_limit")
                os.fsync(destination.fileno())
            storage.validate()
            target = storage.safe_path(str(target.relative_to(storage.root)))
            os.replace(pending, target)
            fsync_directory(target.parent)
            return {"id": identity, "url": f"/stream/3d/{identity}", "width": width, "height": height,
                    "bytes": target.stat().st_size, "created": True}
        finally:
            if Path(pending).exists():
                Path(pending).unlink()


def stream_panorama(handler, storage, identity):
    from .library import CHUNK_SIZE, verify_open_file
    path, _row = panorama_path(storage, identity)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
        info, _width, _height = _panorama_info(handle)
        handle.seek(0)
        verify_open_file(storage, handle, info)
        handler._headers(200, "image/jpeg", info.st_size)
        handler.end_headers()
        if handler.command == "HEAD":
            return
        remaining = info.st_size
        while remaining:
            verify_open_file(storage, handle, info)
            chunk = handle.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                raise OfflineError("The panorama copy changed while being read.", "file_changed")
            verify_open_file(storage, handle, info)
            handler.wfile.write(chunk)
            remaining -= len(chunk)


def handle_get(handler, path, query):
    if path.startswith("/stream/3d/"):
        if query:
            raise OfflineError("This panorama route takes no query parameters.", "invalid_request")
        stream_panorama(handler, handler.server.manager.storage(), path.removeprefix("/stream/3d/"))
        return True
    if path != "/api/3d/scenes" and not path.startswith("/api/3d/scenes/"):
        return False
    if set(query) - {"lang"} or len(query.get("lang", ["en"])) != 1:
        raise OfflineError("Invalid scene query.", "invalid_request")
    language = query.get("lang", ["en"])[0]
    value = catalog(language) if path == "/api/3d/scenes" else scene(path.removeprefix("/api/3d/scenes/"), language)
    handler._json(200, value)
    return True


def handle_post(handler, path, body):
    if path != "/api/3d/panorama":
        return False
    if not isinstance(body, dict) or set(body) != {"id"}:
        raise OfflineError("Choose one indexed panorama ID.", "invalid_request")
    handler._json(200, prepare_panorama(handler.server.manager.storage(), body["id"]))
    return True
