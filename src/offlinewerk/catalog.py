"""Declarative source registry. Data is never executed as a plugin."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from .errors import OfflineError

ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")
SHA_RE = re.compile(r"[0-9a-f]{64}\Z")
MAX_SOURCE_BYTES = 1024 ** 4
DEFAULT_MAX_BYTES = 100 * 1024 ** 3

# Explicit trust boundary; administrators can review and extend it in a release.
# No arbitrary IPs, local networks, user-info URLs, ports or executable adapters.
TRUSTED_HOSTS = frozenset({
    "opds.library.kiwix.org", "library.kiwix.org", "download.kiwix.org",
    "lb.download.kiwix.org", "mirror.download.kiwix.org", "master.download.kiwix.org",
    "download.geofabrik.de", "download.bbbike.org", "garmin.bbbike.org",
    "download.freizeitkarte-osm.de", "www.freizeitkarte-osm.de",
    "download.openandromaps.org", "build.protomaps.com", "maps.protomaps.com",
    "www.debian.org", "deb.debian.org", "download.osgeo.org",
})

DEFAULT_SOURCES = [
    {"id": "wikipedia-de", "title": "Wikipedia Deutsch – vollständige Texte und Bilder",
     "kind": "zim", "provider": "kiwix", "name": "wikipedia_de_all",
     "flavour": "maxi", "language": "deu", "enabled": False,
     "max_bytes": 100 * 1024 ** 3,
     "description": "Vollarchiv. Aktualisierung benötigt Platz für alte und neue Ausgabe."},
    {"id": "wikipedia-de-text", "title": "Wikipedia Deutsch – vollständige Texte ohne Bilder",
     "kind": "zim", "provider": "kiwix", "name": "wikipedia_de_all",
     "flavour": "nopic", "language": "deu", "enabled": False,
     "max_bytes": 50 * 1024 ** 3,
     "description": "Alternative zur Bildausgabe; nicht beide Ausgaben erforderlich."},
    {"id": "wikipedia-de-computer", "title": "Wikipedia Deutsch – Computer und Informatik",
     "kind": "zim", "provider": "kiwix", "name": "wikipedia_de_computer",
     "flavour": "maxi", "language": "deu", "enabled": False,
     "max_bytes": 5 * 1024 ** 3,
     "description": "Kleinere technische Auswahl für die erste echte Offline-Abnahme."},
]


def identifier(value: object) -> str:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise OfflineError("Ungültige Kennung; nur Kleinbuchstaben, Ziffern, _ und -.", "invalid_id")
    return value


def trusted_url(value: object, extra_hosts=()) -> str:
    if not isinstance(value, str) or not value or len(value) > 4096:
        raise OfflineError("Ungültige Download-Adresse.", "invalid_url")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise OfflineError("Ungültige Download-Adresse.", "invalid_url") from exc
    if (parsed.scheme != "https" or not host or parsed.username or parsed.password
            or port not in (None, 443) or parsed.fragment or any(ord(c) < 33 for c in value)):
        raise OfflineError("Downloads benötigen eine HTTPS-Adresse ohne Zugangsdaten oder Sonderport.", "invalid_url")
    if host.lower() not in TRUSTED_HOSTS.union(extra_hosts):
        raise OfflineError(f"Download-Host {host} ist nicht im geprüften Quellenverzeichnis freigegeben.", "untrusted_host")
    return value


def validate_source(value: dict) -> dict:
    if not isinstance(value, dict):
        raise OfflineError("Eine Quelle muss ein Objekt sein.", "invalid_source")
    result = copy.deepcopy(value)
    identifier(result.get("id"))
    for key in ("title",):
        if not isinstance(result.get(key), str) or not result[key].strip() or len(result[key]) > 200:
            raise OfflineError("Eine Quelle benötigt einen kurzen Titel.", "invalid_source")
    if result.get("kind") not in ("zim", "map", "file"):
        raise OfflineError("Unbekannte Inhaltsart.", "invalid_source")
    if not isinstance(result.get("enabled", False), bool):
        raise OfflineError("enabled muss wahr oder falsch sein.", "invalid_source")
    result.setdefault("enabled", False)
    maximum = result.setdefault("max_bytes", DEFAULT_MAX_BYTES)
    if isinstance(maximum, bool) or not isinstance(maximum, int) or not 1 <= maximum <= MAX_SOURCE_BYTES:
        raise OfflineError("Unzulässiges Größenlimit (1 Byte bis 1 TiB).", "invalid_source")
    provider = result.setdefault("provider", "https")
    if provider == "kiwix":
        if result["kind"] != "zim":
            raise OfflineError("Kiwix-Quellen müssen ZIM-Inhalte sein.", "invalid_source")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", str(result.get("name", ""))):
            raise OfflineError("Ungültiger Kiwix-Buchname.", "invalid_source")
        if result.get("flavour") not in ("maxi", "nopic", "mini", ""):
            raise OfflineError("Ungültige Kiwix-Ausgabe.", "invalid_source")
        language = result.get("language", "")
        if language and not re.fullmatch(r"[a-z]{3}", language):
            raise OfflineError("Kiwix-Sprache muss ein dreistelliger Sprachcode sein.", "invalid_source")
        result["format"] = "zim"
    elif provider in ("https", "local"):
        if provider == "https":
            trusted_url(result.get("url"))
        elif result["enabled"]:
            raise OfflineError("Lokale Inhalte werden durch erneuten geprüften Import aktualisiert, nicht online.", "local_source")
        digest = result.get("sha256", "")
        if not isinstance(digest, str) or not SHA_RE.fullmatch(digest.lower()):
            raise OfflineError("Direkte Quellen und lokale Importe benötigen eine SHA-256-Prüfsumme.", "invalid_digest")
        result["sha256"] = digest.lower()
        suffix = Path(urlsplit(result.get("url", "")).path).suffix.lower()
        fmt = result.get("format") or ({".zim": "zim", ".mbtiles": "mbtiles"}.get(suffix, "file"))
        if fmt not in ("zim", "mbtiles", "file"):
            raise OfflineError("Unterstützte Formate: ZIM, Raster-MBTiles und normale Dateien.", "invalid_source")
        if result["kind"] == "zim" and fmt != "zim":
            raise OfflineError("Wissensarchive benötigen das ZIM-Format.", "invalid_source")
        if result["kind"] == "map" and fmt != "mbtiles":
            raise OfflineError("Der Kartenbetrachter benötigt Raster-MBTiles (PNG/JPEG/WebP).", "invalid_source")
        if provider == "local" and result["kind"] not in ("zim", "map"):
            raise OfflineError("Lokaler Import unterstützt ZIM und Raster-MBTiles.", "invalid_source")
        result["format"] = fmt
        version = result.get("version", "")
        if not isinstance(version, str) or len(version) > 120 or any(ord(c) < 32 for c in version):
            raise OfflineError("Ungültiger Versionshinweis.", "invalid_source")
        size = result.get("size_bytes")
        if size is not None and (isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= maximum):
            raise OfflineError("Unzulässige erwartete Dateigröße.", "invalid_source")
    else:
        raise OfflineError("Unbekannter Anbieter; ausführbare Plugins werden nicht geladen.", "invalid_source")
    allowed = {"id", "title", "kind", "provider", "name", "flavour", "language", "enabled",
               "max_bytes", "description", "url", "sha256", "format", "version", "size_bytes"}
    return {key: val for key, val in result.items() if key in allowed}


def default_sources(catalog_path=None) -> list[dict]:
    if catalog_path is None:
        return [validate_source(item) for item in copy.deepcopy(DEFAULT_SOURCES)]
    try:
        contents = Path(catalog_path).read_text(encoding="utf-8")
        if len(contents) > 1024 * 1024:
            raise ValueError("Katalog zu groß")
        data = json.loads(contents)
        items = data.get("sources") if isinstance(data, dict) else data
        if not isinstance(items, list) or len(items) > 500:
            raise ValueError("Ungültiger Katalog")
        output = [validate_source(item) for item in items]
        if len({item["id"] for item in output}) != len(output):
            raise ValueError("Doppelte Quellenkennung")
        return output
    except (OSError, ValueError, TypeError) as exc:
        raise OfflineError("Der lokale Quellenkatalog ist nicht lesbar oder ungültig.", "catalog_error") from exc
