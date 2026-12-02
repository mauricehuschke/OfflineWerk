#!/bin/bash
# Read-only source checks plus a package build in a caller-selected directory.
set -euo pipefail
repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$repo_dir"
python3 scripts/check-docs.py --check
while IFS= read -r -d '' script; do
    case "$(head -n 1 -- "$script")" in
        '#!/bin/bash'*) bash -n "$script" ;;
        '#!/bin/sh'*) sh -n "$script" ;;
    esac
done < <(find scripts live/auto live/config/hooks packaging/bin packaging/debian -type f -print0)
PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}" python3 -m unittest discover -s tests -p 'test_build.py' -v
