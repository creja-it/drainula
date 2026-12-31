"""The versions of tools in made-up homes, scanned for real. scripts/try-scan.sh starts this.

Each home differs in what can't be read or is set, and they're scanned at the same time.
Usage: try-versions.py DRAINULA TEMPORARY_FOLDER
"""
import json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

from dead_disk import dead_disk

BIN, T = sys.argv[1:]
checks, bad = 0, 0
ARM = "-aarch64-apple-darwin"


def check(ok, what):
    global checks, bad
    checks += 1
    if not ok:
        bad += 1
        print("FAIL", what.replace(T, ""))


def write(path, text="x\n", mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def link(to, at):
    os.makedirs(os.path.dirname(at), exist_ok=True)
    os.symlink(to, at)


def git(where, *args):
    subprocess.run(["git", "-C", where, *args], check=True, capture_output=True)


# Version, verdict and part of the reason. What isn't in here must not be a find.
UNUSED = "No project in the folders Drainula looks at uses it"
WANTED = {
    "blood": (".blood/toolchains", {
        "v0.0.1": ("look", "Blood asks before"), "v0.0.2": ("stays", "Used by app"), "v0.0.3": ("stays", "the default"), "v0.0.10": ("stays", "the newest"),
    }),
    "gradle": (".gradle/wrapper/dists", {
        "gradle-7.0-bin": ("goes", UNUSED), "gradle-8.0-all": ("goes", UNUSED), "gradle-8.0-bin": ("stays", "Used by app"), "gradle-7.1-bin": ("look", "The link mine"),
        "gradle-7.2-bin": ("stays", "A program is using it"), "gradle-7.3-bin": ("stays", "Used by app"), "gradle-7.4-bin": ("stays", "Used by android"), "gradle-9.10-all": ("stays", "newer for certain"), "gradle-9.9-all": ("goes", UNUSED),
        # Which of them came first only people know.
        "gradle-9.10-rc-1-all": ("stays", "newer for certain"), "gradle-9.10-milestone-2-all": ("stays", "newer for certain"), "gradle-6.0-custom-bin": ("stays", "newer for certain"),
    }),
    "flutter": ("fvm/versions", {
        "3.0.0": ("look", UNUSED), "3.1.0": ("stays", "Used by app and 1 more"), "3.2.0": ("stays", "Used by app"), "beta": ("stays", "Used by app"), "3.3.0": ("stays", "the default"),
        "stable": ("stays", "newer for certain"), "3.10.0": ("stays", "the newest"),
    }),
    "node": (".nvm/versions/node", {
        "v20.1.0": ("look", "3 npm packages installed in it would go with it"), "v18.5.0": ("stays", "Used by web"), "v18.1.0": ("look", UNUSED), "v16.3.0": ("stays", "Used by app"), "v14.1.0": ("stays", "Used by web"),
        "v22.1.0": ("stays", "the default"), "v22.2.0": ("stays", "the default"), "v21.1.0": ("stays", "The alias work"), "v17.1.0": ("stays", "Used by above"), "v25.0.0": ("stays", "the newest"),
    }),
    "node ": (".local/share/fnm/node-versions", {"v19.0.0": ("look", UNUSED), "v19.1.0": ("stays", "the default"), "v19.2.0": ("stays", "The alias old"), "v23.0.0": ("stays", "the newest")}),
    "python": (".local/share/uv/python", {
        "cpython-3.10.1-macos-aarch64-none": ("look", "Environments and programs elsewhere"), "cpython-3.11.2-macos-aarch64-none": ("stays", "Used by web"), "cpython-3.12.3-macos-aarch64-none": ("stays", "ruff is built on it"),
        "cpython-3.9.9-macos-aarch64-none": ("stays", "The command python3.9 leads to it"), "cpython-3.13.1-macos-aarch64-none": ("stays", "Used by web"), "cpython-3.14.0-macos-aarch64-none": ("stays", "newer for certain"), "cpython-3.10.1-macos-x86_64-none": ("stays", "the newest"),
        "pypy-3.13.1-macos-aarch64-none": ("stays", "the newest"), "pypy-3.11.1-macos-aarch64-none": ("look", UNUSED), "cpython-3.14.0rc1-macos-aarch64-none": ("stays", "newer for certain"),
    }),
    "python ": (".pyenv/versions", {"3.8.1": ("stays", "the default"), "3.7.1": ("stays", "Used by app"), "3.6.1": ("look", UNUSED), "3.6.0": ("stays", "Used by web"), "3.9.0": ("stays", "the newest"), "pypy3.10-7.3.16": ("stays", "Used by exact"), "pypy3.10-7.3.17": ("stays", "newer for certain"), "3.5.0rc1": ("stays", "Used by exact")}),
    "rust": (".rustup/toolchains", {
        "1.70.0" + ARM: ("look", "rustup"), "1.71.0" + ARM: ("stays", "Used by old thing"), "1.72.1" + ARM: ("stays", "Used by app"), "stable" + ARM: ("stays", "the default"), "nightly" + ARM: ("stays", "newer for certain"),
        "nightly-2026-01-01" + ARM: ("stays", "newer for certain"), "nightly-2026-02-01" + ARM: ("stays", "newer for certain"), "1.80.0" + ARM: ("stays", "the newest"), "mine": ("stays", "newer for certain"), "1.60" + ARM: ("stays", "Used by exact"), "1.60.0-x86_64-apple-darwin": ("stays", "the newest"),
    }),
    "ndk": ("Library/Android/sdk/ndk", {"25.0.1": ("stays", "Used by app"), "26.0.1": ("look", "Gradle or Flutter may choose one"), "27.0.1": ("stays", "the newest")}),
}
SIGN = {"blood": "blood", "flutter": "bin/flutter", "node": "bin/node", "node ": "installation/bin/node", "python": "bin/python3", "python ": "bin/python3", "rust": "bin/rustc", "ndk": "source.properties", "gradle": "x/lib/a.jar"}


def make(name):
    h = f"{T}/versions-{name}/home"
    dev = f"{h}/Developer"
    app, web = f"{dev}/app", f"{dev}/group/web"
    for tool, (folder, versions) in WANTED.items():
        for v in versions:
            write(f"{h}/{folder}/{v}/{SIGN[tool]}")
    for d in (app, web):
        os.makedirs(d)
        git(d, "init", "-q")
        git(d, "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-q", "--allow-empty", "-m", "one")

    wrapper = lambda v: f"distributionBase=GRADLE_USER_HOME\ndistributionUrl=https\\://services.gradle.org/distributions/{v}.zip\n"
    write(f"{app}/workspace.blood", 'Workspace {\n    // toolchain: "0.0.1"\n    toolchain: "0.0.2"\n}\n')
    write(f"{h}/.blood/toolchains/.install-0.0.1.lock")
    link("toolchains/v0.0.3", f"{h}/.blood/default")

    write(f"{app}/android/gradle/wrapper/gradle-wrapper.properties", wrapper("gradle-8.0-bin"))
    write(f"{app}/android/app/build.gradle.kts", 'android {\n    ndkVersion = "25.0.1"\n}\n')
    # As deep as a walk goes, and not in a repository.
    write(f"{dev}/a/b/c/d/android/gradle/wrapper/gradle-wrapper.properties", wrapper("gradle-7.4-bin"))
    link("gradle-7.1-bin", f"{h}/.gradle/wrapper/dists/mine")
    write(f"{h}/.gradle/wrapper/dists/CACHEDIR.TAG")
    # Known to git, and in no folder that is looked at.
    git(app, "worktree", "add", "-q", f"{h}/elsewhere/far", "-b", "far")
    write(f"{h}/elsewhere/far/gradle/wrapper/gradle-wrapper.properties", wrapper("gradle-7.3-bin"))

    write(f"{app}/.fvmrc", '{"flutter": "3.1.0", "flavors": {"next": "beta"}}')
    write(f"{web}/.fvmrc", '{"flutter": "3.1.0"}')
    git(app, "worktree", "add", "-q", f"{h}/.t3/worktrees/app/one", "-b", "one")
    write(f"{h}/.t3/worktrees/app/one/.fvm/fvm_config.json", '{"flutterSdkVersion": "3.2.0"}')
    link(f"{h}/fvm/versions/3.3.0", f"{h}/fvm/default")
    # Folders of forks, or a download left halfway.
    write(f"{h}/fvm/versions/somebody/3.1.0/bin/flutter")

    # Through two aliases, and to any 22: which one it means depends on the day.
    write(f"{h}/.nvm/alias/default", "mine\n")
    write(f"{h}/.nvm/alias/mine", "lts/jod\n")
    write(f"{h}/.nvm/alias/lts/jod", "v22.2.0\n")
    write(f"{h}/.nvm/alias/work", "21\n")
    link(f"{h}/.local/share/fnm/node-versions/v19.1.0/installation", f"{h}/.local/share/fnm/aliases/default")
    link(f"{h}/.local/share/fnm/node-versions/v19.2.0/installation", f"{h}/.local/share/fnm/aliases/old")
    # Above the folder that is looked at, and below the home.
    write(f"{h}/above/.nvmrc", "17\n")
    write(f"{h}/above/deep/look/x")
    write(f"{h}/.config/drainula/config.toml", '[look]\nfolders = ["~/Developer", "~/above/deep/look"]\n')
    write(f"{dev}/exact/.python-version", "pypy3.10-7.3.16\n3.5.0rc1\n")
    write(f"{dev}/exact/rust-toolchain", "1.60" + ARM + "\n")
    for p in ("npm", "corepack", "one", "@some/two", "@some/three"):
        os.makedirs(f"{h}/.nvm/versions/node/v20.1.0/lib/node_modules/{p}")
    write(f"{app}/.nvmrc", "lts/gallium # until spring\n")
    write(f"{web}/package.json", '{"engines": {"node": "^18.2 || 12.x"}, "volta": {"node": "14.1.0"}}')
    write(f"{web}/node_modules/x/package.json", '{"engines": {"node": "*"}}')

    uv, pyenv = f"{h}/.local/share/uv", f"{h}/.pyenv"
    link(f"{uv}/python/cpython-3.11.2-macos-aarch64-none", f"{uv}/python/cpython-3.11-macos-aarch64-none")
    write(f"{web}/.venv/pyvenv.cfg", f"home = {uv}/python/cpython-3.11-macos-aarch64-none/bin\nversion_info = 3.11.2\n")
    write(f"{uv}/tools/ruff/pyvenv.cfg", f"home = {uv}/python/cpython-3.12.3-macos-aarch64-none/bin\n")
    link(f"{uv}/python/cpython-3.9.9-macos-aarch64-none/bin/python3", f"{h}/.local/bin/python3.9")
    write(f"{web}/pyproject.toml", '[project]\nname = "web"\nrequires-python = ">=3.13,<3.14"\n')
    write(f"{pyenv}/version", "3.8.1\nsystem\n")
    write(f"{app}/.python-version", "3.7\n")
    write(f"{pyenv}/versions/3.6.0/envs/an-env/bin/python3")
    link(f"{pyenv}/versions/3.6.0/envs/an-env", f"{pyenv}/versions/an-env")
    write(f"{web}/.python-version", "an-env\n")

    write(f"{h}/.rustup/settings.toml", f'default_toolchain = "stable{ARM}"\nversion = "12"\n\n[overrides]\n"/w/old thing" = "1.71.0{ARM}"\n')
    write(f"{app}/rust-toolchain.toml", '[toolchain]\nchannel = "1.72"\n')
    link("/opt/somewhere/rust", f"{h}/.rustup/toolchains/linked")
    return h


def scan(name, h, path="", more={}):
    """`path` goes before the rest of the PATH."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "XDG_CONFIG_HOME"}
    r = subprocess.run([BIN, "scan", "--json"], env={**env, **more, "HOME": h, "PATH": f"{path}{T}/versions-shims:{env['PATH']}"}, capture_output=True, text=True, cwd="/", stdin=subprocess.DEVNULL, timeout=100)
    lines = [json.loads(x) for x in r.stdout.splitlines()]
    check(r.returncode == 0 and lines[-1]["t"] == "done", f"{name}: ends with done")
    found = {l["id"]: l for l in lines if l["t"] == "found" and l["id"].split(":")[1] in {f"{t.strip()}-versions" for t in WANTED}}
    ids = {f"cache:{tool.strip()}-versions:{h}/{folder}/{v}" for tool, (folder, versions) in WANTED.items() for v in versions}
    check(set(found) == ids, f"{name}: one find per version, not {sorted(set(found) ^ ids)}")
    check(all(l["kind"] == "cache" and l["id"].endswith(":" + l["place"]) for l in found.values()), f"{name}: the id has the folder")
    return lambda tool, v: found.get(f"cache:{tool.strip()}-versions:{h}/{WANTED[tool][0]}/{v}", {"verdict": "nothing", "why": ""})


def expect(name, get, changed={}):
    """As in WANTED, but for what `changed` says of a tool's versions that have a verdict there."""
    for tool, (_, versions) in WANTED.items():
        for v, (verdict, why) in versions.items():
            if verdict in changed.get(tool, {}):
                verdict, why = changed[tool][verdict]
            l = get(tool, v)
            check(l["verdict"] == verdict and why in l["why"], f"{name}: {tool} {v}: wanted {verdict} {why!r}, got {l['verdict']}: {l['why']}")


# Only launchd, drainula and what is started here: a build of somebody else's on this Mac would count.
write(f"{T}/versions-shims/ps", f'#!/bin/bash\n/bin/ps "$@" | awk \'$1 == 1 || index($0, "{T}") || index($0, "{BIN}")\'\n', 0o755)
write(f"{T}/versions-broken/lsof", "#!/bin/bash\nexit 1\n", 0o755)
homes = {n: make(n) for n in ("plain", "unclear", "shut", "set", "no-lsof", "asked", "bin", "tools", "dead", "agents", "looks", "bare", "away", "away too", "main", "aliases", "path", "twice", "network")}

# Everything that can't be read: in each home one thing, and what the finds must then say.
SHUT = {"shut": "Developer/shut", "bin": ".local/bin", "tools": ".local/share/uv/tools", "agents": ".t3/worktrees", "looks": "above/deep"}
for n, folder in SHUT.items():
    os.makedirs(f"{homes[n]}/{folder}", exist_ok=True)
os.unlink(f"{homes['dead']}/.blood/default")
link("toolchains/v0.0.99", f"{homes['dead']}/.blood/default")
link("/Volumes/not connected/x", f"{homes['dead']}/Projects")
write(f"{homes['dead']}/.config/drainula/config.toml", '[look]\nfolders = ["~/Developer", "~/Projects", "~/not there"]\n')
write(f"{homes['dead']}/.nvm/alias/round", "again\n")
write(f"{homes['dead']}/.nvm/alias/again", "round\n")

h = homes["unclear"]
write(f"{h}/Developer/group/web/gradle/wrapper/gradle-wrapper.properties", "distributionUrl=${url}\n")
os.chmod(f"{h}/Developer/app/rust-toolchain.toml", 0)
write(f"{h}/Developer/app/ios/.nvmrc", "whatever\n")
write(f"{h}/Developer/group/web/build.gradle", "android { ndkVersion flutter.ndkVersion }\n")
unclear = lambda who: ("look", who + " for a version Drainula can't make out")
write(f"{homes['shut']}/Developer/shut/x/y")
for n, folder in SHUT.items():
    # Of the agents' worktrees the folder around them, as for one of `look.folders`.
    SHUT[n] = os.path.dirname(folder) if n == "agents" else folder
    os.chmod(f"{homes[n]}/{SHUT[n]}", 0)
h = homes["set"]
write(f"{h}/.config/drainula/config.toml", '[look]\nfolders = ["~/Developer", "~/above/deep/look"]\n[keep]\ncaches = ["gradle-versions"]\n')
# uv's own choice moves with the folder of settings; the one left in the usual place says nothing.
write(f"{h}/xdg/uv/.python-version", "3.10\n")
write(f"{h}/.config/uv/.python-version", "3.11\n")
write(f"{h}/xdg/drainula/config.toml", '[look]\nfolders = ["~/Developer", "~/above/deep/look"]\n[keep]\ncaches = ["gradle-versions"]\n')
# The same project asks for more, and so does the home folder itself.
write(f"{homes['asked']}/Developer/group/web/gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https\\://example.com/gradle-7.0-bin.zip\n")
write(f"{homes['asked']}/.nvmrc", "20\n")
# A home for each request that says less than it seems.
ODD = {"18-20": ".nvmrc", "20|22": ".nvmrc", "20-web": ".node-version", "": ".nvmrc", "nobody-knows": ".python-version", "3.10-web": ".python-version"}
for n, (text, file) in enumerate(ODD.items()):
    homes[f"odd{n}"] = make(f"odd{n}")
    write(f"{homes[f'odd{n}']}/Developer/odd/{file}", text + "\n")
homes["engines"] = make("engines")
write(f"{homes['engines']}/Developer/odd/package.json", '{"engines": {"node": ""}}')
homes["dollar"] = make("dollar")
write(f"{homes['dollar']}/Developer/odd/gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https\\://example.com/gradle-${v}-bin.zip\n")

# Nobody ever chose a default.
h = homes["bare"]
for d in (".blood/default", "fvm/default"):
    os.unlink(f"{h}/{d}")
# The agents' worktrees are on a disk that isn't connected, or all that is an agent's is.
shutil.rmtree(f"{homes['away']}/.t3/worktrees")
link("/Volumes/not connected/w", f"{homes['away']}/.t3/worktrees")
link("/Volumes/not connected/codex", f"{homes['away too']}/.codex")
# A main checkout that is in no folder that is looked at, known by its worktree and not the same.
h = homes["main"]
git(h, "clone", "-q", f"{h}/Developer/app", f"{h}/work/main")
git(f"{h}/work/main", "worktree", "add", "-q", f"{h}/.t3/worktrees/main/x", "-b", "x")
write(f"{h}/work/main/android/gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https\\://example.com/gradle-7.0-bin.zip\n")
# Names kept with the other settings of who wrote them: one, and a folder of them.
h = homes["aliases"]
write(f"{h}/dotfiles/one", "20\n")
write(f"{h}/dotfiles/more/old", "18.1\n")
link(f"{h}/dotfiles/one", f"{h}/.nvm/alias/one")
link(f"{h}/dotfiles/more", f"{h}/.nvm/alias/more")
# In a shell, as it is and through a link.
h = homes["path"]
link(f"{h}/.pyenv/versions/3.6.1", f"{h}/shell")
# The same versions in two places, each with a default.
h = homes["twice"]
link("../.local/share/fnm/node-versions", f"{h}/.fnm/node-versions")
link(f"{h}/.fnm/node-versions/v19.0.0/installation", f"{h}/.fnm/aliases/default")
h, net = homes["network"], f"{T}/versions-net"
for at in (".codex/worktrees", ".fnm/node-versions", ".local/bin/far", ".nvm/alias/far"):
    link(f"{net}/{at}", f"{h}/{at}")
os.unlink(f"{h}/fvm/default")
link(f"{net}/flutter", f"{h}/fvm/default")

programs = []
for h in homes.values():
    # Gradle runs on a Java from elsewhere: only its command line says which Gradle it is.
    jar = f"{h}/.gradle/wrapper/dists/gradle-7.2-bin/x/lib/a.jar"
    programs.append(subprocess.Popen(["/usr/bin/tail", "-f", jar], stdout=subprocess.DEVNULL, cwd="/"))
try:
    # `lsof` itself waits for a dead disk, and that isn't what is tried here.
    paths = {"no-lsof": f"{T}/versions-broken:", "network": f"{T}/versions-broken:", "path": f"{homes['path']}/.nvm/versions/node/v18.1.0/bin:{homes['path']}/shell/bin:"}
    def one(n):
        return scan(n, homes[n], paths.get(n, ""), {"XDG_CONFIG_HOME": f"{homes[n]}/xdg"} if n == "set" else {})
    def network():
        with dead_disk(net):
            began = time.time()
            get = one("network")
            check(time.time() - began < 50, "network: a disk that doesn't answer doesn't keep it waiting")
            return get
    with ThreadPoolExecutor(4) as pool:
        jobs = {n: pool.submit(network) if n == "network" else pool.submit(one, n) for n in ["network", *(n for n in homes if n != "network")]}
        got = {n: j.result() for n, j in jobs.items()}
finally:
    for p in programs:
        p.kill()
        p.wait()

expect("plain", got["plain"])
g = got["unclear"]
for tool, v, who in [("gradle", "gradle-7.0-bin", "web asks"), ("node", "v18.1.0", "app asks"), ("ndk", "26.0.1", "web asks")]:
    l = g(tool, v)
    check(l["verdict"] == "look" and unclear(who)[1] in l["why"], f"unclear: {tool} {v}: {l['verdict']}: {l['why']}")
l = g("rust", "1.70.0" + ARM)
check(l["verdict"] == "look" and "A file of app couldn't be read" in l["why"], f"unclear: a closed file: {l}")
check(not any(g("gradle", v)["verdict"] == "goes" for v in WANTED["gradle"][1]), "unclear: nothing goes")
check(all(g(t, v)["verdict"] == "stays" for t, (_, vs) in WANTED.items() for v, w in vs.items() if w[0] == "stays" and not (t, v) == ("rust", "1.72.1" + ARM)), "unclear: what is used still stays")
closed = ("look", "1 folder couldn't be read")
expect("shut", got["shut"], {t: {"goes": closed, "look": closed} for t in WANTED})
for n in ("agents", "looks", "away", "away too", "network"):
    # What only a folder nobody could read asks for isn't told to be used.
    check(not any(got[n]("gradle", v)["verdict"] == "goes" for v in WANTED["gradle"][1]), f"{n}: nothing goes")
    check("couldn't be read" in got[n]("gradle", "gradle-7.0-bin")["why"], f"{n}: says why: {got[n]('gradle', 'gradle-7.0-bin')}")
check(not any(got["bin"]("gradle", v)["verdict"] == "goes" for v in WANTED["gradle"][1]), "bin: a command may lead to any of them")
l = got["tools"]("python", "cpython-3.10.1-macos-aarch64-none")
check(l["verdict"] == "look" and "uv's tools" in l["why"], f"tools: {l}")
check("The default asks for a version Drainula can't make out" in got["dead"]("blood", "v0.0.1")["why"], f"dead: a default that leads nowhere: {got['dead']('blood', 'v0.0.1')}")
check("1 folder couldn't be read" in got["dead"]("gradle", "gradle-7.0-bin")["why"], f"dead: a folder on a disk that isn't connected: {got['dead']('gradle', 'gradle-7.0-bin')}")
check("The alias again and 1 more ask for a version" in got["dead"]("node", "v20.1.0")["why"], f"dead: aliases that go round: {got['dead']('node', 'v20.1.0')}")
for n, (text, file) in enumerate(ODD.items()):
    l = got[f"odd{n}"](*(("python", "cpython-3.10.1-macos-aarch64-none") if "python" in file else ("node", "v20.1.0")))
    check(l["verdict"] == "look" and "odd asks for a version" in l["why"], f"odd: {text!r}: {l['verdict']}: {l['why']}")
check("odd asks for a version" in got["engines"]("node", "v20.1.0")["why"], "odd: engines")
check("odd asks for a version" in got["dollar"]("gradle", "gradle-7.0-bin")["why"], "odd: a wrapper's address")
g = got["set"]
check(all(g("gradle", v)["verdict"] == "stays" and "configuration" in g("gradle", v)["why"] for v in WANTED["gradle"][1]), "set: the configuration keeps Gradle's")
l = g("python", "cpython-3.10.1-macos-aarch64-none")
check(l["verdict"] == "stays" and "default" in l["why"], f"set: uv's own choice: {l}")
# What nobody chose isn't a request.
for tool, (_, versions) in WANTED.items():
    for v, (verdict, why) in versions.items():
        chosen = (tool, v) in (("blood", "v0.0.3"), ("flutter", "3.3.0"))
        l = got["bare"](tool, v)
        check(l["verdict"] == ("look" if chosen else verdict) and (UNUSED if chosen else why) in l["why"] and "make out" not in l["why"], f"bare: {tool} {v}: {l}")
l = got["main"]("gradle", "gradle-7.0-bin")
check(l["why"] == "Used by main", f"main: a checkout known only by its worktree: {l}")
for v, name in (("v20.1.0", "one"), ("v18.1.0", "more/old")):
    l = got["aliases"]("node", v)
    check(l["verdict"] == "stays" and l["why"] == f"The alias {name} may mean it", f"aliases: {name}: {l}")
for tool, v in (("node", "v18.1.0"), ("python ", "3.6.1")):
    l = got["path"](tool, v)
    check(l["verdict"] == "stays" and l["why"] == "It's on your PATH", f"path: {l}")
l = got["twice"]("node ", "v19.0.0")
check(l["verdict"] == "stays" and "default" in l["why"], f"twice: the default of the second place: {l}")
check(got["twice"]("node ", "v19.1.0")["verdict"] == "stays", "twice: and of the first")
l = got["network"]("node", "v20.1.0")
check(l["verdict"] == "look" and "An alias in ~/.nvm/alias couldn't be read" in l["why"] and "The command far couldn't be read" in l["why"], f"network: {l}")
check("The default couldn't be read" in got["network"]("flutter", "3.0.0")["why"], f"network: {got['network']('flutter', '3.0.0')}")
g = got["no-lsof"]
check(g("gradle", "gradle-7.0-bin")["verdict"] == "look" and g("gradle", "gradle-8.0-bin")["verdict"] == "stays", "no-lsof: what would go is only a look")
g = got["asked"]
check(g("gradle", "gradle-7.0-bin")["why"] == "Used by web" and g("node", "v20.1.0")["why"] == "Used by your home folder", "asked: the project and the home folder")
for n, folder in SHUT.items():
    os.chmod(f"{homes[n]}/{folder}", 0o755)
print(f"versions: {checks} checks, {bad} failed")
sys.exit(1 if bad else 0)
