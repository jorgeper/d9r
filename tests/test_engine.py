"""What installing the swarm engine records, without installing anything.

    python -m unittest discover tests
"""
import contextlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import engine    # noqa: E402


class Engine(unittest.TestCase):
    def recorded(self, home, source):
        """What an install from there records for the prompt."""
        real = engine.run

        def run(*cmd, cwd=None):
            if cmd[0] == "git":
                return real(*cmd, cwd=cwd)
            return 0, "neural-swarms v0.2.0\n- neural-swarm" if cmd[1:] == ("tool", "list") else ""

        record = pathlib.Path(home) / ".d9r" / "engine.json"
        with mock.patch.multiple(engine, RECORD=record, run=run, uv=lambda: "uv"), contextlib.redirect_stdout(io.StringIO()):
            engine.install(types.SimpleNamespace(source=str(source)))
        was = json.loads(record.read_text(encoding="utf-8"))
        return was["shown"]

    def test_a_release_main_or_the_commit_is_recorded(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
            clone = pathlib.Path(home) / "clone"
            clone.mkdir()

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=Ana", "-c", "user.email=ana@example.com", "-c", "commit.gpgsign=false",
                                       "-c", "tag.gpgsign=false", *args], cwd=clone, check=True, capture_output=True, text=True).stdout.strip()

            git("init", "-q", "-b", "main")
            page = clone / "pyproject.toml"
            page.write_text("one", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "one")
            git("tag", "v0.1.0")
            first = git("rev-parse", "--short", "HEAD")
            self.assertEqual(self.recorded(home, clone), "main")  # a tag, but of another version
            git("tag", "-a", "v0.2.0", "-m", "0.2.0")
            self.assertEqual(self.recorded(home, clone), "0.2.0")  # on main as well
            page.write_text("two", encoding="utf-8")
            self.assertEqual(self.recorded(home, clone), first + "+")
            git("commit", "-qam", "two")
            self.assertEqual(self.recorded(home, clone), "main")
            git("checkout", "-qb", "try")
            git("commit", "-q", "--allow-empty", "-m", "three")
            self.assertEqual(self.recorded(home, clone), git("rev-parse", "--short", "HEAD"))

    def test_a_git_address_is_called_by_its_version(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(self.recorded(home, "https://github.com/ana/neural-swarms"), "0.2.0")


if __name__ == "__main__":
    unittest.main()
