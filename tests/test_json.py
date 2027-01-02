"""What `d9r board`, `waiting`, `gates` and `team status` give with --json, and that their text is what it was.

    python -m unittest discover tests

No test calls GitHub or needs a team at work: GitHub is a made-up repo held in this file, and a run of
a team is a folder made for the test.
"""
import contextlib
import io
import json
import os
import pathlib
import re
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import board      # noqa: E402
import running    # noqa: E402
import timings    # noqa: E402


def node(number, title, labels=(), comment=None, state="OPEN", reason=None, repo="acme/shop"):
    return {"number": number, "title": title, "url": f"https://github.com/{repo}/issues/{number}", "state": state,
            "stateReason": reason, "updatedAt": "2026-03-02T09:14:00Z", "repository": {"nameWithOwner": repo},
            "labels": {"nodes": [{"name": name} for name in labels]},
            "comments": {"nodes": [{"body": comment, "createdAt": "2026-03-02T09:00:00Z"}] if comment else []}}


EVERY_STATE = [
    node(9, "The search finds nothing", ["P1", "needs-owner"], "an old note, written by hand"),
    node(8, "A lamp can be sent back", ["P1", "ready", "area-cart"], "**dev-2:** Ready: it can.\nTry it in the cart."),
    node(7, "The cart forgets what was in it", ["P0", "ready", "grades-approved", "needs-owner"],
         "**dev-1:** Accept: The cart is kept between visits now.\n\nTo see it: add a lamp, close the tab, open the shop again."),
    node(6, "Prices in two currencies", ["P1", "in-progress", "needs-owner", "dev-3"],
         "**dev-3:** Question: Which currencies?\n\n1. Two\n2. All of them"),
    node(5, "A wishlist", ["P0", "queued", "needs-owner"],
         "**d9r:** Grades: this is a P0, and it is not built before the owner has said yes to its Done when."),
    node(4, "Faster first page", ["P2", "queued", "ask-before-merge"]),
    node(3, "Dark colours", []),
    node(2, "The first page", ["P1"], state="CLOSED", reason="COMPLETED"),
    node(1, "A page for gift cards", ["P2"], "Closed without being built. Not wanted.", state="CLOSED", reason="NOT_PLANNED"),
]


class GitHub:
    """Stands in for board.gh: answers the calls the reading commands make, from a list of issues, and counts them."""

    def __init__(self, nodes=(), error=None, repo="acme/shop"):
        self.nodes, self.error, self.repo, self.calls = list(nodes), error, repo, []

    def __call__(self, *args, mutate=False, check=True):
        self.calls.append(args)
        if self.error:
            raise self.error
        if args[:2] == ("repo", "view"):
            return self.repo + "\n"
        assert args[:2] == ("api", "graphql"), args
        query = args[3]
        if "search(" in query:
            found = [n for n in self.nodes if n["state"] == "OPEN" and any(l["name"] == "needs-owner" for l in n["labels"]["nodes"])]
            return json.dumps({"data": {"search": {"pageInfo": {"hasNextPage": False}, "nodes": found}}})
        owner, name = re.search(r'repository\(owner:"(.*?)",name:"(.*?)"\)', query).groups()
        mine = [n for n in self.nodes if n["repository"]["nameWithOwner"] == f"{owner}/{name}"]
        one = re.search(r"issueOrPullRequest\(number:(\d+)\)", query)
        if one:
            found = next((n for n in mine if n["number"] == int(one.group(1))), None)
            if not found:
                raise RuntimeError(f"gh: Could not resolve to an issue or pull request with the number of {one.group(1)}.")
            return json.dumps({"data": {"repository": {"nameWithOwner": f"{owner}/{name}", "issueOrPullRequest": found}}})
        state = re.search(r"states:\[(\w+)\]", query).group(1)
        label = re.search(r'labels:\["(.*?)"\]', query)
        first, after = int(re.search(r"first:(\d+)", query).group(1)), re.search(r'after:"(\d+)"', query)
        found = [n for n in mine if n["state"] == state
                 and (not label or any(l["name"] == label.group(1) for l in n["labels"]["nodes"]))]
        begin = int(after.group(1)) if after else 0
        page = found[begin:begin + first]
        return json.dumps({"data": {"repository": {"nameWithOwner": f"{owner}/{name}", "issues": {
            "pageInfo": {"hasNextPage": begin + first < len(found), "endCursor": str(begin + first)}, "nodes": page}}}})


class Commands(unittest.TestCase):
    def d9r(self, *argv, github=None, team=False):
        """Run a command as the command line does. (what it printed, its exit code)"""
        was_gh, was_argv, out, code = board.gh, sys.argv, io.StringIO(), 0
        board.gh, sys.argv = github or GitHub(), ["d9r", *argv]
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                running.main(list(argv)) if team else board.main()
        except SystemExit as stop:
            code = stop.code
        finally:
            board.gh, sys.argv = was_gh, was_argv
        return out.getvalue(), code or 0

    def json(self, *argv, **how):
        out, code = self.d9r(*argv, **how)
        return json.loads(out), code      # the whole of stdout is one JSON document, or this fails


