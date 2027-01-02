"""Real `d9r team revive` and `d9r team stop` commands racing each other on made-up runs, with a stand-in for the engine that goes through
the real engine's steps: mark, request, .claimed, process, harness.pid, run_resumed, mark removed.

  python try_revive.py <the scripts folder to try> [only this kind: race, stopped, killed, ...]

It prints what it saw, and judges nothing."""
import concurrent.futures as cf
import contextlib, json, os, pathlib, shutil, sqlite3, subprocess, sys, tempfile, time, uuid

SCRIPTS = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, str(SCRIPTS))
import running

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
                                cwd=self.root, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")

    def starts(self):
        try: return [int(x) for x in (self.f / "starts").read_text().split()]
        except OSError: return []

    def facts(self):
        s = self.starts()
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
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(a.pid)], capture_output=True); ta = a.communicate()[0]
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


jobs = [(race, g, n) for g in (0.3, 1, 2, 4) for n in (True, False)] + [(race, 6, True), (race, 8, True, 8), (race, 3, False, 8)] + \
       [(killed, t) for t in (0.4, 1.0, 1.5, 2.0, 3.0, 5.0)] + [(no_supervisor,), (main_dies, True), (main_dies, False)]
jobs += [(tree, t) for t in (0.5, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2)] + [(five, False), (five, True), (lost_request,)]
jobs += [(stopped, g, n) for g in (0.0, 0.2, 0.6, 1.2, 2, 4) for n in (True, False)] + [(stopped, 3, True, 8), (stopped, 3, True, 4, False), (stopped, 0.6, False, 4, False)]
if len(sys.argv) > 2: jobs = [job for job in jobs if job[0].__name__ == sys.argv[2]]
began = time.time()
with cf.ThreadPoolExecutor(5) as pool:
    todo = [pool.submit(*job) for job in jobs]
    for job, one in zip(jobs, todo):
        try: name, *rest = one.result()
        except Exception as e: name, rest = str(job), [f"HARNESS ERROR {e!r}"]
        print(f"== {name}", *(f"     {r}" for r in rest), sep="\n", flush=True)
print(f"{time.time() - began:.0f}s")
