#!/bin/bash
# Tries the scan and the configuration for real, in a made-up home: real repositories and worktrees,
# programs started here, a T3 Code database. Nothing outside a temporary folder is touched.
# Usage: scripts/try-scan.sh [path of drainula]
#
# Waiting six hours isn't an option, so files get old dates and `ps`, found through the PATH like
# any tool, is wrapped to tell an old start time for the programs of this script.
set -euo pipefail

BIN=${1:-"$(cd "$(dirname "$0")/.." && pwd)/dist/drainula"}
HERE=$(cd "$(dirname "$0")" && pwd)
[ -x "$BIN" ] || { echo "build it first: blood build drainula.main -o dist/drainula" >&2; exit 2; }
T=$(cd "$(mktemp -d)" && pwd -P)
PIDS="$T/pids"; touch "$PIDS"
DISKS=()
finish() {
  for d in ${DISKS[@]+"${DISKS[@]}"}; do hdiutil detach -quiet -force "$d" || true; done
  while read -r p; do kill "$p" 2>/dev/null || true; done < "$PIDS"
  chmod -R u+rwx "$T" 2>/dev/null || true
  rm -rf "$T"
}
trap finish EXIT

export HOME="$T/home"
unset XDG_CONFIG_HOME GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
export GIT_AUTHOR_NAME=a GIT_AUTHOR_EMAIL=a@example.com GIT_COMMITTER_NAME=a GIT_COMMITTER_EMAIL=a@example.com
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=init.defaultBranch GIT_CONFIG_VALUE_0=main
export GIT_CONFIG_KEY_1=protocol.file.allow GIT_CONFIG_VALUE_1=always
DEV="$HOME/Developer"; W="$HOME/.t3/worktrees/api"; SHIMS="$T/shims"; OUT="$T/out"
mkdir -p "$DEV" "$W" "$SHIMS" "$OUT" "$HOME/.t3/userdata" "$HOME/.config/drainula"

# ---- repositories -------------------------------------------------------------------------------
git init -q --bare "$T/remote.git"
git init -q "$DEV/api"; cd "$DEV/api"
printf '.env*\nnode_modules/\nprivate/\nclones/\n/out/\n' > .gitignore
mkdir -p lib build; echo a > lib/a.g.dart; echo a > a.txt; echo a > pubspec.lock; echo a > build/make.sh
git add -A -f; git commit -qm one; git remote add origin "$T/remote.git"; git push -q origin main; git fetch -q
echo "SAME=1" > .env

wt() { git -C "$DEV/api" worktree add -q "$W/$1" -b "${2:-$1}" origin/main 2>/dev/null; }
lonely() { echo "$RANDOM" > "$1/b.txt"; git -C "$1" add b.txt; git -C "$1" commit -qm lonely; }

for n in pushed unpushed locked merging rebasing bisecting generated lockfile tracked-build changed new-file \
  env-new env-differs env-same env-only env-link env-in-modules private-key nested-clone fresh fresh-index busy t3-used \
  a-routine-7 kept-by-link broken-head copied t3-asking \
  assumed skipped hidden-same sparse hidden-mode many-reasons amended left-one left-look private-ref pipe outer mounted new-in-build cloned cloned-4 private-tag private-blob; do wt "$n"; done
wt "con spazi è" "feature/perché"
wt "busy è" busy-e
# Git's own folder for it ends with a space too, as older gits call it.
wt "space at the end " space-at-the-end; S="$DEV/api/.git/worktrees"
g=$(sed 's/^gitdir: //' "$W/space at the end /.git"); [ "$g" = "$S/space at the end " ] || mv "$g" "$S/space at the end "
printf 'gitdir: %s\n' "$S/space at the end " > "$W/space at the end /.git"
wt dev-foo dev/foo; lonely "$W/dev-foo"
lonely "$W/unpushed"
wt merged; lonely "$W/merged"; git -C "$DEV/api" merge -q merged
git -C "$DEV/api" worktree add -q --detach "$W/detached" origin/main 2>/dev/null
git -C "$DEV/api" worktree add -q --detach "$W/detached-lonely" origin/main 2>/dev/null; lonely "$W/detached-lonely"
git -C "$DEV/api" worktree lock "$W/locked"
git -C "$DEV/api" checkout -q --detach; git -C "$DEV/api" worktree add -q "$W/on-main" main 2>/dev/null
git -C "$DEV/api" branch -q other origin/main; git -C "$DEV/api" worktree add -q "$T/side" other 2>/dev/null
echo side > "$T/side/a.txt"; git -C "$T/side" commit -qam side; git -C "$T/side" push -q origin other
# Work that is on the remote, with older commits that only git's folder for the worktree still names.
aside() { git -C "$1" checkout -q --detach; lonely "$1"; lonely "$1"; git -C "$1" checkout -q "$2"; }
aside "$W/left-one" left-one; aside "$W/left-look" left-look
git -C "$DEV/api" worktree add -q --detach "$W/left-detached" origin/main 2>/dev/null
lonely "$W/left-detached"; git -C "$W/left-detached" tag kept-by-a-tag; git -C "$W/left-detached" reset -q --hard origin/main; lonely "$W/left-detached"; git -C "$W/left-detached" reset -q --hard origin/main
git -C "$W/private-ref" update-ref refs/worktree/mine "$(git -C "$W/private-ref" commit-tree -m aside "HEAD^{tree}" -p HEAD)"
git -C "$W/private-tag" tag -a -m x passing "$(git -C "$W/private-tag" commit-tree -m aside "HEAD^{tree}" -p HEAD)"
git -C "$W/private-tag" update-ref refs/worktree/mine "$(git -C "$W/private-tag" rev-parse passing)"; git -C "$W/private-tag" tag -d passing >/dev/null
git -C "$W/private-blob" update-ref refs/worktree/mine "$(echo mine | git -C "$W/private-blob" hash-object -w --stdin)"
# This one is still in the log of its branch, which stays.
lonely "$W/amended"; git -C "$W/amended" commit -q --amend -m mended; git -C "$W/amended" push -q origin amended
for n in merging rebasing; do echo mine > "$W/$n/a.txt"; git -C "$W/$n" commit -qam mine; git -C "$W/$n" push -q origin "$n"; done
git -C "$W/merging" merge -q other >/dev/null 2>&1 || true
git -C "$W/rebasing" rebase -q other >/dev/null 2>&1 || true
git -C "$W/bisecting" bisect start -q >/dev/null 2>&1