class Board(Commands):
    def test_nothing_to_show(self):
        doc, code = self.json("board", "--json")
        self.assertEqual((doc, code), ({"schema": 2, "command": "board", "result": "ok", "repo": "acme/shop",
                                        "truncated": False, "more_closed": None, "issues": []}, 0))

    def test_something_in_every_state(self):
        doc, code = self.json("board", "--json", "--closed", github=GitHub(EVERY_STATE))
        by_number = {it["number"]: it for it in doc["issues"]}
        self.assertEqual({number: it["state"] for number, it in by_number.items()},
                         {9: "backlog", 8: "ready", 7: "ready", 6: "in-progress", 5: "queued", 4: "queued", 3: "backlog",
                          2: "merged", 1: "closed"})
        self.assertEqual({number: (it["waits_on_owner"] or {}).get("for", "nothing") for number, it in by_number.items()},
                         {9: None, 8: "nothing", 7: "accept", 6: "answer", 5: "grade", 4: "nothing", 3: "nothing",
                          2: "nothing", 1: "nothing"})
        self.assertEqual(by_number[7], {
            "repo": "acme/shop", "number": 7, "title": "The cart forgets what was in it",
            "url": "https://github.com/acme/shop/issues/7", "priority": "P0", "state": "ready", "hold": False, "in_a_row": False,
            "changed_at": "2026-03-02T09:14:00Z", "labels": [],
            "gates": {"grade": {"needed": True, "passed": True}, "accept": {"needed": True, "passed": False}},
            "waits_on_owner": {"for": "accept", "asked_by": "dev-1", "asked_at": "2026-03-02T09:00:00Z",
                               "text": "The cart is kept between visits now.\n\nTo see it: add a lamp, close the tab, open the shop again."},
            "latest": {"by": "dev-1", "at": "2026-03-02T09:00:00Z", "text": "Accept: The cart is kept between visits now."}})
        # what waits and does not say for what: "for" is null, and the comment is there all the same
        self.assertEqual(by_number[9]["waits_on_owner"], {"for": None, "asked_by": "owner", "asked_at": "2026-03-02T09:00:00Z",
                                                          "text": "an old note, written by hand"})
        self.assertEqual(by_number[9]["latest"]["by"], "owner")
        # a team's own labels are passed on, and the protocol's are not among them
        self.assertEqual((by_number[6]["labels"], by_number[8]["labels"]), (["dev-3"], ["area-cart"]))
        self.assertEqual((by_number[4]["hold"], by_number[4]["gates"]["accept"]["needed"], by_number[3]["priority"]), (True, True, None))
        self.assertEqual((by_number[3]["latest"], by_number[8]["latest"]["text"]), (None, "Ready: it can."))
        self.assertEqual((doc["truncated"], doc["more_closed"], code), (False, False, 0))

    def test_closed_issues_only_when_asked_for(self):
        doc, _ = self.json("board", "--json", github=GitHub(EVERY_STATE))
        self.assertEqual(([it["number"] for it in doc["issues"]], doc["more_closed"]), ([9, 8, 7, 6, 5, 4, 3], None))

    def test_200_issues_take_a_call_for_each_hundred_and_none_for_each_issue(self):
        github = GitHub([node(n, f"Issue {n}", ["P1", "needs-owner"], "**dev-1:** Question: which?") for n in range(200, 0, -1)])
        doc, _ = self.json("board", "--json", github=github)
        self.assertEqual((len(doc["issues"]), doc["truncated"]), (200, False))
        self.assertEqual(len(github.calls), 3)      # the repo's name, and two pages
        github = GitHub([node(n, f"Issue {n}") for n in range(201, 0, -1)])
        doc, _ = self.json("--repo", "acme/shop", "board", "--json", github=github)
        self.assertEqual((len(doc["issues"]), doc["truncated"], len(github.calls)), (200, True, 2))

    def test_the_newest_hundred_closed_and_whether_there_are_more(self):
        github = GitHub([node(n, f"Issue {n}", state="CLOSED", reason="COMPLETED") for n in range(101, 0, -1)])
        doc, _ = self.json("board", "--json", "--closed", github=github)
        self.assertEqual((len(doc["issues"]), doc["more_closed"], doc["truncated"]), (100, True, False))

    def test_repo_before_or_after_the_command(self):
        elsewhere = GitHub([node(1, "A crate", repo="acme/tools")])
        for argv in (("--repo", "acme/tools", "board", "--json"), ("board", "--repo", "acme/tools", "--json")):
            doc, _ = self.json(*argv, github=elsewhere)
            self.assertEqual((doc["repo"], [it["repo"] for it in doc["issues"]]), ("acme/tools", ["acme/tools"]))
        self.assertFalse([call for call in elsewhere.calls if call[0] != "api"])      # nothing asks which folder this is

    def test_a_failure(self):
        out, code = self.json("board", "--json", github=GitHub(error=RuntimeError("gh: Could not resolve to a Repository with the name 'acme/shop'.")))
        self.assertEqual((out, code), ({"schema": 2, "command": "board", "result": "failed",
                                        "message": "gh: Could not resolve to a Repository with the name 'acme/shop'."}, 1))

    def test_a_refusal(self):      # the board never refuses today: this is the one place that writes a refusal
        out, code = self.json("board", "--json", github=GitHub(error=board.Refused("Not here.")))
        self.assertEqual((out, code), ({"schema": 2, "command": "board", "result": "refused", "message": "Not here."}, 2))

    def test_a_command_line_that_cannot_be_read(self):
        doc, code = self.json("board", "--json", "--sideways")
        self.assertEqual((doc["result"], doc["command"], code), ("failed", "board", 2))
        self.assertIn("--sideways", doc["message"])

    def test_the_text_is_what_it_was(self):
        out, code = self.d9r("board", github=GitHub(EVERY_STATE))
        self.assertEqual(out, "needs-owner: 4\n"
                              "  #9 The search finds nothing (P1)\n  #7 The cart forgets what was in it (P0)\n"
                              "  #6 Prices in two currencies (P1)\n  #5 A wishlist (P0)\n"
                              "ready: 2\n  #8 A lamp can be sent back (P1)\n  #7 The cart forgets what was in it (P0)\n"
                              "in-progress: 1\n  #6 Prices in two currencies (P1)\n"
                              "queued: 2\n  #5 A wishlist (P0)\n  #4 Faster first page (P2)\n"
                              "backlog: 2\n")
        self.assertEqual(self.d9r("board")[0], "needs-owner: 0\n  (none)\nready: 0\n  (none)\nin-progress: 0\n  (none)\n"
                                               "queued: 0\n  (none)\nbacklog: 0\n")
        self.assertTrue(self.d9r("board", "--closed", github=GitHub(EVERY_STATE))[0].endswith("backlog: 2\nmerged: 1\nclosed: 1\n"))
        self.assertEqual(self.d9r("board", github=GitHub(error=RuntimeError("no network")))[0:2], ("gh failed: no network\n", 1))


