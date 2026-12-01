"""Authenticated platform endpoints; application code remains package-owned."""
from .errors import OfflineError
from .platform import AppPlatform, AppState


def optional_storage(manager):
    try:
        return manager.storage()
    except (OfflineError, OSError):
        return None


def language(query):
    value = query.get("lang", ["en"])[0]
    if value not in ("en", "de"):
        raise OfflineError("Supported languages: en, de.", "invalid_request")
    return value


def get(handler, path, query):
    manager = handler.server.manager
    if path == "/api/platform/status":
        value = AppPlatform(optional_storage(manager)).status()
    elif path == '/api/components/runtime':
        from .runtime_components import snapshot
        value = snapshot()
    elif path == '/api/frontend':
        from .runtime_components import frontend
        value = {'frontends': frontend()}
    elif path == "/api/apps":
        value = {"apps": AppPlatform(optional_storage(manager)).apps(language(query))}
    elif path == "/api/search":
        term = query.get("q", [""])[0]
        if not isinstance(term, str) or len(term) > 256:
            raise OfflineError("Search is limited to 256 characters.", "invalid_request")
        value = {"results": AppPlatform(manager.storage()).search(term, language(query))}
    elif path.startswith("/api/apps/") and path.endswith("/records"):
        pieces = path.strip("/").split("/")
        if len(pieces) != 4:
            return False
        value = {"records": AppState(manager.storage(), pieces[2]).list_records(query.get("kind", ["note"])[0])}
    else:
        return False
    handler._json(200, value)
    return True


def post(handler, path, body):
    manager = handler.server.manager
    if path == "/api/platform/migrate":
        if set(body) - {"restart"} or not isinstance(body.get("restart", False), bool):
            raise OfflineError("Only the optional boolean restart is accepted.", "invalid_request")
        value = AppPlatform(manager.storage()).migrate(restart=body.get("restart", False))
    elif path.startswith("/api/apps/"):
        pieces = path.strip("/").split("/")
        if len(pieces) not in (4, 5) or pieces[3] != "records":
            return False
        allowed = {"kind", "id", "data", "expected_revision"}
        if set(body) - allowed:
            raise OfflineError("Unexpected record fields.", "invalid_request")
        state = AppState(manager.storage(), pieces[2])
        if len(pieces) == 5 and pieces[4] == "delete":
            value = state.delete_record(body.get("kind", "note"), body.get("id"), expected_revision=body.get("expected_revision"))
        elif len(pieces) == 4:
            value = state.put_record(body.get("kind", "note"), body.get("id"), body.get("data"), expected_revision=body.get("expected_revision"))
        else:
            return False
    else:
        return False
    handler._json(200, value if value is not None else {"ok": True})
    return True
