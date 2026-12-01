#!/bin/sh
# One entry point for installable OfflineWerk images and their download folder.
set -eu
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$script_dir/build-distribution.py" "$@"
