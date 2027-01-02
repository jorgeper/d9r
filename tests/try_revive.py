"""Real `d9r team revive` and `d9r team stop` commands racing each other on made-up runs, with a stand-in for the engine that goes through
the real engine's steps: mark, request, .claimed, process, harness.pid, run_resumed, mark removed.

  python try_revive.py <the scripts folder to try> [only these kinds: race stopped killed ...]

It prints what it saw. The rounds that end with a stop also say BROKE when that stop was not true; the others judge nothing."""
import concurrent.futures as cf
import contextlib, json, os, pathlib, shutil, sqlite3, subprocess, sys, tempfile, time, uuid

SCRIPTS = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, str(SCRIPTS))
import running
from end_all import end_all

D9R = """import os, sys
sys.path.insert(0, sys.argv[1])
import running
running.engine_python = lambda: sys.executable
running.where_it_went = lambda root, folder: ""
running.engine = lambda: None
real = running.run
def run(*cmd, **how):      # as on Windows: `neural-swarm stop` ends the main process, and the supervisor records it
    if cmd[0] != running.ENGINE: return real(*cmd, **how)
    try: os.kill(int((running.RUNS / cmd[2] / "harness.pid").read_text()), 15)
    except OSError: pass
    return 0, ""
running.run = run
running.main(sys.argv[3:])
"""
ENGINE = r'''import json, os, pathlib, sqlite3, subprocess, sys, time
HOME = pathlib.Path(os.environ["NEURAL_SWARMS_HOME"])
RUNS, REQUESTS, BEAT = HOME / "runs", HOME / "requests", HOME / "beat"
BOOT = float(os.environ.get("BOOT", "4"))
def last(db):
    return db.execute("select type from events where type in ('run_start','run_resumed','run_done') order by id desc limit 1").fetchone()[0]
def run_finished(db):
    return last(db) == "run_done"
def log(db, agent, kind, **data):
    db.execute("insert into events (ts, agent, type, data) values (?, ?, ?, ?)", (time.time(), agent, kind, json.dumps(data)))
    db.commit()
def resume(run, messages, sender):
    f = RUNS / run
    if (f / ".resuming").exists():
        raise ValueError(f"{run} is already resuming")
    db = sqlite3.connect(f / "events.db")
    if not run_finished(db):
        raise ValueError(f"{run} is still running")
    db.close()
    tmp = f / f".resuming.{os.getpid()}.tmp"
    tmp.write_text("{}"); tmp.rename(f / ".resuming")
    REQUESTS.mkdir(exist_ok=True)
    req = REQUESTS / f".{run}.tmp"
    req.write_text(json.dumps({"id": run})); req.rename(REQUESTS / f"{run}.json")
def supervisor():
    try:
        return {"pid": 1} if time.time() - BEAT.stat().st_mtime < 5 else None
    except OSError:
        return None
def up():
    running = {}
    while True:
        BEAT.write_text("x")
        for rid, p in list(running.items()):
            if p.poll() is not None:
                db = sqlite3.connect(RUNS / rid / "events.db")
                mark = RUNS / rid / ".resuming"
                if not run_finished(db) or mark.exists():
                    log(db, None, "run_done", outcome="died")
                db.close()
                mark.unlink(missing_ok=True); (RUNS / rid / "harness.pid").unlink(missing_ok=True)
                del running[rid]
        for request in REQUESTS.glob("*.json"):
            if request.stem in running: continue
            claimed = request.with_suffix(".claimed"); request.rename(claimed)
            rid = json.loads(claimed.read_text())["id"]
            p = running[rid] = subprocess.Popen([sys.executable, "-m", "neural_swarms.swarm", "run", rid])
            (RUNS / rid / "starts").open("a").write(f"{p.pid}\n")
            try:
                with open(RUNS / rid / "harness.pid", "x") as f: f.write(str(p.pid))
            except FileExistsError: pass
            claimed.unlink()
        time.sleep(0.5)
def main(rid):
    f = RUNS / rid
    (f / "harness.pid").write_text(str(os.getpid()))
    time.sleep(BOOT)
    db = sqlite3.connect(f / "events.db")
    log(db, None, "run_resumed"); db.close()
    (f / ".resuming").unlink(missing_ok=True)
    time.sleep(180)
if __name__ == "__main__":
    up() if sys.argv[1] == "up" else main(sys.argv[2])
'''
BASH = str(pathlib.Path(shutil.which("git")).parents[1] / "bin/bash.exe") if os.name == "nt" else "bash"
LEFT = """import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(180)"])
print(child.pid, flush=True)
time.sleep(180)
"""


