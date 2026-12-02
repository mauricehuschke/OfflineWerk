"""Local orchestration; this process never runs as root."""
from __future__ import annotations

import copy
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

from . import __version__
from .config import get_storage, load_config, save_config
from .components import protected_update_jobs
from .errors import OfflineError
from .storage import list_volumes, register_volume
from .optional import load_module

TOOLS = (("kiwix", "Kiwix Server", "kiwix-serve"), ("zimcheck", "ZIM-Prüfung", "zimcheck"),
         ("rclone", "Cloud-Dateien", "rclone"), ("restic", "Versionierte Sicherung", "restic"),
         ("qmapshack", "QMapShack", "qmapshack"), ("libreoffice", "LibreOffice", "libreoffice"))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def last_job(store):
    path = store.safe_path("state/last-job.json")
    try:
        with path.open(encoding='utf-8') as handle:
            raw = handle.read(8 * 1024**2 + 1)
        if len(raw) > 8 * 1024**2:
            raise ValueError('record too large')
        value = json.loads(raw)
    except FileNotFoundError:
        value = {}
    except (OSError, ValueError) as exc:
        raise OfflineError('The previous job record is unreadable.', 'state_corrupt') from exc
    if not isinstance(value, dict):
        raise OfflineError("Die letzte Aufgabenmeldung ist beschädigt.", "state_corrupt")
    return value


