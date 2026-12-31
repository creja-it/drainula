"""The versions of tools in made-up homes, scanned for real. scripts/try-scan.sh starts this.

Each home differs in what can't be read or is set, and they're scanned at the same time.
Usage: try-versions.py DRAINULA TEMPORARY_FOLDER
"""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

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
        "gradle-7.0-bin": ("goes", UNUSED), "gradle-8.0-all": ("goes", UNUSED), "gradle-8.0-bin": ("stays", "Used by app"), "gradle-7.1-bin": ("look", "the link mine"),
        "gradle-7.2-bin": ("stays", "A program is using it"), "gradle-7.3-bin": ("stays", "Used by app"), "gradle-7.4-bin": ("stays", "Used by android"), "gradle-9.10-all": ("stays", "the newest"), "gradle-9.9-all": ("goes", UNUSED),
    }),
    "flutter": ("fvm/versions", {
        "3.0.0": ("look", UNUSED), "3.1.0": ("stays", "Used by app and 1 more"), "3.2.0": ("stays", "Used by app"), "beta": ("stays", "Used by app"), "3.3.0": ("stays", "the default"),
        "stable": ("look", "doesn't say whether it's old"), "3.10.0": ("stays", "the newest"),
    }),
    "node": (".nvm/versions/node", {
        "v20.1.0": ("look", "3 npm packages installed in it would go with it"), "v18.5.0": ("stays", "Used by web"), "v18.1.0": ("look", UNUSED), "v16.3.0": ("stays", "Used by app"), "v14.1.0": ("stays", "Used by web"),
        "v22.1.0": ("look", UNUSED), "v22.2.0": ("stays", "the default"), "v25.0.0": ("stays", "the newest"),
    }),
    "node ": (".local/share/fnm/node-versions", {"v19.0.0": ("look", UNUSED), "v19.1.0": ("stays", "the default"), "v23.0.0": ("stays", "the newest")}),
    "python": (".local/share/uv/python", {
        "cpython-3.10.1-macos-aarch64-none": ("look", "Environments and programs elsewhere"), "cpython-3.11.2-macos-aarch64-none": ("stays", "Used by web"), "cpython-3.12.3-macos-aarch64-none": ("stays", "ruff is built on it"),
        "cpython-3.9.9-macos-aarch64-none": ("stays", "The command python3.9 leads to it"), "cpython-3.13.1-macos-aarch64-none": ("stays", "Used by web"), "cpython-3.14.0-macos-aarch64-none": ("stays", "the newest"),
    }),
    "python ": (".pyenv/versions", {"3.8.1": ("stays", "the default"), "3.7.1": ("stays", "Used by app"), "3.6.1": ("look", UNUSED), "3.6.0": ("stays", "Used by web"), "3.9.0": ("stays", "the newest")}),
    "rust": (".rustup/toolchains", {
        "1.70.0" + ARM: ("goes", "rustup downloads it again"), "1.71.0" + ARM: ("stays", "Used by old thing"), "1.72.1" + ARM: ("stays", "Used by app"), "stable" + ARM: ("stays", "the default"), "nightly" + ARM: ("look", "doesn't say whether it's old"),
        "nightly-2026-01-01" + ARM: ("goes", UNUSED), "nightly-2026-02-01" + ARM: ("stays", "the newest"), "1.80.0" + ARM: ("stays", "the newest"), "mine": ("look", "doesn't say whether it's old"),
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

    write(f"{h}/.nvm/alias/default", "22\n")
    link(f"{h}/.local/share/fnm/node-versions/v19.1.0/installation", f"{h}/.local/share/fnm/aliases/default")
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


def scan(name, h, path=""):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "XDG_CONFIG_HOME"}
    r = subprocess.run([BIN, "scan", "--json"], env={**env, "HOME": h, "PATH": f"{path}{T}/versions-shims:{env['PATH']}"}, capture_output=True, text=True, cwd="/", stdin=subprocess.DEVNULL)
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
homes = {n: make(n) for n in ("plain", "unclear", "shut", "set", "no-lsof", "asked")}

h = homes["unclear"]
write(f"{h}/Developer/group/web/gradle/wrapper/gradle-wrapper.properties", "distributionUrl=${url}\n")
os.chmod(f"{h}/Developer/app/rust-toolchain.toml", 0)
write(f"{h}/Developer/app/ios/.nvmrc", "whatever\n")
write(f"{h}/Developer/group/web/build.gradle", "android { ndkVersion flutter.ndkVersion }\n")
unclear = lambda who: ("look", who + " for a version Drainula can't make out")
write(f"{homes['shut']}/Developer/shut/x/y")
os.chmod(f"{homes['shut']}/Developer/shut", 0)
h = homes["set"]
write(f"{h}/.config/drainula/config.toml", '[keep]\ncaches = ["gradle-versions"]\n')
with open(f"{h}/.rustup/settings.toml") as f:
    settings = f.read()
write(f"{h}/.rustup/settings.toml", 'auto_install = "disable"\n' + settings)
# The same project asks for more, and so does the home folder itself.
write(f"{homes['asked']}/Developer/group/web/gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https\\://example.com/gradle-7.0-bin.zip\n")
write(f"{homes['asked']}/.nvmrc", "20\n")

programs = []
for h in homes.values():
    # Gradle runs on a Java from elsewhere: only its command line says which Gradle it is.
    jar = f"{h}/.gradle/wrapper/dists/gradle-7.2-bin/x/lib/a.jar"
    programs.append(subprocess.Popen(["/usr/bin/tail", "-f", jar], stdout=subprocess.DEVNULL, cwd="/"))
try:
    with ThreadPoolExecutor(3) as pool:
        jobs = {n: pool.submit(scan, n, h, f"{T}/versions-broken:" if n == "no-lsof" else "") for n, h in homes.items()}
        got = {n: j.result() for n, j in jobs.items()}
finally:
    for p in programs:
        p.kill()
        p.wait()

expect("plain", got["plain"])
g = got["unclear"]
for tool, v, who in [("gradle", "gradle-7.0-bin", "web asks"), ("rust", "1.70.0" + ARM, "app asks"), ("node", "v18.1.0", "app asks"), ("ndk", "26.0.1", "web asks")]:
    l = g(tool, v)
    check(l["verdict"] == "look" and unclear(who)[1] in l["why"], f"unclear: {tool} {v}: {l['verdict']}: {l['why']}")
check(not any(g(t, v)["verdict"] == "goes" for t in ("gradle", "rust") for v in WANTED[t][1]), "unclear: nothing goes")
check(all(g(t, v)["verdict"] == "stays" for t, (_, vs) in WANTED.items() for v, w in vs.items() if w[0] == "stays" and not (t, v) == ("rust", "1.72.1" + ARM)), "unclear: what is used still stays")
closed = ("look", "1 folder couldn't be read")
expect("shut", got["shut"], {t: {"goes": closed, "look": closed} for t in WANTED})
g = got["set"]
check(all(g("gradle", v)["verdict"] == "stays" and "configuration" in g("gradle", v)["why"] for v in WANTED["gradle"][1]), "set: the configuration keeps Gradle's")
check(g("rust", "1.70.0" + ARM)["verdict"] == "look" and "set not to download" in g("rust", "1.70.0" + ARM)["why"], "set: rustup doesn't download by itself")
g = got["no-lsof"]
check(g("gradle", "gradle-7.0-bin")["verdict"] == "look" and g("gradle", "gradle-8.0-bin")["verdict"] == "stays", "no-lsof: what would go is only a look")
g = got["asked"]
check(g("gradle", "gradle-7.0-bin")["why"] == "Used by web" and g("node", "v20.1.0")["why"] == "Used by your home folder", "asked: the project and the home folder")
os.chmod(f"{homes['shut']}/Developer/shut", 0o755)
print(f"versions: {checks} checks, {bad} failed")
sys.exit(1 if bad else 0)
