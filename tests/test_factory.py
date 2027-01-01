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


if __name__ == "__main__":
    unittest.main()
