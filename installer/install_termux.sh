#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

VERSION="0.5.5"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"

echo "============================================"
echo "  Olitin v$VERSION Installer (Android Termux)"
echo "============================================"

if ! command -v python >/dev/null 2>&1 && ! command -v python3 >/dev/null 2>&1; then
    echo "[*] Python not found in Termux. Installing via pkg..."
    pkg update -y && pkg install -y python
fi

PY_BIN="$(command -v python3 || command -v python)"
"$PY_BIN" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || {
    echo "[Error] Olitin requires Python 3.10+. Run: pkg upgrade python"
    exit 1
}
echo "[OK] Python: $($PY_BIN --version)"

INSTALL_DIR="$PREFIX_DIR/share/olitin"
BIN_FILE="$PREFIX_DIR/bin/olitin"

echo "[*] Copying Olitin files to $INSTALL_DIR ..."
rm -rf "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR"
cp -r "$REPO_ROOT/src" "$INSTALL_DIR/"
[[ -d "$REPO_ROOT/assets" ]] && cp -r "$REPO_ROOT/assets" "$INSTALL_DIR/"
[[ -d "$REPO_ROOT/examples" ]] && cp -r "$REPO_ROOT/examples" "$INSTALL_DIR/"
[[ -d "$REPO_ROOT/docs" ]] && cp -r "$REPO_ROOT/docs" "$INSTALL_DIR/"

cat > "$BIN_FILE" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
export PYTHONPATH="$INSTALL_DIR/src\${PYTHONPATH:+:\$PYTHONPATH}"
exec "$PY_BIN" -m olitin "\$@"
EOF
chmod +x "$BIN_FILE"

echo ""
echo "============================================"
echo "  Olitin v$VERSION installed on Termux!"
echo "============================================"
echo "Test:     olitin --version"
echo "REPL:     olitin"
echo "Run Demo: olitin \"$INSTALL_DIR/examples/demo_v054.oli\""
echo ""
echo "3D Notes on Android:"
echo "  - Terminal 24-bit 3D works out of the box (backend = \"terminal\")."
echo "  - For JPG/PNG textures: pkg install python-pillow"
echo "  - For Acode syntax highlighting: install acode-plugin/olitin-acode-$VERSION.zip"
echo "    via Acode -> Settings -> Plugins -> '+' -> Local."