class Waiting(Commands):
    def test_nothing_to_show(self):
        doc, code = self.json("waiting", "--json", github=GitHub([node(3, "Dark colours")]))
        self.assertEqual((doc, code), ({"schema": 2, "command": "waiting", "result": "ok", "repo": "acme/shop",
                                        "everywhere": False, "truncated": False, "issues": []}, 0))

    def test_something_of_every_kind(self):
        github = GitHub(EVERY_STATE)
        doc, _ = self.json("waiting", "--json", github=github)
        self.assertEqual([(it["number"], it["state"], it["waits_on_owner"]["for"]) for it in doc["issues"]],
                         [(5, "queued", "grade"), (6, "in-progress", "answer"), (7, "ready", "accept"), (9, "backlog", None)])
        self.assertEqual(doc["issues"][1]["waits_on_owner"], {"for": "answer", "asked_by": "dev-3", "asked_at": "2026-03-02T09:00:00Z",
                                                              "text": "Which currencies?\n\n1. Two\n2. All of them"})
        self.assertEqual(len(github.calls), 2)      # the repo's name and one page: no call for each issue

    def test_everywhere_is_one_call(self):
        github = GitHub(EVERY_STATE + [node(3, "The crate is too small", ["P1", "needs-owner"], "**lead:** Question: how big?", repo="acme/tools")])
        doc, _ = self.json("waiting", "--json", "--everywhere", github=github)
        self.assertEqual((doc["repo"], doc["everywhere"]), (None, True))
        self.assertEqual([(it["repo"], it["number"]) for it in doc["issues"]],
                         [("acme/shop", 5), ("acme/shop", 6), ("acme/shop", 7), ("acme/shop", 9), ("acme/tools", 3)])
        self.assertEqual(len(github.calls), 1)

    def test_a_failure_and_a_refusal(self):
        doc, code = self.json("waiting", "--json", github=GitHub(error=RuntimeError("gh: not signed in")))
        self.assertEqual((doc, code), ({"schema": 2, "command": "waiting", "result": "failed", "message": "gh: not signed in"}, 1))
        doc, code = self.json("waiting", "--json", github=GitHub(error=board.Refused("Not here.")))
        self.assertEqual((doc, code), ({"schema": 2, "command": "waiting", "result": "refused", "message": "Not here."}, 2))

    def test_the_text_is_what_it_was(self):
        self.assertEqual(self.d9r("waiting")[0], "Nothing waits on the owner.\n")
        out, _ = self.d9r("waiting", github=GitHub(EVERY_STATE))
        self.assertEqual(out, "#5 A wishlist\n    **d9r:** Grades: this is a P0, and it is not built before the owner has said yes to its Done when.\n"
                              "#6 Prices in two currencies\n    **dev-3:** Question: Which currencies?\n"
                              "#7 The cart forgets what was in it\n    **dev-1:** Accept: The cart is kept between visits now.\n"
                              "#9 The search finds nothing\n    an old note, written by hand\n")
        out, _ = self.d9r("waiting", "--full", "--everywhere", github=GitHub(EVERY_STATE[3:4] + [node(2, "No word", ["needs-owner"])]))
        self.assertEqual(out, "acme/shop #2 No word\n    (no comment says what is needed)\n"
                              "acme/shop #6 Prices in two currencies\n    **dev-3:** Question: Which currencies?\n    \n    1. Two\n    2. All of them\n")


