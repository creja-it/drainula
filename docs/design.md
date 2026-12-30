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

Not in 0.1: cleaning on its own, uninstalling apps, Docker volumes, anything that needs `sudo`.

## Parts

| Folder | What belongs there |
|---|---|
| `src/core` | Decisions. Reads what the system's tools printed, judges, edits the configuration. No effects, tested. |
| `src/mac` | Asks the Mac: runs `ps`, `lsof`, `launchctl`, `git`, `du`, `xcrun simctl`, `sqlite3`. |
| `src/app` | The command line. |
| `window` | The app's window, a package and a program of its own. It starts the command line and reads its answers. |

The window never judges and never deletes by itself. It runs `drainula scan --json` and `drainula clean`,
so people, scripts and agents all go through the same checks.

## What is running

A program is a find when all of these hold: its parent is `launchd` (pid 1); neither it nor its process
group is a job in `launchctl list`; and it's a known kind. A program with a living parent is somebody's.

| Kind | Verdict when old enough |
|---|---|
| `flutter run`/`attach`, headless browser, MCP server, code helper (tsserver, esbuild service, Dart analysis server), `log stream` | `goes` |
| Gradle and Kotlin daemons | `goes`, but `stays` while a build runs or Android Studio is open |
| Dev server (Next, Vite, Astro, Expo, `http.server`) | `look`: it may still serve a page |
| AI agent (claude, codex, gemini, opencode, cursor-agent) | `look`: it may be working on its own |
| Booted iOS simulator | `look`; `stays` while a build runs or something `flutter`/`xcodebuild` uses it |

Younger than `wait.program_hours`: `stays`. Working in a folder that doesn't exist any more: `goes`, except dev servers and agents, which are `look`.
The size is the resident memory of the program and everything it started. It counts shared memory more than once, so it's shown with `about`.
Never show the command line: only the kind and the folder it works in.

## Worktrees

Found by walking `look.folders` and the folders agents use (`~/.t3/worktrees`, `~/.codex/worktrees`, `~/.cursor/worktrees`,
those that exist), five levels deep, never into `node_modules`, `.git`, `build` and the like, then `git worktree list --porcelain`
of each repository found. A main checkout is never a find. A `.git` file that points into `/modules/` is a submodule, not a worktree.
Every git call runs with `GIT_OPTIONAL_LOCKS=0` and a time limit. Checked in this order; the first that holds decides:

1. `keep.folders` matches → `stays`
2. a program works inside it → `stays`
3. a T3 Code thread is using it (running, waiting, queued, or with a question pending in `~/.t3/userdata/statev2.sqlite`, opened read-only) → `stays`. The database exists but any query fails → `look`
4. locked with `git worktree lock` → `stays`
5. touched less than `wait.worktree_minutes` ago (the folder, its `.git`, its `logs/HEAD`) → `stays`
6. its repository is gone → `look`: git can't say what's inside
7. a rebase, merge, cherry-pick, revert or bisect is halfway → `stays`
8. commits no remote has, and not contained in a main branch (`origin/main`, `origin/master`, `origin/development`, `origin/dev`, `main`, `master`, `development`, `dev`) → `stays`, with how many
9. files changed or untracked that a build wouldn't write again → `stays`, with how many. An `.env` is somebody's; lockfiles, generated Dart, `build/`, `.dart_tool/`, `.next/`, `node_modules/` aren't
10. a question git couldn't answer → `look`
11. ignored files that look like somebody's (`.env*`, `*.p8`, `*.p12`, `*.jks`, `*.keystore`, `*.key`, `*.pem`, `*.sqlite*`, `*.db`) and differ from the same file in the main checkout → `look`
12. otherwise → `goes`

## Caches

`derived-data`, `gradle`, `coredevice`, `dart-server`, `npm`, `cocoapods`, `swiftpm`, `homebrew`, `playwright`, `chrome-model` go;
`pnpm`, `uv`, `huggingface` are `look`. `device-support`, `claude-versions` and `codex-versions` keep the newest (for device support, the newest
of each device model) and whatever is in use: one find per old version. `project-builds` are the `build`, `.dart_tool`, `.next` and `target` folders of the
projects in `look.folders`, one find per project over 50 MB; `stays` when a program works inside.
The app that owns a cache is open → `stays`. A build is running → caches builds use `stay`.
A cache that is a symlink (moved to another disk) is followed for its size, and emptied without removing the link.
Sizes come from `du -sk` with a time limit. One that couldn't be measured says so; it's never 0.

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
An edit that protects less than now (removes from `keep.*`, lowers `wait.*`) is known as such: `loosens`.

## Command line

```
drainula scan [--json]
drainula clean ID... [--dry-run] [--json]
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
| `size` | The size of `id`, in `bytes`. `why` is not empty when it couldn't be measured. |
| `warning` | Something that couldn't be checked, in `why`. |
| `done` | The end. Without it the scan was cut short. |

An `id` starts with its kind: `running:PID:START` (its start time, so that a reused pid is another id), `running:sim:UDID`, `worktree:PATH`, `cache:NAME` or `cache:NAME:PATH`.
Finds are told first and measured afterwards, those that can go before the others, so the window fills at once.

## Cleaning

`clean` takes ids and judges each one again, from nothing, right before touching it. What `stays` is refused, whoever asks.
It never takes a path that isn't an id the scan would give now.

- **Program:** `SIGTERM`, only if pid and start time still match. Never `SIGKILL`: after 10 seconds it says it's still there. A simulator: `xcrun simctl shutdown`.
- **Worktree:** the branch, the commit and the repository are written to the history first, then `git worktree remove`, with `--force` only when the changes are all generated files. An orphan is moved to the Trash.
- **Cache:** the folder is removed, never following a symlink inside it, never crossing into another volume.

`history` is `~/Library/Application Support/Drainula/history.jsonl`, one line per thing removed. `restore N` makes a worktree again
where it was, at its branch, or at its commit when the branch moved or is checked out elsewhere. It refuses a folder that exists.
Restoring brings back what git had: not the ignored files.

## Set up with an AI

The window can ask the owner's own `claude` or `codex` to turn a description of how they work into edits. It runs without tools, in an empty folder,
and must answer JSON. It's sent what the owner wrote, the configuration, and the names, kinds and sizes of the finds; never command lines. The window says so before asking.
The answer goes through the same checks as `config apply`. Each edit is a row with a switch; one that `loosens` starts off. Nothing is saved before Accept, and it can never clean.
The app works fully without it.

## Look

Black paper `#0A0A0A`, bone `#F2F2F2`, red ink `#DC1F3A`, uneven inked edges, monospaced capitals on stamps: the family of
[Chouse](https://github.com/creja-it/chouse) and [Dropula](https://github.com/creja-it/dropula). Five pages: TONIGHT (a flask whose level is what can go, the three totals, Look again, Drain), RUNNING, WORKTREES, CACHES, SETUP.
