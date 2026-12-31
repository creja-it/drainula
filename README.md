<img src="assets/icon.png" width="120" alt="">

# Drainula

**It drinks what your coding agents leave behind.** A small Mac app, written in
[Blood](https://github.com/anomalyco/blood), that finds programs nobody is using any more, finished git
worktrees and heavy caches, says why each one can go, and removes only what you choose.

![The first page: 34.8 GB can go tonight, plus about 6 GB of memory](docs/images/tonight.png)

*Not released yet: there's nothing to download, but you can [build it](#install). The pictures show made-up projects.*

## What it finds

| | |
|---|---|
| **Left running** | Dev servers, MCP servers, build daemons, headless browsers and simulators that outlived whoever started them. They hold memory. |
| **Dead worktrees** | Git worktrees whose work is already on a remote or in a main branch. |
| **Heavy caches** | Xcode DerivedData, Gradle, npm, CocoaPods and their friends, build folders git ignores, and old versions of tools. |

![The worktrees page: what can go, what needs a look and what stays, each with its reason](docs/images/worktrees.png)

## Three verdicts

Every find has one, with the reason in plain words.

- **Can go:** nothing would be lost. Ticked for you.
- **Look first:** something needs your eyes, such as an `.env` file git ignores. You tick it, after reading why.
- **Stays:** something is using it, or work would be lost. It can't be ticked, not in the window and not from the command line.

In doubt it's never "Can go", and a question the Mac didn't answer is not a "no". Right before removing
anything, Drainula judges it all over again.

## What it never does

- Clean on its own. No schedules, no background helper: you press the button.
- Remove a worktree with commits that are only there, or with files you changed or added. Generated files don't count, and changed lockfiles are a "Look first".
- Force anything: no `git worktree remove --force`, no `SIGKILL`, no `sudo`.
- Go online. It has no network code and no telemetry.
- Print or keep the command lines of your programs, which can hold secrets.

What it removes is written down first. A removed worktree can be made again (`drainula restore`), with
what git had: not the ignored files. Caches don't come back from Drainula; the tools build or download them again.

## Install

From source, for now. You need macOS 15 or later on Apple Silicon, the Xcode Command Line Tools and
[Blood](https://github.com/anomalyco/blood#get-started) 0.0.26.

```sh
git clone https://github.com/creja-it/drainula && cd drainula
scripts/bundle.sh
open dist/Drainula.app
```

Drag `dist/Drainula.app` to Applications to keep it. The signature is ad hoc, which is fine for an app
you built yourself.

## Command line

The app carries the `drainula` command. To have it in your terminal (with `~/.local/bin` in your `PATH`):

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

On the Setup page, describe how you work ("keep my release worktrees, leave the Node servers alone for a
day") and your own `claude` or `codex` turns it into settings. It's sent what you wrote, the settings, and the
names, kinds and sizes of what was found, never command lines, and the window says so before asking.
It runs without tools and can never clean. You see every change and nothing is saved until you accept;
a change that protects less than before starts switched off.

All of this is optional: Drainula works fully without it.

## For coding agents

A [skill](skills/drainula/SKILL.md) tells an agent how to scan, ask you, and remove only what you chose.

```sh
mkdir -p ~/.claude/skills/drainula     # or ~/.codex/skills/drainula
cp /Applications/Drainula.app/Contents/Resources/SKILL.md ~/.claude/skills/drainula/
```

## Limits, honestly

- What git ignores in a worktree goes with it, apart from the files that make it "Look first". A file created in the instant between the last check and the removal goes too.
- Sizes can promise more than you get: files copied by cloning share their space and are counted once for each copy. Memory shared between programs is counted more than once, hence "about".
- It only sees projects in the folders it looks at (`look.folders`, plus the folders agents use), five levels deep. A project elsewhere doesn't count when judging whether a tool version is still needed.
- Old versions of tools are read from what your projects ask for. Only Gradle's can be "Can go", since Gradle downloads a missing one by itself; the others that no project asks for wait for a look.
- An app opened from the Finder has a short `PATH`. If git needs a helper from elsewhere (Git LFS, say), it may not get an answer there, and then the worktree stays.
- No uninstalling apps, no Docker volumes, nothing that needs `sudo`.

## Poo and Mole

Both are good, more mature than this, and may be what you want. What follows is from their READMEs as read on 31 December 2026.

**[Poo](https://github.com/morajabi/poo)** (MIT) is the closest: made for people who work with agents,
with an app, a CLI and an MCP server. **Choose it** if you want cleaning that happens by itself
(schedules, a low disk trigger, agent hooks), a signed download you can install today, far more kinds of
junk covered by editable rules, backups of uncommitted work before a worktree goes, or a CLI on Linux.

**[Mole](https://github.com/tw93/Mole)** (GPL-3.0, with a separate paid app) is a cleaner for the whole
Mac. **Choose it** if you want to uninstall apps and their leftovers, explore the disk, watch the system,
or run on Intel or an older macOS. Its `purge` removes build folders inside worktrees, not worktrees.

**Choose Drainula** if what piles up for you is what agents leave: you want programs left running to be
stopped and their memory back, not just disk, and you'd rather have it refuse than back up and remove.

## Uninstall

Before deleting anything else, decide about the commits Drainula set aside. For each worktree it removed,
it left a reference in that repository so that git wouldn't throw the commits away. `drainula history --json`
names the repositories; in each one:

```sh
git for-each-ref refs/drainula       # see them
git for-each-ref --format='delete %(refname)' refs/drainula | git update-ref --stdin
```

After that git may discard commits nothing else holds, and `restore` can't bring them back.

Then quit the app and remove it, the link and the skill if you added them, and its two folders:

```sh
rm -rf /Applications/Drainula.app
rm -f ~/.local/bin/drainula
rm -rf ~/.claude/skills/drainula ~/.codex/skills/drainula
rm -rf ~/.config/drainula                              # settings ($XDG_CONFIG_HOME/drainula if you set it)
rm -rf ~/Library/"Application Support"/Drainula        # history
```

Two things can be left elsewhere. A worktree whose repository was gone is in the Trash, named
`… (Drainula …)`. And if `clean` was killed in the middle of a worktree, git may name a `HEAD.lock` to delete by hand.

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
