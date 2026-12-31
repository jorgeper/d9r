#!/usr/bin/env python
"""Tells an agent in Copilot CLI where the d9r command is, when its session starts.

Claude Code puts a plugin's bin/ on the PATH, and Copilot CLI does not. `hooks.json` runs this there, and only there:
Claude Code reads hooks/hooks.json. What is printed is added to what the agent knows."""
import json
import os
import pathlib

BIN = pathlib.Path(__file__).resolve().parent.parent / "bin"


def words(windows=os.name == "nt"):
    command = f'& "{BIN / "d9r.cmd"}"' if windows else f'"{BIN / "d9r"}"'
    return ("The Deliverator (the plugin d9r) is here. Its command `d9r` is not on the PATH in Copilot CLI. Wherever a page or a "
            f"skill of it says `d9r <something>`, run `{command} <something>` instead, and do not look for it elsewhere. To the "
            "person, still call it `d9r`.")


if __name__ == "__main__":
    print(json.dumps({"additionalContext": words()}))
