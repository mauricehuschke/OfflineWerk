"""One-way cloud downloads. No remote writes and no destination deletion.

Each overwritten destination file is kept in a unique history directory. This is
file versioning, not a transactionally consistent snapshot of a remote service.
"""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import signal
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .catalog import identifier
from .content import read_json, now
from .errors import OfflineError

REMOTE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}:[^\x00-\x1f\x7f]*\Z")


def validate_profile(profile):
    if not isinstance(profile, dict):
        raise OfflineError("Ungültiges Cloud-Profil.", "invalid_profile")
    identifier(profile.get("id"))
    label = profile.get("label", "")
    if not isinstance(label, str) or not label.strip() or len(label) > 160:
        raise OfflineError("Ein Cloud-Profil benötigt einen kurzen Namen.", "invalid_profile")
    remote = profile.get("remote", "")
    if not isinstance(remote, str) or len(remote) > 2048 or not REMOTE_RE.fullmatch(remote):
        raise OfflineError("Quelle muss ein eingerichtetes rclone-Remote sein, z. B. drive:Dokumente.", "invalid_remote")
    if not isinstance(profile.get("enabled", False), bool):
        raise OfflineError("enabled muss wahr oder falsch sein.", "invalid_profile")
    return {"id": profile["id"], "label": label.strip(), "remote": remote,
            "enabled": profile.get("enabled", False)}


def _reject_symlinks(root: Path):
    if root.is_symlink():
        raise OfflineError("Cloud-Ziel darf kein symbolischer Link sein.", "unsafe_path")
    if not root.exists():
        return
    for folder, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            if (Path(folder) / name).is_symlink():
                raise OfflineError("Cloud-Ziel enthält symbolische Links; vor dem Abgleich prüfen.", "unsafe_path")


