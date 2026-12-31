#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"
rm -f "$PREFIX_DIR/bin/olitin"
rm -rf "$PREFIX_DIR/share/olitin"
echo "[OK] Olitin removed from Termux."