echo b > "$W/generated/lib/a.g.dart"
echo b > "$W/lockfile/pubspec.lock"; echo b > "$W/lockfile/lib/a.g.dart"
echo b > "$W/tracked-build/build/make.sh"
echo b > "$W/changed/a.txt"; echo b > "$W/new-file/a new file.txt"; echo b > "$W/new-in-build/build/new-feature.ts"
echo 'X=1' > "$W/env-new/production.env"
echo "OTHER=1" > "$W/env-differs/.env"; echo "SAME=1" > "$W/env-same/.env"; echo "X=1" > "$W/env-only/.env.local"
ln -s "$DEV/api/.env" "$W/env-link/.env.link"
echo b > "$W/left-look/pubspec.lock"; echo b > "$W/many-reasons/pubspec.lock"; echo "X=1" > "$W/many-reasons/.env.local"
git -C "$W/many-reasons" update-index --assume-unchanged a.txt; echo mine > "$W/many-reasons/a.txt"
mkdir -p "$W/env-in-modules/node_modules/x" "$W/private-key/private/deep"
echo k > "$W/env-in-modules/node_modules/x/.env"; echo k > "$W/private-key/private/deep/a.pem"
git init -q "$W/nested-clone/clones/x"; mkdir "$W/pipe/private" "$DEV/api/private"; mkfifo "$W/pipe/private/.env"; touch "$DEV/api/private/.env"
cp -R "$W/copied" "$W/a-copy"
# Where a submodule goes, a clone somebody made by hand: git's folder for the worktree doesn't know.
for n in cloned cloned-4; do
  git clone -q "$T/remote.git" "$W/$n/libs/sub"; git -C "$W/$n" update-index --add --cacheinfo "160000,$(git -C "$W/$n/libs/sub" rev-parse HEAD),libs/sub"
  git -C "$W/$n" commit -qm sub; git -C "$W/$n" push -q origin "$n"
done
git -C "$W/cloned-4" update-index --index-version 4
# In a folder git ignores, so nothing shows from outside: work of somebody else's.
git -C "$DEV/api" worktree add -q "$W/outer/node_modules/inner" -b inner origin/main 2>/dev/null; echo mine > "$W/outer/node_modules/inner/a.txt"; git -C "$DEV/api" worktree lock "$W/outer/node_modules/inner"
# Git is told not to look at some files: what changed there must be seen all the same.
git -C "$W/assumed" update-index --assume-unchanged a.txt; echo mine > "$W/assumed/a.txt"
git -C "$W/assumed" update-index --index-version 4; git -C "$W/pushed" update-index --index-version 4
git -C "$W/skipped" update-index --skip-worktree lib/a.g.dart; echo mine > "$W/skipped/lib/a.g.dart"
git -C "$W/hidden-same" update-index --assume-unchanged a.txt; git -C "$W/hidden-same" update-index --skip-worktree pubspec.lock
git -C "$W/hidden-mode" update-index --assume-unchanged a.txt; chmod +x "$W/hidden-mode/a.txt"
git -C "$W/sparse" sparse-checkout set lib >/dev/null 2>&1; [ ! -e "$W/sparse/build" ]
echo 1234567890123456789012345678901234567890 > "$DEV/api/.git/worktrees/broken-head/HEAD"

# Orphans: the repository they came from is gone.
git clone -q "$T/remote.git" "$T/gone"
git -C "$T/gone" worktree add -q "$W/orphan" -b orphan 2>/dev/null
git -C "$T/gone" worktree add -q "$W/orphan-fresh" -b orphan-fresh 2>/dev/null
rm -rf "$T/gone"

# No remote at all, in a folder whose name could pass for git's.
git init -q "$DEV/modules/solo"; cd "$DEV/modules/solo"; echo a > a; git add a; git commit -qm one
git worktree add -q "$DEV/solo-trees/in-main" -b in-main 2>/dev/null
git worktree add -q "$DEV/solo-trees/only-here" -b only-here 2>/dev/null; lonely "$DEV/solo-trees/only-here"

# A submodule is not a worktree; a worktree with one has history of its own.
git clone -q "$T/remote.git" "$DEV/super"; cd "$DEV/super"
git submodule --quiet add "$T/remote.git" libs/sub 2>/dev/null; git commit -qm sub; git push -q origin HEAD:super
git fetch -q; git worktree add -q "$DEV/super-trees/with-sub" -b with-sub 2>/dev/null
git -C "$DEV/super-trees/with-sub" submodule --quiet update --init 2>/dev/null

# A bare repository with its worktrees around it.
git clone -q --bare "$T/remote.git" "$DEV/bare/.bare"; echo "gitdir: ./.bare" > "$DEV/bare/.git"
git -C "$DEV/bare" config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*'; git -C "$DEV/bare" fetch -q
git -C "$DEV/bare" worktree add -q "$DEV/bare/main" main 2>/dev/null
git -C "$DEV/bare" worktree add -q "$DEV/bare/feature" -b feature origin/main 2>/dev/null
# Submodules in a folder called `worktrees`, of one of its worktrees and of a repository kept elsewhere.
git -C "$DEV/bare" worktree add -q "$DEV/bare/subs" -b subs origin/main 2>/dev/null
git -C "$DEV/bare/subs" submodule --quiet add "$T/remote.git" worktrees/lib 2>/dev/null
git init -q --separate-git-dir "$DEV/apart.git" "$DEV/apart"; git -C "$DEV/apart" submodule --quiet add "$T/remote.git" worktrees/lib 2>/dev/null