class World:
    def __init__(self, boot=4):
        self.home = pathlib.Path(tempfile.mkdtemp(prefix="revive-")).resolve()
        h, self.name = self.home, f"made-up-{uuid.uuid4().hex[:12]}"
        self.root = h / "shop"; self.root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (h / "neural_swarms").mkdir(); (h / "neural_swarms/__init__.py").touch()
        (h / "neural_swarms/swarm.py").write_text(ENGINE, encoding="utf-8")
        (h / "d9r_here.py").write_text(D9R, encoding="utf-8"); (h / "requests").mkdir()
        self.f = h / "runs" / self.name; self.f.mkdir(parents=True)
        (self.f / "project.json").write_text(json.dumps({"path": str(self.root)}))
        (self.f / "state.json").write_text(json.dumps({"agents": {"lead": {"session": "s1"}}}))
        db = sqlite3.connect(self.f / "events.db")
        db.execute("create table events (id integer primary key, ts real, agent text, type text, data text)")
        db.execute("insert into events (ts, type) values (1, 'run_start')"); db.commit(); db.close()
        self.env = {**os.environ, "NEURAL_SWARMS_HOME": str(h), "PYTHONPATH": str(h), "BOOT": str(boot)}
        self.procs, self.left = [], []

    def up(self):
        p = subprocess.Popen([sys.executable, "-m", "neural_swarms.swarm", "up"], env=self.env); self.procs.append(p); self.sup = p
        while not (self.home / "beat").exists(): time.sleep(0.05)

    def leave(self):
        p = subprocess.Popen([sys.executable, "-c", LEFT, self.name], stdout=subprocess.PIPE, text=True); self.procs.append(p)
        self.left += [p.pid, int(p.stdout.readline())]

    def d9r(self, *args, shell=True):
        cmd = [sys.executable, str(self.home / "d9r_here.py"), str(SCRIPTS), "team", *args]
        return subprocess.Popen(subprocess.list2cmdline(cmd) + " && echo [ok] || echo [refused]" if shell else cmd, shell=shell,
                                cwd=self.root, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                start_new_session=True)

    def starts(self):
        try: return [int(x) for x in (self.f / "starts").read_text().split()]
        except OSError: return []

    def facts(self):
        s = self.starts()
        for p in self.procs: p.poll()      # one that has ended stays in the list of a Mac until it is asked
        return {"starts": len(s), "alive": [running.alive(x) for x in s], "state": running.state(self.f),
                "left_alive": sum(map(running.alive, self.left)), "mark": (self.f / ".resuming").exists()}

    def settle(self, seconds=15):
        end = time.time() + seconds
        while time.time() < end and not (running.state(self.f) == "running" and not (self.f / ".resuming").exists()): time.sleep(0.2)
        return self.facts()

    def close(self):
        for pid in self.starts() + self.left:
            if running.alive(pid):
                with contextlib.suppress(OSError): os.kill(pid, 15)
        for p in self.procs: p.kill(); p.wait()
        shutil.rmtree(self.home, ignore_errors=True)


def short(text, w): return " | ".join(l.strip() for l in text.replace(w.name, "RUN").splitlines() if l.strip())


def race(gap, named, boot=4):
    w = World(boot)
    try:
        w.up(); w.leave(); w.leave()
        a = w.d9r("revive", w.name); time.sleep(gap)
        b = w.d9r("revive", *([w.name] if named else []))
        ta, tb = a.communicate(timeout=90)[0], b.communicate(timeout=90)[0]
        return f"race gap={gap} named={named}", w.settle(), short(ta, w), short(tb, w)
    finally: w.close()


def stopped(gap, named, boot=4, supervisor=True):
    """A stop typed after a revive: it must say what it did, and a run it says it stopped stays down."""
    w = World(boot)
    try:
        if supervisor: w.up()
        w.leave()
        a = w.d9r("revive", w.name); time.sleep(gap)
        b = w.d9r("stop", *([w.name] if named else []))
        ta, tb = a.communicate(timeout=120)[0], b.communicate(timeout=120)[0]
        if not supervisor: w.up()
        time.sleep(boot + 3)      # would it come back after all?
        return f"stop {gap}s after a revive, named={named}, boot={boot}, supervisor={supervisor}", w.facts(), short(ta, w), short(tb, w)
    finally: w.close()


