"""The scenarios of try-clean.sh, which prepares the ground and is the one to start this.

Each class of scenarios has a made-up home of its own, so that they can go at the same time: the
history lets only one cleaning at a time into a home.
"""
import json, os, re, shutil, signal, stat, subprocess, sys, threading, time, traceback

if "T" not in os.environ or os.environ.get("HOME") != os.environ["T"] + "/home":
    raise SystemExit("start scripts/try-clean.sh instead")
T, BIN, PY, SHIMS, GIT = (os.environ[k] for k in ("T", "BIN", "PY", "S", "GIT"))
FIELDS = ["t", "id", "kind", "verdict", "name", "place", "why", "bytes", "total"]
OLD = 1767225600
checks, bad = 0, []
guard = threading.Lock()


def check(ok, what):
    global checks
    with guard:
        checks += 1
        if not ok:
            bad.append(what)
            print("FAIL", what.replace(T, ""), flush=True)


def write(path, text="x\n"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


def read(path):
    with open(path) as f:
        return f.read()


def big(path, mb):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\1" * (mb << 20))


def there(path):
    return os.path.lexists(path)


def until(done, what):
    end = time.time() + 30
    while not done():
        if time.time() > end:
            raise RuntimeError(f"waited in vain for {what}")
        time.sleep(0.02)


class Home:
    def __init__(self, name):
        self.root = f"{T}/{name}"
        self.home = f"{self.root}/home"
        self.dev = f"{self.home}/Developer"
        self.trees = f"{self.home}/.t3/worktrees/api"
        self.history = f"{self.home}/Library/Application Support/Drainula/history.jsonl"
        self.env = {**os.environ, "HOME": self.home, "XDG_CONFIG_HOME": f"{self.home}/.config", "PATH": f"{SHIMS}:{os.environ['PATH']}"}
        for d in (self.dev, self.trees, f"{self.home}/.config", os.path.dirname(os.path.dirname(self.history))):
            os.makedirs(d)
        write(f"{self.root}/pids", "")
        write(f"{self.root}/old", "")
        write(f"{self.home}/.gitconfig", "[user]\n name = a\n email = a@example.com\n[init]\n defaultBranch = main\n")
        # Never a cleaning before the program itself says it's looking at this home.
        said = json.loads(self.run("history", "--json").stdout)
        if not self.home.startswith(T + "/") or said["file"] != self.history:
            raise SystemExit("this isn't a made-up home: not starting")

    def run(self, *args, wait=True, path=None):
        env = {**self.env, "PATH": f"{path}:{self.env['PATH']}"} if path else self.env
        p = subprocess.Popen([BIN, *args], env=env, cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        if not wait:
            return p
        p.stdout, out = None, p.communicate(timeout=100)
        return subprocess.CompletedProcess(args, p.returncode, *out)

    def git(self, where, *args, ok=True):
        r = subprocess.run([GIT, "-C", where, *args], env={**os.environ, "HOME": self.home}, capture_output=True, text=True)
        if ok and r.returncode:
            raise RuntimeError(f"git {args}: {r.stderr}")
        return r.stdout.strip()

    def repository(self, name="api"):
        self.git(self.root, "init", "-q", "--bare", f"{self.root}/{name}.git")
        self.git(self.root, "init", "-q", f"{self.dev}/{name}")
        api = f"{self.dev}/{name}"
        write(f"{api}/.gitignore", ".env*\nnode_modules/\nprivate/\n/out/\n")
        for f in ("a.txt", "lib/a.g.dart", "lib/[a].g.dart", "lib/b.g.dart", "pubspec.lock"):
            write(f"{api}/{f}", "one\n")
        self.git(api, "add", "-A")
        self.git(api, "commit", "-qm", "one")
        self.git(api, "remote", "add", "origin", f"{self.root}/{name}.git")
        self.git(api, "push", "-q", "origin", "main")
        self.git(api, "fetch", "-q")
        return api

    def tree(self, name, branch=None, detached=False):
        path = f"{self.trees}/{name}"
        self.git(f"{self.dev}/api", "worktree", "add", "-q", *(["--detach"] if detached else ["-b", branch or name]), path, "origin/main")
        return path

    def commit(self, path, file="b.txt"):
        write(f"{path}/{file}", str(time.time_ns()))
        self.git(path, "add", "-f", file)
        self.git(path, "commit", "-qm", file)
        return self.git(path, "rev-parse", "HEAD")

    def age(self, *paths):
        """Two hours without anybody are needed, and nobody waits for them here."""
        for path in paths:
            d = read(f"{path}/.git")[8:].rstrip("\n")
            for f in (path, f"{d}/index", f"{d}/logs/HEAD"):
                if there(f):
                    os.utime(f, (OLD, OLD), follow_symlinks=False)

    def scan(self):
        r = self.run("scan", "--json")
        return {l["id"]: l for l in map(json.loads, r.stdout.splitlines()) if l["t"] == "found"}

    def clean(self, *args, code=None, where="", path=None):
        """The last line about each id, after checking the shape of all of them."""
        r = self.run("clean", *args, "--json", path=path)
        return self.lines(r.stdout, r.returncode, [a for a in args if not a.startswith("--")], code, where or args[0])

    def lines(self, text, got, ids, code, where):
        lines = [json.loads(x) for x in text.splitlines()]
        check(all(list(l) == FIELDS for l in lines), f"{where}: every line has every field")
        check([l["t"] for l in lines][:1] == ["disk"] and [l["t"] for l in lines][-2:] == ["disk", "done"], f"{where}: disk first, disk and done last")
        ends, open_ = {}, None
        for l in lines[1:-2]:
            if l["t"] == "started":
                check(open_ is None, f"{where}: one at a time")
                open_ = l["id"]
            elif l["t"] != "warning":
                check(l["t"] == "left" or open_ == l["id"], f"{where}: {l['id']} started before it ended")
                check(l["t"] in ("gone", "partly", "failed", "refused", "left", "would"), f"{where}: {l['t']}")
                check(l["id"] not in ends and l["bytes"] <= l["total"], f"{where}: one end each, and no more freed than held")
                ends[l["id"]], open_ = l, None
        check(list(ends) == list(dict.fromkeys(ids)), f"{where}: an answer for each id, in order")
        fine = all(l["t"] in ("gone", "would") for l in ends.values()) and not any(l["t"] == "warning" for l in lines)
        check(got == (0 if fine else 1) and code in (None, got), f"{where}: exit code {got}")
        return ends

    def records(self):
        return json.loads(self.run("history", "--json").stdout)["items"]

    def picture(self, *without):
        """Everything in this home but the given paths. A folder's own date changes when what is in it goes."""
        seen = {}
        skip = {*without, os.path.dirname(self.history), f"{self.root}/hooks"}
        for at, folders, files in os.walk(self.root):
            # One chain of folders in a cache is longer than a path can be.
            folders[:] = [f for f in folders if f"{at}/{f}" not in skip and not at.endswith("/deep/deep")]
            for f in folders + files:
                p = f"{at}/{f}"
                # What git writes for itself is looked at by git, below.
                if p in skip or p.endswith(".dmg") or "/.git/" in p or p.endswith("/.git"):
                    continue
                s = os.lstat(p)
                seen[p] = (s.st_mode, s.st_ino, os.path.islink(p) and os.readlink(p)) if stat.S_ISDIR(s.st_mode) else (s.st_mode, s.st_ino, s.st_size, s.st_mtime_ns)
        return seen

    def hook(self, name, text):
        """Runs just before git does what `name` says."""
        write(f"{self.root}/hooks/{name}", text)

    def expect(self, ends, id, t, why=""):
        l = ends.get(id, {"t": "nothing", "why": ""})
        check(l["t"] == t and why in l["why"], f"{id}: wanted {t} {why!r}, got {l['t']}: {l['why']}")
        return l


def same(before, after, what):
    check(before == after, f"{what}: changed {[k for k in {*before, *after} if before.get(k) != after.get(k)][:4]}")


# ---- worktrees -----------------------------------------------------------------------------------
def worktrees():
    h = Home("trees")
    api = h.repository()
    W = lambda n: f"worktree:{h.trees}/{n}"
    odd = "con spazi è\ne a capo"
    names = ["plain", odd, "generated", "new-file", "new-commit", "lockfile", "env", "now-look", "race-file", "race-both", "race-commit", "race-lock", "half", "locked", "hidden"]
    p = {n: h.tree(n, "feature/perché" if n == odd else None, n == "race-commit") for n in names}
    at_start = h.git(api, "rev-parse", "HEAD")

    def generate(path):
        for f in ("lib/a.g.dart", "lib/[a].g.dart", "build/x/new.o", "lib/new [b]*.g.dart"):
            write(f"{path}/{f}", "generated\n")
        os.remove(f"{path}/lib/b.g.dart")
        h.git(path, "add", "lib/new [b]*.g.dart")
    generate(p["generated"])
    generate(p["race-both"])
    write(f"{p['lockfile']}/pubspec.lock", "two\n")
    write(f"{p['env']}/.env.local", "SECRET=1\n")
    write(f"{p['half']}/private/shut/file")
    write(f"{p['half']}/private/other")
    os.chmod(f"{p['half']}/private/shut", 0o555)
    h.git(p["hidden"], "update-index", "--assume-unchanged", "a.txt")
    write(f"{p['hidden']}/a.txt", "mine\n")
    precious = write(f"{h.root}/precious/file")
    os.makedirs(f"{p['plain']}/node_modules")
    os.symlink(f"{h.root}/precious", f"{p['plain']}/node_modules/link")
    big(f"{p['plain']}/node_modules/big", 3)
    h.git(api, "worktree", "lock", p["locked"])
    # An orphan, and one the scan has no way to find.
    h.git(h.root, "clone", "-q", f"{h.root}/api.git", f"{h.root}/gone")
    h.git(f"{h.root}/gone", "worktree", "add", "-q", f"{h.trees}/orphan", "-b", "orphan")
    shutil.rmtree(f"{h.root}/gone")
    h.git(h.root, "clone", "-q", f"{h.root}/api.git", f"{h.root}/elsewhere")
    h.git(f"{h.root}/elsewhere", "worktree", "add", "-q", f"{h.root}/unseen", "-b", "unseen")
    # Its repository is on a disk that isn't here, which isn't the same as gone.
    away = write(f"{h.trees}/away/.git", "gitdir: /Volumes/A disk that is away/api/.git/worktrees/away\n")
    os.utime(os.path.dirname(away), (OLD, OLD))
    os.symlink(h.trees, f"{h.home}/link")
    h.age(*p.values(), f"{h.trees}/orphan", f"{h.root}/unseen")

    f = h.scan()
    for n in ("plain", odd, "generated", "new-file", "new-commit", "now-look", "race-file", "race-both", "race-commit", "race-lock", "half"):
        check(f.get(W(n), {}).get("verdict") == "goes", f"scan: {n} goes, got {f.get(W(n))}")

    # After the scan, and before the cleaning.
    write(f"{p['new-file']}/mine.txt")
    h.commit(p["new-commit"])
    write(f"{p['now-look']}/.env.local", "SECRET=1\n")
    h.age(*(p[n] for n in ("new-file", "new-commit", "now-look")))

    everything = h.picture()
    rehearsal = h.clean(W("plain"), W(odd), W("generated"), W("new-file"), W("env"), "--looked", W("lockfile"), "--looked", W("orphan"), "--dry-run", code=1)
    for n in ("plain", odd, "generated", "lockfile", "orphan"):
        h.expect(rehearsal, W(n), "would")
    check("5 generated files" in rehearsal[W("generated")]["why"], "the rehearsal says what would be put back")
    check(rehearsal[W("plain")]["bytes"] > 3000000, "the rehearsal says how much")
    h.expect(rehearsal, W("new-file"), "refused", "aren't committed")
    h.expect(rehearsal, W("env"), "refused", "Look first")
    same(everything, h.picture(), "--dry-run")
    check(not there(os.path.dirname(h.history)), "--dry-run writes no history")
    check(h.run("clean", "--dry-run", W("plain")).returncode == 0, "a rehearsal of what may go is 0")

    # Refused, whoever asks and however it's spelled.
    made_up = [
        W("new-file"), W("new-commit"), W("locked"), W("hidden"), f"worktree:{api}", f"worktree:{h.dev}", f"worktree:{h.home}", "worktree:/", "worktree:", "worktree",
        f"worktree:{h.trees}/../api/plain", f"worktree:{h.trees}/./plain", f"worktree:{h.trees}/plain/", f"worktree:{h.home}/link/plain", f"worktree:{h.trees}/PLAIN", f"worktree:{h.root}/unseen",
        f"worktree:{h.trees}/plain/lib", W("nobody"), h.trees, "/", "..", "cache:all", f"cache:{h.home}", f"cache:project-builds:{api}", f"cache:npm:{h.home}", W("away"),
    ]
    before = h.picture()
    looked = h.clean(*[x for i in made_up for x in ("--looked", i)], code=1, where="made-up ids")
    for i in made_up:
        check(looked[i]["t"] == "refused" and looked[i]["why"], f"refused: {i}: {looked[i]}")
    for n, why in (("new-file", "1 file has"), ("new-commit", "1 commit is"), ("locked", "locked"), ("hidden", "not to look at a.txt"), ("away", "isn't connected")):
        h.expect(looked, W(n), "refused", why)
    same(before, h.picture(), "refused ids")
    for id, why in ((W("lockfile"), "Only lockfiles"), (W("env"), ".env.local"), (W("now-look"), ".env.local"), (W("orphan"), "gone")):
        check(why in h.expect(h.clean(id, code=1), id, "refused", "Look first: ")["why"], f"{id} says {why}")

    # Something changes between the judgement and git's removal, even if git was told to be quiet about it.
    h.git(api, "config", "status.showUntrackedFiles", "no")
    h.hook("remove-race-file", f"echo mine > '{p['race-file']}/just now.txt'")
    h.hook("remove-race-both", f"echo mine > '{p['race-both']}/just now.txt'")
    h.hook("remove-race-lock", f"{GIT} -C '{api}' worktree lock '{p['race-lock']}'")
    # The reference is made after the judgement: whoever commits right then is noticed.
    ends = h.clean(W("race-file"), W("race-both"), W("race-lock"), code=1)
    h.expect(ends, W("race-file"), "failed", "didn't want to")
    h.expect(ends, W("race-lock"), "failed", "didn't want to")
    h.expect(ends, W("race-both"), "partly", "5 generated files and lockfiles were put back")
    check(read(f"{p['race-file']}/just now.txt") == "mine\n" and read(f"{p['race-both']}/just now.txt") == "mine\n", "a file of the last moment is still there")
    h.hook("ref-api", f"cd '{p['race-commit']}' && echo new > late.txt && {GIT} add late.txt && {GIT} commit -qm late")
    h.expect(h.clean(W("race-commit"), code=1), W("race-commit"), "failed", "another commit")
    check(there(f"{p['race-commit']}/late.txt"), "a commit of the last moment is still there")
    check(h.git(api, "for-each-ref", "refs/drainula") == "", "what didn't go leaves no reference")

    h.git(api, "config", "--unset", "status.showUntrackedFiles")

    # What goes, and nothing else.
    chosen = [p["plain"], p[odd], p["generated"], p["lockfile"], p["env"], f"{h.trees}/orphan"]
    before = h.picture(*chosen, f"{h.home}/.Trash")
    ends = h.clean(W("plain"), W(odd), W("plain"), W("generated"), "--looked", W("lockfile"), "--looked", W("env"), "--looked", W("orphan"), code=0)
    for path in chosen:
        h.expect(ends, f"worktree:{path}", "gone")
        check(not there(path), f"{path} is gone")
    check(ends[W("plain")]["bytes"] == ends[W("plain")]["total"] > 3000000, "how much came free")
    same(before, h.picture(*chosen, f"{h.home}/.Trash"), "worktrees that go")
    check(there(precious), "a link in a worktree isn't followed")
    trash = h.expect(ends, W("orphan"), "gone", "in the Trash")
    check([os.path.exists(f"{h.home}/.Trash/{x}/a.txt") for x in os.listdir(f"{h.home}/.Trash")] == [True] and trash["bytes"] == 0, "an orphan is in the Trash, whole")
    check(h.git(api, "worktree", "list", "--porcelain").count("worktree ") == 1 + len([n for n in names if there(p[n])]), "git knows the others, and only them")
    check(h.git(api, "rev-parse", "plain") == at_start and h.git(api, "status", "--porcelain") == "", "the branch and the main checkout are as before")

    # Git gives up halfway: it's said, with what is left and where.
    ends = h.clean(W("half"), code=1)
    h.expect(ends, W("half"), "partly", "where it was")
    check(there(f"{p['half']}/private/shut/file") and not there(f"{p['half']}/a.txt"), "half a worktree")

    records = h.records()
    check([r["n"] for r in records] == list(range(1, len(records) + 1)), "the history counts")
    last = {r["id"]: r for r in records}
    r = last[W(odd)]
    check(r["state"] == "gone" and r["branch"] == "feature/perché" and r["commit"] == at_start and r["repository"] == f"{api}/.git" and h.git(api, "rev-parse", r["kept_by"]) == at_start, f"the history of a worktree: {r}")
    check(last[W("half")]["state"] == "partly" and last[W("race-file")]["state"] == "failed" and W("new-file") not in last, "the history says how each ended")
    check(stat.S_IMODE(os.stat(h.history).st_mode) == 0o600, "the history is for its owner")
    lines = [json.loads(x) for x in read(h.history).splitlines()]
    check([l["state"] for l in lines][::2] == ["started"] * len(records) and all(x["n"] == y["n"] for x, y in zip(lines[::2], lines[1::2])), "each written before and after")
    words = h.run("history").stdout
    check("feature/perché" in words and "è?e a capo" in words, "the history in words")


# ---- restore -------------------------------------------------------------------------------------
def restoring():
    h = Home("restore")
    api = h.repository()
    names = ["same", "moved", "used", "nobranch", "squashed", "lost", "taken", "linked", "a\nb è"]
    p = {n: h.tree(n, "odd" if "\n" in n else None) for n in names}
    # Work that only a branch on the remote holds, as after a pull request.
    for n in ("squashed", "lost"):
        h.git(p[n], "checkout", "-q", "--detach")
        h.git(api, "branch", "-D", n)
        h.commit(p[n])
        h.git(p[n], "push", "-q", "origin", f"HEAD:refs/heads/pr-{n}")
    h.git(api, "fetch", "-q")
    write(f"{p['same']}/private/ignored")
    commits = {n: h.git(p[n], "rev-parse", "HEAD") for n in names}
    h.git(h.root, "clone", "-q", f"{h.root}/api.git", f"{h.dev}/brief")
    h.git(f"{h.dev}/brief", "worktree", "add", "-q", f"{h.trees}/homeless", "-b", "homeless")
    write(f"{h.home}/.npm/_cacache/x")
    h.age(*p.values(), f"{h.trees}/homeless")
    ids = [f"worktree:{p[n]}" for n in names] + [f"worktree:{h.trees}/homeless", "cache:npm"]
    ends = h.clean(*ids, code=0)
    number = {n: i + 1 for i, n in enumerate(names + ["homeless", "npm"])}

    def restore(n, code, wanted, **fields):
        r = h.run("restore", str(number.get(n, n)), "--json")
        a = json.loads(r.stdout)
        check(r.returncode == code and a["ok"] == (code == 0) and wanted in a.get("error", a.get("why", "")), f"restore {n}: wanted {code} {wanted!r}, got {r.returncode} {a}")
        for k, v in fields.items():
            check(a.get(k) == v, f"restore {n}: {k} is {a.get(k)!r}, not {v!r}")
        return a

    restore("same", 0, "", branch="same", commit=commits["same"], place=p["same"])
    check(h.git(p["same"], "branch", "--show-current") == "same" and h.git(p["same"], "status", "--porcelain") == "" and not there(f"{p['same']}/private"), "back on its branch, without the ignored files")
    restore("same", 1, "already something")
    restore("a\nb è", 0, "", branch="odd")
    # The branch moved, is somewhere else, or is gone.
    h.git(api, "checkout", "-q", "moved")
    h.commit(api)
    h.git(api, "checkout", "-q", "used")
    h.git(api, "branch", "-D", "nobranch")
    for n, why in (("moved", "has moved"), ("used", "somewhere else"), ("nobranch", "is gone")):
        restore(n, 0, why, branch="", commit=commits[n])
        check(h.git(p[n], "rev-parse", "HEAD") == commits[n] and h.git(p[n], "branch", "--show-current") == "", f"{n} is at its commit")
    h.git(api, "checkout", "-q", "main")

    # The remote drops the branches, and git cleans up as hard as it can.
    kept = {r["id"]: r["kept_by"] for r in h.records()}
    h.git(f"{h.root}/api.git", "update-ref", "-d", "refs/heads/pr-squashed")
    h.git(f"{h.root}/api.git", "update-ref", "-d", "refs/heads/pr-lost")
    h.git(api, "update-ref", "-d", kept[f"worktree:{p['lost']}"])
    h.git(api, "fetch", "-q", "--prune")
    h.git(api, "reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all")
    h.git(api, "gc", "-q", "--prune=now")
    restore("squashed", 0, "", branch="", commit=commits["squashed"])
    check(there(f"{p['squashed']}/b.txt"), "a commit nobody else holds outlives git's cleanup")
    check(kept[f"worktree:{p['squashed']}"] not in h.git(api, "for-each-ref"), "once it's back its reference goes")
    restore("lost", 1, "doesn't have the commit")
    check(not there(p["lost"]), "what can't be made again leaves nothing")

    write(f"{p['taken']}", "a file\n")
    restore("taken", 1, "already something")
    os.remove(p["taken"])
    os.symlink("/nowhere", p["taken"])
    restore("taken", 1, "already something")
    os.rename(h.trees, f"{h.root}/real")
    os.symlink(f"{h.root}/real", h.trees)
    restore("linked", 1, "leads somewhere else")
    os.remove(h.trees)
    os.rename(f"{h.root}/real", h.trees)
    shutil.rmtree(f"{h.dev}/brief")
    restore("homeless", 1, "is gone")
    restore("npm", 1, "isn't a worktree")
    with open(h.history, "a") as f:
        for n, key in ((70, "place"), (71, "repository")):
            f.write(json.dumps({**h.records()[0], "n": n, "place": f"{h.trees}/far", key: "/Volumes/A disk that is away/x"}) + "\n")
    restore(70, 1, "isn't connected")
    restore(71, 1, "isn't connected")
    restore("99", 1, "has no 99")
    for args in ([], ["x"], ["1", "2"], ["-1"]):
        check(h.run("restore", *args).returncode == 2, f"restore {args} is misused")
    check({r["n"]: r["state"] for r in h.records()}[number["same"]] == "restored", "the history says it's back")
    # A worktree that came back can go again.
    h.age(p["same"])
    h.expect(h.clean(f"worktree:{p['same']}", code=0), f"worktree:{p['same']}", "gone")


# ---- caches --------------------------------------------------------------------------------------
def disk(h, name, mount=None):
    image, at = f"{h.root}/{name}.dmg", mount or f"{h.root}/{name}"
    os.makedirs(at, exist_ok=True)
    subprocess.run(["hdiutil", "create", "-quiet", "-size", "12m", "-fs", "HFS+", "-volname", name, image], check=True)
    subprocess.run(["hdiutil", "attach", "-quiet", "-nobrowse", "-mountpoint", at, image], check=True)
    return at


def caches():
    h = Home("caches")
    api = h.repository()
    L = f"{h.home}/Library"
    precious = write(f"{h.root}/precious/file")
    npm = f"{h.home}/.npm/_cacache"
    for i in range(300):
        write(f"{npm}/{i % 7}/{i}")
    big(f"{npm}/big", 3)
    os.symlink(f"{h.root}/precious", f"{npm}/link to a folder")
    os.symlink(precious, f"{npm}/link to a file")
    os.symlink("..", f"{npm}/0/up")
    write(f"{npm}/con spazi è\na capo/x")
    os.link(precious, f"{npm}/another name of it")
    at = os.open(npm, os.O_RDONLY)
    # Deeper than a path can be written.
    for i in range(400):
        os.mkdir("deep", dir_fd=at)
        inner = os.open("deep", os.O_RDONLY, dir_fd=at)
        os.close(at)
        at = inner
    os.close(os.open("bottom", os.O_CREAT | os.O_WRONLY, dir_fd=at))
    os.close(at)
    # As Go leaves its modules.
    write(f"{npm}/shut/in/file")
    os.chmod(f"{npm}/shut/in", 0o555)
    os.chmod(f"{npm}/shut", 0o555)
    write(f"{h.home}/.npm/_npx/server.js")

    other = disk(h, "other")
    write(f"{other}/DerivedData/a/b")
    write(f"{other}/next to it")
    os.makedirs(f"{L}/Developer/Xcode")
    os.symlink(f"{other}/DerivedData", f"{L}/Developer/Xcode/DerivedData")
    os.makedirs(f"{L}/Caches/ms-playwright")
    os.symlink(h.home, f"{L}/Caches/Homebrew")
    os.symlink(f"{api}/lib", f"{L}/Caches/org.swift.swiftpm")
    write(f"{L}/Caches/CocoaPods/x")
    write(f"{h.home}/.config/drainula/config.toml", '[keep]\ncaches = ["cocoapods"]\n')
    write(f"{h.home}/.gradle/caches/x")
    write(f"{h.home}/.gradle/gradle.properties", "password\n")
    write(f"{h.home}/.cache/huggingface/hub/model")
    write(f"{h.home}/.cache/huggingface/token")
    write(f"{h.home}/.cache/uv/one")
    inside = disk(h, "inside", f"{h.home}/.cache/uv/mounted")
    write(f"{inside}/theirs")
    whole = disk(h, "whole", f"{L}/pnpm/store")
    write(f"{whole}/theirs")
    model = f"{L}/Application Support/Google/Chrome/OptGuideOnDeviceModel"
    write(f"{model}/a/goes")
    os.chflags(write(f"{model}/b/protected"), stat.UF_IMMUTABLE)
    write(f"{h.home}/.dartServer/x")
    os.chmod(f"{h.home}/.dartServer", 0)
    versions = f"{h.home}/.local/share/claude/versions"
    for v in ("2.1.8", "2.1.9", "2.1.10"):
        write(f"{versions}/{v}")
    phones = f"{L}/Developer/Xcode/iOS DeviceSupport"
    for v in ("iPhone16,1 27.2 (24B1)", "iPhone16,1 27.10 (24C1)"):
        write(f"{phones}/{v}/symbols")
    app = f"{h.dev}/app è"
    h.git(h.dev, "init", "-q", app)
    write(f"{app}/.gitignore", "build\n")
    write(f"{app}/pubspec.yaml")
    big(f"{app}/build/big", 60)
    small = f"{h.dev}/small"
    h.git(h.dev, "init", "-q", small)
    write(f"{small}/.gitignore", "build\n")
    write(f"{small}/pubspec.yaml")
    write(f"{small}/build/x")
    outside = {p: (os.lstat(p).st_ino, read(p)) for p in (precious, f"{other}/next to it", f"{inside}/theirs", f"{whole}/theirs")}

    gradle = "cache:gradle"
    builder = start(h, f"{h.root}", "flutter_tools.snapshot build", script="flutter_tools.snapshot", args=["build", "apk"])
    h.expect(h.clean(gradle, "cache:npm", code=1), gradle, "refused", "build is running")
    stop(builder)
    user = start(h, f"{L}/Caches/ms-playwright", "quiet")
    refused = {
        "cache:playwright": "program", "cache:cocoapods": "configuration", "cache:homebrew": "more than a cache", "cache:huggingface": "Look first", f"cache:npm:{npm}": "doesn't find", f"cache:gradle:{h.home}/.gradle/caches": "doesn't find",
        f"cache:gradle:{h.home}/.gradle": "doesn't find", f"cache:claude-versions:{versions}/2.1.10": "doesn't find", f"cache:claude-versions:{versions}/../versions/2.1.9": "doesn't find", f"cache:project-builds:{small}/build": "doesn't find",
        f"cache:project-builds:{app}": "doesn't find", f"cache:project-builds:{app}/../small/build": "doesn't find",
    }
    before = h.picture()
    ends = h.clean(*refused, code=1, where="caches that stay")
    for id, why in refused.items():
        h.expect(ends, id, "refused", why)
    same(before, h.picture(), "caches that stay")
    # Not a cache's own folder, though the judgement can't tell: the last check does.
    ends = h.clean("cache:swiftpm", "cache:dart-server", "--looked", "cache:pnpm", code=1, where="caches that can't go")
    h.expect(ends, "cache:swiftpm", "failed", "git repository")
    h.expect(ends, "cache:dart-server", "failed", "couldn't be looked into")
    h.expect(ends, "cache:pnpm", "failed", "whole disk")
    same(before, h.picture(), "caches that can't go")

    old, phone, build = f"cache:claude-versions:{versions}/2.1.9", f"cache:device-support:{phones}/iPhone16,1 27.2 (24B1)", f"cache:project-builds:{app}/build"
    goes = {"cache:npm": npm, "cache:derived-data": f"{other}/DerivedData/a", gradle: f"{h.home}/.gradle/caches", "cache:huggingface": f"{h.home}/.cache/huggingface/hub", old: f"{versions}/2.1.9", phone: f"{phones}/iPhone16,1 27.2 (24B1)", build: f"{app}/build"}
    sizes = h.clean("cache:npm", "cache:derived-data", "--dry-run", code=0)
    check(sizes["cache:npm"]["bytes"] > 3000000, "the rehearsal measures a cache")
    same(before, h.picture(), "a rehearsal of caches")
    before = h.picture(*goes.values())
    ends = h.clean(*[x for i in goes for x in ("--looked", i)], code=0, where="caches that go")
    for id, path in goes.items():
        h.expect(ends, id, "gone")
        check(not there(path), f"{path} is gone")
    after = h.picture(*goes.values())
    # The file with two names lost one.
    same(before, after, "caches that go")
    check(3000000 < ends["cache:npm"]["bytes"] < 9000000 and ends[build]["bytes"] >= 60 << 20, "how much came free")
    check(os.path.islink(f"{L}/Developer/Xcode/DerivedData") and os.listdir(f"{other}/DerivedData") == [], "a cache behind a link is emptied, and the link stays")

    uv = h.expect(h.clean("--looked", "cache:uv", "cache:chrome-model", code=1), "cache:uv", "partly", "Another disk")
    check(not there(f"{h.home}/.cache/uv/one") and uv["total"] >= uv["bytes"] > 0, "a disk inside a cache stays, the rest goes")
    check(not there(f"{model}/a") and there(f"{model}/b/protected") and h.records()[-1]["state"] == "partly", "a cache that goes in part says so")
    check(outside == {p: (os.lstat(p).st_ino, read(p)) for p in outside}, "nothing on another disk or behind a link was touched")
    stop(user)


# ---- programs ------------------------------------------------------------------------------------
QUIET = """
import os, signal, subprocess, sys, time
if "stubborn" in sys.argv: signal.signal(signal.SIGTERM, signal.SIG_IGN)
if "parent" in sys.argv:
    child = subprocess.Popen([sys.executable, sys.argv[0], "child"])
    open(sys.argv[-1], "w").write(str(child.pid))
time.sleep(300)
"""


def start(h, where, name, script="quiet.py", args=(), old=True):
    """A program whose parent is launchd, as one that was left behind."""
    path = write(f"{h.root}/bin/{script}", QUIET)
    out = subprocess.run(["/bin/sh", "-c", 'cd "$0" && { "$@" >/dev/null 2>&1 </dev/null & echo $!; }', where, PY, path, *args], capture_output=True, text=True, check=True)
    pid = int(out.stdout)
    for file in ("pids", "old") if old else ("pids",):
        with open(f"{h.root}/{file}", "a") as f:
            f.write(f"{pid}\n")
    time.sleep(0.3)
    return pid


def alive(pid):
    r = subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    return r.stdout.strip() not in ("",) and not r.stdout.startswith("Z")


def stop(pid):
    os.kill(pid, signal.SIGTERM)
    until(lambda: not alive(pid), "a program to quit")


def programs():
    h = Home("programs")
    write(f"{h.home}/.config/drainula/config.toml", '[keep]\nprograms = ["word-to-keep"]\n')
    mcp = lambda *a, **k: start(h, h.root, "", script="files-mcp.py", args=a, **k)
    child = f"{h.root}/child"
    pids = {"plain": mcp("--token=hunter2"), "parent": mcp("parent", child), "stubborn": mcp("stubborn"), "reused": mcp(), "kept": mcp("word-to-keep"), "young": mcp(old=False), "unknown": start(h, h.root, "")}
    until(lambda: there(child) and read(child), "the child")
    with open(f"{h.root}/pids", "a") as f:
        f.write(read(child) + "\n")
    # As ps tells it, in seconds since 1970.
    ID = lambda n, start=OLD + 5: f"running:{pids[n]}:{start}"
    found = h.scan()
    for n in ("plain", "parent", "stubborn", "reused"):
        check(found.get(ID(n), {}).get("verdict") == "goes", f"scan: {n} goes, got {found.get(ID(n))}")
    young = next(i for i in found if i.startswith(f"running:{pids['young']}:"))
    never = [ID("plain", OLD + 6), ID("plain", 0), f"running:{pids['plain']}", ID("kept"), ID("unknown"), young, "running:1:0", f"running:{os.getpid()}:{OLD + 5}", "running:0:0", "running:-1:0", "running:sim:NOBODY", "running:sim:"]
    ends = h.clean(*[x for i in never for x in ("--looked", i)], "running:sim:AAAA-1", code=1, where="programs that stay")
    for i in never + ["running:sim:AAAA-1"]:
        check(ends[i]["t"] == "refused", f"refused: {ends[i]}")
    h.expect(ends, ID("plain", OLD + 6), "refused", "doesn't find")
    h.expect(ends, "running:sim:AAAA-1", "refused", "Look first")
    check(h.clean(ID("plain"), "--dry-run", code=0)[ID("plain")]["t"] == "would", "a rehearsal with a program")
    check(all(alive(p) for p in pids.values()), "nobody was asked to quit")
    check(not any(l.startswith("simctl shutdown") for l in read(f"{T}/xcrun-log").splitlines()), "no simulator either")

    # From one question to the next the pid is another program's.
    write(f"{h.root}/reuse-{pids['reused']}")
    ends = h.clean(ID("reused"), ID("plain"), ID("parent"), ID("stubborn"), "--looked", "running:sim:AAAA-1", "--looked", "running:sim:STUCK", code=1)
    h.expect(ends, ID("reused"), "failed", "isn't the same program")
    check(ends[ID("plain")]["bytes"] > 0 and not alive(pids["plain"]), "a program that quits")
    h.expect(ends, ID("plain"), "gone")
    h.expect(ends, ID("parent"), "gone", "1 program it had started still running")
    h.expect(ends, ID("stubborn"), "failed", "still there after 10 seconds")
    h.expect(ends, "running:sim:AAAA-1", "gone")
    h.expect(ends, "running:sim:STUCK", "failed", "still on")
    check(all(alive(pids[n]) for n in ("reused", "stubborn", "kept", "young", "unknown")), "never forced, never another one")
    check("hunter2" not in read(h.history) and "files-mcp" not in read(h.history), "no command line in the history")


# ---- the history, and being interrupted ----------------------------------------------------------
def interruptions():
    h = Home("stops")
    h.repository()
    p = {n: h.tree(n) for n in ("slow-1", "next-1", "slow-2", "next-2", "full", "a", "b", "c", "slow-3", "next-3")}
    h.age(*p.values())
    W = lambda n: f"worktree:{p[n]}"

    # Interrupted from the keyboard, which tells the whole group, and asked to end: the thing at hand is finished.
    for i, sign in ((1, signal.SIGINT), (2, signal.SIGTERM)):
        h.hook(f"remove-slow-{i}", f"touch '{h.root}/now-{i}'; sleep 1")
        ids = [W(f"slow-{i}"), W(f"next-{i}"), "cache:nothing"]
        run = h.run("clean", *ids, "--json", wait=False)
        until(lambda: there(f"{h.root}/now-{i}"), "git to be asked")
        said = [run.stdout.readline() for _ in range(2)]
        check([json.loads(l)["t"] for l in said] == ["disk", "started"], "each line comes as soon as it's known")
        if i == 1:
            # Two at once: the second is refused, and so is restoring.
            for args in (["clean", W("a")], ["restore", "1"]):
                second = h.run(*args, "--json")
                check(second.returncode == 1 and "already cleaning" in json.loads(second.stdout)["error"], f"two at once: {second.stdout}")
        os.killpg(run.pid, sign)
        out = "".join(said) + run.communicate(timeout=60)[0]
        ends = h.lines(out, run.returncode, ids, 1, f"interrupted by {sign.name}")
        h.expect(ends, ids[0], "gone")
        h.expect(ends, ids[1], "left", "before its turn")
        h.expect(ends, ids[2], "left")
        check(not there(p[f"slow-{i}"]) and there(p[f"next-{i}"]), "the one at hand is finished, the next isn't started")
    # Nobody listens any more.
    h.hook("remove-slow-3", f"touch '{h.root}/now-3'; sleep 1")
    run = h.run("clean", W("slow-3"), W("next-3"), "--json", wait=False)
    until(lambda: there(f"{h.root}/now-3"), "git to be asked")
    run.stdout.close()
    check(run.wait(60) == 1 and not there(p["slow-3"]) and there(p["next-3"]), "with nobody listening it stops after the one at hand")
    run.stderr.close()

    # Lines cut short, in the middle and at the end.
    lines = read(h.history).splitlines()
    count = len(h.records())
    cut = json.loads(lines[-2])
    write(h.history, "\n".join(lines[:1] + [lines[1][:40]] + lines[2:]) + "\n" + json.dumps({**cut, "n": 50, "place": p["a"]}) + "\n" + lines[0][:60])
    got = json.loads(h.run("history", "--json").stdout)
    check(got["broken"] == 2 and len(got["items"]) == count + 1, f"broken lines spoil only themselves: {got['broken']}, {len(got['items'])}")
    check(got["items"][0]["state"] == "started" and "nothing is there now" in got["items"][0]["why"] and "something is still there" in got["items"][-1]["why"], "one without its end says so")
    h.expect(h.clean(W("a"), code=0), W("a"), "gone")
    check(h.records()[-1]["n"] == 52 and h.records()[-1]["state"] == "gone", "writing goes on after a line cut short")

    # A history that can't be written.
    folder = os.path.dirname(h.history)
    os.chmod(h.history, 0o400)
    r = h.run("clean", W("b"), "--json")
    check(r.returncode == 1 and json.loads(r.stdout) == {"ok": False, "error": json.loads(r.stdout)["error"]} and "nothing was touched" in r.stdout and there(p["b"]), f"a closed history: {r.stdout}")
    os.chmod(h.history, 0o600)
    full = disk(h, "full")
    shutil.copy(h.history, f"{full}/history.jsonl")
    with open(f"{full}/history.jsonl", "a") as f:
        f.write("\n" * (4096 - os.path.getsize(h.history) % 4096))
    with open(f"{full}/filler", "wb", buffering=0) as f:
        for size in (1 << 16, 4096, 512):
            try:
                while True:
                    f.write(b"x" * size)
            except OSError:
                pass
    before = read(f"{full}/history.jsonl")
    shutil.move(folder, f"{h.root}/history before")
    os.symlink(full, folder)
    h.expect(h.clean(W("full"), code=1), W("full"), "refused", "couldn't be written")
    check(there(f"{p['full']}/a.txt") and read(f"{full}/history.jsonl") == before, "with the disk full nothing goes, and nothing is half written")
    os.remove(folder)
    shutil.move(f"{h.root}/history before", folder)

    # A configuration that can't be read keeps everything.
    config = write(f"{h.home}/.config/drainula/config.toml", "x = 1\n")
    r = h.run("clean", W("b"), "--json")
    check(r.returncode == 1 and "unknown key" in json.loads(r.stdout)["error"] and there(p["b"]), "a wrong configuration")
    write(config, '[keep]\nfolders = ["b"]\n')
    h.expect(h.clean(W("b"), code=1), W("b"), "refused", "configuration")
    os.remove(config)
    # Tools that don't answer.
    broken = f"{h.root}/broken"
    write(f"{broken}/lsof", "#!/bin/bash\nexit 1\n")
    os.chmod(f"{broken}/lsof", 0o755)
    h.expect(h.clean(W("b"), code=1, path=broken), W("b"), "refused", "lsof")
    os.rename(f"{broken}/lsof", f"{broken}/git")
    h.expect(h.clean(W("c"), code=1, path=broken), W("c"), "refused")
    for args in ([], ["--dry-run"], ["--looked"], [W("c"), "--force"], [W("c"), "--dry"]):
        check(h.run("clean", *args).returncode == 2, f"clean {args} is misused")
    check(there(p["b"]) and there(p["c"]), "and none of these touched anything")
    words = h.run("clean", W("c"), W("next-1"), "worktree:/nowhere")
    check(words.returncode == 1 and "gone     api / c" in words.stdout and "refused  worktree:/nowhere" in words.stdout, f"in words: {words.stdout}")


# ---- versions of tools ---------------------------------------------------------------------------
def versions():
    h = Home("versions")
    api = h.repository()
    dists, nodes = f"{h.home}/.gradle/wrapper/dists", f"{h.home}/.nvm/versions/node"
    G, N = (lambda v: f"cache:gradle-versions:{dists}/gradle-{v}-bin"), (lambda v: f"cache:node-versions:{nodes}/v{v}")
    for v in ("7.0", "7.1", "7.2", "8.0", "9.0"):
        write(f"{dists}/gradle-{v}-bin/x/gradle-{v}/lib/a.jar")
    for v in ("20.1.0", "22.1.0"):
        write(f"{nodes}/v{v}/bin/node")
    ask = lambda folder, v: write(f"{folder}/gradle/wrapper/gradle-wrapper.properties", f"distributionUrl=https\\://example.com/gradle-{v}-bin.zip\n")
    ask(api, "8.0")
    f = h.scan()
    for id, verdict in ((G("7.0"), "goes"), (G("7.1"), "goes"), (G("7.2"), "goes"), (G("8.0"), "stays"), (G("9.0"), "stays"), (N("20.1.0"), "look")):
        check(f.get(id, {}).get("verdict") == verdict, f"scan: {id} {verdict}, got {f.get(id)}")

    # After the scan a project that wasn't there begins to ask for one.
    ask(f"{h.dev}/new", "7.1")
    refused = {G("8.0"): "Used by api", G("9.0"): "newest", G("7.1"): "Used by new", N("20.1.0"): "Look first", G("6.0"): "doesn't find", f"cache:gradle-versions:{dists}": "doesn't find", f"cache:gradle-versions:{dists}/../dists/gradle-7.0-bin": "doesn't find", "cache:gradle-versions": "doesn't find"}
    before = h.picture()
    ends = h.clean(*refused, code=1, where="versions that stay")
    for id, why in refused.items():
        h.expect(ends, id, "refused", why)
    h.expect(h.clean("--looked", G("7.1"), code=1, where="looked at one in use"), G("7.1"), "refused", "Used by new")
    same(before, h.picture(), "versions that stay")

    goes = [f"{dists}/gradle-7.0-bin", f"{nodes}/v20.1.0"]
    before = h.picture(*goes)
    ends = h.clean(G("7.0"), "--looked", N("20.1.0"), code=0, where="versions that go")
    for id, path in zip((G("7.0"), N("20.1.0")), goes):
        h.expect(ends, id, "gone")
        check(not there(path), f"{path} is gone")
    same(before, h.picture(*goes), "versions that go")


def scenario(f):
    try:
        f()
    except BaseException:
        check(False, f"{f.__name__} stopped: {traceback.format_exc()}")


began = time.time()
threads = [threading.Thread(target=scenario, args=(f,)) for f in (worktrees, restoring, caches, versions, programs, interruptions)]
for t in threads:
    t.start()
for t in threads:
    t.join()
asked = read(f"{T}/git-log").splitlines()
removals = [l for l in asked if " worktree remove " in f" {l} "]
check(len(removals) > 10 and not any(re.search(r"(^| )(--force|-f)( |$)", l) for l in asked), "git was never told to force anything")
print(f"clean: {checks} checks, {len(bad)} failed, {time.time() - began:.0f} seconds")
sys.exit(1 if bad else 0)
