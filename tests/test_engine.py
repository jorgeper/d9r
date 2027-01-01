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
        """The version and the commit that an install from there records."""
        real = engine.run

        def run(*cmd, cwd=None):
            if cmd[0] == "git":
                return real(*cmd, cwd=cwd)
            return 0, "neural-swarms v0.2.0\n- neural-swarm" if cmd[1:] == ("tool", "list") else ""

        record = pathlib.Path(home) / ".d9r" / "engine.json"
        with mock.patch.multiple(engine, RECORD=record, run=run, uv=lambda: "uv"), contextlib.redirect_stdout(io.StringIO()):
            engine.install(types.SimpleNamespace(source=str(source)))
        was = json.loads(record.read_text(encoding="utf-8"))
        return was["version"], was["commit"]

    def test_the_commit_is_recorded_only_when_it_is_no_release(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
            clone = pathlib.Path(home) / "clone"
            clone.mkdir()

            def git(*args):
                return subprocess.run(["git", "-c", "user.name=Ana", "-c", "user.email=ana@example.com", "-c", "commit.gpgsign=false",
                                       "-c", "tag.gpgsign=false", *args], cwd=clone, check=True, capture_output=True, text=True).stdout.strip()

            git("init", "-q")
            page = clone / "pyproject.toml"
            page.write_text("one", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "one")
            git("tag", "v0.1.0")
            first = git("rev-parse", "--short", "HEAD")
            self.assertEqual(self.recorded(home, clone), ("0.2.0", first))  # a tag, but of another version
            git("tag", "-a", "v0.2.0", "-m", "0.2.0")
            self.assertEqual(self.recorded(home, clone), ("0.2.0", None))
            page.write_text("two", encoding="utf-8")
            self.assertEqual(self.recorded(home, clone), ("0.2.0", first + "+"))
            git("commit", "-qam", "two")
            self.assertEqual(self.recorded(home, clone), ("0.2.0", git("rev-parse", "--short", "HEAD")))

    def test_a_git_address_has_no_commit_to_record(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(self.recorded(home, "https://github.com/ana/neural-swarms"), ("0.2.0", None))


if __name__ == "__main__":
    unittest.main()
