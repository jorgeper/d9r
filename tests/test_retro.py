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
import check           # noqa: E402
import page            # noqa: E402
import retro           # noqa: E402
import returns         # noqa: E402
import running         # noqa: E402
import score           # noqa: E402
import test_timings    # noqa: E402

T = test_timings.T


def one(**fields):
    return {"about": "run", "title": "Test after the review", "what": "1 test began during a review, of #7", "change": "The test waits", "saves": "9 minutes of testing",
            "loses": "It found nothing here", "sure": "medium", "why_sure": "One run only", "seen_in": ["run-a1"], "belongs": "deliverator",
            "issue": "A test begins before the review is done.", "where": "handbook", "saves_seconds": {"from": 300, "to": 540},
            "short": {"change": "Test after the review", "saves": "5-9 min", "loses": "nothing"}, **fields}


def held_back(**fields):
    """What held the run back, with these fields for the owner's orders."""
    its = [{"where": where, "answer": "no", "why": "nothing in the numbers points to it"} for where in page.WHERE]
    return [{**its[0], **fields}, *its[1:]]


def verdicts(**said):
    """Of every kind of check, as it must be of the story: only the review and the test ran."""
    every = {**dict.fromkeys(("review", "test"), "worth it"), **dict.fromkeys(("joint test", "smoke test", "full test"), "too little to tell")}
    return {check: {"verdict": said.get(check.replace(" ", "_"), verdict), "why": "As the numbers say"} for check, verdict in every.items()}


def fields(its, path=""):
    """Every field of a document, and what it holds: {path: kind}. Each part of the score has numbers of its own."""
    if isinstance(its, dict):
        return {path: "object", **{key: kind for name, value in its.items() for key, kind in fields(value, f"{path}.{name}").items()}}
    if isinstance(its, list):
        assert len({tuple(sorted(one)) for one in its if isinstance(one, dict) and "part" not in one}) < 2, f"{path}: one of them has other fields than the rest"
        return {path: "list", **{key: kind for one in its for key, kind in fields(one, f"{path}[{one['part'] if isinstance(one, dict) and 'part' in one else ''}]").items()}}
    return {path: None if its is None else "number" if type(its) in (int, float) else type(its).__name__}


def checks(*ran, merged=True):
    """The story with these runs of `d9r check`, one after the other: (level, how, seconds, code, test that failed ...)."""
    record = test_timings.story()
    for minute, (level, *its) in enumerate(ran, 11):
        record.shell("dev-1", minute, minute + 0.5, f"d9r check {level.lower()}", test_timings.checked(level, *its))
    return record.add(36, None, "run_done", outcome="quiescent")


