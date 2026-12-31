#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Auto-add Homebrew pkg-config paths on macOS (Apple Silicon & Intel)
if [[ "$(uname -s)" == "Darwin" ]]; then
    for brew_prefix in /opt/homebrew /usr/local; do
        if [[ -d "$brew_prefix/lib/pkgconfig" ]]; then
            export PKG_CONFIG_PATH="$brew_prefix/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
        fi
    done
fi

if ! command -v pkg-config >/dev/null 2>&1 || ! pkg-config --exists gtk4; then
    echo "[Error] GTK 4 development files not found."
    if [[ "$(uname -s)" == "Darwin" ]]; then
        echo "  macOS (Homebrew): brew install gtk4 pkg-config cmake"
    else
        echo "  Ubuntu/Debian: sudo apt install -y libgtk-4-dev g++ pkg-config cmake"
        echo "  Arch Linux:    sudo pacman -S gtk4 gcc pkgconf cmake"
        echo "  Fedora:        sudo dnf install gtk4-devel gcc-c++ pkgconf cmake"
    fi
    exit 1
fi

CXX_BIN="${CXX:-}"
if [[ -z "$CXX_BIN" ]]; then
    if command -v g++ >/dev/null 2>&1; then CXX_BIN="g++"
    elif command -v clang++ >/dev/null 2>&1; then CXX_BIN="clang++"
    else
        echo "[Error] No C++17 compiler (g++ or clang++) found." >&2
        exit 1
    fi
fi

mkdir -p build
echo "[*] Building Olitin Studio ($(uname -s)) with $CXX_BIN..."
"$CXX_BIN" -std=c++17 -O2 -Wall -Wextra \
    $(pkg-config --cflags gtk4) \
    olitin_studio.cpp \
    $(pkg-config --libs gtk4) \
    -o build/olitin-studio

cp olitin_logo.png build/olitin_logo.png
cp olitin_icon_128.png build/olitin_icon_128.png
echo "[OK] Built: $SCRIPT_DIR/build/olitin-studio"
echo "Run: ./build/olitin-studio"
