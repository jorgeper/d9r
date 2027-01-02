"""The score of a run, the page of its retrospective, and the two samples that another program is built against.

The made-up run is the one of tests/samples/retro-scored.json. No test calls GitHub or a model.
"""
import copy
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import page       # noqa: E402
import returns    # noqa: E402
import score      # noqa: E402

SAMPLES = pathlib.Path(__file__).resolve().parent / "samples"
PAGE = """# software-factory-a1b2: 7.2 / 10

Everything got merged, at a slightly high price, no serious bug known.

## 1. Scorecard

| Part      | Score | Why                                            |
|:----------|------:|:-----------------------------------------------|
| Delivered |    10 | 6 of 6 issues merged                           |
| Quality   |    10 | no serious bug known after merge; 3 small ones |
| Value     |   6.0 | 42M tokens; 36M is normal for this much work   |
| Speed     |   7.0 | 30 of 200 min lost: 22 redoing work, 8 waiting |
| Tests     |   5.8 | 1.2M tokens per bug found; about 1M is normal  |

## 2. What I got, what I paid: 6.0

| What       | How much                                                                  |
|:-----------|:--------------------------------------------------------------------------|
| Got        | 6 issues merged: 2 P1, 4 P2; 3,000 lines changed                          |
| Paid       | 2 h 30 min, 42M tokens: developers 62%, review 14%, testing 14%, lead 10% |
| Each issue | 25 min and 7M tokens                                                      |

## 3. What the tests got me: 5.8

| What | How much                                                           |
|:-----|:-------------------------------------------------------------------|
| Got  | 11 bugs found: 8 fixed before merge, 3 small ones filed for later  |
| Paid | 51 min; 12M tokens for review and manual tests, the rest not known |

| Check             | Min | Tokens | Found                    | Worth it?  |
|:------------------|----:|-------:|:-------------------------|:-----------|
| **Automated**     |  10 |      ? | 1                        |            |
| Smoke test        |   1 |      ? | nothing known            | can't tell |
| Full test         |   9 |      ? | 1, fixed before merge    | yes        |
| **Manual**        |  23 |   6.0M | 5                        |            |
| Test of an issue  |  12 |   2.5M | 2, fixed before merge    | yes        |
| Test of the whole |  11 |   3.5M | 3 small, filed for later | yes        |
| **Review**        |  18 |   6.0M | 5, fixed before merge    | yes        |

## 4. What held it back

| Where     | Held it back? | Why                                                 |
|:----------|:--------------|:----------------------------------------------------|
| My orders | yes           | in a row: 2 issues waited 20 and 41 min             |
| Handbook  | maybe         | no rule for starting the next issue during a review |
| d9r.md    | yes           | does not name the test copy the project now has     |
| Team      | no            | nobody was short of work or overloaded              |
| Protocol  | no            | nothing in the numbers points to it                 |

## 5. What to change, fastest first

|   # | Where     | Change                         | Saves     | We'd lose     | Sure   |
|----:|:----------|:-------------------------------|:----------|:--------------|:-------|
|   1 | My orders | Order only what must wait      | 20-40 min | maybe clashes | medium |
|   2 | Handbook  | Start next issue during review | 10-20 min | work redone   | low    |
|   3 | d9r.md    | Name the test copy             | not known | nothing       | medium |
"""


def sample(name):
    return json.loads((SAMPLES / f"retro-{name}.json").read_text(encoding="utf-8"))


def made_up(tester=True, ordered=(1200, 2460), bug=None):
    """The timings of the made-up run, as far as the score reads them. bug: the priority of one more bug, found after a merge."""
    issues = []
    for number in range(1, 7):
        waits = {"agent": 80 + (ordered[number - 5] if ordered and number > 4 else 0)}
        rounds = [{"kind": "build", "who": "dev-1", "result": "built", "began_at": "1", "ended_at": "2", "working_seconds": 900, "again_after": None}]
        rounds += [{**rounds[0], "working_seconds": 660, "again_after": kind} for kind in ("review", "test") if number == 1]
        issues.append({"number": number, "priority": "P1" if number < 3 else "P2", "merged_at": "3", "had_tester": tester and number < 3, "rounds": rounds,
                       "lines": {"added": 400, "removed": 100}, "working_seconds": 1920, "waiting_seconds": waits,
                       "ordered_wait_seconds": ordered[number - 5] if ordered and number > 4 else 0})
    filed = [{"number": 20 + at, "priority": "P2", "state": "open", "at": "4", "check": "joint test", "issue": None} for at in range(3)] if tester else []
    if bug:
        filed.append({"number": 30, "priority": bug, "state": "open", "at": "4", "check": None, "issue": 1})
    agents = {"lead": 4, "dev-1": 20, "dev-2": 6, "reviewer-1": 6, **({"tester-1": 2.5, "tester-2": 3.5} if tester else {})}
    return {"seconds": 9000, "from_github": True, "issues": issues, "filed": filed,
            "joint_tests": [{"who": "tester-2", "asked_at": "3", "issues": [1, 2, 3], "working_seconds": 660}] if tester else [],
            "agents": [{"name": name, "tokens": int(tokens * 1e6), "turns": 1} for name, tokens in agents.items()],
            "suites": {"smoke": {"runs": None}, "full": {"runs": None}}}


