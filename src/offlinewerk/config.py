"""Only the host's mount binding lives on the SSD; portable settings stay on HDD."""
import json
import os
from pathlib import Path
import tempfile
import contextlib

from .errors import OfflineError
from .storage import Storage, fsync_directory


def default_config_path():
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "offlinewerk/host.json"


def load_config(path=None):
    path = Path(path or default_config_path())
    if not path.exists():
        return None
    try:
        if path.is_symlink() or path.stat().st_size > 8192:
            raise ValueError("unsafe config")
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema_version") != 1:
            raise ValueError("schema")
        if any(not isinstance(data.get(key), str) or not data[key] for key in ("mount_path", "filesystem_uuid", "volume_id")):
            raise ValueError("incomplete")
        if not Path(data["mount_path"]).is_absolute():
            raise ValueError("path")
        return data
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        raise OfflineError("Die lokale Laufwerkszuordnung ist beschädigt.", "invalid_config") from exc


def save_config(storage, path=None):
    path = Path(path or default_config_path())
    storage.validate()
    data = {"schema_version": 1, "mount_path": str(storage.mount_path),
            "filesystem_uuid": storage.filesystem_uuid, "volume_id": storage.volume_id}
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise OfflineError("Die Hostkonfiguration darf kein symbolischer Link sein.", "unsafe_path")
    with storage.lock():
        storage.atomic_json(storage.safe_path("recovery/host-binding.json"), data)
        fd, pending = tempfile.mkstemp(prefix=".host-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            storage.validate()
            os.replace(pending, path)
            fsync_directory(path.parent)
        finally:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(pending)
    return data


def get_storage(path=None):
    cfg = load_config(path)
    if cfg is None:
        raise OfflineError("Bitte zuerst eine externe Datenplatte einrichten.", "not_configured")
    storage = Storage(cfg["mount_path"], cfg["filesystem_uuid"], cfg["volume_id"])
    storage.validate()
    return storage
