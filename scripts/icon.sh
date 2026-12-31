#!/bin/sh
# Redraws assets/icon.icns and assets/icon.png from scripts/icon.m.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
mkdir -p "$tmp/icon.iconset" assets
clang -fobjc-arc -Wall scripts/icon.m -o "$tmp/icon" -framework AppKit
"$tmp/icon" "$tmp/icon.iconset"
cp "$tmp/icon.iconset/icon_256x256@2x.png" assets/icon.png
iconutil -c icns "$tmp/icon.iconset" -o assets/icon.icns
# KEEP: a folder where to leave every size, to look at them.
if [ -n "${KEEP:-}" ]; then mkdir -p "$KEEP" && cp "$tmp"/icon.iconset/*.png "$KEEP/"; fi
rm -r "$tmp"
