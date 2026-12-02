#!/usr/bin/python3 -I
"""Observe an installed OfflineWerk host without changing its configuration."""
from offlinewerk.memory_policy import harden_process
from offlinewerk.acceptance import main

if __name__ == '__main__':
    harden_process()
    raise SystemExit(main())
