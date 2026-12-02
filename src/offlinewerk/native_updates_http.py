"""Native maintenance UI endpoints; all changes still require polkit."""
from . import native_updates
from .storage_http import fields


def get(handler, path, query):
    if path != '/api/native-updates/status':
        return False
    handler._json(200, native_updates.status())
    return True


def post(handler, path, body):
    if path not in {'/api/native-updates/' + action for action in native_updates.ACTIONS}:
        return False
    action = path.rsplit('/', 1)[1]
    fields(body, {'plan_id'} if action != 'check' else set(), {'plan_id'} if action != 'check' else set())
    if action != 'check' and (not isinstance(body.get('plan_id'), str) or not native_updates.PLAN_ID.fullmatch(body['plan_id'])):
        native_updates.fail('Invalid native-maintenance plan identity.', 'invalid_request')
    manager = handler.server.manager
    def callback():
        if action != 'check':
            manager.begin_code_update()
        return native_updates.request(action, body.get('plan_id'))
    handler._json(202, manager.start_action('native-' + action, callback))
    return True
