"""Command line, desktop entry points and unprivileged reader supervision."""
from __future__ import annotations

import argparse
import contextlib
import http.client
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from . import __version__
from .config import get_storage
from .optional import load_module
from .errors import OfflineError
from .manager import Manager


def application_environment(storage, name):
    """Only managed launchers get HDD profiles; the operating system stays on SSD."""
    from .memory_policy import require_private_memory
    require_private_memory()
    storage.validate()
    env = dict(os.environ)
    paths = {"XDG_CONFIG_HOME": f"config/apps/{name}", "XDG_DATA_HOME": f"state/apps/{name}/data",
             "XDG_CACHE_HOME": f"state/apps/{name}/cache", "TMPDIR": f"state/apps/{name}/tmp"}
    for key, relative in paths.items():
        path = storage.safe_path(relative)
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        env[key] = str(path)
    return env


def stop_process(process):
    if process is not None:
        # All managed children use their own group, including D-Bus helper children.
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)


def run_managed(command, storage=None, env=None):
    process = subprocess.Popen(command, env=env, cwd=str(storage.root) if storage else None, start_new_session=True)
    try:
        while process.poll() is None:
            if storage:
                storage.validate()
            time.sleep(0.5)
        return process.returncode
    finally:
        stop_process(process)


def active_zim_paths(storage):
    paths = []
    for item in load_module('content').ContentManager(storage).inventory()["items"]:
        if item.get("kind") == "zim" and item.get("active_path"):
            path = storage.safe_path(item["active_path"])
            if path.is_file():
                paths.append(str(path))
    return sorted(paths)


def supervise_kiwix(config_path=None, port=8091):
    executable = shutil.which("kiwix-serve")
    if executable is None:
        raise OfflineError("kiwix-tools ist noch nicht installiert.", "tool_missing")
    stopped = False
    def request_stop(*_):
        nonlocal stopped
        stopped = True
    old_handlers = {s: signal.signal(s, request_stop) for s in (signal.SIGTERM, signal.SIGINT)}
    child, signature, store = None, None, None
    try:
        while not stopped:
            try:
                # Reload the host binding: a user can choose another still-mounted disk.
                store = get_storage(config_path)
                store.validate()
                paths = active_zim_paths(store)
                current = (store.volume_id, str(store.root), tuple(paths))
                if signature != current or child is not None and child.poll() is not None:
                    stop_process(child)
                    child = None
                    signature = current
                    if paths:
                        env = application_environment(store, "kiwix")
                        child = subprocess.Popen([executable, "--address=127.0.0.1", f"--port={port}", *paths],
                                                 env=env, cwd=store.root, stdout=subprocess.DEVNULL,
                                                 stderr=subprocess.DEVNULL, start_new_session=True)
            except (OfflineError, OSError):
                stop_process(child)
                child, signature, store = None, None, None
            # Local reader availability never requires an Internet connection.
            for _ in range(10):
                if stopped:
                    break
                time.sleep(0.5)
    finally:
        stop_process(child)
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
    return 0


def _read_ui_token(port):
    from .server import token_path
    try:
        token = token_path().read_text().strip()
        if not 20 <= len(token) <= 128:
            return None
        request = urllib.request.Request(f"http://127.0.0.1:{port}/api/status",
                                         headers={"X-Offlinewerk-Token": token})
        # Local requests must never inherit an HTTP proxy from the environment.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=1) as response:
            if response.status == 200:
                return token
    except (OSError, OfflineError, urllib.error.URLError):
        return None
    return None


