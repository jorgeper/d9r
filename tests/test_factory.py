"""What the team `software-factory` prepares on GitHub when a shift starts, and its gate in front of main. No test calls
GitHub or starts a shift.

    python -m unittest discover tests
"""
import importlib.util
import io
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEAM = ROOT / "teams" / "software-factory"
sys.path.insert(0, str(ROOT / "scripts"))

import board    # noqa: E402
import check    # noqa: E402

PAGE = """## Check it

| What | Command |
|---|---|
| **Smoke test** | `python unit.py` |
| **Integration tests** | `python whole.py` |
| **Full test** | `python all.py` |
"""
CODE = "abcdef012345"


def load(folder):
    """factory.py reads its arguments, starts its threads and serves when it is loaded: here it finds no Deliverator,
    no project and nothing to serve, and its threads are not started."""
    spec = importlib.util.spec_from_file_location("factory", TEAM / "factory.py")
    factory = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, "argv", ["factory.py", "--dir", str(folder), "--agents", "lead,dev-1", "--repo", "acme/shop"]), \
            mock.patch.object(sys, "path", [str(TEAM), *sys.path]), mock.patch.object(sys, "stdin", io.StringIO()), \
            mock.patch.object(sys, "dont_write_bytecode", True), mock.patch("threading.Thread"), \
            mock.patch("pathlib.Path.home", return_value=folder):
        spec.loader.exec_module(factory)
    return factory


class Labels(unittest.TestCase):
    def prepared(self, there):
        """The labels of a repo after `prepare`, each [description, colour], and the names of those it wrote."""
        labels, wrote = {name: list(label) for name, label in there.items()}, set()

        def run(*cmd, cwd=None):
            if cmd[:2] != ("gh", "label"):
                return (0, "[]", "") if cmd[0] == "gh" else (1, "", "no git here")
            self.assertEqual(cmd[-2:], ("-R", "acme/shop"))
            verb, name, given = cmd[2], cmd[3], dict(zip(cmd[4:-2:2], cmd[5:-2:2]))
            self.assertLessEqual(given.keys(), {"--description", "--color"})
            if verb == "create" and name in labels:
                return 1, "", f'label with name "{name}" already exists; use `--force` to update its color and description'
            self.assertIn(verb, ("create", "edit"))
            wrote.add(name)
            was = labels.get(name, ["", "ededed"])
            labels[name] = [given.get("--description", was[0]), given.get("--color", was[1])]
            return 0, "", ""

        with tempfile.TemporaryDirectory() as home:
            self.factory = load(pathlib.Path(home))
            with mock.patch.multiple(self.factory, run=run, PROJECT=pathlib.Path(home)):
                self.factory.prepare()
        return labels, wrote

    def test_a_label_that_exists_gets_todays_description_and_keeps_its_colour(self):
        labels, _ = self.prepared({"review-passed": ("Every line of Done when holds", "00ff00")})
        self.assertEqual(labels["review-passed"], [self.factory.OWN["review-passed"], "00ff00"])

    def test_a_label_that_is_missing_is_created(self):
        labels, _ = self.prepared({"review-passed": ("Every line of Done when holds", "00ff00")})
        self.assertEqual(labels["review-failed"], [self.factory.OWN["review-failed"], "D4C5F9"])
        self.assertEqual(labels["dev-1"], ["Whose it is", "D4C5F9"])

    def test_a_label_that_is_not_the_teams_own_is_left_alone(self):
        there = {name: ("as it was", "123456") for name in [*board.LABELS, "bug", "lead"]}
        labels, wrote = self.prepared(there)
        self.assertEqual({name: tuple(labels[name]) for name in there}, there)
        self.assertEqual(wrote, {*self.factory.OWN, "dev-1"})


