"""The made-up project of `tests/try_project.py`: the stand-ins are what runs there, and no session is started.

    python -m unittest discover tests
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import try_project

D9R = [sys.executable, str(try_project.ROOT / "scripts" / "d9r.py")]


class MadeUpProject(unittest.TestCase):
    def test_d9r_works_there_on_made_up_issues_and_reaches_nothing_else(self):
        home = tempfile.TemporaryDirectory()      # d9r writes where it is into the home folder: not into the real one
        self.addCleanup(home.cleanup)
        own = mock.patch.dict(os.environ, HOME=home.name, USERPROFILE=home.name)
        own.start()
        self.addCleanup(own.stop)
        tool = [sys.executable, try_project.__file__]
        folder = pathlib.Path(subprocess.run([*tool, "start"], capture_output=True, text=True, check=True).stdout.strip())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        env = try_project.around(folder)

        def run(*cmd):
            found = shutil.which(cmd[0], path=env["PATH"])
            return subprocess.run([found, *cmd[1:]], cwd=folder / "shop", env=env, capture_output=True, text=True, encoding="utf-8")

        for name in ("gh", "neural-swarm"):
            self.assertEqual(pathlib.Path(shutil.which(name, path=env["PATH"])).parent, folder / "bin")
        self.assertNotIn("BEHIND", run(*D9R, "project").stdout + run(*D9R, "team").stdout)
        self.assertEqual(run(*D9R, "go", "38", "43", "--owner-said-no-tester", "38").returncode, 0)
        self.assertEqual(run(*D9R, "answer", "43", "--body", "Keep it small").returncode, 0)
        by_number = {it["number"]: it for it in json.loads(run(*D9R, "board", "--json").stdout)["issues"]}
        self.assertEqual({number: (it["state"], it["tester"]) for number, it in by_number.items()}, {
            45: ("backlog", None), 43: ("queued", {"needed": True, "owner_chose": False}),
            38: ("queued", {"needed": False, "owner_chose": True})})
        self.assertEqual(by_number[43]["latest"]["text"], "Keep it small")
        self.assertIn("does not know", run("gh", "pr", "merge", "1").stderr)
        self.assertNotEqual(run("neural-swarm", "up").returncode, 0)

        name = subprocess.run([*tool, "run", str(folder)], capture_output=True, text=True, check=True).stdout.strip()
        self.assertIn("RETROSPECTIVE: offer the owner one", run(*D9R, "team", "status").stdout)
        self.assertNotIn("RETROSPECTIVE", run(*D9R, "team", "status").stdout)      # once: a no is not asked about again
        numbers = run(*D9R, "retro", "numbers", name).stdout
        for about in ("smoke limit", "smoke missed"):
            self.assertIn(f'NEEDS A RECOMMENDATION with "about": "{about}"', numbers)
        self.assertIn("it filed #46 P1", numbers)
        self.assertIn("It merged 2: #7, #8.", numbers)

        self.assertEqual(subprocess.run([*tool, "clean"], capture_output=True).returncode, 2)      # which one must be said
        with tempfile.TemporaryDirectory() as other:
            self.assertNotEqual(subprocess.run([*tool, "clean", other], capture_output=True).returncode, 0)
            self.assertTrue(pathlib.Path(other).is_dir())
        subprocess.run([*tool, "clean", str(folder)], check=True, capture_output=True)
        self.assertFalse(folder.exists())


if __name__ == "__main__":
    unittest.main()
