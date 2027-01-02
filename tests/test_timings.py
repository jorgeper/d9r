"""Where the time of a run went: what `d9r team timings` counts, and that it is kept however a run ends.

No test calls GitHub or needs a team at work: a run is a made-up record of the swarm engine, in a folder made
for the test, and GitHub is the history of one made-up issue and its pull request. The times are minutes.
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
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import activities # noqa: E402
import board      # noqa: E402
import check      # noqa: E402
import python_here    # noqa: E402, F401
import running    # noqa: E402
import team       # noqa: E402
import timings    # noqa: E402

T = 1_790_000_000      # when the made-up run began
A, B = "a1" * 20, "b2" * 20
PAGE = """# How this project works

| Level | Command | It takes | Who |
|---|---|---|---|
| **Unit tests** | `python -m unittest discover tests` | 5 seconds | the developer |
| **Smoke test**: does it still load | `python tests/smoke.py` | 5 seconds | the developer |
| **Full test**: everything | the two above, one after the other | 10 seconds | the tester |
"""


def at(minutes):
    return timings.stamp(T + minutes * 60)


class Record:
    """The engine's record of a run."""

    def __init__(self, begin=0):
        self.events, self.messages, self.calls = [(begin, None, "run_start", {})], [], 0
        for name in ("lead", "dev-1", "reviewer-1", "tester-1"):
            self.add(begin, name, "agent_start", model="model-x", effort="high", command=["C:\\somewhere\\private\\claude.EXE"])

    def add(self, minutes, agent, event, **data):
        self.events.append((minutes, agent, event, data))
        return self

    def say(self, minutes, who, to, text, asks=False):
        self.messages.append((minutes, who, to, text, asks))
        return len(self.messages)

    def turn(self, agent, start, end=None, *messages):
        self.add(start, agent, "turn_start", turn=1, messages=list(messages), notices=[])
        return self.add(end, agent, "turn_end", turn=1, tokens=1000) if end is not None else self

    def call(self, agent, start, end, title, given, output="", kind=None):
        self.calls += 1
        self.add(start, agent, "tool_call", call=f"c{self.calls}", title=title, kind=kind, input=given)
        if end is not None:
            self.add(end, agent, "tool_result", call=f"c{self.calls}", status="completed", output=output)
        return self

    def until(self, minutes):
        """The record as it was at that moment: what was going on has no end."""
        self.events = [event for event in self.events if event[0] < minutes]
        return self

    def shell(self, agent, start, end, command, output=""):
        return self.call(agent, start, end, "Bash", {"command": command}, output)


def story():
    """Issue #7, by pull request #9: the review sends it back while the test of the first commit goes on."""
    it = Record()
    to_dev = it.say(2, "lead", "dev-1", "Yours: issue #7. A secret-looking word: hunter2.")
    it.turn("lead", 0, 2)
    it.turn("dev-1", 2, 20, to_dev).call("dev-1", 3, 3, "mcp__factory__start", {"issue": 7}, "#7 The cart forgets: in progress. It carries your label.")
    it.shell("dev-1", 10, 11, "cd .work/dev-1 && python tests/smoke.py 2>&1 | tail -3")
    it.shell("dev-1", 19, 19, "gh pr create --base main --head issue-7-cart --label needs-review --label needs-test",
             "https://github.com/acme/shop/pull/9")
    review, test = it.say(20, "dev-1", "reviewer-1", "Please review pull request #9."), it.say(20, "dev-1", "tester-1", "Please test pull request #9.")
    it.turn("reviewer-1", 20, 24, review).shell("reviewer-1", 23, 23, "gh pr edit 9 --remove-label needs-review --add-label review-failed")
    it.turn("tester-1", 20, 30, test).shell("tester-1", 29, 29, "gh pr edit 9 --remove-label needs-test --add-label test-passed")
    it.turn("dev-1", 24, 28, it.say(24, "reviewer-1", "dev-1", "#9: must fix."))
    it.shell("dev-1", 27, 27, "gh pr edit 9 --remove-label review-failed --add-label needs-review")
    it.turn("reviewer-1", 28, 31, it.say(28, "dev-1", "reviewer-1", "#9 is fixed: please look again."))
    it.shell("reviewer-1", 30, 30, "gh pr edit 9 --add-label review-passed")
    it.turn("dev-1", 32, 35, it.say(31, "reviewer-1", "dev-1", "#9 passed."))
    it.call("dev-1", 33, 34, "mcp__factory__merge", {"pull": 9, "see": "the cart"}, "Merged pull request #9 into main. #7 (#7 The cart forgets: merged and closed.)")
    return it


class GitHub:
    """Stands in for board.gh: one issue and one pull request, with what happened to each, and more issues where a test needs them."""

    def __init__(self, away=False, edited=None, more=()):
        def label(minutes, name, on=True):
            return {"__typename": "LabeledEvent" if on else "UnlabeledEvent", "createdAt": at(minutes), "label": {"name": name}}

        def comment(minutes, body):
            return {"__typename": "IssueComment", "createdAt": at(minutes), "lastEditedAt": edited, "body": body}

        def commit(minutes, sha):
            return {"__typename": "PullRequestCommit", "commit": {"oid": sha, "committedDate": at(minutes), "parents": {"totalCount": 1}}}

        self.away, self.more = away, list(more)
        self.issue = {"number": 7, "title": "The cart forgets", "events": [
            label(-60, "queued"), label(3, "queued", False), label(3, "in-progress"), label(3, "dev-1"), label(34, "in-progress", False),
            label(34, "ready"), {"__typename": "ClosedEvent", "createdAt": at(34)}]}
        self.pull = {"number": 9, "title": "The cart remembers", "body": "Refs #7", "state": "MERGED", "additions": 12, "deletions": 3,
                     "headRefName": "issue-7-cart", "headRefOid": B, "mergeCommit": {"oid": "c3" * 20}, "events": [
            commit(18, A), label(19, "needs-review"), label(19, "needs-test"), label(23, "review-failed"),
            comment(23, "**reviewer-1:** Review passed" if edited else "**reviewer-1:** Must fix\n\n1. a line"), commit(26, B),
            label(27, "needs-review"), comment(29, f"**tester-1:** Test passed\n\nTested at {A[:7]}."), label(29, "test-passed"),
            label(30, "review-passed"), {"__typename": "MergedEvent", "createdAt": at(34)}]}

    def __call__(self, *args, mutate=False, check=True):
        if self.away:
            raise RuntimeError("error connecting to api.github.com")
        if args[:2] == ("repo", "view"):
            return "acme/shop\n"
        kind, its = ("pullRequests", [self.pull]) if "pullRequests(" in args[-1] else ("issues", [self.issue, *self.more])
        last = {"hasNextPage": False, "endCursor": None}
        nodes = [{"createdAt": at(-100), "updatedAt": at(500), "labels": {"nodes": []}, **it, "timelineItems": {"pageInfo": last, "nodes": it["events"]}} for it in its]
        return json.dumps({"data": {"repository": {"nameWithOwner": "acme/shop", kind: {"pageInfo": last, "nodes": nodes}}}})


def issue(number, minutes, title, *labels, state="OPEN", parent=None, events=()):
    return {"number": number, "title": title, "state": state, "createdAt": at(minutes), "parent": parent and {"number": parent},
            "labels": {"nodes": [{"name": label} for label in labels]}, "events": list(events)}


def checked(level, how, took, code=None, *failed, limit=True):
    """The line of `d9r check`, as its own code writes it into a record: behind a line end that is written out."""
    return ("...\\n" + f"{level} test {how} {took} seconds." + " Its limit is 30 seconds." * (level == "Smoke" and how == "passed in")
            + (f" Code: {code}." if code else "") + (" Failed: " + " ".join(f"<{name}>" for name in failed) if failed else "") + "\\n")


