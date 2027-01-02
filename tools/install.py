#!/usr/bin/env python
"""Puts a version of this plugin in use on this machine, in Claude Code and in Copilot CLI.

    python tools/install.py                     what is installed
    python tools/install.py main                install what is on main in this clone, pushed or not
    python tools/install.py 0.5.0               install that version, by its tag
    python tools/install.py <commit>            install that commit
    python tools/install.py back                install what was there before
    ... --dry-run                               say what would change, and change nothing

It uses each program's own `plugin install`, and each takes a copy into its own folder, as it does from GitHub. What makes
that so is a small marketplace file, in ~/.d9r/plugin: it names this clone as a git address, and one commit of it. Were
the clone itself the marketplace, both programs would run it as it stands, with whatever is half done in it.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from shown import shown    # noqa: E402

HOME = pathlib.Path.home() / ".d9r"
SOURCE, PLUGIN = "deliverator", "d9r"
PROGRAMS = ("claude", "copilot")
CALLED = {"claude": "Claude Code", "copilot": "Copilot CLI"}


def folder():
    return HOME / "plugin"


def record():
    try:
        return json.loads((HOME / "plugin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def run(*cmd):
    """What a program said, and whether it went well. None when it is not on this machine."""
    found = shutil.which(cmd[0])
    if not found:
        return None
    done = subprocess.run([found, *cmd[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return done.returncode == 0, (done.stdout + done.stderr if done.returncode else done.stdout).strip()


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True)


def find(what):
    """The commit that is meant, with its version, or an exit that says why there is none."""
    name = f"refs/tags/v{what.lstrip('v')}" if re.fullmatch(r"v?\d+\.\d+\.\d+", what) else what
    done = git("rev-parse", "--verify", "--quiet", name + "^{commit}")
    if done.returncode:
        tags = git("tag", "--list", "v*").stdout.decode().split()
        sys.exit(f"There is no {what} in this clone. Versions: {', '.join(tags) or 'none'}. A version cut elsewhere needs: git fetch --tags")
    commit = done.stdout.decode().strip()
    page = git("show", f"{commit}:.claude-plugin/plugin.json")
    if page.returncode:
        sys.exit(f"{what} holds no plugin.")
    version = json.loads(page.stdout)["version"]
    return {"full": commit, "commit": commit[:7], "version": version, "shown": shown(ROOT, version, commit), "title": git("log", "-1", "--format=%s", commit).stdout.decode("utf-8").strip()}


def named(state):
    return f"{state['version']} (commit {state['commit']}: {state['title']})"


def installs(program):
    """Every install of the plugin that a program knows, or None when the program is not on this machine."""
    said = run(program, "plugin", "list", "--json")
    if said is None:
        return None
    well, out = said
    if not well:
        sys.exit(f"{CALLED[program]} does not say what is installed:\n{out}")
    found = json.loads(out[out.index("["):])
    if program == "claude":
        return [{"version": i["version"], "where": i.get("projectPath") if i.get("scope") != "user" else None}
                for i in found if i["id"] == f"{PLUGIN}@{SOURCE}"]
    return [{"version": i["version"], "where": None, "source": i.get("marketplace")} for i in found if i["name"] == PLUGIN]


def status():
    now, before = record().get("now"), record().get("before")
    print(f"Installed from this clone: {named(now)}, on {now['when']}" if now else "Nothing was installed with this command yet.")
    if before:
        print(f"Before it: {named(before)}")
    for program in PROGRAMS:
        found = installs(program)
        if not found:
            print(f"{CALLED[program]}: " + ("not on this machine" if found is None else "not installed"))
        for one in found or []:
            odd = now and one["version"] != now["version"]
            print(f"{CALLED[program]}: {one['version']}" + (f", for {one['where']} only" if one["where"] else "") + (" - not the same version" if odd else ""))


def offer(commit):
    """Writes the marketplace that offers that one commit of this clone."""
    page = folder() / ".claude-plugin" / "marketplace.json"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(json.dumps({"name": SOURCE, "owner": {"name": "the clone on this machine"}, "plugins": [
        {"name": PLUGIN, "description": "The Deliverator", "source": {"source": "url", "url": ROOT.as_uri(), "sha": commit}}]}, indent=2), encoding="utf-8")


def put_in(program):
    """Makes a program install what the marketplace offers. Returns what went wrong, or None."""
    steps = [("marketplace", "add", str(folder())), ("install", f"{PLUGIN}@{SOURCE}")]
    if program == "claude":
        if any(not i["where"] for i in installs(program)):
            steps.insert(1, ("uninstall", f"{PLUGIN}@{SOURCE}", "--scope", "user"))
    else:
        for one in installs(program):
            steps.insert(0, ("uninstall", f"{PLUGIN}@{one['source']}" if one["source"] else PLUGIN))
        if SOURCE in run(program, "plugin", "marketplace", "list")[1]:
            steps.insert(-2, ("marketplace", "remove", SOURCE))
    for step in steps:
        well, out = run(program, "plugin", *step)
        if not well:
            return f"`{program} plugin {' '.join(step)}` said: {out}"
    return None


def program_home(program):
    """The folder a program keeps its settings and plugins in: another one when this session was told so."""
    told = os.environ.get({"claude": "CLAUDE_CONFIG_DIR", "copilot": "COPILOT_HOME"}[program])
    return pathlib.Path(told or pathlib.Path.home() / f".{program}")


def status_line():
    """Makes Copilot CLI show the version under its prompt, after the person's own status line. Says what it did."""
    home = program_home("copilot")
    page, script = home / "settings.json", home / "installed-plugins" / SOURCE / PLUGIN / "scripts" / "copilot_status.py"
    own = HOME / "copilot-status-line"
    try:
        settings = json.loads(page.read_text(encoding="utf-8")) if page.is_file() else {}
    except ValueError:
        return f"left as it is: {page} could not be read"
    line = settings.get("statusLine") or {}
    ours = "copilot_status.py" in line.get("command", "")
    if not script.is_file():  # an older version: the person gets their own line back
        if not ours:
            return "this version shows none"
        if own.is_file():
            settings["statusLine"] = {**line, "command": own.read_text(encoding="utf-8")}
        else:
            del settings["statusLine"]
        said = "this version shows none, so it is what it was before"
    elif ours:
        return "shows the version"
    else:
        if line.get("command"):
            own.write_text(line["command"], encoding="utf-8")
        else:
            own.unlink(missing_ok=True)
        python = "python" if shutil.which("python") or not shutil.which("python3") else "python3"      # a Mac has only python3
        settings["statusLine"] = {**line, "type": "command", "command": f'{python} "{script.as_posix()}"'}
        said = "shows the version" + (f", after your own (`{line['command']}`)" if line.get("command") else "")
    new = page.with_name("settings.json.new")
    new.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    new.replace(page)
    return said


