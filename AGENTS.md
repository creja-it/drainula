# Drainula: instructions for agents

A macOS app and command line, in Blood 0.0.26, that frees disk and memory on machines where coding agents work.
Read [docs/design.md](docs/design.md) first: it's the contract between the parts.

## Commands

```sh
command -v blood >/dev/null || PATH="$HOME/.blood/bin:$PATH"
blood pkg fetch
blood check && blood test && blood lint
blood build drainula.main -o dist/drainula
scripts/try-scan.sh   # the real thing in a made-up home, on a Mac
scripts/try-clean.sh  # the same for clean, history and restore
```

`blood guide`, `blood guide std`, `blood guide traps` and `blood show NAME` answer questions about the language.
On a Mac shared with other work, run builds and tests under `crucible lock -- ...`.

## Rules

- **Never run a real clean on somebody's Mac.** Try it in a made-up home: `HOME="$(mktemp -d)"`, with repositories and processes you started yourself.
- `src/core` is pure: no `needs`, with tests beside it. CI checks it.
- In doubt the verdict is `Look`, never `Goes`. A question that couldn't be answered is not a "no".
- Programs are started with an argument list. Nothing found on disk is ever pasted into a shell string.
- No network, no telemetry, no `sudo`. Command lines of other programs may hold secrets: never print, log or send them.
- Comments say why, not what. Plain English, short sentences. No example taken from a real person's machine.
- Conventional Commits. No AI attribution in commits or pull requests.
