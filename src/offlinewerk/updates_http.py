"""Authenticated update actions share the manager's bounded job status channel."""
import hashlib

from .components import ComponentUpdater, canonical
from .storage_http import fields


def get(handler, path, query):
    if path != '/api/components/status':
        return False
    handler._json(200, ComponentUpdater(handler.server.manager.storage()).status())
    return True


def post(handler, path, body):
    if not path.startswith('/api/components/'):
        return False
    action = path.rsplit('/', 1)[1]
    if action not in ('inspect', 'apply', 'fetch', 'recover', 'cancel'):
        return False
    manager = handler.server.manager
    updater = ComponentUpdater(manager.storage())
    if action in ('inspect', 'apply'):
        fields(body, {'bundle'}, {'bundle'})
        method = updater.inspect_bundle if action == 'inspect' else updater.apply_bundle
        callback = lambda: method(body['bundle'])
    elif action == 'fetch':
        fields(body, {'url'}, {'url'})
        def callback():
            envelope = updater.download_catalog(body['url'])
            digest = hashlib.sha256(canonical(envelope['signed'])).hexdigest()
            return updater.download_component(envelope, updater.storage.safe_path('staging/components/download-'+digest))
    elif action == 'cancel':
        fields(body, {'transaction'}, {'transaction'})
        callback = lambda: updater.cancel_pending(body['transaction'])
    else:
        fields(body, set())
        callback = updater.recover
    handler._json(202, manager.start_action('component-'+action, callback))
    return True
