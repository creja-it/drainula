# Design

Drainula finds three things on a Mac where coding agents work, and removes what its owner chooses.

| Kind | What |
|---|---|
| `running` | Programs and simulators nobody is using any more. They hold memory. |
| `worktree` | Git worktrees whose work is already somewhere else. |
| `cache` | The few folders that grow to tens of gigabytes and come back by themselves. |

Every find has a **verdict**, with a reason in plain words:

- `goes`: nothing would be lost. Ticked at the start.
- `look`: someone has to look first. Can be ticked by hand.
- `stays`: can't be ticked, in the window or from the command line.

When there's more than one reason to look, for any kind of find, `why` has them all. A reason depends only on how things are: the same state gives the same words, without ages or times, so that it can be compared with the one somebody saw.

Not in 0.1: cleaning on its own, uninstalling apps, Docker volumes, anything that needs `sudo`.

## Parts

| Folder | What belongs there |
|---|---|
| `src/core` | Decisions. Reads what the system's tools printed, judges, edits the configuration. No effects, tested. |
| `src/mac` | Asks the Mac: runs `ps`, `lsof`, `launchctl`, `git`, `xcrun simctl`, `sqlite3`, and asks macOS itself for folders, sizes, paths and free space (`disk.blood`, the only file with calls to C). |
| `src/app` | The command line. |
| `skills` | How the owner's coding agents use the command line. |
| `window` | The app's window, a package and a program of its own. It starts the command line and reads its answers. |

The window never judges and never deletes by itself. It runs `drainula scan --json` and `drainula clean`,
so people, scripts and agents all go through the same checks.

### In the window

What moves says something that happened: the flask of the first page holds what is ticked, a drop falls when something big is found, and during a drain
it empties by the weight of what really went. The drain's own sheet shows where it goes: a pipe bites the find that is being removed, and its blood goes
through the test tube of its kind into a second flask, which fills. A cache empties by the `going` lines; a worktree, which git removes without a word, stays
full until it's `gone` and empties then. What is in the pipes moves only between the first `going` and the end. Answers to a hand take less than 200 ms, what comes in up to 400, and only the liquid takes longer.
Nothing waits for a movement to end, and when nothing happens nothing is drawn. With Reduce Motion everything is in its place at once.

| Keys | What |
|---|---|
| ⌘1 … ⌘5 | The five pages |
| ⌘R | Look again |
| ⌘D | Drain what is ticked on this page: it asks first |
| ↑ ↓ | The rows of a list. Space ticks |
| Page Up, Page Down, Home, End | Scroll |
| Escape | Close what is open. It never stops a drain |

What can't be pressed can still be reached, with the pointer or with Tab, and says why.

## What is running