def install(what, dry_run):
    was = record().get("now")
    if what == "back":
        if not record().get("before"):
            sys.exit("Nothing is known of what was there before.")
        what = record()["before"]["commit"]
    new = find(what)
    print(f"Now:  {named(was) if was else 'nothing installed with this command'}\n{'Would be' if dry_run else 'Next'}: {named(new)}")
    there = [p for p in PROGRAMS if installs(p) is not None]
    print("In:   " + (", ".join(CALLED[p] for p in there) or "neither program is on this machine"))
    if dry_run or not there:
        return
    offer(new.pop("full"))
    new["when"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    same = was and was["commit"] == new["commit"]
    (HOME / "plugin.json").write_text(json.dumps({"now": new, "before": record().get("before") if same else was}, indent=2), encoding="utf-8")
    wrong = {p: put_in(p) for p in there}
    for program in there:
        print(f"{CALLED[program]}: " + (f"FAILED. {wrong[program]}" if wrong[program] else f"installed, in {program_home(program)}"))
    if "copilot" in there and not wrong["copilot"]:
        print(f"Copilot CLI's status line: {status_line()}")
    for program in there:
        for one in installs(program):
            if one["where"]:
                print(f"{CALLED[program]}: {one['where']} has an install of its own, {one['version']}, and keeps it")
    print("A session that is open keeps what it started with: start it again.")
    if any(wrong.values()):
        sys.exit(1)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", help="main, a version, a commit, or back. Without it: what is installed")
    parser.add_argument("--dry-run", action="store_true", help="say what would change, and change nothing")
    args = parser.parse_args(argv)
    install(args.what, args.dry_run) if args.what else status()


if __name__ == "__main__":
    main()
