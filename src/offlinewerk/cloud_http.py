"""Authenticated connector routes; long actions use the manager's fixed worker."""
from .connectors import ConnectorManager, provider_specs
from .errors import OfflineError
from .jobs import JobQueue


def _service(manager):
    return ConnectorManager(manager.storage(),manager.vault())


def get(handler,path,query):
    manager=handler.server.manager
    if path=='/api/connection-providers':
        value={'providers':provider_specs(query.get('lang',['en'])[0])}
    elif path=='/api/connections':
        service=_service(manager)
        value={'connections':service.connections(),'vault':manager.vault().status()}
    elif path=='/api/cloud-jobs':
        value={'jobs':JobQueue(manager.storage()).list()}
    elif path.startswith('/api/connections/') and path.endswith('/conflicts'):
        pieces=path.strip('/').split('/')
        if len(pieces)!=4: return False
        value={'conflicts':_service(manager).conflicts(pieces[2])}
    else: return False
    handler._json(200,value); return True


def post(handler,path,body):
    if not (path=='/api/connections' or path=='/api/cloud-reconcile' or path.startswith('/api/connections/') or path.startswith('/api/cloud-jobs/')):
        return False
    manager=handler.server.manager
    if path=='/api/cloud-reconcile':
        if set(body)-{'on_login'}: raise OfflineError('Unexpected reconciliation fields.','invalid_request')
        value=manager.reconcile_connections(body.get('on_login',False))
        handler._json(202 if 'worker' in value else 200,value)
        return True
    service=_service(manager)
    code=200
    if path=='/api/connections':
        value=service.save_connection(body)
    else:
        pieces=path.strip('/').split('/')
        if len(pieces)!=4: return False
        target,action=pieces[2],pieces[3]
        if pieces[1]=='cloud-jobs':
            if body: raise OfflineError('This action expects no parameters.','invalid_request')
            if action=='pause': value=service.jobs.pause(target)
            elif action=='resume':
                value=service.jobs.resume(target)
                value={**value,'worker':manager.start_action('cloud-resume',lambda:service.run_pending(10))}; code=202
            else: return False
        elif action=='import-config':
            if set(body)!={'config'}: raise OfflineError('Provide only the selected rclone configuration.','invalid_request')
            value=service.import_config(target,body['config'])
        elif action=='configure':
            if body: raise OfflineError('This action expects no parameters.','invalid_request')
            value=manager.start_action('cloud-setup',lambda:service.configure(target)); code=202
        elif action=='run':
            if body: raise OfflineError('This action expects no parameters.','invalid_request')
            value={'job':service.enqueue(target),'worker':manager.start_action('cloud-sync',lambda:service.run_pending(10))}; code=202
        elif action=='resolve-conflict':
            if set(body)!={'id','choice'}: raise OfflineError('Choose the exact conflict and resolution.','invalid_request')
            value=manager.start_action('cloud-conflict',lambda:service.resolve_conflict(target,body['id'],body['choice'])); code=202
        else: return False
    handler._json(code,value); return True
