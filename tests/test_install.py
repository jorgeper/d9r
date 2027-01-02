"""tools/install.py, against a made-up clone and made-up programs: nothing on this machine is installed or read.

    python -m unittest discover tests
"""
import contextlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import install    # noqa: E402


class Programs:
    """Claude Code and Copilot CLI, as far as install.py speaks to them."""

    def __init__(self, missing=(), broken=(), own=None):
        self.missing, self.broken, self.own, self.has, self.said = missing, broken, own, {}, []

    def run(self, program, _, *step):
        if program in self.missing:
            return None
        if step[0] == "list":
            found = [{"id": "d9r@deliverator", "name": "d9r", "marketplace": "deliverator", "scope": "user", "version": self.has[program]}] if program in self.has else []
            if self.own and program == "claude":
                found.append({"id": "d9r@deliverator", "scope": "local", "version": self.own, "projectPath": "/work/shop"})
            return True, json.dumps(found)
        if step == ("marketplace", "list"):
            return True, "deliverator" if program in self.has else ""
        self.said.append((program, *step))
        if program in self.broken:
            return False, "it did not work"
        if step[0] == "install":
            source = json.loads((install.folder() / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))["plugins"][0]["source"]
            with tempfile.TemporaryDirectory() as copy:  # what the programs do with a git address and a commit
                subprocess.run(["git", "clone", "-q", "--no-checkout", source["url"], copy], check=True, capture_output=True)
                subprocess.run(["git", "-C", copy, "checkout", "-q", source["sha"]], check=True, capture_output=True)
                self.files = sorted(f.name for f in pathlib.Path(copy).iterdir() if f.name != ".git")
                self.has[program] = json.loads((pathlib.Path(copy) / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        if step[0] == "uninstall":
            self.has.pop(program)
        return True, ""


def git(clone, *args):
    subprocess.run(["git", "-C", clone, "-c", "user.name=Ana", "-c", "user.email=ana@example.com", *args], check=True, capture_output=True)


class Install(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """The clone is made once, and each test gets a copy of it."""
        room = tempfile.TemporaryDirectory()
        cls.addClassCleanup(room.cleanup)
        cls.made = pathlib.Path(room.name) / "clone"
        (cls.made / ".claude-plugin").mkdir(parents=True)
        git(cls.made, "init", "-q", "-b", "main")
        for version in ("1.0.0", "1.1.0"):
            (cls.made / ".claude-plugin/plugin.json").write_text(json.dumps({"version": version}), encoding="utf-8")
            git(cls.made, "add", "-A")
            git(cls.made, "commit", "-q", "-m", f"Work on {version}")
            git(cls.made, "tag", f"v{version}")

    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.clone, self.home = pathlib.Path(room.name) / "clone", pathlib.Path(room.name) / "home"
        shutil.copytree(self.made, self.clone)
        self.copilot = pathlib.Path(room.name) / "copilot"
        # A copy: patch.dict would put the real one back value by value, and on Windows that loses each empty value.
        patch = mock.patch.object(install.os, "environ", {**os.environ, "COPILOT_HOME": str(self.copilot)})
        patch.start()
        self.addCleanup(patch.stop)
        for name, value in (("ROOT", self.clone), ("HOME", self.home)):
            patch = mock.patch.object(install, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def do(self, programs, *args):
        out = io.StringIO()
        with mock.patch.object(install, "run", programs.run), contextlib.redirect_stdout(out):
            install.main(list(args))
        return out.getvalue()

    def test_a_version_goes_into_both_and_back_brings_the_one_before(self):
        both = Programs()
        self.do(both, "1.0.0")
        self.assertEqual(both.has, {"claude": "1.0.0", "copilot": "1.0.0"})
        self.do(both, "main")
        self.assertEqual(both.has, {"claude": "1.1.0", "copilot": "1.1.0"})
        self.do(both, "main")  # once more changes nothing about what was there before
        self.do(both, "back")
        self.assertEqual(both.has, {"claude": "1.0.0", "copilot": "1.0.0"})

    def test_the_prompt_is_told_a_release_main_or_the_commit(self):
        def told(what):
            self.do(Programs(), what)
            return install.record()["now"]["shown"]

        self.assertEqual(told("main"), "1.1.0")  # the release is what is on main
        for work in ("one", "two"):
            git(self.clone, "commit", "-q", "--allow-empty", "-m", work)
        self.assertEqual(told("main"), "main")
        self.assertEqual(told("1.0.0"), "1.0.0")
        told("main~1")
        now = install.record()["now"]
        self.assertEqual(now["shown"], now["commit"])

    def test_what_is_not_committed_is_never_installed(self):
        (self.clone / "half-done.md").write_text("half done", encoding="utf-8")
        both = Programs()
        self.do(both, "main")
        self.assertEqual(both.files, [".claude-plugin"])

    def test_a_dry_run_changes_nothing(self):
        both = Programs()
        self.assertIn("1.1.0", self.do(both, "main", "--dry-run"))
        self.assertEqual((both.said, self.home.exists()), ([], False))

    def test_a_program_that_is_not_there_is_left_out(self):
        one = Programs(missing=("copilot",))
        self.do(one, "main")
        self.assertEqual(one.has, {"claude": "1.1.0"})
        self.assertIn("Copilot CLI: not on this machine", self.do(one))

    def test_a_failure_is_said_and_the_other_program_goes_on(self):
        both = Programs(broken=("claude",))
        out = io.StringIO()
        with self.assertRaises(SystemExit) as end, mock.patch.object(install, "run", both.run), contextlib.redirect_stdout(out):
            install.main(["main"])
        self.assertEqual((end.exception.code, both.has), (1, {"copilot": "1.1.0"}))
        self.assertIn("it did not work", out.getvalue())

    def test_the_persons_own_status_line_is_kept_and_comes_back(self):
        page = self.copilot / "settings.json"
        script = self.copilot / "installed-plugins/deliverator/d9r/scripts/copilot_status.py"
        script.parent.mkdir(parents=True)
        self.home.mkdir()
        for before in ({"statusLine": {"type": "command", "command": "python own.py", "padding": 1}, "theme": "dark"}, {"theme": "dark"}):
            page.write_text(json.dumps(before), encoding="utf-8")
            script.touch()
            for _ in range(2):  # a second install does not take ours for the person's own
                install.status_line()
                now = json.loads(page.read_text(encoding="utf-8"))
                self.assertIn("copilot_status.py", now["statusLine"]["command"])
                self.assertEqual(now["theme"], "dark")
            script.unlink()  # back to a version that has none
            install.status_line()
            self.assertEqual(json.loads(page.read_text(encoding="utf-8")), before)

    def test_the_status_line_is_started_by_a_python_that_is_there(self):
        script = self.copilot / "installed-plugins/deliverator/d9r/scripts/copilot_status.py"
        script.parent.mkdir(parents=True)
        script.touch()
        self.home.mkdir()
        for there, python in ((("python", "python3"), "python"), (("python",), "python"), (("python3",), "python3")):
            (self.copilot / "settings.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(install.shutil, "which", lambda name: name if name in there else None):
                install.status_line()
            line = json.loads((self.copilot / "settings.json").read_text(encoding="utf-8"))["statusLine"]["command"]
            self.assertEqual(line, f'{python} "{script.as_posix()}"')

    def test_settings_that_cannot_be_read_are_left_alone(self):
        self.copilot.mkdir()
        (self.copilot / "settings.json").write_text("// by hand\n{}", encoding="utf-8")
        self.assertIn("left as it is", install.status_line())
        self.assertEqual((self.copilot / "settings.json").read_text(encoding="utf-8"), "// by hand\n{}")

    def test_an_unknown_version_is_refused(self):
        with self.assertRaises(SystemExit) as end:
            self.do(Programs(), "9.9.9")
        self.assertIn("v1.0.0, v1.1.0", str(end.exception))

    def test_a_project_with_an_install_of_its_own_is_named(self):
        both = Programs(own="0.1.0")
        self.assertIn("/work/shop has an install of its own, 0.1.0", self.do(both, "main"))
        self.assertIn("0.1.0, for /work/shop only - not the same version", self.do(both))


class Environment(unittest.TestCase):
    def test_an_empty_value_is_still_there_for_the_next_test(self):
        env = {**os.environ, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "credential.helper", "GIT_CONFIG_VALUE_0": ""}
        two = ["test_install.Install.test_settings_that_cannot_be_read_are_left_alone", "test_install.Install.test_an_unknown_version_is_refused"]
        ran = subprocess.run([sys.executable, "-m", "unittest", *two], cwd=pathlib.Path(__file__).parent, env=env, capture_output=True, text=True)
        self.assertEqual(ran.returncode, 0, ran.stderr)


if __name__ == "__main__":
    unittest.main()
