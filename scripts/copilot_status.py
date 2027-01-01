#!/usr/bin/env python
"""The status line of Copilot CLI: the person's own, if they have one, and then which Deliverator and which swarm engine
are installed.

`tools/install.py` makes Copilot run this, and keeps the command of the person's own line in ~/.d9r/copilot-status-line.
Claude Code needs none of it: there the plugin has a line of its own, `hooks/version.ts`."""
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OWN = pathlib.Path.home() / ".d9r" / "copilot-status-line"
ENGINE = pathlib.Path.home() / ".d9r" / "engine.json"


def own_line(session):
    """What the person's own command prints for this session, or nothing when there is none or it fails."""
    try:
        command = os.path.expandvars(OWN.read_text(encoding="utf-8").strip())
        command = re.sub(r"(^|\s)~(?=[/\\])", lambda m: m[1] + pathlib.Path.home().as_posix(), command)
        return subprocess.run(command, shell=True, input=session, capture_output=True, timeout=5).stdout.decode("utf-8", "replace").rstrip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def engine():
    """The engine as `d9r engine install` recorded it, version and commit, or nothing. `hooks/version.ts` says the same."""
    try:
        was = json.loads(ENGINE.read_text(encoding="utf-8"))
        commit = re.match(r"commit (\S+)", was.get("state") or "")
        known = [part for part in (was.get("version"), commit and commit[1]) if part]
    except (OSError, ValueError, AttributeError, TypeError):
        return ""
    return " ".join(["engine", *known]) if known else ""


def columns():
    """How wide the terminal is. The output is a pipe, so the terminal itself is asked."""
    try:
        screen = os.open("CONOUT$" if os.name == "nt" else "/dev/tty", os.O_RDWR)
        try:
            return os.get_terminal_size(screen).columns
        finally:
            os.close(screen)
    except OSError:
        return 80


def joined(own, mine, wide):
    """Both on one line when they fit, else mine on a line of its own. An emoji takes two places: counted as such."""
    if not own:
        return mine
    last = re.sub(r"\033\[[0-9;]*m", "", own.split("\n")[-1])
    taken = sum(2 if ord(c) > 0x2600 else 1 for c in last) + 3 + len(mine) + 6
    return own + (" \033[2m│\033[0m " if taken <= wide else "\n") + mine


if __name__ == "__main__":
    version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    mine = " · ".join(part for part in (f"d9r {version}", engine()) if part)
    sys.stdout.buffer.write((joined(own_line(sys.stdin.buffer.read()), mine, columns()) + "\n").encode("utf-8"))