def open_interface(config_path=None, port=8090, view='dashboard'):
    from .memory_policy import require_private_memory
    require_private_memory()
    if view not in {'dashboard', 'cloud'}:
        raise OfflineError('Unknown launch view.', 'invalid_request')
    firefox = shutil.which("firefox-esr") or shutil.which("firefox")
    if not firefox:
        raise OfflineError("Firefox ESR fehlt. Bitte das Debian-Paket installieren.", "tool_missing")
    token = _read_ui_token(port)
    if token is None:
        if port == 8090 and config_path is None and shutil.which("systemctl"):
            subprocess.run(["systemctl", "--user", "start", "offlinewerk-manager.service"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
        for _ in range(15):
            token = _read_ui_token(port)
            if token:
                break
            time.sleep(0.2)
    if token is None:
        raise OfflineError("Der lokale Manager läuft noch nicht. Zuerst 'offlinewerk serve' starten.", "manager_unavailable")
    # The dashboard profile is a volatile cache. Keeping its cwd/profile on the
    # data drive would prevent that drive from being safely unmounted in the UI.
    from .vault import _runtime_root
    with tempfile.TemporaryDirectory(prefix="offlinewerk-browser-", dir=_runtime_root()) as temporary:
        profile = Path(temporary)
        downloads = profile / "downloads"
        downloads.mkdir(mode=0o700)
        env = dict(os.environ)
        for name, child in (("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"),
                            ("XDG_CACHE_HOME", "cache"), ("TMPDIR", "tmp")):
            path = profile / child
            path.mkdir(mode=0o700)
            env[name] = str(path)
        preferences = {
            "browser.download.folderList": 2, "browser.download.dir": str(downloads),
            "browser.download.useDownloadDir": True, "browser.shell.checkDefaultBrowser": False,
            "browser.startup.page": 0, "browser.sessionstore.resume_from_crash": False,
            "browser.cache.disk.enable": False, "datareporting.healthreport.uploadEnabled": False,
            "toolkit.telemetry.enabled": False, "browser.aboutwelcome.enabled": False,
            "signon.rememberSignons": False, "browser.formfill.enable": False,
        }
        (profile / "user.js").write_text("\n".join(f"user_pref({json.dumps(k)}, {json.dumps(v)});" for k, v in preferences.items()) + "\n")
        command = [firefox, "--no-remote", "--profile", str(profile), f"http://127.0.0.1:{port}/#token={token}" + ("&app=cloud" if view == "cloud" else "")]
        # The authenticated API enforces the HDD boundary for each operation.
        # The shell remains usable when that drive is absent or safely ejected.
        return run_managed(command, storage=None, env=env)


def launch_app(storage, app, extra):
    from .memory_policy import require_private_memory
    require_private_memory()
    if app == "navigation":
        if extra:
            raise OfflineError("Der verwaltete Navigationsstarter akzeptiert keine zusätzlichen Optionen.", "invalid_request")
        return load_module('navigation').launch(storage)
    programs = {"office": "libreoffice", "maps": "qmapshack", "files": "thunar"}
    executable = shutil.which(programs[app])
    if not executable:
        raise OfflineError(f"{programs[app]} ist nicht installiert.", "tool_missing")
    env = application_environment(storage, app)
    command = [executable]
    if app == "files":
        dbus = shutil.which("dbus-run-session")
        if not dbus:
            raise OfflineError("dbus-run-session fehlt für einen getrennten Dateimanager.", "tool_missing")
        command = [dbus, "--", executable]
    if app == "office":
        profile = storage.safe_path("config/apps/office/profile")
        profile.mkdir(mode=0o700, parents=True, exist_ok=True)
        command.append("-env:UserInstallation=" + profile.as_uri())
    if app == "files" and not extra:
        command.append(str(storage.safe_path("work")))
    command.extend(extra)
    return run_managed(command, storage, env)


def reconcile_connections(port=8090):
    token = _read_ui_token(port)
    if token is None:
        raise OfflineError('The logged-in OfflineWerk manager is unavailable.', 'manager_unavailable')
    # http.client uses no proxy or redirect handler; the token stays on loopback.
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
    try:
        connection.request('POST', '/api/cloud-reconcile', body='{"on_login":false}',
                           headers={'X-Offlinewerk-Token':token, 'Content-Type':'application/json'})
        response = connection.getresponse()
        payload = response.read(65537)
        if len(payload)>65536:
            raise OfflineError('Unexpected scheduler response.', 'invalid_response')
        result = json.loads(payload)
        if response.status not in (200, 202):
            raise OfflineError(result.get('error', 'Connection reconciliation failed.'), result.get('code','cloud_failed'))
        return result
    finally:
        connection.close()


def parser():
    root = argparse.ArgumentParser(prog="offlinewerk", description="OfflineWerk – lokale Debian-Offlinesammlung")
    root.add_argument("--version", action="version", version=__version__)
    root.add_argument("--config", type=Path, help="Abweichende lokale Hostzuordnung")
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("serve", "open"):
        command = commands.add_parser(name)
        command.add_argument("--port", type=int, default=8090)
        if name == "open":
            command.add_argument("--view", choices=("dashboard", "cloud"), default="dashboard")
    reader = commands.add_parser("kiwix")
    reader.add_argument("--port", type=int, default=8091)
    connection_check = commands.add_parser('reconcile-connections', help='Check durable jobs through the logged-in manager')
    connection_check.add_argument('--port', type=int, default=8090)
    for name in ("storage-ready", "status", "doctor", "rclone-config", "memory-policy"):
        commands.add_parser(name)
    for name in ("update", "cloud-sync"):
        command = commands.add_parser(name)
        command.add_argument("ids", nargs="*")
    attach = commands.add_parser("attach", help="Vorhandene eingehängte ext4-USB-Platte zuordnen; formatiert nichts")
    attach.add_argument("mount_path")
    attach.add_argument("filesystem_uuid")
    rollback = commands.add_parser("rollback")
    rollback.add_argument("id")
    importer = commands.add_parser("import-map", help="Raster-MBTiles von der Datenplatte geprüft übernehmen")
    importer.add_argument("path", type=Path)
    importer.add_argument("--id", required=True)
    importer.add_argument("--title", required=True)
    importer.add_argument("--sha256", required=True)
    app = commands.add_parser("app", help="Anwendung mit Profil und Cache auf HDD starten")
    app.add_argument("app", choices=("office", "maps", "files", "navigation"))
    app.add_argument("arguments", nargs=argparse.REMAINDER)
    world = commands.add_parser("world", help="Vollständiges CoMaps-Weltarchiv verwalten")
    world.add_argument("action", choices=("plan", "update", "status", "rollback", "refresh"))
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if os.getuid() == 0:
            raise OfflineError("OfflineWerk als normaler Desktopbenutzer starten, nicht mit sudo.", "root_forbidden")
        from .memory_policy import harden_process
        harden_process()
        if args.command == "serve":
            from .server import serve
            serve(args.config, args.port)
            return 0
        if args.command == "open":
            return open_interface(args.config, args.port, args.view)
        if args.command == "rclone-config":
            return open_interface(args.config, view='cloud')
        if args.command == "memory-policy":
            from .memory_policy import status
            result = status()
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0 if result['qualified'] else 1
        if args.command == "kiwix":
            return supervise_kiwix(args.config, args.port)
        manager = Manager(args.config)
        if args.command == 'reconcile-connections':
            result = reconcile_connections(args.port)
        elif args.command == "status":
            result = manager.status()
        elif args.command == "doctor":
            result = manager.health()
        elif args.command == "attach":
            result = manager.setup({"mount_path": args.mount_path, "filesystem_uuid": args.filesystem_uuid})
        elif args.command == "world" and args.action == "status":
            result = load_module('worldmaps').WorldMapManager(manager.storage()).status()
        elif args.command in ("update", "cloud-sync", "world"):
            kind = "world-" + args.action if args.command == "world" else "content" if args.command == "update" else "cloud"
            manager._run_job(manager.storage(), kind, getattr(args, "ids", None) or None)
            job = manager.status()["job"]
            result = job["result"] or {"ok": False, "error": job["error"]}
            if job["error"]:
                result = {**result, "ok": False, "error": job["error"]}
        else:
            storage = manager.storage()
            if args.command == "storage-ready":
                return 0
            if args.command == "app":
                return launch_app(storage, args.app, args.arguments)
            if args.command == "import-map":
                result = load_module('content').ContentManager(storage).import_local(args.path, args.id, args.title, args.sha256, kind="map")
            elif args.command == "rollback":
                result = load_module('content').ContentManager(storage).rollback(args.id)
            else:
                raise OfflineError("Unbekannter Befehl.", "invalid_request")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if args.command == "doctor":
            return 0 if result.get("software_ready") else 1
        return 0 if result.get("ok", True) else 1
    except (OfflineError, OSError, subprocess.SubprocessError) as exc:
        if args.command != "storage-ready":
            print(f"OfflineWerk: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