class Gates(Commands):
    def steps(self, number):
        doc, _ = self.json("gates", str(number), "--json", github=GitHub(EVERY_STATE))
        return [(step["step"], step["status"]) + (("gate",) if step.get("gate") else ()) for step in doc["issue"]["steps"]]

    def test_an_issue_in_every_state(self):
        self.assertEqual(self.steps(3), [("file", "done"), ("go", "next"), ("build", "later"), ("ready", "later"), ("merge", "later")])
        self.assertEqual(self.steps(5), [("file", "done"), ("go", "done"), ("grade", "next", "gate"), ("build", "later"),
                                         ("ready", "later"), ("accept", "later", "gate"), ("merge", "later")])
        self.assertEqual(self.steps(4), [("file", "done"), ("go", "done"), ("build", "next"), ("ready", "later"),
                                         ("accept", "later", "gate"), ("merge", "later")])      # held: no grade, but an accept
        self.assertEqual(self.steps(6), [("file", "done"), ("go", "done"), ("build", "next"), ("ready", "later"), ("merge", "later")])
        self.assertEqual(self.steps(7), [("file", "done"), ("go", "done"), ("grade", "done", "gate"), ("build", "done"),
                                         ("ready", "done"), ("accept", "next", "gate"), ("merge", "later")])
        self.assertEqual(self.steps(8), [("file", "done"), ("go", "done"), ("build", "done"), ("ready", "done"), ("merge", "next")])
        self.assertEqual(set(self.steps(2)), {("file", "done"), ("go", "done"), ("build", "done"), ("ready", "done"), ("merge", "done")})
        self.assertEqual(self.steps(1), [("file", "done"), ("go", "later"), ("build", "later"), ("ready", "later"), ("merge", "later")])

    def test_the_issue_is_the_board_s(self):
        github = GitHub(EVERY_STATE)
        doc, code = self.json("gates", "7", "--json", github=github)
        on_board = next(it for it in self.json("board", "--json", github=GitHub(EVERY_STATE))[0]["issues"] if it["number"] == 7)
        self.assertEqual(({key: value for key, value in doc["issue"].items() if key != "steps"}, doc["repo"], code), (on_board, "acme/shop", 0))
        self.assertEqual(len(github.calls), 2)

    def test_a_failure_and_a_refusal(self):
        doc, code = self.json("gates", "99", "--json", github=GitHub(EVERY_STATE))
        self.assertEqual((doc, code), ({"schema": 2, "command": "gates", "result": "failed",
                                        "message": "gh: Could not resolve to an issue or pull request with the number of 99."}, 1))
        doc, code = self.json("gates", "7", "--json", github=GitHub(error=board.Refused("Not here.")))
        self.assertEqual((doc["result"], code), ("refused", 2))
        doc, code = self.json("gates", "--json")      # no number
        self.assertEqual((doc["result"], doc["command"], code), ("failed", "gates", 2))

    def test_the_text_is_what_it_was(self):
        self.assertEqual(self.d9r("gates", "4", github=GitHub(EVERY_STATE))[0],
                         "#4 Faster first page (P2)\n  waits for the owner's yes on Done when before it is built: no\n"
                         "  waits for the owner's yes before it is merged: yes\n")
        self.assertEqual(self.d9r("gates", "3", github=GitHub(EVERY_STATE))[0],
                         "#3 Dark colours (no priority)\n  waits for the owner's yes on Done when before it is built: no\n"
                         "  waits for the owner's yes before it is merged: no\n")


class WhatIsWritten(Commands):
    def test_what_an_agent_asks_with_is_what_is_read(self):
        """The words a comment asks with are in one table: what `ask`, `ready` and `go` write is what the reader takes apart."""
        for kind, primitive in (("question", "answer"), ("grades", "grade"), ("accept", "accept")):
            out, _ = self.d9r("--dry-run", "ask", "6", "--as", "dev-3", "--kind", kind, "--body", "This or that?",
                              github=IssueView(["P1", "in-progress"]))
            written = out.split("\n", 1)[1].split("\n\n")[0]
            self.assertEqual(written, f"**dev-3:** {kind.capitalize()}: This or that?")
            self.assertEqual(board.said(written), ("dev-3", kind, f"{kind.capitalize()}: This or that?"))
            self.assertEqual(board.ASKED[kind], primitive)
        out, _ = self.d9r("--dry-run", "ready", "7", "--as", "dev-1", "--body", "Done.", github=IssueView(["P0", "in-progress"]))
        self.assertIn("**dev-1:** Accept: Done.", out)
        out, _ = self.d9r("--dry-run", "ready", "8", "--as", "dev-1", "--body", "Done.", github=IssueView(["P1", "in-progress"]))
        self.assertIn("**dev-1:** Ready: Done.", out)
        out, _ = self.d9r("--dry-run", "go", "5", github=IssueView(["P0"]))
        self.assertIn("**d9r:** Grades: this is a P0, and it is not built before the owner has said yes to its Done when.", out)


