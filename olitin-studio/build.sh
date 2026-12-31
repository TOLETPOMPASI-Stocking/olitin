#!/usr/bin/env bash
set -euo pipefail

mkdir -p build
g++ -std=c++17 -O2 -Wall -Wextra \
  $(pkg-config --cflags gtk4) \
  olitin_studio.cpp \
  $(pkg-config --libs gtk4) \
  -o build/olitin-studio
cp olitin_logo.png build/olitin_logo.png
echo "[OK] Built build/olitin-studio"
