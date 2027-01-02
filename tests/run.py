"""Runs the tests, several at a time: every test file here, or only the files that are named.

    python tests/run.py                                      all of them
    python tests/run.py tests/test_check.py                  only this file, while building
    python tests/run.py --at-once 2                          fewer at a time, on a machine that is busy

A test file is found by its name, test*.py. A long one is run in parts, each in a Python of its own, since many tests go to
another folder or put a stand-in in a module. Of a part that passes nothing is shown. It exits with 0 only when every test that
was found has run, and none failed: a part that ends before its last test is a failure too, and names the test it was at.
"""
import argparse
import concurrent.futures
import math
import os
import pathlib
import re
import subprocess
import sys
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
EACH = 4                                                    # tests in a part, at most
AT_ONCE = min(8, max(2, (os.cpu_count() or 2) // 2))        # others work on the machine too
BEGUN = re.compile(r"^(\w+ \([\w.]+\)) \.\.\. (.*)", re.M)  # what unittest says before it runs a test, and how that ended
RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)


def tests_in(file):
    """Each test of a file. A file that cannot be loaded is one test, which fails."""
    def each(suite):
        for it in suite:
            yield from each(it) if isinstance(it, unittest.TestSuite) else [it]
    return list(each(unittest.TestLoader().discover(str(HERE), pattern=file)))


def run_part(file, part, parts):
    """In a Python of its own. Every so many-th test, so that slow ones that stand together are spread."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    runner = unittest.TextTestRunner(verbosity=2, descriptions=False, warnings=None if sys.warnoptions else "default")
    return 0 if runner.run(unittest.TestSuite(tests_in(file)[part::parts])).wasSuccessful() else 1


def result(file, part, parts, size):
    """(how many tests ran, how many were skipped, what to show when it failed)"""
    done = subprocess.run([sys.executable, __file__, file, "--part", str(part), str(parts)], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    said = RAN.findall(done.stdout)
    ran = int(said[-1]) if said else 0
    skipped = sum(map(int, re.findall(r"^OK \(.*?skipped=(\d+)", done.stdout, re.M)))
    if done.returncode == 0 and ran == size:
        return ran, skipped, None
    if done.returncode == 1 and said:
        return ran, skipped, done.stdout
    *before, (at, _) = BEGUN.findall(done.stdout) or [(f"{pathlib.Path(file).stem} (before_its_first_test)", "")]
    had_failed = "".join(f"{how}: {test}\n" for test, how in before if how in ("FAIL", "ERROR"))      # unittest names them at its end only
    return ran, skipped, f"{done.stdout}\n{had_failed}ERROR: {at}\nIts Python ended here, with {done.returncode}, before all {size} tests of this part had run.\n"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", help="the test files to run. Without one: all of them")
    parser.add_argument("--at-once", type=int, default=AT_ONCE, metavar="N", help=f"how many parts run at the same time, here {AT_ONCE}")
    parser.add_argument("--part", type=int, nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.part:
        return run_part(args.files[0], *args.part)
    for file in map(pathlib.Path, args.files):
        if not file.is_file() or file.resolve().parent != HERE:
            parser.error(f"{file} is no test file in {HERE.name}/")
    began = time.monotonic()
    files = {file: len(tests_in(file)) for file in dict.fromkeys(pathlib.Path(file).name for file in args.files)
             or sorted(file.name for file in HERE.glob("test*.py"))}
    empty = [file for file, size in files.items() if args.files and not size]
    if empty or not files:
        parser.error(f"there is no test in {', '.join(empty) or HERE}")
    parts = []
    for file, size in files.items():
        many = math.ceil(size / EACH)
        parts += [(file, part, many, len(range(part, size, many))) for part in range(many)]
    parts.sort(key=lambda its: its[2])      # a long file is many short parts, which fill the time at the end: they come last
    ran = skipped = failed = 0
    with concurrent.futures.ThreadPoolExecutor(max(1, args.at_once)) as pool:
        for done in concurrent.futures.as_completed([pool.submit(result, *part) for part in parts]):
            its, left_out, wrong = done.result()
            ran, skipped, failed = ran + its, skipped + left_out, failed + bool(wrong)
            if wrong:
                print(wrong, flush=True)
    print(f"Ran {ran} tests of {len(files)} files in {time.monotonic() - began:.1f}s, {args.at_once} parts at a time"
          + (f", {skipped} skipped" if skipped else ""))
    print(f"FAILED: {failed} of {len(parts)} parts" if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