def killed(after):
    w = World()
    try:
        w.up(); w.leave()
        a = w.d9r("revive", w.name, shell=False); time.sleep(after)
        was_over = a.poll() is not None
        a.kill(); ta = a.communicate()[0]
        at_kill = w.facts()
        tb = w.d9r("revive", w.name).communicate(timeout=90)[0]
        return f"first killed after {after}s (over already: {was_over})", at_kill, short(ta, w), short(tb, w), w.settle()
    finally: w.close()


def no_supervisor():
    w = World(2)
    try:
        w.leave()
        out = [short(w.d9r("revive", w.name).communicate(timeout=90)[0], w) for _ in range(2)]
        out.append(w.facts()); time.sleep(11)
        out.append("11s later: " + short(w.d9r("revive").communicate(timeout=90)[0], w))
        w.up(); out.append(w.settle())
        out.append("supervisor up: " + short(w.d9r("revive", w.name).communicate(timeout=90)[0], w))
        return "no supervisor", *out, w.facts()
    finally: w.close()


def main_dies(while_booting):
    """The run that came back dies (again), with something left: the next revive ends that and brings it back."""
    w = World(6 if while_booting else 1)
    try:
        w.up()
        t1 = short(w.d9r("revive", w.name).communicate(timeout=90)[0], w)
        end = time.time() + 15
        while not w.starts() and time.time() < end: time.sleep(0.05)
        if not while_booting: w.settle()
        w.leave()
        w.sup.kill(); w.sup.wait()          # the supervisor is gone too: nobody records the end or clears the mark
        os.kill(w.starts()[-1], 15); time.sleep(0.5)
        dead = w.facts()
        w.up()
        t2 = short(w.d9r("revive", w.name).communicate(timeout=90)[0], w)
        return f"main process dies, booting={while_booting}", t1, dead, t2, w.settle()
    finally: w.close()


def tree(after):
    w = World()
    try:
        w.up(); w.leave()
        a = w.d9r("revive", w.name); time.sleep(after)
        end_all(a); ta = a.communicate()[0]
        at = w.facts(); tries = []
        for _ in range(5):
            tries.append(short(w.d9r("revive", w.name).communicate(timeout=90)[0], w)[:90])
            if w.settle(6)["state"] == "running": break
        return f"whole first revive killed after {after}", at, short(ta, w), *tries, w.facts()
    finally: w.close()

def five(ended):
    w = World()
    try:
        w.up(); w.leave()
        if ended:
            db = sqlite3.connect(w.f / "events.db"); db.execute("insert into events (ts, type, data) values (2, 'run_done', '{}')"); db.commit(); db.close()
        ps = []
        for _ in range(5): ps.append(w.d9r("revive", w.name)); time.sleep(0.6)
        return f"five, 0.6s apart, run had ended={ended}", *[short(p.communicate(timeout=90)[0], w)[:90] for p in ps], w.settle()
    finally: w.close()

def lost_request():
    w = World()
    try:
        w.up(); w.leave()
        db = sqlite3.connect(w.f / "events.db"); db.execute("insert into events (ts, type, data) values (2, 'run_done', '{}')"); db.commit(); db.close()
        (w.f / ".resuming").write_text("{}")
        one = short(w.d9r("revive").communicate(timeout=90)[0], w); left = w.facts()
        time.sleep(11)
        two = short(w.d9r("revive", w.name).communicate(timeout=90)[0], w)
        return "mark without a request", one, left, "11s later: " + two, w.settle()
    finally: w.close()


def verdict(w, said, boot):
    """Was the last stop true?"""
    time.sleep(boot + 4)
    f = w.facts()
    if not said.replace("[ok]", "").replace("[refused]", "").strip(" |"):
        return f"*** BROKE: no word. {f}"
    if "The team has stopped" in said and (f["state"] == "running" or any(f["alive"])):
        return f"*** BROKE: said stopped, and it runs. {f}"
    return f"fine {f}"


def same_second(gap, named):
    """The supervisor is started `gap` seconds after the stop is typed (before it, when below 0)."""
    w = World(3)
    try:
        w.leave()
        ta = short(w.d9r("revive", w.name).communicate(timeout=90)[0], w)
        if gap < 0:
            w.up(); time.sleep(-gap)
        b = w.d9r("stop", *([w.name] if named else []))
        if gap >= 0:
            time.sleep(gap); w.up()
        tb = short(b.communicate(timeout=120)[0], w)
        return f"supervisor {gap}s after the stop, named={named}", ta[-90:], tb, verdict(w, tb, 3)
    finally: w.close()