class CloudManager:
    def __init__(self, storage, *, runner=None, executable=None):
        self.storage = storage
        self.runner = runner or self._run_process
        self.executable = executable

    def _profiles(self):
        data = read_json(self.storage.safe_path("config/cloud.json"), {"schema_version": 1, "profiles": []})
        if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("profiles"), list):
            raise OfflineError("Cloud-Konfiguration ist beschädigt.", "state_corrupt")
        if len(data["profiles"]) > 100:
            raise OfflineError("Zu viele Cloud-Profile.", "invalid_profile")
        profiles = [validate_profile(item) for item in data["profiles"]]
        if len({item["id"] for item in profiles}) != len(profiles):
            raise OfflineError("Doppelte Cloud-Profilkennung.", "state_corrupt")
        return profiles

    def _state(self):
        state = read_json(self.storage.safe_path("state/cloud.json"), {"schema_version": 1, "profiles": {}})
        if not isinstance(state, dict) or state.get("schema_version") != 1 or not isinstance(state.get("profiles"), dict):
            raise OfflineError("Cloud-Zustandsdatei ist beschädigt.", "state_corrupt")
        return state

    def list_profiles(self):
        self.storage.validate()
        state = self._state()
        return [{**profile, "last_success": state["profiles"].get(profile["id"], {}).get("last_success"),
                 "last_error": state["profiles"].get(profile["id"], {}).get("last_error"),
                 "last_attempt": state["profiles"].get(profile["id"], {}).get("last_attempt")}
                for profile in self._profiles()]

    def save_profile(self, profile):
        with self.storage.lock():
            profiles = {item["id"]: item for item in self._profiles()}
            profile_id = identifier(profile.get("id")) if isinstance(profile, dict) else identifier(None)
            cleaned = validate_profile({**profiles.get(profile_id, {}), **profile})
            profiles[profile_id] = cleaned
            target = self.storage.safe_path("config/cloud.json")
            target.parent.mkdir(parents=True, exist_ok=True)
            self.storage.atomic_json(target, {"schema_version": 1, "profiles": list(profiles.values())})
            return cleaned

    def _run_process(self, argv, logfile):
        # RCLONE_* variables could silently override reviewed command behavior.
        environment = {key: value for key, value in os.environ.items() if not key.startswith("RCLONE_")}
        environment["TMPDIR"] = str(self.storage.safe_path("staging"))
        with logfile.open("ab") as log:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                       cwd=str(self.storage.root), env=environment, start_new_session=True)
            deadline = time.monotonic() + 8 * 3600
            try:
                while process.poll() is None:
                    self.storage.validate()
                    self.storage.ensure_space(0)
                    if time.monotonic() > deadline:
                        raise OfflineError("Cloud-Abgleich hat sein Zeitlimit erreicht.", "cloud_timeout")
                    time.sleep(0.5)
                self.storage.validate()
                return process.returncode
            except BaseException:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=10)
                raise

    def run(self, profile_ids=None):
        from .memory_policy import require_private_memory
        require_private_memory()
        with self.storage.lock():
            profiles = {item["id"]: item for item in self._profiles()}
            if profile_ids is not None and (not isinstance(profile_ids, list) or len(profile_ids) > 100):
                raise OfflineError("Ungültige Cloud-Profilliste.", "invalid_profile")
            selected = profile_ids if profile_ids is not None else [key for key, val in profiles.items() if val["enabled"]]
            for profile_id in selected:
                identifier(profile_id)
                if profile_id not in profiles:
                    raise OfflineError("Cloud-Profil nicht gefunden.", "profile_not_found")
            selected = [pid for pid in dict.fromkeys(selected) if profiles[pid]["enabled"]]
            if not selected:
                return {"ok": True, "results": [], "completed_at": now()}
            executable = self.executable or shutil.which("rclone")
            if not executable:
                raise OfflineError("rclone ist noch nicht installiert.", "tool_missing")
            configuration = self.storage.safe_path("config/rclone.conf")
            if not configuration.is_file():
                raise OfflineError("Zuerst rclone mit der Konfiguration auf der externen HDD einrichten.", "cloud_unconfigured")
            if configuration.stat().st_mode & 0o077:
                raise OfflineError("rclone.conf muss ausschließlich für den Besitzer lesbar sein (chmod 600).", "unsafe_permissions")
            self.storage.ensure_space(1024 * 1024)
            self.storage.safe_path("staging").mkdir(parents=True, exist_ok=True)
            cache_directory = self.storage.safe_path("state/rclone-cache")
            cache_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            state = self._state()
            results = []
            for profile_id in selected:
                profile = profiles[profile_id]
                run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
                destination = self.storage.safe_path(f"cloud/{profile_id}/current")
                history = self.storage.safe_path(f"cloud/{profile_id}/history/{run_id}")
                logfile = self.storage.safe_path(f"state/cloud-logs/{profile_id}-{run_id}.jsonl")
                _reject_symlinks(self.storage.safe_path(f"cloud/{profile_id}"))
                self.storage.validate()
                for directory in (destination, history, logfile.parent):
                    directory.mkdir(parents=True, exist_ok=True)
                    directory.chmod(0o700)
                logfile.touch(mode=0o600, exist_ok=False)
                argv = [str(executable), "copy", profile["remote"], str(destination),
                        "--config", str(configuration), "--backup-dir", str(history),
                        "--cache-dir", str(cache_directory),
                        "--log-level", "INFO", "--use-json-log", "--checkers", "4", "--transfers", "2",
                        "--contimeout", "15s", "--timeout", "1m", "--retries", "2", "--low-level-retries", "3",
                        "--stats", "30s"]
                record = state["profiles"].setdefault(profile_id, {})
                record["last_attempt"] = now()
                record["last_run_id"] = run_id
                record["last_error"] = "Abgleich läuft oder wurde unterbrochen; Stand noch nicht bestätigt."
                self.storage.atomic_json(self.storage.safe_path("state/cloud.json"), state)
                try:
                    returncode = self.runner(argv, logfile)
                    self.storage.validate()
                    if returncode != 0:
                        raise OfflineError(f"rclone-Abgleich nicht vollständig (Exitcode {returncode}); geschützte Vorgängerdateien bleiben erhalten.", "cloud_failed")
                    record["last_success"] = now()
                    record["last_error"] = None
                    results.append({"id": profile_id, "status": "updated", "history_path": str(history.relative_to(self.storage.root)),
                                    "current_path": str(destination.relative_to(self.storage.root))})
                except (OfflineError, OSError, subprocess.SubprocessError) as exc:
                    self.storage.validate()
                    record["last_error"] = str(exc)
                    results.append({"id": profile_id, "status": "failed", "error": str(exc),
                                    "code": getattr(exc, "code", "cloud_failed")})
                self.storage.atomic_json(self.storage.safe_path("state/cloud.json"), state)
            report = {"ok": not any(row["status"] == "failed" for row in results),
                      "results": results, "completed_at": now(),
                      "semantics": "Einwegkopie mit Dateiversionen; kein atomarer Cloud-Gesamtsnapshot."}
            self.storage.atomic_json(self.storage.safe_path("state/last-cloud-run.json"), report)
            return report