class Manager:
    def __init__(self, config_path=None, *, storage_factory=None, registrar=None, volumes=None):
        self.config_path = config_path
        self.storage_factory = storage_factory or (lambda: get_storage(config_path))
        self.registrar = registrar or register_volume
        self.volume_probe = volumes or list_volumes
        self._guard = threading.Lock()
        self._job = {"running": False, "kind": None, "started_at": None, "result": None, "error": None}
        self._navigation_process = None
        self._provisioner = None
        self._vault = None
        self._vault_guard = threading.RLock()
        self._cloud_guard = threading.Lock()
        self._cloud_login_pending = True
        self._cloud_status = {'waiting': 'not_checked'}
        self._updates_status = {'waiting': 'not_checked'}
        self._updates_stop = threading.Event()
        self._maintenance = False
        self._requests = threading.Condition()
        self._active_requests = 0
        self._external_updates = {'blocked': False, 'running': False, 'recovery': [], 'jobs': []}
        self._check_external_updates()

    def _check_external_updates(self):
        """A new login must not race a root worker left by the old session."""
        self._external_updates = protected_update_jobs()
        own_readonly_check = (self._job['running'] and self._job['kind'] == 'native-check'
                             and all(job['kind'] == 'native' and job['action'] == 'check'
                                     for job in self._external_updates['jobs']))
        if self._external_updates['blocked'] and not own_readonly_check and not self._maintenance:
            self.lock_vault()
            # Do not import optional application code while APT replaces it.
            self._maintenance_status = {'version': __version__, 'configured': False,
                'storage': {'available': False}, 'last_update': None, 'tools': [],
                'cloud_scheduler': {'waiting': 'maintenance'}, 'update_scheduler': {'waiting': 'maintenance'}}
            self._maintenance = True
        return self._external_updates

    @contextlib.contextmanager
    def request_scope(self):
        """Drain requests already using Python code before package replacement."""
        if not self._maintenance:
            self._check_external_updates()
        with self._requests:
            tracked = not self._maintenance
            if tracked:
                self._active_requests += 1
        try:
            yield
        finally:
            if tracked:
                with self._requests:
                    self._active_requests -= 1
                    self._requests.notify_all()

    def update_channel(self):
        from .components import ComponentUpdater
        from .update_channel import UpdateChannel
        return UpdateChannel(ComponentUpdater(self.storage()))

    def start_update_scheduler(self):
        """One logged-in process checks persisted due times; no root timer."""
        def watch():
            while not self._updates_stop.is_set():
                try:
                    self._updates_status = self.reconcile_updates()
                except (OfflineError, OSError) as exc:
                    self._updates_status = {'ok': False, 'waiting': getattr(exc, 'code', 'io_error')}
                self._updates_stop.wait(60)
        threading.Thread(target=watch, daemon=True, name='offlinewerk-update-scheduler').start()

    def reconcile_updates(self):
        with self._guard:
            if self._job['running'] or self._maintenance:
                return {'ok': True, 'waiting': 'busy'}
        channel = self.update_channel()
        status = channel.status()
        if status['policy']['mode'] == 'manual':
            return {'ok': True, 'waiting': 'manual'}
        if status['state'].get('next_check_at', 0) > time.time():
            return {'ok': True, 'waiting': 'not_due', 'next_check_at': status['state']['next_check_at']}
        return self.start_action('component-scheduled', channel.reconcile)

    def begin_code_update(self):
        # APT may replace files currently imported by this process. Keep all
        # other application APIs stopped until a fresh process is running.
        self.lock_vault()
        self._maintenance_status = self.status()
        with self._requests:
            self._maintenance = True
            deadline = time.monotonic() + 35
            while self._active_requests:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._maintenance = False
                    raise OfflineError('Close active streams and retry the software update.', 'busy')
                self._requests.wait(min(remaining, 1))

    def component_request_allowed(self, path, *, mutate=False):
        if not self._maintenance:
            return
        external = self._check_external_updates()
        if mutate and external['running']:
            raise OfflineError('Wait for the protected system software operation to finish.', 'busy')
        if path == '/api/native-updates/check' and 'native' in external['recovery']:
            return
        if mutate and path not in {'/api/components/restart', '/api/components/recover', '/api/components/cancel'}:
            raise OfflineError('Finish recovery and restart the interface before changing settings.', 'restart_required')
        if path not in {'/api/status', '/api/components/status', '/api/components/policy',
                        '/api/components/restart', '/api/components/recover', '/api/components/cancel',
                        '/api/native-updates/status'}:
            raise OfflineError('Software activation requires restarting the OfflineWerk interface.', 'restart_required')

    def restart_interface(self):
        if self._check_external_updates()['blocked']:
            raise OfflineError('A protected software operation is running or needs recovery before restarting.', 'busy')
        with self._guard:
            if self._job['running']:
                raise OfflineError('Wait for the current operation before restarting.', 'busy')
        self.lock_vault()
        # The timer runs outside this service's cgroup and survives stopping
        # it. Arguments are fixed; no browser field becomes a command.
        command = ['/usr/bin/systemd-run', '--user', '--collect', '--quiet', '--on-active=2s',
                   '/usr/bin/systemctl', '--user', 'restart', 'offlinewerk-manager.service']
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            raise OfflineError('The desktop service could not be restarted.', 'restart_failed') from exc
        if result.returncode:
            raise OfflineError('The desktop service could not be restarted. Reopen OfflineWerk from its desktop launcher.', 'restart_failed')
        return {'ok': True, 'restarting': True}

    def schedule_connection_check(self, on_login=False):
        def check():
            try:
                self._cloud_status = self.reconcile_connections(on_login)
            except (OfflineError, OSError) as exc:
                self._cloud_status = {'ok': False, 'waiting': getattr(exc, 'code', 'io_error')}
        threading.Thread(target=check, daemon=True, name='offlinewerk-connection-check').start()

    def reconcile_connections(self, on_login=False):
        """Schedule from the logged-in manager that owns the unlocked vault.

        No public-internet probe is used: a LAN NAS can be reachable offline.
        Missing setup is a visible waiting state, not an automatic migration.
        """
        connector = load_module('connectors', required=False)
        if connector is None:
            return {'ok': True, 'waiting': 'component_missing'}
        ConnectorManager = connector.ConnectorManager
        if type(on_login) is not bool:
            raise OfflineError('on_login must be boolean.', 'invalid_request')
        with self._cloud_guard:
            self._cloud_login_pending = self._cloud_login_pending or on_login
            with self._guard:
                if self._job['running'] or self._maintenance:
                    return {'ok': True, 'deferred': 'busy'}
            try:
                service = ConnectorManager(self.storage(), self.vault())
                result = service.reconcile(on_login=self._cloud_login_pending)
                self._cloud_login_pending = False
                pending = any(job['state'] in ('queued','offline','interrupted','blocked-disk') for job in service.jobs.list(limit=1000))
                if result['vault_unlocked'] and (result['queued'] or pending):
                    try:
                        result['worker'] = self.start_action('cloud-reconcile', lambda: service.run_pending(10))
                    except OfflineError as exc:
                        if exc.code != 'busy':
                            raise
                        result['deferred'] = 'busy'
                self._cloud_status = result
                return result
            except OfflineError as exc:
                if exc.code in ('volume_missing','wrong_volume','volume_unavailable','volume_identity','not_configured','layout_required','migration_required'):
                    return {'ok': True, 'waiting': exc.code}
                raise

    def provisioner(self):
        from .provisioning import DiskProvisioner
        with self._guard:
            if self._provisioner is None:
                self._provisioner = DiskProvisioner()
            return self._provisioner

    def vault(self):
        from .vault import CredentialVault
        with self._vault_guard:
            try:
                store = self.storage()
            except (OfflineError, OSError):
                self.lock_vault()
                raise
            old = self._vault.storage if self._vault else None
            if old is None or (old.root, old.filesystem_uuid, old.volume_id) != (store.root, store.filesystem_uuid, store.volume_id):
                self.lock_vault()
                self._vault = CredentialVault(store)
            return self._vault

    def lock_vault(self):
        with self._vault_guard:
            if self._vault is not None:
                self._vault.lock()
            self._vault = None
        return {"ok": True, "unlocked": False}

    def start_action(self, kind, callback):
        """Run a fixed server-selected operation without blocking the dashboard.

        Destructive plans remain RAM-only and are never retried at startup.
        The callback is package code, never a request-supplied command.
        """
        external = self._check_external_updates()
        if external['running']:
            raise OfflineError('A system software operation is still running or cannot be observed safely.', 'busy')
        if self._maintenance and kind not in {'component-recover', 'component-cancel', 'native-check'}:
            raise OfflineError('Finish recovery and restart the interface before starting another operation.', 'restart_required')
        with self._guard:
            if self._job["running"]:
                raise OfflineError("Eine Aufgabe läuft bereits.", "busy")
            self._job = {"running": True, "kind": kind, "started_at": now(), "result": None, "error": None}
        def run():
            result, error, code = None, None, None
            try:
                result = callback()
            except (OfflineError, OSError, ValueError) as exc:
                error = str(exc)
                code = getattr(exc, "code", "io_error")
            except Exception:
                error, code = "Die Aufgabe ist unerwartet fehlgeschlagen.", "operation_failed"
            with self._guard:
                self._job.update(running=False, result=result, error=error, error_code=code, finished_at=now())
        threading.Thread(target=run, daemon=True, name="offlinewerk-"+kind).start()
        return {"accepted": True, "kind": kind}

    def storage(self):
        store = self.storage_factory()
        store.validate()
        return store

    def status(self):
        external = self._check_external_updates()
        if self._maintenance:
            value = copy.deepcopy(self._maintenance_status)
            with self._guard:
                value['job'] = copy.deepcopy(self._job)
            if external['running']:
                value['job'].update(running=True, kind='system-update')
            value['protected_updates'] = external
            value['restart_allowed'] = not external['blocked'] and not value['job']['running']
            value['restart_required'] = True
            return value
        from .memory_policy import status as memory_status
        memory = memory_status()
        if not memory['qualified']:
            self.lock_vault()
        try:
            config = load_config(self.config_path)
            cfg_error = None
        except OfflineError as exc:
            config, cfg_error = None, str(exc)
        storage_info = {"available": False, "mount_path": (config or {}).get("mount_path"),
                        "filesystem_uuid": (config or {}).get("filesystem_uuid"), "error": cfg_error}
        last_update = None
        try:
            store = self.storage()
            storage_info.update(store.validate())
            storage_info.update(available=True, error=None)
            previous = last_job(store)
            last_update = previous.get("finished_at") if previous.get("success") else previous.get("last_success")
            storage_info["data_path"] = str(store.root)
        except (OfflineError, OSError) as exc:
            storage_info["error"] = str(exc)
            self.lock_vault()
        with self._guard:
            job = copy.deepcopy(self._job)
        navigation_module = load_module('navigation', required=False)
        navigation = navigation_module.runtime_status() if navigation_module else {
            'available': False, 'compatible': False, 'reason': 'OfflineWerk Maps is not installed.'}
        navigation["running"] = self._navigation_process is not None and self._navigation_process.poll() is None
        if self._navigation_process is not None and self._navigation_process.poll() not in (None, 0):
            navigation["launch_error"] = "Der letzte Navigationsstart ist fehlgeschlagen. Details stehen auf der HDD in state/navigation.log."
            navigation["reason"] += " " + navigation["launch_error"]
        return {"version": __version__, "configured": bool(config), "storage": storage_info,
                "job": job, "last_update": last_update, "cloud_scheduler": copy.deepcopy(self._cloud_status),
                'update_scheduler': copy.deepcopy(self._updates_status), 'restart_required': self._maintenance,
                "navigation": navigation, "memory_policy": memory,
                "tools": [{"id": key, "name": name, "available": bool(shutil.which(executable))}
                          for key, name, executable in TOOLS]}

    def setup(self, body):
        if not isinstance(body, dict) or set(body) - {"mount_path", "filesystem_uuid"}:
            raise OfflineError("Ungültige Einrichtungsdaten.", "invalid_request")
        mount, fs_uuid = body.get("mount_path"), body.get("filesystem_uuid")
        if not isinstance(mount, str) or not isinstance(fs_uuid, str) or len(mount) > 1024 or len(fs_uuid) > 128:
            raise OfflineError("Bitte eine vorhandene externe Festplatte auswählen.", "invalid_request")
        with self._guard:
            if self._job["running"]:
                raise OfflineError("Während einer Aufgabe kann die Datenplatte nicht gewechselt werden.", "busy")
            store = self.registrar(mount, fs_uuid)
            binding = save_config(store, self.config_path)
            self.lock_vault()
        return {"ok": True, **binding, "data_path": str(store.root)}

    def start_job(self, kind, ids=None):
        if ids is not None and (not isinstance(ids, list) or len(ids) > 100 or any(not isinstance(i, str) for i in ids)):
            raise OfflineError("Ungültige Quellenliste.", "invalid_request")
        store = self.storage()
        with self._guard:
            if self._job["running"]:
                raise OfflineError("Eine Aufgabe läuft bereits.", "busy")
            self._job = {"running": True, "kind": kind, "started_at": now(), "result": None, "error": None}
        threading.Thread(target=self._run_job, args=(store, kind, ids), daemon=True, name="offlinewerk-job").start()
        return {"accepted": True}

    def _run_job(self, store, kind, ids):
        result, error = None, None
        try:
            if kind == "content":
                result = load_module('content').ContentManager(store).update(ids)
            elif kind == "cloud":
                result = load_module('cloud').CloudManager(store).run(ids)
            elif kind in ("world-plan", "world-update", "world-rollback", "world-refresh"):
                world = load_module('worldmaps').WorldMapManager(store)
                if kind == "world-plan":
                    result = {"ok": True, **world.plan()}
                elif kind == "world-rollback":
                    result = world.rollback()
                elif kind == "world-refresh":
                    if world.status().get("active_path"):
                        world.plan()
                        result = world.update()
                    else:
                        result = {"ok": True, "status": "skipped", "summary": "Die Erstbefüllung des Weltarchivs wurde noch nicht gestartet."}
                else:
                    result = world.update()
            else:
                raise OfflineError("Unbekannte Aufgabe.", "invalid_request")
        except (OfflineError, OSError, ValueError) as exc:
            error = str(exc)
        except Exception:
            error = "Die Aufgabe ist unerwartet fehlgeschlagen; der letzte bestätigte Bestand bleibt maßgeblich."
        finished = now()
        success = error is None and isinstance(result, dict) and result.get("ok", False)
        try:
            with store.lock():
                previous = last_job(store)
                store.atomic_json(store.safe_path("state/last-job.json"), {
                    "kind": kind, "finished_at": finished, "success": success,
                    "last_success": finished if success else previous.get("last_success"),
                    "error": error, "result": result})
        except (OfflineError, OSError):
            if error is None:
                error = "Ergebnis konnte nicht auf der Datenplatte protokolliert werden. Bitte Platte prüfen."
        with self._guard:
            self._job.update(running=False, result=result, error=error, finished_at=finished)

    def rollback(self, source_id):
        with self._guard:
            if self._job["running"]:
                raise OfflineError("Eine Aufgabe läuft bereits.", "busy")
        return load_module('content').ContentManager(self.storage()).rollback(source_id)

    def open_navigation(self):
        store = self.storage()
        status = load_module('worldmaps').WorldMapManager(store).status()
        if not status.get("ready"):
            raise OfflineError("CoMaps und das vollständige kompatible Weltarchiv müssen zuerst eingerichtet sein.", "world_incomplete")
        with self._guard:
            if self._navigation_process is not None and self._navigation_process.poll() is None:
                raise OfflineError("Die Navigation läuft bereits.", "busy")
            command = [sys.executable, "-m", "offlinewerk"]
            if self.config_path:
                command.extend(["--config", str(self.config_path)])
            command.extend(["app", "navigation"])
            log = store.safe_path("state/navigation.log")
            store.validate()
            with log.open("ab") as output:
                self._navigation_process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output,
                                                            stderr=output, start_new_session=True)
        return {"accepted": True, "message": "CoMaps wird mit der geprüften Weltgeneration geöffnet."}

    def open_setup_tool(self, tool):
        """Launch only fixed, local desktop tools in the logged-in user session."""
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            raise OfflineError("Bitte OfflineWerk in der grafischen Sitzung öffnen.", "desktop_required")
        if tool == "disks":
            command = ["gnome-disks"]
            message = "Die Laufwerksverwaltung wird geöffnet. Wähle dort den gewünschten Datenträger."
        elif tool == "cloud":
            self.storage()  # No account secrets may fall back to the system disk.
            from .memory_policy import require_private_memory
            require_private_memory()
            command = [sys.executable, "-m", "offlinewerk"]
            if self.config_path:
                command.extend(["--config", str(self.config_path)])
            command.extend(["open", "--view", "cloud"])
            message = "Cloud2OfflineWerk wird im privaten Dashboard-Browser geöffnet."
        else:
            raise OfflineError("Unbekanntes Einrichtungsprogramm.", "invalid_request")
        executable = shutil.which(command[0])
        if not executable:
            raise OfflineError("Das Einrichtungsprogramm fehlt. Bitte die OfflineWerk-Installation prüfen.", "tool_missing")
        command[0] = executable
        subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return {"accepted": True, "message": message}

    def files(self, relative="work"):
        store = self.storage()
        path = self.public_path(relative)
        if not path.is_dir():
            raise OfflineError("Ordner nicht gefunden.", "not_found")
        entries = []
        count = 0
        for item in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold())):
            if item.is_symlink():
                continue
            count += 1
            if count > 1000:
                break
            entries.append({"name": item.name, "path": str(item.relative_to(store.root)),
                            "is_dir": item.is_dir(), "size_bytes": 0 if item.is_dir() else item.stat().st_size})
        return {"path": relative, "entries": entries, "truncated": count > 1000}

    def public_path(self, relative):
        store = self.storage()
        if not isinstance(relative, str) or not relative or Path(relative).parts[0] not in {"knowledge", "maps", "cloud", "work"}:
            raise OfflineError("Dieser Datenbereich wird nicht über den Browser freigegeben.", "forbidden")
        return store.safe_path(relative)

    def health(self):
        status = self.status()
        checks = [{"id": "storage", "name": "Externe Datenplatte", "ok": status["storage"]["available"],
                   "message": status["storage"].get("error") or "Identität und Einbindung geprüft."}]
        for tool in status["tools"]:
            checks.append({"id": tool["id"], "name": tool["name"], "ok": tool["available"],
                           "message": "Installiert" if tool["available"] else "Noch nicht installiert"})
        checks.append({"id": "navigation", "name": "CoMaps und Laufzeiten", "ok": status["navigation"]["compatible"],
                       "message": status["navigation"]["reason"]})
        if status["storage"]["available"]:
            store = self.storage()
            content = load_module('content', required=False)
            inv = content.ContentManager(store).inventory() if content else {'items': []}
            items = inv.get("items", [])
            for kind, label in (("zim", "Wissensarchiv"),):
                installed = [i for i in items if i.get("kind") == kind and i.get("active_path")]
                checks.append({"id": kind, "name": label, "ok": bool(installed),
                               "message": f"{len(installed)} aktive Archive" if installed else "Noch kein geprüftes Archiv installiert."})
            worldmaps = load_module('worldmaps', required=False)
            world = worldmaps.WorldMapManager(store).status() if worldmaps else {}
            checks.append({"id": "world", "name": "Vollständiges Weltkartenarchiv", "ok": world.get("ready", False),
                           "message": f"{world.get('count', 0)} von {world.get('file_count', 0)} Dateien aktiv; "
                                      f"{world.get('missing_count', 0)} fehlen. " + (world.get("compatibility_reason") or "")})
            checks.append({"id": "offline_acceptance", "name": "Abnahme ohne Netzwerk", "ok": False,
                           "message": "Kaltstart und reale Nutzung am Zielgerät müssen separat durchgeführt werden."})
        return {"ready": False, "software_ready": all(c["ok"] for c in checks if c["id"] != "offline_acceptance"), "checks": checks,
                "summary": "Technische Bestandsprüfung. Eine Hardware- und Offline-Abnahme wird nicht automatisch behauptet."}