# A repository that keeps its refs in tables: the files in git's folder say nothing.
git init -q --ref-format=reftable "$DEV/tables"; cd "$DEV/tables"; echo a > a.txt; git add a.txt; git commit -qm one; git checkout -q --detach
git worktree add -q "$DEV/tables-trees/on-main" main 2>/dev/null
for n in in-main picking moved-on before tagged logged; do git worktree add -q "$DEV/tables-trees/$n" -b "$n" main 2>/dev/null; done
git worktree add -q "$DEV/tables-trees/left" --detach main 2>/dev/null; lonely "$DEV/tables-trees/left"; git -C "$DEV/tables-trees/left" checkout -q --detach main
git -C "$DEV/tables-trees/before" update-ref ORIG_HEAD "$(git -C "$DEV/tables-trees/before" commit-tree -m aside "HEAD^{tree}" -p HEAD)"
git -C "$DEV/tables-trees/tagged" tag -a -m x passing "$(git -C "$DEV/tables-trees/tagged" commit-tree -m aside "HEAD^{tree}" -p HEAD)"
git -C "$DEV/tables-trees/tagged" update-ref refs/worktree/mine "$(git -C "$DEV/tables-trees/tagged" rev-parse passing)"; git -C "$DEV/tables-trees/tagged" tag -d passing >/dev/null
git -C "$DEV/tables-trees/logged" -c core.logAllRefUpdates=always update-ref refs/worktree/mine HEAD
lonely "$DEV/tables-trees/moved-on"; git -C "$DEV/tables-trees/picking" cherry-pick main >/dev/null 2>&1 || true

# ---- build folders ------------------------------------------------------------------------------
big() { mkdir -p "$1"; dd if=/dev/zero of="$1/big" bs=1m count=60 2>/dev/null; }
project() { git init -q "$DEV/$1"; printf '%s' "${2-build/
.dart_tool/
}" > "$DEV/$1/.gitignore"; touch "$DEV/$1/pubspec.yaml"; }
project app; big "$DEV/app/build"; mkdir -p "$DEV/app/.dart_tool"; echo x > "$DEV/app/.dart_tool/x"
project app-sources; big "$DEV/app-sources/build"; echo s > "$DEV/app-sources/build/make.sh"; git -C "$DEV/app-sources" add -f build/make.sh
# Git tracks `Build/x` and `Pkg [1] è/Build/x`, and the disk has them in small letters.
for p in "" "Pkg [1] è/"; do
  d="app-case${p:+-inside}"; project "$d"; mkdir -p "$DEV/$d/$p"; touch "$DEV/$d/${p}pubspec.yaml"; big "$DEV/$d/${p}Build"; echo s > "$DEV/$d/${p}Build/x"
  git -C "$DEV/$d" add -f "${p}Build/x"; mv "$DEV/$d/${p}Build" "$DEV/$d/${p}b"; mv "$DEV/$d/${p}b" "$DEV/$d/${p}build"
done
mv "$DEV/app-case-inside/Pkg [1] è" "$DEV/app-case-inside/p"; mv "$DEV/app-case-inside/p" "$DEV/app-case-inside/pkg [1] è"
project app-unplugged "build
"; ln -s "$T/unplugged/build" "$DEV/app-unplugged/build"
project app-seen ""; big "$DEV/app-seen/build"
project app-busy; big "$DEV/app-busy/build"; mkdir "$DEV/app-busy/lib"
project app-routine-1; big "$DEV/app-routine-1/build"
project app-outer; big "$DEV/app-outer/build"; git -C "$DEV/app-outer" add -A; git -C "$DEV/app-outer" commit -qm one; git -C "$DEV/app-outer" worktree add -q "$DEV/app-outer/build/wt" -b wt 2>/dev/null; lonely "$DEV/app-outer/build/wt"
project app-mounted; big "$DEV/app-mounted/build"

# ---- disks --------------------------------------------------------------------------------------
# A small one with a repository in it, seen in three places: among the projects, in a worktree and in a
# build folder. Read-only, so that macOS doesn't write in it on its own.
git init -q "$DEV/disk/solo"; echo a > "$DEV/disk/solo/a"; git -C "$DEV/disk/solo" add a; git -C "$DEV/disk/solo" commit -qm one; git -C "$DEV/disk/solo" worktree add -q "$DEV/disk/in-main" -b in-main 2>/dev/null
g="$DEV/disk/solo/.git/worktrees/in-main"; touch -t 202601010000 "$DEV/disk/in-main" "$g/index" "$g/logs/HEAD"
hdiutil create -quiet -srcfolder "$DEV/disk" -fs HFS+ -format UDRO "$T/disk.dmg"; rm -rf "$DEV/disk"
for d in "$DEV/disk" "$W/mounted/node_modules/disk" "$DEV/app-mounted/build/disk"; do
  mkdir -p "$d"; cp "$T/disk.dmg" "$T/disk-${#DISKS[@]}.dmg"; DISKS+=("$d")
  hdiutil attach -quiet -nobrowse -readonly -noverify -mountpoint "$d" "$T/disk-$((${#DISKS[@]} - 1)).dmg"
done

# ---- caches -------------------------------------------------------------------------------------
L="$HOME/Library"
mkdir -p "$HOME/.npm/_cacache" "$HOME/.npm/_npx" "$HOME/.gradle/caches" "$HOME/.cache/huggingface/hub" \
  "$L/pnpm/store" "$L/Caches/CocoaPods" "$L/Caches/ms-playwright/x" "$L/Developer/Xcode" "$T/moved/DerivedData" "$HOME/.local/bin"
