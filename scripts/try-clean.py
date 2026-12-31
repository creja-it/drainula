"""The scenarios of try-clean.sh, which prepares the ground and is the one to start this.

Each class of scenarios has a made-up home of its own, so that they can go at the same time: the
history lets only one cleaning at a time into a home.
"""
import array, fcntl, json, os, re, shutil, signal, stat, subprocess, sys, termios, threading, time, traceback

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

    def repository(self, name="api", *how):
        self.git(self.root, "init", "-q", "--bare", f"{self.root}/{name}.git")
        self.git(self.root, "init", "-q", *how, f"{self.dev}/{name}")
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

    def tree(self, name, branch=None, detached=False, of="api"):
        path = f"{self.trees}/{name}"
        self.git(f"{self.dev}/{of}", "worktree", "add", "-q", *(["--detach"] if detached else ["-b", branch or name]), path, "origin/main")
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
            for f in (path, f"{d}/index", f"{d}/logs/HEAD", f"{d}/reftable/tables.list"):
                if there(f):
                    os.utime(f, (OLD, OLD), follow_symlinks=False)

    def scan(self, path=None):
        r = self.run("scan", "--json", path=path)
        return {l["id"]: l for l in map(json.loads, r.stdout.splitlines()) if l["t"] == "found"}

    def clean(self, *args, code=None, where="", path=None):
        """The last line about each id, after checking the shape of all of them."""
        r = self.run("clean", *args, "--json", path=path)
        return self.lines(r.stdout, r.returncode, self.ids(args), code, where or args[0])

    @staticmethod
    def ids(args):
        """The ids in what `clean` is told, without the reasons."""
        return [a for i, a in enumerate(args) if not a.startswith("--") and (i < 2 or args[i - 2] != "--looked")]

    def seen(self, *ids):
        """What `clean` is told by who has looked at each of these: the reason is the one of now."""
        ends = self.clean(*ids, "--dry-run")
        return [x for i in ids for x in ("--looked", i, ends[i]["why"].removeprefix("Look first: "))]

    @staticmethod
    def looked(ids, why="as they say"):
        return [x for i in ids for x in ("--looked", i, why)]

    def lines(self, text, got, ids, code, where):
        lines = [json.loads(x) for x in text.splitlines()]
        check(all(list(l) == FIELDS for l in lines), f"{where}: every line has every field")
        check([l["t"] for l in lines][:1] == ["disk"] and [l["t"] for l in lines][-2:] == ["disk", "done"], f"{where}: disk first, disk and done last")
        ends, open_, went = {}, None, {}
        for l in lines[1:-2]:
            if l["t"] == "started":
                check(open_ is None, f"{where}: one at a time")
                open_ = l["id"]
            elif l["t"] == "going":
                check(open_ == l["id"] and l["bytes"] >= went.get(l["id"], 0), f"{where}: {l['id']} goes between its start and its end, and only forward")
                went[l["id"]] = l["bytes"]
            elif l["t"] != "warning":
                check(l["t"] != "gone" or l["id"] in went, f"{where}: {l['id']} was going before it was gone")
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

    def hook(self, name, text, turn=1):
        """Runs just before what `name` says is asked, when it's asked for the time number `turn`."""
        later = f"{self.root}/hooks/{name}"
        for i in range(turn - 1):
            wait = write(f"{later}.{i}", text)
            text = f"mv '{wait}' '{later}'"
        write(later, text)

    def breaks(self, tool, when=""):
        """A PATH where a tool fails: always, or when it's asked about `when`."""
        at = f"{self.root}/broken-{tool}{when}"
        write(f"{at}/{tool}", f'#!/bin/bash\ncase "$*" in *"{when}"*) echo broken >&2; exit 1 ;; esac\nexec "{SHIMS}/{tool}" "$@"\n')
        os.chmod(f"{at}/{tool}", 0o755)
        return at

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
        for f in ("lib/a.g.dart", "lib/[a].g.dart", ".next/x/new.js", "lib/new [b]*.g.dart"):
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
    rehearsal = h.clean(W("plain"), W(odd), W("generated"), W("new-file"), W("env"), *h.seen(W("lockfile"), W("orphan")), "--dry-run", code=1)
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
        W("new-file"), W("new-commit"), W("locked"), f"worktree:{api}", f"worktree:{h.dev}", f"worktree:{h.home}", "worktree:/", "worktree:", "worktree",
        f"worktree:{h.trees}/../api/plain", f"worktree:{h.trees}/./plain", f"worktree:{h.trees}/plain/", f"worktree:{h.home}/link/plain", f"worktree:{h.trees}/PLAIN", f"worktree:{h.root}/unseen",
        f"worktree:{h.trees}/plain/lib", W("nobody"), h.trees, "/", "..", "cache:all", f"cache:{h.home}", f"cache:project-builds:{api}", f"cache:npm:{h.home}", W("away"),
    ]
    before = h.picture()
    # The scan can't know that its repository is only away, and who looks could agree.
    looked = h.clean(*h.looked(made_up), "--looked", W("away"), f[W("away")]["why"], code=1, where="made-up ids")
    for i in made_up:
        check(looked[i]["t"] == "refused" and looked[i]["why"], f"refused: {i}: {looked[i]}")
    for n, why in (("new-file", "1 file has"), ("new-commit", "1 commit is"), ("locked", "locked"), ("away", "isn't connected")):
        h.expect(looked, W(n), "refused", why)
    same(before, h.picture(), "refused ids")
    for id, why in ((W("lockfile"), "Only lockfiles"), (W("env"), ".env.local"), (W("now-look"), ".env.local"), (W("hidden"), "a.txt"), (W("orphan"), "gone")):
        check(why in h.expect(h.clean(id, code=1), id, "refused", "Look first: ")["why"], f"{id} says {why}")

    # Something changes between the judgement and git's removal, even if git was told to be quiet about it.
    h.git(api, "config", "status.showUntrackedFiles", "no")
    h.hook("remove-race-file", f"echo mine > '{p['race-file']}/just now.txt'")
    h.hook("remove-race-both", f"echo mine > '{p['race-both']}/just now.txt'")
    h.hook("remove-race-lock", f"{GIT} -C '{api}' worktree lock '{p['race-lock']}'")
    # The reference is made after the judgement: whoever commits right then is noticed.
    ends = h.clean(W("race-file"), W("race-both"), W("race-lock"), code=1)
    h.expect(ends, W("race-file"), "failed", "it says that something in it isn't committed")
    h.expect(ends, W("race-lock"), "failed", "it says that it's locked")
    h.expect(ends, W("race-both"), "partly", "5 generated files and lockfiles were put back")
    check(read(f"{p['race-file']}/just now.txt") == "mine\n" and read(f"{p['race-both']}/just now.txt") == "mine\n", "a file of the last moment is still there")
    # Git's own lock keeps everybody out of it, unless somebody takes that away.
    h.hook("ref-api", f"cd '{p['race-commit']}' && rm '{api}/.git/worktrees/race-commit/HEAD.lock' && echo new > late.txt && {GIT} add late.txt && {GIT} commit -qm late")
    h.expect(h.clean(W("race-commit"), code=1), W("race-commit"), "failed", "another commit")
    check(there(f"{p['race-commit']}/late.txt"), "a commit of the last moment is still there")
    check(h.git(api, "for-each-ref", "refs/drainula") == "", "what didn't go leaves no reference")

    h.git(api, "config", "--unset", "status.showUntrackedFiles")

    # What goes, and nothing else.
    chosen = [p["plain"], p[odd], p["generated"], p["lockfile"], p["env"], f"{h.trees}/orphan"]
    before = h.picture(*chosen, f"{h.home}/.Trash")
    ends = h.clean(W("plain"), W(odd), W("plain"), W("generated"), *h.seen(W("lockfile"), W("env"), W("orphan")), code=0)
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
            f.write(json.dumps({**h.records()[0], "n": n, "state": "gone", "place": f"{h.trees}/far", key: "/Volumes/A disk that is away/x"}) + "\n")
    restore(70, 1, "isn't connected")
    restore(71, 1, "isn't connected")
    restore("99", 1, "has no 99")
    for args in ([], ["x"], ["1", "2"], ["-1"]):
        check(h.run("restore", *args).returncode == 2, f"restore {args} is misused")
    check({r["n"]: r["state"] for r in h.records()}[number["same"]] == "restored", "the history says it's back")
    # A worktree that came back can go again.
    h.age(p["same"])
    h.expect(h.clean(f"worktree:{p['same']}", code=0), f"worktree:{p['same']}", "gone")

    # A repository may keep its large files elsewhere, and asking for them needs a network: the filter
    # that would is one that fails here, and making a worktree again must not run it. Its pointer is
    # all there is to put back.
    asked = f"{h.root}/asked"
    lfs = write(f"{h.root}/lfs", f"#!/bin/bash\ntouch '{asked}'\nexit 1\n")
    os.chmod(lfs, 0o755)
    pointer = "version https://git-lfs.github.com/spec/v1\noid sha256:" + "0" * 64 + "\nsize 3\n"
    write(f"{api}/.gitattributes", "*.bin filter=lfs diff=lfs merge=lfs -text\n")
    write(f"{api}/media.bin", pointer)
    h.git(api, "add", "-A")
    h.git(api, "commit", "-qm", "a large file kept elsewhere")
    h.git(api, "push", "-q", "origin", "main")
    h.git(api, "fetch", "-q")
    kept_elsewhere = h.tree("pointer")
    h.age(kept_elsewhere)
    at = h.git(kept_elsewhere, "rev-parse", "HEAD")
    h.expect(h.clean(f"worktree:{kept_elsewhere}", code=0), f"worktree:{kept_elsewhere}", "gone")
    for k in ("clean", "smudge", "process"):
        h.git(api, "config", f"filter.lfs.{k}", lfs)
    h.git(api, "config", "filter.lfs.required", "true")
    restore(max(r["n"] for r in h.records() if r["id"] == f"worktree:{kept_elsewhere}"), 0, "", branch="pointer", commit=at)
    check(read(f"{kept_elsewhere}/media.bin") == pointer, "a large file kept elsewhere comes back as its pointer")
    check(not there(asked), "and nothing went looking for it")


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
    # More levels than there are times a folder is read again.
    deep(f"{npm}/deep", 1500)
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
    cannot = {"cache:swiftpm": "git repository", "cache:dart-server": "couldn't be looked into", "cache:pnpm": "whole disk"}
    whys = {i: l["why"] for i, l in h.scan().items()}
    for how in (["--dry-run"], []):
        ends = h.clean(*[x for i in cannot for x in ("--looked", i, whys[i])], *how, code=1, where="caches that can't go")
        for id, why in cannot.items():
            h.expect(ends, id, "refused", why)
    same(before, h.picture(), "caches that can't go")
    check(h.records() == [], "what is refused isn't in the history")

    old, phone, build = f"cache:claude-versions:{versions}/2.1.9", f"cache:device-support:{phones}/iPhone16,1 27.2 (24B1)", f"cache:project-builds:{app}/build"
    goes = {"cache:npm": npm, "cache:derived-data": f"{other}/DerivedData/a", gradle: f"{h.home}/.gradle/caches", "cache:huggingface": f"{h.home}/.cache/huggingface/hub", old: f"{versions}/2.1.9", phone: f"{phones}/iPhone16,1 27.2 (24B1)", build: f"{app}/build"}
    sizes = h.clean("cache:npm", "cache:derived-data", "--dry-run", code=0)
    check(sizes["cache:npm"]["bytes"] > 3000000, "the rehearsal measures a cache")
    same(before, h.picture(), "a rehearsal of caches")
    before = h.picture(*goes.values())
    ends = h.clean(*[x for i in goes for x in ("--looked", i, whys[i])], code=0, where="caches that go")
    for id, path in goes.items():
        h.expect(ends, id, "gone")
        check(not there(path), f"{path} is gone")
    after = h.picture(*goes.values())
    # The file with two names lost one.
    same(before, after, "caches that go")
    check(3000000 < ends["cache:npm"]["bytes"] < 9000000 and ends[build]["bytes"] >= 60 << 20, "how much came free")
    check(os.path.islink(f"{L}/Developer/Xcode/DerivedData") and os.listdir(f"{other}/DerivedData") == [], "a cache behind a link is emptied, and the link stays")

    ends = h.clean(*h.looked(["cache:uv"]), "cache:chrome-model", code=1)
    h.expect(ends, "cache:uv", "refused", "disk is mounted inside")
    check(there(f"{h.home}/.cache/uv/one"), "a cache with a disk inside stays whole")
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
if "renames" in sys.argv:
    def rename(*_):
        # Asked again it wouldn't quit, as while it saves something. The pid and the start stay.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        os.execv(sys.executable, [sys.executable, sys.argv[0], "quitting"])
    signal.signal(signal.SIGTERM, rename)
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
    ends = h.clean(*h.looked(never), "running:sim:AAAA-1", code=1, where="programs that stay")
    for i in never + ["running:sim:AAAA-1"]:
        check(ends[i]["t"] == "refused", f"refused: {ends[i]}")
    h.expect(ends, ID("plain", OLD + 6), "refused", "doesn't find")
    h.expect(ends, "running:sim:AAAA-1", "refused", "Look first")
    check(h.clean(ID("plain"), "--dry-run", code=0)[ID("plain")]["t"] == "would", "a rehearsal with a program")
    check(all(alive(p) for p in pids.values()), "nobody was asked to quit")
    check(not any(l.startswith("simctl shutdown") for l in read(f"{T}/xcrun-log").splitlines()), "no simulator either")

    # From one question to the next the pid is another program's.
    write(f"{h.root}/reuse-{pids['reused']}")
    ends = h.clean(ID("reused"), "--dry-run", code=1)
    h.expect(ends, ID("reused"), "refused", "isn't the same program")
    ends = h.clean(ID("reused"), ID("plain"), ID("parent"), ID("stubborn"), *h.seen("running:sim:AAAA-1", "running:sim:STUCK"), code=1)
    h.expect(ends, ID("reused"), "refused", "isn't the same program")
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
        said = [run.stdout.readline() for _ in range(3)]
        check([json.loads(l)["t"] for l in said] == ["disk", "started", "going"], "each line comes as soon as it's known")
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
    for args in ([], ["--dry-run"], ["--looked"], ["--looked", W("c")], ["--looked", W("c"), "--dry-run"], ["--looked", W("c"), ""], [W("c"), "--force"], [W("c"), "--dry"]):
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
    h.expect(h.clean("--looked", G("7.1"), "whatever", code=1, where="looked at one in use"), G("7.1"), "refused", "Used by new")
    same(before, h.picture(), "versions that stay")

    goes = [f"{dists}/gradle-7.0-bin", f"{nodes}/v20.1.0"]
    before = h.picture(*goes)
    ends = h.clean(G("7.0"), *h.seen(N("20.1.0")), code=0, where="versions that go")
    for id, path in zip((G("7.0"), N("20.1.0")), goes):
        h.expect(ends, id, "gone")
        check(not there(path), f"{path} is gone")
    same(before, h.picture(*goes), "versions that go")

    # Three more: the projects are looked at once for all, and again right before each goes. Of git
    # only the worktrees are asked.
    h.tree("one")
    for v in ("5.0", "5.1", "5.2"):
        write(f"{dists}/gradle-{v}-bin/x/gradle-{v}/lib/a.jar")
    write(f"{h.root}/asks/git", f'#!/bin/bash\necho "$*" >> "{h.root}/git-asked"\nexec "{SHIMS}/git" "$@"\n')
    os.chmod(f"{h.root}/asks/git", 0o755)
    ends = h.clean(G("5.0"), G("5.1"), G("5.2"), code=0, path=f"{h.root}/asks", where="many versions")
    asked = read(f"{h.root}/git-asked").splitlines()
    check(all(l["t"] == "gone" for l in ends.values()) and len(asked) == 4 and all("worktree list" in l for l in asked), f"what git was asked for three versions: {asked}")
    # A project that begins to ask for one while another goes is still heard.
    for v in ("5.0", "5.1"):
        write(f"{dists}/gradle-{v}-bin/x/gradle-{v}/lib/a.jar")
    late = f"{h.dev}/late/gradle/wrapper"
    h.hook("lsof", f"mkdir -p '{late}' && echo 'distributionUrl=https\\://example.com/gradle-5.1-bin.zip' > '{late}/gradle-wrapper.properties'", turn=4)
    ends = h.clean(G("5.0"), G("5.1"), code=1, where="asked for at the last moment")
    h.expect(ends, G("5.0"), "gone")
    h.expect(ends, G("5.1"), "refused", "Used by late")


