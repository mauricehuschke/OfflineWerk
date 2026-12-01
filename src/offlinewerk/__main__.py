from .memory_policy import harden_process

harden_process()
from .cli import main

raise SystemExit(main())
