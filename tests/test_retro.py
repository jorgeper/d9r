"""The retrospective of a run: what `d9r retro` gives to the one who makes it, and what it keeps.

No test calls GitHub, a model or a team: a run is the made-up record of test_timings.
"""
import contextlib
import io
import json
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import board           # noqa: E402
import retro           # noqa: E402
import running         # noqa: E402
import test_timings    # noqa: E402

T = test_timings.T


def one(**fields):
    return {"title": "Test after the review", "what": "1 test began during a review, of #7", "change": "The test waits", "saves": "9 minutes of testing",
            "loses": "It found nothing here", "sure": "medium", "why_sure": "One run only", "seen_in": ["run-a1"], "belongs": "deliverator",
            "issue": "A test begins before the review is done.", **fields}


class Retro(unittest.TestCase):
    setUp, run_of = test_timings.Timings.setUp, test_timings.Timings.run_of

    def d9r(self, *args):
        out, code = io.StringIO(), 0
        with contextlib.redirect_stdout(out):
            try:
                retro.main(list(args))
            except SystemExit as leaving:
                code = leaving.code
        return out.getvalue(), code

    def ended(self, name="run-a1", record=None, at=0):
        folder = self.run_of(record or test_timings.story().add(36, None, "run_done", outcome="quiescent"), name)
        os.utime(folder / "events.db", (T + at, T + at))
        return folder

    def write(self, folder, *recommendations, **fields):
        (folder / retro.DRAFT).write_text(json.dumps({"where_it_went": "Into building.", "since_last": "", "recommendations": list(recommendations), **fields}), encoding="utf-8")

    def made(self, *recommendations, name="run-a1"):
        folder = self.ended(name)
        self.d9r("numbers", name)
        self.write(folder, *recommendations)
        out, code = self.d9r("save")
        self.assertEqual(code, 0, out)
        return folder, out

    def test_a_suite_that_runs_again_and_again_and_a_test_during_the_review_are_in_the_numbers(self):
        record = test_timings.story().add(36, None, "run_done", outcome="quiescent")
        for minute in range(5, 10):
            record.shell("dev-1", minute, minute + 0.5, "python -m unittest discover tests && python tests/smoke.py")
        self.ended(record=record)
        out, code = self.d9r("numbers")
        self.assertEqual(code, 0, out)
        self.assertIn("Tests begun before the review was done: 1, 9 min of testing. 1 were of code that changed afterwards, 0 found something themselves. "
                      "#7: review failed, test passed.", out)
        self.assertRegex(out, r"The full test ran 5 times, 2 min in all, for 1 issues and 1 merges\. By dev 5\. Most for #7 5\.")
        self.assertIn(f"{retro.MINUTES} minutes", out)
        self.assertIn(f"{retro.TOKENS:,} tokens", out)

    def test_a_full_test_that_was_not_recognised_is_not_said_to_be_missing_from_the_run(self):
        self.ended()
        out, _ = self.d9r("numbers")
        self.assertIn("whether the full test was run for #7 (no command that was seen could be told to be it, which does not mean that it was not run)", out)
        self.assertIn("full test ran not known", out)
        its = {"times": 3, "runs": [], "seconds": None}
        doc = {"seconds": 60, "merged": [7, 8], "agents": [], "issues": [], "suites": {"full": {**its, "not_seen_for": [8]}, "smoke": its}}
        self.assertEqual([retro.key_numbers(doc)[f"{level} test ran"] for level in ("full", "smoke")], ["at least 3", 3])

    def test_what_the_agents_did_is_given_also_for_a_run_that_was_counted_before_there_were_activities(self):
        record = test_timings.story().add(36, None, "run_done", outcome="quiescent")
        record.call("dev-1", 4, 9, "Bash", {"command": "npm run dev", "description": "Open the cart"})
        folder = self.ended(record=record)
        self.d9r("numbers")
        doc = json.loads((folder / "timings.json").read_text(encoding="utf-8"))
        del doc["activity_seconds"]
        (folder / "timings.json").write_text(json.dumps(doc), encoding="utf-8")
        with mock.patch.object(board, "gh", test_timings.GitHub()):
            out, code = self.d9r("numbers")
        self.assertEqual(code, 0, out)
        self.assertIn("reviewer: thinking 7 min", out)
        self.assertIn("In the build rounds: thinking 13 min, trying the app 5 min, running tests 1 min.", out)
        self.assertIn('The longest steps: 5 min trying the app, dev-1 for #7 ("Open the cart")', out)
        self.assertIn("Most of its agents' time: thinking", out)

    def test_the_limit_that_is_said_before_it_starts_is_the_one_that_is_kept(self):
        page = (pathlib.Path(retro.__file__).resolve().parent.parent / "skills" / "retro" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"at most {retro.MINUTES} minutes and {retro.TOKENS:,} tokens", next(line for line in page.splitlines() if line.startswith("description:")))

    def test_a_run_that_was_cut_short_is_said_to_be(self):
        self.ended(record=test_timings.story().until(32))
        out, _ = self.d9r("numbers")
        self.assertIn("CUT SHORT: its main process died", out)
        self.assertIn("#7, 15 lines, NOT MERGED", out)

    def test_a_run_too_short_to_learn_from_ends_it(self):
        for name, record, why in (("short", test_timings.Record().add(5, None, "run_done", outcome="quiescent"), "it went on for 5 min"),
                                  ("idle", test_timings.Record().add(40, None, "run_done", outcome="quiescent"), "no issue got as far")):
            with self.subTest(name), mock.patch.object(board, "gh", test_timings.GitHub(away=True)):
                folder = self.ended(name, record)
                out, code = self.d9r("numbers", name)
                self.assertEqual(code, 0)
                self.assertIn(f"{name} is too short to learn from: {why}", out)
                self.assertIn("STOP HERE", out)
                self.assertFalse((folder / retro.BEGUN).exists())

    def test_which_runs_it_is_about(self):
        for at, name in enumerate(("first", "second", "third")):
            self.ended(name, at=at)

        def about(*args):
            out, code = self.d9r("numbers", *args)
            return [line[3:] for line in out.splitlines() if line.startswith("## ") and " " not in line[3:]] if code == 0 else out
        self.assertEqual(about(), ["third"])
        self.assertEqual(about("first"), ["first"])
        self.assertEqual(about("third", "first"), ["first", "third"])
        self.assertEqual(about("--last", "2"), ["second", "third"])
        self.assertIn("Refused: This project has no run nope. It has: third, second, first.", about("nope"))
        with mock.patch.object(running, "state", lambda folder: "running" if folder.name == "third" else "ended"):
            self.assertEqual(about(), ["second"])
            self.assertIn("still at work", about("third"))

    def test_what_is_given_out_has_a_limit_and_keeps_the_comparison(self):
        with mock.patch.object(retro, "numbers_of", lambda doc: [f"## {doc['run']}", *["x" * 200] * 1000]):
            for at, name in enumerate("abcde"):
                self.ended(name, at=at)
            out, _ = self.d9r("numbers", "--last", "5")
        self.assertLess(len(out), retro.CHARACTERS + 1000)
        self.assertEqual(out.count("lines more, left out"), 5)
        self.assertIn("## The runs side by side", out)

    def test_it_is_kept_beside_the_timings_of_the_last_run_and_the_next_has_a_number_of_its_own(self):
        self.ended("first", at=0)
        last = self.ended("second", at=9)
        self.d9r("numbers", "second", "first")
        self.write(last, one(seen_in=["first", "second"]))
        out, code = self.d9r("save")
        self.assertEqual(code, 0, out)
        self.assertIn("Nothing was changed or filed", out)
        self.assertEqual(json.loads((last / "retro-1.json").read_text(encoding="utf-8"))["runs"], ["first", "second"])
        self.assertFalse((last / retro.DRAFT).exists())
        self.d9r("numbers", "second")
        self.write(last)
        out, code = self.d9r("save")
        self.assertEqual((code, (last / "retro-2.json").is_file()), (0, True))
        self.assertIn("Nothing to recommend", out)

    def test_what_is_not_as_it_must_be_is_not_kept(self):
        folder = self.ended()
        self.d9r("numbers")
        for name, recommendations, said in (
                ("five", [one()] * 5, "there are 5 recommendations, and 4 is the most"),
                ("a field missing", [{key: value for key, value in one().items() if key != "loses"}], '1: "loses" is a text'),
                ("no number in it", [one(what="The tests ran often")], '1: "what" has no number in it'),
                ("a run it is not about", [one(seen_in=["run-b2"])], '1: "seen_in"'),
                ("an issue of this project", [one(issue="As seen in #7.")], "name what is this project's: #7"),
                ("this project's name", [one(belongs="engine", title="Slow in acme/shop")], "acme/shop"),
                ("a folder", [one(issue="See /home/somebody/app")], "/home/somebody/app")):
            with self.subTest(name):
                self.write(folder, *recommendations)
                out, code = self.d9r("save")
                self.assertEqual(code, 2)
                self.assertIn(said, out)
                self.assertFalse(list(folder.glob("retro-[0-9].json")))
        self.write(folder, one(belongs="project", issue="As seen in #7."))      # it stays in this repo
        self.assertEqual(self.d9r("save")[1], 0)

    def test_the_owners_word_is_kept_and_the_next_one_hears_it(self):
        folder, _ = self.made(one(), one(title="No tester"))
        out, _ = self.d9r("decide", "2", "no", "the tests are worth it")
        self.assertIn('Kept: no to "No tester"', out)
        out, _ = self.d9r("decide", "1", "yes", "do it")
        self.assertIn("It is not filed yet", out)
        self.assertIn("A test begins before the review is done.", out)
        self.d9r("decide", "1", "yes", "do it", "--filed", "https://github.com/acme/tools/issues/3")
        with mock.patch.object(board, "gh", lambda *args, **_: json.dumps({"state": "CLOSED", "closedAt": "2027-01-02T10:00:00Z"})):
            out, _ = self.d9r("numbers")
        self.assertRegex(out, r'"No tester" \(.*\): the owner said no on .*: "the tests are worth it"')
        self.assertRegex(out, r'"Test after the review" \(.*\): the owner said yes on .*: "do it"\. Filed as https://github.com/acme/tools/issues/3, closed 2027-01-02')
        self.assertIn("You said no: the tests are worth it", self.d9r()[0])
        self.assertEqual(self.d9r("decide", "3", "yes", "do it")[1], 2)


if __name__ == "__main__":
    unittest.main()