def card_of(*docs, rows=None):
    """The scores of these timings. What the checks found is the sample's, and not counted from them."""
    rows = rows or [{key: value for key, value in its.items() if key not in ("verdict", "why")} for its in sample("scored")["return"]]
    return score.card(score.added_up([{**score.facts(doc), "checks_used": 12_000_000 if any(it["had_tester"] for it in doc["issues"]) else 6_000_000} for doc in docs]), rows)


def scores(card):
    return [its["score"] for its in card["parts"]] + [card["overall"]["score"]]


def parts(merged, issues, tokens, normal, lost, per_bug, serious=0):
    return [score.delivered(merged, issues), score.quality(serious, 0, merged), score.value(tokens, merged, (normal - score.PER_ISSUE * merged) / score.PER_LINE),
            score.speed(lost, 0, 1, 0), score.tests(per_bug * 10, 10)]


class Score(unittest.TestCase):
    def test_the_made_up_run_gets_the_scores_that_were_agreed_and_gets_them_again(self):
        card = card_of(made_up())
        self.assertEqual(scores(card), [10, 10, 6.0, 7.0, 5.8, 7.2])
        self.assertEqual(card, card_of(made_up()))
        self.assertEqual(card, {key: value for key, value in sample("scored")["scorecard"].items() if key != "held_back"})

    def test_the_three_examples(self):
        for wanted, merged, tokens, lost, per_bug in ((9, 5, 0.8, 0.07, 800_000), (6, 5, 1.6, 0.30, 1_200_000), (3, 3, 1.8, 0.35, 2_000_000)):
            with self.subTest(wanted):
                normal = 20_000_000
                self.assertAlmostEqual(score.overall(parts(merged, 5, tokens * normal, normal, lost, per_bug), False)["score"], wanted, delta=0.1)

    def test_what_the_owner_ordered_costs_no_points(self):
        speed, without = (card_of(made_up(ordered=ordered))["parts"][3] for ordered in ((1200, 2460), None))
        self.assertEqual({**speed, "numbers": {**speed["numbers"], "ordered_wait_seconds": 0}}, without)
        self.assertEqual(speed["numbers"]["ordered_wait_seconds"], 3660)

    def test_a_serious_bug_after_a_merge_limits_the_whole(self):
        card = card_of(made_up(bug="P1"))
        self.assertEqual((card["overall"]["score"], card["overall"]["limited_to"], card["parts"][1]["numbers"]["serious_bugs"]), (5, 5, 1))
        self.assertIn("limits the score to 5", "\n".join(page.page({**sample("scored"), "scorecard": {**sample("scored")["scorecard"], **card}})))
        self.assertIsNone(card_of(made_up(bug="P2"))["overall"]["limited_to"])
        low = score.overall(parts(3, 5, 36_000_000, 20_000_000, 0.35, 2_000_000, serious=1), True)      # under 5 by itself: nothing limited it
        self.assertEqual((low["limited_to"], low["score"] < 5), (None, True))

    def test_a_run_without_a_tester_loses_nothing_for_it(self):
        card, tried = card_of(made_up(tester=False)), card_of(made_up())
        self.assertEqual([card["parts"][at]["score"] for at in (0, 1, 3)], [tried["parts"][at]["score"] for at in (0, 1, 3)])
        self.assertEqual((card["parts"][1]["score"], card["overall"]["why_none"]), (10, None))
        self.assertGreaterEqual(card["overall"]["score"], tried["overall"]["score"])
        self.assertEqual(card_of(made_up(tester=False, bug="P1"))["overall"]["limited_to"], 5)

    def test_a_retrospective_of_the_older_rules_is_shown_as_it_was_kept(self):
        self.assertLess(sample("no-score")["scorecard"]["rules"], score.RULES)
        self.assertIn("OVERALL can't tell: no tester tried these changes.", page.page(sample("no-score")))

    def test_no_part_leaves_the_scale_and_what_is_not_known_is_no_zero(self):
        self.assertEqual([its["score"] for its in parts(1, 1, 1, 9_000_000, 0.9, 1, serious=3)], [10, 0, 10, 0, 10])
        for its in (score.value(None, 2, 100), score.value(5, 2, None), score.speed(None, 5, 10, 0), score.speed(5, None, None, 0), score.tests(None, 5), score.tests(5, 2), score.tests(5, None)):
            self.assertEqual((its["score"], bool(its["why_none"])), (None, True))
        doc = made_up()
        doc["agents"][0]["tokens"] = None
        card = card_of(doc)
        self.assertEqual((card["paid"]["tokens"], card["each_issue"]["tokens"], card["parts"][2]["score"]), (None, None, None))
        self.assertEqual(card["overall"]["score"], 7.6)      # of what is left: 10, 7 and 5.8
        nothing = made_up()
        for it in nothing["issues"]:
            it["merged_at"] = None
        self.assertEqual((card_of(nothing)["overall"]["score"], card_of(nothing)["overall"]["summary"][:18]), (0, "Nothing got merged"))

    def test_without_github_nothing_that_it_would_tell_is_kept_as_0(self):
        """Also of a run that was counted before these fields were there, and cannot be counted again."""
        def asked_of(doc, *its):
            card = card_of(doc, *its)
            numbers = {**card["parts"][1]["numbers"], **card["parts"][3]["numbers"]}
            return card, [numbers[key] for key in ("serious_bugs", "small_bugs", "ordered_wait_seconds", "waiting_seconds")], list(card["got"]["by_priority"].values())
        away, older = made_up(), made_up()
        away["from_github"] = False
        for it in away["issues"]:
            it.update(priority=None, ordered_wait_seconds=None)
        for it in older["issues"]:
            del it["priority"], it["ordered_wait_seconds"]
        for docs, bugs in (((away,), [None, None]), ((older,), [0, 3]), ((away, made_up()), [None, None])):
            card, numbers, by_priority = asked_of(*docs)
            self.assertEqual((numbers, by_priority), ([*bugs, None, None], [None] * 3))
            self.assertEqual((card["parts"][3]["score"], card["parts"][1]["score"]), (None, None if None in bugs else 10))
            self.assertIn("6 issues merged, their priorities not known; ", page.paid(card)[0][1])
        bad = made_up(bug="P1")      # one that is known limits the score, though there may be more
        bad["from_github"] = False
        self.assertEqual([card_of(bad)["overall"][key] for key in ("score", "limited_to")], [5, 5])
        rows = [{**its, "found": None} for its in sample("scored")["return"]]
        self.assertEqual([card_of(made_up(), rows=rows)["tests"][key] for key in ("found", "fixed", "filed")], [None] * 3)

    def test_several_runs_are_scored_as_one_and_an_issue_of_two_of_them_counts_once(self):
        begun = made_up()
        begun["issues"] = begun["issues"][:1]
        begun["issues"][0]["merged_at"] = None
        card = card_of(begun, made_up())
        self.assertEqual((card["got"]["issues"], card["got"]["merged"], card["got"]["lines_changed"], card["paid"]["tokens"]), (6, 6, 3000, 84_000_000))
        self.assertEqual(card["parts"][3]["numbers"]["of_seconds"], 12_000 + 2000)


