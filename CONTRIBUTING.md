# Contributing

Small fixes can go straight to a pull request; for anything bigger, open an issue first.

You need macOS 15+ on Apple Silicon, the Xcode Command Line Tools and
[Blood](https://github.com/anomalyco/blood#get-started) 0.0.26.

```sh
blood pkg fetch && blood check && blood test && blood lint
scripts/bundle.sh
```

[docs/design.md](docs/design.md) is the contract between the parts, and [AGENTS.md](AGENTS.md) has the
house rules, for people too. The one that matters most: **never run a real `clean` to try something.**
Use a made-up home, as `scripts/try-clean.sh` does.

One change per pull request, with [Conventional Commits](https://www.conventionalcommits.org). If users
will notice it, add a line under "Unreleased" in [CHANGELOG.md](CHANGELOG.md).

Contributions are released under the [MIT License](LICENSE). The [Code of Conduct](CODE_OF_CONDUCT.md)
applies everywhere in the project.
