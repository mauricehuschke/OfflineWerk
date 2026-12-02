#!/bin/bash
# Build the complete independently versioned Debian package set without root.
set -euo pipefail
repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec python3 "$repo_dir/scripts/build-components.py" --output "${1:-$repo_dir/dist}"
