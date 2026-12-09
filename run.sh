#!/usr/bin/env bash
# Linux launcher. Run from the repository root: ./run.sh
set -e
cd "$(dirname "$0")"
python3 -m pip install --user -r requirements.txt >/dev/null 2>&1 || true
exec python3 main.py "$@"
