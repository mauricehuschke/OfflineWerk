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
import re
import sqlite3
import stat
import tempfile
import time
from urllib.parse import unquote, urlsplit, parse_qs, quote

from .errors import OfflineError
from .manager import Manager
from .optional import load_module

STATIC = Path(__file__).parent / "static"
GUIDES = Path('/usr/share/offlinewerk/guide')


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


def session_token():
    """Keep the authenticated browser across a service restart in one boot.

    Only the same user's protected runtime files are reused. The boot binding
    prevents reusing a fallback /tmp token after reboot. No token is sent in a
    restart command, HTTP response or process argument.
    """
    path = token_path()
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    marker = path.with_name('ui-token-boot')
    def private_read(file):
        with os.fdopen(os.open(file, os.O_RDONLY | os.O_NOFOLLOW), 'r') as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise OfflineError('Unsafe local-session token permissions.', 'runtime_permissions')
            return handle.read(129).strip()
    try:
        token = private_read(path)
        same_boot = private_read(marker) == boot
    except FileNotFoundError:
        token, same_boot = '', False
    if not same_boot or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        token = secrets.token_urlsafe(32)
        write_token(token)
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w') as handle:
            handle.write(boot)
    return token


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

    def _headers(self, code, mime="application/json; charset=utf-8", length=None, *, policy=None):
        self._response_started = True
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", policy or "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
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
        with self.server.manager.request_scope():
            return self._dispatch_inner(post)

    def _dispatch_inner(self, post):
        self._response_started = False
        try:
            self.connection.settimeout(30)
            target = urlsplit(self.path)
            path = unquote(target.path)
            if self.server.manager._maintenance and path.startswith(('/api/', '/stream/', '/files/')):
                self._authorize(require_token=True, mutate=post)
                self.server.manager.component_request_allowed(path, mutate=post)
            static_paths = {"/": "dashboard.html", "/dashboard": "dashboard.html", "/classic": "index.html",
                            "/dashboard.js": "dashboard.js", "/dashboard.css": "dashboard.css", "/brand.svg": "brand.svg",
                            "/storage-view.js": "storage-view.js", "/updates-view.js": "updates-view.js", "/media-view.js": "media-view.js",
                            "/cloud-view.js": "cloud-view.js",
                            "/instructions-view.js": "instructions-view.js",
                            "/import-view.js": "import-view.js",
                            "/app.js": "app.js", "/style.css": "style.css",
                            "/map": "map.html", "/map.js": "map.js", "/map.css": "map.css", '/maintenance.js': 'maintenance.js',
                            '/native-updates-view.js': 'native-updates-view.js'}
            if self.server.manager._maintenance:
                static_paths['/'] = static_paths['/dashboard'] = 'maintenance.html'
            from .field_art import PICTURES
            static_paths.update(PICTURES)
            scene3d = None if self.server.manager._maintenance else load_module('scene3d', required=False)
            if scene3d is not None:
                static_paths.update(scene3d.STATIC_FILES)
            app_assets = {}
            if not self.server.manager._maintenance:
                from .platform import APP_IDS
                app_assets = {f'/apps/{app}.js': f'apps/{app}.js' for app in APP_IDS if app != 'dashboard'}
            static_paths.update(app_assets)
            guide = not post and re.fullmatch(r'/guide/[A-Za-z0-9][A-Za-z0-9_.-]{0,159}\.html', path) is not None
            media_lease = not post and path.startswith('/stream/') and self._media_cookie_valid()
            self._authorize(require_token=post or (path not in static_paths and not media_lease and not guide), mutate=post)
            if guide:
                file = GUIDES / path.removeprefix('/guide/')
                if file.is_symlink() or not file.is_file() or file.stat().st_size > 32 * 1024 * 1024:
                    raise OfflineError('This offline guide is not installed.', 'not_found')
                data = file.read_bytes()
                self._headers(200, 'text/html; charset=utf-8', len(data), policy="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
                self.end_headers()
                self.wfile.write(data)
                return
            if not post and path in static_paths:
                file = STATIC / static_paths[path]
                if path in app_assets and not file.exists():
                    from .runtime_components import source_wrapper
                    wrapper = source_wrapper(path)
                    if wrapper is not None:
                        data = wrapper.encode('utf-8')
                        self._headers(200, 'text/javascript; charset=utf-8', len(data))
                        self.end_headers()
                        self.wfile.write(data)
                        return
                if not file.is_file():
                    if static_paths[path] == 'dashboard.html':
                        data = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>OfflineWerk</title>'
                                '<h1>OfflineWerk</h1><p>The core is running. Install the offlinewerk-app-dashboard package to open the workspace.</p>'
                                '<p lang="de">Der Kern läuft. Installiere das Paket offlinewerk-app-dashboard, um den Arbeitsbereich zu öffnen.</p>'
                                '<p><a href="/guide/INSTALL.html">Offline help</a> · <a href="/guide/INSTALL.de.html">Offline-Hilfe</a></p></html>').encode('utf-8')
                        self._headers(200, 'text/html; charset=utf-8', len(data))
                        self.end_headers()
                        self.wfile.write(data)
                        return
                    raise OfflineError('This application asset is not installed.', 'not_found')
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
            code = 409 if exc.code in ("busy", "revision_conflict", "migration_source_changed", 'restart_required') else 403 if exc.code in ("unauthorized", "forbidden") else 404 if exc.code == "not_found" else 400
            self._json(code, {"error": str(exc), "code": exc.code})
        except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
            if self._response_started:
                self.close_connection = True
                return
            self._json(400, {"error": "Daten konnten nicht gelesen werden; bitte Laufwerk und Quelle prüfen.", "code": "io_error"})

    def _optional_route(self, post, path, value):
        # Fixed SSD modules only; never derive import names from request data.
        routes = (
            (('/api/connection-providers', '/api/connections', '/api/cloud-jobs', '/api/cloud-reconcile'), 'cloud_http', 'post' if post else 'get'),
            (('/api/instructions/',), 'instruction_http', 'post' if post else 'get'),
            (('/api/imports/photos/',), 'import_http', 'post' if post else 'get'),
            (('/api/3d/', '/stream/3d/'), 'scene3d', 'handle_post' if post else 'handle_get'),
            (('/api/library/', '/api/media', '/stream/'), 'media_http', 'handle_post' if post else 'handle_get'),
        )
        for prefixes, name, method in routes:
            if path.startswith(prefixes):
                return getattr(load_module(name), method)(self, path, value)
        return False

    def _get(self, path, query):
        manager = self.server.manager
        if path == '/api/status':
            return self._json(200, manager.status())
        if path.startswith('/api/components/'):
            from . import updates_http
            if updates_http.get(self, path, query):
                return
        if path.startswith('/api/native-updates/'):
            from . import native_updates_http
            if native_updates_http.get(self, path, query):
                return
        if path.startswith('/api/acceptance/'):
            from . import acceptance_http
            if acceptance_http.get(self, path, query):
                return
        from . import platform_http
        if platform_http.get(self, path, query):
            return
        from . import storage_http, updates_http
        if self._optional_route(False, path, query):
            return
        if updates_http.get(self, path, query):
            return
        if storage_http.get(self, path, query):
            return
        if path == "/api/status":
            return self._json(200, manager.status())
        if path == '/api/help/index':
            # Read-only HTML shipped on the system disk, never HDD uploads.
            pages = [{'file': file.name, 'url': '/guide/' + file.name}
                     for file in sorted(GUIDES.glob('*.html')) if not file.is_symlink() and file.is_file()
                     and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,159}\.html', file.name)]
            return self._json(200, {'available': bool(pages), 'pages': pages})
        if path == "/api/volumes":
            return self._json(200, {"volumes": manager.volume_probe()})
        if path == "/api/health":
            return self._json(200, manager.health())
        if path == "/api/world":
            return self._json(200, load_module('worldmaps').WorldMapManager(manager.storage()).status())
        if path == "/api/catalog":
            return self._json(200, {"sources": load_module('content').ContentManager(manager.storage()).catalog()})
        if path == "/api/inventory":
            return self._json(200, load_module('content').ContentManager(manager.storage()).inventory())
        if path == "/api/cloud":
            store = manager.storage()
            return self._json(200, {"profiles": load_module('cloud').CloudManager(store).list_profiles(),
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
            return self._json(200, {"maps": load_module('maps').map_items(manager.storage())})
        pieces = path.strip("/").split("/")
        if len(pieces) == 4 and pieces[:2] == ["api", "maps"] and pieces[3] == "meta":
            return self._json(200, load_module('maps').metadata(manager.storage(), pieces[2]))
        if len(pieces) == 7 and pieces[:2] == ["api", "maps"] and pieces[3] == "tiles":
            data, mime = load_module('maps').tile(manager.storage(), pieces[2], *map(int, pieces[4:]))
            self._headers(200, mime, len(data))
            self.end_headers()
            self.wfile.write(data)
            return
        raise OfflineError("Seite nicht gefunden.", "not_found")

    def _post(self, path, body):
        manager = self.server.manager
        if path.startswith('/api/components/'):
            from . import updates_http
            if updates_http.post(self, path, body):
                return
        if path.startswith('/api/native-updates/'):
            from . import native_updates_http
            if native_updates_http.post(self, path, body):
                return
        from . import platform_http
        if platform_http.post(self, path, body):
            return
        from . import storage_http, updates_http
        if path == "/api/media/session":
            return self._media_session(body)
        if self._optional_route(True, path, body):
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
            return self._json(200, load_module('content').ContentManager(manager.storage()).save_source(body))
        if path == "/api/update":
            return self._json(202, manager.start_job("content", body.get("ids")))
        if path == "/api/cloud/run":
            return self._json(202, manager.start_job("cloud", body.get("ids")))
        if path == "/api/rollback":
            return self._json(200, manager.rollback(body.get("id")))
        if path == "/api/cloud":
            return self._json(200, load_module('cloud').CloudManager(manager.storage()).save_profile(body))
        if path in ("/api/world/plan", "/api/world/update", "/api/world/rollback"):
            kind = "world-" + path.rsplit("/", 1)[1]
            return self._json(202, manager.start_job(kind))
        if path == "/api/navigation/open":
            return self._json(202, manager.open_navigation())
        raise OfflineError("Aktion nicht gefunden.", "not_found")


def serve(config_path=None, port=8090):
    if os.getuid() == 0:
        raise OfflineError("Der Manager darf nicht als root laufen.", "root_forbidden")
    from .memory_policy import harden_process
    harden_process()
    server = LocalServer(port, Manager(config_path), session_token())
    write_token(server.token)
    server.manager.schedule_connection_check(on_login=True)
    server.manager.start_update_scheduler()
    try:
        server.serve_forever()
    finally:
        server.manager._updates_stop.set()
        server.manager.lock_vault()
        server.server_close()
