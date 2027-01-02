"""A made-up project to try `d9r check` and the timings of a run in, by hand. Not a test: unittest does not collect it.

    python tests/made_up.py          one example: a full test that is cut off, and one that passes

In Python: shop = Shop(folder); shop.shell("dev-1", f"{D9R} check full", stop_after=3); shop.timings()
The checks are real, and so are their records. The engine's run is made up, and GitHub is the stand-in of test_timings.py.
It writes only in the folder it is given. Stopping a shell with all it started is for Windows only.
"""
import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "scripts"), str(HERE)]

import board         # noqa: E402
import running       # noqa: E402
import team          # noqa: E402
import test_timings  # noqa: E402

D9R = f'python "{HERE.parent / "scripts" / "d9r.py"}"'
AGENTS = ("dev-1", "reviewer-1", "tester-1")
KEPT = 2000      # characters of what a command printed, as the engine keeps them
PAGE = """# How this project works

## Check it

| Level | Command | It takes |
|---|---|---|
| **Smoke test** | `python tests/smoke.py` | 5 seconds |
| **Full test** | `python -m unittest discover tests`, then `python tests/smoke.py` | 10 seconds |
"""


class Shop:
    def __init__(self, folder, fails=False):
        self.root, self.runs = pathlib.Path(folder).resolve() / "shop", pathlib.Path(folder).resolve() / "runs"
        (self.root / "tests").mkdir(parents=True)
        for name, text in (("d9r.md", PAGE), (".gitignore", ".work/\n__pycache__/\n"), ("tests/smoke.py", "print('a line\\n' * 600)\n"),
                           ("tests/test_cart.py", "import os, time, unittest\n\n\nclass Cart(unittest.TestCase):\n    def test_total(self):\n"
                            f"        time.sleep(float(os.environ.get('TAKES', '1')))\n        print('a line\\n' * 600)\n        self.assertFalse({fails})\n")):
            (self.root / name).write_text(text, encoding="utf-8")
        for line in (["init", "-q"], ["add", "-A"], ["-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", "All"],
                     *(["worktree", "add", "-q", "--detach", f".work/{agent}"] for agent in AGENTS)):
            subprocess.run(["git", *line], cwd=self.root, check=True, capture_output=True)
        self.began, self.record = time.time(), test_timings.Record()

    def minutes(self):
        return (time.time() - self.began) / 60

    def shell(self, agent, line, stop_after=None, takes=1):
        """An agent's command, in its own folder. stop_after: seconds, then its shell is stopped with all that it started."""
        start = self.minutes()
        its = subprocess.Popen(line, shell=True, cwd=self.root / ".work" / agent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "TAKES": str(takes)})
        if stop_after:
            time.sleep(stop_after)
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(its.pid)], capture_output=True, check=True)
        printed = its.communicate()[0].decode("utf-8", "replace")
        self.record.shell(agent, start, self.minutes(), line, printed[:KEPT])
        return printed

    def timings(self):
        """The run ends here, and is counted."""
        for agent in AGENTS:
            self.record.turn(agent, 0, self.minutes())
        test_timings.write_run(self.runs / "run-a1", self.root, self.record.add(self.minutes(), None, "run_done", outcome="quiescent"), self.began)
        out = io.StringIO()
        with (mock.patch.object(running, "RUNS", self.runs), mock.patch.object(running, "project", lambda: self.root),
              mock.patch.object(board, "gh", test_timings.GitHub()), contextlib.redirect_stdout(out), contextlib.suppress(SystemExit)):
            team.main(["timings", "run-a1", "--json"])
        return json.loads(out.getvalue())


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as made:
        shop = Shop(made)
        shop.shell("dev-1", f"{D9R} check full", stop_after=3, takes=60)
        shop.shell("dev-1", f"{D9R} check full")
        for one in shop.timings()["suites"]["full"]["runs"]:
            print({key: one[key] for key in ("agent", "seconds", "passed", "cut_off", "by_hand")})
