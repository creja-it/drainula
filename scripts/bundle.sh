#!/bin/sh
# Builds dist/Drainula.app: the window, the `drainula` command it starts, the icon and the skill for agents.
# CODESIGN_IDENTITY: a certificate name or hash; without one the signature is ad hoc.
set -eu
cd "$(dirname "$0")/.."
command -v blood >/dev/null || PATH="$HOME/.blood/bin:$PATH"
# One source: VERSION in src/app/main.blood. The package must say the same.
version=$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' src/app/main.blood)
packaged=$(sed -n 's/.*version: "\(.*\)".*/\1/p' package.blood)
if [ -z "$version" ] || [ "$version" != "$packaged" ]; then
  echo "src/app/main.blood says '$version' and package.blood says '$packaged'" >&2
  exit 1
fi
blood pkg fetch
# Made aside, and put in its place only once it's whole and signed.
app=dist/building/Drainula.app
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp assets/icon.icns skills/drainula/SKILL.md LICENSE "$app/Contents/Resources/"
# The window looks for the command beside itself, so both live in MacOS. It can't be called "Drainula":
# on most Macs that is the same name as "drainula".
blood build drainula.main --release -o "$app/Contents/MacOS/drainula"
blood build drainula.window.main --release -o "$app/Contents/MacOS/drainula-window"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>it.creja.drainula</string>
<key>CFBundleName</key><string>Drainula</string>
<key>CFBundleExecutable</key><string>drainula-window</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>CFBundleVersion</key><string>$version</string>
<key>LSMinimumSystemVersion</key><string>15.0</string>
<key>LSApplicationCategoryType</key><string>public.app-category.developer-tools</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSHumanReadableCopyright</key><string>© 2026 Creja. MIT License.</string>
</dict></plist>
PLIST
# Inside out: the command first, then the app that holds it.
for target in "$app/Contents/MacOS/drainula" "$app"; do
  codesign --force --options runtime ${CODESIGN_IDENTITY:+--timestamp} --sign "${CODESIGN_IDENTITY:--}" "$target"
done
rm -rf dist/Drainula.app
mv "$app" dist/Drainula.app
rmdir dist/building
echo "built dist/Drainula.app $version"
