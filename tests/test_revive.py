"""`d9r team stop <run>` and `d9r team revive <run>` after the run's main process died.

The programs here are real, and they are ended for real: so the run is a made-up one, with a name that no other program
on the machine can have in its command line, in a folder of runs of its own. The engine is a stand-in.
"""
import contextlib
import io
import json
import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from unittest import mock

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import running    # noqa: E402
import timings    # noqa: E402

# d9r, but with this Python for the engine's, and without GitHub
D9R = """import pathlib, sys
sys.path.insert(0, sys.argv[1])
import running
running.engine_python = lambda: sys.executable
running.where_it_went = lambda root, folder: ""
running.main(sys.argv[3:])
"""
ENGINE = """import json, os, pathlib, sqlite3, time
RUNS = pathlib.Path(os.environ["NEURAL_SWARMS_HOME"]) / "runs"
def run_finished(db):
    return db.execute("select type from events order by id desc limit 1").fetchone()[0] == "run_done"
def log(db, agent, kind, **data):
    db.execute("insert into events (ts, agent, type, data) values (0, ?, ?, ?)", (agent, kind, json.dumps(data)))
def resume(run, messages, sender):
    if (RUNS / run / ".resuming").exists():
        raise ValueError(f"{run} is already resuming")
    (RUNS / run / "resumed.json").write_text(json.dumps(messages))
def supervisor():
    return None if (RUNS / "no-supervisor").exists() else {"pid": 1}
if __name__ == "__main__":      # a main process that has not yet recorded that the run goes on
    time.sleep(120)
"""
# what a run leaves behind: a program that names the run, and one it started, which does not
LEFT = """import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
print(child.pid, flush=True)
time.sleep(120)
"""


