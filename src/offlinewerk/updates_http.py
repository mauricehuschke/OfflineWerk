"""Authenticated update actions share the manager's bounded job status channel."""
import hashlib

from .components import ComponentUpdater, canonical
from .storage_http import fields
from .update_channel import UpdateChannel


def get(handler, path, query):
    if path not in ('/api/components/status', '/api/components/policy'):
        return False
    updater = ComponentUpdater(handler.server.manager.storage())
    value = updater.status() if path.endswith('/status') else UpdateChannel(updater).status()
    if path.endswith('/status'):
        value['restart_required'] = value['restart_required'] or handler.server.manager._maintenance
    handler._json(200, value)
    return True


def post(handler, path, body):
    if not path.startswith('/api/components/'):
        return False
    action = path.rsplit('/', 1)[1]
    if action not in ('inspect', 'apply', 'fetch', 'recover', 'cancel', 'policy', 'check', 'download', 'install-latest', 'reconcile', 'restart'):
        return False
    manager = handler.server.manager
    if action == 'restart':
        fields(body, set())
        handler._json(202, manager.restart_interface())
        return True
    updater = ComponentUpdater(manager.storage())
    channel = UpdateChannel(updater)
    if action == 'policy':
        with manager._guard:
            if manager._job['running']:
                from .errors import OfflineError
                raise OfflineError('Wait for the current operation before changing update settings.', 'busy')
            value = channel.configure(body)
        handler._json(200, value)
        return True
    if action in ('inspect', 'apply'):
        fields(body, {'bundle'}, {'bundle'})
        def callback():
            inspection = updater.inspect_bundle(body['bundle'])
            if action == 'inspect':
                return inspection
            if inspection['code_authorization_required'] or any(i['type'] != 'content' for i in inspection['revoked']):
                manager.begin_code_update()
            return updater.apply_bundle(body['bundle'])
    elif action == 'fetch':
        fields(body, {'url'}, {'url'})
        def callback():
            envelope = updater.download_catalog(body['url'])
            digest = hashlib.sha256(canonical(envelope['signed'])).hexdigest()
            return updater.download_component(envelope, updater.storage.safe_path('staging/components/download-'+digest))
    elif action == 'cancel':
        fields(body, {'transaction'}, {'transaction'})
        callback = lambda: updater.cancel_pending(body['transaction'])
    elif action == 'recover':
        fields(body, set())
        def callback():
            pending = updater.status()['pending']
            if pending and any(i['type'] != 'content' for i in pending.get('components', [])):
                manager.begin_code_update()
            return updater.recover()
    else:
        fields(body, set())
        callback = {'check': channel.check, 'download': channel.download,
                    'install-latest': lambda: channel.install(before_code=manager.begin_code_update),
                    'reconcile': channel.reconcile}[action]
    handler._json(202, manager.start_action('component-'+action, callback))
    return True