class Go(Commands):
    """The owner's go, and their order to build in a row. The labels of two issues, as the commands change them."""

    def setUp(self):
        self.labels, self.comments, self.state = {7: {"P1"}, 9: {"P2"}}, [], ("OPEN", "")
        self.body = "It is slow.\n\n## Done when\n\n- [ ] The list is there in a second. *Proved by: a unit test*\n"

    def gh(self, *args, mutate=False, check=True):
        if args[:2] == ("issue", "view"):
            return json.dumps({"number": int(args[2]), "title": "An issue", "body": self.body, "url": "",
                               "state": self.state[0], "stateReason": self.state[1],
                               "comments": [{"body": body} for number, body in self.comments if number == int(args[2])],
                               "labels": [{"name": name} for name in sorted(self.labels[int(args[2])])]})
        if args[:2] == ("issue", "edit"):
            mine = self.labels[int(args[2])]
            mine.update(name for flag, name in zip(args, args[1:]) if flag == "--add-label")
            mine.difference_update(name for flag, name in zip(args, args[1:]) if flag == "--remove-label")
            if "--body-file" in args:
                self.body = pathlib.Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8")
        if args[:2] == ("issue", "reopen"):
            self.state = ("OPEN", "REOPENED")
        if args[:2] == ("issue", "comment"):
            self.comments.append((int(args[2]), pathlib.Path(args[-1]).read_text(encoding="utf-8")))
        return ""

    def say(self, *argv):
        return self.d9r(*argv, github=self.gh)

    def test_a_go_queues_every_issue_and_asks_nothing_about_a_tester(self):
        out, _ = self.say("go", "7", "9")
        self.assertEqual(out, "#7 An issue: queued.\n#9 An issue: queued.\n")
        self.assertEqual(self.labels, {7: {"P1", "queued"}, 9: {"P2", "queued"}})
        for gone in (["go", "7", "--owner-said-no-tester", "7"], ["go", "7", "--suggest-tester", "7: big"], ["tester", "7"]):
            with self.subTest(gone):
                self.assertEqual(self.say(*gone)[1], 2)
        self.assertFalse([name for name in board.LABELS if "tester" in name or name == "owner-chose"])

    def test_a_go_says_which_issue_still_needs_a_done_when(self):
        self.assertNotIn("Done when", self.say("go", "9")[0])
        self.body = "It is slow."
        out, code = self.say("go", "7", "9")
        self.assertEqual((out.count('It has no "Done when", and is not begun without one.'), code), (2, 0), out)
        self.labels[7] = {"P1", "in-progress"}      # begun already: nobody waits for it
        self.assertEqual(self.say("go", "7", "9", "--in-a-row")[0].count('no "Done when"'), 1)

    def test_nobody_begins_an_issue_that_has_no_done_when(self):
        for self.body in ("", "It is slow.", "It is slow.\n\n## Done when\n\n## Later\n\nColours.\n"):
            with self.subTest(self.body):
                self.labels[7] = {"P2", "queued"}
                out, code = self.say("start", "7")
                self.assertEqual((code, self.labels[7]), (2, {"P2", "queued"}), out)
                self.say("grades", "7", "--body", "- [ ] The list is there in a second. *Proved by: a unit test*")
                self.assertEqual((self.say("start", "7")[1], self.labels[7]), (0, {"P2", "in-progress"}))

    def test_a_draft_that_the_owner_did_not_correct_is_no_yes_to_a_p0(self):
        self.labels[7] = {"P0", "queued"}
        self.say("grades", "7", "--body", "- [ ] No order is lost. *Proved by: a unit test*")
        self.assertEqual((self.say("start", "7")[1], self.labels[7]), (2, {"P0", "queued"}))
        self.say("grades", "7", "--body", "- [ ] No order is lost. *Proved by: a unit test*", "--approved")
        self.assertEqual((self.say("start", "7")[1], self.labels[7]), (0, {"P0", "grades-approved", "in-progress"}))

    def test_an_issue_whose_change_was_taken_out_of_main_is_open_and_queued_again_with_what_was_found(self):
        self.labels[7], self.state = {"P0", "grades-approved", "accepted"}, ("CLOSED", "COMPLETED")
        out, code = self.say("requeue", "7", "--as", "dev-1", "--body", "The cart lost an order.")
        self.assertEqual((code, self.labels[7], self.state[0]), (0, {"P0", "grades-approved", "queued"}, "OPEN"), out)
        self.assertEqual(self.comments, [(7, "**dev-1:** Back in the queue: The cart lost an order.")])

    def test_the_fix_of_a_merged_p0_opens_its_issue_and_waits_for_a_new_yes(self):
        self.labels[7], self.state = {"P0", "grades-approved", "accepted"}, ("CLOSED", "COMPLETED")
        out, code = self.say("ready", "7", "--as", "dev-1", "--body", "The cart keeps the order.")
        self.assertEqual((code, self.labels[7], self.state[0]), (0, {"P0", "grades-approved", "ready", "needs-owner"}, "OPEN"), out)
        self.assertEqual(self.say("merged", "7")[1], 2)
        self.say("accept", "7")
        self.assertEqual(self.say("merged", "7")[1], 0)

    def test_nothing_else_that_is_closed_is_made_ready(self):
        for labels, reason in (({"P1"}, "COMPLETED"), ({"P0"}, "NOT_PLANNED")):
            with self.subTest(labels):
                self.labels[7], self.state = set(labels), ("CLOSED", reason)
                self.assertEqual(self.say("ready", "7", "--as", "dev-1", "--body", "Done.")[1], 2)
                self.assertEqual((self.labels[7], self.state[0], self.comments), (labels, "CLOSED", []))

    def test_a_change_is_taken_out_while_its_fix_waits_for_the_owner_or_was_sent_back(self):
        for labels in ({"ready", "needs-owner"}, {"ready", "accepted"}, {"in-progress"}):
            with self.subTest(labels):
                self.labels[7], self.state = {"P0"} | labels, ("OPEN", "REOPENED")
                out, code = self.say("requeue", "7", "--as", "dev-1", "--body", "The cart lost an order.")
                self.assertEqual((code, self.labels[7]), (0, {"P0", "queued"}), out)

    def test_an_agent_puts_nothing_in_the_queue_that_was_not_merged(self):
        for state in (("OPEN", ""), ("OPEN", "REOPENED"), ("CLOSED", "NOT_PLANNED")):
            with self.subTest(state=state):
                self.state = state
                self.assertEqual(self.say("requeue", "7", "--as", "dev-1", "--body", "Why not.")[1], 2)
                self.assertEqual((self.labels[7], self.comments), ({"P1"}, []))

    def test_the_owners_order_to_build_in_a_row_is_on_every_issue_until_it_is_taken_back(self):
        out, _ = self.say("go", "9", "7", "--in-a-row")
        self.assertEqual(out.count("In a row: it is not begun while another one of the row is in work."), 2)
        self.assertEqual([labels & {"in-a-row", "queued"} for labels in self.labels.values()], [{"in-a-row", "queued"}] * 2)
        self.assertEqual([number for number, _ in self.comments], [9, 7])
        self.assertTrue(all("#9, #7" in body for _, body in self.comments), self.comments)      # the order that the owner named
        self.say("go", "7")      # a later go that says nothing of it leaves it
        self.assertIn("in-a-row", self.labels[7])
        self.say("go", "7", "--at-once")
        self.assertEqual(["in-a-row" in labels for labels in self.labels.values()], [False, True])
        self.say("back", "9")
        self.assertEqual(self.labels[9] & {"in-a-row", "queued"}, set())
        self.assertEqual(self.say("go", "7", "--in-a-row", "--at-once")[1], 2)
        self.labels[7] = {"P1", "in-progress"}      # "9 after 7", and 7 is in work: it is not queued again
        self.assertIn("#7 An issue: in work already.", self.say("go", "7", "9", "--in-a-row")[0])
        self.assertEqual(self.labels[7], {"P1", "in-progress", "in-a-row"})

    def test_an_order_in_a_row_does_not_hide_what_an_issue_waits_on_the_owner_for(self):
        def waits(number):
            last = [body for its, body in self.comments if its == number][-1]
            return board.facts(node(number, "An issue", self.labels[number], last))["waits_on_owner"]
        question, grades = "**dev-1:** Question: Which currencies?\n\n1. Two\n2. All", "**d9r:** Grades: this is a P0, and it waits."
        for labels, ask, kind in (({"P1", "in-progress", "needs-owner"}, question, "answer"), ({"P0", "queued", "needs-owner"}, grades, "grade")):
            for numbers in (["7", "9"], ["7"]):      # with one that waits for nothing, and with none
                with self.subTest(kind, numbers=numbers):
                    self.labels, self.comments = {7: set(labels), 9: {"P2"}}, [(7, ask)]
                    before = waits(7)
                    self.say("go", *numbers, "--in-a-row")
                    self.assertEqual((waits(7), waits(7)["for"]), (before, kind))
                    self.assertEqual(sum("In a row" in body for _, body in self.comments), 1)      # and the order is not lost
        self.labels, self.comments = {7: {"P0"}, 9: {"P2"}}, []      # a P0 that waits for its grade only from this go on
        self.say("go", "7", "9", "--in-a-row")
        self.assertEqual(waits(7)["for"], "grade")