def slow(boot):
    """A start that takes longer than a stop waits."""
    w = World(boot)
    try:
        w.up(); w.leave()
        a = w.d9r("revive", w.name)
        while not w.starts(): time.sleep(0.05)
        began = time.time()
        one = short(w.d9r("stop", w.name).communicate(timeout=150)[0], w); took = time.time() - began
        two = short(w.d9r("stop", w.name).communicate(timeout=150)[0], w)
        return f"boot {boot}s", short(a.communicate()[0], w)[-90:], f"{took:.0f}s: {one}", "second stop: " + two, verdict(w, two, 1)
    finally: w.close()


def forced(after, then):
    """A stop ended by force while it waits for a run that is starting."""
    w = World(25)
    try:
        w.up(); w.leave()
        w.d9r("revive", w.name).communicate(timeout=90)
        while not w.starts(): time.sleep(0.05)
        b = w.d9r("stop", w.name); time.sleep(after)
        waiting = b.poll() is None
        end_all(b)
        cut = short(b.communicate()[0], w)
        began = time.time()
        c = short(w.d9r(then, w.name).communicate(timeout=150)[0], w); took = time.time() - began
        out = [f"stop forced after {after}s (still waiting: {waiting}), then {then}", "cut: " + cut, f"{took:.0f}s: {c}"]
        return *out, (verdict(w, c, 1) if then == "stop" else w.settle(35))
    finally: w.close()