def sdks():
    h = Home("sdks")
    api = h.repository()
    fvm, nvm, pyenv = f"{h.home}/fvm/versions", f"{h.home}/.nvm", f"{h.home}/.pyenv"
    F, N, P = (lambda v: f"cache:flutter-versions:{fvm}/{v}"), (lambda v: f"cache:node-versions:{nvm}/versions/node/v{v}"), (lambda v: f"cache:python-versions:{pyenv}/versions/{v}")
    # What the SDKs are cloned from, and FVM's way: each with a repository of its own.
    source = f"{h.root}/flutter"
    h.git(h.root, "init", "-q", source)
    write(f"{source}/.gitignore", "/bin/cache/\n")
    write(f"{source}/bin/flutter")
    h.git(source, "add", "-A")
    h.git(source, "commit", "-qm", "one")
    for v in ("3.0.0", "3.1.0", "3.2.0", "3.3.0", "3.4.0", "3.5.0", "3.9.0", "2.1.0", "2.2.0", "2.3.0", "2.4.0", "2.5.0", "1.0.0", "1.1.0"):
        h.git(h.root, "clone", "-q", source, f"{fvm}/{v}")
        write(f"{fvm}/{v}/bin/cache/dart")
    write(f"{fvm}/3.1.0/bin/flutter", "patched\n")
    h.commit(f"{fvm}/3.2.0")
    write(f"{fvm}/3.3.0/bin/flutter", "patched\n")
    h.git(f"{fvm}/3.3.0", "stash", "-q")
    write(f"{fvm}/3.4.0/.git/HEAD", "broken\n")
    # Changes that git was told not to talk about, for all repositories or for this one.
    h.git(h.root, "config", "--global", "status.showUntrackedFiles", "no")
    h.git(h.root, "config", "--global", "core.excludesFile", write(f"{h.home}/ignored", "*.patch\n"))
    write(f"{fvm}/2.1.0/lib/mine.dart")
    write(f"{fvm}/2.2.0/mine.patch")
    write(f"{fvm}/2.3.0/notes")
    write(f"{fvm}/2.3.0/.git/info/exclude", "notes\n")
    h.git(f"{fvm}/2.4.0", "update-index", "--assume-unchanged", "bin/flutter")
    write(f"{fvm}/2.4.0/bin/flutter", "patched\n")
    # Without it this one would be broken.
    h.git(f"{fvm}/2.5.0", "worktree", "add", "-q", f"{h.root}/of 2.5.0", "-b", "mine")
    # What isn't of the SDK, where the SDK itself keeps things that git ignores.
    guest = f"{fvm}/1.0.0/bin/cache/guest"
    h.git(api, "worktree", "add", "-q", "-b", "guest", guest)
    disk(h, "inside", f"{fvm}/1.1.0/bin/cache/disk")
    # nvm and pyenv are clones themselves, and what they install is inside.
    for at, sign, versions in ((f"{nvm}", "bin/node", ("versions/node/v20.1.0", "versions/node/v22.1.0")), (pyenv, "bin/python3", ("versions/3.10.1", "versions/3.12.1"))):
        h.git(h.root, "clone", "-q", source, at)
        for v in versions:
            write(f"{at}/{v}/{sign}")
    # A folder of versions that somebody keeps in a repository, and one version that is a link there.
    mine = f"{h.root}/dotfiles"
    h.git(h.root, "init", "-q", mine)
    for v in ("1.80.0", "1.90.0"):
        write(f"{mine}/toolchains/{v}-aarch64-apple-darwin/bin/rustc")
    os.makedirs(f"{h.home}/.rustup")
    os.symlink(f"{mine}/toolchains", f"{h.home}/.rustup/toolchains")
    write(f"{mine}/3.6.0/bin/flutter")
    os.symlink(f"{mine}/3.6.0", f"{fvm}/3.6.0")
    rust = f"cache:rust-versions:{h.home}/.rustup/toolchains/1.80.0-aarch64-apple-darwin"

    found = h.scan()
    for id, verdict, why in (*((F(f"2.{i}.0"), "look", "Somebody changed it: git has 1 file") for i in (1, 2, 3, 4)), (F("2.5.0"), "look", "worktrees"), (F("3.0.0"), "look", "No project"), (F("3.1.0"), "look", "Somebody changed it: git has 1 file"), (F("3.2.0"), "look", "commits that are nowhere else"), (F("3.3.0"), "look", "commits that are nowhere else"), (F("3.4.0"), "look", "Git couldn't say"), (F("3.9.0"), "stays", "newest"), (N("20.1.0"), "look", ""), (P("3.10.1"), "look", ""), (rust, "look", "")):
        l = found.get(id, {"verdict": "nothing", "why": ""})
        check(l["verdict"] == verdict and why in l["why"], f"scan: {id}: wanted {verdict} {why!r}, got {l['verdict']}: {l['why']}")
    check("Somebody" not in found[F("3.0.0")]["why"] and "nowhere" not in found[F("3.0.0")]["why"], "one that nobody touched isn't said to be changed")
    check(F("3.6.0") not in found, "a version that is a link isn't a find")

    before = h.picture()
    looked = lambda i: ("--looked", i, found[i]["why"] if i in found else "whatever")
    ends = h.clean(*looked(rust), *looked(F("1.0.0")), *looked(F("1.1.0")), *looked(F("3.6.0")), *looked(F("3.4.0")), F("3.1.0"), code=1, where="sdks that stay")
    h.expect(ends, rust, "refused", "git repository")
    h.expect(ends, F("1.0.0"), "refused", "A worktree of another repository is inside it")
    h.expect(ends, F("1.1.0"), "refused", "Another disk is mounted inside it")
    h.expect(ends, F("3.6.0"), "refused", "doesn't find")
    h.expect(ends, F("3.4.0"), "refused", "having looked doesn't change that")
    h.expect(ends, F("3.1.0"), "refused", "Look first: Somebody changed it")
    # Patched after somebody looked.
    write(f"{fvm}/3.5.0/bin/flutter", "patched\n")
    h.expect(h.clean(*looked(F("3.5.0")), code=1), F("3.5.0"), "refused", "Look again, it isn't the reason you saw: Somebody changed it")
    same(before, h.picture() | {f"{fvm}/3.5.0/bin/flutter": before[f"{fvm}/3.5.0/bin/flutter"]}, "sdks that stay")

    goes = {F("3.0.0"): f"{fvm}/3.0.0", N("20.1.0"): f"{nvm}/versions/node/v20.1.0", P("3.10.1"): f"{pyenv}/versions/3.10.1"}
    before = h.picture(*goes.values())
    ends = h.clean(*[x for i in goes for x in looked(i)], code=0, where="sdks that go")
    for id, path in goes.items():
        h.expect(ends, id, "gone")
        check(not there(path), f"{path} is gone")
    same(before, h.picture(*goes.values()), "sdks that go")

    # What couldn't be read may ask for any of them, and nobody can agree to that.
    shut = write(f"{h.dev}/shut/.nvmrc", "20\n")
    write(f"{nvm}/versions/node/v20.1.0/bin/node")
    write(f"{pyenv}/versions/3.10.1/bin/python3")
    for path, id in ((shut, N("20.1.0")), (os.path.dirname(shut), P("3.10.1")), (write(f"{nvm}/alias/mine", "22\n"), N("20.1.0"))):
        mode = stat.S_IMODE(os.stat(path).st_mode)
        os.chmod(path, 0)
        l = h.scan()[id]
        check(l["verdict"] == "look" and "couldn't be read" in l["why"], f"scan: {path} is closed: {l}")
        end = h.expect(h.clean("--looked", id, l["why"], code=1, where=f"{path} is closed"), id, "refused", "couldn't be read")
        check("having looked doesn't change that" in end["why"] and end["verdict"] == "", f"nobody can agree to it: {end}")
        os.chmod(path, mode)
        os.remove(path) if os.path.isfile(path) else shutil.rmtree(path)
    check(there(f"{nvm}/versions/node/v20.1.0") and there(f"{pyenv}/versions/3.10.1"), "and they're still there")

    # An alias that leads nowhere is only a doubt, or nothing could ever go.
    fnm = f"{h.home}/.local/share/fnm"
    os.makedirs(f"{fnm}/aliases")
    os.symlink(f"{fnm}/node-versions/v1.0.0/installation", f"{fnm}/aliases/gone")
    l = h.scan()[N("20.1.0")]
    check(l["verdict"] == "look" and "couldn't" not in l["why"], f"scan: an alias that leads nowhere: {l}")
    h.expect(h.clean("--looked", N("20.1.0"), l["why"], code=0, where="an alias that leads nowhere"), N("20.1.0"), "gone")


