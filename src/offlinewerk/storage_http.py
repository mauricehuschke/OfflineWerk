"""Explicit storage actions; no disk is formatted during discovery or startup."""
from .errors import OfflineError
from .provisioning import StorageLifecycle
from .recovery import RecoveryManager


def fields(body, allowed, required=()):
    if (set(body) - set(allowed) or any(key not in body for key in required)
            or any(not isinstance(value, str) or len(value) > 4096 for value in body.values())):
        raise OfflineError("Unexpected or missing action fields.", "invalid_request")


def get(handler, path, query):
    manager = handler.server.manager
    if path == "/api/storage/devices":
        value = manager.provisioner().discover()
    elif path == "/api/vault/status":
        from .memory_policy import status
        memory = status()
        if not memory['qualified']:
            manager.lock_vault()
        value = {**manager.vault().status(), 'memory_policy': memory}
    else:
        return False
    handler._json(200, value)
    return True


def post(handler, path, body):
    manager = handler.server.manager
    background = False
    if path == "/api/storage/plan":
        fields(body, {"device"}, {"device"})
        value = manager.provisioner().plan(body["device"])
    elif path == "/api/storage/cancel":
        fields(body, {"plan_id"}, {"plan_id"})
        value = manager.provisioner().cancel(body["plan_id"])
    elif path == "/api/storage/prepare":
        fields(body, {"plan_id", "confirmation"}, {"plan_id", "confirmation"})
        value = manager.start_action("disk-prepare", lambda: manager.provisioner().execute(body["plan_id"], body["confirmation"]))
        background = True
    elif path == "/api/storage/import":
        fields(body, {"source", "import_id"}, {"source", "import_id"})
        store = manager.storage()
        value = manager.start_action("file-import", lambda: StorageLifecycle(store).import_tree(body["source"], body["import_id"]))
        background = True
    elif path == "/api/storage/eject":
        fields(body, set())
        store = manager.storage()
        def eject():
            manager.lock_vault()
            return StorageLifecycle(store).eject()
        value = manager.start_action("safe-eject", eject)
        background = True
    elif path.startswith("/api/recovery/"):
        action = path.rsplit("/", 1)[1]
        recovery = RecoveryManager(manager.storage())
        if action in ("backup", "verify", "restore"):
            fields(body, {"path"}, {"path"})
            value = manager.start_action("recovery-"+action, lambda: getattr(recovery, action)(body["path"]))
        elif action == "activate-empty":
            fields(body, {"restore_id", "confirmation"}, {"restore_id", "confirmation"})
            def activate():
                manager.lock_vault()
                return recovery.activate_empty_volume(body["restore_id"], body["confirmation"])
            value = manager.start_action("recovery-activate", activate)
        else:
            return False
        background = True
    elif path.startswith("/api/vault/"):
        action = path.rsplit("/", 1)[1]
        if action == "lock":
            fields(body, set())
            value = manager.lock_vault()
        elif action in ("create", "unlock"):
            fields(body, {"passphrase"}, {"passphrase"})
            value = getattr(manager.vault(), action)(body["passphrase"])
            manager.schedule_connection_check(on_login=action == "unlock")
        elif action == "change-passphrase":
            fields(body, {"old", "new"}, {"old", "new"})
            value = manager.vault().change_passphrase(body["old"], body["new"])
        else:
            return False
    else:
        return False
    handler._json(202 if background else 200, value)
    return True
