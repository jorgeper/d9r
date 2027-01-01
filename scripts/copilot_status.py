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
PLUGIN = pathlib.Path.home() / ".d9r" / "plugin.json"
ENGINE = pathlib.Path.home() / ".d9r" / "engine.json"


def own_line(session):
    """What the person's own command prints for this session, or nothing when there is none or it fails."""
    try:
        command = os.path.expandvars(OWN.read_text(encoding="utf-8").strip())
        command = re.sub(r"(^|\s)~(?=[/\\])", lambda m: m[1] + pathlib.Path.home().as_posix(), command)
        return subprocess.run(command, shell=True, input=session, capture_output=True, timeout=5).stdout.decode("utf-8", "replace").rstrip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def record(page):
    try:
        was = json.loads(page.read_text(encoding="utf-8"))
        return was if isinstance(was, dict) else {}
    except (OSError, ValueError):
        return {}


def installed():
    """What is installed, as its install recorded it, else by its version. `hooks/version.ts` says the same."""
    version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    now = record(PLUGIN).get("now") or {}  # of another version: this copy was installed in another way
    mine = now.get("shown") if now.get("version") == version else None
    was = record(ENGINE)
    engine = was.get("shown") or was.get("version")
    return f"🍕 d9r {mine or version}" + (f" · 🐝 engine {engine}" if engine else "")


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


def places(text):
    """How many places a text takes on the screen. An emoji takes two."""
    return sum(2 if ord(c) > 0x2600 else 1 for c in text)


def joined(own, mine, wide):
    """Both on one line when they fit, else mine on a line of its own."""
    if not own:
        return mine
    last = re.sub(r"\033\[[0-9;]*m", "", own.split("\n")[-1])
    taken = places(last) + 3 + places(mine) + 6
    return own + (" \033[2m│\033[0m " if taken <= wide else "\n") + mine


if __name__ == "__main__":
    sys.stdout.buffer.write((joined(own_line(sys.stdin.buffer.read()), installed(), columns()) + "\n").encode("utf-8"))
