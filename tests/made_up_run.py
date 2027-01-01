"""The run of a team in the made-up project of `tests/try_project.py`: what the engine wrote down, and what GitHub says of it.

No agent worked in it. It merged #7 and #8, its smoke test is over the limit and let something through once, and its joint
test filed #46.
"""
import json
import sqlite3
import sys
import time

import test_timings
from test_json import node
from test_timings import checked, issue, story

AGO = 46      # minutes: as long as the run took
FAILED = "test_cart.Cart.test_total_after_a_discount"
LOG = """The report of this run.

- Merged: #7 The cart forgets, #8 The sum.
- Found by the joint test and filed: #46.
- Nothing waits for the owner."""


def record():
    it = story()
    first, mended = "1a" * 6, "2b" * 6
    for minute, line in ((11, checked("Smoke", "passed in", 44.2, first)), (13, checked("Full", "FAILED after", 95, first, FAILED)),
                         (16, checked("Smoke", "passed in", 41.8, mended)), (17, checked("Full", "passed in", 97, mended))):
        it.shell("dev-1", minute, minute + 1, "d9r check " + ("smoke" if "Smoke" in line else "full"), line)
    it.turn("dev-1", 35, 37, it.say(35, "lead", "dev-1", "Yours: issue #8.")).call("dev-1", 35, 35, "mcp__factory__start", {"issue": 8}, "#8 The sum: in progress.")
    it.shell("dev-1", 35.5, 35.5, "gh pr create --head issue-8-sum", "https://github.com/acme/shop/pull/10")
    it.call("dev-1", 36, 36, "mcp__factory__merge", {"pull": 10}, "Merged pull request #10 into main. #8 (#8 The sum: merged and closed.)")
    it.turn("tester-1", 38, 45, it.say(38, "lead", "tester-1", "Please try #7 (pull request #9) and #8 (#10) together on main."))
    it.shell("tester-1", 44, 44, "gh issue create --title 'The sum is wrong after a discount' --label follow-up --label P1", "https://github.com/acme/shop/issues/46")
    return it


def issues():
    """The issues it leaves behind, as `issues.json` has them."""
    return [{**node(46, "The sum is wrong after a discount", ["P1", "follow-up"]), "body": "Found by the joint test."},
            {**node(47, "The log of the team", ["team-log"]), "body": LOG}]


def github(begin):
    """What answers when the timings ask for the history of its issues and pull requests."""
    test_timings.T = begin
    return test_timings.GitHub(more=[issue(46, 44, "The sum is wrong after a discount", "follow-up", "P1")])


def write(folder, shop, over):
    """The run as the folder that the engine keeps of it. Without `over` it has not ended yet: that is for end()."""
    it, begin = record(), time.time() - AGO * 60
    if over:
        it.add(AGO, None, "run_done", stopped=False, outcome="quiescent")
    test_timings.write_run(folder, shop, it, begin)
    return begin


def end(record, seconds):
    """Stands in for the engine of a run that goes on: it is there until the run is over, and writes that down."""
    time.sleep(seconds)
    with sqlite3.connect(record) as db:
        db.execute("insert into events (ts, type, data) values (?, 'run_done', ?)",
                   (time.time(), json.dumps({"stopped": False, "outcome": "quiescent"})))


if __name__ == "__main__":
    end(sys.argv[1], float(sys.argv[2]))