# ---- links, and folders that aren't what they seem -----------------------------------------------
def deep(path, levels, each=lambda i, at: None):
    """A chain of folders longer than a path can be written."""
    os.makedirs(path)
    at = os.open(path, os.O_RDONLY)
    for i in range(levels):
        each(i, at)
        os.mkdir("deep", dir_fd=at)
        inner = os.open("deep", os.O_RDONLY, dir_fd=at)
        os.close(at)
        at = inner
    os.close(os.open("bottom", os.O_CREAT | os.O_WRONLY, dir_fd=at))
    os.close(at)


def links():
    h = Home("links")
    L = f"{h.home}/Library"
    # A repository that is itself one of the folders to look in, and one that is a whole disk.
    write(f"{h.home}/.config/drainula/config.toml", '[look]\nfolders = ["~/Developer", "~/work/repo"]\n')
    chosen, volume = f"{h.home}/work/repo", disk(h, "volume")
    for repo in (chosen, volume):
        h.git(h.root, "init", "-q", repo)
        write(f"{repo}/src/main.c")
    link = lambda to, at: (os.makedirs(os.path.dirname(at), exist_ok=True), os.symlink(to, at))
    link(f"{chosen}/src", f"{L}/Caches/org.swift.swiftpm")
    link(f"{volume}/src", f"{h.home}/.npm/_cacache")
    link("/nowhere/at all", f"{L}/Caches/CocoaPods")
    link(write(f"{h.root}/a file"), f"{L}/Caches/Homebrew")
    # Its repository is gone, and it's on another disk than the Trash.
    api, far = h.repository(), disk(h, "far", f"{h.dev}/far")
    h.git(h.root, "clone", "-q", api, f"{h.root}/gone")
    h.git(f"{h.root}/gone", "worktree", "add", "-q", "-b", "orphan", f"{far}/orphan")
    shutil.rmtree(f"{h.root}/gone")
    h.age(f"{far}/orphan")
    cannot = {"cache:swiftpm": "git repository", "cache:npm": "git repository", "cache:cocoapods": "isn't there", "cache:homebrew": "no folder", f"worktree:{far}/orphan": "another disk than the Trash"}
    whys = {i: l["why"] for i, l in h.scan().items()}
    before = h.picture()
    for how in (["--dry-run"], []):
        ends = h.clean(*[x for i in cannot for x in ("--looked", i, whys[i])], *how, code=1, where=f"links that can't go {how}")
        for id, why in cannot.items():
            h.expect(ends, id, "refused", why)
    same(before, h.picture(), "links that can't go")
    check(h.records() == [], "what is refused isn't in the history")

    # While the second judgement is made, something else takes the place of what the first was about.
    gradle, data, model = f"{h.home}/.gradle/caches", f"{L}/Developer/Xcode/DerivedData", f"{L}/Application Support/Google/Chrome/OptGuideOnDeviceModel"
    write(f"{gradle}/x")
    link(os.path.dirname(write(f"{h.root}/builds/x")), data)
    write(f"{model}/x")
    theirs = [write(f"{h.root}/theirs-{i}/file") for i in range(3)]
    for id, at, put in (
        ("cache:gradle", gradle, f"ln -s '{h.root}/theirs-0' '{gradle}'"),
        ("cache:derived-data", data, f"ln -s '{h.root}/theirs-1' '{data}'"),
        ("cache:chrome-model", model, f"mv '{h.root}/theirs-2' '{model}'"),
    ):
        h.hook("lsof", f"mv '{at}' '{at} before' && {put}", turn=2)
        h.expect(h.clean(id, code=1), id, "refused", "Something changed")
        check(there(f"{h.root}/hooks/ran-lsof.1") or there(f"{h.root}/hooks/ran-lsof"), f"{id} was swapped")
    check(there(theirs[0]) and there(theirs[1]) and there(f"{model}/file") and there(f"{gradle} before/x") and there(f"{h.root}/builds/x"), "what took the place of a cache is still there")
    check(h.records() == [], "nor is what changed")

    # Something that can't go, deeper than where folders are taken to the top.
    shutil.rmtree(model)
    def protect(i, at):
        if i in (100, 700):
            os.close(os.open(f"protected-{i}", os.O_CREAT | os.O_WRONLY, dir_fd=at))
            fd = os.open(f"protected-{i}", os.O_RDONLY, dir_fd=at)
            subprocess.run([PY, "-c", "import ctypes, sys; sys.exit(ctypes.CDLL(None).fchflags(int(sys.argv[1]), 2))", str(fd)], pass_fds=[fd], check=True)
            os.close(fd)
        if i % 50 == 0:
            os.close(os.open("goes", os.O_CREAT | os.O_WRONLY, dir_fd=at))
    deep(f"{model}/deep", 1500, protect)
    ends = h.clean("cache:chrome-model", code=1)
    left = subprocess.run(["/usr/bin/find", ".", "-type", "f"], cwd=model, capture_output=True, text=True).stdout.splitlines()
    h.expect(ends, "cache:chrome-model", "partly", "2 things couldn't be removed")
    check(sorted(os.path.basename(x) for x in left) == ["protected-100", "protected-700"], f"all but what is protected went from the deep folders: {left}")