A program is a find when all of these hold: its parent is `launchd` (pid 1); neither it nor its process
group is the pid of a job in `launchctl list`; and it's a known kind. A program with a living parent is somebody's.
What runs from inside an app (`.app/Contents/`) is the app's own and never a find, except headless browsers, Gradle and Kotlin daemons
(they run on Android Studio's Java) and scripts run by a Python that comes as a bundle.
The kind is read from what runs (the executable, the script or the package behind `node`, `npx`, `uv run` and the like), never from its arguments or the folders on the way; `mcp` has to be a word of its own in that name.
When an option may hide which it is, it's no known kind.
In this order: `keep.programs` matches → `stays`; younger than `wait.program_hours` → `stays`; then the table.
A program that `goes` but has a TCP connection open with one outside its own family is only a `look`: somebody may be talking to it.
So is one that would go when `launchctl` or `lsof` couldn't answer.

| Kind | Verdict when old enough |
|---|---|
| `flutter run`/`attach`, headless browser, MCP server, code helper (tsserver, esbuild service, Dart analysis server), `log stream` | `goes` |
| Gradle and Kotlin daemons | `goes`, but `stays` while a build runs or Android Studio is open |
| Dev server (Next, Vite, Astro, Expo, `http.server`) | `look`: it may still serve a page |
| AI agent (claude, codex, gemini, opencode, cursor-agent) | `look`: it may be working on its own |

Working in a folder that doesn't exist any more changes only the reason, never the verdict. A folder that can't be read is unknown, not gone.
Booted simulators are asked to `xcrun simctl`, not looked for among the programs (they are `launchd` jobs): `look`, and `stays` while a build runs or something `flutter`/`xcodebuild` uses one.
The size is the resident memory of the program and everything it started. It counts shared memory more than once, so it's shown with `about`.
Never show the command line: only the kind and the folder it works in.

## Worktrees

Found by walking `look.folders` and the folders agents use (`~/.t3/worktrees`, `~/.codex/worktrees`, `~/.cursor/worktrees`,
those that exist), five levels deep, never into `node_modules`, `.git`, `build` and the like, then `git worktree list --porcelain`
of each repository found that has a `worktrees` folder: git keeps one there for each worktree. A main checkout is never a find. A `.git` file that points into `/modules/` is a submodule, not a worktree.
Every git call runs with `GIT_OPTIONAL_LOCKS=0` and a time limit. Paths from git, `lsof`, T3 Code and the configuration are compared as the disk itself spells them: links followed, and with the case and the accents they have there, as `lsof` prints them (as `pwd -P` does; `realpath` keeps the caller's case).
Its git folder is the one its `.git` file points to: `HEAD`, `index`, `logs/HEAD` and the halfway files are there.
Where the commits of all worktrees of a repository are is asked to git once, with one `git log` of what no remote has; when it fails, or one of them isn't in the answer, each worktree is asked by itself. So is the question of step 13, after reading in the files of git's folders which commits are named there. `git status` is asked for each, always.
`lsof` is asked twice: what everybody has open, for the folders in use, and where the programs that may be finds work, which is quick. Drainula and the programs it started don't count. It asks every disk, and one that doesn't answer keeps it waiting where it can't even be stopped: after 30 seconds it's left behind, and that's an `lsof` that couldn't say.
A folder of `look.folders`, or a worktree, on a disk that isn't of this Mac and doesn't answer in 5 seconds is left out, with a `warning`. One mounted inside a folder of the walk is never entered, and its `warning` names it; so is one that comes only when somebody goes in. One of `look.folders` that is there and can't be reached is left out the same way.

**`stays` wins over `look`, wherever it comes in the list.** A step that gives `look` is remembered and the others are still checked. `why` then holds **every reason to look**, with `; ` between them: first what couldn't be had back (12, 11, 9), then what couldn't be asked (`lsof`, T3 Code). Who agrees to remove it has read them all. The first `stays` ends it:

1. `keep.folders` matches → `stays`
2. a program works inside it, or runs from it → `stays`. If `lsof` failed or said nothing → `look`
3. a T3 Code thread is using it (running, waiting, queued, or with a question pending in `~/.t3/userdata/statev2.sqlite`, opened read-only) → `stays`. The database exists but any query fails → `look`. Without a `-wal` file next to it (T3 Code is closed) it's read as `immutable`: read-only `sqlite3` can't open it otherwise
4. locked with `git worktree lock`, or on a main branch (with a bare repository it's the main checkout) → `stays`. So does one whose branch nobody could say. A repository with its refs in tables (`reftable`) has only `refs/heads/.invalid` in `HEAD`: there git is asked for the branch, for what is halfway and for the logs
5. touched less than `wait.worktree_minutes` ago (the folder, and `index` and `logs/HEAD` in its git folder) → `stays`
6. its repository is gone → `look`: git can't say what's inside
7. a rebase, merge, cherry-pick, revert or bisect is halfway, or something in it isn't of it → `stays`: another worktree of its repository, going by the paths of `git worktree list`, or a folder where another disk is mounted. Git would go into both without asking. Both are asked at each judgement, and when nobody can say → `stays`
8. commits no remote has, and not contained in a main branch (`origin/main`, `origin/master`, `origin/development`, `origin/dev`, `main`, `master`, `development`, `dev`) → `stays`, with how many
9. files changed or untracked that git doesn't ignore → `stays`, with how many. Two exceptions: generated ones (generated Dart, `.dart_tool/`, `.next/`, `node_modules/`) don't count; and when only lockfiles are left → `look`, with their names. What is new in a folder called `build` and git doesn't ignore is somebody's, like anywhere else
10. a question git couldn't answer, except in 6 → `stays`: what isn't known can't go. So does a copied or moved worktree, which git knows under another folder, and one with submodules, whether git put them there or somebody cloned them by hand: their history goes with it
11. files git was told not to look at (`assume-unchanged`, `skip-worktree`), which `git status` leaves out, that are on disk and different from what git has → `look`, with their names. In a sparse checkout they aren't on disk, and nothing is lost
12. ignored files that look like somebody's (`.env*`, `*.p8`, `*.p12`, `*.jks`, `*.keystore`, `*.key`, `*.pem`, `*.sqlite*`, `*.db`), outside `node_modules`, `build`, `target`, `Pods`, `.dart_tool`, `.next`, `.venv`, and that the main checkout doesn't have or has different → `look`, with their names. Only plain files are read: a pipe with such a name counts as different
13. commits that only its own git folder names (in `logs/HEAD` after a `checkout --detach`, in `ORIG_HEAD`, under `refs/worktree/`, also through a tag), and that no branch, tag, remote or stash of the repository holds, now or in its log → they go with it. Mended and rebased work leaves them often, so the verdict doesn't change, but `why` says how many there are. When git can't say, or something named there leads to no commit → `stays`
14. otherwise → `goes`

## Caches

Exactly these folders, never the ones around them: some hold passwords, sign-ins and programs.

| Name | Folder | Verdict |
|---|---|---|
| `derived-data` | `~/Library/Developer/Xcode/DerivedData` | `goes` |
| `gradle` | `~/.gradle/caches` | `goes` |
| `coredevice` | `~/Library/Containers/com.apple.CoreDevice.CoreDeviceService/Data/Library/Caches/AppInstallationBinaryDeltas` | `goes` |
| `dart-server` | `~/.dartServer` | `goes` |
| `npm` | `~/.npm/_cacache` (not `_npx`: MCP servers run from there) | `goes` |
| `cocoapods` | `~/Library/Caches/CocoaPods` | `goes` |
| `swiftpm` | `~/Library/Caches/org.swift.swiftpm` | `goes` |
| `homebrew` | `~/Library/Caches/Homebrew` | `goes` |
| `playwright` | `~/Library/Caches/ms-playwright` | `goes` |
| `chrome-model` | `~/Library/Application Support/Google/Chrome/OptGuideOnDeviceModel` | `goes` |
| `pnpm` | `~/Library/pnpm/store` | `look` |
| `uv` | `~/.cache/uv` | `look` |
| `huggingface` | `~/.cache/huggingface/hub` (the token is next to it) | `look` |
| `device-support` | in `~/Library/Developer/Xcode/iOS DeviceSupport`, all but the newest of each device model. A name without a model → `look` | `goes` |
| `claude-versions` | in `~/.local/share/claude/versions`, all but the newest and the one `~/.local/bin/claude` points to | `goes` |
| `codex-versions` | in `~/.codex/packages/standalone/releases`, all but the newest and the one `current` points to | `goes` |
| `project-builds` | `build`, `.dart_tool`, `.next`, `target` folders of the projects in `look.folders`, over 50 MB | `goes` |

One version is older than another only when both are finished: `1.0.0` and `1.0.0-beta.1` can't be told apart for certain, so both stay. Symbols of a device go by the version of the system, and by its build (`24B156`) only when that's the same. Those of a beta (`24D5034f`) neither go nor take the place of others.
A name with more than one folder is one find per folder, and so is every old version and every build folder: `cache:NAME:PATH` is always the very folder that goes.
A build folder is a find only if git ignores it and has no file of it under control: some projects keep their sources in `build`. Git is asked without minding the case, from the top of the repository down: on most Macs the `build` on disk may be what git tracks as `Build`. `keep.folders` counts here too.
Those inside a worktree aren't finds: they go with it, and would be counted twice.
`stays` when: `keep.caches` has its name; the app that owns it is open; a program runs from inside it or works in its project; a build is running and builds use it; another disk is mounted inside it, or, for a build folder, a worktree of its repository is there, as in step 7 of the worktrees. If `lsof` failed, `look`.
`coredevice` belongs to another app, so opening it may make macOS ask the owner, and whoever opened it waits for the answer. If it's there, a program with 5 seconds opens it first: without an answer in time it isn't a find, and a `warning` says to answer and scan again. When the owner said no it's left out.
A cache that is a symlink (moved to another disk) is followed for its size, and emptied without removing the link; `stays` when it leads to the home, the root of a disk, or a folder that holds one of `look.folders`, and when what it leads to isn't there or doesn't answer, as with a disk that isn't connected.
Sizes are those of `du -skHx`: the space taken on disk, a file with two names once, the link itself followed but not those inside, without leaving the disk. They come from `getattrlistbulk`, which tells many entries at a time, with as many workers as the fast cores, four at most. Each find has a time limit.
A disk that isn't of this Mac (a network one, or one mounted by a program) could keep whoever asks waiting for ever: there, and where a folder doesn't open by its number, `du` and `pwd -P` are started instead, with a time limit. One that couldn't be measured says so, and one on a disk that doesn't answer isn't measured at all. When only a part could be read, `bytes` is that part and `why` says it's more.

### Versions of tools

After an update the old version of a tool stays. Each one installed is a find, `cache:NAME:PATH`, judged by who asks for it:

| Name | Folder | Who asks | Unused |
|---|---|---|---|
| `blood-versions` | `~/.blood/toolchains/v*` | `toolchain` in `workspace.blood` and `package.blood`; `~/.blood/default` | `look` |
| `gradle-versions` | `~/.gradle/wrapper/dists/gradle-*` | `distributionUrl` in `gradle/wrapper/gradle-wrapper.properties` | `goes` |
| `flutter-versions` | `~/fvm/versions/*` | `.fvmrc`, `.fvm/fvm_config.json`; `~/fvm/default` | `look` |
| `node-versions` | the versions of nvm and fnm | `.nvmrc`, `.node-version`, `engines.node` and `volta.node` in `package.json`; the aliases of nvm and of fnm, `default` first | `look` |
| `python-versions` | the versions of uv and pyenv | `.python-version`, `requires-python`, the `home` of `.venv` and `venv`; the tools of uv, the commands in `~/.local/bin`, the `version` of pyenv | `look` |
| `rust-versions` | `~/.rustup/toolchains/*` | `rust-toolchain`, `rust-toolchain.toml`; the default and the overrides of rustup | `look` |
| `ndk-versions` | `~/Library/Android/sdk/ndk/*` | `ndkVersion` in the Gradle files | `look` |

Only Gradle's can be `goes`: it downloads a missing one by itself, and its folders have the very name projects ask for. For the others Drainula reads what people wrote its own way, not the tool's, and that isn't enough to remove anything without somebody looking.
The projects are those in `look.folders` and in the folders of the agents, with every worktree, also those that could go. The walk that looks for repositories collects these files too, so it has the same limit: five levels deep. The files in the folders above each of `look.folders`, up to the home, count too.
`stays` when: `keep.caches` has its name; a project asks for it; it may be the default; none of the same kind in that folder is newer for certain; a program runs from it; an alias, a command in `~/.local/bin` or another tool leads to it; a folder of the `PATH` is in it. The last is a help and not a guarantee: an app that is opened from the Finder has a short `PATH`, without what a shell adds to it.
- A range, an alias or a channel protects every version it could mean, not only the one the tool would choose. So does a default.
- Only two finished versions of the same maker and for the same machine can be told apart by age. A release candidate, a nightly, a channel or somebody's own build always stays.

What may be about any version is a doubt, and with one all those of that tool that nothing keeps are `look`: a request that can't be made out, also when it's empty or only its beginning makes sense; an alias or a default that leads nowhere; anything that is there and couldn't be read, `look.folders` and the agents' folders included. What couldn't be read isn't something to agree to: `clean` leaves the version, `--looked` or not. Only what isn't there counts as nothing.
Links are never finds: they are other names of a version. The reason tells those that would lead nowhere, how many global npm packages would go, and for a version that is a clone, as FVM's are, the files somebody changed or added in it, also those git was told to keep quiet about, the commits, stashed ones too, that are nowhere else, and that somebody made worktrees of it.
`clean` walks once for all the versions it's given, and again right before each goes: a project may have begun to ask for it after the scan.

## Configuration

`${XDG_CONFIG_HOME:-~/.config}/drainula/config.toml`. An unknown key or a bad value is an error, never ignored; edits keep the comments.

| Key | Type | Default |
|---|---|---|
| `look.folders` | list of folders | those that exist of `~/Developer`, `~/Projects`, `~/Code`, `~/code`, `~/src`, `~/dev` |
| `keep.folders` | list of names or paths, `*` allowed | `[]` |
| `keep.programs` | list of words in a command line | `[]` |
| `keep.caches` | list of the names above | `[]` |
| `wait.worktree_minutes` | 30 to 10080 | 120 |
| `wait.program_hours` | 1 to 168 | 6 |

`look.folders` refuses `/`, `~`, `/System`, `/Library`, `/Users` and `/Volumes` themselves.

A change is an **edit**: `{"key": "keep.folders", "op": "add", "value": "*-routine-*"}`, with `op` one of `set`, `add`, `remove`.
An edit that protects less than now (a `remove` or a `set` that takes something out of `keep.*`, a lower `wait.*`) is known as such: `loosens`.

## Command line

```
drainula scan [--json]
drainula clean ID... [--looked ID WHY]... [--dry-run] [--json]
drainula history [--json]
drainula restore N [--json]
drainula config [list | set KEY VALUE | add KEY VALUE | remove KEY VALUE | apply FILE|-] [--json]
drainula version
```

Exit codes: 0 done, 1 refused or partly done, 2 misused.

`scan --json` prints one JSON object per line, as soon as each is known. All fields are always there:

```json
{"t":"found","id":"worktree:/a/b","kind":"worktree","verdict":"goes","name":"api / search-v2","place":"/a/b","why":"Every commit is on the remote","bytes":0,"total":0}
```

| `t` | Means |
|---|---|
| `step` | What it's doing, in `why`. |
| `disk` | `bytes` free of `total`. |
| `found` | A find. `bytes` is 0 until measured. Running ones come with their memory. |
| `size` | The size of `id`, in `bytes`. `why` is not empty when it couldn't be measured, or only in part. |
| `warning` | Something that couldn't be checked, in `why`. |
| `done` | The end. Without it the scan was cut short. |

An `id` starts with its kind: `running:PID:START` (its start in seconds since 1970, so that a reused pid is another id), `running:sim:UDID`, `worktree:PATH`, `cache:NAME` or `cache:NAME:PATH`.
**The `size` of a find always comes after its `found`, but not after all of them.** Those that can go are measured first, and one worker begins while finds are still being looked for. The other workers join it when only the `project-builds` are left to tell, because those are waited for. After the step `Measuring`, which comes when all are told, `look` and `stays` have their turn. Among those with the same verdict the ones that look smaller come first, so most sizes are known early.
Only `project-builds` are measured before they're told: under 50 MB they aren't finds, and git isn't even asked.
Questions that don't depend on each other are asked together, and a find is told as soon as it's judged. Programs come first, then caches, worktrees, simulators and `project-builds`; within worktrees and `project-builds` the order changes from one scan to the next, and so does the order of the sizes.
A scan needs a valid configuration, or what the owner keeps would be unknown: otherwise it prints one refusal, as below, and exits 1.

With `--json` the other commands print one object: `{"ok":false,"error":"..."}` when refused, or `"ok":true` with

- `config list`: `file` and `settings`, each with `key`, `value`, `type` (`list` or `integer`, this one with `min` and `max`) and `about`
- `config set`, `add`, `remove`, `apply`: `file`, `changes` (each with `key`, `from`, `to`) and `loosens`, true when all of them together protect less

`apply` takes one edit, a list of them, or `{"seen": {KEY: VALUE}, "edits": [...]}`: with `seen`, the settings as `config list` gave them, it does nothing if one of them is another now, and says `the settings changed meanwhile`. The `value` of an edit is a text, a number, or for `set` a list of texts; `config set` takes a list as `'["a", "b"]'`.

## Cleaning

`clean` takes ids and judges each one again, from nothing, right before touching it. What `stays` is refused, whoever asks. It asks the Mac only what the judgement of that kind of thing uses; what it didn't ask counts as a question that failed, never as a no.
What is `look` is refused too, unless its id comes after `--looked` with the reason somebody saw: the `why` of the scan, to the letter. Who looked agreed to that and to nothing else, so when the reason now isn't the very same it's refused, and `why` says the new one: `Look again, it isn't the reason you saw: ` and then the reason. When nobody looked it's `Look first: ` and then the reason. In the terminal the scan and the refusal print the whole command to copy, quoted for zsh and bash.
**A question that failed can't be agreed to.** When `ps`, `lsof`, `launchctl` or T3 Code's database gave no answer about the kind of thing at hand, or the files git ignores couldn't all be read, it's refused, whoever asks and whatever they saw. `verdict` is empty then.
It never takes a path that isn't an id the scan would give now: worktrees and build folders are looked for by the scan's own walk, once for each `clean`, and the id must match to the letter.
Worktrees, build folders and caches are judged twice. After the first judgement it's read what exactly would go: for a worktree its commit, its branch, the files to put back and the commits left behind; for a cache whether it's a link, where it really is and which folder that is. Then a worktree and a build folder are measured, and so is a cache when it's only a rehearsal: a cache that goes is counted as it's emptied, which may take minutes. Then it's judged and read again, from nothing: both times it must be the same.
`--dry-run` goes through the same steps, measuring and judging again as `clean` does, and stops at the first that would change something: it takes no lock and writes nothing, so what it refuses is what `clean` refuses.

- **Program:** `SIGTERM`, only if pid, start time and command still match when asked a last time. Never `SIGKILL`: after 10 seconds it says it's still there, going by pid, start time and user, since many change their title while they quit. Only the program itself is told; if something it had started goes on, `why` says so. A simulator: `xcrun simctl shutdown`.
- **Worktree:** the branch, the commit and the repository are written to the history first, then `git worktree remove`, **never with `--force`**. Whatever the judgement said, it's asked once more right before that whether another worktree or another disk is inside it; the same goes for a cache. And both are gone through once, before the history, for a `.git` file of a worktree of any other repository that still knows it: then it's refused. A `.git` folder doesn't count, since packages are downloaded with one. When generated files or lockfiles changed, exactly those are put back first, as they are in the commit that was judged, after checking once more that it's still there, and stopping at the first that can't be; if git still refuses, something else came in: it stays, and since its generated files and lockfiles aren't as they were it's `partly`.
  From before the second judgement to the end, the `clean` that will remove it holds the lock git takes to move `HEAD` (`HEAD.lock` in git's folder for the worktree, `reftable/tables.list.lock` when refs are in tables): nobody can commit or change branch in it meanwhile. A rehearsal takes none. When the lock is there already it's refused, before measuring and in a rehearsal too, and `why` says which file it is: killed right there, `clean` leaves it behind, and it has to be deleted by hand.
  An orphan is moved to `~/.Trash`; one on another disk stays, and so does one whose repository is on a disk that isn't connected.
- **Cache:** the folder is removed, never following a symlink inside it, never leaving the volume the folder is really on. It's done by folder handles, from `/` down, so a link put in the way leads nowhere. Folders closed to writing are opened to their owner. What can't be removed is counted and said, and the rest goes.
  A cache that a link leads to, itself or a folder above it, is refused when it's in a git repository, looking all the way up from where it really is to the home or to `/`: it would be somebody's project. For a version of a tool the look starts from the folder above, as the version may be a clone itself. Without a link on the way nothing is looked for: build folders are inside their projects, and what nvm and pyenv install is inside their clones. So is a whole disk, and a link that leads nowhere.

What git ignores in a worktree goes without git looking at it. So an ignored file made in the moment between the judgement and the removal goes too: it's the one thing nothing checks twice.

A commit that only a branch on the remote holds is lost once that branch is deleted there and pruned here, so before a worktree goes its commit gets a reference in its repository, `refs/drainula/TIME-N`, and git's own cleanup leaves it alone. `restore` removes the reference. The commits only its own git folder still named get one each, `refs/drainula/TIME-N-1` and so on, but for those that come before others of them; `history` and `restore` name these, and they stay after `restore` too, since the new worktree doesn't know them. When git doesn't remove the worktree after all, it still names its commits: the references are taken away, and the history says none. Who doesn't want one any more deletes it with `git update-ref -d`.

An interruption (`SIGINT`, `SIGTERM`, `SIGHUP`, or nobody reading the answers any more) stops `clean` after the thing it's on; the others are `left`. Whether somebody still reads is asked before each thing, and again once it's judged, before the history: then it's `left` too.
Only one `clean` or `restore` at a time: a second one is refused. A rehearsal takes no lock, so it can go on beside them.

`clean --json` prints lines like the scan's, with the same fields. Each id has a `started` and then one end, or only a `left`:

| `t` | Means |
|---|---|
| `disk` | `bytes` free of `total`. First of all, and again before `done`: the space before and after. |
| `started` | It's being judged again, and then removed. Only `id` is filled. |
| `going` | It passed every check and is being removed now. `bytes` is how much of it went so far, and `total` what it was measured to hold, or 0. The first has 0 bytes; only a cache has others after it, at most ten a second. |
| `gone` | It went. `bytes` came free of the `total` it held. `why` is empty, or says something to know: `It's in the Trash`. |
| `partly` | Something went for good and something is still there: `why` says what and why. So is a worktree whose generated files and lockfiles were put back and that git then refused. |
| `failed` | It was tried and is all still there, `why` says why: a program that doesn't quit, a file that came in at the last moment. |
| `refused` | It wasn't touched, for the reason in `why`. `verdict` is the one it has now, or empty when the scan wouldn't find it or a question failed. |
| `left` | Its turn never came: `clean` was interrupted. |
| `would` | Only with `--dry-run`: it would go now. `bytes` is its size. |
| `warning` | Something else to know, in `why`: the end of something couldn't be written in the history. |
| `done` | The end. Without it `clean` was cut short, and the history says where. |

```json
{"t":"started","id":"worktree:/a/b","kind":"","verdict":"","name":"","place":"","why":"","bytes":0,"total":0}
{"t":"partly","id":"worktree:/a/b","kind":"worktree","verdict":"goes","name":"api / search-v2","place":"/a/b","why":"Some files couldn't be removed. The rest, which git doesn't know any more, is where it was","bytes":4096,"total":8192}
{"t":"refused","id":"cache:pnpm","kind":"cache","verdict":"look","name":"pnpm store","place":"/h/Library/pnpm/store","why":"Look first: It comes back, but it may take long, or not be needed at all","bytes":0,"total":0}
```

An id given twice counts once, and having looked counts; with two reasons, the last. It exits 0 when everything went, 1 otherwise. When nothing can start (a wrong configuration, a history that can't be written, another `clean` going on) it prints one refusal, as above, and exits 1.
`bytes` of a cache is what its files held, those with another name elsewhere not counted; of a worktree, what `du` measured; of a program, its memory. The Mac may give the space back later, or less of it: files copied by cloning share it.
`--dry-run` judges and measures, and writes nothing, not even the history.

`history` is `~/Library/Application Support/Drainula/history.jsonl`. Each thing has a line, on the disk, before it's touched, with `state` `started`, and another with how it ended (`gone`, `partly`, `failed`, `restored`): the last line with the same `n` counts.
A thing still `started` was cut short, or is going on now. If the first line can't be written the thing isn't touched. A line cut short spoils only itself.

`history --json` prints `"ok":true` with `file`, `broken` (how many lines couldn't be read) and `items`, oldest first, each with
`n`, `state`, `at` (seconds since 1970), `id`, `kind`, `name`, `place`, `why`, `bytes`, `repository`, `branch` (empty when it was on none), `commit`, `kept_by` (the reference), `aside` (those of the commits it had left behind), `entry` (git's own folder for the worktree), `listed` (its path as git has it there), `inode` (the number of its folder) and `trash` (where it is there). `kept_by` and `aside` are empty when those references aren't there; after `started` alone they may not have been made. A worktree with a `commit` can be restored.

`restore N` makes a worktree again where it was, at its branch, or at its commit when the branch moved, is gone or is checked out elsewhere. It refuses a folder that exists, a repository or a commit that is gone, and a place that now leads elsewhere.
A thing already `restored` is refused: what became of it since isn't written anywhere.
When the removal was cut short after the folder went, git still lists the worktree, in `entry`, and that alone is dropped first, never with `--force`. It must be the one that was left there: still about the path in `listed`, written before the removal, of a thing that ended as `started` or `gone`, at the same commit, with nothing staged, not locked and with no commit that nothing else holds. And the disk must not find the folder by its number, which it would if it had only been moved. In doubt nothing is touched, and `error` says what git still lists.
Restoring brings back what git had: not the ignored files, nor what was put back. The repository's hooks don't run, and neither does the large file filter: what a repository keeps elsewhere comes back as the pointer git has, since there's no network to ask for the rest. `--json` prints `"ok":true` with `n`, `place`, `branch` (empty when it's only at its commit), `commit`, `why` it isn't on its branch and `aside`, as in the history.

## Set up with an AI

In SETUP the owner says in their own words how they work, their own `claude` or `codex` proposes edits of the configuration, and they switch each
one on or off and accept. Drainula has no key, no account and no code for the network: it starts a program that is already on this Mac and signed in.
Everything can be set by hand without it.

**What is sent**, and the window says it before asking:

- what the owner wrote and, if the AI asked something back, its question and their answer;
- the configuration, with the home folder as `~`;
- of each find its kind, name and size: at most 40 of each kind, the biggest first. Of a name that is a path, only its last part;
- Drainula's own instructions: the settings there are, and what an answer looks like.

Never a command line, what is in a file, where a find is, or why it can go. The program adds something of its own that it always sends: Claude Code the
path of the empty folder it's in, the kind and version of the system, the shell, the date and its model; Codex the owner's global `AGENTS.md`, for which it has no switch, and the
window says so.

**What it can do.** It answers with JSON, from an empty folder, and the request goes in through a file, since arguments can be seen by everybody on the Mac.
`claude` starts with no tools, MCP servers, settings, instructions, hooks or skills, and keeps no session. `codex` has no single switch for its tools: its shell is taken away by
name (`--disable shell_tool --disable unified_exec`, with the other features that reach outside), and its sandbox is read-only for what remains. A version that doesn't know one of these
names refuses to start: better than starting with a shell. This was checked by reading the requests of version 0.180.0, never yet with a real answer.

**What can come of an answer.** Only a list of edits, at most 24, each judged alone by the code of `config apply`. What isn't an edit, or doesn't fit, is left out and said, and doesn't spoil the rest.
It can't clean and it can't tick a find: there's nothing in an answer that means that. So a find whose name gives orders can at most lead to a proposal that the owner reads.

- An edit that `loosens` starts off, and says what it stops protecting.
- One more folder in `look.folders` protects nothing less, so it starts on, and says that what is found in there could be removed too.
- A folder with `.`, `..` or `//` in its path is refused, and a value is shown whole on its row: what is accepted is what was read.
- Nothing is saved before Accept. The edits go to `config apply` with the settings they were judged on (`seen`), and it refuses them if the file says something else by then. The settings are then read again, and the edits
  judged on the new ones and shown once more: they have to be accepted again. Between the moment `config apply` reads the file and the moment it writes it there are a few milliseconds that nothing guards.
- What is on is saved in one go. What really changed is shown, from the reply of `config apply`, and Undo takes back what is still as it was left: a wait that somebody chose again since stays, and it's said. A list that wasn't
  in the file stays there empty, and a comment beside a value taken out is lost.
- It has 2 minutes, and Stop. Closing the window stops it too. It's asked to stop, and killed two seconds later with all it started, by a script that outlives the window; only then its folder goes.
- Of what it writes 256 KB at most get to the disk, and 32 KB of what it complains of. More isn't an answer. Codex writes its answer in a file by itself: that one is looked at eight times a second, and Codex is stopped as soon as
  it's over 256 KB, so more than that can get there.
- One change with a long list in it brings no more than 24 rows, like many changes: over that it's left out whole, and it's said.
- A program that ends badly never gave an answer, whatever it wrote before. Of all it complained of, the line shown is the one that says why.

**Where it's looked for.** In the owner's `PATH`, then in the usual places, since an app opened from the Finder gets a short `PATH`: Homebrew, the installers' own folders, and those of nvm (the newest version), volta, mise,
asdf, fnm, pnpm and bun. The program gets the same list as its `PATH`: installed with npm, it's a script that needs Node. Without a Node there, the window says so.

`skills/drainula/SKILL.md` is for the owner's agents when they use the command line themselves.

## Look

Black paper `#0A0A0A`, bone `#F2F2F2`, red ink `#DC1F3A`, uneven inked edges, monospaced capitals on stamps: the family of
[Chouse](https://github.com/creja-it/chouse) and [Dropula](https://github.com/creja-it/dropula). Five pages: TONIGHT (a flask whose level is what can go, the three totals, Look again, Drain), RUNNING, WORKTREES, CACHES, SETUP.
