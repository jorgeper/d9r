#!/usr/bin/env python
"""One level of a project's tests, run and timed. What the levels are, and the limits of two of them, is in
protocol.md, "The levels of test". The commands are the project's own, in "Check it" of its page, d9r.md.

    d9r check                       the smoke test: run it, say how long it took, warn when it is over its limit
    d9r check full                  another level: unit, smoke, integration or full
    d9r check unit tests/cart.py    what goes where the page's command says <...>
    d9r check smoke --write         also write the time into the page
    d9r check smoke --as dev-1      an agent runs it, and the owner is not there: the warning goes on the owner's
                                    list, as an issue that waits on them

--dry-run runs the tests all the same, and shows what would be written. It exits with 0 when the tests passed, also
over the limit, with 1 when they failed, and with 2 when the page names no command that can be run.

The line with the result also has the code it was of, the same for the same files however they were committed, and the tests
that failed, as far as their runner names them.

Every check but one with --dry-run also leaves a small record in the git folder of the repo, which outlives an agent's own folder:
what was checked, by whom, and how it ended. One that was cut off has no end there. The timings of a team's run are made from
these records, since the log of an agent keeps only the beginning of what was printed: scripts/timings.py.
"""
import argparse
import contextlib
import datetime
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time

PAGE, PART = "d9r.md", "Check it"
LEVELS = {"unit": "Unit tests", "smoke": "Smoke test", "integration": "Integration tests", "full": "Full test"}
LIMITS = {"smoke": 30, "integration": 120}      # seconds, where the page names no other. protocol.md says them too
OVER = "The smoke test is over its time limit"      # the title of the one issue that tells the owner
RESULT = re.compile(r"(?:\b|(?<=\\[nr]))(Unit|Smoke|Integration|Full) tests? (passed in|FAILED after) ([\d.]+) seconds\.(?: Its limit is (\d+) seconds\.)?"
                    r"(?: Code: ([0-9a-f]{12})\.)?(?: Failed:((?: <[^<>]*>)+))?")
NAMES, LONGEST = 12, 110    # of the tests that failed, in the line and in the record
RECORDS = "d9r-checks"      # in the repo's git folder, one file for each check
# How a runner names a test that failed: unittest, pytest, bun, node, vitest and jest, playwright, go, cargo, dotnet
FAILED = re.compile(r"""^\s*(?:
    (?:FAIL|ERROR):\ (?P<name>\w+)\ \((?P<where>[\w.]+)\)
    | (?:FAILED|ERROR)\ (?P<pytest>\S+::.+?)(?:\ -\ .*)?$
    | (?: \(fail\) | not\ ok\ \d+\ - | [\u2716\u00d7] | FAIL\ | \u25cf(?=.*\u203a) | \d+\)(?=\ \[.*\u203a) | ---\ FAIL: )
      \s*(?P<line>\S.*?)(?:\ [\[(][\d.]+\ ?m?s[\])])?\s*$
    | test\ (?P<cargo>\S+)\ \.\.\.\ FAILED | Failed\ (?P<dotnet>\S.*?)\ \[[^\]]*\]$ )""", re.X | re.M)
OPEN = re.compile(r"<\w[^<>]*>")                    # what a command on the page leaves open: bun test <the test file>


class Refused(Exception):
    pass


class NotThere(Refused):
    """The project has no such level yet, or its command is still to be written."""


def split(line):
    return re.split(r"(?<!\\)\|", line)


def levels(text):
    """The levels of a page's "Check it": for each its line, and the cells with its command and its time."""
    found, head, inside = {}, None, False
    for at, line in enumerate(text.splitlines()):
        if line.startswith("## "):
            inside = line[3:].strip() == PART
        if not inside or not line.startswith("|"):
            continue
        row = [cell.strip() for cell in split(line)]
        if "command" in map(str.lower, row):
            head = [cell.lower() for cell in row]
        elif head and len(row) == len(head):
            level = next((name for name in LEVELS if row[1].strip("* ").lower().startswith(name)), None)
            if level:
                takes = head.index("it takes") if "it takes" in head else None
                found[level] = {"line": at, "command": row[head.index("command")], "column": takes,
                                "takes": row[takes] if takes else ""}
    return found


