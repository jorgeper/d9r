"""start, status, revive and watch typed while a real `d9r team stop` is at work, in made-up runs with real worktrees.

    python tests/try_start.py <scripts folder> [kind ...]

Kinds: start_during, looks, forced, old_stopped, watcher, stop_and_watcher, revive_during, named. All of them without one.
It builds on try_revive.py. No real team, no real engine and no GitHub. A round that went wrong prints BROKE.
"""
import concurrent.futures as cf
import json, os, pathlib, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
scripts, which = str(pathlib.Path(sys.argv[1]).resolve()), sys.argv[2:]
sys.argv = ["try_revive.py", scripts, "none"]
sys.path.insert(0, str(HERE))
import try_revive as t
World, short, running = t.World, t.short, t.running

D9R = r'''import os, pathlib, subprocess, sys, time
sys.path.insert(0, sys.argv[1])
import running
HOME = pathlib.Path(os.environ["NEURAL_SWARMS_HOME"])
running.engine_python = lambda: sys.executable
running.where_it_went = lambda root, folder: ""
running.engine = lambda: None
real = running.run
def run(*cmd, **how):
    if cmd[0] == "gh": return 1, "no GitHub here"
    if cmd[0] != running.ENGINE: return real(*cmd, **how)
    if cmd[1] == "stop":
        try: os.kill(int((running.RUNS / cmd[2] / "harness.pid").read_text()), 15)
        except OSError: pass
        return 0, ""
    name = f"made-up-new-{os.getpid()}"
    subprocess.Popen([sys.executable, str(HOME / "new_run.py"), name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    while not (HOME / "runs" / name / "began").exists(): time.sleep(0.02)
    return 0, name
running.run = run
import contextlib, json
def note(*what):
    with open(HOME / f"note-{os.getpid()}", "a") as f: f.write(json.dumps(what) + "\n")
looked, locked = running.standing, running.timings.alone
def standing(folder):
    began = time.time(); its = looked(folder); note("look", began, time.time(), *its); return its
@contextlib.contextmanager
def alone(path, wait=True):
    asked = time.time()
    with locked(path, wait) as mine:
        if wait == 1: note("lock", asked, time.time(), mine)
        try: yield mine
        finally:
            if wait == 1: note("free", time.time())
running.standing, running.timings.alone = standing, alone
running.main(sys.argv[3:])
'''
# the engine's order: harness.pid, run_start, and then the team's world makes the folders
NEW = r'''import json, os, pathlib, sqlite3, subprocess, sys, time
HOME = pathlib.Path(os.environ["NEURAL_SWARMS_HOME"]); root = HOME / "shop"; f = HOME / "runs" / sys.argv[1]; f.mkdir()
(f / "harness.pid").write_text(str(os.getpid()))
db = sqlite3.connect(f / "events.db"); db.execute("create table events (id integer primary key, ts real, agent text, type text, data text)")
db.execute("insert into events (ts, type) values (?, 'run_start')", (time.time(),)); db.commit(); db.close()
(f / "project.json").write_text(json.dumps({"path": str(root)})); (f / "began").touch()
for n in range(int(os.environ["FOLDERS"])):
    folder = root / ".work" / f"dev-{n:02}"
    if not (folder / ".git").exists(): subprocess.run(["git", "worktree", "add", "-q", "--force", "--detach", str(folder), "origin/main"], cwd=root)
(f / "made").touch(); time.sleep(120)
'''


class Shop(World):
    """A World whose project has an origin, a team, and the agents' folders."""
    def __init__(self, folders=10, boot=0.2):
        super().__init__(boot)
        self.folders, self.env["FOLDERS"] = folders, str(folders)
        (self.home / "d9r_here.py").write_text(D9R, encoding="utf-8"); (self.home / "new_run.py").write_text(NEW, encoding="utf-8")
        (self.root / "team/crew").mkdir(parents=True); (self.root / "team/crew/team.yaml").write_text("agents:\n  - id: lead\n")
        (self.root / "d9r.md").write_text("# How\n"); (self.root / ".gitignore").write_text(".work/\n")
        git = lambda *a: subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", *a], cwd=self.root, check=True, capture_output=True)
        git("init", "-q", "--bare", str(self.home / "origin.git")); git("remote", "add", "origin", str(self.home / "origin.git"))
        git("add", "."); git("commit", "-qm", "one"); git("push", "-q", "origin", "HEAD:main"); git("fetch", "-q", "origin")
        for n in range(folders): git("worktree", "add", "-q", "--detach", f".work/dev-{n:02}", "origin/main")

    def at_work(self, supervisor):
        """The first run, really running."""
        if supervisor:
            self.up(); self.d9r("revive", self.name).communicate(timeout=90)
        else:
            self.procs.append(subprocess.Popen([sys.executable, "-m", "neural_swarms.swarm", "run", self.name], env=self.env))
        end = time.time() + 30
        while running.state(self.f) != "running" and time.time() < end: time.sleep(0.05)
        time.sleep(1)
        assert running.state(self.f) == "running", "the first run did not start"

    def there(self): return len(list((self.root / ".work").iterdir())) if (self.root / ".work").is_dir() else 0
    def new(self): return [f for f in (self.home / "runs").iterdir() if f.name.startswith("made-up-new-")]
    def start(self): return self.d9r("start", "--owner-said-yes", "--owner-said-anyway")

    def new_is_well(self):
        """One new run, at work, with all its folders, also a while later."""
        end = time.time() + 30
        while time.time() < end and not all((f / "made").exists() for f in self.new()): time.sleep(0.1)
        time.sleep(4)
        its = [running.state(f) for f in self.new()]
        good = [f for f in (self.root / ".work").glob("dev-*") if (f / ".git").exists() and (f / "d9r.md").exists()] if self.there() else []
        ok = its == ["running"] and len(good) == self.folders
        return ("fine" if ok else "*** BROKE") + f": new runs {its}, whole folders {len(good)} of {self.folders}"

    def close(self):
        for f in self.new():
            try: os.kill(int((f / "harness.pid").read_text()), 15)
            except (OSError, ValueError): pass
        time.sleep(0.3); super().close()