def git_bash(gap, how):
    """Both typed in bash, which is Git Bash on Windows, through a pipe or a launcher script as bin/d9r is."""
    w = World(4)
    try:
        w.up(); w.leave()
        here = (w.home / "d9r_here.py").as_posix(); py = pathlib.Path(sys.executable).as_posix(); sc = SCRIPTS.as_posix()
        (w.home / "d9r").write_text(f'#!/bin/sh\nexec "{py}" "{here}" "{sc}" "$@"\n', newline="\n"); (w.home / "d9r").chmod(0o755)
        launcher = (w.home / "d9r").as_posix()
        line = {"launcher": lambda c: f'"{launcher}" team {c} {w.name}; echo "[code $?]"',
                "pipe": lambda c: f'"{launcher}" team {c} {w.name} 2>&1 | cat; echo "[end]"',
                "captured": lambda c: f'x=$("{launcher}" team {c} {w.name} 2>&1); echo "$x"; echo "[end]"',
                "variable": lambda c: f'r={w.name}; "{launcher}" team {c} "$r"; echo "[end]"'}[how]
        go = lambda c: subprocess.Popen([BASH, "-c", line(c)], cwd=w.root, env=w.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        a = go("revive"); time.sleep(gap); b = go("stop")
        ta, tb = short(a.communicate(timeout=120)[0], w), short(b.communicate(timeout=120)[0], w)
        v = verdict(w, tb, 4)
        if "[" not in tb: v = "*** BROKE: the shell was ended. " + v
        return f"bash, {how}, stop {gap}s after", ta[-150:], tb, v
    finally: w.close()


def back_and_forth(gap):
    """revive, stop, revive, stop."""
    w = World(3)
    try:
        w.up(); w.leave()
        ps = []
        for c in ("revive", "stop", "revive", "stop"):
            ps.append(w.d9r(c, w.name)); time.sleep(gap)
        said = [short(p.communicate(timeout=150)[0], w) for p in ps]
        v = verdict(w, said[-1], 3)
        if any(not s.replace("[ok]", "").replace("[refused]", "").strip(" |") for s in said): v = "*** BROKE: one without a word. " + v
        return f"revive, stop, revive, stop, {gap}s apart", *said, v
    finally: w.close()


def two_stops(gap, named):
    w = World(8)
    try:
        w.up(); w.leave()
        a = w.d9r("revive", w.name); time.sleep(1)
        b = w.d9r("stop", w.name); time.sleep(gap); c = w.d9r("stop", *([w.name] if named else []))
        said = [short(p.communicate(timeout=150)[0], w) for p in (a, b, c)]
        return f"two stops {gap}s apart, second named={named}", *said, verdict(w, said[1], 8)
    finally: w.close()


def dies_starting():
    """The new main process dies while the stop waits for it."""
    w = World(20)
    try:
        w.up(); w.leave()
        w.d9r("revive", w.name).communicate(timeout=90)
        while not w.starts(): time.sleep(0.05)
        b = w.d9r("stop", w.name); time.sleep(3); os.kill(w.starts()[-1], 15)
        tb = short(b.communicate(timeout=150)[0], w)
        return "main dies while the stop waits", tb, verdict(w, tb, 2)
    finally: w.close()


def powershell(gap, how):
    """Both typed in PowerShell."""
    w = World(4)
    try:
        w.up(); w.leave()
        call = f"& '{sys.executable}' '{w.home / 'd9r_here.py'}' '{SCRIPTS}' team"
        line = {"literal": lambda c: f"{call} {c} {w.name}; 'end'", "variable": lambda c: f"$r = '{w.name}'; {call} {c} $r; 'end'"}[how]
        go = lambda c: subprocess.Popen(["powershell", "-NoProfile", "-Command", line(c)], cwd=w.root, env=w.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        a = go("revive"); time.sleep(gap); b = go("stop")
        ta, tb = short(a.communicate(timeout=120)[0], w), short(b.communicate(timeout=120)[0], w)
        return f"powershell, {how}, stop {gap}s after", ta[-130:], tb, verdict(w, tb, 4)
    finally: w.close()


def revive_cut(after):
    """A revive ended by force while a stop waits for it."""
    w = World(4)
    try:
        w.up(); w.leave()
        a = w.d9r("revive", w.name); time.sleep(0.3); b = w.d9r("stop", w.name); time.sleep(after)
        end_all(a)
        ta, tb = short(a.communicate()[0], w), short(b.communicate(timeout=150)[0], w)
        return f"revive forced {after}s after the stop was typed", ta, tb, verdict(w, tb, 4)
    finally: w.close()


def half_taken():
    """A stop cut off after it removed the request and before it removed the mark."""
    w = World(3)
    try:
        w.up()
        db = sqlite3.connect(w.f / "events.db"); db.execute("insert into events (ts, type, data) values (2, 'run_done', '{}')"); db.commit(); db.close()
        (w.f / ".resuming").write_text("{}")
        began = time.time(); one = short(w.d9r("stop", w.name).communicate(timeout=150)[0], w); took = time.time() - began
        v = verdict(w, one, 1)
        two = short(w.d9r("revive", w.name).communicate(timeout=90)[0], w)
        return "mark without a request, then stop, then revive", f"{took:.0f}s: {one}", v, two[-130:], w.settle()
    finally: w.close()


jobs = [(race, g, n) for g in (0.3, 1, 2, 4) for n in (True, False)] + [(race, 6, True), (race, 8, True, 8), (race, 3, False, 8)] + \
       [(killed, t) for t in (0.4, 1.0, 1.5, 2.0, 3.0, 5.0)] + [(no_supervisor,), (main_dies, True), (main_dies, False)]
jobs += [(tree, t) for t in (0.5, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2)] + [(five, False), (five, True), (lost_request,)]
jobs += [(stopped, g, n) for g in (0.0, 0.2, 0.6, 1.2, 2, 4) for n in (True, False)] + [(stopped, 3, True, 8), (stopped, 3, True, 4, False), (stopped, 0.6, False, 4, False)]
jobs += [(same_second, g, n) for g in (-1, -0.5, -0.2, 0, 0.2, 0.4, 0.8, 1.5) for n in (True, False)] + [(slow, 75), (slow, 62)]
jobs += [(forced, 3, "stop"), (forced, 3, "revive"), (half_taken,), (dies_starting,)] + [(revive_cut, a) for a in (0.3, 0.9)]
jobs += [(git_bash, g, h) for g in (0.2, 0.6, 1.2) for h in ("launcher", "pipe", "captured", "variable")] + [(powershell, g, h) for g in (0.2, 0.8) for h in ("literal", "variable")]
jobs += [(back_and_forth, g) for g in (0.2, 0.6, 1.5)] + [(two_stops, 0.3, True), (two_stops, 1, False)]
if not shutil.which("powershell"): jobs = [job for job in jobs if job[0] is not powershell]
if len(sys.argv) > 2: jobs = [job for job in jobs if job[0].__name__ in sys.argv[2:]]
began = time.time()
with cf.ThreadPoolExecutor(5) as pool:
    todo = [pool.submit(*job) for job in jobs]
    for job, one in zip(jobs, todo):
        try: name, *rest = one.result()
        except Exception as e: name, rest = str(job), [f"HARNESS ERROR {e!r}"]
        print(f"== {name}", *(f"     {r}" for r in rest), sep="\n", flush=True)
print(f"{time.time() - began:.0f}s")
