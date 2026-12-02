"""Loopback-only UI, authenticated requests, same-origin mutations, no root access."""
from __future__ import annotations

import contextlib
import hmac
import hashlib
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import time
from urllib.parse import unquote, urlsplit, parse_qs, quote

from .content import ContentManager
from .cloud import CloudManager
from .errors import OfflineError
from .manager import Manager
from . import maps

STATIC = Path(__file__).parent / "static"


def token_path():
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    base = Path(runtime) if runtime else Path(tempfile.gettempdir()) / f"offlinewerk-{os.getuid()}"
    if not base.exists():
        base.mkdir(mode=0o700)
    if base.is_symlink() or base.stat().st_uid != os.getuid() or base.stat().st_mode & 0o077:
        raise OfflineError("Unsicheres Laufzeitverzeichnis für die lokale Oberfläche.", "runtime_permissions")
    directory = base / "offlinewerk"
    if directory.is_symlink():
        raise OfflineError("Unsicheres Laufzeitverzeichnis.", "runtime_permissions")
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.stat().st_uid != os.getuid() or directory.stat().st_mode & 0o077:
        raise OfflineError("Unsichere Laufzeitrechte.", "runtime_permissions")
    return directory / "ui-token"


def write_token(token):
    path = token_path()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(token)
    os.chmod(path, 0o600)


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port=8090, manager=None, token=None):
        self.manager = manager or Manager()
        self.token = token or secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    server_version = "OfflineWerk"
    sys_version = ""

    def log_message(self, *_):
        # Do not log personal filenames, request bodies or authentication tokens.
        pass

    def _headers(self, code, mime="application/json; charset=utf-8", length=None):
        self._response_started = True
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if length is not None:
            self.send_header("Content-Length", str(length))

    def _json(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self._headers(code, length=len(data))
        self.end_headers()
        self.wfile.write(data)

    def _authorize(self, require_token=True, mutate=False):
        port = self.server.server_address[1]
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host") not in allowed:
            raise OfflineError("Ungültiger lokaler Host.", "forbidden")
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {"http://" + host for host in allowed}:
            raise OfflineError("Zugriffe fremder Webseiten sind nicht erlaubt.", "forbidden")
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise OfflineError("Zugriffe fremder Webseiten sind nicht erlaubt.", "forbidden")
        if require_token and not hmac.compare_digest(self.headers.get("X-Offlinewerk-Token", ""), self.server.token):
            raise OfflineError("Bitte die Oberfläche über den OfflineWerk-Startmenüeintrag öffnen.", "unauthorized")
        if mutate and self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            raise OfflineError("JSON-Anfrage erforderlich.", "invalid_request")

    def do_GET(self):
        self._dispatch(False)

    def do_HEAD(self):
        if urlsplit(self.path).path.startswith('/stream/'):
            self._dispatch(False)
        else:
            self._headers(405, length=0)
            self.end_headers()

    def _media_cookie_valid(self):
        try:
            cookie = SimpleCookie(self.headers.get('Cookie', ''))
            value = cookie['offlinewerk-media'].value
            expiry, signature = value.split('.', 1)
            until = int(expiry)
            expected = hmac.new(self.server.token.encode(), ('media-v1:'+expiry).encode(), hashlib.sha256).hexdigest()
            return time.time() <= until <= time.time()+601 and hmac.compare_digest(signature, expected)
        except (CookieError, KeyError, ValueError):
            return False

    def _media_session(self, body):
        if body:
            raise OfflineError('No media session parameters are accepted.', 'invalid_request')
        # Check the data boundary before granting this read-only stream lease.
        self.server.manager.storage()
        expiry = str(int(time.time())+600)
        signature = hmac.new(self.server.token.encode(), ('media-v1:'+expiry).encode(), hashlib.sha256).hexdigest()
        data = b'{"ok":true,"expires_in_seconds":600}'
        self._headers(200, length=len(data))
        self.send_header('Set-Cookie', 'offlinewerk-media='+expiry+'.'+signature+'; Path=/stream/; Max-Age=600; HttpOnly; SameSite=Strict')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        self._dispatch(True)

    def _dispatch(self, post):
        self._response_started = False
        try:
            self.connection.settimeout(30)
            target = urlsplit(self.path)
            path = unquote(target.path)
            static_paths = {"/": "dashboard.html", "/dashboard": "dashboard.html", "/classic": "index.html",
                            "/dashboard.js": "dashboard.js", "/dashboard.css": "dashboard.css", "/brand.svg": "brand.svg",
                            "/storage-view.js": "storage-view.js", "/updates-view.js": "updates-view.js", "/media-view.js": "media-view.js",
                            "/cloud-view.js": "cloud-view.js",
                            "/instructions-view.js": "instructions-view.js",
                            "/import-view.js": "import-view.js",
                            "/app.js": "app.js", "/style.css": "style.css",
                            "/map": "map.html", "/map.js": "map.js", "/map.css": "map.css"}
            from . import scene3d
            static_paths.update(scene3d.STATIC_FILES)
            media_lease = not post and path.startswith('/stream/') and self._media_cookie_valid()
            self._authorize(require_token=post or (path not in static_paths and not media_lease), mutate=post)
            if not post and path in static_paths:
                file = STATIC / static_paths[path]
                data = file.read_bytes()
                self._headers(200, mimetypes.guess_type(file)[0] or "text/plain", len(data))
                self.end_headers()
                self.wfile.write(data)
                return
            if post:
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError as exc:
                    raise OfflineError("Ungültige Anfragegröße.", "invalid_request") from exc
                if not 0 < length <= 64 * 1024 or self.headers.get("Transfer-Encoding"):
                    raise OfflineError("Ungültige oder zu große Anfrage.", "invalid_request")
                try:
                    body = json.loads(self.rfile.read(length))
                except (ValueError, UnicodeDecodeError) as exc:
                    raise OfflineError("Ungültiges JSON.", "invalid_request") from exc
                if not isinstance(body, dict):
                    raise OfflineError("Ein JSON-Objekt wird erwartet.", "invalid_request")
                return self._post(path, body)
            return self._get(path, parse_qs(target.query))
        except OfflineError as exc:
            if self._response_started:
                self.close_connection = True
                return
            code = 409 if exc.code in ("busy", "revision_conflict", "migration_source_changed") else 403 if exc.code in ("unauthorized", "forbidden") else 404 if exc.code == "not_found" else 400
            self._json(code, {"error": str(exc), "code": exc.code})
        except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
            if self._response_started:
                self.close_connection = True
                return
            self._json(400, {"error": "Daten konnten nicht gelesen werden; bitte Laufwerk und Quelle prüfen.", "code": "io_error"})

    def _get(self, path, query):
        manager = self.server.manager
        from . import platform_http
        if platform_http.get(self, path, query):
            return
        from . import storage_http, updates_http, media_http, cloud_http
        if cloud_http.get(self, path, query):
            return
        from . import instruction_http
        if instruction_http.get(self, path, query):
            return
        from . import import_http
        if import_http.get(self, path, query):
            return
        from . import scene3d
        if scene3d.handle_get(self, path, query):
            return
        if media_http.handle_get(self, path, query):
            return
        if updates_http.get(self, path, query):
            return
        if storage_http.get(self, path, query):
            return
        if path == "/api/status":
            return self._json(200, manager.status())
        if path == "/api/volumes":
            return self._json(200, {"volumes": manager.volume_probe()})
        if path == "/api/health":
            return self._json(200, manager.health())
        if path == "/api/world":
            from .worldmaps import WorldMapManager
            return self._json(200, WorldMapManager(manager.storage()).status())
        if path == "/api/catalog":
            return self._json(200, {"sources": ContentManager(manager.storage()).catalog()})
        if path == "/api/inventory":
            return self._json(200, ContentManager(manager.storage()).inventory())
        if path == "/api/cloud":
            store = manager.storage()
            return self._json(200, {"profiles": CloudManager(store).list_profiles(),
                                    "config_present": store.safe_path("config/rclone.conf").is_file()})
        if path == "/api/files":
            return self._json(200, manager.files(query.get("path", ["work"])[0]))
        if path.startswith("/files/"):
            store = manager.storage()
            file = manager.public_path(path.removeprefix("/files/"))
            if not file.is_file():
                raise OfflineError("Datei nicht gefunden.", "not_found")
            with file.open("rb") as handle:
                self._headers(200, "application/octet-stream", os.fstat(handle.fileno()).st_size)
                self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(file.name))
                self.end_headers()
                while data := handle.read(1024 * 1024):
                    store.validate()
                    self.wfile.write(data)
            return
        if path == "/api/maps":
            return self._json(200, {"maps": maps.map_items(manager.storage())})
        pieces = path.strip("/").split("/")
        if len(pieces) == 4 and pieces[:2] == ["api", "maps"] and pieces[3] == "meta":
            return self._json(200, maps.metadata(manager.storage(), pieces[2]))
        if len(pieces) == 7 and pieces[:2] == ["api", "maps"] and pieces[3] == "tiles":
            data, mime = maps.tile(manager.storage(), pieces[2], *map(int, pieces[4:]))
            self._headers(200, mime, len(data))
            self.end_headers()
            self.wfile.write(data)
            return
        raise OfflineError("Seite nicht gefunden.", "not_found")

    def _post(self, path, body):
        manager = self.server.manager
        from . import platform_http
        if platform_http.post(self, path, body):
            return
        from . import storage_http, updates_http, media_http, cloud_http
        if cloud_http.post(self, path, body):
            return
        from . import instruction_http
        if instruction_http.post(self, path, body):
            return
        from . import import_http
        if import_http.post(self, path, body):
            return
        from . import scene3d
        if scene3d.handle_post(self, path, body):
            return
        if path == "/api/media/session":
            return self._media_session(body)
        if media_http.handle_post(self, path, body):
            return
        if updates_http.post(self, path, body):
            return
        if storage_http.post(self, path, body):
            return
        if path in ("/api/setup/open-disks", "/api/cloud/configure"):
            if body:
                raise OfflineError("Diese Aktion erwartet keine Parameter.", "invalid_request")
            return self._json(202, manager.open_setup_tool("disks" if path.endswith("open-disks") else "cloud"))
        if path == "/api/setup":
            return self._json(200, manager.setup(body))
        if path == "/api/sources":
            return self._json(200, ContentManager(manager.storage()).save_source(body))
        if path == "/api/update":
            return self._json(202, manager.start_job("content", body.get("ids")))
        if path == "/api/cloud/run":
            return self._json(202, manager.start_job("cloud", body.get("ids")))
        if path == "/api/rollback":
            return self._json(200, manager.rollback(body.get("id")))
        if path == "/api/cloud":
            return self._json(200, CloudManager(manager.storage()).save_profile(body))
        if path in ("/api/world/plan", "/api/world/update", "/api/world/rollback"):
            kind = "world-" + path.rsplit("/", 1)[1]
            return self._json(202, manager.start_job(kind))
        if path == "/api/navigation/open":
            return self._json(202, manager.open_navigation())
        raise OfflineError("Aktion nicht gefunden.", "not_found")


def serve(config_path=None, port=8090):
    if os.getuid() == 0:
        raise OfflineError("Der Manager darf nicht als root laufen.", "root_forbidden")
    server = LocalServer(port, Manager(config_path))
    write_token(server.token)
    server.manager.schedule_connection_check(on_login=True)
    try:
        server.serve_forever()
    finally:
        server.manager.lock_vault()
        server.server_close()