class Gate(unittest.TestCase):
    """One pull request, #12 for issue #7, before the tool `merge`. What it writes is kept, not sent."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.factory = factory = load(pathlib.Path(home.name))
        self.steps, self.told, self.merged, self.wrote, self.others = [], [], [], [], []
        self.page, self.main_moved, self.records = PAGE, False, pathlib.Path(home.name) / "records"
        for where, name, stand_in in ((factory, "rules", board), (factory, "checks", check), (factory, "gh", self.gh), (factory, "step", self.step),
                                      (factory, "run", self.git), (factory, "tidy", lambda *_: ""), (factory, "PROJECT", pathlib.Path(home.name)),
                                      (factory, "send", lambda to, text: self.told.append((to, text))), (check, "records_of", lambda root: self.records)):
            patch = mock.patch.object(where, name, stand_in, create=True)
            patch.start()
            self.addCleanup(patch.stop)
        self.change("dev-1", "review-passed")
        self.tested(True)

    def tested(self, *ends, level="full", code=CODE):
        """What `d9r check` kept of this code, and nothing else: for each run whether it passed."""
        for path in self.records.glob("*.jsonl"):
            path.unlink()
        for at, passed in enumerate(ends, int(time.time())):
            record = self.records / f"{at * 1000}-1.jsonl"
            check.noted(record, level=level, agent="dev-1", code=code, pid=1, started_at=at)
            check.noted(record, ended_at=at + 1, passed=passed, seconds=1.0, failed_tests=None if passed else ["test_cart.test_total"])

    def git(self, *cmd, cwd=None):
        return {("merge-base", "--is-ancestor"): (int(self.main_moved), "", ""), ("rev-parse", "feed12^{tree}"): (0, CODE + "6789" * 7, ""),
                ("show", "feed12:d9r.md"): (0, self.page, ""), ("fetch", "-q"): (0, "", "")}[cmd[1:3]]

    def change(self, *labels, body="Refs #7"):
        self.issue = {"P1", "in-progress"}
        self.pull = {"number": 12, "title": "A change", "state": "OPEN", "baseRefName": "main", "headRefName": "issue-7-a-change", "headRefOid": "feed12",
                     "mergeable": "MERGEABLE", "body": body, "labels": [{"name": name} for name in labels]}

    def gh(self, *parts, read=True):
        if parts[:2] == ("pr", "merge"):
            self.merged.append(int(parts[2]))
        elif parts[:2] == ("issue", "list"):
            return self.others
        elif parts[:2] in (("issue", "create"), ("issue", "comment")):
            self.wrote.append((parts[1], parts[-1]))
        return self.pull if parts[0] == "pr" else {"labels": [{"name": name} for name in self.issue]}

    def step(self, *parts, text=None):
        self.steps.append(parts[0])
        if parts[0] == "ready":
            self.issue = self.issue - {"in-progress", "accepted"} | {"ready"}
        if parts[0] == "merged":
            self.issue = self.issue - {"ready"}
        if parts[0] == "requeue":
            self.assertIn("what changed", text)
        return "done", False

    def merge(self, caller="dev-1", **how):
        return self.factory.merge(caller, 12, "what changed", **how)

    def refused(self, *said):
        out, failed = self.merge()
        self.assertTrue(failed, out)
        for part in said:
            self.assertIn(part, out)
        self.assertEqual((self.merged, self.steps), ([], []))

    def test_a_reviewed_change_is_merged_and_nothing_asks_for_a_tester(self):
        self.assertFalse(self.merge()[1])
        self.assertEqual((self.merged, self.steps), ([12], ["ready", "merged"]))
        self.assertEqual({tool["name"] for tool in self.factory.TOOLS} & {"tester", "grades"}, set())
        self.assertFalse([name for name in self.factory.OWN if "test" in name])
        self.assertEqual(self.wrote, [])

    def test_a_change_is_merged_only_when_all_tests_passed_on_exactly_its_code(self):
        for what, ends, how in (("nothing ran", [], {}), ("other code", [True], {"code": "0" * 12}), ("the smoke test only", [True], {"level": "smoke"})):
            with self.subTest(what):
                self.tested(*ends, **how)
                self.refused("full test", "exactly this code")
        self.tested(True, False)
        self.refused("full test failed", "once more")

    def test_a_change_takes_in_a_main_that_moved_on_before_it_is_merged(self):
        self.main_moved = True
        self.refused("moved on", "origin/main")

    def test_where_a_page_has_no_full_test_the_smoke_test_counts_and_no_page_is_asked_for_integration_tests(self):
        self.page = PAGE.replace("`python all.py`", "none yet")
        self.tested(True, level="smoke")
        self.assertFalse(self.merge()[1])
        self.assertEqual(self.merged, [12])

    def test_nothing_is_merged_where_the_page_names_no_command_for_the_tests(self):
        self.page = "## Check it\n"
        self.refused("d9r.md", "names no command")

    def test_a_test_that_failed_once_and_then_passed_stops_no_merge_and_is_noted_in_one_issue(self):
        self.tested(False, True)
        self.assertFalse(self.merge()[1])
        self.others = [{"number": 31, "title": self.factory.UNSTEADY}]
        self.change("dev-1", "review-passed")
        self.assertFalse(self.merge()[1])
        self.assertEqual([how for how, _ in self.wrote], ["create", "comment"])
        for _, text in self.wrote + self.told:
            self.assertIn("test_cart.test_total", text)

    def test_what_broke_is_fixed_once_in_the_same_run_and_then_taken_out_and_queued_again(self):
        self.assertIn("nothing to take out", self.merge(takes_out=True)[0])
        self.merge()
        for what, how, merges, steps in (("its fix", {}, True, []), ("a second fix", {}, False, []),
                                         ("taken out", {"takes_out": True}, True, ["requeue"]), ("built again", {}, True, ["ready", "merged"])):
            with self.subTest(what):
                self.merged.clear()
                self.steps.clear()
                if what == "built again":
                    self.issue = {"P1", "in-progress"}
                out, failed = self.merge(**how)
                self.assertEqual((failed, self.merged, self.steps), (not merges, [12] * merges, steps), out)
                if not merges:
                    self.assertIn("one round of fixing", out)

    def test_the_fix_of_an_issue_that_waits_for_the_owner_waits_as_well_and_taking_it_out_does_not(self):
        for gate in ("P0", "ask-before-merge"):
            with self.subTest(gate):
                self.factory.keep({"merged": [], "told": []})
                self.merged.clear()
                self.issue = {gate, "in-progress"}
                for what in ("its change", "its fix"):
                    self.steps.clear()
                    out, failed = self.merge()
                    self.assertEqual((failed, self.steps, "waits for the owner's yes" in out), (False, ["ready"], True), what)
                    before = len(self.merged)
                    self.merge()
                    self.assertEqual((len(self.merged), self.steps), (before, ["ready"]), what)      # asked once, and still waiting
                    self.issue.add("accepted")
                    self.assertFalse(self.merge()[1])
                    self.assertEqual((len(self.merged), self.steps), (before + 1, ["ready", "merged"]), what)
                self.steps.clear()
                self.assertFalse(self.merge(takes_out=True)[1])
                self.assertEqual((len(self.merged), self.steps), (3, ["requeue"]))

    def test_a_change_is_taken_out_also_while_its_fix_still_waits_for_the_owner(self):
        self.issue = {"P0", "ready", "accepted"}
        self.merge()
        self.merge()
        self.assertEqual((self.merged, self.steps), ([12], ["merged", "ready"]))
        self.assertFalse(self.merge(takes_out=True)[1])
        self.assertEqual((self.merged, self.steps), ([12, 12], ["merged", "ready", "requeue"]))

    def test_a_change_that_went_back_to_review_is_not_merged_on_its_old_result(self):
        self.change("dev-1", "review-passed", "needs-review")
        self.assertEqual(self.merge(), ("Pull request #12 is not merged: it has the label `needs-review`.", True))
        self.assertEqual((self.merged, self.steps), ([], []))

    def test_the_testers_own_tests_are_merged_once_reviewed_and_belong_to_no_issue(self):
        self.change("tester-1", "needs-review", body="A test of a whole order.")
        self.assertTrue(self.merge("tester-1")[1])
        self.change("tester-1", "review-passed", body="A test of a whole order.")
        self.assertFalse(self.merge("tester-1")[1])
        self.assertEqual((self.merged, self.steps, [to for to, _ in self.told]), ([12], [], ["lead"]))
        self.change("dev-1", "review-passed", body="No issue.")
        self.assertIn("names no issue", self.merge()[0])


if __name__ == "__main__":
    unittest.main()