class Page(unittest.TestCase):
    def test_it_is_the_page_that_was_agreed(self):
        lines = page.page(sample("scored"))
        self.assertEqual("\n".join(lines[:-4]) + "\n", PAGE)
        self.assertIn("Nothing was changed or filed", lines[-3])

    def test_its_last_line_is_how_long_it_took_to_make_and_whether_that_was_over_its_limit(self):
        for took, said in ((45, "45 s, within"), (248, "4 min 8 s, within"), (600, "10 min 0 s, within"), (601, "10 min 1 s, over"), (4000, "66 min 40 s, over")):
            for name, change in (("scored", {}), ("no-score", {}), ("scored", {"scorecard": None, "looks_at": ["smoke"]})):
                with self.subTest(took, name=name, **change):
                    self.assertEqual(page.page({**sample(name), **change, "took_seconds": took})[-1],
                                     f"Making this retrospective took {said} its limit of 10 minutes.")

    def test_it_says_why_a_check_did_not_run_and_keeps_every_row(self):
        lines = page.page(sample("no-score"))
        self.assertTrue(any(line.startswith("| Test of an issue  |   - |      - | did not run: my order") for line in lines), lines)
        names = [line.split("|")[1].strip() for line in lines if line.startswith("|")]
        at = names.index("**Automated**")
        self.assertEqual(names[at:at + 7], ["**Automated**", "Smoke test", "Full test", "**Manual**", "Test of an issue", "Test of the whole", "**Review**"])

    def test_a_run_with_one_tester_has_no_row_for_the_test_of_an_issue(self):
        doc = copy.deepcopy(sample("no-score"))
        next(its for its in doc["return"] if its["check"] == "test")["why_not_run"] = "one tester tries the whole"
        names = [line.split("|")[1].strip() for line in page.page(doc) if line.startswith("|")]
        self.assertEqual(names[names.index("**Manual**"):][:3], ["**Manual**", "Test of the whole", "**Review**"])

    def test_no_line_is_too_wide_however_long_the_texts_are(self):
        doc, long = copy.deepcopy(sample("scored")), "a|b " * 90
        doc["runs"] = ["software-factory-" + "x" * 150]
        for its in doc["scorecard"]["held_back"]:
            its["why"] = long
        for one in doc["recommendations"]:
            one["short"] = dict.fromkeys(one["short"], long)
        doc["scorecard"]["paid"]["by_role"] = [{"role": f"somebody-with-a-long-name-{at}", "tokens": 1_000_000} for at in range(12)]
        for its in doc["return"]:
            its.update(ran=0, why_not_run=long)
        lines = page.page(doc)
        self.assertLessEqual(max(map(len, lines)), page.WIDE)
        for before, line in zip(lines, lines[1:]):      # a | in a text is no border, and every row has the borders of its head
            if before.startswith("|") and line.startswith("|"):
                self.assertEqual(before.replace("\\|", "").count("|"), line.replace("\\|", "").count("|"))

    def test_an_older_one_is_shown_without_a_score_and_nothing_is_made_up(self):
        doc = sample("scored")
        del doc["scorecard"]
        for one in doc["recommendations"]:
            for field in ("where", "short", "saves_seconds"):
                del one[field]
        for its in doc["return"]:
            del its["group"], its["why_not_run"]
        text = "\n".join(page.page(doc))
        self.assertIn("# software-factory-a1b2: no score", text)
        self.assertNotRegex(text, r"/ 10|orders|%")
        self.assertIn(doc["recommendations"][0]["title"], text)
        self.assertEqual(text.count("\n## "), 5)
        for field in ("return", "smoke"):      # older still
            del doc[field]
        self.assertIn("## 3. What the tests got me\n\nNot known.", "\n".join(page.page(doc)))

    def test_what_a_check_found_in_words(self):
        def said(**fields):
            return page.found({**returns.row("joint test", ran=1), **fields})
        filed = [{"number": 1, "priority": "P1"}, {"number": 2, "priority": "P2"}]
        for wanted, its in (("3: 1 fixed before merge, 1 serious filed for later, 1 small filed for later", {"found": 3, "became": {"fixed": 1, "filed": 2, "nothing": 0}, "filed": filed}),
                            ("at least 2, fixed before merge", {"found": 2, "at_least": True, "became": {"fixed": 2, "filed": 0, "nothing": 0}}),
                            ("1, never fixed", {"found": 1, "became": {"fixed": 0, "filed": 0, "nothing": 1}}), ("nothing", {"found": 0}),
                            ("not known", {}), ("not known whether it ran", {"ran": None})):
            self.assertEqual(said(**its), wanted)

    def test_two_checks_together_found_at_least_as_much_when_one_of_them_did(self):
        doc = sample("scored")
        next(its for its in doc["return"] if its["check"] == "full test")["at_least"] = True
        self.assertIn("| **Automated**     |  10 |      ? | at least 1 ", "\n".join(page.page(doc)))


if __name__ == "__main__":
    unittest.main()
