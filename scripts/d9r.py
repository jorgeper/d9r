#!/usr/bin/env python
"""The d9r command. `d9r engine ...` is the swarm engine on this machine, `d9r team ...` the teams of
a project and a team at work, `d9r project ...` a project's page, `d9r check ...` a level of its tests, `d9r retro ...`
what to do otherwise in a team's next run, `d9r where` the folder the Deliverator is in, and everything else the board:
what is written on an issue."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# Where the Deliverator is on this machine, for a team's world, which runs outside of it. A clone, or an agent's own copy
# of the repo, says so only when no other place is known: the teams at work stay with what is installed.
try:
    note = pathlib.Path.home() / ".d9r" / "home"
    known = note.read_text(encoding="utf-8").strip() if note.is_file() else ""
    if known != str(HERE.parent) and not ((HERE.parent / ".git").exists() and (pathlib.Path(known or "-") / "protocol.md").is_file()):
        note.parent.mkdir(exist_ok=True)
        note.write_text(str(HERE.parent), encoding="utf-8")
except OSError:
    pass

import stand_in  # noqa: E402
stand_in.on_path()

first = sys.argv[1] if len(sys.argv) > 1 else ""
if first == "where":
    sys.stdout.reconfigure(encoding="utf-8")   # a folder may be named in any alphabet
    print(HERE.parent)
elif first in ("engine", "team", "project", "check", "retro"):
    __import__(first).main(sys.argv[2:])
else:
    import board
    board.main()
