#!/bin/bash
# Tries clean, history and restore for real, in a made-up home: real repositories, worktrees and
# caches, programs started here, a small disk image. Nothing outside a temporary folder is touched.
# Usage: scripts/try-clean.sh [path of drainula]
#
# The tools drainula asks are found through the PATH, so wrappers here can tell an old start time,
# hide the other programs of this Mac, write down what git was asked, and change something at the
# worst moment. `xcrun` and `launchctl` are fakes.
set -euo pipefail

BIN=${1:-"$(cd "$(dirname "$0")/.." && pwd)/dist/drainula"}
[ -x "$BIN" ] || { echo "build it first: blood build drainula.main -o dist/drainula" >&2; exit 2; }
[ "$(uname)" = Darwin ] || { echo "only on a Mac" >&2; exit 2; }
BIN="$(cd "$(dirname "$BIN")" && pwd -P)/$(basename "$BIN")"
HERE="$(cd "$(dirname "$0")" && pwd -P)"
PY=$(xcrun -f python3 2>/dev/null || command -v python3)
REAL_HOME=$("$PY" -c 'import os, pwd; print(os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir))')

T=$(cd "$(mktemp -d)" && pwd -P)
finish() {
  local code=$?
  # Whatever fails here, the rest has to be tidied up too.
  set +e
  # Many have quit by now, and their pids may be other programs': only what runs from here is asked.
  # HUP for those that don't listen to TERM; to INT nobody does that a shell left in the background.
  cat "$T"/*/pids 2>/dev/null | while read -r p; do
    for s in TERM HUP; do case "$(/bin/ps -ww -o command= -p "$p" 2>/dev/null)" in *"$T/"*) kill -"$s" "$p" 2>/dev/null ;; esac; done
  done
  mount | grep -F " on $T/" | sed "s/ on .*//" | while read -r d; do hdiutil detach -quiet -force "$d" 2>/dev/null || true; done
  if mount | grep -qF " on $T/"; then echo "a disk image is still mounted in $T" >&2; exit 1; fi
  chflags -R nouchg "$T" 2>/dev/null || true
  chmod -R u+rwx "$T" 2>/dev/null || true
  rm -rf "$T"
  exit "$code"
}
trap finish EXIT

export HOME="$T/home" XDG_CONFIG_HOME="$T/home/.config"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR
export GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
mkdir -p "$HOME" "$T/shims"

# ---- is this really a made-up home? -------------------------------------------------------------
safe() {
  case "$T" in /private/var/folders/*|/private/tmp/*) ;; *) return 1 ;; esac
  case "$REAL_HOME/" in "$T"/*) return 1 ;; esac
  case "$HOME/" in "$REAL_HOME"/*) return 1 ;; esac
  [ "$HOME" = "$T/home" ] && [ "$XDG_CONFIG_HOME" = "$T/home/.config" ] || return 1
  # What the program itself believes.
  [[ "$("$BIN" config list --json)" == *"\"file\":\"$T/home/.config/drainula/config.toml\""* ]] || return 1
  [[ "$("$BIN" history --json)" == "{\"ok\":true,\"file\":\"$T/home/Library/Application Support/Drainula/history.jsonl\""* ]]
}
safe || { echo "this isn't a made-up home: not starting" >&2; exit 2; }

# ---- the wrappers -------------------------------------------------------------------------------
S="$T/shims"; GIT=$(command -v git)
cat > "$T/hook.sh" <<P
# In the home that asks, hooks/NAME runs, once, just before the question it's about. It may leave
# another for the next time.
hook() {
  local h="\${HOME%/home}/hooks"
  [ -e "\$h/\$1" ] || return 0
  mv "\$h/\$1" "\$h/ran-\$1"
  PATH="\${PATH#$S:}" /bin/bash "\$h/ran-\$1" >/dev/null 2>&1
}
P
cat > "$S/ps" <<P
#!/bin/bash
# Only launchd, drainula and the programs of the home that asks, those in "old" with an old start
# time. After reuse-PID was made, asking about that pid alone finds another program.
. "$T/hook.sh"; hook ps
R=\${HOME%/home}; one=; [ "\$1" = -p ] && one=\${2%%,*}
[ -z "\$one" ] || [ ! -e "\$R/reuse-\$one" ] || one=reused
/bin/ps "\$@" | awk -v bin="$BIN" -v one="\$one" -v old="\$(tr '\n' ' ' < "\$R/old")" -v ours="\$(tr '\n' ' ' < "\$R/pids")" '
  BEGIN { split(old, o, " "); for (i in o) is[o[i]] = 1; split(ours, q, " "); for (i in q) our[q[i]] = 1 }
  \$1 != 1 && !(\$1 in our) && !index(\$0, bin) { next }
  \$1 in is { sub(/[A-Z][a-z][a-z] [A-Z][a-z][a-z] +[0-9]+ [0-9:]+ [0-9]+/, one == "reused" ? "Thu Jan  1 00:00:06 2026" : "Thu Jan  1 00:00:05 2026") } { print }'
P
cat > "$S/lsof" <<P
#!/bin/bash
# About the same programs, and this script: with nobody at all it would seem not to work, and who
# asks doesn't count what it started itself.
. "$T/hook.sh"; hook lsof
exec /usr/sbin/lsof -a -p "\$(tr '\n' ',' < "\${HOME%/home}/pids")$$" "\$@"
P
printf '#!/bin/bash\necho "PID\tStatus\tLabel"\n' > "$S/launchctl"
cat > "$S/xcrun" <<P
#!/bin/bash
# \$T/sims holds the simulators that are on; the one called STUCK doesn't shut down.
echo "\$*" >> "$T/xcrun-log"
case "\$2" in
  list) sep=; printf '{"devices":{"iOS-27":['; while read -r u; do printf '%s{"udid":"%s","name":"Phone %s","state":"Booted"}' "\$sep" "\$u" "\$u"; sep=,; done < "$T/sims"; echo ']}}' ;;
  shutdown) [ "\$3" = STUCK ] || { grep -vx "\$3" "$T/sims" > "$T/sims2"; mv "$T/sims2" "$T/sims"; } ;;
esac
P
cat > "$S/git" <<P
#!/bin/bash
# Writes down every question, each in one go: several homes ask at the same time.
. "$T/hook.sh"
line=\$(printf '%q ' "\$@"); printf '%s\n' "\$line" >> "$T/git-log"
case " \$* " in
  *" worktree remove "*) h=remove-\$(basename "\${@: -1}") ;;
  *" update-ref refs/drainula/"*) h=ref-\$(basename "\$(dirname "\$PWD")") ;;
  *" restore "*) h=put-back-\$(basename "\$PWD") ;;
  *" status "*" --ignored="*) h=judge-\$(basename "\$PWD") ;;
  *" status "*) h=read-\$(basename "\$PWD") ;;
  *) h= ;;
esac
[ -z "\$h" ] || hook "\$h"
exec "$GIT" "\$@"
P
chmod +x "$S"/*; touch "$T/git-log" "$T/xcrun-log"; printf 'AAAA-1\nSTUCK\n' > "$T/sims"

export T BIN PY S GIT
"$PY" "$HERE/try-clean.py"
