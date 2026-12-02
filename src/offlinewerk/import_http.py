"""Authenticated Takeout import endpoints using the shared job coordinator."""
import threading

from .errors import OfflineError
from .photo_import import PhotoImporter

_LOCK=threading.Lock()


def _instance(manager,value):
    return PhotoImporter(manager.storage(),value or 'photos-default')


def get(handler,path,query):
    if path not in ('/api/imports/photos/status','/api/imports/photos/media'):return False
    instance=_instance(handler.server.manager,query.get('instance',['photos-default'])[0])
    try:
        value=instance.status() if path.endswith('/status') else {'media':instance.media(limit=int(query.get('limit',['100'])[0]),offset=int(query.get('offset',['0'])[0]))}
    except (ValueError,TypeError) as exc:raise OfflineError('Invalid photo media page.','invalid_request') from exc
    handler._json(200,value);return True


def post(handler,path,body):
    if path not in ('/api/imports/photos/plan','/api/imports/photos/run','/api/imports/photos/cancel'):return False
    if not isinstance(body,dict):raise OfflineError('Photo import request must be an object.','invalid_request')
    manager=handler.server.manager
    allowed={'instance_id'} if path.endswith('/cancel') else {'instance_id','archives','expected_parts'} if path.endswith('/plan') else {'instance_id','archives','export_id','expected_parts','mode','scope','complete_export','previous_export_id'}
    if set(body)-allowed:raise OfflineError('Unexpected photo import fields.','invalid_request')
    instance=_instance(manager,body.get('instance_id','photos-default'))
    if path.endswith('/cancel'):
        with _LOCK:
            active=getattr(manager,'_photo_import_active',None)
            if not active or active['instance_id']!=instance.instance_id:
                raise OfflineError('No matching photo import is active.','not_found')
            active['cancel'].set()
        handler._json(200,{'ok':True,'cancellation_requested':True});return True
    if path.endswith('/plan'):
        handler._json(200,instance.plan(body.get('archives'),body.get('expected_parts')));return True
    instance.plan(body.get('archives'),body.get('expected_parts'))
    event=threading.Event()
    arguments={name:body[name] for name in ('archives','export_id','expected_parts','mode','scope','complete_export','previous_export_id') if name in body}
    if 'export_id' not in arguments:raise OfflineError('An export ID is required.','invalid_request')
    def run():
        try:return instance.import_archives(**arguments,cancel=event)
        finally:
            with _LOCK:
                active=getattr(manager,'_photo_import_active',None)
                if isinstance(active,dict) and active.get('cancel') is event:manager._photo_import_active=None
    with _LOCK:
        if getattr(manager,'_photo_import_active',None):raise OfflineError('A photo import is already active.','busy')
        manager._photo_import_active={'instance_id':instance.instance_id,'cancel':event}
    try:value=manager.start_action('photos-import',run)
    except Exception:
        with _LOCK:manager._photo_import_active=None
        raise
    handler._json(202,value);return True