def limit_of(text, level):
    """A level's limit in seconds: the page's own, or the protocol's. None for a level that has none."""
    said = re.search(rf"^\W*{level} limit\W+(\d+) *(second|minute)", text, re.I | re.M)
    return int(said.group(1)) * (60 if said.group(2).lower() == "minute" else 1) if said and level in LIMITS else LIMITS.get(level)


def commands(text, level, words=()):
    """The commands of a level, in their order, with the words where the page leaves something open."""
    name, row = LEVELS[level], levels(text).get(level)
    cell = row["command"] if row else ""
    if not cell or cell.lower().startswith("none"):
        raise NotThere(f"This project has no {name.lower()} on its page, {PAGE}, under \"{PART}\".")
    if "TODO" in cell:
        raise NotThere(f"The command of the {name.lower()} is still to be written into {PAGE}, under \"{PART}\".")
    found = [line.replace("\\|", "|") for line in re.findall(r"`([^`]+)`", cell)]
    if not found or re.sub(r"`[^`]+`|\bthen\b|\band\b|[,;.\s]", "", cell):
        raise Refused(f"What {PAGE} gives as the {name.lower()} cannot be run as it stands: {cell}\n"
                      "Its command stands there in backticks, and several in their order: `one`, then `two`")
    is_open = [line for line in found if OPEN.search(line)]
    if is_open and not words:
        raise Refused(f"The page leaves something to fill in: {is_open[0]}\nName it: d9r check {level} <the test files>")
    if words and not is_open:
        raise Refused(f"The {name.lower()} on the page takes no files: {cell}\nRun it without them, or run theirs by itself.")
    given = subprocess.list2cmdline(words) if os.name == "nt" else shlex.join(words)
    return [OPEN.sub(lambda _: given, line) for line in found]


def run(root, lines):
    """The commands one after the other, until one fails. (whether all passed, the seconds, what the last one printed)"""
    began, printed = time.monotonic(), b""
    for line in lines:
        print(f"> {line}", flush=True)
        code, printed = heard(line, root)
        if code:
            return False, time.monotonic() - began, printed
    return True, time.monotonic() - began, printed


