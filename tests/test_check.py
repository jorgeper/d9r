"""What `d9r check` runs, times, writes and tells the owner, and when a page or a team is said to be behind, and no team is started.

    python -m unittest discover tests

No test calls GitHub: what would be read or written there is caught here. Each project is a folder made for the test.
"""
import contextlib
import hashlib
import io
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import board      # noqa: E402
import check      # noqa: E402
import project    # noqa: E402
import python_here    # noqa: E402, F401
import running    # noqa: E402
import team       # noqa: E402
import together   # noqa: E402
from test_factory import load    # noqa: E402

TYPES = [folder.name for folder in project.types()]
PAGE = """# How this project works

## Run it
| Command | It takes |
|---|---|
| `no level of test` | forever |

## Check it
| Level | Command | It takes |
|---|---|---|
| **Unit tests** | `python -c "import sys; print(sys.argv[1:])" <the test files>` | not measured yet |
| **Smoke test** | `python -c "print('one')"`, then `python -c "print('two')"` | a guess |
| **Full test** | `python -c "raise SystemExit(3)"`, then `python -c "print('never')"` | none |
"""


class Project(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = pathlib.Path(home.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.addCleanup(os.chdir, os.getcwd())      # the last one added is the first one done: out of the folder, then it goes
        os.chdir(self.root)
        self.page(PAGE)
        self.came_from(together.NotKnown("no GitHub here"))

    def came_from(self, files):
        """What GitHub has of the version both came from: {place: text}, or why it cannot be had."""
        def before(place, version):
            if isinstance(files, Exception):
                raise files
            return files[place].encode("utf-8") if place in files else None
        patch = mock.patch.object(together, "before", before)
        patch.start()
        self.addCleanup(patch.stop)

    def page(self, text):
        (self.root / "d9r.md").write_bytes(text.encode("utf-8"))

    def run_it(self, command, *argv):
        """(what the command printed, its exit code)"""
        out, code = io.StringIO(), 0
        with contextlib.redirect_stdout(out):
            try:
                command.main(list(argv))
            except SystemExit as stop:
                code = stop.code
        return out.getvalue(), code or 0


class Check(Project):
    def over(self, *argv, issues=(), took=56.0, error=None):
        """The smoke test takes that long. (what was printed, the exit code, each call that writes on GitHub)"""
        wrote = []

        def gh(*args, mutate=False, check=True):
            if error:
                raise error
            if args[:2] == ("issue", "list"):
                return json.dumps(list(issues))
            if args[:2] == ("issue", "comment"):
                args = (*args[:3], pathlib.Path(args[4]).read_text(encoding="utf-8"))
            wrote.append(args)
            return "https://github.com/acme/shop/issues/31\n" if args[:2] == ("issue", "create") else ""

        with mock.patch.object(board, "gh", gh), mock.patch.object(check, "run", return_value=(True, took, b"")):
            return (*self.run_it(check, *argv), wrote)

    def test_it_runs_the_commands_of_the_page_in_their_order(self):
        with mock.patch.object(check.subprocess, "Popen", wraps=subprocess.Popen) as ran:
            out, code = self.run_it(check)
        self.assertEqual([call.args[0] for call in ran.call_args_list if isinstance(call.args[0], str)], ['python -c "print(\'one\')"', 'python -c "print(\'two\')"'])
        self.assertRegex(out, r"Smoke test passed in \d+\.\d seconds\. Its limit is 30 seconds\.")
        self.assertEqual(code, 0)

    def test_a_failure_ends_it_and_is_told(self):
        out, code = self.run_it(check, "full")
        self.assertRegex(out, r"Full test FAILED after \d+\.\d seconds\.")
        self.assertNotIn("never')", out)
        self.assertEqual(code, 1)

    def test_the_result_has_the_code_it_was_of_and_the_tests_that_failed(self):
        (self.root / "red.py").write_text("import unittest\nclass Cart(unittest.TestCase):\n    def test_total(self): self.fail('<no>')\n"
                                          "    def test_sum(self): pass\n", encoding="utf-8")
        self.page(PAGE.replace("python -c \"raise SystemExit(3)\"", "python -m unittest red"))

        def result():
            with contextlib.redirect_stderr(io.StringIO()):
                return check.RESULT.search(self.run_it(check, "full")[0]).groups()
        level, how, _, limit, code, failed = result()
        self.assertEqual((level, how, limit, failed), ("Full", "FAILED after", None, " <red.Cart.test_total>"))
        ignored = {"cwd": self.root, "check": True, "capture_output": True}
        (self.root / ".gitignore").write_text("__pycache__\n", encoding="utf-8")
        before = result()[4]
        subprocess.run(["git", "add", "-A"], **ignored)
        subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", "All"], **ignored)
        self.assertEqual(result()[4], before)      # the same files, now committed
        (self.root / "new.py").write_text("x = 1\n", encoding="utf-8")
        self.assertNotIn(result()[4], (before, code))
        self.assertIn("?? new.py", subprocess.run(["git", "status", "--short"], cwd=self.root, capture_output=True, text=True).stdout)

    def test_the_tests_that_failed_are_named_by_what_their_runner_prints(self):
        for printed, named in (
                ("FAIL: test_a (tests.test_x.X) (i=1)\nERROR: test_a (tests.test_x.X) (i=2)\nFAILED (failures=2)", ["tests.test_x.X.test_a"]),
                ("=== FAILURES ===\nFAILED tests/test_x.py::test_a[1 2] - assert 1\n", ["tests/test_x.py::test_a[1 2]"]),
                ("(pass) cart > adds\n(fail) cart > holds <b> [1.20ms]\n 1 fail", ["cart / holds (b)"]),
                ("ok 1 - adds\nnot ok 2 - holds\n", ["holds"]),
                ("\x1b[31m\u2716 holds (1.5ms)\x1b[0m\n\u2716 failing tests:\n", ["holds"]),
                ("--- FAIL: TestCart (0.00s)\nFAIL\n", ["TestCart"]),
                ("test cart::holds ... FAILED\ntest cart::adds ... ok\n", ["cart::holds"]),
                ("something broke", [])):
            with self.subTest(printed):
                self.assertEqual(check.failures(printed), named)

    def test_what_the_page_leaves_open_is_filled_in_or_asked_for(self):
        quote = '"' if os.name == "nt" else "'"
        self.assertTrue(check.commands(PAGE, "unit", ["a b.py", "c.py"])[0].endswith(f" {quote}a b.py{quote} c.py"))
        for argv in (["unit"], ["smoke", "c.py"]):
            self.assertEqual(self.run_it(check, *argv)[1], 2, argv)

    def test_a_command_that_is_prose_or_missing_is_not_run(self):
        for cell in ("TODO", "none yet", "the two above, one after the other", "`bun test` in the folder app"):
            with self.assertRaises(check.Refused, msg=cell):
                check.commands(PAGE.replace("`python -c \"print('one')\"`, then `python -c \"print('two')\"`", cell), "smoke")

    def test_the_time_is_written_into_its_cell_and_nothing_else_changes(self):
        before = PAGE.replace("\n", "\r\n")
        self.page(before)
        self.over("smoke", "--write", took=12.4)
        after = (self.root / "d9r.md").read_bytes().decode("utf-8")
        self.assertRegex(after, r"\| 12 seconds, measured \d{4}-\d\d-\d\d \|\r\n")
        self.assertEqual(re.sub(r"12 seconds, measured [\d-]+", "a guess", after), before)

    def test_over_the_limit_an_agent_puts_it_on_the_owners_list(self):
        out, code, wrote = self.over("--as", "dev-1")
        self.assertIn("WARNING", out)
        self.assertEqual(code, 0)
        (create, comment) = wrote
        self.assertEqual([create[at + 1] for at, word in enumerate(create) if word == "--label"], ["P2", board.NEEDS_OWNER])
        self.assertEqual(comment[2], "31")
        by, kind, text = board.said(comment[3])       # as `d9r waiting` reads it
        self.assertEqual((by, kind), ("dev-1", "question"))
        self.assertIn("It took 56.0 seconds, and its limit is 30.", text)

    def test_the_owners_answer_settles_it_with_the_commands_it_names(self):
        (create, comment) = self.over("--as", "dev-1")[2]
        labels = {create[at + 1] for at, word in enumerate(create) if word == "--label"}

        def gh(*args, **_):
            if args[:2] == ("issue", "view"):
                return json.dumps({"number": 31, "title": check.OVER, "state": "OPEN", "body": "", "comments": [], "labels": [{"name": name} for name in labels]})
            labels.update(args[at + 1] for at, word in enumerate(args) if word == "--add-label")
            labels.difference_update(args[at + 1] for at, word in enumerate(args) if word == "--remove-label")
            return ""

        def type_it(line):
            out = io.StringIO()
            with mock.patch.object(board, "gh", gh), mock.patch.object(sys, "argv", shlex.split(line)), contextlib.redirect_stdout(out):
                board.main()
            return out.getvalue()

        answer, go, close = re.findall(r"`(d9r [^`]+)`", comment[3])
        self.assertIn("still waits for the owner's answer: d9r answer 31", type_it(go))      # a go alone settles nothing, and says so
        self.assertIn(board.NEEDS_OWNER, labels)
        labels.discard(board.QUEUED)
        type_it(answer)
        self.assertNotIn("still waits", type_it(go))
        self.assertEqual(labels, {"P2", board.QUEUED})
        labels.update({board.NEEDS_OWNER})
        labels.discard(board.QUEUED)
        self.assertIn("closed without being built", type_it(close))      # the second way, from where the question was asked
        self.assertEqual(labels, {"P2"})

    def test_the_owner_is_told_once(self):
        out, _, wrote = self.over("--as", "dev-2", issues=[{"number": 31, "title": check.OVER}])
        self.assertEqual(wrote, [])
        self.assertIn("#31", out)

    def test_without_a_name_it_warns_here_and_writes_nothing(self):
        out, _, wrote = self.over()
        self.assertIn("WARNING", out)
        self.assertEqual(wrote, [])

    def test_when_github_does_not_answer_it_says_that_the_owner_was_not_told(self):
        out, code, _ = self.over("--as", "dev-1", error=RuntimeError("no network"))
        self.assertIn("could NOT be put on the owner's list (no network)", out)
        self.assertEqual(code, 0)

    def test_the_limit_is_the_protocols_or_the_pages_own(self):
        protocol = (ROOT / "protocol.md").read_text(encoding="utf-8")
        self.assertIn(f"**It has a limit: {check.LIMIT} seconds**", protocol)
        for line, limit in (("Smoke limit: 45 seconds", 45), ("**Smoke limit:** 1 minute", 60)):
            self.page(f"{PAGE}\n{line}\n")
            self.assertEqual(check.limit_of((self.root / "d9r.md").read_text(encoding="utf-8")), limit)
            self.assertNotIn("WARNING", self.over("--as", "dev-1", took=limit - 1.0)[0])
            self.assertIn("WARNING", self.over("--as", "dev-1", took=limit + 1.0)[0])

    def test_integration_tests_are_run_where_the_page_names_them_and_missed_nowhere(self):
        self.assertIn("This project has no integration tests on its page", self.run_it(check, "integration")[0])
        self.assertNotIn("integration", self.run_it(project)[0].lower())
        self.page(PAGE + "| **Integration tests** | `python -c \"print('whole')\"` | none |\n")
        self.assertNotIn("integration", self.run_it(project)[0].lower())      # its time was never measured, and nobody is asked for it
        self.assertRegex(self.run_it(check, "integration")[0], r"whole\s+Integration tests passed in \d+\.\d seconds\. Code: ")
        out, code, wrote = self.over("integration", "--as", "tester-1", took=3600.0)
        self.assertNotIn("WARNING", out)
        self.assertEqual((code, wrote), (0, []))


class Records(Project):
    """What a check leaves for the timings, in the git folder of the repo it was run in."""

    def kept(self):
        return check.records(self.root, 0, float("inf"))

    def test_an_agents_check_is_recorded_where_it_outlives_the_agents_folder(self):
        git = ["git", "-c", "user.name=a", "-c", "user.email=a@example.com"]
        for line in (["add", "-A"], ["commit", "-qm", "All"], ["worktree", "add", "-q", ".work/dev-3"]):
            subprocess.run([*git, *line], cwd=self.root, check=True, capture_output=True)
        os.chdir(self.root / ".work" / "dev-3")
        before = check.code_of(pathlib.Path.cwd())
        with mock.patch.object(check, "tell_owner") as told, mock.patch.object(check, "LIMIT", 0):
            self.assertEqual(self.run_it(check)[1], 0)
        told.assert_not_called()      # its folder says who it is, and only --as asks for the owner
        self.assertEqual(check.code_of(pathlib.Path.cwd()), before)
        self.assertEqual(self.run_it(check, "full", "--as", "dev-9")[1], 1)
        self.assertEqual(self.run_it(check, "--dry-run")[1], 0)      # leaves none
        self.assertEqual(subprocess.run(["git", "status", "--short"], capture_output=True, text=True).stdout, "")
        os.chdir(self.root)
        subprocess.run([*git, "worktree", "remove", ".work/dev-3"], check=True)
        smoke, full = self.kept()
        self.assertEqual([(one["level"], one["agent"], one["passed"], one["code"]) for one in (smoke, full)],
                         [("smoke", "dev-3", True, before), ("full", "dev-9", False, before)])
        self.assertLessEqual(smoke["started_at"] + smoke["seconds"], smoke["ended_at"] + 0.1)

    def test_a_check_that_is_cut_off_has_no_end(self):
        seen = []

        def cut_off(*_):
            seen.extend(self.kept())      # the beginning is there while the tests run
            raise KeyboardInterrupt
        with mock.patch.object(check, "run", cut_off), self.assertRaises(KeyboardInterrupt):
            self.run_it(check)
        self.assertEqual(seen, self.kept())
        self.assertEqual([(one["level"], one["agent"], one["ended_at"], one["passed"]) for one in seen], [("smoke", None, None, None)])

    def test_a_record_that_cannot_be_written_changes_nothing_of_the_check(self):
        (self.root / ".git" / check.RECORDS).write_text("in its place", encoding="utf-8")
        self.assertEqual([self.run_it(check)[1], self.run_it(check, "full")[1]], [0, 1])
        self.assertEqual(self.kept(), [])

    def test_a_record_that_is_half_written_harms_no_other(self):
        self.run_it(check)
        folder = self.root / ".git" / check.RECORDS
        whole, = folder.iterdir()
        begun, ended = whole.read_text(encoding="utf-8").splitlines()
        for at, text in enumerate(("", begun[:20], "[1]\n", f"{begun}\n{ended[:30]}")):
            (folder / f"{at + 1}-1.jsonl").write_text(text, encoding="utf-8")
        (folder / "notes.jsonl").write_text("x", encoding="utf-8")
        self.assertCountEqual([one["passed"] for one in self.kept()], [True, None])


class Behind(Project):
    def test_a_new_page_of_any_type_follows_the_protocol(self):
        for kind in TYPES:
            text = (project.TYPES / kind / "d9r.md").read_text(encoding="utf-8")
            self.assertEqual(set(check.levels(text)), {"unit", "smoke", "full"}, kind)
            self.assertEqual([what for what in project.behind(text) if "was not measured" not in what], [], kind)

    def test_an_older_page_is_told_what_is_behind(self):
        self.page(PAGE.replace("| It takes |\n|---|---|---|\n| **U", "| It takes | Who runs it, and when |\n|---|---|---|---|\n| **U")
                  .replace("not measured yet |", "seconds | the developer |").replace("a guess |", "5 seconds | the developer |")
                  .replace("none |", "a minute | the tester |"))
        said = self.run_it(project)[0]
        self.assertIn("a column for who runs each level", said)
        for line in ("d9r check unit <files> --write", "d9r check smoke --write", "d9r check full --write"):
            self.assertIn(line, said)

    def test_a_page_that_does_not_say_how_a_change_is_tried_is_behind_and_none_yet_says_it(self):
        def said(part):
            return [what for what in project.behind(f"{PAGE}\n## Try a change\n{part}\n## Limits\n| Page driver | elsewhere |\n")
                    if "Try a change" in what]

        (older,) = said("Start it on another port.")
        for name in project.TEST_COPY:
            self.assertIn(name, older)
        rows = [f"| **{name}** | none yet |" for name in project.TEST_COPY]
        self.assertEqual(said("\n".join(rows)), [])
        (one,) = said("\n".join([*rows[:-1], "| **Page driver** | |"]))
        self.assertIn("no row for: Page driver.", one)
        self.page(f"{PAGE}\n## Try a change\nStart it on another port.\n")
        self.assertIn("It is BEHIND the protocol: \"Try a change\" has no row for", self.run_it(project)[0])

    def test_the_rows_of_the_test_copy_are_the_protocols(self):
        protocol = project.parts_of((ROOT / "protocol.md").read_text(encoding="utf-8"))["The test copy"]
        self.assertEqual(tuple(re.findall(r"^\| \*\*(.+?)\*\*", protocol, re.M)), project.TEST_COPY)

    def test_a_page_that_was_filled_in_is_brought_up_to_its_type_by_hand_and_that_is_recorded(self):
        (self.root / "d9r.md").unlink()
        types = self.root / "types"
        (types / "plain").mkdir(parents=True)
        (types / "plain" / "d9r.md").write_text("# The type\n", encoding="utf-8")
        with mock.patch.object(project, "TYPES", types):
            self.run_it(project, "add", "plain")
            (types / "plain" / "d9r.md").write_text("# The type, and more\n", encoding="utf-8")
            self.assertRegex(self.run_it(project)[0], r"BEHIND.* d9r\.md\. .*d9r project update\n")
            self.page("# Filled in\n")
            self.assertRegex(self.run_it(project)[0], r"BEHIND.* d9r\.md, and so has this project's.*d9r:setup skill")
            self.assertIn("Left as they are", self.run_it(project, "update")[0])
            self.assertIn("BEHIND", self.run_it(project)[0])
            self.run_it(project, "update", "--carried-over")
            self.assertNotIn("BEHIND", self.run_it(project)[0])
        self.assertEqual((self.root / "d9r.md").read_text(encoding="utf-8"), "# Filled in\n")

    def test_a_team_that_is_behind_is_told_how_it_is_brought_up_to_date(self):
        references = self.root / "references"
        (references / "crew").mkdir(parents=True)
        page = references / "crew" / "HANDBOOK.md"
        page.write_text("one", encoding="utf-8")
        with mock.patch.object(team, "REFERENCES", references):
            self.run_it(team, "add", "crew")
            self.assertNotIn("BEHIND", self.run_it(team)[0])
            page.write_text("two", encoding="utf-8")
            self.assertIn("BEHIND. To bring it up to date: d9r team update crew", self.run_it(team)[0])
            (self.root / "team" / "crew" / "HANDBOOK.md").write_text("ours", encoding="utf-8")
            self.assertRegex(self.run_it(team)[0], "BEHIND. .*d9r:setup skill")
            self.assertEqual(self.run_it(team, "update", "crew")[1], 2)
            self.assertEqual(self.run_it(team, "update", "crew", "--carried-over")[1], 0)
            self.assertNotIn("BEHIND", self.run_it(team)[0])
            self.assertEqual((self.root / "team" / "crew" / "HANDBOOK.md").read_text(encoding="utf-8"), "ours")


class Together(Project):
    OLD = "# Crew\none\ntwo\nthree\nfour\nfive\n"

    def setUp(self):
        super().setUp()
        self.reference, self.copy = self.root / "references" / "crew", self.root / "team" / "crew"
        self.reference.mkdir(parents=True)
        patch = mock.patch.object(team, "REFERENCES", self.root / "references")
        patch.start()
        self.addCleanup(patch.stop)
        for name in ("HANDBOOK.md", "gone.md", "ours.md"):
            self.put(self.reference / name, self.OLD)
        self.run_it(team, "add", "crew")
        self.came_from({f"teams/crew/{name}": self.OLD for name in ("HANDBOOK.md", "gone.md", "ours.md")})

    def put(self, path, text):
        path.write_bytes(text.encode("utf-8"))

    def text(self, name):
        return (self.copy / name).read_bytes().decode("utf-8")

    def test_what_one_side_changed_is_taken_and_recorded_without_a_question(self):
        self.put(self.reference / "HANDBOOK.md", self.OLD.replace("five", "FIVE"))
        self.put(self.reference / "new.md", "new\n")
        (self.reference / "gone.md").unlink()
        self.put(self.copy / "HANDBOOK.md", self.OLD.replace("one", "ours").replace("\n", "\r\n"))
        self.put(self.copy / "ours.md", "ours\n")
        self.put(self.copy / "added.md", "added\n")
        said, code = self.run_it(team, "update", "crew")
        self.assertEqual((code, "Both changed" in said), (0, False), said)
        self.assertEqual(self.text("HANDBOOK.md"), "# Crew\r\nours\r\ntwo\r\nthree\r\nfour\r\nFIVE\r\n")
        self.assertEqual([self.text(name) for name in ("new.md", "ours.md", "added.md")], ["new\n", "ours\n", "added\n"])
        self.assertFalse((self.copy / "gone.md").exists())
        self.assertNotIn("BEHIND", self.run_it(team)[0])

    def test_where_both_changed_the_projects_words_stay_and_it_is_behind_until_that_is_settled(self):
        self.put(self.reference / "HANDBOOK.md", self.OLD.replace("one", "theirs").replace("five", "FIVE"))
        (self.reference / "gone.md").unlink()
        self.put(self.copy / "HANDBOOK.md", self.OLD.replace("one", "ours"))
        self.put(self.copy / "gone.md", "still needed here\n")
        for _ in range(2):      # a second time changes nothing more
            said, _ = self.run_it(team, "update", "crew")
            self.assertIn("    | ours\nThe new version's:\n    | theirs\n", said)
            self.assertIn("Both changed, in gone.md", said)
            self.assertEqual(self.text("HANDBOOK.md"), "# Crew\nours\ntwo\nthree\nfour\nFIVE\n")
            self.assertEqual(self.text("gone.md"), "still needed here\n")
            self.assertIn("BEHIND", self.run_it(team)[0])
        self.run_it(team, "update", "crew", "--carried-over")
        self.assertNotIn("BEHIND", self.run_it(team)[0])
        self.assertEqual(self.text("gone.md"), "still needed here\n")

    def test_the_old_versions_words_never_get_in_whatever_style_of_conflict_the_owner_has_set(self):
        self.put(self.reference / "HANDBOOK.md", self.OLD.replace("one", "theirs"))
        self.put(self.copy / "HANDBOOK.md", self.OLD.replace("one", "ours"))
        subprocess.run(["git", "config", "merge.conflictStyle", "diff3"], check=True)
        self.run_it(team, "update", "crew")
        self.assertEqual(self.text("HANDBOOK.md"), self.OLD.replace("one", "ours"))

    def test_a_team_from_between_two_releases_is_not_merged_as_if_it_came_from_the_last_one(self):
        self.came_from({f"teams/crew/{name}": self.OLD.replace("two\n", "") for name in ("HANDBOOK.md", "gone.md", "ours.md")})
        taken_out = self.OLD.replace("two\n", "")      # the project did that: against the release it looks like nothing
        self.put(self.copy / "HANDBOOK.md", taken_out)
        self.put(self.reference / "HANDBOOK.md", self.OLD.replace("five", "FIVE"))
        said, code = self.run_it(team, "update", "crew")
        self.assertEqual(code, 2, said)
        self.assertEqual(self.text("HANDBOOK.md"), taken_out)
        self.assertIn("BEHIND", self.run_it(team)[0])

    def test_a_page_from_between_two_releases_is_not_merged_as_if_it_came_from_the_last_one(self):
        (self.root / "d9r.md").unlink()
        kind = self.root / "types" / "plain"
        kind.mkdir(parents=True)
        self.put(kind / "d9r.md", self.OLD)
        taken_out = self.OLD.replace("two\n", "")
        self.came_from({"project-types/plain/d9r.md": taken_out})
        with mock.patch.object(project, "TYPES", self.root / "types"):
            self.run_it(project, "add", "plain")
            self.page(taken_out)
            self.put(kind / "d9r.md", self.OLD.replace("five", "FIVE"))
            self.assertIn("Left as they are", self.run_it(project, "update")[0])
            self.assertEqual((self.root / "d9r.md").read_bytes(), taken_out.encode())
            self.assertIn("BEHIND", self.run_it(project)[0])

    def test_a_page_is_brought_up_to_its_type_in_the_same_way(self):
        (self.root / "d9r.md").unlink()
        kind = self.root / "types" / "plain"
        kind.mkdir(parents=True)
        self.put(kind / "d9r.md", self.OLD)
        self.came_from({"project-types/plain/d9r.md": self.OLD})
        with mock.patch.object(project, "TYPES", self.root / "types"):
            self.run_it(project, "add", "plain")
            self.page(self.OLD.replace("one", "ours"))
            self.put(kind / "d9r.md", self.OLD.replace("five", "FIVE"))
            self.run_it(project, "update")
            self.assertEqual((self.root / "d9r.md").read_bytes(), b"# Crew\nours\ntwo\nthree\nfour\nFIVE\n")
            self.assertNotIn("BEHIND", self.run_it(project)[0])

    def plain(self, *names):
        """A project of a type with these files, as they were in the version both came from."""
        (self.root / "d9r.md").unlink()
        kind = self.root / "types" / "plain"
        kind.mkdir(parents=True)
        for name in names:
            self.put(kind / name, self.OLD)
        self.came_from({f"project-types/plain/{name}": self.OLD for name in names})
        patch = mock.patch.object(project, "TYPES", self.root / "types")
        patch.start()
        self.addCleanup(patch.stop)
        self.run_it(project, "add", "plain")
        return kind

    def settled_only_when_named(self, command, update, source, ours, record):
        """--carried-over, before the update named a place, after it, and after a newer version was installed."""
        def refused():
            was = record.read_bytes()
            said, code = self.run_it(command, *update, "--carried-over")
            self.assertEqual(code, 2, said)
            self.assertIn(f"Run this first: d9r {' '.join([command.__name__, *update])}.", said)
            self.assertEqual(record.read_bytes(), was)
            self.assertIn("BEHIND", self.run_it(command)[0])

        self.put(ours, self.OLD.replace("one", "ours"))
        self.put(source, self.OLD.replace("one", "theirs"))
        refused()
        self.run_it(command, *update)
        self.put(source, self.OLD.replace("one", "theirs").replace("five", "FIVE"))
        refused()
        self.assertIn("Both changed", self.run_it(command, *update)[0])
        self.assertEqual(ours.read_bytes().decode(), self.OLD.replace("one", "ours").replace("five", "FIVE"))
        self.put(ours, self.OLD)      # settled by going back to what it was: that is an answer too
        self.assertEqual(self.run_it(command, *update, "--carried-over")[1], 0)
        self.assertEqual(ours.read_bytes().decode(), self.OLD)
        self.assertNotIn("BEHIND", self.run_it(command)[0])
        self.assertNotIn("named", json.loads(record.read_text(encoding="utf-8")))

    def test_a_team_is_recorded_as_settled_only_for_the_version_its_places_were_named_against(self):
        self.settled_only_when_named(team, ("update", "crew"), self.reference / "HANDBOOK.md", self.copy / "HANDBOOK.md",
                                     self.copy / "reference.json")

    def test_a_page_is_recorded_as_settled_only_for_the_version_its_places_were_named_against(self):
        kind = self.plain("d9r.md")
        self.settled_only_when_named(project, ("update",), kind / "d9r.md", self.root / "d9r.md", self.root / ".d9r" / "type.json")

    def test_one_file_that_was_not_named_holds_back_the_others(self):
        kind = self.plain("d9r.md", "other.md")
        for name in ("d9r.md", "other.md"):
            self.put(self.root / name, self.OLD.replace("one", "ours"))
        self.put(kind / "d9r.md", self.OLD.replace("one", "theirs"))
        self.run_it(project, "update")
        self.put(kind / "other.md", self.OLD.replace("one", "theirs"))
        said, code = self.run_it(project, "update", "--carried-over")
        self.assertEqual((code, "both changed other.md, and" in said), (2, True), said)

    def test_a_file_of_the_type_that_was_taken_out_stays_out_and_a_new_one_comes(self):
        kind = self.plain("d9r.md", "gone.md")
        self.came_from(together.NotKnown("no GitHub here"))      # what was taken out is known without it
        (self.root / "gone.md").unlink()
        self.run_it(project, "update")
        self.assertNotIn("BEHIND: the type", self.run_it(project)[0])
        self.put(kind / "gone.md", "changed\n")
        self.put(kind / "new.md", "new\n")
        self.assertRegex(self.run_it(project)[0], r"in gone\.md, and so has this project's.*d9r:setup skill")
        said, _ = self.run_it(project, "update")
        self.assertIn("Both changed, in gone.md", said)
        self.assertIn("(this file was taken out)", said)
        self.assertEqual((self.root / "new.md").read_bytes(), b"new\n")
        self.assertIn("BEHIND: the type", self.run_it(project)[0])
        self.assertEqual(self.run_it(project, "update", "--carried-over")[1], 0)
        self.assertNotIn("BEHIND: the type", self.run_it(project)[0])
        self.assertFalse((self.root / "gone.md").exists())


class Orders(Project):
    """A team's number, as it was counted on Windows and on a Mac or Linux, and as it is now."""
    NOW = ("HANDBOOK.md", "factory.py", "tests-more.md", "tests/One.py", "tests/one-more.py")
    WINDOWS = ("factory.py", "HANDBOOK.md", "tests/one-more.py", "tests/One.py", "tests-more.md")
    MAC = ("HANDBOOK.md", "factory.py", "tests/One.py", "tests/one-more.py", "tests-more.md")

    def setUp(self):
        super().setUp()
        self.reference, self.copy = self.root / "references" / "crew", self.root / "team" / "crew"
        (self.reference / "tests").mkdir(parents=True)
        for name in self.NOW:
            (self.reference / name).write_bytes(f"{name}\n".encode())
        patch = mock.patch.object(team, "REFERENCES", self.root / "references")
        patch.start()
        self.addCleanup(patch.stop)
        self.old = {f"teams/crew/{name}": f"{name}\n" for name in self.NOW}
        self.came_from(self.old)

    def counted(self, order):
        return hashlib.sha256("".join(f"{name}{name}\n" for name in order).encode()).hexdigest()[:16]

    def copied_on(self, order):
        """A copy of the team, with the number that an older d9r wrote on that system."""
        if self.copy.exists():
            self.run_it(team, "remove", "crew", "--yes")
        self.run_it(team, "add", "crew")
        record = self.copy / "reference.json"
        record.write_text(json.dumps({**json.loads(record.read_text(encoding="utf-8")), "digest": self.counted(order)}), encoding="utf-8")

    def test_the_number_is_the_same_on_every_system(self):
        self.assertEqual(len({self.counted(order) for order in (self.NOW, self.WINDOWS, self.MAC)}), 3)
        self.run_it(team, "add", "crew")
        self.assertEqual(json.loads((self.copy / "reference.json").read_text(encoding="utf-8"))["digest"], self.counted(self.NOW))

    def test_a_copy_from_either_system_still_counts_as_what_it_is(self):
        for order in (self.WINDOWS, self.MAC):
            with self.subTest(order=order):
                self.copied_on(order)
                self.assertIn("(the same as the reference)", self.run_it(team)[0])
                self.assertIsNone(team.behind(self.copy))      # what `d9r team start` asks
                said = self.run_it(team, "update", "crew")[0]
                self.assertIn("is up to date", said)
                self.assertNotIn("changed here", said)
                (self.copy / "factory.py").write_bytes(b"ours\n")
                self.assertIn("(changed here)", self.run_it(team)[0])
                self.assertEqual(self.run_it(team, "remove", "crew")[1], 2)
                self.copied_on(order)
                self.assertEqual(self.run_it(team, "remove", "crew")[1], 0)

    def test_a_copy_from_either_system_is_brought_up_to_date_as_before(self):
        for order in (self.WINDOWS, self.MAC):
            with self.subTest(order=order):
                self.copied_on(order)
                (self.reference / "HANDBOOK.md").write_bytes(b"new\n")
                self.assertIn("To bring it up to date: d9r team update crew", self.run_it(team)[0])
                (self.copy / "factory.py").write_bytes(b"ours\n")
                said, code = self.run_it(team, "update", "crew")      # finds the version both came from by its number
                self.assertEqual(code, 0, said)
                self.assertEqual([(self.copy / name).read_bytes() for name in ("HANDBOOK.md", "factory.py")], [b"new\n", b"ours\n"])
                (self.reference / "HANDBOOK.md").write_bytes(b"HANDBOOK.md\n")


class Start(Project):
    """`d9r team start` in a project with a page from a type and a team from a reference. The engine is never called."""

    def setUp(self):
        super().setUp()
        (self.root / "d9r.md").unlink()
        self.kind, self.crew = self.root / "types" / "plain", self.root / "references" / "crew"
        self.kind.mkdir(parents=True)
        self.crew.mkdir(parents=True)
        (self.kind / "d9r.md").write_text("# The type\n", encoding="utf-8")
        (self.crew / "team.yaml").write_text("agents:\n  - id: lead\nswarm:\n  budget_tokens: 5000000\n", encoding="utf-8")
        self.launched, real = [], running.run

        def run(*cmd, **how):
            if cmd[0] != running.ENGINE:
                return real(*cmd, **how)
            self.launched.append(cmd)
            return 0, "crew-1"

        for patch in (mock.patch.object(project, "TYPES", self.root / "types"), mock.patch.object(team, "REFERENCES", self.root / "references"),
                      mock.patch.multiple(running, RUNS=self.root / "runs", engine=lambda: running.ENGINE, run=run)):
            patch.start()
            self.addCleanup(patch.stop)
        self.run_it(project, "add", "plain")
        self.run_it(team, "add", "crew")

    def start(self, *flags):
        return self.run_it(running, "start", *flags)

    def refused(self, *what):
        for flags in (("--dry-run",), ("--owner-said-yes",)):
            said, code = self.start(*flags)
            self.assertEqual(code, 2, said)
            for part in (*what, "bring this project up to date", "1 agents, 5 million tokens"):
                self.assertIn(part, said)
        self.assertEqual(self.launched, [])
        return said

    def change(self, path):
        path.write_text(path.read_text(encoding="utf-8") + "# and more\n", encoding="utf-8")

    def test_a_project_that_is_up_to_date_or_changed_only_by_itself_is_started(self):
        self.assertEqual(self.start("--dry-run")[1], 0)
        self.change(self.root / "d9r.md")
        self.change(self.root / "team" / "crew" / "team.yaml")
        self.assertEqual(self.start("--dry-run")[1], 0)
        self.assertEqual(self.start("--owner-said-yes")[1], 0)
        self.assertEqual(len(self.launched), 1)

    def test_a_page_that_is_behind_its_type_is_refused_also_when_it_was_changed_here(self):
        self.change(self.kind / "d9r.md")
        self.assertNotIn("its team", self.refused("its page, d9r.md: the type has changed since, in d9r.md"))
        self.page("# Ours\n")
        self.refused("its page, d9r.md: the type has changed since, in d9r.md, and so has this project's")

    def test_a_page_that_is_behind_the_protocol_is_refused(self):
        self.page(PAGE)
        self.refused("its page, d9r.md: behind the protocol, the time of the smoke test was not measured")

    def test_only_the_team_that_would_be_started_counts(self):
        self.run_it(team, "add", "crew", "--as", "other")
        self.change(self.crew / "team.yaml")
        self.run_it(team, "update", "other")
        self.assertEqual(self.start("other", "--dry-run")[1], 0)
        said, code = self.start("crew", "--dry-run")
        self.assertEqual((code, "its team crew: the reference crew has changed since" in said, "its page" in said), (2, True, False))

    def test_the_owner_can_have_it_started_anyway_and_that_is_not_the_yes_to_the_start(self):
        self.change(self.crew / "team.yaml")
        said, code = self.start("--owner-said-anyway")
        self.assertEqual((code, "needs the owner's yes" in said, self.launched), (2, True, []))
        self.assertEqual(self.start("--owner-said-yes", "--owner-said-anyway")[1], 0)
        self.assertEqual(len(self.launched), 1)
        self.launched.clear()
        self.refused("its team crew")      # it held for that one run

    def test_a_team_that_asks_the_board_for_what_is_gone_is_not_started_anyway(self):
        (self.root / "team" / "crew" / "gate.py").write_text("import board as rules\nwho = rules.testing(mine) if rules.READY else None\n", encoding="utf-8")
        for flags in (["--dry-run"], ["--owner-said-yes", "--owner-said-anyway"]):
            said, code = self.start(*flags)
            self.assertEqual((code, "testing" in said, "READY" in said, "bring this project up to date" in said), (2, True, False, True), said)
        self.assertEqual(self.launched, [])
        (self.root / "team" / "crew" / "gate.py").write_text("import rules\nwho = rules.testing(mine)\n", encoding="utf-8")      # its own, not the board
        self.assertEqual(self.start("--dry-run")[1], 0)

    def test_a_teams_file_is_checked_with_the_limits_it_is_started_with(self):
        self.start("--owner-said-yes")
        limits = self.launched.pop()[5:]
        self.assertEqual(limits, ("--max-agents", 1, "--max-tokens", 5000000))
        file = self.crew / "team.yaml"      # a reference, which is no team of this project
        for named, checked in (((), self.root / "team" / "crew" / "team.yaml"), (("crew",), self.root / "team" / "crew" / "team.yaml"),
                               ((str(file),), file)):
            with self.subTest(named):
                said, code = self.run_it(team, "check", *named)
                self.assertEqual((code, "passes" in said), (0, True))
                self.assertEqual(self.launched.pop(), (running.ENGINE, "validate", checked, *limits))

    def test_a_file_the_engine_does_not_take_is_reported_in_its_words(self):
        with mock.patch.object(running, "run", lambda *cmd, **how: (1, "agents: Field required")):
            said, code = self.run_it(team, "check", str(self.crew / "team.yaml"))
        self.assertEqual(code, 1)
        self.assertIn("does NOT pass", said)
        self.assertIn("agents: Field required", said)


class Handbook(unittest.TestCase):
    def test_it_brings_the_levels_of_test_and_the_way_to_call_d9r(self):
        with tempfile.TemporaryDirectory() as home:
            factory = load(pathlib.Path(home))
            with mock.patch.object(factory, "PLUGIN", ROOT):
                said, failed = factory.call("dev-1", "handbook", {})
        self.assertFalse(failed)
        self.assertIn(f'python "{(ROOT / "scripts" / "d9r.py").as_posix()}" check', said.splitlines()[0])
        part = said.split("# From the protocol")[1]
        self.assertIn("## The levels of test", part)
        self.assertNotIn("## Teams and their handbooks", part)


if __name__ == "__main__":
    unittest.main()
