"""Authenticated read-only host observations, without changing installation state."""
from . import acceptance
from .errors import OfflineError


def get(handler, path, query):
    if path != '/api/acceptance/report':
        return False
    if query:
        raise OfflineError('The installed-system report accepts no parameters.', 'invalid_request')
    manager = handler.server.manager
    with manager._guard:
        if manager._job['running']:
            raise OfflineError('Finish the running operation before checking the installed system.', 'busy')
    report = acceptance.collect_report(manager.config_path, handler.server.server_address[1])
    handler._json(200, report)
    return True