# ---- who looked, and at what ---------------------------------------------------------------------
def consent():
    h = Home("consent")
    api = h.repository()
    W = lambda n: f"worktree:{h.trees}/{n}"
    # A name for each way of quoting, and one that would play with the terminal.
    odd = ["it's \"$HOME\" `x` \\ !è", "a\nb' \\ \x1b[31m$x è"]
    p = {n: h.tree(n, f"b{i}") for i, n in enumerate(["env", "lock", "plain", *odd, "refused " + odd[0], "refused " + odd[1]])}
    for n in p:
        if n not in ("lock", "plain"):
            write(f"{p[n]}/.env.local", "SECRET=1\n")
    write(f"{p['env']}/.env.it's", "SECRET=1\n")
    write(f"{p['lock']}/pubspec.lock", "two\n")
    write(f"{h.home}/.cache/huggingface/hub/model")
    write(f"{h.home}/.gradle/caches/x")
    app = f"{h.dev}/app"
    h.git(h.dev, "init", "-q", app)
    write(f"{app}/.gitignore", "build\n")
    write(f"{app}/pubspec.yaml")
    big(f"{app}/build/big", 60)
    program = start(h, h.root, "", script="files-mcp.py")
    h.age(*p.values())
    running, model, gradle, build = f"running:{program}:{OLD + 5}", "cache:huggingface", "cache:gradle", f"cache:project-builds:{app}/build"

    # A question that fails is never something to agree to, though the scan says to look.
    db = f"{h.home}/.t3/userdata/statev2.sqlite"
    every = [W("env"), W("plain"), model, gradle, build, running, "running:sim:AAAA-1"]
    before = h.picture()
    found = h.scan()
    breaks = {
        "ps": (h.breaks("ps"), [model, gradle, build, running, "running:sim:AAAA-1"]),
        "lsof": (h.breaks("lsof"), [W("env"), W("plain"), model, gradle, build, running]),
        "launchctl": (h.breaks("launchctl"), [running]),
        "connections": (h.breaks("lsof", "-iTCP"), [running]),
        "folders": (h.breaks("lsof", "-d cwd"), [running]),
        "xcrun": (h.breaks("xcrun"), ["running:sim:AAAA-1"]),
        "T3 Code": (None, [W("env"), W("plain")]),
    }
    agreed = 0
    for who, (path, ids) in breaks.items():
        if who == "T3 Code":
            write(db, "not a database\n" * 100)
        now = h.scan(path)
        agreed += sum(now.get(i, {}).get("verdict") == "look" for i in ids)
        ends = h.clean(*[x for i in ids for x in ("--looked", i, now.get(i, found[i])["why"])], code=1, path=path, where=f"{who} fails")
        for i in ids:
            h.expect(ends, i, "refused", "couldn't")
            check(ends[i]["verdict"] == "" and "Look" not in ends[i]["why"], f"{who} fails: nobody can agree to {i}: {ends[i]}")
    os.remove(db)
    check(agreed >= 8, f"the scan said to look at them: {agreed}")
    shutil.rmtree(os.path.dirname(db))
    same({k: v for k, v in before.items() if not k.startswith(f"{h.root}/broken")}, {k: v for k, v in h.picture(os.path.dirname(db)).items() if not k.startswith(f"{h.root}/broken")}, "failed questions")
    check(alive(program) and h.records() == [], "nobody was asked to quit")

    # The reason is another by now.
    why = {i: h.seen(i)[2] for i in (W("env"), W("lock"))}
    write(f"{p['env']}/.env.prod", "SECRET=1\n")
    h.age(p["env"])
    h.expect(h.clean("--looked", W("env"), why[W("env")], code=1), W("env"), "refused", "Look again, it isn't the reason you saw: Git ignores")
    h.expect(h.clean("--looked", W("env"), why[W("env")], "--dry-run", code=1), W("env"), "refused", ".env.prod")
    ends = h.clean("--looked", W("env"), why[W("lock")], "--looked", W("lock"), why[W("lock")] + " ", code=1)
    for i in (W("env"), W("lock")):
        h.expect(ends, i, "refused", "Look again")
    h.expect(h.clean("--looked", W("env"), "yes", W("env"), code=1), W("env"), "refused", "Look again")
    check(there(p["env"]) and there(p["lock"]), "an old reason removes nothing")
    # Who had nothing to look at agreed to nothing: a find that goes may go.
    h.expect(h.clean("--looked", W("plain"), "whatever", code=0), W("plain"), "gone")

    # The command that is printed can be copied as it is, from the scan and from a refusal.
    os.makedirs(f"{h.root}/on the path")
    os.symlink(BIN, f"{h.root}/on the path/drainula")
    env = {**h.env, "PATH": f"{h.root}/on the path:{h.env['PATH']}"}
    printed = h.run("scan").stdout
    check("\x1b" not in printed, "a name doesn't play with the terminal")
    commands = [l.strip() for l in printed.splitlines() if l.strip().startswith("drainula clean --looked ")]
    asked = {n: h.run("clean", W(n)).stdout for n in p if n.startswith("refused ")}
    check(all("\x1b" not in x for x in asked.values()), "nor in a refusal")
    def copy(command, shell, n):
        r = subprocess.run([shell, *(["-f"] if shell == "zsh" else ["--norc"]), "-c", command], env=env, cwd="/", capture_output=True, text=True)
        check(r.returncode == 0 and not there(p[n]), f"copied into {shell}: {command!r}: {r.returncode} {r.stdout} {r.stderr}")
    # Which one is about which is known by its last word but one, whatever the quotes.
    for n in odd:
        mine = [c for c in commands if ("x1b" in c) == ("\x1b" in n) and "refused " not in c and "api/env" not in c and "worktree:" in c and "lock" not in c.split(" ")[3]]
        check(len(mine) == 1, f"one command for {n!r}: {commands}")
        copy(mine[0], "zsh" if n is odd[0] else "bash", n)
    for n, text in asked.items():
        mine = [l.strip() for l in text.splitlines() if l.strip().startswith("drainula clean --looked ")]
        check(len(mine) == 1, f"one command in {text!r}")
        copy(mine[0], "bash" if n.endswith(odd[0]) else "zsh", n)
    stop(program)