def heard(line, root):
    """Runs a command, and keeps what it prints while it is passed on as it is. In a terminal nothing stands in between."""
    if sys.stdout.isatty():
        return subprocess.run(line, shell=True, cwd=root, stdin=subprocess.DEVNULL).returncode, b""
    kept = []

    def pass_on(pipe, to):
        while chunk := pipe.read1(65536):
            kept.append(chunk)
            if hasattr(to, "buffer"):
                to.buffer.write(chunk)
            else:
                to.write(chunk.decode("utf-8", "replace"))
            to.flush()

    going = subprocess.Popen(line, shell=True, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    readers = [threading.Thread(target=pass_on, args=pair, daemon=True) for pair in ((going.stdout, sys.stdout), (going.stderr, sys.stderr))]
    for reader in readers:
        reader.start()
    code = going.wait()
    for reader in readers:
        reader.join(5)      # a program that the test left running may hold the pipe open: that one is not waited for
    return code, b"".join(kept)


def failures(text):
    """The tests that failed, by the lines in which their runner names them."""
    found = []
    for match in FAILED.finditer(re.sub(r"\x1b\[[\d;]*m", "", text)):
        name, where = match["name"], match["where"]
        its = (where if where.split(".")[-1] == name else f"{where}.{name}") if name else next(part for part in match.groups()[2:] if part)
        if not its.endswith(":"):      # a heading, such as "failing tests:"
            found.append(" ".join(its.split()).replace(" > ", " / ").replace("<", "(").replace(">", ")")[:LONGEST])
    return list(dict.fromkeys(found))


def code_of(root):
    """What the files of the project are, as git would name them if they were committed now. None when git cannot say.
    Nothing is written into the repo: the list of files and what is new in them go into a folder that is thrown away."""
    def git(*args, **env):
        done = subprocess.run(["git", *args], cwd=root, env={**os.environ, **env}, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60, check=True)
        return done.stdout.strip()
    try:
        index, objects = (root / git("rev-parse", "--git-path", what) for what in ("index", "objects"))
        with tempfile.TemporaryDirectory() as aside:
            env = {"GIT_INDEX_FILE": str(pathlib.Path(aside) / "index"), "GIT_OBJECT_DIRECTORY": aside, "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(objects)}
            if index.is_file():
                shutil.copy2(index, env["GIT_INDEX_FILE"])
            git("add", "-A", **env)
            return git("write-tree", **env)[:12]
    except (OSError, subprocess.SubprocessError):
        return None


# The record of a check. One file for each, so that several at once never write into the same one. Its first line is written before
# the tests run and its second after them: where there is no second, the check was cut off, or goes on.

def records_of(root):
    """The folder with the records of a project, the same for all its worktrees. None when git cannot say."""
    try:
        done = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return pathlib.Path(root) / done.stdout.strip() / RECORDS


def noted(path, **fields):
    """Add a line to a record. It never stands in the way of a check: without a record, the timings go by the agent's log."""
    with contextlib.suppress(OSError):
        path.parent.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(fields) + "\n")


def records(root, begin, end):
    """The checks of a project that began between two times, in their order. What cannot be read of one is left out."""
    folder, found = records_of(root), []
    for path in folder.glob("*.jsonl") if folder else []:
        try:
            if not begin <= int(path.name.split("-")[0]) / 1000 <= end:
                continue
            first, *rest = path.read_text(encoding="utf-8").splitlines()
            one = {"ended_at": None, "passed": None, "seconds": None, "failed_tests": None, **json.loads(first)}
            for line in rest:
                with contextlib.suppress(ValueError):      # an end that is only half there is none
                    one.update(json.loads(line))
            found += [one] if {"level", "agent", "code", "pid", "started_at"} <= set(one) else []
        except (OSError, ValueError, TypeError):
            continue
    return sorted(found, key=lambda one: one["started_at"])


def in_words(seconds):
    seconds = max(1, round(seconds))
    if seconds < 90:
        return f"{seconds} second{'s' if seconds > 1 else ''}"
    return f"{seconds // 60} min {seconds % 60} s"


def write(page, level, took):
    """The time into the level's row. Everything else of the page stays as it is, its line ends too."""
    with page.open(encoding="utf-8", newline="") as handle:
        lines = handle.read().splitlines(keepends=True)
    row = levels("".join(lines))[level]
    if row["column"] is None:
        raise Refused(f"The table under \"{PART}\" in {PAGE} has no column \"It takes\": the time was not written.")
    cells = split(lines[row["line"]])
    cells[row["column"]] = f" {in_words(took)}, measured {datetime.date.today().isoformat()} "
    lines[row["line"]] = "|".join(cells)
    with page.open("w", encoding="utf-8", newline="") as handle:
        handle.write("".join(lines))


def tell_owner(name, took, limit):
    """Put it on the owner's list, once: an issue that waits on them, as protocol.md, "What waits on the owner", says."""
    import board
    opened = json.loads(board.gh("issue", "list", "--state", "open", "--limit", "500", "--json", "number,title") or "[]")
    there = next((it["number"] for it in opened if it["title"] == OVER), None)
    if there:
        return f"The owner was told before, in #{there}, which is still open."
    times = f"It took {took:.1f} seconds, and its limit is {limit}."
    url = board.new_issue(OVER, f"## What is wrong\n\n{times} Whoever builds runs it before every review and after every fix, "
                          "so each of these costs that much.\n\nMeasured by `d9r check smoke`, perhaps while others were at "
                          "work on the same machine.\n\n## What should be different\n\nThe smoke test is within its limit. "
                          "How, and in which order: the Deliverator's `protocol.md`, \"The levels of test\".\n",
                          [board.PRIORITIES[-1], board.NEEDS_OWNER])
    number = url.rsplit("/", 1)[-1] or "?"      # no address with --dry-run
    board.comment(number, f"**{name}:** {board.opening('question')} the smoke test is over its limit. {times} What should be done?\n\n"
                  f"1. Make it faster: `d9r answer {number} --body \"Make it faster\"`, which settles this question, and then "
                  f"`d9r go {number}`, which has it built.\n"
                  f"2. Give it more time: a line `Smoke limit: 45 seconds`, with the number you want, under \"{PART}\" in `{PAGE}`. "
                  f"Then `d9r close {number} --body \"It has more time now\"`.\n\n"
                  "Or say either to the orchestrator, in your own words.\n\n"
                  "Without an answer nothing stops: the team goes on, with the smoke test as slow as it is.")
    return f"It is on the owner's list: {url}" if url else "With --dry-run the owner was not told."


def check(args):
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise Refused("This folder is not in a git repo: there is no project here.")
    root = pathlib.Path(done.stdout.strip())
    page, name = root / PAGE, LEVELS[args.level]
    if not page.is_file():
        raise Refused(f"This project has no page, {PAGE}, which names its tests. /d9r:setup makes it.")
    text = page.read_text(encoding="utf-8")
    lines = commands(text, args.level, args.files)
    print(f"{name} of {root}")
    code, started, folder = code_of(root), time.time(), None if args.dry_run else records_of(root)
    record = folder and folder / f"{int(started * 1000)}-{os.getpid()}.jsonl"
    if record:      # an agent's own folder, .work/<name>, tells who it is. Only --as puts something on the owner's list
        noted(record, level=args.level, agent=args.name or (root.name if root.parent.name == ".work" else None), code=code, pid=os.getpid(), started_at=started)
    passed, took, printed = run(root, lines)
    failed = [] if passed else failures(printed.decode("utf-8", "replace"))
    if record:
        noted(record, ended_at=time.time(), passed=passed, seconds=round(took, 1), failed_tests=failed[:NAMES] or None)
    limit = limit_of(text, args.level)
    about = (f" Its limit is {limit} seconds." if limit else "") + (f" Code: {code}." if code else "")
    if not passed:
        about += " Failed:" + "".join(f" <{one}>" for one in failed[:NAMES]) if failed else ""
        print(f"{name} FAILED after {took:.1f} seconds." + about + (f" And {len(failed) - NAMES} more." if len(failed) > NAMES else ""))
        return 1
    print(f"{name} passed in {took:.1f} seconds." + about)
    if args.write and args.dry_run:
        print(f"would write into {PAGE}: {in_words(took)}")
    elif args.write:
        write(page, args.level, took)
        print(f"The time is in {PAGE}. It is not committed.")
    if limit and took > limit:
        whose = "the smoke test is over its" if args.level == "smoke" else f"the {name.lower()} are over their"
        print(f"WARNING: {whose} limit, by {took - limit:.1f} seconds. What to do is in protocol.md, \"The levels of test\".")
        if args.level != "smoke":      # the tester says it in its report
            return 0
        if not args.name:
            print("The owner has to hear this. An agent that runs it while the owner is not there adds --as <its name>.")
            return 0
        import board
        board.DRY = args.dry_run
        try:
            print(tell_owner(args.name, took, limit))
        except (RuntimeError, OSError, ValueError) as error:
            print(f"It could NOT be put on the owner's list ({error}). Tell whoever speaks with the owner.")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="d9r check", description="Run one level of the project's tests, and say how long it took.")
    parser.add_argument("level", nargs="?", choices=LEVELS, default="smoke")
    parser.add_argument("files", nargs="*", help="what goes where the page's command says <...>")
    parser.add_argument("--write", action="store_true", help=f"write the time into {PAGE}")
    parser.add_argument("--as", dest="name", help="the agent that runs it while the owner is not there: a smoke test over "
                        "its limit is then put on the owner's list")
    parser.add_argument("--dry-run", action="store_true", help="run the tests, and only show what would be written")
    try:
        sys.exit(check(parser.parse_args(argv)))
    except Refused as refusal:
        print(f"Refused: {refusal}")
        sys.exit(2)


if __name__ == "__main__":
    main()
