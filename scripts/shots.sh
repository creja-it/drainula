#!/bin/sh
# Takes the pictures of the README again, in docs/images: the real window, drawn off screen, talking to
# the made-up command line of window/fixtures. Nothing of this Mac is in them.
set -eu
cd "$(dirname "$0")/.."
command -v blood >/dev/null || PATH="$HOME/.blood/bin:$PATH"
repo=$PWD
work=$(mktemp -d /tmp/drainula-shots.XXXXXX)
trap 'rm -rf "$work"' EXIT
cp -R package.blood package.lock workspace.blood src window scripts/shots.blood "$work/"
mv "$work/shots.blood" "$work/window/"
main="$work/window/main.blood"
# No window on screen, and a look at each turn of the loop.
sed -i '' \
  -e 's/ui\.app\.Runner\.open<ui\.app\.Main, Msg>()/ui.app.Runner.open_headless<ui.app.Main, Msg>()/' \
  -e 's/^\( *\)let reached = ui\.Id\.none()$/&\
\1let shots = Shots { dir: std.sys.Env.var("SHOTS") ?? "" }\
\1let taken = false/' \
  -e 's/^\( *\)if r\.take_slot(slot) is \.Some(open) {$/&\
\1    open.session.invalidate()\
\1    if snap(mut s, mut shots, open.sh) { taken = true }/' \
  -e 's/^\( *\)r\.restore_slot(slot, move open)$/&\
\1if taken { break }/' \
  "$main"
for added in open_headless 'let shots' 'snap(mut s' 'if taken'; do
  grep -qF "$added" "$main" || { echo "window/main.blood has changed: scripts/shots.sh doesn't fit it any more" >&2; exit 1; }
done
(cd "$work" && blood pkg fetch && blood build drainula.window.main --release -o "$work/bin/drainula-window")
cp window/fixtures/drainula "$work/bin/drainula"
chmod +x "$work/bin/drainula"
mkdir -p docs/images
# The made-up person's home, so that their folders are shown as ~.
env -i HOME=/Users/sam TMPDIR="$work" PATH=/usr/bin:/bin FAKE_HOME="$work/fake" PACE=0 SHOTS="$repo/docs/images" \
  "$work/bin/drainula-window"
ls docs/images