# ---- the worst moments ---------------------------------------------------------------------------
def moments():
    h = Home("moments")
    api = h.repository()
    names = ["env-late", "file-late", "move-gen", "shut-gen", "half-gen", "commit-late", "commit-ref", "stale", "slow", "after", "unheard", "main-late"]
    p = {n: h.tree(n, detached=n.startswith("commit-")) for n in names}
    W = lambda n: f"worktree:{p[n]}"
    for n in ("file-late", "move-gen", "shut-gen", "half-gen"):
        write(f"{p[n]}/lib/a.g.dart", "generated\n")
        write(f"{p[n]}/lib/new.g.dart", "generated\n")
    write(f"{p['shut-gen']}/aaa/new.g.dart", "generated\n")
    write(f"{p['half-gen']}/zzz/new.g.dart", "generated\n")
    os.chmod(f"{p['shut-gen']}/aaa", 0o555)
    os.chmod(f"{p['half-gen']}/zzz", 0o555)
    stale = write(f"{api}/.git/worktrees/stale/HEAD.lock", "")
    h.age(*p.values())

    # Between the first judgement and the second. What git ignores is seen only by judging again; one
    # more generated file changes no judgement, and is seen only by reading again.
    h.hook("read-env-late", f"echo SECRET > '{p['env-late']}/.env.local'; touch -t 202601010000 '{p['env-late']}'")
    h.hook("judge-file-late", f"echo generated > '{p['file-late']}/lib/another.g.dart'", turn=2)
    h.expect(h.clean(W("stale"), "--dry-run", code=1), W("stale"), "refused", stale)
    ends = h.clean(W("env-late"), W("file-late"), W("stale"), code=1)
    h.expect(ends, W("env-late"), "refused", "Look first: Git ignores .env.local")
    h.expect(ends, W("file-late"), "refused", "Something changed")
    h.expect(ends, W("stale"), "refused", stale)
    check(read(f"{p['env-late']}/.env.local") == "SECRET\n" and there(f"{p['file-late']}/lib/another.g.dart") and there(stale), "what came between the judgements is still there")
    check(not there(f"{api}/.git/worktrees/env-late/HEAD.lock") and there(f"{p['stale']}/a.txt"), "git's lock is given back, and only by who took it")
    check(h.records() == [], "and none of them is in the history")

    # A rehearsal measures and then judges again, as clean does: what comes between the two is what it
    # says, and what it never does is take the lock or write the history.
    p["rehearse-late"] = h.tree("rehearse-late")
    h.age(p["rehearse-late"])
    h.hook("judge-rehearse-late", f"echo SECRET > '{p['rehearse-late']}/.env.local'; touch -t 202601010000 '{p['rehearse-late']}'", turn=2)
    h.expect(h.clean(W("after"), "--dry-run", code=0), W("after"), "would")
    h.expect(h.clean(W("rehearse-late"), "--dry-run", code=1), W("rehearse-late"), "refused", "Look first: Git ignores .env.local")
    check(there(f"{p['rehearse-late']}/a.txt") and read(f"{p['rehearse-late']}/.env.local") == "SECRET\n", "what came between the judgements of a rehearsal is still there")
    check(not there(f"{api}/.git/worktrees/rehearse-late/HEAD.lock") and not there(f"{api}/.git/worktrees/after/HEAD.lock") and h.records() == [], "and a rehearsal takes no lock and writes no history")

    # Somebody else's commit, and generated files that would be put back over it.
    mine = f"rm '{api}/.git/worktrees/move-gen/HEAD.lock' && cd '{p['move-gen']}' && {GIT} commit -qm mine --allow-empty"
    h.hook("ref-api", mine)
    before = h.picture()
    h.expect(h.clean(W("move-gen"), code=1), W("move-gen"), "failed", "another commit")
    same(before, h.picture(), "generated files of who has just committed")
    # The first that can't be put back stops everything.
    ends = h.clean(W("shut-gen"), W("half-gen"), code=1)
    h.expect(ends, W("shut-gen"), "failed", "couldn't be removed")
    h.expect(ends, W("half-gen"), "partly", "1 generated file or lockfile was put back")
    for n in ("shut-gen", "half-gen"):
        check(read(f"{p[n]}/lib/a.g.dart") == "generated\n" and there(f"{p[n]}/.git"), f"{n}: nothing more was put back, and git wasn't asked to remove it")
    check(there(f"{p['shut-gen']}/lib/new.g.dart") and h.git(api, "for-each-ref", "refs/drainula") == "", "and no reference is left")

    # While git removes it, and from the last check on, nobody can commit in it.
    for n, hook in (("commit-late", "remove-commit-late"), ("commit-ref", "ref-api"), ("main-late", "remove-main-late")):
        h.hook(hook, f"cd '{p[n]}'; {GIT} commit -q --allow-empty -m late; echo $? > '{h.root}/{n}'; {GIT} checkout -q --detach HEAD~0; echo $? >> '{h.root}/{n}'")
        h.expect(h.clean(W(n), code=0), W(n), "gone")
        check("0" not in read(f"{h.root}/{n}").split(), f"{n}: nobody could commit: {read(f'{h.root}/{n}')!r}")

    # Interrupted from the keyboard while lsof answers: it isn't taken for one that failed.
    h.hook("lsof", f"touch '{h.root}/asking'; sleep 1")
    run = h.run("clean", W("slow"), W("after"), "--json", wait=False)
    until(lambda: there(f"{h.root}/asking"), "lsof to be asked")
    os.killpg(run.pid, signal.SIGINT)
    ends = h.lines(run.communicate(timeout=60)[0], run.returncode, [W("slow"), W("after")], 1, "interrupted during lsof")
    h.expect(ends, W("slow"), "gone")
    h.expect(ends, W("after"), "left")

    # Nobody reads any more: found out by the line that says it starts, for which there's no room.
    first = len(h.run("clean", W("after"), "--dry-run", "--json").stdout.splitlines()[0]) + 1
    count = len(h.records())
    r, w = os.pipe()
    os.set_blocking(w, False)
    waiting = lambda: (lambda n: (fcntl.ioctl(r, termios.FIONREAD, n), n[0])[1])(array.array("i", [0]))
    for size in (4096, 1):
        try:
            while True:
                os.write(w, b"." * size)
        except BlockingIOError:
            pass
    full = waiting()
    os.read(r, first + 20)
    os.set_blocking(w, True)
    run = subprocess.Popen([BIN, "clean", W("unheard"), "--json"], env=h.env, cwd="/", stdin=subprocess.DEVNULL, stdout=w, stderr=subprocess.DEVNULL, start_new_session=True)
    os.close(w)
    until(lambda: waiting() > full - first - 20, "the first line")
    time.sleep(0.3)
    os.close(r)
    check(run.wait(60) == 1 and there(f"{p['unheard']}/a.txt") and len(h.records()) == count, "what nobody heard about isn't removed")
    # In words nothing is said when it starts, and who reads goes away while it's judged.
    h.hook("lsof", f"touch '{h.root}/judging'; sleep 0.5")
    run = h.run("clean", W("unheard"), wait=False)
    until(lambda: there(f"{h.root}/judging"), "the judgement")
    run.stdout.close()
    check(run.wait(60) == 1 and there(f"{p['unheard']}/a.txt") and len(h.records()) == count, "nor in words")
    run.stderr.close()