def timed(p, out, key):
    """When a command was over, and what it said."""
    def wait(): out[key] = (p.communicate(timeout=150)[0], time.time())
    th = threading.Thread(target=wait); th.start(); return th


def start_during(gap, supervisor, dead=False):
    w = Shop()
    try:
        if dead: w.leave()
        else: w.at_work(supervisor)
        said, began = {}, time.time()
        a = timed(w.d9r("stop", *([w.name] if gap % 1 else [])), said, "stop"); time.sleep(gap)
        b = timed(w.start(), said, "start"); b.join()
        early = "is at work" in said["start"][0]
        left = w.there(); a.join()
        out = [f"stop over after {said['stop'][1] - began:.1f}s, start answered after {said['start'][1] - began:.1f}s, {left} folders left then"]
        verdict = []
        if early and "has stopped" in said["stop"][0] and said["start"][1] < said["stop"][1] - 1.5: verdict.append("*** BROKE: started while the stop was at work")
        if not short(said["start"][0], w).replace("[refused]", "").strip(" |"): verdict.append("*** BROKE: start without a word")
        again = "" if early else short(w.start().communicate(timeout=60)[0], w)
        if again and "is at work" not in again: verdict.append("*** BROKE: refused after the stop was over")
        return f"start {gap}s after the stop, supervisor={supervisor}, dead={dead}", *out, "stop: " + short(said["stop"][0], w)[:230], "start: " + short(said["start"][0], w)[:200], "right after: " + again[:130], *verdict, w.new_is_well()
    finally: w.close()


def looks(supervisor, dead=False):
    """status, text and JSON, over and over during a stop."""
    w = Shop()
    try:
        if dead: w.leave()
        else: w.at_work(supervisor)
        seen, over = [], threading.Event()
        def loop(as_json):
            while not over.is_set():
                began = time.time(); out = w.d9r("status", *(["--json"] if as_json else []), shell=False).communicate(timeout=60)[0]
                if began < typed[0]: continue
                if as_json:
                    run = json.loads(out)["run"]; what = (run["state"], run["being_stopped"])
                else:
                    what = "offers the revive" if "brings it back" in out else "being stopped" if "being stopped" in out else "finished" if "finished" in out else "at work" if "is at work" in out else out[:200]
                seen.append((round(began - typed[0], 1), what))
        typed = [time.time() + 1e9]
        loops = [threading.Thread(target=loop, args=(j,)) for j in (False, True, False, True)]
        for th in loops: th.start()
        time.sleep(1); typed[0] = time.time()
        said = short(w.d9r("stop", w.name).communicate(timeout=150)[0], w); time.sleep(1); over.set()
        for th in loops: th.join()
        notes = [json.loads(line) for file in w.home.glob("note-*") for line in file.read_text().splitlines()]
        # before the stop has its lock, a dead run is rightly offered: what counts is when a look read the state
        lock, free = next(n for n in notes if n[0] == "lock"), next(n for n in notes if n[0] == "free")
        bad = [f"{n[1] - lock[2]:.2f}s after the lock: {n[3:]}" for n in notes if n[0] == "look" and lock[2] < n[1] and n[3:] == ["dead", False]]
        early = [n for n in notes if n[0] == "look" and n[1] < lock[2] and n[4]]
        late = [n for n in notes if n[0] == "look" and n[1] > free[1] and n[4]]
        said += f" || the stop waited {lock[2] - lock[1]:.2f}s for its lock. Said to be stopped before it had it: {len(early)}, after it let go: {len(late)}"
        kinds = {}
        for at, what in sorted(seen, key=lambda one: one[0]): kinds.setdefault(str(what), []).append(at)
        return f"status during a stop, supervisor={supervisor}, dead={dead}", f"{len(seen)} looks: " + "; ".join(f"{k} x{len(v)} ({v[0]} to {v[-1]}s)" for k, v in kinds.items()), "stop: " + said[:120] + said[said.index(" || "):], ("*** BROKE: " + "; ".join(bad)) if bad else "fine"
    finally: w.close()