def write_run(folder, root, record, begin=T):
    """The record as the folder that the engine keeps of a run of the project in root."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "project.json").write_text(json.dumps({"path": str(root)}), encoding="utf-8")
    (folder / "harness.pid").write_text("4242", encoding="utf-8")
    (folder / "swarm.json").write_text(json.dumps({"name": "factory", "agents": []}), encoding="utf-8")
    (folder / "state.json").write_text(json.dumps({"agents": {"dev-1": {"tokens": 3000}}}), encoding="utf-8")
    with contextlib.closing(sqlite3.connect(folder / "events.db")) as db:
        db.execute("pragma synchronous = off")      # waiting for the disk was half the time of these tests, and a made-up run may be lost
        db.execute("create table events (id integer primary key, ts real, agent text, type text, data text)")
        db.execute("create table messages (id integer primary key, ts real, sender text, recipient text, text text, expect_reply integer)")
        db.executemany("insert into events (ts, agent, type, data) values (?, ?, ?, ?)",
                       [(begin + minutes * 60, agent, kind, json.dumps(data)) for minutes, agent, kind, data in sorted(record.events, key=lambda event: event[0])])
        db.executemany("insert into messages (ts, sender, recipient, text, expect_reply) values (?, ?, ?, ?, ?)",
                       [(begin + minutes * 60, *rest) for minutes, *rest in record.messages])
        db.commit()
    return folder


START = subprocess.run


def start(command, **given):
    """subprocess.run, but git is not started in a folder that is in no repo, as the made-up project is in most tests. It says the
    same there each time, and to ask it took most of the time of these tests. In a repo it is git itself."""
    if command[0] == "git" and "init" not in command:
        folder = pathlib.Path(command[2] if command[1] == "-C" else given.get("cwd") or ".").resolve()
        if not any((its / ".git").exists() for its in (folder, *folder.parents)):
            done = subprocess.CompletedProcess(command, 128, "", "fatal: not a git repository (or any of the parent directories): .git\n")
            if given.get("check"):
                done.check_returncode()
            return done
    return START(command, **given)


class Timings(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.folder.name).resolve() / "shop"
        self.root.mkdir()
        (self.root / "d9r.md").write_text(PAGE, encoding="utf-8")
        self.alive = False
        for patch in (mock.patch.object(running, "RUNS", self.root.parent / "runs"), mock.patch.object(running, "project", lambda: self.root),
                      mock.patch.object(running, "alive", lambda pid: self.alive), mock.patch.object(board, "gh", GitHub()),
                      mock.patch.object(subprocess, "run", start)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.folder.cleanup)

    def run_of(self, record, name="run-a1"):
        return write_run(running.RUNS / name, self.root, record)

    def d9r(self, *args):
        out, code = io.StringIO(), 0
        with contextlib.redirect_stdout(out):
            try:
                team.main(list(args))
            except SystemExit as leaving:
                code = leaving.code
        return out.getvalue(), code

    def count(self, record, name="run-a1"):
        folder = self.run_of(record, name)
        out, code = self.d9r("timings", name, "--json")
        self.assertEqual(code, 0, out)
        doc = json.loads(out)
        self.assertEqual(doc, json.loads((folder / "timings.json").read_text(encoding="utf-8")))
        return doc

    @staticmethod
    def rounds(issue):
        return [(entry["kind"], entry["who"], entry["asked_at"], entry["began_at"], entry["ended_at"], entry["result"]) for entry in issue["rounds"]]

    @staticmethod
    def waits(its):
        return [(span["from"], span["to"], span["for"]) for span in its["spans"] if span["state"] == "waiting"]

    def test_outside_a_repo_git_says_what_its_stand_in_says(self):
        for command in (["git", "-C", str(self.root), "rev-list", "-1", "HEAD"], ["git", "rev-parse", "--git-common-dir"]):
            its, real = (run(command, cwd=self.root, capture_output=True, text=True) for run in (start, START))
            self.assertEqual((its.returncode, its.stdout), (real.returncode, real.stdout))
            self.assertRaises(subprocess.CalledProcessError, start, command, cwd=self.root, check=True)

    def test_every_round_has_its_own_times_also_when_a_review_and_a_test_go_on_at_once(self):
        doc = self.count(story().add(36, None, "run_done", stopped=False, outcome="quiescent"))
        issue, = doc["issues"]
        self.assertEqual(self.rounds(issue), [
            ("build", "dev-1", None, at(3), at(19), "built"),
            ("review", "reviewer-1", at(19), at(20), at(23), "failed"),
            ("test", "tester-1", at(19), at(20), at(29), "passed"),
            ("build", "dev-1", at(23), at(24), at(27), "built"),
            ("review", "reviewer-1", at(27), at(28), at(30), "passed"),
            ("merge", "dev-1", at(30), at(32), at(34), "merged")])
        test = issue["rounds"][2]
        self.assertEqual((test["commit"], test["commit_from"], test["of_merged"], test["commits_after"]), (A, "comment", False, 1))
        self.assertEqual([entry["of_merged"] for entry in issue["rounds"]], [False, False, False, True, True, True])
        self.assertEqual([issue[key] for key in ("queued_at", "started_at", "ready_for_review_at", "passed_at", "accepted_at", "merged_at")],
                         [at(-60), at(3), at(19), at(30), None, at(34)])
        self.assertEqual((issue["commit"], issue["had_tester"], issue["lines"]), (B, True, {"added": 12, "removed": 3}))
        self.assertEqual(doc["ended_on"], {"issue": 7, "merged": True, "until": at(34), "seconds": 31 * 60, "seconds_after_the_one_before": None})
        self.assertIn("1 test that passed was of code that changed afterwards (#7)", "\n".join(timings.lines(doc)))

    def test_what_a_result_was_of_is_not_guessed(self):
        """The first commit was asked about, the second came before the result, and nobody named one."""
        for name, tester in (("one-agent-gives-both", False), ("a-tester-at-work-meanwhile", True)):
            with self.subTest(name):
                record, hub = story().add(36, None, "run_done", outcome="quiescent"), GitHub()
                hub.pull["events"] = [event for event in hub.pull["events"] if "**tester-1" not in event.get("body", "")]
                if not tester:
                    record.events = [event for event in record.events if event[1] != "tester-1"]
                    next(event for event in hub.pull["events"] if event.get("label") == {"name": "test-passed"})["createdAt"] = at(30)
                with mock.patch.object(board, "gh", hub):
                    doc = self.count(record, name)
                test, = (entry for entry in doc["issues"][0]["rounds"] if entry["kind"] == "test")
                self.assertEqual((test["result"], test["began_at"]), ("passed", at(20) if tester else None))
                self.assertEqual([test[key] for key in ("commit", "commit_from", "of_merged", "commits_after")], [None] * 4)
                self.assertNotIn("changed afterwards", "\n".join(timings.lines(doc)))

    def test_working_and_waiting_and_sleeping_are_told_apart(self):
        doc = self.count(story().add(36, None, "run_done", stopped=False, outcome="quiescent"))
        agents = {agent["name"]: agent for agent in doc["agents"]}
        dev = agents["dev-1"]
        self.assertEqual((dev["working_seconds"], dev["asleep_seconds"]), (25 * 60, 3 * 60))      # before its message, and after the merge
        self.assertEqual(self.waits(dev), [(at(20), at(23), "review and test"), (at(23), at(24), "test"), (at(28), at(29), "review and test"),
                                           (at(29), at(30), "review"), (at(30), at(32), "merge")])
        self.assertEqual((dev["tokens"], agents["lead"]["tokens"], dev["program"]), (3000, None, "claude"))
        issue, = doc["issues"]
        self.assertEqual(self.waits(issue), [(at(0), at(2), "agent"), (at(31), at(32), "merge")])
        for its in agents.values():
            self.assertEqual(its["working_seconds"] + sum(its["waiting_seconds"].values()) + its["asleep_seconds"], doc["seconds"])

    def test_a_run_is_counted_however_it_ended(self):
        by_the_engine = story().until(32).add(32, None, "run_done", stopped=True, outcome="stopped")
        by_d9r = story().until(32).add(300, None, "run_done", stopped=True, outcome="stopped", ended="died", note="closed by d9r")
        before_this = story().until(32).add(32.5, None, "run_done", stopped=True, outcome="stopped", note="closed by d9r")
        for name, record, state, minutes in (
                ("finished", story().add(36, None, "run_done", outcome="quiescent"), "finished", 36),
                ("stopped", by_the_engine, "stopped", 32), ("closed-later", by_d9r, "died", 31), ("older-record", before_this, "stopped", 31),
                ("no-end", story().until(32), "died", 31), ("no-tokens-left", story().until(32).add(32, None, "run_done", outcome="out of budget"), "out of budget", 32)):
            with self.subTest(name):
                doc = self.count(record, name)
                self.assertEqual((doc["state"], doc["ended_at"], doc["seconds"], doc["schema"]), (state, at(minutes), minutes * 60, 2))
                self.assertEqual(doc["issues"][0]["merged_at"], at(34) if state == "finished" else None)

    def test_a_change_that_was_taken_out_again_is_not_told_as_merged(self):
        hub = GitHub()
        hub.issue["events"].append({"__typename": "ReopenedEvent", "createdAt": at(35)})
        with mock.patch.object(board, "gh", hub):
            doc = self.count(story().add(36, None, "run_done", outcome="quiescent"), "taken-out")
        self.assertEqual((doc["issues"][0]["merged_at"], doc["merged"]), (None, []))

    def test_a_run_that_died_and_was_brought_back_was_down_in_between(self):
        doc = self.count(story().until(32).add(50, None, "run_done", outcome="stopped", stopped=True, ended="died", note="closed by d9r")
                         .add(51, None, "run_resumed").turn("dev-1", 52, 53).add(54, None, "run_done", outcome="quiescent"))
        self.assertEqual([(one["from"], one["to"], one["ended"]) for one in doc["stretches"]], [(at(0), at(31), "died"), (at(51), at(54), "finished")])
        self.assertEqual((doc["state"], doc["seconds"], doc["down_seconds"]), ("finished", 34 * 60, 20 * 60))
        self.assertIn("without the 20 min that it was down", timings.lines(doc)[0])

    def test_a_run_that_goes_on_can_be_asked(self):
        self.alive = True
        with mock.patch.object(timings.time, "time", lambda: T + 22 * 60):
            doc = self.count(story().until(22))
        self.assertEqual((doc["state"], doc["seconds"], doc["merged"]), ("running", 22 * 60, []))
        self.assertEqual([(entry["kind"], entry["ended_at"], entry["result"]) for entry in doc["issues"][0]["rounds"]],
                         [("build", at(19), "built"), ("review", None, None), ("test", None, None)])
        self.assertIn("run-a1 took 22 min so far, and goes on. It merged nothing.", timings.lines(doc)[0])
        self.assertEqual((doc["ended_on"], timings.lines(doc)[2]), (None, "Not merged yet: #7, worked on for 20 min."))

    def test_an_issue_of_two_runs_has_its_own_times_in_each(self):
        self.count(story().until(22), "the-first")
        again = Record(begin=100)
        again.turn("dev-1", 101, 110, again.say(101, "lead", "dev-1", "Yours: issue #7, pull request #9."))
        again.call("dev-1", 108, 109, "mcp__factory__merge", {"pull": 9}, "Merged pull request #9 into main.").add(111, None, "run_done", outcome="quiescent")
        late = GitHub()
        for it in (late.issue, late.pull):
            it["events"] = [{**event, "createdAt": at(109)} if event.get("createdAt") == at(34) else event for event in it["events"]]
        with mock.patch.object(board, "gh", late):
            second, first = self.count(again, "the-second"), json.loads(self.d9r("timings", "the-first", "--json")[0])
        one, two = first["issues"][0], second["issues"][0]
        self.assertEqual((one["started_before"], one["started_at"], one["merged_at"], one["working_seconds"]), (False, at(3), None, 18 * 60))
        self.assertEqual((two["started_before"], two["started_at"], two["merged_at"], two["working_seconds"]), (True, None, at(109), 8 * 60))
        self.assertEqual([entry["kind"] for entry in two["rounds"]], ["merge"])
        self.assertIs(two["had_tester"], True)      # in the first
        self.assertEqual(second["ended_on"]["seconds"], 9 * 60)
        self.assertIn("The end waited for #7, begun before this run, 9 min from the start of this run to its merge", timings.lines(second)[2])

    def test_a_test_of_an_earlier_run_by_nobody_knows_whom_is_not_said_to_be_no_tester(self):
        record, hub = Record(begin=32).add(36, None, "run_done", outcome="quiescent"), GitHub()
        hub.pull["events"] = [event for event in hub.pull["events"] if "**tester-1" not in event.get("body", "")]
        with mock.patch.object(board, "gh", hub):
            issue, = self.count(record)["issues"]
        self.assertEqual(([entry["kind"] for entry in issue["rounds"]], issue["had_tester"]), (["merge"], None))

    def test_a_wait_for_the_owner_and_one_that_is_not_known(self):
        record = Record()
        record.turn("dev-1", 2, 5, record.say(2, "lead", "dev-1", "Yours: issue #7.")).call("dev-1", 3, 3, "mcp__factory__start", {"issue": 7})
        hub = GitHub()
        hub.pull["number"], hub.pull["body"], hub.pull["headRefName"], hub.pull["events"] = 90, "", "elsewhere", []
        hub.issue["events"] = [{"__typename": kind, "createdAt": at(minutes), "label": {"name": name}} for minutes, kind, name in (
            (3, "LabeledEvent", "in-progress"), (3, "LabeledEvent", "dev-1"), (6, "LabeledEvent", "needs-owner"), (9, "UnlabeledEvent", "needs-owner"))]
        with mock.patch.object(board, "gh", hub):
            doc = self.count(record.add(12, None, "run_done", outcome="quiescent"))
        dev = next(agent for agent in doc["agents"] if agent["name"] == "dev-1")
        self.assertEqual(self.waits(dev), [(at(5), at(6), "not known"), (at(6), at(9), "owner"), (at(9), at(12), "not known")])
        self.assertEqual((doc["ended_on"]["issue"], doc["ended_on"]["merged"], doc["merged"]), (7, False, []))

    def test_a_test_that_comes_after_the_review_and_a_change_after_both(self):
        def stands(*labels):
            hub = GitHub()
            hub.pull["events"] = [{"__typename": "LabeledEvent" if on else "UnlabeledEvent", "createdAt": at(minutes), "label": {"name": name}}
                                  for minutes, name, on in labels]
            with mock.patch.object(board, "gh", hub):
                issue, = self.count(Record().add(33, None, "run_done", outcome="quiescent"), f"run-{len(labels)}")["issues"]
            return [(span["to"], span["for"]) for span in issue["spans"]][2:], [(entry["kind"], entry["result"]) for entry in issue["rounds"]]
        once = [(5, "needs-review", True), (8, "needs-review", False), (8, "review-passed", True), (10, "needs-test", True),
                (15, "needs-test", False), (15, "test-passed", True)]
        self.assertEqual(stands(*once)[0], [(at(8), "review"), (at(15), "test"), (at(33), "merge")])
        waits, rounds = stands(*once, (20, "needs-review", True), (20, "review-passed", False), (20, "test-passed", False), (24, "review-passed", True))
        self.assertEqual(waits, [(at(8), "review"), (at(15), "test"), (at(20), "merge"), (at(24), "review"), (at(33), "test")])
        self.assertEqual(rounds, [("build", "built"), ("review", "passed"), ("test", "passed"), ("review", "passed")])

    def test_an_issue_without_a_tester_waits_for_its_merge_once_it_is_reviewed(self):
        def label(minutes, name):
            return {"__typename": "LabeledEvent", "createdAt": at(minutes), "label": {"name": name}}
        for name, said in (("an older run", [label(-60, "no-tester")]), ("one tester for the run", [])):
            with self.subTest(name):
                hub = GitHub()
                hub.issue["events"] = said + hub.issue["events"]
                hub.pull["events"] = [label(5, "needs-review"), label(8, "review-passed"), {"__typename": "MergedEvent", "createdAt": at(34)}]
                with mock.patch.object(board, "gh", hub):
                    issue, = self.count(Record().add(36, None, "run_done", outcome="quiescent"), name.replace(" ", "-"))["issues"]
                self.assertEqual([(span["to"], span["for"]) for span in issue["spans"]][-2:], [(at(8), "review"), (at(34), "merge")])
                self.assertEqual((issue["passed_at"], issue["had_tester"]), (at(8), False))

    def test_the_one_tester_of_a_run_is_counted_when_only_one_change_was_merged(self):
        hub = GitHub(more=[issue(8, -50, "The sum")])
        hub.pull["events"] = [{"__typename": "MergedEvent", "createdAt": at(34)}]
        for text, tried in (("Please look at the whole. Merged in this run: #7.", [[7]]), ("#7 is merged. Please test #8 now.", [])):
            record = Record()
            record.turn("tester-1", 38, 60, record.say(38, "lead", "tester-1", text))
            with self.subTest(text), mock.patch.object(board, "gh", hub):
                doc = self.count(record.add(61, None, "run_done", outcome="quiescent"), f"run-{len(tried)}")
                self.assertEqual([one["issues"] for one in doc["joint_tests"]], tried)
                self.assertEqual([one["working_seconds"] for one in doc["joint_tests"]], [22 * 60] * len(tried))

    def test_which_waits_came_from_the_owners_order_to_build_in_a_row(self):
        def label(minutes, name, on=True):
            return {"__typename": "LabeledEvent" if on else "UnlabeledEvent", "createdAt": at(minutes), "label": {"name": name}}
        row, off = [label(-60, "in-a-row")], [label(20, "in-a-row", on=False)]
        for name, first, second, ordered in (("row", row, row, 34), ("only one of them", [], row, 0), ("no row", [], [], 0), ("taken back", row, row + off, 20),
                                             ("the first one leaves it", row + off, row, 20)):
            with self.subTest(name):
                hub = GitHub(more=[issue(8, -70, "The sum", "P2", "no-tester", "owner-chose", events=sorted(
                    [*second, label(-60, "queued"), label(40, "queued", on=False), label(40, "in-progress")], key=lambda event: event["createdAt"]))])
                hub.issue["events"] = sorted([*first, *hub.issue["events"]], key=lambda event: event["createdAt"])
                with mock.patch.object(board, "gh", hub):
                    doc = self.count(story().add(50, None, "run_done", outcome="quiescent"), name.replace(" ", "-"))
                its = {it["number"]: it for it in doc["issues"]}
                self.assertEqual((its[7]["ordered_wait_seconds"], its[8]["ordered_wait_seconds"]), (0, ordered * 60))      # the first one waited for nobody
                self.assertGreaterEqual(sum(its[8]["waiting_seconds"].values()), 40 * 60)      # it is a part of the waits
                self.assertEqual((its[8]["priority"], its[8]["no_tester_from"], its[7]["no_tester_from"]), ("P2", "owner", None))
                self.assertEqual(f"in a row, which is a part of the waits above: #8 {ordered} min." in "\n".join(timings.lines(doc)), bool(ordered))

    def test_without_github_it_keeps_what_it_can_and_loses_nothing_later(self):
        record = story().add(36, None, "run_done", outcome="quiescent")
        with mock.patch.object(board, "gh", GitHub(away=True)):
            less = self.count(record)
            self.assertFalse(less["from_github"])
            self.assertIn("error connecting", less["missing"][0]["why"])
            issue = less["issues"][0]
            self.assertEqual((issue["merged_at"], issue["queued_at"], issue["accepted_at"], issue["lines"], issue["commit"]), (at(34), None, None, None, None))
            self.assertEqual([entry["result"] for entry in issue["rounds"]], ["built", "failed", "passed", "built", "passed", "merged"])
            self.assertEqual({entry["of_merged"] for entry in issue["rounds"]}, {None})
        more = json.loads(self.d9r("timings", "--json")[0])
        self.assertEqual((more["from_github"], more["issues"][0]["commit"]), (True, B))
        with mock.patch.object(board, "gh", GitHub(away=True)):
            self.assertEqual(json.loads(self.d9r("timings", "--json")[0]), more)

    def test_what_went_wrong_with_github_is_kept_without_a_path_and_says_how_to_mend_it(self):
        for at_, (said, kept) in enumerate((
                ("open /home/jane/.config/gh/hosts.yml: permission denied", "open (a file): permission denied"),
                ("open C:\\Users\\Jane Doe\\AppData\\GitHub CLI\\hosts.yml: Access is denied.", "open (a file): Access is denied."),
                ("fatal: not a git repository: 'C:/Users/jane/shop/.git'", "fatal: not a git repository: (a file)"),
                ("rename ~/a b/x.yml: /home/o'hara/y.yml: no space left", "rename (a file): no space left"),
                ("no such file: file:///home/jane/x, ../jane/y and \\\\server\\jane", "no such file: (a file)"),
                ('Post "https://api.github.com/graphql": dial tcp: lookup api.github.com: no such host',) * 2,
                ("Could not resolve to a Repository with the name 'acme/shop'.",) * 2)):
            with self.subTest(said), mock.patch.object(board, "gh", side_effect=RuntimeError(said + "\nmore at /home/jane")):
                doc = self.count(story().add(36, None, "run_done", outcome="quiescent"), f"run-{at_}")
                self.assertEqual(doc["missing"][0]["why"], kept)
                self.assertIn(f"filled in by asking again once it answers: d9r team timings run-{at_}", timings.lines(doc)[-1])
        self.assertNotIn("asking again", self.d9r("timings", "run-0")[0])

    def test_a_count_from_an_older_record_never_replaces_one_from_a_newer(self):
        """A watcher that sees the run as dead counts it, and is done only after the stop that ended it."""
        folder = self.run_of(story().until(32))
        with contextlib.closing(running.events(folder)) as db:
            watchers = timings.whole(folder, db, "dead", self.root)
        (folder / "events.db").unlink()
        stopped = self.count(story().until(32).add(31, None, "run_done", outcome="stopped", stopped=True, ended="stopped", note="closed by d9r"))
        self.assertEqual((watchers["state"], stopped["state"]), ("died", "stopped"))
        self.assertEqual(timings.keep(folder, watchers), stopped)
        self.assertEqual(json.loads((folder / "timings.json").read_text(encoding="utf-8")), stopped)
        del stopped["record_events"]      # one that was kept before there was such a number
        (folder / "timings.json").write_text(json.dumps(stopped), encoding="utf-8")
        self.assertEqual(timings.keep(folder, watchers), watchers)

    def test_two_that_keep_at_once_do_it_one_after_the_other(self):
        folder = self.run_of(Record())
        other = threading.Thread(target=timings.keep, args=(folder, {"schema": 1, "record_events": 1, "from_github": True}))
        with timings.alone(folder / "timings.lock"):
            other.start()
            other.join(0.3)
            self.assertFalse((folder / "timings.json").exists())
        other.join(30)
        self.assertTrue((folder / "timings.json").exists())

    def test_a_comment_that_was_edited_does_not_change_what_the_label_said(self):
        with mock.patch.object(board, "gh", GitHub(edited=at(200))):
            doc = self.count(story().add(36, None, "run_done", outcome="quiescent"))
        self.assertEqual([entry["result"] for entry in doc["issues"][0]["rounds"]], ["built", "failed", "passed", "built", "passed", "merged"])

    def test_the_projects_own_tests_are_counted_however_they_are_typed(self):
        record = Record().turn("dev-1", 1, 60)
        record.shell("dev-1", 2, 3, "cd Z:\\x; python .work\\dev-1\\tests\\smoke.py")                                    # a smoke test
        record.shell("dev-1", 4, 6, "python -m unittest discover tests && python tests/smoke.py")                        # a full test, once
        record.shell("dev-1", 7, 8, "python -m unittest discover tests")                                                 # neither
        record.shell("dev-1", 9, 9, "grep -n 'python tests/smoke.py' d9r.md; cat tests/smoke.py")                         # only read
        record.shell("dev-1", 10, 11, "python tests/smoke.py", "Command was moved to the background")                    # how long is not known
        record.shell("dev-1", 12, 13, "cd .work/dev-1 && d9r check --as dev-1").shell("dev-1", 14, 16, "python scripts/d9r.py check full --write")
        record.shell("dev-1", 17, 18, "d9r check unit tests/test_cart.py; d9r check --help")                              # neither
        record.shell("dev-1", 19, 20, 'python "C:\\a folder\\scripts\\d9r.py" check smoke --as dev-1')
        record.shell("dev-1", 21, 21, "d9r check full --dry-run").shell("dev-1", 22, 22, "d9r check full", "Refused: the page names no command")
        record.add(61, None, "run_done", outcome="quiescent")

        def counted(name):
            found = self.count(record, name)["suites"]
            return [(its["times"], its["seconds"], its["seconds_not_known_for"]) for its in (found["smoke"], found["full"])]
        self.assertEqual(counted("two-levels"), [(4, 180, 1), (2, 240, 0)])
        (self.root / "d9r.md").write_text(PAGE.replace("the two above, one after the other", "`python tests/smoke.py`"), encoding="utf-8")
        self.assertEqual(counted("the-same-command"), [(5, 300, 1), (1, 120, 0)])
        (self.root / "d9r.md").write_text(PAGE.replace("`python tests/smoke.py`", "`python tests/<the file>`"), encoding="utf-8")
        self.assertEqual(counted("a-command-left-open"), [(4, 180, 1), (2, 240, 0)])
        (self.root / "d9r.md").write_text(PAGE.replace("`python tests/smoke.py`", "`python tests/smoke.py > out.log`"), encoding="utf-8")
        self.assertEqual(counted("a-command-that-keeps-its-output"), [(4, 180, 1), (2, 240, 0)])

    def test_a_test_is_counted_inside_another_shell_and_with_its_path_in_a_variable(self):
        both = "python -m unittest discover tests; python tests/smoke.py"
        lines = {      # what an agent typed: the smoke tests and the full tests in it
            'cmd /c "python scripts\\d9r.py check full 2>&1" | Select-Object -Last 6': (0, 1),
            '& $env:ComSpec /c "d9r check smoke --as dev-1 2>&1"': (1, 0),
            '$d="C:/a folder/d9r.py"; python $d check smoke --as dev-1; "exit $LASTEXITCODE"; python $d check full 2>&1 | select -last 9': (0, 1),
            'd=/opt/d9r.py\npython "$d" check full': (0, 1),
            "python $d check full": (0, 1),      # set by a line before this one
            '$T="C:\\tools\\"; cmd /c "python $T\\d9r.py check smoke"': (1, 0),      # the path ends with the sign that is an escape in bash
            'if (-not (git ls-files -u)) { cmd /c "python tests\\smoke.py 2>&1" | Select-Object -Last 3 }': (1, 0),
            'cmd /c "python -m unittest discover tests 2>&1"; cmd /c "python tests/smoke.py"': (0, 1),
            'cmd /c "python -m unittest discover tests && python tests\\smoke.py"': (0, 1),
            f"bash -lc '{both}'": (0, 1),
            "@'\nit's \"odd\n'@ | Set-Content x.txt\ncmd /c \"d9r check full\"": (0, 1),      # after a text with a quote that is never closed
            # the output of one test, kept in a variable and looked at
            'out="$(python scripts/d9r.py check full 2>&1)"; echo "$out" | tail -5; echo "$out"': (0, 1),
            'd=/opt/d9r.py; out="$(python "$d" check full 2>&1)"; echo "$out"': (0, 1),
            'out="$(python "$d" check full 2>&1)"; echo "$out"': (0, 1),
            '$out = "$(python "$d" check full 2>&1)"; cmd /c "echo $out"; bash -c "$out"': (0, 1),
            'bash -lc "out=\\$(d9r check full)"': (0, 1),
            '$p = "$(Split-Path `"$p`")"; echo "$p"; d9r check full': (0, 1),      # it names itself
            "$p = 'cmd /c \"$p\"'; cmd /c \"$p\"; d9r check full": (0, 1),
            'echo "it is \\$(d9r check full)"; echo "and `$(d9r check full)"': (0, 1),      # only one of the two is escaped, in either shell
            'echo "a $(never closed"; d9r check full': (0, 1),
            f"@'\n{both}\n'@ | Set-Content x.txt": (0, 0),
            f"cat > x.txt <<'EOF'\n{both}\nEOF": (0, 0),
            f'git commit -m "Say how:\n{both}\nd9r check full"': (0, 0),
            'rg "cmd /c \'d9r check full\'" .; Select-String -Pattern "x; d9r check smoke" README.md': (0, 0),
            f"# {both}\necho 'd9r check full'": (0, 0),
            "$d check-full; python $d check unit": (0, 0),
            'echo "' + "\\" * 5000: (0, 0),      # and these come to an end
            '"$(' * 2000: (0, 0),
        }
        for at, (line, tests) in enumerate(lines.items()):
            with self.subTest(line[:80]):
                record = Record().turn("dev-1", 1, 5).shell("dev-1", 2, 3, line).add(6, None, "run_done", outcome="quiescent")
                found = self.count(record, f"run-{at}")["suites"]
                self.assertEqual((found["smoke"]["times"], found["full"]["times"]), tests)

    def test_a_refusal_is_of_the_test_that_did_not_run(self):
        record = Record().turn("dev-1", 1, 9).shell("dev-1", 2, 3, "d9r ready 7; d9r check full", "Refused: #7 is not open\nFull test passed in 20.1 seconds.")
        record.shell("dev-1", 4, 5, "python $d check $level", "Smoke test passed in 1.0 seconds.").shell("dev-1", 6, 7, "python $d check $level", "no such file")
        found = self.count(record.add(10, None, "run_done", outcome="quiescent"))["suites"]
        self.assertEqual((found["smoke"]["times"], found["full"]["times"]), (1, 1))

    def test_a_full_test_that_was_not_recognised_is_not_one_that_was_not_run(self):
        def counted(name, *typed):
            record = story().add(36, None, "run_done", outcome="quiescent")
            for line in typed:
                record.shell("dev-1", 33, 33.5, line)
            doc = self.count(record, name)
            full = doc["suites"]["full"]
            return full["times"], full["not_seen_for"], [one["what"] for one in doc["missing"] if "full test" in one["what"]], self.d9r("timings", name)[0]
        times, unseen, missing, said = counted("hidden", "./everything.sh")
        self.assertEqual((times, unseen, missing), (None, [7], ["whether the full test was run for #7"]))
        self.assertIn("whether the full test was run for #7 (no command that was seen could be told to be it, which does not mean that it was not run)", said)
        self.assertEqual(counted("seen", "d9r check full")[:3], (1, [], []))
        (self.root / "d9r.md").write_text(PAGE.replace("the two above, one after the other", "TODO"), encoding="utf-8")
        self.assertEqual(counted("no-command")[:3], (None, None, ["how often the full test ran"]))

    def test_a_full_test_that_fails_says_whether_the_smoke_test_had_let_it_through(self):
        one, two = "1a" * 6, "2b" * 6
        passed, failed = "passed in", "FAILED after"
        for name, smoke, full, more, said in (
                ("the-same-code", (passed, one), (failed, one), (), (True, True)),
                ("other-code", (passed, one), (failed, two), (), (None, True)),
                ("no-code-in-an-older-run", (passed, None), (failed, None), (), (None, True)),
                ("smoke-had-failed", (failed, one), (failed, one), (), (False, False)),
                ("it-passes-the-next-time", (passed, one), (failed, one), ((passed, one),), (False, True)),
                ("no-smoke", None, (failed, one), (), (None, None))):
            with self.subTest(name):
                record = story()
                if smoke:
                    record.shell("dev-1", 12, 13, "d9r check smoke", checked("Smoke", smoke[0], 4.5, smoke[1]))
                for minute, (how, code) in enumerate((full, *more), 14):
                    record.shell("dev-1", minute, minute + 1, "d9r check full", checked("Full", how, 60.5, code, *["Cart.test_total", "a b"] * (how == failed)))
                found = self.count(record.add(36, None, "run_done", outcome="quiescent"), name)["suites"]
                run = found["full"]["runs"][0]
                self.assertEqual((run["passed"], run["test_seconds"], run["code"], run["failed_tests"]), (False, 60.5, full[1], ["Cart.test_total", "a b"]))
                self.assertEqual((run["smoke_let_it_through"], run["smoke_passed_before"]), said)

    def test_a_check_that_prints_a_lot_is_known_though_the_log_keeps_only_the_beginning(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / "d9r.md").write_text(PAGE.replace("\n\n", "\n\n## Check it\n\n", 1).replace(
            "the two above, one after the other", "`python -m unittest discover tests`, then `python tests/smoke.py`"), encoding="utf-8")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)
        (self.root / "tests").mkdir()
        (self.root / "tests" / "smoke.py").write_text("print('a line of the smoke test\\n' * 500)", encoding="utf-8")
        (self.root / "tests" / "test_cart.py").write_text(
            "import unittest\n\n\nclass Cart(unittest.TestCase):\n    def test_total(self):\n        print('a line of a test\\n' * 500)\n        self.fail()\n", encoding="utf-8")
        record = story()
        for minute, level in ((12, "smoke"), (14, "full")):
            out = io.StringIO()
            with (contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()), mock.patch.object(check.time, "time", side_effect=[T + minute * 60 + 1, T + minute * 60 + 46]),
                  self.assertRaises(SystemExit) as leaving):
                check.main([level, "--as", "dev-1"])
            self.assertEqual((leaving.exception.code, len(out.getvalue()) > 4000), (int(level == "full"), True))
            record.shell("dev-1", minute, minute + 1, f"d9r check {level} --as dev-1", out.getvalue()[:2000])      # as the engine cuts it
        found = self.count(record.add(36, None, "run_done", outcome="quiescent"))["suites"]
        by_hand, smoke = found["smoke"]["runs"]      # the first is typed by hand, in the story
        full, = found["full"]["runs"]
        self.assertEqual([(run["passed"], run["seconds"], run["issue"], run["agent"], run["times"], run["by_hand"], run["cut_off"], run["failed_tests"]) for run in (smoke, full)],
                         [(True, 45, 7, "dev-1", 1, 0, False, None), (False, 45, 7, "dev-1", 1, 0, False, ["test_cart.Cart.test_total"])])
        self.assertEqual((by_hand["by_hand"], by_hand["passed"], found["smoke"]["by_hand"], found["full"]["by_hand"]), (1, None, 1, 0))
        self.assertRegex(smoke["code"], "^[0-9a-f]{12}$")
        self.assertIsNotNone(smoke["test_seconds"])
        self.assertTrue(full["smoke_let_it_through"])

    def test_the_records_of_this_run_are_counted_once_and_one_without_an_end_was_cut_off(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)

        def kept(minutes, level, agent, passed=None, pid=1):
            path = check.records_of(self.root) / f"{T * 1000 + minutes * 60_000}-{pid}.jsonl"
            check.noted(path, level=level, agent=agent, code="1a" * 6, pid=pid, started_at=T + minutes * 60)
            if passed is not None:
                check.noted(path, ended_at=T + minutes * 60 + 30, passed=passed, seconds=29.5, failed_tests=None)
        record = Record().turn("dev-1", 1, 60).turn("lead", 1, 60)
        record.shell("dev-1", 5, 7, "d9r check smoke")
        kept(5, "smoke", "dev-1")                              # cut off
        record.shell("dev-1", 10, 11, "d9r check full", "Command was moved to the background")
        kept(10, "full", "dev-1", pid=99)                      # goes on, while the run does
        record.shell("dev-1", 20, 21, "./everything.sh")
        kept(20, "full", "dev-1", True)                        # in a script, where the log cannot show it
        kept(-30, "full", "dev-1", True)                       # of an earlier run
        kept(25, "full", "dev-9", True)                        # of nobody in this run
        kept(26, "unit", "dev-1", True)
        record.shell("lead", 31, 32, "d9r check smoke")
        kept(31, "smoke", None, True)                          # its folder does not say whose it is, and the call does
        record.shell("dev-1", 35, 36, "d9r check smoke && d9r check full")
        kept(35, "smoke", "dev-1", False)                      # so the full test was not begun
        record.shell("dev-1", 40, 41, "d9r check full", checked("Full", "passed in", 60))      # by a version that keeps no record
        record.shell("dev-1", 45, 46, "python tests/smoke.py")

        def counted(name):
            out, code = self.d9r("timings", name, "--json")
            self.assertEqual(code, 0, out)
            its = json.loads(out)["suites"]
            return its, [[(run["at"], run["agent"], run["passed"], run["seconds"], run["by_hand"], run["cut_off"]) for run in its[level]["runs"]] for level in ("smoke", "full")]
        self.run_of(record, "going")
        with mock.patch.object(running, "alive", lambda pid: pid in (4242, 99)):
            its, (smoke, full) = counted("going")
        self.assertEqual(smoke, [(at(5), "dev-1", None, 120, 0, True), (at(31), "lead", True, 30, 0, False), (at(35), "dev-1", False, 30, 0, False), (at(45), "dev-1", None, 60, 1, None)])
        self.assertEqual(full, [(at(10), "dev-1", None, None, 0, None), (at(20), "dev-1", True, 30, 0, False), (at(40), "dev-1", True, 60, 0, None)])
        self.assertEqual([(its[level]["times"], its[level]["by_hand"], its[level]["cut_off"]) for level in ("smoke", "full")], [(4, 1, 1), (3, 0, 0)])
        self.run_of(record.add(61, None, "run_done", outcome="quiescent"), "over")
        self.assertEqual(counted("over")[1][1][0], (at(10), "dev-1", None, None, 0, True))
        self.assertIn("the smoke test was cut off 1 time; the full test was cut off 1 time", self.d9r("timings", "over")[0])

    def test_the_smoke_test_is_held_against_the_limit_on_the_page(self):
        (self.root / "d9r.md").write_text(PAGE + "\nSmoke limit: 20 seconds\n", encoding="utf-8")
        record = story()
        for minute, took in ((12, 19), (13, 21), (14, 25)):
            record.shell("dev-1", minute, minute, "d9r check smoke", checked("Smoke", "passed in", took))
        record.call("dev-1", 15, 16, "Bash", {"command": "d9r check smoke"}, "Command running in background with ID: shell7")
        record.call("dev-1", 17, 17, "Read shell output", {"shellId": "shell7"}, checked("Smoke", "FAILED after", 2))
        smoke = self.count(record.add(36, None, "run_done", outcome="quiescent"))["suites"]["smoke"]
        self.assertEqual((smoke["limit_seconds"], smoke["middle_seconds"], smoke["over_limit"]), (20, 21, 2))
        self.assertEqual([run["passed"] for run in smoke["runs"]], [None, True, True, True, False])      # the first one's command says no result

    def test_what_the_checks_filed_and_a_test_of_several_changes(self):
        """After #7 and #8 are merged the lead has them tried together. What is filed then is of that test."""
        def record():
            it = story()
            it.shell("reviewer-1", 30, 30, "gh issue create --title 'Left over' --label follow-up --label P2 --parent 7", "https://github.com/acme/shop/issues/12")
            it.shell("reviewer-1", 30.5, 30.5, "gh issue view 7", "https://github.com/acme/shop/issues/7")
            it.turn("dev-1", 35, 37, it.say(35, "lead", "dev-1", "Yours: issue #8.")).call("dev-1", 35, 35, "mcp__factory__start", {"issue": 8}, "#8 in progress.")
            it.shell("dev-1", 35.5, 35.5, "gh pr create --head issue-8-sum", "https://github.com/acme/shop/pull/10")
            it.call("dev-1", 36, 36, "mcp__factory__merge", {"pull": 10}, "Merged pull request #10 into main. #8 (#8 The sum: merged and closed.)")
            both = it.say(38, "lead", "tester-1", "Please try #7 (pull request #9) and #8 (#10) TOGETHER on main. #11 is not in yet.")
            it.turn("tester-1", 38, 45, both)
            it.shell("tester-1", 44, 44, "gh issue create --title 'The sum is wrong after a merge' --label follow-up --label P1", "https://github.com/acme/shop/issues/13")
            return it.add(46, None, "run_done", outcome="quiescent")
        hub = GitHub(more=[issue(8, -50, "The sum", state="CLOSED", events=[{"__typename": "ClosedEvent", "createdAt": at(36)}]), issue(11, -50, "Later"),
                           issue(12, 30, "Left over", "follow-up", "P2", parent=7), issue(13, 44, "The sum is wrong after a merge", "follow-up", "P1"),
                           issue(14, 40, "From somebody", "follow-up", "P2"), issue(15, 40, "An idea of the owner's")])
        for name, hub in (("with", hub), ("without", GitHub(away=True))):
            with self.subTest(name), mock.patch.object(board, "gh", hub):
                doc = self.count(record(), name)
                self.assertEqual(doc["joint_tests"], [{"who": "tester-1", "asked_at": at(38), "ended_at": at(45), "issues": [7, 8], "working_seconds": 420}])
                self.assertEqual([(one["number"], one["priority"], one["by"], one["check"], one["issue"]) for one in doc["filed"]], [
                    (12, "P2", "reviewer-1", "review", 7), (13, "P1", "tester-1", "joint test", None), *([(14, "P2", None, None, None)] * (name == "with"))])
                self.assertEqual(doc["filed"][1]["title"], "The sum is wrong after a merge")
        self.assertEqual([entry["faults"] for entry in self.count(story(), "again")["issues"][0]["rounds"]], [None, 1, None, None, None, None])

    def test_an_old_record_says_what_it_does_not_hold(self):
        (self.root / "d9r.md").write_text(PAGE.replace("`python tests/smoke.py`", "TODO"), encoding="utf-8")
        record = story().add(36, None, "run_done", outcome="quiescent")
        record.events = [(minutes, agent, kind, {**data, "effort": None} if kind == "agent_start" else data) for minutes, agent, kind, data in record.events]
        doc = self.count(record)
        self.assertEqual(doc["suites"]["smoke"], {"command": None, "runs": None, "times": None, "by_hand": None, "cut_off": None, "seconds": None, "seconds_not_known_for": None,
                                                  "limit_seconds": None, "middle_seconds": None, "over_limit": None})
        self.assertTrue(all(agent["effort"] is None for agent in doc["agents"]))
        said = " ".join(one["what"] for one in doc["missing"])
        for what in ("the effort of", "the version of the team", "how often the smoke test ran"):
            self.assertIn(what, said)

    def test_what_an_agent_did_adds_up_to_the_time_it_worked(self):
        """Steps that were asked for at once are done one after the other: the image waits for the command, and has none of its time.
        One whose result was lost goes on to the end of the turn, and hides no other."""
        record = story().add(36, None, "run_done", outcome="quiescent")
        record.shell("dev-1", 4, 9, "python scripts/start_copy.py && python shots.py").call("dev-1", 4, 9, "Read", {"file_path": "shot.png"})
        record.call("dev-1", 5, 6, "mcp__swarm__send_message", {"to": "lead", "text": "hunter2"}).call("dev-1", 12, 13, "Edit", {"file_path": "src/cart.js"})
        record.call("dev-1", 14, 14.5, "Write", {"file_path": str(self.root / "tests" / "cart.test.js")}).shell("dev-1", 15, None, "sleep 9")
        record.call("dev-1", 16, 17, "Read", {"file_path": "src/cart.js"}).call("dev-1", 17, 18, "Grep", {"pattern": "x"})
        doc = self.count(record)
        dev = next(agent for agent in doc["agents"] if agent["name"] == "dev-1")
        building = dev["spans"][1]
        self.assertEqual(building["activity_seconds"], {"thinking": 330, "writing code": 60, "writing tests": 30, "running tests": 60, "trying the app": 300, "reading": 120, "other": 180})
        self.assertEqual([(step["at"], step["seconds"], step["activity"]) for step in building["steps"]][1:4],
                         [(at(4), 300, "trying the app"), (at(4), 0, "trying the app"), (at(5), 0, "GitHub and messages")])
        issue, = doc["issues"]
        for its in (*doc["agents"], *issue["rounds"]):
            self.assertEqual(sum(its["activity_seconds"].values()), its["working_seconds"])
        self.assertEqual([span["activity_seconds"] for span in dev["spans"] if span["state"] == "working"][1:],
                         [{"thinking": 240}, {"thinking": 120, "GitHub and messages": 60}])
        for its in (*dev["spans"], *issue["spans"]):
            self.assertTrue(its["state"] == "working" or "activity_seconds" not in its and "steps" not in its)
        self.assertEqual(doc["activity_seconds"], timings.added(agent["activity_seconds"] for agent in doc["agents"]))
        self.assertEqual((issue["rounds"][0]["working_seconds"], sum(issue["activity_seconds"].values())), (16 * 60, 42 * 60))      # three agents' time
        self.assertIn(f"What the agents did, {activities.HOW}: thinking", "\n".join(timings.lines(doc)))

    def test_a_step_that_was_cut_off_has_nothing_of_the_turns_after_it(self):
        for name, ended in (("stopped", {"outcome": "stopped", "stopped": True, "ended": "stopped"}), ("died", {"outcome": "stopped", "ended": "died"}), ("no-word", None)):
            with self.subTest(name):
                record = Record().turn("dev-1", 1).shell("dev-1", 2, None, "npm test").turn("lead", 1, 5)
                if ended:
                    record.add(5, None, "run_done", **ended)
                record.add(6, None, "run_resumed").turn("dev-1", 7, 10).shell("dev-1", 8, 9, "git push").add(11, None, "run_done", outcome="quiescent")
                dev = next(agent for agent in self.count(record, name)["agents"] if agent["name"] == "dev-1")
                self.assertEqual([span["activity_seconds"] for span in dev["spans"] if span["state"] == "working"],
                                 [{"thinking": 60, "running tests": 180}, {"thinking": 120, "GitHub and messages": 60}])

    def test_what_a_step_was_is_worked_out_from_its_tool_and_its_command(self):
        page = PAGE + "\n## Run it\n\n```\nnpm run desk\n```\n\n## Try a change\n\n`python tools/copy.py start <name>`\n"
        its = activities.Page(page, [command for some in timings.commands(page).values() for command in some], self.root)
        away = str(self.root.parent / "scratch")
        for what, typed in {
                "running tests": ("python tests/smoke.py 2>&1 | tail -3", "sleep 5; npm test", "npx vitest run cart", "python d9r.py check full", "cargo test -q"),
                "trying the app": ("npm run desk", "npx playwright screenshot x y.png", "curl -s http://localhost:3000/cart", "python tools/copy.py start one",
                                   "npm run dev", "node -e \"require('playwright').chromium.launch()\""),
                "writing code": ("echo 'x = 1' > src/cart.py", "python - <<'E'\nopen('src/cart.py', 'w').write(t)\nE", "sed -i s/a/b/ src/cart.js", "git apply fix.patch"),
                "writing tests": ("cat > tests/cart.test.js <<'E'\nx\nE", "Set-Content tests/test_cart.py $text"),
                "reading": ("grep -rn 'npm test' src | head -5", "git log --oneline -5", "cat tests/smoke.py 2>/dev/null"),
                "GitHub and messages": ("gh pr view 9 --json body | jq .body", "git push -q origin HEAD", "d9r board"),
                "other": ("sleep 30", "npm run build", "git commit -qm x", "sleep 20; cat out.log", f"cd {away.replace(chr(92), '/')} && echo x > notes.md")}.items():
            for line in typed:
                with self.subTest(line):
                    record = Record().turn("dev-1", 1, 3).shell("dev-1", 1, 2, line)
                    with contextlib.closing(sqlite3.connect(self.run_of(record, "typed") / "events.db")) as db:
                        call, = timings.read(running.RUNS / "typed", db, "ended")["calls"]
                    self.assertEqual(activities.of_call(call, its, {}), what)
                    (running.RUNS / "typed" / "events.db").unlink()
        for what, title, given in (("trying the app", "Read", {"file_path": "shots/cart.png"}), ("trying the app", "mcp__chrome-devtools__click", {}),
                                   ("other", "Write", {"file_path": f"{away}/pr.md"}), ("writing tests", "Editing tests/cart.test.js", {"path": "tests/cart.test.js"}),
                                   ("writing code", "apply_patch", "*** Begin Patch\n*** Update File: src/cart.js\n"), ("other", "none.exec", {}),
                                   ("GitHub and messages", "factory-merge", {"pull": 9}), ("reading", "Viewing src/cart.js", {"path": "src/cart.js"})):
            with self.subTest(title):
                self.assertEqual(activities.of_call({"title": title, "input": given, "kind": None, "shell": "", "ran": [], "output": ""}, its, {}), what)

    def test_waiting_for_what_goes_on_in_the_background_is_what_goes_on_there(self):
        record = Record().turn("dev-1", 1, 10)
        record.call("dev-1", 1, 2, "Run the tests", {"command": "npm test", "shellId": "t1"}, "<command with shellId: t1 is still running after 60 seconds>")
        record.call("dev-1", 3, 8, "Reading shell output", {"shellId": "t1", "delay": 300})
        doc = self.count(record.add(11, None, "run_done", outcome="quiescent"))
        self.assertEqual(doc["activity_seconds"], {"thinking": 180, "running tests": 360})

    def test_a_step_that_goes_on_in_a_run_at_work_has_its_time_so_far(self):
        self.alive = True
        with mock.patch.object(timings.time, "time", lambda: T + 22 * 60):
            doc = self.count(story().shell("tester-1", 21, 25, "npm run dev").until(22))
        span = next(agent for agent in doc["agents"] if agent["name"] == "tester-1")["spans"][-1]
        self.assertEqual((span["activity_seconds"], span["steps"][0]["seconds"]), ({"thinking": 60, "trying the app": 60}, 60))

    def test_of_a_step_only_its_activity_and_words_that_hold_nothing_are_kept(self):
        """And the skills that were read, without how long they were used."""
        record, kept = Record().turn("dev-1", 1, 30), ("Try the cart twice", "Don't stop at the first failure")
        left = ("Read C:\\Users\\ann\\notes", "Look in src/cart.js", "Run npm test", "Use hunter2hunter2", "The password is swordfish", "Log in as ann@example.com",
                "Set $TOKEN", "Call it with --force", "Fetch https://example.com", "x" * 130)
        for nr, words in enumerate(kept + left):
            record.call("dev-1", 2 + nr, 2.5 + nr, "Bash", {"command": "curl -H 'Key: zanzibar' https://example.com/private", "description": words})
        record.call("dev-1", 20, 20, "Skill", {"skill": "d9r:go"}).call("dev-1", 21, 21, "Read", {"file_path": "/home/ann/.agents/skills/shots/SKILL.md"})
        record.shell("dev-1", 22, 22, "cat ~/skills/shots/SKILL.md").shell("dev-1", 23, 23, "git add skills/board/SKILL.md")
        doc = self.count(record.add(31, None, "run_done", outcome="quiescent"))
        dev = next(agent for agent in doc["agents"] if agent["name"] == "dev-1")
        self.assertEqual([step["description"] for span in dev["spans"] for step in span.get("steps", []) if step["description"]], list(kept))
        self.assertEqual(dev["skills"], [{"name": "d9r:go", "at": at(20)}, {"name": "shots", "at": at(21)}])
        for private in ("zanzibar", "curl", "example.com", "ann", "hunter2", "swordfish", "cart.js"):
            self.assertNotIn(private, json.dumps(doc))

    def test_what_was_said_and_where_is_not_kept(self):
        folder = self.run_of(story().add(36, None, "run_done", outcome="quiescent"))
        self.d9r("timings")
        kept = (folder / "timings.json").read_text(encoding="utf-8")
        for private in ("hunter2", "somewhere", "Please review", str(self.root.parent), json.dumps(str(self.root))[1:-1]):
            self.assertNotIn(private, kept)

    def test_a_run_that_is_not_there(self):
        self.assertEqual(self.d9r("timings"), ("Refused: This project's team has not been at work on this machine: there is no run to count.\n", 2))
        out, code = self.d9r("timings", "nope", "--json")
        self.assertEqual((json.loads(out), code), ({"schema": 2, "command": "team timings", "result": "refused", "message": "This project has no run nope."}, 2))

    def test_whoever_sees_the_end_keeps_them_and_says_the_lines(self):
        ended, dead = story().add(36, None, "run_done", outcome="quiescent"), story().until(32)
        with mock.patch.object(running.time, "sleep"), mock.patch.object(running, "sweep", lambda name: "0"), \
                mock.patch.object(running, "cleared", lambda root: ""), mock.patch.object(running, "in_engine", lambda *parts: told.append(parts)):
            told = []
            for name, record, args in (("seen-dead", dead, ["watch"]), ("closed", dead, ["stop"]), ("looked-at", ended, ["status"])):
                with self.subTest(name):
                    folder = self.run_of(record, name)
                    out, _ = self.d9r(*args)
                    self.assertIn(f"{name} took 3", out)
                    self.assertTrue((folder / "timings.json").is_file())
                    os.utime(folder / "events.db", (T, T))      # so that the next one is the newest
            self.assertEqual(told, [("closed", "died")])
            folder = self.run_of(ended, "seen-finished")
            with mock.patch.object(running, "one", lambda *_: folder):
                out, _ = self.d9r("watch")
            self.assertRegex(out, r"(?s)TEAM FINISHED.*seen-finished took 36 min and finished")
            os.utime(folder / "timings.json", (T * 2, T * 2))
            self.assertNotIn("took", self.d9r("status")[0])      # said once: it has not moved since

    def test_a_run_that_was_asked_about_and_then_died_is_counted_again(self):
        self.alive = True
        folder = self.run_of(story().until(32))
        self.d9r("timings")
        kept, now = folder / "timings.json", (folder / "events.db").stat().st_mtime + 60
        self.assertEqual(json.loads(kept.read_text(encoding="utf-8"))["state"], "running")
        os.utime(kept, (now, now))      # newer than events.db: the engine writes beside it first
        self.alive = False
        self.assertIn("run-a1 took 31 min and its main process died", self.d9r("status")[0])
        self.assertEqual(json.loads(kept.read_text(encoding="utf-8"))["state"], "died")
        os.utime(kept, (now, now))
        self.assertFalse(running.uncounted(folder))
        beside = folder / "events.db-wal"
        beside.write_bytes(b"")
        os.utime(beside, (now + 5, now + 5))
        self.assertFalse(running.uncounted(folder))      # whoever only reads leaves an empty one
        beside.write_bytes(b"something")
        os.utime(beside, (now + 5, now + 5))
        self.assertTrue(running.uncounted(folder))

    def test_timings_that_cannot_be_made_do_not_hide_the_end(self):
        self.run_of(story().until(32))
        with mock.patch.object(running.time, "sleep"), mock.patch.object(timings, "whole", side_effect=KeyError("odd")):
            out, code = self.d9r("watch")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"(?s)TEAM STOPPED WITHOUT FINISHING.*could not be counted.*d9r team timings run-a1")


if __name__ == "__main__":
    unittest.main()