# ---- commits left behind, and a removal cut short ------------------------------------------------
def aftermath():
    h = Home("after")
    api, tables = h.repository(), h.repository("tables", "--ref-format=reftable")
    names = ["behind", "cut", "cut-moved", "cut-locked", "cut-behind", "not mine", "space ", "stays"]
    p = {n: h.tree(n, f"b{i}") for i, n in enumerate(names)}
    p["in-tables"] = h.tree("in-tables", detached=True, of="tables")
    p["tables-behind"] = h.tree("tables-behind", of="tables")
    W = lambda n: f"worktree:{p[n]}"
    lost = {}
    def leave(n):
        """Commits that only git's folder for the worktree still names: two in a row, and another."""
        start_, out = h.git(p[n], "rev-parse", "HEAD"), []
        for many in (2, 1):
            h.git(p[n], "checkout", "-q", "--detach", start_)
            for i in range(many):
                tip = h.commit(p[n], f"{n}-{many}-{i}.txt")
            out.append(tip)
        h.git(p[n], "checkout", "-q", branch[n])
        return out
    branch = {n: h.git(p[n], "branch", "--show-current") for n in p}
    for n in ("behind", "tables-behind", "stays"):
        lost[n] = leave(n)
    p["tables-stale"] = h.tree("tables-stale", of="tables")
    stale = write(f"{tables}/.git/worktrees/tables-stale/reftable/tables.list.lock", "")
    write(f"{p['stays']}/lib/a.g.dart", "generated\n")
    # One that seems old and isn't there is dropped by git itself, when it tidies up after a commit.
    h.age(*(p[n] for n in p if n != "not mine"))
    h.hook("remove-in-tables", f"cd '{p['in-tables']}'; {GIT} commit -q --allow-empty -m late; echo $? > '{h.root}/tried'")
    for how in (["--dry-run"], []):
        h.expect(h.clean(W("tables-stale"), *how, code=1), W("tables-stale"), "refused", stale)
    os.remove(stale)
    # It's still there with all it names, though generated files were put back: no reference is left, and
    # nobody says there is.
    h.hook("remove-stays", f"echo mine > '{p['stays']}/mine.txt'")
    h.expect(h.clean(W("stays"), code=1), W("stays"), "partly", "isn't committed")
    r = h.records()[-1]
    check(r["kept_by"] == "" and r["aside"] == [] and h.git(api, "for-each-ref", "refs/drainula") == "" and "kept in" not in h.run("history").stdout, f"what stays names no reference: {r}")
    ids = [W(n) for n in p if n not in ("not mine", "stays", "tables-stale")]
    ends = h.clean(*ids, code=0)
    for i in ids:
        h.expect(ends, i, "gone")
    check(read(f"{h.root}/tried") != "0\n", "nor in a repository that keeps its refs in tables")
    records = {r["id"]: r for r in h.records()}
    for n, repo in (("behind", api), ("tables-behind", tables)):
        r = records[W(n)]
        check(r["aside"] == [f"{r['kept_by']}-1", f"{r['kept_by']}-2"], f"{n}: the history names what keeps them: {r}")
        h.git(repo, "reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all")
        h.git(repo, "gc", "-q", "--prune=now")
        check({h.git(repo, "rev-parse", x) for x in r["aside"]} == set(lost[n]), f"{n}: commits left behind outlive git's cleanup")
        said = json.loads(h.run("restore", str(r["n"]), "--json").stdout)
        check(said["ok"] and said["aside"] == r["aside"] and h.git(p[n], "branch", "--show-current") == branch[n], f"{n}: restore names them: {said}")
        check({h.git(repo, "rev-parse", x) for x in r["aside"]} == set(lost[n]), f"{n}: and they stay")
    check(records[W("cut")]["aside"] == [], "nothing left behind, nothing to name")
    check(records[W("behind")]["aside"][1] in h.run("history").stdout, "the history in words names them")

    # A removal cut short after the folder went: git still lists it.
    n = len(h.records())
    def cut(name, tell=lambda: None):
        nonlocal n
        n += 1
        h.git(api, "worktree", "add", "-q", p[name], branch[name])
        os.utime(f"{api}/.git/worktrees/{name}/gitdir", (OLD, OLD))
        tell()
        shutil.rmtree(p[name])
        with open(h.history, "a") as f:
            f.write(json.dumps({**records[W(name)], "n": n, "state": "started", "why": "", "bytes": 0}) + "\n")
        return n
    listed = lambda: [l[9:] for l in h.git(api, "worktree", "list", "--porcelain").splitlines() if l.startswith("worktree ")]
    shutil.rmtree(p["not mine"])
    at = {
        "cut": cut("cut"),
        "cut-moved": cut("cut-moved", lambda: h.git(p["cut-moved"], "commit", "-q", "--allow-empty", "-m", "newer")),
        "cut-locked": cut("cut-locked", lambda: h.git(api, "worktree", "lock", p["cut-locked"])),
        "cut-behind": cut("cut-behind", lambda: leave("cut-behind")),
    }
    before = listed()
    check(p["cut"] in before and p["not mine"] in before, f"git still lists what isn't there: {before}")
    for name, why in (("cut-moved", "another commit"), ("cut-locked", "locked"), ("cut-behind", "nowhere else")):
        r = h.run("restore", str(at[name]), "--json")
        check(r.returncode == 1 and why in json.loads(r.stdout)["error"] and not there(p[name]), f"restore {name}: wanted {why!r}, got {r.stdout}")
    check(listed() == before, "what is refused is still listed")
    r = json.loads(h.run("restore", str(at["cut"]), "--json").stdout)
    check(r["ok"] and r.get("branch") == branch["cut"] and h.git(p["cut"], "status", "--porcelain") == "", f"back on its branch after a removal cut short: {r}")
    check(sorted(listed()) == sorted(before), "the other entries are as they were")


