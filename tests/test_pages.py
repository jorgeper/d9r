"""What the pages that agents read say of testing: every rule once, and nothing of what was dropped. Starts nothing and calls nobody.

    python -m unittest discover tests
"""
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from test_factory import ROOT, TEAM, load

PAGES = [ROOT / "protocol.md", ROOT / "README.md", ROOT / "docs" / "inner-loop.md", *(ROOT / "agents").glob("*.md"), *(ROOT / "skills").rglob("*.md"),
         *(ROOT / "project-types").rglob("*.md"), *(path for path in TEAM.iterdir() if path.suffix in (".md", ".yaml", ".py"))]
# A few words of each rule, in their order, as the owner decided them in issue #99
RULES = ("decide which, how many and when", "the way its callers do", "fails without the fix", "never for a length of time", "changed on purpose is updated",
         "after three tries", "all tests but the integration tests", "only in a run the owner asked one for", "any project can have integration tests")


def text_of(page):
    return " ".join(page.read_text(encoding="utf-8").split())


class Testing(unittest.TestCase):
    def test_every_agent_of_a_team_gets_all_the_rules_and_they_are_written_once(self):
        with tempfile.TemporaryDirectory() as home:
            factory = load(pathlib.Path(home))
            with mock.patch.object(factory, "PLUGIN", ROOT):
                given = {factory.call(who, "handbook", {})[0].split("# From the protocol")[1].split("# How integration tests")[0].strip() for who in ("lead", "dev-1", "reviewer-1", "tester-1")}
        (said,) = given
        rules = re.findall(r"^(\d+)\. (.+?)(?=^\d+\. |^\*\*|^#|\n\n|\Z)", said.split("### The rules about tests")[1], re.S | re.M)
        self.assertEqual([int(number) for number, _ in rules], list(range(1, 10)))
        for words, (number, rule) in zip(RULES, rules):
            rule = " ".join(rule.split())
            self.assertIn(words.lower(), rule.lower(), number)
            self.assertEqual([page.name for page in PAGES if rule in text_of(page)], ["protocol.md"], number)

    def test_how_integration_tests_are_written_is_on_one_page_that_the_tester_and_the_skill_read(self):
        page = ROOT / "skills" / "integration-tests" / "writing.md"
        with tempfile.TemporaryDirectory() as home:
            factory = load(pathlib.Path(home))
            with mock.patch.object(factory, "PLUGIN", ROOT):
                has = {who: page.read_text(encoding="utf-8") in factory.call(who, "handbook", {})[0] for who in ("lead", "dev-1", "reviewer-1", "tester-1")}
        self.assertEqual([who for who in has if has[who]], ["tester-1"])
        self.assertIn("writing.md", (page.parent / "SKILL.md").read_text(encoding="utf-8"))

    def test_a_team_has_one_tester_who_works_after_the_last_merge(self):
        self.assertEqual(re.findall(r"\bid: (tester-\d)", (TEAM / "team.yaml").read_text(encoding="utf-8")), ["tester-1"])
        handbook = (TEAM / "HANDBOOK.md").read_text(encoding="utf-8")
        self.assertIn("## The end of a run", handbook)
        self.assertNotIn("tester-2", handbook)

    def test_the_handbook_says_when_each_tool_of_the_team_is_used(self):
        with tempfile.TemporaryDirectory() as home:
            tools = [tool["name"] for tool in load(pathlib.Path(home)).TOOLS]
        handbook = (TEAM / "HANDBOOK.md").read_text(encoding="utf-8")
        self.assertEqual([tool for tool in (*tools, "takes_out") if f"`{tool}`" not in handbook], [])

    def test_nothing_is_left_of_a_tester_for_one_issue(self):
        self.assertFalse((ROOT / "skills" / "tester").exists())
        for page in PAGES:
            for gone in ("d9r:tester", "d9r tester", "no-tester", "needs-test", "test-passed", "owner-chose", "Which changes get a tester"):
                self.assertFalse(gone in text_of(page), f"{page.relative_to(ROOT)}: {gone}")


if __name__ == "__main__":
    unittest.main()
