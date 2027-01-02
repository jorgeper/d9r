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
        self.steps, self.told, self.merged = [], [], []
        for name, stand_in in {"rules": board, "gh": self.gh, "step": self.step, "tidy": lambda *_: "",
                               "send": lambda to, text: self.told.append((to, text))}.items():
            patch = mock.patch.object(factory, name, stand_in, create=True)
            patch.start()
            self.addCleanup(patch.stop)
        self.change("dev-1", "review-passed")

    def change(self, *labels, body="Refs #7"):
        self.issue = {"P1", "in-progress"}
        self.pull = {"number": 12, "title": "A change", "state": "OPEN", "baseRefName": "main", "headRefName": "issue-7-a-change",
                     "mergeable": "MERGEABLE", "body": body, "labels": [{"name": name} for name in labels]}

    def gh(self, *parts, read=True):
        if parts[:2] == ("pr", "merge"):
            self.merged.append(int(parts[2]))
        return self.pull if parts[0] == "pr" else {"labels": [{"name": name} for name in self.issue]}

    def step(self, *parts, text=None):
        self.steps.append(parts[0])
        if parts[0] == "ready":
            self.issue = self.issue - {"in-progress"} | {"ready"}
        return "done", False

    def merge(self, caller="dev-1"):
        return self.factory.merge(caller, 12, "what changed")

    def test_a_reviewed_change_is_merged_and_nothing_asks_for_a_tester(self):
        self.assertFalse(self.merge()[1])
        self.assertEqual((self.merged, self.steps), ([12], ["ready", "merged"]))
        self.assertEqual({tool["name"] for tool in self.factory.TOOLS} & {"tester", "grades"}, set())
        self.assertFalse([name for name in self.factory.OWN if "test" in name])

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
