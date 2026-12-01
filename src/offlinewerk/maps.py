"""Read raster MBTiles locally. No remote tiles, styles, fonts or geocoders."""
from __future__ import annotations

import json
import math
import sqlite3

from .content import ContentManager
from .errors import OfflineError
from .storage import identifier


def map_items(storage):
    return [{"id": i["id"], "title": i.get("title", i["id"])} for i in ContentManager(storage).inventory().get("items", [])
            if i.get("kind") == "map" and i.get("active_path")]


def connect_map(storage, source_id):
    identifier(source_id)
    storage.validate()
    item = next((i for i in ContentManager(storage).inventory().get("items", [])
                 if i.get("id") == source_id and i.get("kind") == "map" and i.get("active_path")), None)
    if item is None:
        raise OfflineError("Keine aktive Rasterkarte für diese Quelle vorhanden.", "not_found")
    path = storage.safe_path(item["active_path"])
    conn = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=2)
    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA trusted_schema=OFF")
    conn.enable_load_extension(False)
    return conn


def metadata(storage, source_id):
    conn = connect_map(storage, source_id)
    try:
        meta = dict(conn.execute("SELECT name,value FROM metadata LIMIT 1000"))
        levels = conn.execute("SELECT MIN(zoom_level), MAX(zoom_level) FROM tiles").fetchone()
        bounds = [float(x) for x in meta.get("bounds", "-180,-85,180,85").split(",")]
        if (len(bounds) != 4 or any(not math.isfinite(x) for x in bounds)
                or not -180 <= bounds[0] < bounds[2] <= 180 or not -90 <= bounds[1] < bounds[3] <= 90):
            raise ValueError("bounds")
        if levels[0] is None or levels[1] is None or not 0 <= levels[0] <= levels[1] <= 22:
            raise ValueError("zoom levels")
        return {"id": source_id, "title": str(meta.get("name", source_id))[:300],
                "attribution": str(meta.get("attribution", "Kartenlizenz und Herkunft: siehe Quellenbeschreibung."))[:2000],
                "bounds": bounds, "minzoom": int(levels[0] or 0), "maxzoom": int(levels[1] or 0)}
    finally:
        conn.close()


def tile(storage, source_id, z, x, y):
    if not 0 <= z <= 22 or not 0 <= x < (1 << z) or not 0 <= y < (1 << z):
        raise OfflineError("Ungültige Kartenkachel.", "invalid_tile")
    conn = connect_map(storage, source_id)
    try:
        row = conn.execute("SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=? LIMIT 1",
                           (z, x, (1 << z) - 1 - y)).fetchone()
        if not row:
            raise OfflineError("Für diesen Ausschnitt ist keine Kachel gespeichert.", "not_found")
        data = bytes(row[0])
        if len(data) > 16 * 1024 * 1024:
            raise OfflineError("Kartenkachel überschreitet das Größenlimit.", "invalid_tile")
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            mime = "image/png"
        elif data.startswith(b"\xff\xd8\xff"):
            mime = "image/jpeg"
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            mime = "image/webp"
        else:
            raise OfflineError("Diese Karte enthält keine unterstützten Rasterbilder.", "invalid_tile")
        return data, mime
    finally:
        conn.close()
