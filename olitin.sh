#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$SCRIPT_DIR/src${PYTHONPATH:+:$PYTHONPATH}"

if command -v python3 >/dev/null 2>&1; then
    exec python3 -m olitin "$@"
elif command -v python >/dev/null 2>&1; then
    exec python -m olitin "$@"
else
    echo "[Olitin] Error: python3 not found. Please install Python 3.10+." >&2
    exit 1
fi
