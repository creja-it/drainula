#!/bin/sh
# Takes the pictures of the README again, in docs/images: the real window, drawn off screen, talking to
# the made-up command line and AI of window/fixtures. Nothing of this Mac is in them.
set -eu
cd "$(dirname "$0")/.."
command -v blood >/dev/null || PATH="$HOME/.blood/bin:$PATH"
repo=$PWD
work=$(mktemp -d /tmp/drainula-shots.XXXXXX)
trap 'rm -rf "$work"' EXIT
cp -R package.blood package.lock workspace.blood src window "$work/"
cp scripts/shots.blood.in "$work/window/shots.blood"
main="$work/window/main.blood"
# No window on screen, one tall enough to show a whole list, a look at each turn of the loop, and a
# clock that always ticks: the pictures change the page behind the window's back, and what that asks
# for has to be started.
sed -i '' \
  -e 's/ui\.app\.Runner\.open<ui\.app\.Main, Msg>()/ui.app.Runner.open_headless<ui.app.Main, Msg>()/' \
  -e 's/^\( *\)if s\.looking() .*{ \(shell\.every("beat".*\) }$/\1\2/' \
  -e 's/initial_size: ui\.Size { w: 860\.0, h: 640\.0 }/initial_size: ui.Size { w: 860.0, h: 880.0 }/' \
  -e 's/^\( *\)let reached = ui\.Id\.none()$/&\
\1let shots = Shots { dir: std.sys.Env.var("SHOTS") ?? "" }\
\1let taken = false/' \
  -e 's/^\( *\)if r\.take_slot(slot) is \.Some(open) {$/&\
\1    open.session.invalidate()\
\1    if snap(mut s, mut shots, open.sh) { taken = true }/' \
  -e 's/^\( *\)r\.restore_slot(slot, move open)$/&\
\1if taken { break }/' \
  "$main"
for added in 'h: 880' open_headless '^ *shell\.every("beat"' 'let shots' 'snap(mut s' 'if taken'; do
  grep -q "$added" "$main" || { echo "window/main.blood has changed: scripts/shots.sh doesn't fit it any more" >&2; exit 1; }
done
# The stand-ins for claude and codex too: the real ones are never asked.
mkdir -p "$work/bin"
cp window/fixtures/drainula window/fixtures/claude window/fixtures/codex "$work/bin/"
# A version that a command leads to stays, so the made-up Node row mustn't say a link leads to it.
sed -i '' 's|, but the link ~/.local/bin/node leads to it\.|.|' "$work/bin/drainula"
chmod +x "$work/bin/"*
mkdir -p docs/images
# Builds the window as it is now, and lets it take its pictures.
take() {
  (cd "$work" && blood pkg fetch && blood build drainula.window.main --release -o "$work/bin/drainula-window")
  rm -rf "$work/fake"
  # HOME is the made-up person's, so that their folders are shown as ~.
  # It ends by itself once every picture is taken. The alarm is for a step that never comes.
  perl -e 'alarm 120; exec @ARGV' env -i HOME=/Users/sam TMPDIR="$work" PATH="$work/bin:/usr/bin:/bin" FAKE_HOME="$work/fake" PACE=0 \
    SHOTS="$repo/docs/images" "$work/bin/drainula-window" || { echo "not every picture was taken: the window was stopped" >&2; exit 1; }
}
# First the lists, in a window tall enough to show them whole.
take
# Then the first page again, at the size the app opens at.
sed -i '' 's/h: 880\.0 }/h: 640.0 }/' "$main"
sed -i '' 's/PICTURES: \[(Page, str); 4\] = .*/PICTURES: [(Page, str); 1] = [(.Tonight, "tonight")]/' "$work/window/shots.blood"
take
# SETUP goes on for long: only what the AI proposed is shown.
sips -c 850 1720 --cropOffset 1 0 docs/images/setup.png >/dev/null
ls docs/images
