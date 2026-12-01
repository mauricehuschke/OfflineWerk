#!/bin/sh
# Explicit maintenance command. Without --apply it only prints the pinned plan.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec /usr/bin/python3 "$script_dir/install-comaps.py" "$@"