class IssueView:
    """Stands in for board.gh where a command that writes reads its issue first."""

    def __init__(self, labels):
        self.labels = labels

    def __call__(self, *args, mutate=False, check=True):
        if mutate:      # --dry-run: the real one would say what it would run, and run nothing
            return ""
        assert args[:2] == ("issue", "view"), args
        return json.dumps({"number": int(args[2]), "title": "An issue", "body": "", "state": "OPEN", "comments": [], "url": "",
                           "labels": [{"name": name} for name in self.labels]})


TEAM = """name: factory
environment:
  command: [python, factory.py, --minutes, 240]
swarm:
  start: [lead]
  budget_tokens: 600000000
agents:
  - id: lead
    command: [claude]
    model: claude-opus-5-6
    budget_tokens: 100000000
  - &developer
    id: dev-1
    command: [claude, --careful]
    model: claude-sonnet-5-6
    budget_tokens: 150000000
  - {<<: *developer, id: dev-2}
  - id: tester-1
"""


class TeamStatus(Commands):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.folder.name).resolve() / "shop"
        self.root.mkdir()
        self.was = running.RUNS, running.project, running.alive, running.uncounted
        running.RUNS, running.project = self.root.parent / "runs", lambda: self.root
        running.uncounted = lambda folder: False      # where the time went has its own tests: test_timings.py

    def tearDown(self):
        running.RUNS, running.project, running.alive, running.uncounted = self.was
        self.folder.cleanup()

    def team(self, name="factory", text=TEAM):
        (self.root / "team" / name).mkdir(parents=True)
        (self.root / "team" / name / "team.yaml").write_text(text, encoding="utf-8")

    def run_of_the_team(self, name, events, alive=True, status=None):
        folder = running.RUNS / name
        folder.mkdir(parents=True)
        (folder / "project.json").write_text(json.dumps({"path": str(self.root)}), encoding="utf-8")
        (folder / "harness.pid").write_text("4242", encoding="utf-8")
        (folder / "status.json").write_text(json.dumps(status or {}), encoding="utf-8")
        db = sqlite3.connect(folder / "events.db")
        db.execute("pragma synchronous = off")      # as in test_timings.py
        db.execute("create table events (id integer primary key, ts real, agent text, type text, data text)")
        db.executemany("insert into events (ts, agent, type, data) values (?, ?, ?, ?)", events)
        db.commit()
        db.close()
        running.alive = lambda pid: alive
        return folder

    def test_nothing_to_show(self):
        doc, code = self.json("status", "--json", team=True)
        self.assertEqual((doc, code), ({"schema": 2, "command": "team status", "result": "ok", "teams": [], "at_work": False, "run": None}, 0))
        self.assertEqual(self.d9r("status", team=True)[0], "The team is not at work: nothing is running for this project.\n")

    def test_the_teams_and_who_is_in_each(self):
        self.team()
        if running.parsed(self.root / "team" / "factory" / "team.yaml") is None:
            self.skipTest("neither this Python nor the engine's is here to read YAML")
        doc, _ = self.json("status", "--json", team=True)
        self.assertEqual(doc["teams"], [{"name": "factory", "limits": {"tokens": 600000000, "minutes": 240}, "agents": [
            {"name": "lead", "program": "claude", "model": "claude-opus-5-6", "tokens": 100000000},
            {"name": "dev-1", "program": "claude --careful", "model": "claude-sonnet-5-6", "tokens": 150000000},
            {"name": "dev-2", "program": "claude --careful", "model": "claude-sonnet-5-6", "tokens": 150000000},
            {"name": "tester-1", "program": None, "model": None, "tokens": None}]}])

    def test_a_team_file_that_cannot_be_read_as_yaml_still_answers(self):
        self.team(text="agents:\n  - id: lead\n    model: [claude\n  - id: dev-1\n")
        self.team("silent", text="name: silent\n")
        was, running.parsed = running.parsed, lambda path: None      # as when neither this Python nor the engine reads YAML
        try:
            doc, code = self.json("status", "--json", team=True)
        finally:
            running.parsed = was
        self.assertEqual((doc["teams"], code), ([
            {"name": "factory", "limits": {"tokens": None, "minutes": None}, "agents": [
                {"name": "lead", "program": None, "model": None, "tokens": None},
                {"name": "dev-1", "program": None, "model": None, "tokens": None}]},
            {"name": "silent", "limits": {"tokens": None, "minutes": None}, "agents": []}], 0))
        self.assertIsNone(running.parsed(self.root / "team" / "factory" / "team.yaml"))      # the real one, on a broken file

    def test_the_watcher_names_what_waits_for_the_orchestrator_until_it_is_known(self):
        now = [time.time()]      # no time passes but what the watcher sleeps
        for name, value in (("time", lambda: now[0]), ("sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))):
            patch = mock.patch.object(time, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.run_of_the_team("run-a1", [(now[0] - 600, None, "run_start", None), (now[0], "lead", "turn_end", None)])
        said = [{"createdAt": running.stamp(now[0] - 9000), "body": "**lead:** The report of the last shift."}]
        issues = {4: ("Faster first page", "queued", "It is slow."), 20: ("The team's log", "team-log", ""),
                  5: ("Dark colours", "queued", "## Done when\n\n- [ ] The page is dark at night. *Proved by: the owner*")}

        def gh(*cmd, **_):
            if cmd[2] == "view":
                return 0, json.dumps({"comments": said if int(cmd[3]) == 20 else []})
            return 0, json.dumps([{"number": number, "title": title, "body": body} for number, (title, label, body) in issues.items()
                                  if label == cmd[cmd.index("--label") + 1]])

        def watch(*known):
            return self.d9r("watch", "--minutes", "3", *known, team=True)[0][9:].strip()

        nothing = "WATCH PERIOD OVER: run-a1 is still running"
        with mock.patch.object(running, "run", gh):
            self.assertEqual(watch(), "NO DONE WHEN: #4 Faster first page")
            self.assertEqual(watch("--known-no-done-when", "4"), nothing)
            said.append({"createdAt": running.stamp(now[0]), "body": "**lead:** The plan: first #5, by dev-1."})
            self.assertEqual(watch("--known-no-done-when", "4"), "PLAN: #20 The team's log")
            self.assertEqual(watch("--known-no-done-when", "4", "--known-plan", "20"), nothing)
            issues[4] = ("Faster first page", "needs-owner", "It is slow.")      # what is known of it is other news than this
            self.assertEqual(watch("--known-no-done-when", "4", "--known-plan", "4,20"), "NEEDS OWNER: #4 Faster first page")
            self.assertEqual(watch("--known", "4", "--known-plan", "20"), nothing)
            issues[4] = ("Faster first page", "queued", "It is slow.")
            self.assertEqual(watch("--known", "4", "--known-plan", "20"), "NO DONE WHEN: #4 Faster first page")

    def test_an_issue_that_waits_on_the_owner_a_second_time_is_named_again(self):
        waits, slow, quiet = (0, json.dumps([{"number": 7, "title": "A cart"}])), (1, "HTTP 502"), (0, "[]")
        for what, answers, named in (("answered, and asked again", [waits, quiet, waits], [7]), ("GitHub did not answer", [waits, slow, waits], [])):
            with self.subTest(what):
                known, looks = {7}, iter(answers)
                with mock.patch.object(running, "run", lambda *_, **__: next(looks)):
                    for answer in answers:
                        try:
                            found = running.labelled("needs-owner", known)
                        except OSError:
                            found = []
                self.assertEqual([issue["number"] for issue in found], named)

    def test_a_team_at_work(self):
        self.team()
        t = time.time()
        clock = mock.patch.object(time, "time", lambda: t)      # seconds are compared here, and a busy machine may take some
        clock.start()
        self.addCleanup(clock.stop)
        self.run_of_the_team("run-a1", [
            (t - 3600, None, "run_start", None),
            (t - 3000, "lead", "turn_end", json.dumps({"tokens": 1840000})),
            (t - 1800, "dev-1", "turn_failed", None),
            (t - 600, "dev-1", "turn_end", json.dumps({"tokens": 3000000})),
            (t - 500, "dev-1", "turn_end", json.dumps({"tokens": 3360000})),      # the total so far, as the engine writes it
            (t - 60, None, "environment_state", json.dumps({"state": {"minutes_left": 154}})),
        ], status={"lead": {"state": "idle"}, "dev-1": {"state": "working"}, "dev-2": {"state": "asleep"}})
        doc, code = self.json("status", "--json", team=True)
        run = doc["run"]
        self.assertEqual((doc["at_work"], code, sorted(run)), (True, 0, sorted(
            ["name", "state", "being_stopped", "started_at", "last_sign_at", "minutes_left", "tokens", "agents", "trouble"])))
        self.assertEqual((run["name"], run["state"], run["minutes_left"], run["tokens"]), ("run-a1", "running", 154, 5200000))
        self.assertEqual((run["started_at"], run["last_sign_at"]), (running.stamp(t - 3600), running.stamp(t - 60)))
        self.assertRegex(run["started_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(run["agents"], [
            {"name": "lead", "state": "idle", "turns": 1, "tokens": 1840000, "last_seen_at": running.stamp(t - 3000)},
            {"name": "dev-1", "state": "working", "turns": 2, "tokens": 3360000, "last_seen_at": running.stamp(t - 500)},
            {"name": "dev-2", "state": "asleep", "turns": 0, "tokens": 0, "last_seen_at": None}])
        self.assertEqual(run["trouble"], [{"at": running.stamp(t - 1800), "agent": "dev-1", "what": "turn_failed"}])
        out, _ = self.d9r("status", team=True)
        lines = out.splitlines()
        self.assertEqual(lines[0], "The team is at work: run-a1, started 60 min ago, last sign of life 60 s ago. 154 minutes left.")
        self.assertEqual(lines[1:4], ["  agent        state      turns    tokens  last seen",
                                      "  lead         idle           1      1.8M  50 min ago",
                                      "  dev-1        working        2      3.4M  8 min ago"])
        self.assertEqual(lines[4], "  dev-2        asleep         0      0.0M  never woken")
        self.assertRegex(lines[5], r"^  in all 5\.2M tokens used so far\. Trouble: \d\d:\d\d dev-1: turn_failed$")

    def test_the_tokens_are_what_the_engines_record_says(self):
        t = time.time()
        events = [(t - 900 + at, agent, "turn_end", json.dumps({"tokens": tokens})) for at, (agent, tokens) in enumerate(
            [("lead", 300000), ("dev-1", 1000000), ("lead", 800000), ("dev-1", 2900000)])]
        agents = {"lead": {"state": "idle"}, "dev-1": {"state": "working"}, "dev-2": {"state": "asleep"}}
        record = {"lead": {"tokens": 800000}, "dev-1": {"tokens": 3300000}, "dev-2": {"tokens": 0}}     # dev-1 is in a turn
        for name, ending, alive in (("running", [], True), ("ended", [(t - 10, None, "run_done", "{}")], True), ("dead", [], False)):
            for saved, used in ((record, [800000, 3300000, 0]), (None, [800000, 2900000, 0])):      # without it, the last total said
                with self.subTest(name, saved=bool(saved)):
                    folder = self.run_of_the_team(f"{name}-{bool(saved)}", events + ending, alive=alive, status=agents)
                    if saved:
                        (folder / "state.json").write_text(json.dumps({"agents": saved}), encoding="utf-8")
                    run = running.run_facts(folder, name)
                    self.assertEqual(([agent["tokens"] for agent in run["agents"]], run["tokens"]), (used, sum(used)))

    def test_a_run_that_ended_and_one_that_died_have_the_same_fields(self):
        t = time.time()
        fields = sorted(["name", "state", "being_stopped", "started_at", "last_sign_at", "minutes_left", "tokens", "agents", "trouble"])
        folder = self.run_of_the_team("run-b2", [(t - 7200, None, "run_start", None),
                                                 (t - 7000, "lead", "turn_end", json.dumps({"tokens": 500})),
                                                 (t - 6000, None, "run_done", "{}")], status={"lead": {"state": "done"}})
        os.utime(folder / "events.db", (t - 6000, t - 6000))
        doc, _ = self.json("status", "--json", team=True)
        self.assertEqual((doc["at_work"], sorted(doc["run"]), doc["run"]["state"], doc["run"]["minutes_left"]), (False, fields, "ended", None))
        self.assertEqual((doc["run"]["last_sign_at"], doc["run"]["tokens"], doc["run"]["agents"][0]["state"]),
                         (running.stamp(t - 6000), 500, "done"))
        self.assertEqual(self.d9r("status", team=True)[0], "The team is not at work: nothing is running for this project.\n"
                                                           "Its last run, run-b2, finished 100 min ago.\n")
        self.run_of_the_team("run-c3", [(t - 300, None, "run_start", None)], alive=False)
        doc, _ = self.json("status", "--json", team=True)
        self.assertEqual((doc["at_work"], sorted(doc["run"]), doc["run"]["name"], doc["run"]["state"]), (False, fields, "run-c3", "dead"))
        self.assertIn("Its last run, run-c3, stopped without ending, 0 min ago: `d9r team revive` brings it back", self.d9r("status", team=True)[0])

    def test_a_run_that_is_being_stopped_is_told_from_one_that_died(self):
        folder = self.run_of_the_team("run-d4", [(time.time() - 300, None, "run_start", None)])
        for alive, how in ((True, "running"), (False, "dead")):
            with self.subTest(how):
                running.alive = lambda pid: alive
                with timings.alone(folder / "stop.lock"):
                    doc, _ = self.json("status", "--json", team=True)
                    self.assertIn("is being stopped just now", self.d9r("status", team=True)[0])
                self.assertEqual((doc["run"]["state"], doc["run"]["being_stopped"], doc["at_work"]), (how, True, alive))
                self.assertFalse(self.json("status", "--json", team=True)[0]["run"]["being_stopped"])

    def test_a_refusal(self):
        def nowhere():
            raise running.Refused("This folder is not in a git repo: there is no project here.")
        running.project = nowhere
        doc, code = self.json("status", "--json", team=True)
        self.assertEqual((doc, code), ({"schema": 2, "command": "team status", "result": "refused",
                                        "message": "This folder is not in a git repo: there is no project here."}, 2))
        self.assertEqual(self.d9r("status", team=True), ("Refused: This folder is not in a git repo: there is no project here.\n", 2))

    def test_a_failure(self):
        was, running.runs = running.runs, lambda root: (_ for _ in ()).throw(PermissionError("the runs cannot be read"))
        try:
            doc, code = self.json("status", "--json", team=True)
        finally:
            running.runs = was
        self.assertEqual((doc, code), ({"schema": 2, "command": "team status", "result": "failed",
                                        "message": "PermissionError: the runs cannot be read"}, 1))
        doc, code = self.json("status", "--json", "--sideways", team=True)
        self.assertEqual((doc["result"], doc["command"], code), ("failed", "team status", 2))


if __name__ == "__main__":
    unittest.main()
