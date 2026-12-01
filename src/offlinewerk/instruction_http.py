"""Local authenticated instruction routes; no remote pack or approval enrollment."""
from .errors import OfflineError
from .instructions import InstructionLibrary, emergency_information


def fields(body,allowed,required=()):
    if not isinstance(body,dict) or set(body)-set(allowed) or not set(required)<=set(body):
        raise OfflineError('Unexpected or missing instruction fields.','invalid_request')


def _one(query,key,default=None):
    values=query.get(key,[default])
    if not isinstance(values,list) or len(values)!=1:
        raise OfflineError('One value per instruction parameter is required.','invalid_request')
    return values[0]


def get(handler,path,query):
    if path not in ('/api/instructions/catalog','/api/instructions/lesson','/api/instructions/emergency','/api/instructions/history'):
        return False
    language=_one(query,'lang','en')
    if path.endswith('/emergency'):
        value=emergency_information(language)
    else:
        library=InstructionLibrary(handler.server.manager.storage())
        if path.endswith('/history'):
            value=library.history(_one(query,'app'))
        elif path.endswith('/catalog'):
            value=library.catalog(_one(query,'app'),language,_one(query,'q',''))
        else:
            value=library.lesson(_one(query,'component'),_one(query,'lesson'),language,_one(query,'mode','learning'))
    handler._json(200,value)
    return True


def post(handler,path,body):
    if path not in ('/api/instructions/install-bundled','/api/instructions/progress'):
        return False
    manager=handler.server.manager
    library=InstructionLibrary(manager.storage())
    if path.endswith('/install-bundled'):
        fields(body,set())
        handler._json(202,manager.start_action('instruction-install',library.install_bundled))
    else:
        fields(body,{'component','lesson','data','expected_revision','lang'},{'component','lesson','data','expected_revision'})
        handler._json(200,library.save_progress(body['component'],body['lesson'],body['data'],body['expected_revision'],language=body.get('lang','en')))
    return True
