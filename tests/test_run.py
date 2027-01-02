"""tests/run.py: it finds the test files, runs only those that are named, and a failure is never lost.

It runs here as a copy, in a folder with made-up test files.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import check    # noqa: E402

GREEN = "import unittest\nclass {name}(unittest.TestCase):\n" + "".join(f"    def test_{n}(self): pass\n" for n in range(6))


class Run(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = pathlib.Path(home.name).resolve()
        (self.root / "tests").mkdir()
        shutil.copy(HERE / "run.py", self.root / "tests")
        self.file("test_cart.py", GREEN.format(name="Cart"))

    def file(self, name, text):
        (self.root / "tests" / name).write_text(text, encoding="utf-8")

    def run_it(self, *args):
        """(what it printed, its exit code, the failed tests as d9r check names them)"""
        done = subprocess.run([sys.executable, "tests/run.py", *args], cwd=self.root, capture_output=True, encoding="utf-8")
        return done.stdout + done.stderr, done.returncode, check.failures(done.stdout)

    def test_every_test_file_is_found_and_only_the_named_ones_are_run(self):
        self.file("test_new.py", GREEN.format(name="New"))
        self.file("made_up.py", "raise SystemExit('this is no test')")
        for named, said in (((), "Ran 12 tests of 2 files"), (("tests/test_new.py",), "Ran 6 tests of 1 files")):
            out, code, _ = self.run_it(*named)
            self.assertIn(said, out)
            self.assertEqual(code, 0, out)

    def test_a_test_that_fails_is_named(self):
        self.file("test_sum.py", "import unittest\nclass Sum(unittest.TestCase):\n    def test_total(self):\n        with self.subTest(n=1): self.fail('\u2716')\n"
                                 "    def test_broken(self): 1 / 0\n    def test_fine(self): pass\n")
        out, code, failed = self.run_it()
        self.assertEqual((code, sorted(failed)), (1, ["test_sum.Sum.test_broken", "test_sum.Sum.test_total"]), out)
        self.assertIn("Ran 9 tests", out)
        self.assertIn("ZeroDivisionError", out)

    def test_a_python_that_dies_is_a_failure_whatever_it_ends_with(self):
        for number in (0, 1, 3):
            with self.subTest(number):
                self.file("test_sum.py", "import os, unittest\nclass Sum(unittest.TestCase):\n    def test_a(self): self.fail()\n"
                                         f"    def test_b(self): os._exit({number})\n    def test_c(self): pass\n")
                out, code, failed = self.run_it()
                self.assertEqual((code, failed), (1, ["test_sum.Sum.test_a", "test_sum.Sum.test_b"]), out)

    def test_a_file_that_cannot_be_loaded_is_a_failure(self):
        self.file("test_sum.py", "import not_there\n")
        out, code, failed = self.run_it()
        self.assertEqual((code, failed), (1, ["unittest.loader._FailedTest.test_sum"]), out)

    def test_a_file_without_a_test_or_that_is_not_there_is_refused(self):
        self.file("test_empty.py", "")
        for name in ("tests/test_empty.py", "tests/test_gone.py"):
            self.assertEqual(self.run_it(name)[1], 2, name)


if __name__ == "__main__":
    unittest.main()
