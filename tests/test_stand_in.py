"""`python` on a machine that has only `python3`: d9r gives one to what it starts, and to nothing else."""
import contextlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import running     # noqa: E402
import stand_in    # noqa: E402

PAGE = """# How this project works

## Check it

| Level | Command | It takes |
|---|---|---|
| **Smoke test** | `python -c "import sys; print(sys.argv[1:])" "a b" '$c'` | 1 second |
"""


@unittest.skipIf(os.name == "nt", "Windows has a `python`")
class OnlyPython3(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = pathlib.Path(folder.name).resolve()
        self.bin, self.shop = self.home / "a bin", self.home / "shop"
        self.bin.mkdir()
        for name, program in (("python3", sys.executable), ("git", shutil.which("git"))):
            (self.bin / name).symlink_to(program)
        subprocess.run(["git", "init", "-q", self.shop], check=True)
        (self.shop / "d9r.md").write_text(PAGE, encoding="utf-8")
        self.made = self.home / ".d9r" / "python" / "python"

    def check(self):
        return subprocess.run([sys.executable, ROOT / "scripts" / "d9r.py", "check", "smoke"], cwd=self.shop, capture_output=True, text=True,
                              env={"HOME": str(self.home), "PATH": str(self.bin)})

    def test_what_a_page_says_runs(self):
        for before in ("nothing is there", "it is there", "an old one is there"):
            if before.startswith("an old"):
                self.made.write_text("#!/bin/sh\nexit 9\n", encoding="utf-8")
            with self.subTest(before):
                done = self.check()
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertIn("['a b', '$c']", done.stdout)
        self.assertEqual([file.name for file in self.made.parent.iterdir()], ["python"])

    def test_a_python_that_is_there_is_the_one_that_is_used(self):
        (self.bin / "python").write_text("#!/bin/sh\necho the one of this machine\n", encoding="utf-8")
        (self.bin / "python").chmod(0o755)
        self.assertIn("the one of this machine", self.check().stdout)
        self.assertFalse(self.made.exists())

    def test_no_team_is_started_by_a_supervisor_that_has_no_python(self):
        (self.home / "runs").mkdir()
        beat = self.home / "supervisor.alive"
        with (mock.patch.object(running, "RUNS", self.home / "runs"), mock.patch.object(stand_in, "used", lambda: True)):
            running.world_has_python()      # there is no supervisor: the engine starts one, and it has what d9r has
            for where, refused in ((f"{self.bin}:/nowhere", True), (f"{self.bin}:{self.made.parent}", False)):
                if not refused:
                    self.check()
                its = subprocess.Popen([sys.executable, "-c", "print(flush=True); input()"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       env={"PATH": where, "HOME": str(self.home)})
                with its:
                    its.stdout.readline()
                    beat.write_text(json.dumps({"pid": its.pid, "url": None}), encoding="utf-8")
                    with (self.assertRaisesRegex(running.Refused, "neural-swarm down") if refused else contextlib.nullcontext()):
                        running.world_has_python()


if __name__ == "__main__":
    unittest.main()
