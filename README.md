<img src="assets/icon.png" width="120" alt="">

# Drainula

**It drinks what your coding agents leave behind.** A small Mac app, written in
[Blood](https://github.com/anomalyco/blood), that finds programs nobody is using any more, finished git
worktrees and heavy caches, says why each one can go, and removes only what you choose.

![The first page: 33.5 GB can go tonight, plus about 6 GB of memory](docs/images/tonight.png)

```sh
brew install --cask creja-it/tap/drainula
```

Signed and notarized, for Apple Silicon. The pictures show made-up projects.

## What it finds

| | |
|---|---|
| **Left running** | Dev servers, MCP servers, build daemons, headless browsers and simulators that outlived whoever started them. They hold memory. |
| **Dead worktrees** | Git worktrees whose work is already on a remote or in a main branch. |
| **Heavy caches** | Xcode DerivedData, Gradle, npm, CocoaPods and their friends, and build folders git ignores. |
| **Old versions of tools** | The Node, Python, Rust, Flutter, Gradle, Android NDK, Blood, Claude Code and Codex versions that pile up after updates. |

![The worktrees page: what can go, what needs a look and what stays, each with its reason](docs/images/worktrees.png)

A size that could only be read in part is shown as "at least", and one that couldn't be read at all as unknown.

## Several versions of the same tool

Drainula looks at what your projects ask for (`.nvmrc`, `.python-version`, `rust-toolchain.toml`,
`gradle-wrapper.properties` and so on).

- **A version a project uses is never touched.** Neither is the newest one, a default, or one that a running program, an alias of the tool or a command in `~/.local/bin` leads to.
- **A version nothing asks for is proposed.** For Gradle it's "Can go": it downloads a missing one by itself. For Node, Python, Rust, Flutter, the NDK and Blood it's "Look first", for you to tick.
- Old copies of Claude Code and Codex can go; the newest and the one in use stay.

![The caches page: Xcode and Gradle caches, then old versions of Gradle, Rust and Node with their reasons](docs/images/caches.png)

## Three verdicts

Every find has one, with the reason in plain words.

- **Can go:** nothing would be lost. Ticked for you.
- **Look first:** something needs your eyes, such as an `.env` file git ignores. You tick it, after reading why.
- **Stays:** something is using it, or work would be lost. It can't be ticked, not in the window and not from the command line.

In doubt it's never "Can go", and a question the Mac didn't answer is not a "no". Right before removing
anything, Drainula judges it all over again. A worktree that went can be made again with **Bring back**, on the
Worktrees page.

While it works you see where it goes: a pipe bites each folder, and it empties into the flask.

![A drain going on: a cache empties through a test tube into the flask, and two things that couldn't go say why](docs/images/draining.png)

## What it never does

- Clean on its own. No schedules, no background helper: you press the button.
- Remove a worktree with commits that are only there, or with files you changed or added. Generated files don't count, and changed lockfiles are a "Look first".
- Force anything: no `git worktree remove --force`, no `SIGKILL`, no `sudo`.
- Go online. It has no network code and no telemetry.
- Print or keep the command lines of your programs, which can hold secrets.

What it removes is written down first. A removed worktree can be made again (`drainula restore`), with
what git had: not the ignored files. Caches don't come back from Drainula; the tools build or download them again.

## Install

```sh
brew install --cask creja-it/tap/drainula
```

Or download the app from the [latest release](https://github.com/creja-it/drainula/releases/latest) and drag it to Applications.
You need an Apple Silicon Mac. It's written for macOS 27 (see [limits](#limits-honestly)).

To build it yourself you also need the Xcode Command Line Tools and [Blood](https://github.com/anomalyco/blood#get-started) 0.0.26:

```sh
git clone https://github.com/creja-it/drainula && cd drainula
scripts/bundle.sh
open dist/Drainula.app
```

The signature of one you build is ad hoc, which is fine on your own Mac.

## Command line

The app carries the `drainula` command, and Homebrew puts it in your terminal. Without Homebrew (with `~/.local/bin` in your `PATH`):

```sh
ln -s /Applications/Drainula.app/Contents/MacOS/drainula ~/.local/bin/drainula
```

```sh
drainula scan                        # what could go, and why. Touches nothing
drainula clean ID... --dry-run       # what would happen
drainula clean ID...                 # remove these
drainula clean --looked ID "WHY"     # one that needs a look, with the reason you read
drainula history                     # what went
drainula restore 3                   # bring that worktree back
drainula config                      # every setting
```

Add `--json` for output a program can read. The window runs these same commands, so people, scripts and
agents all pass the same checks.

## Set it up by words

On the Setup page, say how you work ("keep everything of acme, and give old branches a week") and your own
**Claude Code** or **Codex** turns it into settings, on your own subscription. Drainula has no key, no account
and no network code: it starts a program that's already on your Mac and signed in.

![The Setup page: three changes proposed by Claude Code, each with a switch, and nothing saved yet](docs/images/setup.png)

- **Nothing is saved until you accept.** Each change has its own switch, one that protects less starts off, and **Undo** takes back what you accepted.
- **What is sent:** what you wrote (and your answer, if it asks something back), your settings with your home as `~`, the kind, name and size of at most 40 finds of each kind, and Drainula's instructions. The window says so before asking.
- **What isn't:** command lines, what is in your files, where a find is, or why it can go. The program adds what it always sends: Claude Code the empty folder it runs in, the system, the shell, the date and the model; **Codex your global `AGENTS.md`**, which it has no switch to leave out.
- **What it can do:** propose settings. It can't clean or tick anything. Claude Code starts with no tools. Codex has no single switch for that: its shell and the features that reach outside are turned off by name, and its sandbox is read-only.
- An app opened from the Finder has a short `PATH`, so Drainula also looks in the usual places, nvm's included. If the program needs Node and there's none, it says **NO NODE**.

All of this is optional: everything can be set by hand.

## For coding agents

A [skill](skills/drainula/SKILL.md) tells an agent how to scan, ask you, and remove only what you chose.

```sh
mkdir -p ~/.claude/skills/drainula     # or ~/.codex/skills/drainula
cp /Applications/Drainula.app/Contents/Resources/SKILL.md ~/.claude/skills/drainula/
```

## Speed

Measured on one Mac with 3.7 million files in the folders Drainula looks at: a full look takes about
22 seconds (47 s of CPU time), the engine uses 12.6 MB of memory, and the window opens in about 0.2 s and
idles at 0.1% CPU. Your Mac and your folders will give other numbers.

## Limits, honestly

**Not tried yet**

- It's written for macOS 27 on Apple Silicon. The build asks for macOS 15 or later, but it has never run on an older one, or on Intel.
- Stopping real simulators, projects on network disks and the permission to use the Trash haven't been tried on a real setup.
- Codex has never been tried with a real answer.

**By design, or not solved**

- **What git ignores in a worktree goes with it, and doesn't come back.** Files that look like secrets or databases make it "Look first", so that you know before you tick it: they aren't spared. One created between the last check and the removal is lost without a word.
- Sizes can promise more than you get: files copied by cloning share their space and are counted once for each copy. Memory shared between programs is counted more than once, hence "about".
- It only sees projects in the folders it looks at (`look.folders`, plus the folders agents use), five levels deep. A project elsewhere can't keep a version of a tool.
- What projects ask for is read Drainula's own way, not each tool's, which is why most unused versions wait for a look.
- An app opened from the Finder has a short `PATH`. If git needs a helper from elsewhere (Git LFS, say), it may not get an answer there, and then the worktree stays.
- No uninstalling apps, no Docker volumes, nothing that needs `sudo`.

## Poo and Mole

Both are good, more mature than this, and may be what you want. What follows is from their READMEs as read on 31 December 2026.

**[Poo](https://github.com/morajabi/poo)** (MIT) is the closest: made for people who work with agents,
with an app, a CLI and an MCP server. **Choose it** if you want cleaning that happens by itself
(schedules, a low disk trigger, agent hooks), far more kinds of
junk covered by editable rules, backups of uncommitted work before a worktree goes, or a CLI on Linux.

**[Mole](https://github.com/tw93/Mole)** (GPL-3.0, with a separate paid app) is a cleaner for the whole
Mac. **Choose it** if you want to uninstall apps and their leftovers, explore the disk, watch the system,
or run on Intel or an older macOS. Its `purge` removes build folders inside worktrees, not worktrees.

**Choose Drainula** if what piles up for you is what agents leave: you want programs left running to be
stopped and their memory back, not just disk, and you'd rather have it refuse than back up and remove.

## Uninstall

**1. The commits set aside.** For each worktree it removed, Drainula left references in that repository, so
that git wouldn't throw the commits away. `drainula history --json` names the repositories (`repository`).
Do this before deleting the history. In each repository:

```sh
git for-each-ref refs/drainula       # see them
git for-each-ref --format='delete %(refname)' refs/drainula | git update-ref --stdin
```

After that git may discard commits nothing else holds, and `restore` can't bring them back.

**2. The app and its files.** Quit it, then:

```sh
rm -rf /Applications/Drainula.app                       # or: brew uninstall --cask drainula
rm -f ~/.local/bin/drainula                             # if you linked the command
rm -rf ~/.claude/skills/drainula ~/.codex/skills/drainula   # if you copied the skill
rm -rf ~/.config/drainula                               # settings ($XDG_CONFIG_HOME/drainula if you set it)
rm -rf ~/Library/"Application Support"/Drainula         # history.jsonl
```

While it runs, the window keeps what it reads in a `drainula.*` folder of `$TMPDIR` (with a question for the
AI, too) and removes it when it closes. `drainula-halfway` holds two numbers when it's closed during a drain,
until it opens again. A window that was killed leaves them there: `ls -d "${TMPDIR:-/tmp}"/drainula*` shows what
there is, and macOS clears that folder by itself in time.

**3. What can be elsewhere.**

- A worktree whose repository was gone is in the Trash, named `… (Drainula …)`.
- If `clean` was killed in the middle of a worktree, git's folder for it keeps a `HEAD.lock` (or `reftable/tables.list.lock`): Drainula and git name the file, and you delete it by hand.
- Worktrees you brought back stay: they're yours.

## Build

```sh
blood pkg fetch && blood check && blood test && blood lint
scripts/bundle.sh       # dist/Drainula.app
scripts/icon.sh         # the icon again
scripts/shots.sh        # the pictures of this page, from made-up data
```

[docs/design.md](docs/design.md) says how it works. The inked look comes from
[Chouse](https://github.com/creja-it/chouse) and [Dropula](https://github.com/creja-it/dropula).

MIT.