echo token > "$HOME/.cache/huggingface/token"; echo gradle.password > "$HOME/.gradle/gradle.properties"
dd if=/dev/zero of="$T/moved/DerivedData/x" bs=1m count=3 2>/dev/null
ln -s "$T/moved/DerivedData" "$L/Developer/Xcode/DerivedData"
ln -s "$HOME" "$L/Caches/Homebrew"
ln -s "$T/unplugged/swiftpm" "$L/Caches/org.swift.swiftpm"
# Sizes as `du` tells them: a file with two names counts once, one with holes for what it takes, a link
# inside isn't followed, and a closed folder makes the size a part of the whole.
G="$HOME/.gradle/caches"; mkdir -p "$G/a/b/c" "$G/empty" "$HOME/.npm/_cacache/closed"
dd if=/dev/zero of="$G/a/one" bs=1m count=5 2>/dev/null; ln "$G/a/one" "$G/a/b/two"; ln -s "$T/moved" "$G/a/b/c/link"
dd if=/dev/zero of="$G/holes" bs=1 count=1 seek=90000000 2>/dev/null; for i in $(seq 900); do echo "$i" > "$G/a/b/c/a file with a rather long name, so that they do not fit in one answer $i"; done
echo x > "$HOME/.npm/_cacache/x"; echo x > "$HOME/.npm/_cacache/closed/x"; chmod 000 "$HOME/.npm/_cacache/closed"
mkdir "$HOME/.dartServer"; echo x > "$HOME/.dartServer/x"; chmod 000 "$HOME/.dartServer"
V="$HOME/.local/share/claude/versions"; mkdir -p "$V"; for v in 2.1.9 2.1.10 2.1.8 2.1.10-beta.1; do echo "$v" > "$V/$v"; done; ln -s "$V/2.1.8" "$HOME/.local/bin/claude"
D="$L/Developer/Xcode/iOS DeviceSupport"; mkdir -p "$D/iPhone16,1 27.2 (24B1)" "$D/iPhone16,1 27.10 (24C1)" "$D/iPhone17,1 27.2 (24B100)" "$D/iPhone17,1 27.2.1 (24B156)" "$D/iPhone17,2 27.0 (24A5279h)" "$D/iPhone17,2 27.0 (24A331)" "$D/iPhone17,3 27.2 (24C100)" "$D/iPhone17,3 27.3 (24D5034f)" "$D/iPad8,1 17.0 (21A1)" "$D/16.0 (20A1)"

# ---- programs -----------------------------------------------------------------------------------
cat > "$T/files-mcp.py" <<'P'
import socket, sys, time
if "talk" in sys.argv:
    keep = socket.create_connection(("127.0.0.1", int(open(sys.argv[-1]).read())))
if "listen" in sys.argv:
    s = socket.create_server(("127.0.0.1", 0))
    open(sys.argv[-1] + ".new", "w").write(str(s.getsockname()[1]))
    import os; os.rename(sys.argv[-1] + ".new", sys.argv[-1])
    held = s.accept()
time.sleep(600)
P
cp "$T/files-mcp.py" "$T/quiet.py"
# Started by a shell that ends at once, so that launchd becomes their parent.
start() { local name=$1 where=$2; shift 2; (cd "$where" && { "$@" >/dev/null 2>&1 < /dev/null & echo "$!" >> "$PIDS"; echo "$!" > "$T/pid-$name"; }); }
PY=$(xcrun -f python3 2>/dev/null || command -v python3)
start busy "$W/busy" "$PY" "$T/quiet.py"
start busy2 "$W/busy è" "$PY" "$T/quiet.py"
start busy3 "$DEV/app-busy/lib" "$PY" "$T/quiet.py"
start mcp "$T" "$PY" "$T/files-mcp.py" --token=hunter2
start young "$T" "$PY" "$T/files-mcp.py" --young
start kept "$T" "$PY" "$T/files-mcp.py" --word-to-keep
start listener "$T" "$PY" "$T/quiet.py" listen "$T/port"
# What they're given names a server and a browser, and they're neither.
mkdir "$T/chromium"; cp "$T/quiet.py" "$T/chromium/crawl.py"
start sync "$T" "$PY" "$T/quiet.py" --config mcp.yaml
start crawl "$T" "$PY" "$T/chromium/crawl.py" --headless
start server "$T" "$PY" -m http.server 0 --bind 127.0.0.1
mkdir "$T/leaving"; start leaving "$T/leaving" "$PY" "$T/files-mcp.py"
# Runs from inside a cache, and waits for a standard input that never comes.
cp "$BIN" "$L/Caches/ms-playwright/x/browser"; mkfifo "$T/never"
(cd / && { "$L/Caches/ms-playwright/x/browser" config apply - <> "$T/never" >/dev/null 2>&1 & echo "$!" >> "$PIDS"; })
for _ in $(seq 100); do [ -s "$T/port" ] && break; sleep 0.1; done
start talker "$T" "$PY" "$T/files-mcp.py" talk "$T/port"
sleep 0.5; rmdir "$T/leaving"

cat > "$SHIMS/ps" <<P
#!/bin/bash
/bin/ps "\$@" | awk -v old="\$(cat "$T"/pid-{mcp,kept,talker,server,leaving,sync,crawl} | tr '\n' ' ')" '
  BEGIN { split(old, o, " "); for (i in o) is[o[i]] = 1 }
  \$1 in is { sub(/[A-Z][a-z][a-z] [A-Z][a-z][a-z] +[0-9]+ [0-9:]+ [0-9]+/, "Thu Jan  1 00:00:05 2026") } { print }'
