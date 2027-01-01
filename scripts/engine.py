#!/usr/bin/env python
"""The swarm engine on this machine: what is installed, and installing it.

The engine is the command neural-swarm, which runs a project's team. It is another project's program,
kept apart from this plugin: it is installed with uv, as a tool of its own, from a source the owner
names once. That source is a folder that holds a clone of the engine, or a git address.

    d9r engine                              what is installed, and from where
    d9r engine install                      install again from the source that was used last
    d9r engine install --from <folder>      install the clone in that folder, as it stands now
    d9r engine install --from <git address> install from there, e.g. https://github.com/ana/neural-swarms

An install takes a copy. A change made in the clone afterwards is in use only after the next install.
"""
import argparse
import datetime
import json
import pathlib
import shutil
import subprocess
import sys

PACKAGE = "neural-swarms"
COMMAND = "neural-swarm"
RECORD = pathlib.Path.home() / ".d9r" / "engine.json"


def run(*cmd, cwd=None):
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
    return done.returncode, (done.stdout + done.stderr).strip()


def uv():
    found = shutil.which("uv")
    if not found:
        print("uv is not on this machine, or not on the PATH of this terminal. It installs the engine.\n"
              "Install it (on Windows: winget install astral-sh.uv), open a new terminal, and try again.")
        sys.exit(1)
    return found


def record():
    try:
        return json.loads(RECORD.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def clone_state(folder):
    """The commit a clone is on, its branch, and whether it holds changes that are not committed."""
    code, commit = run("git", "rev-parse", "--short", "HEAD", cwd=folder)
    if code != 0:
        return None
    _, branch = run("git", "rev-parse", "--abbrev-ref", "HEAD", cwd=folder)
    _, changes = run("git", "status", "--porcelain", "--untracked-files=no", cwd=folder)
    return {"commit": commit, "branch": branch, "uncommitted": bool(changes)}


def beyond_release(folder, state, version):
    """The commit of a clone, with a + when it holds changes that are not committed. None when it is the release itself."""
    _, tags = run("git", "tag", "--points-at", "HEAD", cwd=folder)
    if not state["uncommitted"] and f"v{version}" in tags.split():
        return None
    return state["commit"] + ("+" if state["uncommitted"] else "")


def installed():
    code, out = run(uv(), "tool", "list")
    for line in out.splitlines() if code == 0 else []:
        if line.startswith(PACKAGE + " "):
            return line.split(" ", 1)[1].strip()
    return None


def describe(state):
    return f"commit {state['commit']} on {state['branch']}" + (
        ", with changes that are not committed" if state["uncommitted"] else "")


def status(args):
    version = installed()
    was = record()
    if not version:
        print("The engine is not installed. Install it with: d9r engine install --from <folder or git address>")
        return
    print(f"Installed: {PACKAGE} {version}" + ("" if shutil.which(COMMAND) else
                                               f"\n  but {COMMAND} is not on the PATH of this terminal: open a new one"))
    if not was:
        print("  not installed by d9r: where it came from is not known")
        return
    print(f"  from: {was['source']}")
    print(f"  when: {was['when']}" + (f", {was['state']}" if was.get("state") else ""))
    folder = pathlib.Path(was["source"])
    if folder.is_dir():
        now = clone_state(folder)
        if now and describe(now) != was.get("state"):
            print(f"  the clone is now at {describe(now)}: an install would bring that into use")


def install(args):
    source = args.source or record().get("source")
    if not source:
        print("Say where the engine comes from, once: d9r engine install --from <folder or git address>")
        sys.exit(2)
    folder = pathlib.Path(source).expanduser()
    state = None
    if folder.is_dir():
        source = str(folder.resolve())
        state = clone_state(folder)
        target = source
        if not (folder / "pyproject.toml").is_file():
            print(f"{source} does not hold the engine: it has no pyproject.toml.")
            sys.exit(2)
    else:
        target = source if source.startswith("git+") else "git+" + source
    before = installed()
    print(f"Installing the engine from {source}" + (f" ({describe(state)})" if state else "") + " ...")
    code, out = run(uv(), "tool", "install", "--force", "--reinstall", target)
    if code != 0:
        print(f"uv refused:\n{out}")
        sys.exit(1)
    now = installed()
    version = now.lstrip("v") if now else None
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(json.dumps({
        "source": source,
        "version": version,
        "commit": beyond_release(folder, state, version) if state else None,
        "state": describe(state) if state else None,
        "when": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }, indent=2), encoding="utf-8")
    print(f"Before: {before or 'not installed'}\nNow:    {now or 'uv does not list it'}")
    if state and state["uncommitted"]:
        print("The clone held changes that are not committed: what is installed is in no commit.")
    if not shutil.which(COMMAND):
        print(f"{COMMAND} is not on the PATH of this terminal yet: open a new one. If it is still missing, "
              "run: uv tool update-shell")
    print("A team that is at work keeps the engine it started with.")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="d9r engine", description="The swarm engine on this machine.")
    commands = parser.add_subparsers(dest="command")
    sub = commands.add_parser("install", help="install the engine, or install it again")
    sub.add_argument("--from", dest="source", help="a folder with a clone of the engine, or a git address")
    args = parser.parse_args(argv)
    (install if args.command == "install" else status)(args)


if __name__ == "__main__":
    main()
