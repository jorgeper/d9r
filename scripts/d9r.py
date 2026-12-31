#!/usr/bin/env python
"""The d9r command. `d9r engine ...` is the swarm engine on this machine, `d9r team ...` the teams of
a project and a team at work, `d9r project ...` a project's page, `d9r where` the folder the Deliverator is in, and
everything else the board: what is written on an issue."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# Where the Deliverator is on this machine, for a team's world, which runs outside of it.
try:
    note = pathlib.Path.home() / ".d9r" / "home"
    if not note.is_file() or note.read_text(encoding="utf-8").strip() != str(HERE.parent):
        note.parent.mkdir(exist_ok=True)
        note.write_text(str(HERE.parent), encoding="utf-8")
except OSError:
    pass

first = sys.argv[1] if len(sys.argv) > 1 else ""
if first == "where":
    sys.stdout.reconfigure(encoding="utf-8")   # a folder may be named in any alphabet
    print(HERE.parent)
elif first in ("engine", "team", "project"):
    __import__(first).main(sys.argv[2:])
else:
    import board
    board.main()