class AfterTheMainProcessDied(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        home = pathlib.Path(folder.name).resolve()
        self.root, self.name = home / "shop", f"made-up-{uuid.uuid4().hex}"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (home / "neural_swarms").mkdir()
        (home / "neural_swarms" / "__init__.py").touch()
        (home / "neural_swarms" / "swarm.py").write_text(ENGINE, encoding="utf-8")
        (home / "d9r_here.py").write_text(D9R, encoding="utf-8")
        self.home, self.run_folder = home, home / "runs" / self.name
        self.env = {**os.environ, "NEURAL_SWARMS_HOME": str(home), "PYTHONPATH": str(home)}
        self.run_folder.mkdir(parents=True)
        (self.run_folder / "project.json").write_text(json.dumps({"path": str(self.root)}), encoding="utf-8")
        (self.run_folder / "state.json").write_text(json.dumps({"agents": {"lead": {"session": "s1"}, "dev-1": {}}}), encoding="utf-8")
        with contextlib.closing(sqlite3.connect(self.run_folder / "events.db")) as db:
            db.execute("create table events (id integer primary key, ts real, agent text, type text, data text)")
            db.execute("insert into events (ts, type) values (1, 'run_start')")
            db.commit()

    def leave(self):
        """Two programs of the run that are still at work."""
        left = subprocess.Popen([sys.executable, "-c", LEFT, self.name], stdout=subprocess.PIPE, text=True)
        self.addCleanup(left.stdout.close)
        self.addCleanup(left.wait)
        self.addCleanup(left.kill)
        child = int(left.stdout.readline())
        self.addCleanup(self.end, child)
        return left, child

    @staticmethod
    def end(number):
        if running.alive(number):
            with contextlib.suppress(OSError):
                os.kill(number, 15)

    def typed(self, *args):
        """The command as a person types it: in a shell whose own command line names the run."""
        line = subprocess.list2cmdline([sys.executable, str(self.home / "d9r_here.py"), str(SCRIPTS), "team", *args])
        done = subprocess.run(f"{line} && echo the shell is still here || echo the shell is still here, refused", shell=True,
                              cwd=self.root, env=self.env, capture_output=True, text=True, timeout=120)
        self.assertIn("the shell is still here", done.stdout, done.stderr)
        return done.stdout

    def resuming(self, seconds_ago=0):
        """What a first revive leaves until the new main process records that the run goes on."""
        with contextlib.closing(sqlite3.connect(self.run_folder / "events.db")) as db:
            db.execute("insert into events (ts, type, data) values (2, 'run_done', '{}')")
            db.commit()
        mark = self.run_folder / ".resuming"
        mark.touch()
        (self.home / "requests").mkdir(exist_ok=True)
        os.utime(mark, (time.time() - seconds_ago,) * 2)

    def main_process(self):
        main = subprocess.Popen([sys.executable, "-m", "neural_swarms.swarm", "run", self.name], env=self.env)
        self.addCleanup(main.wait)
        self.addCleanup(main.kill)
        (self.run_folder / "harness.pid").write_text(str(main.pid))
        return main

    def refused_and_unharmed(self, said, *programs):
        self.assertIn(f"Refused: {self.name} is already resuming", said)
        self.assertNotIn("Stopped", said)
        for number in programs:
            self.assertTrue(running.alive(number))
        self.assertFalse((self.run_folder / "resumed.json").exists())

    def gone(self, left, child):
        left.wait(timeout=20)
        for _ in range(100):
            if not running.alive(child):
                return True
            time.sleep(0.1)
        return False

    def test_revive_by_name_ends_what_was_left_and_brings_the_run_back(self):
        left = self.leave()
        said = self.typed("revive", self.name)
        self.assertTrue(self.gone(*left))
        self.assertIn(f"Stopped 2 program(s) that {self.name} left behind.", said)
        self.assertIn("resumed: lead\n", said)
        self.assertIn(f"{self.name} is back.", said)
        self.assertEqual([who for who, _ in json.loads((self.run_folder / "resumed.json").read_text())], ["lead"])

    def test_a_second_revive_leaves_the_main_process_of_the_first_alone(self):
        self.resuming(seconds_ago=60)
        main = self.main_process()
        for named in ((self.name,), ()):
            with self.subTest(named=bool(named)):
                self.refused_and_unharmed(self.typed("revive", *named), main.pid)
                self.assertEqual((self.run_folder / "harness.pid").read_text(), str(main.pid))
                self.assertTrue((self.run_folder / ".resuming").exists())

    def test_a_second_revive_ends_nothing_while_the_engine_has_not_started_the_run_yet(self):
        left = self.leave()
        self.resuming(seconds_ago=60)
        for name in (f"{self.name}.json", f"{self.name}.claimed"):
            with self.subTest(name):
                request = self.home / "requests" / name
                request.touch()
                self.refused_and_unharmed(self.typed("revive", self.name), left[0].pid, left[1])
                request.unlink()

    def test_a_second_revive_ends_nothing_while_the_first_still_ends_what_was_left(self):
        left = self.leave()
        with timings.alone(self.run_folder / "revive.lock"):
            self.refused_and_unharmed(self.typed("revive", self.name), left[0].pid, left[1])

    def test_a_run_whose_first_revive_died_is_brought_back_and_its_leftovers_ended(self):
        for why, seconds_ago, started in (("its new main process was ended", 5, True), ("its request never came", 60, False)):
            with self.subTest(why):
                left = self.leave()
                self.resuming(seconds_ago)
                if started:
                    main = self.main_process()
                    main.kill()
                    main.wait()
                said = self.typed("revive", self.name)
                self.assertTrue(self.gone(*left))
                self.assertIn(f"Stopped 2 program(s) that {self.name} left behind.", said)
                self.assertIn(f"{self.name} is back.", said)
                (self.run_folder / "resumed.json").unlink()

    def test_stop_by_name_ends_what_was_left_and_records_the_end(self):
        left = self.leave()
        said = self.typed("stop", self.name)
        self.assertTrue(self.gone(*left))
        self.assertIn(f"Stopped 2 program(s) that {self.name} left behind.", said)
        self.assertIn(f"The team has stopped: {self.name} has ended.", said)
        self.assertEqual(running.state(self.run_folder), "ended")

    def test_a_run_that_cannot_be_brought_back_says_why(self):
        for why, change in (
                ("already resuming", lambda: (self.run_folder / ".resuming").touch()),
                ("supervisor, which starts it, is not running", lambda: ((self.run_folder / ".resuming").unlink(), (self.home / "runs" / "no-supervisor").touch())),
                ("No agent of this run has a saved session", lambda: (self.run_folder / "state.json").unlink())):
            with self.subTest(why):
                change()
                said = self.typed("revive", self.name)
                self.assertIn("Refused: ", said)
                self.assertIn(why, said)
                self.assertNotIn("is back.", said)
        self.assertIn(f"To bring it back all the same: d9r team revive {self.name}", self.typed("revive"))
        self.assertIn("This project has no run nope.", self.typed("revive", "nope"))


    def test_nobody_brings_back_a_team_that_is_being_stopped(self):
        main = self.main_process()
        looked = []

        def engine(*cmd, **how):
            if cmd[0] == running.ENGINE:      # as on Windows: the main process is ended, and no end is recorded
                main.kill()
                main.wait()
                return 0, ""
            if cmd[0] == sys.executable:
                done = subprocess.run([str(part) for part in cmd], env=self.env, capture_output=True, text=True, timeout=60)
                return done.returncode, done.stdout + done.stderr
            return real(*cmd, **how)

        def while_it_waits(_):
            if not looked:
                looked.extend([running.trouble(self.run_folder), self.typed("revive", self.name), self.typed("revive"),
                               self.typed("stop", self.name), self.typed("status")])

        real = running.run
        with mock.patch.object(running, "RUNS", self.home / "runs"), \
                mock.patch.multiple(running, project=lambda: self.root, engine=lambda: None, engine_python=lambda: sys.executable,
                                    where_it_went=lambda *_: "", its_retrospective=lambda *_: "", run=engine), \
                mock.patch.object(running, "time", mock.Mock(wraps=time, sleep=while_it_waits)), \
                contextlib.redirect_stdout(io.StringIO()):
            running.main(["stop", self.name])
        watcher, named, unnamed, second_stop, status = looked
        self.assertIsNone(watcher)
        for said in (named, unnamed):
            self.assertIn(f"Refused: {self.name} is being stopped", said)
        self.assertIn(f"Refused: {self.name} is being stopped already", second_stop)
        self.assertIn("is being stopped just now", status)
        self.assertNotIn("revive", status)
        self.assertFalse((self.run_folder / "resumed.json").exists())
        self.assertRegex(running.trouble(self.run_folder), 'TEAM FINISHED: it was stopped on request.*"ended": "stopped"')

    def here(self, *args, **stand_ins):
        """The same command in this program, with parts of it replaced. What it printed, or why it refused."""
        out = io.StringIO()
        for name in ("NEURAL_SWARMS_HOME", "PYTHONPATH"):      # not mock.patch.dict: on Windows it loses the empty ones
            had = os.environ.get(name)
            self.addCleanup(lambda name=name, had=had: os.environ.pop(name, None) if had is None else os.environ.update({name: had}))
            os.environ[name] = self.env[name]
        parts = {"RUNS": self.home / "runs", "project": lambda: self.root, "engine": lambda: None, "engine_python": lambda: sys.executable,
                 "where_it_went": lambda *_: "", "its_retrospective": lambda *_: "", **stand_ins}
        with mock.patch.multiple(running, **parts), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(out), contextlib.suppress(SystemExit):
            running.main(list(args))
        return out.getvalue()

    def record(self, kind):
        with contextlib.closing(sqlite3.connect(self.run_folder / "events.db")) as db:
            db.execute("insert into events (ts, type, data) values (3, ?, '{}')", (kind,))
            db.commit()

    def test_stop_takes_the_request_away_while_the_engine_has_not_taken_it(self):
        for named in ((self.name,), ()):
            with self.subTest(named=bool(named)):
                self.resuming(seconds_ago=60)      # the supervisor is not running: the request waits
                request = self.home / "requests" / f"{self.name}.json"
                request.touch()
                said = self.typed("stop", *named)
                self.assertIn(f"The team has stopped: {self.name} has ended.", said)
                self.assertFalse(request.exists() or (self.run_folder / ".resuming").exists())
                self.assertEqual(running.state(self.run_folder), "ended")
        self.assertIn(f"Refused: {self.name} has ended already.", self.typed("stop", self.name))

    def test_stop_waits_for_a_run_that_is_starting_and_then_stops_it(self):
        self.resuming(seconds_ago=60)
        main, stopped, real = self.main_process(), [], running.run

        def it_has_started(_):
            self.record("run_resumed")
            (self.run_folder / ".resuming").unlink(missing_ok=True)

        def engine(*cmd, **how):
            if cmd[0] != running.ENGINE:
                return real(*cmd, **how)
            stopped.append(cmd[1:])
            main.kill()
            main.wait()
            self.record("run_done")
            return 0, ""

        said = self.here("stop", self.name, run=engine, time=mock.Mock(wraps=time, sleep=it_has_started))
        self.assertEqual(stopped, [("stop", self.name)])
        self.assertIn(f"The team has stopped: {self.name} has ended.", said)

    def test_stop_says_so_when_the_run_has_still_not_started(self):
        self.resuming(seconds_ago=60)
        main = self.main_process()
        said = self.here("stop", self.name, caught=lambda folder: False)
        self.assertIn(f"{self.name} is NOT stopped: it is coming back", said)
        self.assertIn(f"d9r team stop {self.name}", said)
        self.assertNotIn("has ended", said)
        self.assertTrue(running.alive(main.pid))

    def test_a_revive_gives_way_to_a_stop_that_was_typed_after_it(self):
        line = [sys.executable, str(self.home / "d9r_here.py"), str(SCRIPTS), "team", "stop", self.name]

        def while_it_sweeps(run_id):
            self.stop = subprocess.Popen(line, cwd=self.root, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.addCleanup(self.stop.wait)
            self.addCleanup(self.stop.kill)
            end = time.time() + 60
            while not running.being_stopped(self.run_folder) and time.time() < end:
                time.sleep(0.05)
            return real(run_id)

        real = running.sweep
        revived = self.here("revive", self.name, sweep=while_it_sweeps)
        stopped = self.stop.communicate(timeout=60)[0]
        self.assertIn(f"Refused: {self.name} is being stopped", revived)
        self.assertIn(f"The team has stopped: {self.name} has ended.", stopped)
        self.assertFalse((self.run_folder / "resumed.json").exists())

    def test_no_team_is_started_until_a_stop_is_done(self):
        with timings.alone(self.run_folder / "stop.lock"):
            said = self.here("start")
        self.assertIn(f"Refused: Nothing was started: {self.name} is being stopped just now", said)
        self.assertIn("Try again", said)
        self.assertNotIn("is being stopped", self.here("start"))
        held = []
        self.here("stop", self.name, cleared=lambda root: held.append(running.being_stopped(self.run_folder)) or "")
        self.assertEqual(held, [True])      # the stop is not done before the agents' folders are gone

    def test_the_folders_of_a_team_that_is_at_work_are_not_cleared(self):
        for args in (("commit", "-q", "--allow-empty", "-m", "first"), ("worktree", "add", "-q", "--detach", ".work/dev-1")):
            subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", *args], cwd=self.root, check=True)
        self.main_process()
        with mock.patch.object(running, "RUNS", self.home / "runs"):
            self.assertEqual(running.clear_work(self.root), (0, []))
            self.assertTrue((self.root / ".work" / "dev-1").is_dir())
            self.record("run_done")
            self.assertEqual(running.clear_work(self.root), (1, []))
        self.assertFalse((self.root / ".work").exists())

    def test_a_run_whose_end_a_stop_has_just_recorded_is_not_brought_back_or_offered(self):
        def stopped_meanwhile(folder):
            self.record("run_done")
            return False

        for command, stand_in in (("revive", "coming_back"), ("status", "being_stopped")):
            with self.subTest(command):
                self.record("run_resumed")      # it runs again, and its main process is gone
                said = self.here(command, **{stand_in: stopped_meanwhile}, sweep=lambda run_id: self.fail("it was brought back"))
                self.assertIn(self.name, said)
                self.assertRegex(said, "has ended|finished")
                self.assertNotIn("`d9r team revive` brings it back", said)
        self.assertFalse((self.run_folder / "resumed.json").exists())

    def test_a_fresh_mark_stays_fresh_however_long_the_list_of_programs_takes(self):
        self.resuming()
        clock = [time.time()]

        def slow():
            clock[0] += 60
            return {}

        with mock.patch.multiple(running, RUNS=self.home / "runs", programs=slow, time=mock.Mock(wraps=time, time=lambda: clock[0])):
            self.assertTrue(running.coming_back(self.run_folder))

    def test_a_stop_that_was_cut_off_does_not_keep_a_dead_run_from_coming_back(self):
        held = ("import pathlib, sys, time; sys.path.insert(0, sys.argv[1]); import timings\n"
                "with timings.alone(pathlib.Path(sys.argv[2])): print('held', flush=True); time.sleep(120)")
        stop = subprocess.Popen([sys.executable, "-c", held, str(SCRIPTS), os.path.relpath(self.run_folder / "stop.lock", self.run_folder)],
                                cwd=self.run_folder, stdout=subprocess.PIPE, text=True)
        self.addCleanup(stop.stdout.close)
        self.addCleanup(stop.wait)
        self.addCleanup(stop.kill)
        self.assertEqual(stop.stdout.readline().strip(), "held")
        self.assertIn("is being stopped", self.typed("revive", self.name))
        stop.kill()
        stop.wait()
        self.assertIn("TEAM STOPPED WITHOUT FINISHING", running.trouble(self.run_folder))
        self.assertIn(f"{self.name} is back.", self.typed("revive", self.name))


class WhatIsLeftBehind(unittest.TestCase):
    """Which programs are the run's, from a made-up list: number: (parent, began, file, command line)."""

    def found(self, everything):
        return sorted(running.left_behind(everything, "run-a1", 10))

    def test_what_has_the_runs_name_is_ended_whatever_the_program_is_called(self):
        self.assertEqual(self.found({
            10: (9, 9, None, "python d9r.py team revive run-a1"), 9: (1, 8, None, 'pwsh -c "d9r team revive run-a1 | more"'),
            20: (9, 9, None, 'pwsh -c "d9r team revive run-a1 | more"'),      # the shell's copy, for the other side of the pipe
            30: (999, 1, None, "powershell -c cd runs/run-a1"), 31: (30, 2, None, "node"), 32: (31, 3, None, "browser"),
            33: (30, 0, None, "older than 30: its parent was another program with that number"),
            40: (1, 1, None, "python -m neural_swarms.swarm up"), 41: (1, 1, None, "neural-swarm wait run-a1"),
            42: (1, 1, None, "python server.py --wait run-a1"), 50: (1, 1, None, "editor notes.md")}), [30, 31, 32, 42])

    def test_another_stop_or_revive_of_the_run_is_not_ended_and_neither_is_who_typed_it(self):
        self.assertEqual(self.found({
            10: (1, 9, None, "python d9r.py team revive run-a1"),
            20: (21, 9, None, '"python.exe" "C:\\d9r\\scripts\\d9r.py" team stop run-a1'), 21: (1, 8, None, "pwsh -c $r = 'run-a1'; d9r team stop $r"),
            22: (1, 9, None, 'cmd /c "d9r team "revive" "run-a1" && echo ok"'),
            30: (1, 9, None, "python d9r.py team stop run-a1-b"), 31: (1, 9, None, "python server.py stop run-a1")}), [30, 31])

    def test_a_number_that_was_given_out_again_is_not_the_parent(self):
        self.assertEqual(self.found({10: (9, 5, None, "d9r team stop run-a1"), 9: (1, 7, None, "python mailbox.py run-a1")}), [9])

    def test_the_shell_of_git_bash_is_found_though_windows_says_the_parent_is_gone(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("ps.exe", "msys-2.0.dll"):
                (pathlib.Path(folder) / name).touch()
            listed = ("      PID    PPID    PGID     WINPID   TTY         UID    STIME COMMAND\n"
                      "     1961    1960    1960      10     ?         197609 09:28:35 /c/python\n"      # in the place of sh, 11
                      "S    1960       1    1960      12     ?         197609 09:28:35 /usr/bin/bash\n")
            with mock.patch.object(running, "run", lambda *cmd, **_: (0, listed)):
                self.assertEqual(self.found({
                    10: (11, 5, None, "python d9r.py team stop run-a1"), 11: (998, 4, str(pathlib.Path(folder) / "sh.exe"), "sh d9r team stop run-a1"),
                    12: (13, 3, None, 'bash -c "d9r team stop run-a1; ls"'), 13: (1, 2, None, 'bash -c "d9r team stop run-a1; ls"'),
                    30: (999, 1, None, "python mailbox.py run-a1")}), [30])


if __name__ == "__main__":
    unittest.main()