# ---- a program that changes its title ------------------------------------------------------------
def titles():
    h = Home("titles")
    pid = start(h, h.root, "", script="files-mcp.py", args=["renames"])
    id = f"running:{pid}:{OLD + 5}"
    h.expect(h.clean(id, code=1), id, "failed", "still there after 10 seconds")
    check(alive(pid) and "quitting" in subprocess.run(["/bin/ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout, "another title isn't another program")


# ---- made again, moved, and made again -----------------------------------------------------------
def again():
    h = Home("again")
    api = h.repository()
    names = ["twice", "refused", "v1", "stale"]
    p = {n: h.tree(n) for n in names}
    # Git has them under another spelling than the disk: a folder above is a link now, or changed case.
    for n, was, now in (("behind-link", "wt", "moved"), ("other-case", "Mixed", "mixed")):
        h.git(api, "worktree", "add", "-q", "-b", n, f"{h.dev}/{was}/{n}", "origin/main")
        os.rename(f"{h.dev}/{was}", f"{h.dev}/{now}-")
        os.rename(f"{h.dev}/{now}-", f"{h.dev}/{now}")
        p[n] = f"{h.dev}/{now}/{n}"
    os.symlink("moved", f"{h.dev}/wt")
    # A tag called as a branch, on another commit.
    h.git(api, "tag", "v1", h.git(api, "commit-tree", "-m", "other", "HEAD^{tree}"))
    h.age(*p.values())
    W = lambda n: f"worktree:{p[n]}"
    entry = lambda n: f"{api}/.git/worktrees/{n}"
    listed = lambda: h.git(api, "worktree", "list", "--porcelain")
    def restore(n, code, wanted=""):
        r = h.run("restore", str(n), "--json")
        a = json.loads(r.stdout)
        check(r.returncode == code and wanted in a.get("error", ""), f"restore {n}: wanted {code} {wanted!r}, got {r.returncode} {a}")
        return a
    def stage(at):
        write(f"{at}/a.txt", "staged\n")
        h.git(at, "add", "a.txt")
        write(f"{at}/a.txt", "and more\n")
    def kept(at, name, what):
        check(subprocess.run([GIT, "-C", at, "status", "--porcelain"], capture_output=True, text=True).stdout == "MM a.txt\n" and there(entry(name)) and not there(p[name]), f"{what}: what was staged is still there, and nothing was made")
    def note(number, **fields):
        """One more line about the thing with this number, as if the history had ended there."""
        with open(h.history, "a") as f:
            f.write(json.dumps({**next(r for r in h.records() if r["n"] == number), **fields}) + "\n")

    # Made again, worked in, and moved by hand: the entry is of a worktree somebody uses.
    h.expect(h.clean(W("twice"), code=0), W("twice"), "gone")
    gone = h.records()[0]
    check(restore(1, 0)["branch"] == "twice" and h.records()[0]["kept_by"] == "", "made again, and nothing keeps its commit any more")
    stage(p["twice"])
    os.rename(p["twice"], f"{h.trees}/twice moved")
    before = listed()
    restore(1, 1, "once already")
    kept(f"{h.trees}/twice moved", "twice", "made again twice")
    # The same when the history couldn't say that it had been made again.
    note(1, **gone)
    restore(1, 1, "made there after")
    kept(f"{h.trees}/twice moved", "twice", "made again, without its line")

    # It never went, and was moved since. Then the same with a cleaning cut short before git was asked.
    h.hook("remove-refused", f"{GIT} -C '{api}' worktree lock '{p['refused']}'")
    h.expect(h.clean(W("refused"), code=1), W("refused"), "failed", "it says that it's locked")
    h.git(api, "worktree", "unlock", p["refused"])
    r = h.records()[-1]
    check(r["kept_by"] == "" and r["aside"] == [] and h.git(api, "for-each-ref", "refs/drainula") == "", f"what didn't go names no reference: {r}")
    stage(p["refused"])
    os.rename(p["refused"], f"{h.trees}/refused moved")
    restore(2, 1, "because it wasn't removed")
    kept(f"{h.trees}/refused moved", "refused", "never removed")
    note(2, state="started")
    restore(2, 1, f"it's at {h.trees}/refused moved")
    kept(f"{h.trees}/refused moved", "refused", "moved after a cleaning cut short")
    # On another disk it has another number.
    shutil.copytree(f"{h.trees}/refused moved", f"{h.root}/copy")
    shutil.rmtree(f"{h.trees}/refused moved")
    restore(2, 1, "staged")
    kept(f"{h.root}/copy", "refused", "moved to another disk")
    # Another worktree got the name of the entry.
    h.git(api, "worktree", "remove", "--force", p["refused"])
    h.git(api, "worktree", "add", "-q", "--detach", f"{h.root}/other/refused", "origin/main")
    check(restore(2, 0)["branch"] == "refused" and there(f"{h.root}/other/refused/a.txt") and there(entry("refused")), "another worktree with its name is left alone")

    # Cut short for real: the folder goes, and git can't finish. The one above it goes too when it's
    # empty: then git finds the entry only as it wrote it.
    for n in ("stale", "behind-link", "other-case"):
        name = h.git(p[n], "rev-parse", "--git-dir")
        h.hook(f"remove-{n}", f"rm -rf '{p[n]}'; rmdir '{os.path.dirname(p[n])}'; echo busy > '{name}/locked'")
        h.expect(h.clean(W(n), code=0), W(n), "gone", "Git still lists it")
        os.remove(f"{name}/locked")
        n_ = h.records()[-1]["n"]
        others = [x for x in listed().split("\n\n") if f"/{n}\n" not in x]
        a = restore(n_, 0)
        check(a.get("branch") == n and h.git(p[n], "status", "--porcelain") == "" and h.git(p[n], "branch", "--show-current") == n, f"{n}: back on its branch: {a}")
        check([x for x in listed().split("\n\n") if f"/{n}\n" not in x] == others and len(re.findall(f"(?m)^worktree .*/{n}$", listed())) == 1, f"{n}: listed once, and the others as before")

    # Git gives the branch, whatever a tag is called.
    at = h.git(p["v1"], "rev-parse", "HEAD")
    h.clean(W("v1"), code=0)
    a = restore(h.records()[-1]["n"], 0)
    check(a["branch"] == "v1" and h.git(p["v1"], "symbolic-ref", "HEAD") == "refs/heads/v1" and h.git(p["v1"], "rev-parse", "HEAD") == at and h.git(p["v1"], "status", "--porcelain") == "", f"a branch and a tag with one name: {a}")


# ---- something else inside -----------------------------------------------------------------------
def nested():
    h = Home("nested")
    api = h.repository()
    names = ["outer", "sources", "mounted", "cloned", "late-tree", "late-disk", "host"]
    with open(f"{api}/.gitignore", "a") as f:
        f.write("/build/\n")
    write(f"{api}/pubspec.yaml")
    write(f"{api}/tools/build/index.ts")
    h.git(api, "add", "-A")
    h.git(api, "commit", "-qm", "build")
    h.git(api, "push", "-q", "origin", "main")
    p = {n: h.tree(n) for n in names}
    W = lambda n: f"worktree:{p[n]}"
    def inner(at, name):
        h.git(api, "worktree", "add", "-q", "-b", name, at, "origin/main")
        return write(f"{at}/work.txt", "mine\n")
    mine = [inner(f"{p['outer']}/build/inner", "inner"), inner(f"{api}/build/wt", "wt"), write(f"{p['sources']}/tools/build/new-feature.ts", "mine\n")]
    h.git(api, "worktree", "lock", f"{p['outer']}/build/inner")
    big(f"{api}/build/big", 60)
    mine.append(write(f"{disk(h, 'photos', p['mounted'] + '/build/disk')}/one.jpg", "mine\n"))
    # A submodule that somebody cloned by hand, with a commit of its own.
    sub = f"{p['cloned']}/libs/sub"
    h.git(h.root, "clone", "-q", f"{h.root}/api.git", sub)
    h.git(p["cloned"], "add", "libs/sub")
    h.git(p["cloned"], "commit", "-qm", "sub")
    h.git(p["cloned"], "push", "-q", "origin", "HEAD:refs/heads/with-sub")
    h.git(api, "fetch", "-q")
    h.git(sub, "checkout", "-q", "-b", "mine")
    h.commit(sub)
    h.git(sub, "checkout", "-q", "main")
    # Worktrees of another repository, deep in what is built and in a cache.
    other = h.repository("other")
    for i, at in enumerate((f"{p['host']}/build/a/b/guest", f"{h.home}/.gradle/caches/a/guest")):
        h.git(other, "worktree", "add", "-q", "-b", f"guest-{i}", at, "origin/main")
        mine.append(write(f"{at}/work.txt", "mine\n"))
    npm = f"{h.home}/.npm/_cacache"
    write(f"{npm}/x")
    mine.append(write(f"{disk(h, 'inside', npm + '/disk')}/two.jpg", "mine\n"))
    h.age(*p.values(), f"{p['outer']}/build/inner", f"{api}/build/wt")
    whys = {i: l["why"] for i, l in h.scan().items()}
    cannot = {W("outer"): "worktree is inside", W("sources"): "aren't committed", W("mounted"): "disk is mounted inside", W("cloned"): "submodules", f"cache:project-builds:{api}/build": "worktree is inside", "cache:npm": "disk is mounted inside", W("host"): "of another repository", "cache:gradle": "of another repository"}
    before = h.picture()
    for how in (["--dry-run"], []):
        ends = h.clean(*[x for i in cannot for x in ("--looked", i, whys.get(i, "?") or "?")], *how, code=1, where=f"with something else inside {how}")
        for id, why in cannot.items():
            h.expect(ends, id, "refused", why)
    same(before, h.picture(), "with something else inside")
    check(all(read(f) == "mine\n" for f in mine) and h.records() == [], "work inside something else is still there")

    # It comes after both judgements, just before git is asked to remove it.
    late, image = f"{p['late-tree']}/build/inner", f"{h.root}/late.dmg"
    subprocess.run(["hdiutil", "create", "-quiet", "-size", "4m", "-fs", "HFS+", "-volname", "late", image], check=True)
    os.makedirs(f"{p['late-disk']}/build/disk")
    h.age(p["late-tree"], p["late-disk"])
    h.hook("ref-api", f"{GIT} -C '{api}' worktree add -q -b late '{late}' origin/main; echo mine > '{late}/work.txt'")
    h.expect(h.clean(W("late-tree"), code=1), W("late-tree"), "failed", "worktree is inside")
    h.hook("ref-api", f"hdiutil attach -quiet -nobrowse -mountpoint '{p['late-disk']}/build/disk' '{image}'; echo mine > '{p['late-disk']}/build/disk/three.jpg'")
    h.expect(h.clean(W("late-disk"), code=1), W("late-disk"), "failed", "disk is mounted inside")
    check(read(f"{late}/work.txt") == read(f"{p['late-disk']}/build/disk/three.jpg") == "mine\n", "nor is what came at the last moment touched")


# ---- what can't be read, and a removal whose end nobody can tell ---------------------------------
def unreadable():
    h = Home("unreadable")
    api = h.repository()
    p = {n: h.tree(n) for n in ("sealed", "empty", "went-blur", "entry-blur", "path-blur")}
    W = lambda n: f"worktree:{p[n]}"
    # A folder nobody can read: git says nothing of what is in it, and a worktree of another repository
    # may be there. One that is only empty is another thing.
    os.makedirs(f"{p['sealed']}/closed")
    os.makedirs(f"{p['empty']}/nothing")
    h.age(*p.values())
    at_start = h.git(api, "rev-parse", "HEAD")

    os.chmod(f"{p['sealed']}/closed", 0)
    before = h.picture()
    for how in (["--dry-run"], []):
        ends = h.clean(W("sealed"), *how, code=1, where=f"a folder that can't be read {how}")
        h.expect(ends, W("sealed"), "refused", "couldn't be read")
    same(before, h.picture(), "a folder that can't be read")
    check(there(f"{p['sealed']}/a.txt"), "a worktree with a folder that can't be read is still there")
    check(h.records() == [], "and nothing about it is in the history")
    os.chmod(f"{p['sealed']}/closed", 0o755)
    # Only empty is read, and goes with the rest of it.
    h.expect(h.clean(W("empty"), code=0), W("empty"), "gone")
    # A cache may be one file, as a version is: nothing is inside a file, and it can still go.
    versions = f"{h.home}/.local/share/claude/versions"
    for v in ("2.1.8", "2.1.9"):
        write(f"{versions}/{v}", f"{v}\n")
    older = f"cache:claude-versions:{versions}/2.1.8"
    h.expect(h.clean(*h.seen(older), code=0), older, "gone")
    check(not there(f"{versions}/2.1.8") and there(f"{versions}/2.1.9"), "the older version went, and the newest stayed")

    # After git is asked, the disk says nothing about the folder, or about git's own folder for it: what
    # may have gone with it is the commits that only it names, so what keeps them stays.
    h.hook("remove-went-blur", f"rm -rf '{p['went-blur']}'; rm -rf '{api}/.git/worktrees/went-blur'; chmod 0 '{h.trees}'")
    h.expect(h.clean(W("went-blur"), code=1), W("went-blur"), "partly", "couldn't be told")
    os.chmod(h.trees, 0o755)
    h.hook("remove-entry-blur", f"chmod 0 '{api}/.git/worktrees'")
    h.expect(h.clean(W("entry-blur"), code=1), W("entry-blur"), "partly", "couldn't be told")
    os.chmod(f"{api}/.git/worktrees", 0o755)
    h.hook("remove-path-blur", f"rm -rf '{p['path-blur']}'; chmod 0 '{api}/.git/worktrees'")
    h.expect(h.clean(W("path-blur"), code=0), W("path-blur"), "gone", "couldn't be read")
    os.chmod(f"{api}/.git/worktrees", 0o755)
    for n in ("entry-blur", "path-blur"):
        stray = f"{api}/.git/worktrees/{n}/HEAD.lock"
        if there(stray):
            os.remove(stray)
    kept = {r["id"]: r for r in h.records()}
    check(h.git(api, "for-each-ref", "refs/drainula") != "", "what may have gone keeps a reference")
    for n in ("went-blur", "entry-blur", "path-blur"):
        r = kept[W(n)]
        check(r["kept_by"] in h.git(api, "for-each-ref", "refs/drainula") and h.git(api, "rev-parse", r["kept_by"]) == at_start, f"{n}: its commit is still kept: {r}")
        check(r["state"] == ("gone" if n == "path-blur" else "partly"), f"{n}: the history says how it ended: {r['state']}")


def scenario(f):
    try:
        f()
    except BaseException:
        check(False, f"{f.__name__} stopped: {traceback.format_exc()}")


began = time.time()
threads = [threading.Thread(target=scenario, args=(f,)) for f in (worktrees, restoring, caches, versions, sdks, programs, interruptions, links, consent, moments, aftermath, titles, again, nested, unreadable)]
for t in threads:
    t.start()
for t in threads:
    t.join()
asked = read(f"{T}/git-log").splitlines()
removals = [l for l in asked if " worktree remove " in f" {l} "]
check(len(removals) > 10 and not any(re.search(r"(^| )(--force|-f)( |$)", l) for l in asked), "git was never told to force anything")
print(f"clean: {checks} checks, {len(bad)} failed, {time.time() - began:.0f} seconds")
sys.exit(1 if bad else 0)
