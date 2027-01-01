#!/usr/bin/env bash
set -euo pipefail

VERSION="0.5.61"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

DEV_MODE=0
NO_VSCODE=0
for arg in "$@"; do
    case "$arg" in
        --dev|--link) DEV_MODE=1 ;;
        --no-vscode)  NO_VSCODE=1 ;;
        -h|--help)
            echo "Olitin v$VERSION Linux/macOS/Termux Installer"
            echo "Usage: bash installer/install.sh [--dev] [--no-vscode]"
            echo "  --dev        Link directly to this repo folder instead of copying files"
            echo "  --no-vscode  Skip automatic VS Code extension installation"
            exit 0
            ;;
    esac
done

# Auto-delegate to Termux installer if running on Android Termux
if [[ -n "${TERMUX_VERSION:-}" ]] || [[ "${PREFIX:-}" == *"com.termux"* ]]; then
    echo "[Olitin] Termux (Android) detected -> running install_termux.sh..."
    exec bash "$SCRIPT_DIR/install_termux.sh" "$@"
fi

echo "============================================"
echo "  Olitin v$VERSION Installer (Linux / macOS)"
echo "============================================"

# 1. Check Python 3.10+
PY_BIN=""
if command -v python3 >/dev/null 2>&1; then
    PY_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
    PY_BIN="$(command -v python)"
else
    echo "[Error] Python 3.10+ is required."
    echo "  Ubuntu/Debian: sudo apt update && sudo apt install -y python3 python3-pip"
    echo "  Arch Linux:    sudo pacman -S python python-pip"
    echo "  Fedora:        sudo dnf install python3 python3-pip"
    exit 1
fi

"$PY_BIN" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || {
    echo "[Error] Found $($PY_BIN --version), but Olitin requires Python 3.10 or newer."
    exit 1
}
echo "[OK] Python: $($PY_BIN --version) ($PY_BIN)"

# 2. Install directory & bin wrapper
INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/olitin"
BIN_DIR="$HOME/.local/bin"
mkdir -p "$BIN_DIR"

if [[ "$DEV_MODE" -eq 1 ]]; then
    echo "[*] Dev mode: linking launcher directly to $REPO_ROOT"
    TARGET_ROOT="$REPO_ROOT"
else
    echo "[*] Installing Olitin files to $INSTALL_DIR ..."
    rm -rf "$INSTALL_DIR"
    mkdir -p "$INSTALL_DIR"
    cp -r "$REPO_ROOT/src" "$INSTALL_DIR/"
    [[ -d "$REPO_ROOT/assets" ]] && cp -r "$REPO_ROOT/assets" "$INSTALL_DIR/"
    [[ -d "$REPO_ROOT/examples" ]] && cp -r "$REPO_ROOT/examples" "$INSTALL_DIR/"
    [[ -d "$REPO_ROOT/docs" ]] && cp -r "$REPO_ROOT/docs" "$INSTALL_DIR/"
    [[ -f "$REPO_ROOT/pyproject.toml" ]] && cp "$REPO_ROOT/pyproject.toml" "$INSTALL_DIR/"
    TARGET_ROOT="$INSTALL_DIR"
fi

cat > "$BIN_DIR/olitin" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="$TARGET_ROOT/src\${PYTHONPATH:+:\$PYTHONPATH}"
exec "$PY_BIN" -m olitin "\$@"
EOF
chmod +x "$BIN_DIR/olitin"
echo "[OK] Command installed: $BIN_DIR/olitin"

# 3. Ensure ~/.local/bin is in PATH
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    PATH_LINE='export PATH="$HOME/.local/bin:$PATH"'
    for rc in "$HOME/.bashrc" "$HOME/.zshrc" "$HOME/.profile"; do
        if [[ -f "$rc" ]]; then
            if ! grep -Fq '.local/bin' "$rc"; then
                echo "" >> "$rc"
                echo "# Olitin programming language" >> "$rc"
                echo "$PATH_LINE" >> "$rc"
                echo "[OK] Added ~/.local/bin to $rc"
            fi
        fi
    done
    export PATH="$BIN_DIR:$PATH"
fi

# 4. Linux desktop icon & MIME association for .oli / .olitin
if [[ "$(uname -s)" == "Linux" ]]; then
    ICON_SRC="$TARGET_ROOT/assets/olitin_icon_128.png"
    if [[ -f "$ICON_SRC" ]]; then
        ICON_DST="$HOME/.local/share/icons/hicolor/128x128/mimetypes"
        APP_ICON_DST="$HOME/.local/share/icons/hicolor/128x128/apps"
        MIME_DST="$HOME/.local/share/mime/packages"
        mkdir -p "$ICON_DST" "$APP_ICON_DST" "$MIME_DST"
        cp "$ICON_SRC" "$ICON_DST/text-x-olitin.png"
        cp "$ICON_SRC" "$APP_ICON_DST/olitin.png"
        cat > "$MIME_DST/olitin.xml" <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="text/x-olitin">
    <comment>Olitin Source File</comment>
    <sub-class-of type="text/plain"/>
    <icon name="text-x-olitin"/>
    <glob pattern="*.oli"/>
    <glob pattern="*.olitin"/>
  </mime-type>
</mime-info>
XML
        command -v update-mime-database >/dev/null 2>&1 && update-mime-database "$HOME/.local/share/mime" >/dev/null 2>&1 || true
        command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
        echo "[OK] Registered .oli / .olitin MIME type & icon."
    fi
fi

# 5. Install VS Code extension if `code` or `codium` is present
VSIX_FILE="$REPO_ROOT/vscode-extension/olitin-vscode-$VERSION.vsix"
if [[ "$NO_VSCODE" -eq 0 && -f "$VSIX_FILE" ]]; then
    for editor in code code-insiders codium; do
        if command -v "$editor" >/dev/null 2>&1; then
            echo "[*] Installing VS Code extension via $editor..."
            if "$editor" --install-extension "$VSIX_FILE" --force >/dev/null 2>&1; then
                echo "[OK] Installed Olitin VS Code extension v$VERSION into $editor!"
            else
                echo "[!] Could not auto-install into $editor. Run manually:"
                echo "    $editor --install-extension \"$VSIX_FILE\" --force"
            fi
        fi
    done
fi

echo ""
echo "============================================"
echo "  Olitin v$VERSION installed successfully!"
echo "============================================"
echo "Verify:  $BIN_DIR/olitin --version"
echo "REPL:    olitin"
echo "3D Demo: olitin \"$TARGET_ROOT/examples/demo_v055.oli\""
echo ""
echo "Optional (for hardware OpenGL 3D & stereo audio):"
echo "  olitin pip install pygame-ce moderngl pillow numpy"
echo ""
echo "Note: Open a new terminal (or run 'source ~/.bashrc') if 'olitin' is not recognized yet."