P
cat > "$SHIMS/xcrun" <<'P'
#!/bin/bash
echo '{"devices":{"iOS-27":[{"udid":"AAAA-1","name":"A phone","state":"Booted"}]}}'
P
chmod +x "$SHIMS"/*; export PATH="$SHIMS:$PATH"

# ---- T3 Code ------------------------------------------------------------------------------------
DB="$HOME/.t3/userdata/statev2.sqlite"
t3() {
  rm -f "$DB"*
  /usr/bin/sqlite3 "$DB" "PRAGMA journal_mode=WAL;
    CREATE TABLE projection_threads (thread_id TEXT, worktree_path TEXT, deleted_at TEXT, archived_at TEXT, pending_approval_count INT, pending_user_input_count INT);
    CREATE TABLE orchestration_v2_projection_runs (thread_id TEXT, status TEXT);
    CREATE TABLE orchestration_v2_projection_provider_threads (thread_id TEXT, status TEXT);
    CREATE TABLE orchestration_v2_projection_runtime_requests (thread_id TEXT, status TEXT);
    INSERT INTO projection_threads VALUES ('1', '$HOME/.T3/worktrees/API/t3-used', NULL, NULL, 0, 0), ('2', '$W/pushed', NULL, NULL, 0, 0), ('3', '$W/t3-asking', NULL, NULL, 0, 1);
    INSERT INTO orchestration_v2_projection_runs VALUES ('1', 'running'), ('2', 'completed');" >/dev/null
  # As T3 Code leaves it when it's closed.
  rm -f "$DB-wal" "$DB-shm"
}
t3

ln -s "$W" "$HOME/link"
cat > "$HOME/.config/drainula/config.toml" <<'C'
# what I keep
[keep]
folders = ["*-routine-*", "~/link/kept-by-link"]
programs = ["word-to-keep"]
caches = ["cocoapods"]
C

# ---- old dates ----------------------------------------------------------------------------------
OLD=202601010000
for f in "$W"/* "$DEV"/solo-trees/* "$DEV"/super-trees/* "$DEV"/tables-trees/* "$DEV"/bare/main "$DEV"/bare/feature "$DEV"/bare/subs "$DEV"/bare/subs/worktrees/lib "$DEV"/apart/worktrees/lib; do
  g=$(sed 's/^gitdir: //' "$f/.git"); touch -h -t $OLD "$f"
  for i in index logs/HEAD reftable/tables.list; do [ ! -e "$g/$i" ] || touch -t $OLD "$g/$i"; done
done
touch "$W/fresh" "$W/orphan-fresh" "$DEV/api/.git/worktrees/fresh-index/index"

# ---- scans --------------------------------------------------------------------------------------
picture() { (cd "$T" && { find home remote.git moved -print0 2>/dev/null || true; } | xargs -0 stat -f '%N %m %c %z %i' | sort | shasum); }
before=$(picture)
"$BIN" scan --json > "$OUT/whole"
"$BIN" scan > "$OUT/words"
[ "$before" = "$(picture)" ] || { echo "FAIL the scan changed something"; exit 1; }
"$BIN" scan --json | head -1 >/dev/null || true

# The other scans need another Mac: each gets what differs through the PATH or the database.
broken() { mkdir -p "$T/$1"; printf '#!/bin/bash\nexit 1\n' > "$T/$1/$2"; chmod +x "$T/$1/$2"; PATH="$T/$1:$PATH" "$BIN" scan --json > "$OUT/$1"; }
broken no-lsof lsof & broken no-git git & broken no-launchctl launchctl & broken no-ps ps & broken no-xcrun xcrun &
wait
# A git that knows everything but which commits are nowhere else.
mkdir "$T/half-git"; printf '#!/bin/bash\n[[ " $* " != *" --reflog "* ]] || exit 1\nPATH="${PATH#*:}" exec git "$@"\n' > "$T/half-git/git"; chmod +x "$T/half-git/git"
PATH="$T/half-git:$PATH" "$BIN" scan --json > "$OUT/half-git"
# A Ctrl-C reaches the whole group of whoever is asking: an lsof that only answers from another one. A
# shell is between the two.
mkdir "$T/own-group"; printf '#!/bin/bash\n[ "$(/bin/ps -o pgid= -p $$)" != "$(/bin/ps -o pgid= -p "$(/bin/ps -o ppid= -p $PPID)")" ] || exit 1\nexec /usr/sbin/lsof "$@"\n' > "$T/own-group/lsof"; chmod +x "$T/own-group/lsof"
PATH="$T/own-group:$PATH" "$BIN" scan --json > "$OUT/own-group"
/usr/bin/sqlite3 "$DB" "ALTER TABLE orchestration_v2_projection_runtime_requests RENAME COLUMN status TO state"
"$BIN" scan --json > "$OUT/t3-changed"
rm -f "$DB"*; echo "not a database" > "$DB"; "$BIN" scan --json > "$OUT/t3-garbage"
rm -f "$DB"*; "$BIN" scan --json > "$OUT/no-t3"

# A network disk that doesn't answer, with a cache on it. It wakes up after a minute, and the scan can't
# have waited for that.
mkdir -p "$HOME/.cache"; ln -s "$T/net/uv" "$HOME/.cache/uv"
"$PY" - "$BIN" "$T" "$OUT/dead-disk" "$HERE" <<'P'
import subprocess, sys, time
sys.path.insert(0, sys.argv[4]); sys.dont_write_bytecode = True
from dead_disk import dead_disk
with dead_disk(sys.argv[2] + "/net"), open(sys.argv[3], "w") as out:
    began = time.time()
    subprocess.run([sys.argv[1], "scan", "--json"], stdout=out, check=True)
    open(sys.argv[2] + "/dead-seconds", "w").write(str(time.time() - began))
P

"$PY" - "$OUT" "$T" <<'P'
import json, os, sys
out, T = sys.argv[1:]
H = T + "/home"; W = H + "/.t3/worktrees/api/"; D = H + "/Developer/"; L = H + "/Library/"
bad = checks = 0
def check(ok, what):
    global bad, checks
    checks += 1
    if not ok: bad += 1; print("FAIL", what)
FIELDS = ["t", "id", "kind", "verdict", "name", "place", "why", "bytes", "total"]
def load(name):
    lines = [json.loads(x) for x in open(f"{out}/{name}", encoding="utf-8")]
    check(all(list(l) == FIELDS for l in lines), f"{name}: every line has every field")
    check(lines[-1]["t"] == "done", f"{name}: ends with done")
    return lines
def finds(lines): return {l["id"]: l for l in lines if l["t"] == "found"}
def expect(f, id, verdict, why="", where="whole"):
    l = f.get(id)
    got = "nothing" if l is None else f"{l['verdict']}: {l['why']}"
    check((l is None) if verdict is None else (l is not None and l["verdict"] == verdict and why in l["why"]), f"{where}: {id.replace(T, '')}: wanted {verdict} {why!r}, got {got}")

lines = load("whole"); f = finds(lines)
REASONS = "Git ignores .env.local, and the main checkout doesn't have the same; Git was told not to look at a.txt, and there are changes there; Only lockfiles changed: pubspec.lock"
trees = {
    "pushed": ("goes", "on the remote"), "merged": ("goes", "in main"), "detached": ("goes", "on the remote"), "con spazi è": ("goes", "on the remote"), "space at the end ": ("goes", "on the remote"),
    "generated": ("goes", "on the remote"), "env-same": ("goes", ""), "env-link": ("goes", ""), "env-in-modules": ("goes", ""), "copied": ("goes", ""),
    "unpushed": ("stays", "1 commit is"), "dev-foo": ("stays", "1 commit is"), "detached-lonely": ("stays", "1 commit is"),
    "locked": ("stays", "locked"), "on-main": ("stays", "main branch"), "merging": ("stays", "A merge"), "rebasing": ("stays", "A rebase"), "bisecting": ("stays", "A bisect"),
    "changed": ("stays", "1 file has"), "new-file": ("stays", "1 file has"), "env-new": ("stays", "1 file has"), "tracked-build": ("stays", "1 file has"), "cloned": ("stays", "submodules"), "cloned-4": ("stays", "submodules"), "new-in-build": ("stays", "1 file has"),
    "lockfile": ("look", "lockfiles"), "env-differs": ("look", ".env"), "env-only": ("look", ".env.local"), "private-key": ("look", "private/deep/a.pem"), "nested-clone": ("look", "clones/x"), "pipe": ("look", "ignores private/.env"), "outer": ("stays", "worktree is inside it: " + W + "outer/node_modules/inner"), "outer/node_modules/inner": ("stays", "locked"), "mounted": ("stays", "disk is mounted inside it: " + W + "mounted/node_modules/disk"),
    "left-one": ("goes", "on the remote, but 2 commits it left behind are nowhere else"), "left-detached": ("goes", "but 1 commit it left behind is"), "private-ref": ("goes", "but 1 commit it left behind is"), "private-tag": ("goes", "but 1 commit it left behind is"), "private-blob": ("stays", "left commits behind"),
    "amended": ("goes", "Every commit is on the remote"), "left-look": ("look", "lockfiles changed: pubspec.lock; 2 commits it left behind are"),
    "many-reasons": ("look", REASONS), "assumed": ("look", "a.txt"), "skipped": ("look", "lib/a.g.dart"), "hidden-mode": ("look", "a.txt"), "hidden-same": ("goes", ""), "sparse": ("goes", ""),
    "fresh": ("stays", "Touched"), "fresh-index": ("stays", "Touched"), "orphan": ("look", "gone"), "orphan-fresh": ("stays", "Touched"),
    "busy": ("stays", "program"), "busy è": ("stays", "program"), "t3-used": ("stays", "T3 Code"), "t3-asking": ("stays", "T3 Code"),
    "a-routine-7": ("stays", "configuration"), "kept-by-link": ("stays", "configuration"), "a-copy": ("stays", "another folder"), "broken-head": ("stays", "couldn't"),
}
for name, (verdict, why) in trees.items(): expect(f, "worktree:" + W + name, verdict, why)
for path, verdict, why in [
    ("solo-trees/in-main", "goes", "in main"), ("solo-trees/only-here", "stays", "1 commit is"), ("super-trees/with-sub", "stays", "submodules"),
    ("bare/main", "stays", "main branch"), ("bare/feature", "goes", "on the remote"),
    ("bare/subs", "stays", "file"), ("bare/subs/worktrees/lib", None, ""), ("apart/worktrees/lib", None, ""), ("apart", None, ""),
    ("tables-trees/on-main", "stays", "main branch"), ("tables-trees/in-main", "goes", "in main"), ("tables-trees/moved-on", "stays", "1 commit is"),
    ("tables-trees/picking", "stays", "A cherry-pick"), ("tables-trees/left", "goes", "but 1 commit it left behind is"),
    ("tables-trees/before", "goes", "but 1 commit it left behind is"), ("tables-trees/tagged", "goes", "but 1 commit it left behind is"), ("tables-trees/logged", "stays", "left commits behind"),
    ("app-outer/build/wt", "stays", ""), ("disk/in-main", "goes", "in main"),
    ("api", None, ""), ("super", None, ""), ("super/libs/sub", None, ""), ("super-trees/with-sub/libs/sub", None, ""), ("bare", None, ""), ("modules/solo", None, ""),
]: expect(f, "worktree:" + D + path, verdict, why)
expect(f, "worktree:" + T + "/side", "stays", "Touched")
check(len([i for i in f if i.startswith("worktree:")]) == len(trees) + 17, "whole: no other worktree")
check(f["worktree:" + W + "con spazi è"]["name"] == "api / feature/perché", "whole: the name says repository and branch")
check(f["worktree:" + D + "tables-trees/in-main"]["name"] == "tables / in-main", "whole: the branch is in the tables")

for id, verdict, why in [
    ("npm", "goes", ""), ("gradle", "goes", ""), ("derived-data", "goes", ""),
    ("homebrew", "stays", "link"), ("pnpm", "look", ""), ("huggingface", "look", ""), ("cocoapods", "stays", "configuration"), ("playwright", "stays", "program"),
    ("claude-versions:" + H + "/.local/share/claude/versions/2.1.9", "goes", ""), ("claude-versions:" + H + "/.local/share/claude/versions/2.1.8", None, ""), ("claude-versions:" + H + "/.local/share/claude/versions/2.1.10", None, ""), ("claude-versions:" + H + "/.local/share/claude/versions/2.1.10-beta.1", None, ""),
    ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone16,1 27.2 (24B1)", "goes", ""), ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone16,1 27.10 (24C1)", None, ""),
    ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone17,1 27.2 (24B100)", "goes", ""), ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone17,1 27.2.1 (24B156)", None, ""),
    ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone17,2 27.0 (24A5279h)", None, ""), ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone17,2 27.0 (24A331)", None, ""),
    ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone17,3 27.2 (24C100)", None, ""), ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPhone17,3 27.3 (24D5034f)", None, ""),
    ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/iPad8,1 17.0 (21A1)", None, ""), ("device-support:" + L + "Developer/Xcode/iOS DeviceSupport/16.0 (20A1)", "look", ""),
    ("project-builds:" + D + "app/build", "goes", ""), ("project-builds:" + D + "app/.dart_tool", None, ""), ("project-builds:" + D + "app-sources/build", None, ""), ("project-builds:" + D + "app-seen/build", None, ""),
    ("project-builds:" + D + "app-case/build", None, ""), ("project-builds:" + D + "app-case-inside/pkg [1] è/build", None, ""),
    ("project-builds:" + D + "app-unplugged/build", None, ""), ("swiftpm", "stays", "isn't there"),
    ("project-builds:" + D + "app-busy/build", "stays", "program"), ("project-builds:" + D + "app-outer/build", "stays", "worktree is inside it: " + D + "app-outer/build/wt"), ("project-builds:" + D + "app-mounted/build", "stays", "disk is mounted inside it: " + D + "app-mounted/build/disk"), ("project-builds:" + D + "app-routine-1/build", "stays", "configuration"),
]: 
    # A build of somebody else's on this Mac makes them stay, and it would be right.
    if verdict == "goes" and f.get("cache:" + id, {}).get("why") == "A build is running": print("skip", id.replace(T, "")); continue
    expect(f, "cache:" + id, verdict, why)
check(not any("_npx" in l["place"] or l["place"].endswith((".gradle", "huggingface")) for l in lines), "whole: nothing next to a cache")
size = {l["id"]: l for l in lines if l["t"] == "size"}
check(size["cache:derived-data"]["bytes"] > 3000000, "a cache behind a link is measured where it is")
check(size["cache:dart-server"]["why"] != "" and size["cache:dart-server"]["bytes"] == 0, "a closed folder says it couldn't be measured")
import subprocess
for i in ["cache:gradle", "cache:derived-data", "cache:pnpm", "worktree:" + W + "pushed", "worktree:" + W + "con spazi è"]:
    du = int(subprocess.run(["du", "-skHx", f[i]["place"]], capture_output=True, text=True).stdout.split("\t")[0])
    check(abs(size[i]["bytes"] - du * 1024) < 1024 and size[i]["why"] == "", f"{i.replace(T, '')}: du says {du} KB, got {size[i]['bytes'] / 1024}")
check(size["cache:npm"]["bytes"] > 0 and "At least" in size["cache:npm"]["why"], "a folder with a closed one inside says it's only a part")
check(all(i in size for i in f if not i.startswith("running:")), "every worktree and cache has its size line")

pid = lambda n: open(f"{T}/pid-{n}").read().strip()
def program(n): return next((l for i, l in f.items() if i.startswith(f"running:{pid(n)}:")), None)
for n, verdict, why in [("mcp", "goes", "started it is gone"), ("leaving", "goes", "folder it works in is gone"), ("young", "stays", "less than 6 hours"), ("kept", "stays", "configuration"), ("talker", "look", "talking"), ("server", "look", "page")]:
    l = program(n); check(l and l["verdict"] == verdict and why in l["why"] and l["bytes"] > 0, f"program {n}: wanted {verdict}, got {l and (l['verdict'], l['why'], l['bytes'])}")
check(all(program(n) is None for n in ["busy", "sync", "crawl"]), "a program of no known kind isn't a find")
check(program("mcp")["id"].endswith(":1767225605"), "the start is in seconds since 1970, in UTC")
sim = f.get("running:sim:AAAA-1"); check(sim and sim["verdict"] in ("look", "stays") and sim["name"] == "A phone", "a booted simulator")
told = [i for i, l in enumerate(lines) if l["t"] == "found"]; measuring = next(i for i, l in enumerate(lines) if l["why"] == "Measuring")
check(max(told) < measuring, "finds before sizes")
first = {l["id"]: i for i, l in reversed(list(enumerate(lines))) if l["t"] == "found"}
sizes = [(i, l["id"]) for i, l in enumerate(lines) if l["t"] == "size" and not l["id"].startswith("cache:project-builds:")]
check(all(first[id] < i for i, id in sizes), "a size comes after its find")
check(all(i > measuring or f[id]["verdict"] == "goes" for i, id in sizes), "only what can go is measured before all is told")
order = [f[id]["verdict"] for _, id in sizes]
check(order[0] == "goes" and order[-1] != "goes", "those that can go are measured first")

for name in os.listdir(out):
    text = open(f"{out}/{name}", encoding="utf-8").read()
    check("hunter2" not in text and "files-mcp.py" not in text, f"{name}: no command line")
words = open(out + "/words", encoding="utf-8").read()
check(all(w in words for w in ["RUNNING", "WORKTREES", "CACHES", "can go:", "look first:", "stays:", "Nothing was touched"]), "the words")

pushed, dirty = "worktree:" + W + "pushed", "worktree:" + W + "changed"
def other(name, warns): 
    ls = load(name); check(any(l["t"] == "warning" and warns in l["why"] for l in ls) if warns else not any(l["t"] == "warning" for l in ls), f"{name}: warning {warns!r}")
    return finds(ls)
for name in ["t3-changed", "t3-garbage"]:
    g = other(name, "T3 Code"); expect(g, pushed, "look", "T3 Code", name); expect(g, "worktree:" + W + "many-reasons", "look", REASONS + "; T3 Code couldn't", name); expect(g, dirty, "stays", "1 file", name)
    check(not any(l["verdict"] == "goes" for l in g.values() if l["kind"] == "worktree"), f"{name}: no worktree goes")
expect(other("no-t3", ""), "worktree:" + W + "t3-used", "goes", "", "no-t3")
g = other("no-lsof", "lsof"); expect(g, pushed, "look", "lsof", "no-lsof"); expect(g, "worktree:" + W + "many-reasons", "look", REASONS + "; lsof couldn't", "no-lsof"); expect(g, dirty, "stays", "1 file", "no-lsof")
check(not any(l["verdict"] == "goes" for l in g.values()), "no-lsof: nothing goes")
g = other("no-git", "Git couldn't list"); check(not any(l["verdict"] == "goes" for l in g.values() if l["kind"] == "worktree"), "no-git: no worktree goes"); expect(g, pushed, "stays", "couldn't", "no-git")
found = [l for i, l in g.items() if "/tables-trees/" in i]; check(found and all(l["verdict"] == "stays" and "which branch" in l["why"] for l in found), "no-git: a branch only git knows is unknown")
g = other("half-git", ""); expect(g, "worktree:" + W + "left-one", "stays", "left commits behind", "half-git"); expect(g, pushed, "goes", "", "half-git")
expect(other("own-group", ""), pushed, "goes", "", "own-group")
g = other("no-launchctl", "launchctl"); check(not any(l["verdict"] == "goes" for l in g.values() if l["kind"] == "running"), "no-launchctl: no program goes")
expect(g, program("server")["id"], "look", "serve a page; launchd couldn't say", "no-launchctl")
g = other("no-ps", "ps couldn't"); check(not any(l["verdict"] == "goes" for l in g.values() if l["kind"] != "worktree"), "no-ps: only worktrees go")
other("no-xcrun", "xcrun")
# macOS remembers for a while what the disk said, so lsof may answer; when it doesn't, nothing goes.
g = finds(load("dead-disk")); expect(g, "cache:uv", "stays", "doesn't answer", "dead-disk"); expect(g, dirty, "stays", "1 file", "dead-disk")
silent = '"lsof couldn\'t say where' in open(out + "/dead-disk", encoding="utf-8").read(); expect(g, pushed, *(("look", "lsof") if silent else ("goes", "")), "dead-disk")
check(not silent or not any(l["verdict"] == "goes" for l in g.values()), "dead-disk: nothing goes when lsof is silent")
took = float(open(T + "/dead-seconds").read()); check(took < 50, f"dead-disk: the scan took {took:.0f} seconds")
print(f"scan: {checks} checks, {bad} failed")
sys.exit(1 if bad else 0)
P

# ---- versions of tools --------------------------------------------------------------------------
"$PY" "$HERE/try-versions.py" "$BIN" "$T"

# ---- configuration ------------------------------------------------------------------------------
export XDG_CONFIG_HOME="$T/config è"
C="$XDG_CONFIG_HOME/drainula/config.toml"; fails=0
says() { local code=$1 wanted=$2 got real=0; shift 2; got=$("$BIN" config "$@" 2>&1) || real=$?
  if [ "$real" != "$code" ] || [[ "$got" != *"$wanted"* ]]; then echo "FAIL config $*: $real $got"; fails=$((fails + 1)); fi; }
says 0 'wait.worktree_minutes = 120'
says 0 '"key":"look.folders","value":["~/Developer"]' list --json
[ ! -e "$C" ] || { echo "FAIL listing wrote a file"; fails=$((fails + 1)); }
says 0 '"from":[],"to":["*-x"]}],"loosens":false' add keep.folders '*-x' --json
says 0 'nothing to change' add keep.folders '*-x'
says 0 '["~/Developer","~/w"]' add look.folders '~/w'
mkdir -p "$T/dotfiles"; printf '# mine\n[keep]\nfolders = [\n  "a", # A\n  "b", # B\n]\n' > "$T/dotfiles/c.toml"; rm "$C"; ln -s "$T/dotfiles/c.toml" "$C"
says 0 '"loosens":true' remove keep.folders a --json
says 0 '"loosens":true' set keep.folders '["c"]' --json
says 0 '"loosens":true' set wait.program_hours 5 --json
[ -L "$C" ] && grep -q '# mine' "$T/dotfiles/c.toml" || { echo "FAIL the link or the note is gone"; fails=$((fails + 1)); }
same=$(shasum "$T/dotfiles/c.toml")
says 1 'unknown key' set keep.x 1
says 1 '"ok":false,"error":"wait.program_hours: expected a whole number from 1 to 168"' set wait.program_hours 200 --json
says 1 'your whole home' add look.folders "$HOME"
says 1 'too much' add look.folders /Users
says 1 'no cache is called' add keep.caches all
says 2 'usage' set keep.folders
echo '[{"key":"keep.folders","op":"add","value":"z"},{"key":"wait.worktree_minutes","op":"set","value":1}]' > "$T/edits.json"
says 1 'from 30 to 10080' apply "$T/edits.json"
[ "$same" = "$(shasum "$T/dotfiles/c.toml")" ] || { echo "FAIL a refused edit changed the file"; fails=$((fails + 1)); }
got=$(echo '{"key":"keep.programs","op":"add","value":"say \"hi\""}' | "$BIN" config apply - --json); [[ "$got" == *'"to":["say \"hi\""]'* ]] || { echo "FAIL apply -: $got"; fails=$((fails + 1)); }
# Edits chosen on settings that aren't those any more.
for seen in 240 480; do
  "$BIN" config set wait.worktree_minutes 480 >/dev/null
  got=$(echo '{"seen":{"wait.worktree_minutes":'$seen'},"edits":{"key":"wait.worktree_minutes","op":"set","value":300}}' | "$BIN" config apply - --json || true)
  case $seen in 240) want='"error":"the settings changed meanwhile"';; *) want='"from":480,"to":300';; esac
  [[ "$got" == *"$want"* ]] || { echo "FAIL apply with seen $seen: $got"; fails=$((fails + 1)); }
done
echo 'x = 1' > "$T/dotfiles/c.toml"; says 1 'unknown key' list
got=$("$BIN" scan --json || true); [[ "$got" == '{"ok":false'* ]] || { echo "FAIL a scan with a wrong configuration: $got"; fails=$((fails + 1)); }
echo "config: $fails failed"
exit $((fails > 0))
