#!/usr/bin/env bash
set -euo pipefail

echo "[*] Uninstalling Olitin..."
rm -f "$HOME/.local/bin/olitin"
rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/olitin"
rm -f "$HOME/.local/share/mime/packages/olitin.xml"
rm -f "$HOME/.local/share/icons/hicolor/128x128/mimetypes/text-x-olitin.png"
rm -f "$HOME/.local/share/icons/hicolor/128x128/apps/olitin.png"
command -v update-mime-database >/dev/null 2>&1 && update-mime-database "$HOME/.local/share/mime" >/dev/null 2>&1 || true

for editor in code code-insiders codium; do
    if command -v "$editor" >/dev/null 2>&1; then
        "$editor" --uninstall-extension olitin.olitin-language >/dev/null 2>&1 || true
    fi
done

echo "[OK] Olitin has been removed."