def forced(left):
    """The stop ended by force while it clears the folders."""
    w = Shop()
    try:
        w.at_work(False); p = w.d9r("stop", w.name); end = time.time() + 60
        while w.there() > left and time.time() < end: time.sleep(0.01)
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        at = w.there(); p.communicate()
        s = short(w.start().communicate(timeout=60)[0], w)
        return f"stop forced with {at} of {w.folders} folders left", "start: " + s[:200], *([] if "is at work" in s else ["*** BROKE: the start was refused"]), w.new_is_well()
    finally: w.close()


def old_stopped(wait):
    """A new team at work, and the stop of an old run that died."""
    w = Shop()
    try:
        w.leave(); s = w.start(); time.sleep(wait)
        said = short(w.d9r("stop", w.name).communicate(timeout=150)[0], w)
        return f"stop of an old run {wait}s after a start", "start: " + short(s.communicate(timeout=60)[0], w)[:330], "stop: " + said[:250], "old run: " + running.state(w.f), w.new_is_well()
    finally: w.close()


def watcher(left):
    """The watcher clears the folders of a run that ended, and a new team is started meanwhile."""
    w = Shop(14)
    try:
        w.at_work(True); p = w.d9r("watch", "--every", "0.5"); time.sleep(1.5); os.kill(w.starts()[-1], 15)
        end = time.time() + 60
        while w.there() > left and time.time() < end: time.sleep(0.01)
        at = w.there(); s = short(w.start().communicate(timeout=60)[0], w)
        return f"start while the watcher clears, {at} of 14 left", "start: " + s[:150], "watch: " + short(p.communicate(timeout=90)[0], w)[:250], w.new_is_well()
    finally: w.close()


def stop_and_watcher():
    """A stop with a watcher beside it, and a start right after the stop: the watcher may still be clearing."""
    w = Shop(14)
    try:
        w.at_work(True); p = w.d9r("watch", "--every", "0.5"); time.sleep(1.5)
        said = short(w.d9r("stop").communicate(timeout=150)[0], w); s = short(w.start().communicate(timeout=60)[0], w)
        return "stop with a watcher, then start", "stop: " + said[:200], "start: " + s[:150], "watch: " + short(p.communicate(timeout=90)[0], w)[:250], *([] if "is at work" in s else ["*** BROKE: refused"]), w.new_is_well()
    finally: w.close()


def revive_during(gap, supervisor, dead):
    """revive without a name, typed after a stop."""
    w = Shop(6)
    try:
        w.up() if dead and supervisor else None
        if dead: w.leave()
        else: w.at_work(supervisor)
        a = w.d9r("stop", w.name); time.sleep(gap); b = w.d9r("revive")
        ta, tb = short(a.communicate(timeout=150)[0], w), short(b.communicate(timeout=90)[0], w)
        if not supervisor: w.up()
        time.sleep(4); f = w.facts()
        bad = f["state"] == "running" or (w.home / "requests" / f"{w.name}.json").exists()
        return f"revive {gap}s after the stop, supervisor={supervisor}, dead={dead}", "stop: " + ta[:330], "revive: " + tb[:230], ("*** BROKE " if bad else "fine ") + str(f)
    finally: w.close()


def named(gap):
    """revive with the name. gap None: after the stop is over. Else the named revive is typed gap s after the stop."""
    w = Shop()
    try:
        w.at_work(True); a = w.d9r("stop", w.name)
        if gap is None: a.communicate(timeout=150)
        else: time.sleep(gap)
        b = w.d9r("revive", w.name); tb = short(b.communicate(timeout=90)[0], w)
        ta = "" if gap is None else short(a.communicate(timeout=150)[0], w)
        time.sleep(4); f = w.facts()
        return f"revive WITH the name, gap={gap}", "stop: " + ta[:200], "revive: " + tb[:300], ("fine " if (f["state"] == "running") == (gap is None) else "*** BROKE ") + str(f)
    finally: w.close()


jobs = [(start_during, g, s) for g in (0, 0.3, 0.6, 1, 1.5, 2, 3, 4.5) for s in (True, False)] + [(start_during, g, False, True) for g in (0.3, 1, 2.5)]
jobs += [(looks, True), (looks, False), (looks, True, True)] + [(forced, n) for n in (9, 5, 1)]
jobs += [(old_stopped, g) for g in (0.3, 1, 2)] + [(watcher, n) for n in (13, 8, 2)] + [(stop_and_watcher,)]
jobs += [(revive_during, g, s, d) for g in (0.1, 0.5, 1, 2) for s, d in ((True, False), (True, True), (False, True))]
jobs += [(named, g) for g in (None, 0.3, 1)]
jobs = [job for job in jobs if not which or job[0].__name__ in which]
began = time.time()
with cf.ThreadPoolExecutor(5) as pool:
    for job, one in [(job, pool.submit(*job)) for job in jobs]:
        try: name, *rest = one.result()
        except Exception as e: name, rest = str(job), [f"HARNESS ERROR {e!r}"]
        print(f"== {name}", *(f"     {r}" for r in rest), sep="\n", flush=True)
print(f"{time.time() - began:.0f}s")
