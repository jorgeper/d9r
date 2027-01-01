"""What the team `software-factory` prepares on GitHub when a shift starts, and its gate in front of main. No test calls
GitHub or starts a shift.

    python -m unittest discover tests
"""
import importlib.util
import io
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEAM = ROOT / "teams" / "software-factory"
sys.path.insert(0, str(ROOT / "scripts"))

import board    # noqa: E402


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
        labels, _ = self.prepared({"test-passed": ("Every line of Done when holds", "00ff00")})
        self.assertEqual(labels["test-passed"], [self.factory.OWN["test-passed"], "00ff00"])

    def test_a_label_that_is_missing_is_created(self):
        labels, _ = self.prepared({"test-passed": ("Every line of Done when holds", "00ff00")})
        self.assertEqual(labels["test-failed"], [self.factory.OWN["test-failed"], "D4C5F9"])
        self.assertEqual(labels["dev-1"], ["Whose it is", "D4C5F9"])

    def test_a_label_that_is_not_the_teams_own_is_left_alone(self):
        there = {name: ("as it was", "123456") for name in [*board.LABELS, "bug", "lead"]}
        labels, wrote = self.prepared(there)
        self.assertEqual({name: tuple(labels[name]) for name in there}, there)
        self.assertEqual(wrote, {*self.factory.OWN, "dev-1"})


class Gate(unittest.TestCase):
    def test_a_change_that_went_back_to_review_or_test_is_not_merged_on_its_old_result(self):
        for again in ("needs-review", "needs-test"):
            pull = {"title": "A change", "state": "OPEN", "baseRefName": "main", "headRefName": "issue-7-a-change",
                    "mergeable": "MERGEABLE", "body": "Refs #7",
                    "labels": [{"name": name} for name in ("dev-1", "review-passed", "test-passed", again)]}
            with self.subTest(again), tempfile.TemporaryDirectory() as home:
                factory = load(pathlib.Path(home))
                with mock.patch.object(factory, "gh", return_value=pull) as gh:
                    said, refused = factory.merge("dev-1", 12, "what changed")
                self.assertEqual((said, refused), (f"Pull request #12 is not merged: it has the label `{again}`.", True))
                gh.assert_called_once()


class WhoGetsATester(unittest.TestCase):
    """One pull request, #12 for issue #7, before the tools `tester` and `merge`. What they write is kept, not sent."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.factory = factory = load(pathlib.Path(home.name))
        self.steps, self.told, self.merged = [], [], []
        for name, stand_in in {"rules": board, "gh": self.gh, "step": self.step, "tidy": lambda *_: "",
                               "send": lambda to, text: self.told.append((to, text))}.items():
            patch = mock.patch.object(factory, name, stand_in, create=True)
            patch.start()
            self.addCleanup(patch.stop)
        self.small, self.big = factory.BIG - 1, factory.BIG

    def change(self, lines, *issue, pull=("dev-1", "review-passed")):
        self.issue = {"P1", "in-progress", *issue}
        self.pull = {"number": 12, "title": "A change", "state": "OPEN", "baseRefName": "main", "headRefName": "issue-7-a-change",
                     "mergeable": "MERGEABLE", "body": "Refs #7", "additions": lines - 1, "deletions": 1,
                     "labels": [{"name": name} for name in pull]}

    def gh(self, *parts, read=True):
        if parts[:2] == ("pr", "merge"):
            self.merged.append(int(parts[2]))
        return self.pull if parts[0] == "pr" else {"labels": [{"name": name} for name in self.issue]}

    def step(self, *parts, text=None):
        self.steps.append(parts[0])
        if parts[0] == "tester":
            self.issue = self.issue - {"no-tester"} | {"tester"}
        if parts[0] == "ready":
            self.issue = self.issue - {"in-progress"} | {"ready"}
        return "done", False

    def test_the_number_for_big_is_read_from_the_handbook_which_says_it_once(self):
        page = (TEAM / "HANDBOOK.md").read_text(encoding="utf-8")
        self.assertGreater(self.factory.BIG, 0)
        self.assertEqual(page.count(str(self.factory.BIG)), 1)

    def test_a_small_change_without_a_tester_is_merged_after_its_review(self):
        for issue in (["no-tester"], ["no-tester", "owner-chose"]):
            with self.subTest(issue):
                self.steps.clear(), self.merged.clear()
                self.change(self.small, *issue)
                self.assertIn("gets no tester", self.factory.tester("dev-1", 12, "")[0])
                self.assertFalse(self.factory.merge("dev-1", 12, "what changed")[1])
                self.assertEqual((self.merged, self.steps), ([12], ["ready", "merged"]))

    def test_one_that_gets_a_tester_is_not_merged_before_its_test(self):
        for issue in (["tester"], ["tester", "owner-chose"], []):
            with self.subTest(issue):
                self.change(self.small, *issue)
                said, refused = self.factory.merge("dev-1", 12, "what changed")
                self.assertTrue(refused)
                self.assertIn("has no label `test-passed`", said)
        self.assertEqual((self.merged, self.steps), ([], []))
        self.change(self.big, "tester", pull=("dev-1", "review-passed", "test-passed"))
        self.assertFalse(self.factory.merge("dev-1", 12, "what changed")[1])

    def test_a_change_that_outgrew_a_suggestion_gets_a_tester_and_it_is_said_once(self):
        for lines, risk, why in ((self.big, "", f"{self.big} lines"), (self.small, "it changes how people sign in", "sign in")):
            with self.subTest(why):
                self.steps.clear(), self.told.clear()
                self.change(lines, "no-tester")
                for _ in range(2):
                    self.assertIn("gets a tester", self.factory.tester("reviewer-1", 12, risk)[0])
                self.assertTrue(self.factory.merge("dev-1", 12, "what changed")[1])
                self.assertEqual((self.steps, [to for to, _ in self.told], self.merged), (["tester"], ["lead"], []))
                self.assertIn(why, self.told[0][1])

    def test_a_developer_that_did_not_ask_is_stopped_at_the_merge(self):
        self.change(self.big, "no-tester")
        self.assertTrue(self.factory.merge("dev-1", 12, "what changed")[1])
        self.assertEqual((self.steps, self.merged), (["tester"], []))

    def test_the_owners_no_stands_and_the_size_and_the_risk_are_reported_once_each(self):
        self.change(self.big, "no-tester", "owner-chose")
        self.assertIn("gets no tester", self.factory.tester("dev-1", 12, "")[0])
        self.assertIn("gets no tester", self.factory.tester("reviewer-1", 12, "it can lose data")[0])
        self.pull["additions"] += 5
        self.assertFalse(self.factory.merge("dev-1", 12, "what changed")[1])
        self.assertEqual((self.steps, self.merged), (["note", "note", "ready", "merged"], [12]))
        self.assertIn("lose data", self.told[1][1])


if __name__ == "__main__":
    unittest.main()
