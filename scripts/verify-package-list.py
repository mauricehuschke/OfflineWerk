#!/usr/bin/python3
"""Check build package candidates against *the build host's* signed APT indexes.

Run inside the Debian 13 build VM after apt-get update. Does not install packages.
This is deliberately not a replacement for live-build's dependency resolution.
"""
import pathlib
import re
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parents[1]
source = root / 'live/config/package-lists/offlinewerk.list.chroot'
packages = [line.strip() for line in source.read_text().splitlines() if line.strip() and not line.lstrip().startswith('#')]
bad = []
for package in packages:
    if not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*', package):
        bad.append(f'{package}: ungültiger Paketname')
        continue
    result = subprocess.run(['apt-cache', 'policy', package], capture_output=True, text=True, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, check=False)
    candidate = re.search(r'^\s*Candidate:\s*(\S+)', result.stdout, re.M)
    if result.returncode or not candidate or candidate.group(1) == '(none)':
        bad.append(f'{package}: kein Kandidat in den vorhandenen APT-Indizes')
    else:
        print(f'{package}\t{candidate.group(1)}')
if bad:
    print('\n'.join(bad), file=sys.stderr)
    raise SystemExit(1)