SMOKE, FULL = ("Smoke", "passed in", 4, "1a" * 6), ("Full", "passed in", 60, "1a" * 6)
SLOW, MISSED = ("Smoke", "passed in", 41, "1a" * 6), ("Full", "FAILED after", 60, "1a" * 6, "Cart.test_total")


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
        (folder / retro.DRAFT).write_text(json.dumps({"where_it_went": "Into building.", "since_last": "", "recommendations": list(recommendations),
                                                       "verdicts": verdicts(), "held_back": held_back(), **fields}), encoding="utf-8")

    def made(self, *recommendations, name="run-a1"):
        folder = self.ended(name)
        self.d9r("numbers", name)
        self.write(folder, *recommendations)
        out, code = self.d9r("save")
        self.assertEqual(code, 0, out)
        return folder, out

    def test_the_score_is_worked_out_before_it_is_written_and_the_page_is_what_is_shown(self):
        folder = self.ended()
        out, _ = self.d9r("numbers")
        self.assertIn("## The score, which is worked out already and not yours to change", out)
        self.assertIn("- delivered: 10. 1 of 1 issue merged", out)
        self.write(folder, one(title="Last", saves_seconds=None), one(title="First", saves_seconds={"from": 1, "to": 2000}), one(title="Second"),
                   scorecard={"overall": {"score": 10}}, held_back=held_back(answer="yes", why="in a row: #7 waited", issues=[7]))
        out, code = self.d9r("save")
        self.assertEqual((code, out.splitlines()[0][:10]), (0, "# run-a1: "), out)
        self.assertEqual([self.d9r()[0], self.d9r("show", "run-a1")[0]], [out, out])
        kept = json.loads((folder / "retro-1.json").read_text(encoding="utf-8"))
        self.assertEqual(out.splitlines()[-1], page.making(kept))
        self.assertEqual([its["title"] for its in kept["recommendations"]], ["First", "Second", "Last"])
        self.assertEqual(kept["scorecard"]["parts"][0]["score"], 10)
        self.assertIsNone(kept["scorecard"]["paid"]["tokens"])      # this run's were never counted
        self.assertEqual(kept["scorecard"]["held_back"][0], {"where": "orders", "answer": "yes", "why": "in a row: #7 waited", "issues": [7]})
        shown = json.loads(self.d9r("show", "--json")[0])
        self.assertEqual((shown["command"], shown["schema"], shown["scorecard"], shown["recommendations"]), ("retro show", 2, kept["scorecard"], kept["recommendations"]))

    def test_what_is_kept_has_the_fields_of_the_samples_that_another_program_is_built_against(self):
        folder = self.ended(record=checks(SMOKE, MISSED))
        self.d9r("numbers")
        self.write(folder, one(about="smoke missed"), verdicts=verdicts(smoke_test="worth it", full_test="worth it"))
        self.assertEqual(self.d9r("save")[1], 0)
        kept = json.loads((folder / "retro-1.json").read_text(encoding="utf-8"))
        for name in ("scored", "no-score"):
            sample = json.loads((pathlib.Path(__file__).resolve().parent / "samples" / f"retro-{name}.json").read_text(encoding="utf-8"))
            self.assertEqual([list(its) for its in (kept, kept["scorecard"])], [list(its) for its in (sample, sample["scorecard"])])
            mine, its = fields(kept), fields(sample)
            for one_side, other in ((mine, its), (its, mine)):
                for path, kind in one_side.items():      # below a list that is empty, or what is not known, nothing can be compared
                    above = [path[:at] for at in range(len(path)) if path[at] in ".["]
                    if all(other.get(up) and (other[up] != "list" or any(key.startswith(f"{up}[") for key in other)) for up in above):
                        self.assertIn(path, other, name)
                        self.assertIn(None if None in (kind, other[path]) else kind, (None, other[path]), path)

    def test_one_that_was_kept_before_there_was_a_score_says_so(self):
        folder, _ = self.made(one())
        doc = json.loads((folder / "retro-1.json").read_text(encoding="utf-8"))
        del doc["scorecard"]
        (folder / "retro-1.json").write_text(json.dumps(doc), encoding="utf-8")
        self.assertIn("# run-a1: no score", self.d9r()[0])
        self.assertIsNone(json.loads(self.d9r("show", "--json")[0])["scorecard"])

    def test_what_the_run_went_by_is_given_in_pieces_that_both_programs_show_whole(self):
        self.ended()
        (self.root / "team" / "crew").mkdir(parents=True, exist_ok=True)
        out, _ = self.d9r("numbers")
        pieces = [self.d9r("pages", str(at)) for at in range(1, out.count("d9r retro pages ") + 1)]
        self.assertGreater(len(pieces), 1)
        self.assertEqual({code for _, code in pieces}, {0})
        self.assertLess(max(len(text.encode("utf-8")) for text, _ in pieces), 20_000)
        text = "".join(text for text, _ in pieces)
        for wanted in ("# THE FILE d9r.md", "# THE FILE team/", "HANDBOOK.md", "# THE PROTOCOL", "## Primitives on an issue"):
            self.assertIn(wanted, text)
        self.assertEqual(self.d9r("pages", "99")[1], 2)
        self.assertNotIn("d9r retro pages", self.d9r("numbers", "--only", "smoke")[0])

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
        with mock.patch.object(retro, "numbers_of", lambda doc, looks_at: [f"## {doc['run']}", *["x" * 200] * 1000]):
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
        self.assertIn("nothing in these numbers is worth a change", out)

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
        for name, fields, said in (
                ("no place", {"recommendations": [one(where="lead")]}, '1: "where" is one of orders, handbook'),
                ("too long for its cell", {"recommendations": [one(short={"change": "x" * 41, "saves": "a", "loses": "b"})]}, '1: "short" is'),
                ("a guess turned round", {"recommendations": [one(saves_seconds={"from": 9, "to": 3})]}, '1: "saves_seconds" is'),
                ("four of the five", {"held_back": held_back()[1:]}, '"held_back" has these five, in this order: orders, handbook, d9r.md, team, protocol'),
                ("another answer", {"held_back": held_back(answer="perhaps")}, '"held_back", orders'),
                ("an issue of another run", {"held_back": held_back(issues=[99])}, '"held_back", orders')):
            with self.subTest(name):
                self.write(folder, **fields)
                self.assertIn(said, self.d9r("save")[0])
        self.write(folder, one(belongs="project", issue="As seen in #7."))      # it stays in this repo
        self.assertEqual(self.d9r("save")[1], 0)

    def test_after_a_run_one_is_offered_with_its_limit_unless_there_is_none_to_offer(self):
        folder = self.ended()
        running.counted(self.root, folder)
        offer = retro.cue(self.root, folder)
        for said in ("offer the owner one of run-a1", "10 minutes and 400,000 tokens", "Begin none before their yes"):
            self.assertIn(said, offer)
        for line, off in (("**Retrospective after a run:** no", True), ("Retrospective after a run: off, they cost too much", True), ("Retrospective after a run: yes", False)):
            with self.subTest(line):
                (self.root / "d9r.md").write_text(f"{test_timings.PAGE}\n{line}\n", encoding="utf-8")
                self.assertEqual(retro.cue(self.root, folder), "RETROSPECTIVE: none for run-a1, since this project's page, d9r.md, turns it off. Offer none." if off else offer)
                self.assertIn("## run-a1", self.d9r("numbers")[0])      # the owner asks: it is made
        with mock.patch.object(retro, "SHORT", 10 ** 6):
            self.assertRegex(retro.cue(self.root, folder), "none for run-a1, since it is too short to learn from: it went on for .*Offer none")
        self.write(folder)
        self.assertEqual(self.d9r("save")[1], 0)
        self.assertIn("none for run-a1, since it has one already", retro.cue(self.root, folder))

    def test_whoever_sees_the_end_is_told_of_it(self):
        self.ended()
        with mock.patch.object(running, "one", lambda *_: running.RUNS / "run-a1"), mock.patch.object(running.time, "sleep"), \
                mock.patch.object(running, "cleared", lambda root: ""), mock.patch.object(running, "for_owner", lambda known: None), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            running.main(["watch"])
        self.assertRegex(out.getvalue(), r"(?s)TEAM FINISHED.*run-a1 took.*RETROSPECTIVE: offer the owner one of run-a1")

    def test_the_smoke_test_is_recommended_something_only_when_the_numbers_say_so(self):
        limit, missed = one(about="smoke limit", belongs="project"), one(about="smoke missed", belongs="project")
        for name, ran, needs, kept, refused in (
                ("good", (SMOKE, FULL), (), [one()], [limit]),
                ("slow", (SLOW, FULL), ("smoke limit",), [limit], [one()]),
                ("missed", (SMOKE, MISSED), ("smoke missed",), [missed], []),
                ("both", (SLOW, MISSED), ("smoke limit", "smoke missed"), [limit, missed], [missed]),
                ("slow-once", (SMOKE, SMOKE, SLOW), (), [limit], [missed]),
                ("cannot-be-told", (SMOKE, (*MISSED[:3], "2b" * 6)), (), [missed], [limit])):
            with self.subTest(name):
                folder = self.ended(name, checks(*ran))
                out, _ = self.d9r("numbers", name)
                self.assertEqual([about for about in ("smoke limit", "smoke missed") if f'NEEDS A RECOMMENDATION with "about": "{about}"' in out], list(needs))
                found = verdicts(smoke_test="worth it", full_test="worth it" if name != "slow-once" else "too little to tell")
                kept, refused = ([{**each, "seen_in": [name]} for each in its] for its in (kept, refused))
                if refused or needs:
                    self.write(folder, *refused, verdicts=found)
                    self.assertEqual(self.d9r("save")[1], 2)
                self.write(folder, *kept, verdicts=found)
                out, code = self.d9r("save")
                self.assertEqual(code, 0, out)

    def test_the_numbers_say_what_the_smoke_test_let_through(self):
        self.ended(record=checks(SMOKE, MISSED))
        out, _ = self.d9r("numbers")
        self.assertIn("The smoke test against its limit of 30 seconds: within it. It took 4.0 seconds in the middle", out)
        self.assertIn("The smoke test passed and the full test then failed on the same code 1 time: for #7, failed: Cart.test_total.", out)
        self.assertIn("- smoke test: ran 2 times (1 typed by hand), 1 min; found nothing that is known; let through 1", out)
        self.ended("old", at=9)
        self.assertIn("cannot be told", self.d9r("numbers", "old")[0])

    def test_what_was_typed_by_hand_or_cut_off_is_told_from_d9r_check(self):
        record = checks(FULL)
        record.shell("dev-1", 14, 14.5, "python -m unittest discover tests && python tests/smoke.py").shell("dev-1", 16, 17, "d9r check full")
        cut_off = {"level": "full", "agent": "dev-1", "code": "a", "pid": 1, "started_at": test_timings.T + 16 * 60,
                   "ended_at": None, "passed": None, "seconds": None, "failed_tests": None}
        folder = self.ended(record=record)
        self.d9r("numbers")
        doc = json.loads((folder / "timings.json").read_text(encoding="utf-8"))
        del doc["suites"]["full"]["by_hand"]      # as it was kept before it could be told
        (folder / "timings.json").write_text(json.dumps(doc), encoding="utf-8")
        with mock.patch.object(check, "records", lambda *_: [cut_off]), mock.patch.object(board, "gh", test_timings.GitHub()):
            out, _ = self.d9r("numbers")
        self.assertIn("- full test: ran 3 times (1 typed by hand, 1 cut off), 2 min; found nothing that is known", out)
        self.assertIn("How 1 of the full tests ended is not known: 1 of them typed by hand, which leaves no record.", out)
        self.write(folder, one(), verdicts=verdicts(full_test="worth it"))
        out, code = self.d9r("save")
        self.assertEqual(code, 0, out)
        kept = json.loads((folder / "retro-1.json").read_text(encoding="utf-8"))["return"]
        self.assertEqual([(its["by_hand"], its["cut_off"]) for its in kept], [(None, None)] * 3 + [(1, 0), (1, 1)])

    def test_what_the_owner_said_about_the_smoke_test_is_not_asked_again(self):
        folder = self.ended(record=checks(SLOW, FULL))
        found = {"verdicts": verdicts(smoke_test="worth it", full_test="worth it")}

        def needs():
            return "NEEDS A RECOMMENDATION" in self.d9r("numbers")[0]
        needs()
        self.write(folder, one(about="smoke limit"), **found)
        self.assertEqual(self.d9r("save")[1], 0)
        self.assertTrue(needs())
        self.d9r("decide", "1", "no", "it is fine")
        self.assertFalse(needs())
        self.d9r("decide", "1", "yes", "do it")
        self.d9r("decide", "1", "yes", "do it", "--filed", "https://github.com/acme/shop/issues/3")
        for state, again in (("OPEN", False), ("CLOSED", True)):
            with mock.patch.object(board, "gh", lambda *args, **_: json.dumps({"state": state, "closedAt": "2027-01-02T10:00:00Z"})):
                self.assertEqual(needs(), again)

    def test_it_looks_only_at_what_was_asked_for(self):
        folder = self.ended(record=checks(SLOW, MISSED))
        found = {"verdicts": verdicts(smoke_test="worth it", full_test="worth it")}
        out, _ = self.d9r("numbers", "--only", "smoke")
        self.assertIn("ONLY THE SMOKE TEST", out)
        self.assertNotIn("By role:", out)
        self.assertIn("- review: ran 2 times", out)
        self.write(folder, one(about="smoke limit"), one(about="smoke missed"), one(), **found)
        self.assertIn('3: "about" is one of smoke limit, smoke missed', self.d9r("save")[0])
        out, _ = self.d9r("numbers", "--only", "run")
        self.assertIn("By role:", out)
        self.assertNotRegex(out, "against its limit|NEEDS A RECOMMENDATION|The smoke test (ran|in run-a1)")
        self.write(folder, one(about="smoke limit"), **found)
        self.assertIn('1: "about" is one of run', self.d9r("save")[0])
        self.write(folder, one(), **found)
        self.assertEqual(self.d9r("save")[1], 0)
        self.assertIn("The retrospective of run-a1, without its smoke test, made", self.d9r("show", "--details")[0])
        doc = json.loads((folder / "retro-1.json").read_text(encoding="utf-8"))
        self.assertEqual((doc["looks_at"], doc["smoke"], len(doc["return"])), (["run"], None, 5))

    def test_what_each_check_cost_and_found_is_kept_as_it_was_counted(self):
        folder = self.ended(record=checks(SMOKE, MISSED, FULL))
        out, _ = self.d9r("numbers")
        self.write(folder, one(), verdicts=verdicts(smoke_test="worth it", full_test="worth it"))
        out, code = self.d9r("save")
        self.assertEqual(code, 0, out)
        self.assertIn("- review: ran 2 times, 5 min; found 1 (in #7): 1 fixed before the merge. Worth it: As the numbers say", self.d9r("show", "--details")[0])
        doc = json.loads((folder / "retro-1.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], board.SCHEMA)
        rows = {its["check"]: its for its in doc["return"]}
        self.assertEqual(list(rows), ["review", "test", "joint test", "smoke test", "full test"])
        self.assertEqual(rows["review"], {"check": "review", "ran": 2, "seconds": 300, "tokens": None, "found": 1, "at_least": False, "issues": [7], "filed": [], "noticed": 0,
                                          "became": {"fixed": 1, "filed": 0, "nothing": 0}, "let_through": 0, "by_hand": None, "cut_off": None, "group": "review", "why_not_run": None, "verdict": "worth it", "why": "As the numbers say"})
        self.assertEqual((rows["full test"]["ran"], rows["full test"]["seconds"], rows["full test"]["found"]), (2, 120, 0))      # it then passed on the same code
        self.assertEqual(rows["full test"]["noticed"], 1)

    def test_a_fault_of_the_joint_test_is_in_its_row_and_counts_against_who_let_it_through(self):
        def doc(had_tester=True, **filed):
            rounds = [{"kind": kind, "who": f"{who}-1", "result": "passed", "began_at": "1", "ended_at": "2", "faults": None, "working_seconds": 60} for kind, who in (("review", "reviewer"), ("test", "tester"))]
            run = {"issue": 7, "agent": "dev-1", "times": 1, "seconds": 60, "passed": True, "test_seconds": 50, "code": "a", "smoke_let_it_through": None}
            return {"issues": [{"number": 7, "merged_at": "3", "had_tester": had_tester, "rounds": rounds}],
                    "joint_tests": [{"who": "tester-1", "asked_at": "3", "issues": [7, 8], "working_seconds": 600}],
                    "agents": [{"name": "reviewer-1", "tokens": 5, "turns": 1}, {"name": "tester-1", "tokens": 9, "turns": 2}],
                    "suites": {"smoke": {"runs": None}, "full": {"runs": [run], "times": 1, "not_seen_for": []}},
                    "filed": [{"number": 12, "priority": "P2", "state": "open", "at": "4", "check": "joint test", "issue": None, **filed}]}
        its = {row["check"]: row for row in returns.rows(doc())}
        self.assertEqual((its["joint test"]["found"], its["joint test"]["became"]["filed"], its["joint test"]["filed"]), (1, 1, [{"number": 12, "priority": "P2", "state": "open"}]))
        self.assertEqual([row["let_through"] for row in its.values()], [0] * 5)      # nobody knows whose fault it is
        self.assertEqual([row["tokens"] for row in its.values()], [5, None, None, None, None])      # the tester did two things
        self.assertEqual([row["let_through"] for row in returns.rows(doc(issue=7))], [1, 1, 0, 0, 1])
        its = {row["check"]: row for row in returns.rows(doc(had_tester=False))}      # test-passed was only a label of the reviewer's
        self.assertEqual((its["test"]["ran"], its["joint test"]["ran"], its["joint test"]["tokens"]), (0, 1, 9))
        its = {row["check"]: row for row in returns.rows(doc(check="review"))}
        self.assertEqual((its["review"]["found"], its["review"]["noticed"], its["joint test"]["found"]), (0, 1, 0))
        self.assertEqual(returns.rows(doc(check="review", priority="P1"))[0]["found"], 1)

    def test_one_tester_for_a_run_is_no_order_of_the_owners_and_no_test_of_an_issue_is_missed(self):
        def row(check, **joint):
            issue = {"number": 7, "merged_at": "3", "had_tester": False, "no_tester_from": None, "rounds": []}
            doc = {"issues": [issue], "joint_tests": [{"who": "tester-1", "asked_at": "3", "issues": [7], "working_seconds": 1320}][:joint["ran"]],
                   "agents": [{"name": "tester-1", "tokens": 9, "turns": 2}], "suites": {"smoke": {"runs": None}, "full": {"runs": None}}}
            self.assertEqual(score.tested(doc), bool(joint["ran"]))
            return next(its for its in returns.rows(doc) if its["check"] == check)
        self.assertEqual([row("joint test", ran=1)[key] for key in ("ran", "seconds", "tokens")], [1, 1320, 9])
        self.assertEqual((row("test", ran=1)["why_not_run"], row("joint test", ran=0)["why_not_run"]), ("one tester tries the whole", "the team asked for none"))

    def test_the_timings_of_an_older_run_are_read_and_not_counted_again(self):
        folder = self.ended()
        running.counted(self.root, folder)
        path = folder / "timings.json"
        path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "schema": 1}), encoding="utf-8")
        with mock.patch.object(running, "counted", side_effect=AssertionError("counted again")):
            out, code = self.d9r("numbers")
        self.assertEqual(code, 0, out)
        self.assertIn("- delivered: 10. 1 of 1 issue merged", out)

    def test_a_check_that_found_nothing_once_is_not_called_useless(self):
        useless = verdicts(smoke_test="not worth it", full_test="worth it")
        for at, name in enumerate(("first", "second", "third")):
            folder = self.ended(name, checks(SMOKE, FULL), at=at)
            self.d9r("numbers", name)
            self.write(folder, verdicts=useless)
            out, code = self.d9r("save")
            self.assertEqual(code, 0 if name == "third" else 2, out)
            self.assertEqual(f"the smoke test found nothing in {at + 1} runs" in out, name != "third")
        self.d9r("numbers", "third")
        self.write(folder, verdicts=verdicts(joint_test="worth it", smoke_test="worth it", full_test="worth it"))
        self.assertIn('the joint test: it did not run, or that is not known, so its verdict is "too little to tell"', self.d9r("save")[0])

    def test_the_owners_word_is_kept_and_the_next_one_hears_it(self):
        folder, _ = self.made(one(), one(title="No tester"))
        out, code = self.d9r("decide", "1", "yes", "do it", "--filed", "https://github.com/acme/tools/issues/3")
        self.assertIn("nothing is filed without it", out)      # a yes to the whole, or to the other, is none to this one
        self.assertEqual(code, 2)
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
        self.assertIn("You said no: the tests are worth it", self.d9r("show", "--details")[0])
        self.assertIn("You said", self.d9r()[0].splitlines()[-3])
        self.assertEqual(self.d9r("decide", "3", "yes", "do it")[1], 2)


if __name__ == "__main__":
    unittest.main()
