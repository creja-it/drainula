#!/bin/sh
# Builds what a release needs: a signed and notarized dist/Drainula-VERSION.zip, its checksum and its
# Homebrew cask, dist/drainula.rb. Publishes nothing: no tag, no upload, no tap.
# CODESIGN_IDENTITY: a "Developer ID Application" certificate.
# NOTARY_PROFILE: a profile saved with `xcrun notarytool store-credentials`.
# --dry-run: only says what it would do. It needs neither, and touches nothing.
set -eu
cd "$(dirname "$0")/.."
dry=
case "${1:-}" in
  "") ;;
  --dry-run) dry=1 ;;
  *) echo "usage: scripts/release.sh [--dry-run]" >&2; exit 2 ;;
esac
run() {
  if [ -n "$dry" ]; then echo "would run: $*"; else "$@"; fi
}
if [ -z "$dry" ]; then
  : "${CODESIGN_IDENTITY:?set it to a Developer ID Application certificate}"
  : "${NOTARY_PROFILE:?set it to a notarytool keychain profile}"
  export CODESIGN_IDENTITY
else
  CODESIGN_IDENTITY='$CODESIGN_IDENTITY'
  NOTARY_PROFILE='$NOTARY_PROFILE'
fi
version=$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' src/app/main.blood)
[ -n "$version" ] || { echo "no VERSION in src/app/main.blood" >&2; exit 1; }
app=dist/Drainula.app
zip="dist/Drainula-$version.zip"
# What goes to Apple has another name: only a notarized app gets the one that is published.
sent=dist/not-notarized.zip

run rm -f "$zip" "$zip.sha256" dist/drainula.rb "$sent"
run sh scripts/bundle.sh
if [ -z "$dry" ] && ! codesign -dvv "$app" 2>&1 | grep -q '^Authority=Developer ID Application'; then
  echo "CODESIGN_IDENTITY isn't a Developer ID Application certificate: macOS would block the app." >&2
  exit 1
fi
run ditto -c -k --keepParent "$app" "$sent"
run xcrun notarytool submit "$sent" --keychain-profile "$NOTARY_PROFILE" --wait
run xcrun stapler staple "$app"
run spctl --assess --type execute --verbose "$app"
# Again, now with the notarization ticket inside.
run rm "$sent"
run ditto -c -k --keepParent "$app" "$zip"
if [ -n "$dry" ]; then
  echo "would write: $zip.sha256, and dist/drainula.rb from packaging/drainula.rb with version $version"
  echo "Nothing was built, signed, sent or written."
  exit 0
fi
(cd dist && shasum -a 256 "Drainula-$version.zip" > "Drainula-$version.zip.sha256")
sha=$(cut -d' ' -f1 "$zip.sha256")
sed -e "s/@VERSION@/$version/" -e "s/@SHA256@/$sha/" packaging/drainula.rb > dist/drainula.rb
echo "built $zip, $zip.sha256 and dist/drainula.rb"
