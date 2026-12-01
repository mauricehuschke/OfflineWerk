"""Load only fixed packaged optional engines, without breaking the core shell."""
from importlib import import_module
from .errors import OfflineError

MODULES = frozenset({'content','cloud','connectors','cloud_http','import_http',
                     'instructions','instruction_http','library','media_http',
                     'scene3d','maps','worldmaps','navigation'})


def load_module(name, *, required=True):
    if name not in MODULES:
        raise OfflineError('Unknown packaged component.', 'invalid_component')
    try:
        return import_module('.'+name, __package__)
    except ImportError as exc:
        if required:
            raise OfflineError('The required OfflineWerk component is not installed or its dependencies are incomplete.',
                               'component_missing') from exc
        return None
