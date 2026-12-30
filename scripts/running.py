#!/usr/bin/env python
"""A project's team at work: one run of it by the swarm engine.

    d9r team status               is the team at work for this project, and how is it doing
    d9r team stop [run]           stop it
    d9r team tell "<text>"        a message to the team's lead, from the operator (--to another agent)

The orchestrator's own tools:

    d9r team start [team]         put the team to work on what is queued. It follows from the owner's
                                  go: the owner does not ask for it
    d9r team watch [--minutes 240] [--known 4,9]
                                  waits, and ends with one line when something needs attention: the
                                  team finished, stopped without finishing, went silent, an agent
                                  failed, or an issue newly waits on the owner. Started in the background.
    d9r team revive [run]         bring back a team whose main process died, with each agent's memory

A team at work stops by itself when nothing is queued any more, and costs nothing until the next go.
"""
import argparse
import ctypes
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import time

import board as rules

HERE = pathlib.Path(__file__).resolve().parent
RUNS = pathlib.Path(os.environ.get("NEURAL_SWARMS_HOME", "~/.neural-swarms")).expanduser() / "runs"
ENGINE = "neural-swarm"
BACK = ("From the operator. The program that runs this team stopped and has been started again. Your own memory "
        "of the work is kept. Whatever you were doing was cut off: look at your folder and at GitHub to see what "
        "was really written and pushed, and do not trust a command, a server or a browser you started before as "
        "still running. Messages sent in the minutes before may not have arrived: send again whatever a teammate "
        "still needs from you. The team's clock started again: call time_left. Then carry on as the handbook "
        "says. An agent that was cut off may not have come back: the lead asks who is back.")


class Refused(Exception):
    pass


def run(*cmd, cwd=None, timeout=300):
    done = subprocess.run([str(part) for part in cmd], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=cwd, timeout=timeout)
    return done.returncode, (done.stdout + done.stderr).strip()


def project():
    code, out = run("git", "rev-parse", "--show-toplevel")
    if code != 0:
        raise Refused("This folder is not in a git repo: there is no project here.")
    return pathlib.Path(out).resolve()


def engine():
    if not shutil.which(ENGINE):
        raise Refused("The swarm engine is not on this machine, or not on the PATH of this terminal: d9r engine")
    return ENGINE


def engine_python():
    uv = shutil.which("uv")
    code, out = run(uv, "tool", "dir") if uv else (1, "")
    for place in ("Scripts/python.exe", "bin/python"):
        python = pathlib.Path(out) / "neural-swarms" / place
        if code == 0 and python.is_file():
            return python
    raise Refused("The engine's own Python was not found: it is there when the engine is installed with d9r engine install.")


def alive(pid):
    """Does this process exist? (On Windows os.kill(pid, 0) would END it, so ask the system.)"""
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(handle)
    return code.value == 259   # STILL_ACTIVE


def events(folder):
    return sqlite3.connect("file:" + (folder / "events.db").as_posix() + "?mode=ro", uri=True)


def state(folder):
    """running, ended, or dead: its main process is gone and nothing recorded an end."""
    try:
        db = events(folder)
        try:
            life = db.execute("select type from events where type in ('run_start','run_resumed','run_done') "
                              "order by id desc limit 1").fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return "ended"
    if not life or life[0] == "run_done":
        return "ended"
    try:
        return "running" if alive(int((folder / "harness.pid").read_text().strip())) else "dead"
    except (OSError, ValueError):
        return "dead"


def runs(root):
    """This project's runs, newest first."""
    found = []
    for folder in RUNS.iterdir() if RUNS.is_dir() else []:
        try:
            where = pathlib.Path(json.loads((folder / "project.json").read_text(encoding="utf-8"))["path"]).resolve()
        except (OSError, ValueError, KeyError):
            continue
        if os.path.normcase(where) == os.path.normcase(root) and (folder / "events.db").is_file():
            found.append(folder)
    return sorted(found, key=lambda folder: (folder / "events.db").stat().st_mtime, reverse=True)


def one(root, named, states):
    """The run with that name; or the one that runs; or the newest one, when it is in one of these
    states. An old run that died long ago is nobody's business unless it is named."""
    mine = runs(root)
    if named:
        return next((folder for folder in mine if folder.name == named), None)
    if "running" in states:
        for folder in mine:
            if state(folder) == "running":
                return folder
    return mine[0] if mine and state(mine[0]) in states else None


def age(seconds):
    return f"{seconds / 60:.0f} min" if seconds < 7200 else f"{seconds / 3600:.0f} h" if seconds < 172800 else f"{seconds / 86400:.0f} days"


def teams(root):
    return sorted(folder for folder in (root / "team").iterdir() if (folder / "team.yaml").is_file()) \
        if (root / "team").is_dir() else []


def pick_team(root, named):
    have = teams(root)
    names = [folder.name for folder in have]
    if not have:
        raise Refused("This project has no team, so nothing can be built here: d9r team")
    if named:
        if named not in names:
            raise Refused(f"This project has no team \"{named}\". It has: {', '.join(names)}.")
        return root / "team" / named
    if len(have) == 1:
        return have[0]
    page = root / "d9r.md"
    part = re.search(r"^## Team\s*\n(.*?)(?=^## |\Z)", page.read_text(encoding="utf-8"), re.S | re.M) if page.is_file() else None
    said = [name for name in names if part and re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", part.group(1))]
    if len(said) == 1:
        return root / "team" / said[0]
    raise Refused(f"This project has several teams, and d9r.md names none under \"Team\": say which. {', '.join(names)}.")


def clear_work(root):
    """Take the agents' worktrees away, .work/<name>, once the team is not at work. One that holds work that is
    nowhere else stays, and is named. (how many went, what stayed and why)"""
    work, gone, kept = root / ".work", 0, []
    if not work.is_dir():
        return 0, []
    for folder in sorted(path for path in work.iterdir() if path.is_dir()):
        code, changed = run("git", "status", "--porcelain", cwd=folder)
        if code != 0:
            kept.append(f"{folder.name}: not a worktree of this repo")
        elif changed:
            kept.append(f"{folder.name}: changes that are not committed")
        elif unpushed(folder):
            kept.append(f"{folder.name}: commits that are not pushed")
        elif run("git", "worktree", "remove", folder, cwd=root)[0] != 0:
            kept.append(f"{folder.name}: a program still has it open")
        else:
            gone += 1
    run("git", "worktree", "prune", cwd=root)
    if not any(work.iterdir()):
        work.rmdir()
    return gone, kept


def unpushed(folder):
    """Does this worktree hold commits that are nowhere else? A commit somebody else made and pushed, which the
    worktree only looks at, is not such a one, also when its branch is gone since: a merged branch is deleted."""
    branch = run("git", "branch", "--show-current", cwd=folder)[1]
    if branch:
        code, ahead = run("git", "rev-list", "--count", f"origin/{branch}..HEAD", cwd=folder)
        return code != 0 or ahead.strip() != "0"
    if run("git", "branch", "-r", "--contains", "HEAD", cwd=folder)[1]:
        return False
    made = run("git", "reflog", "HEAD", "--format=%gs", cwd=folder)[1]     # this worktree's own history of HEAD
    return any(line.startswith(("commit", "cherry-pick", "rebase", "merge", "am", "revert")) for line in made.splitlines())


def cleared(root):
    gone, kept = clear_work(root)
    said = f"{gone} of the agents' folders in .work/ removed." if gone else ""
    if kept:
        said += " Kept, because what is in it is nowhere else: " + "; ".join(kept) + "."
    return said.strip()


def show(args):
    root = project()
    mine = runs(root)
    now = one(root, None, ("running",))
    if not now:
        print("The team is not at work: nothing is running for this project.")
        for folder in mine[:1]:
            how, since = state(folder), age(time.time() - (folder / "events.db").stat().st_mtime)
            print(f"Its last run, {folder.name}, " + (f"finished {since} ago." if how == "ended" else
                  f"stopped without ending, {since} ago: `d9r team revive` brings it back, `d9r team stop` ends it."))
        return
    db = events(now)
    try:
        rows = db.execute("select ts, agent, type, data from events order by id").fetchall()
    finally:
        db.close()
    clock, last, turns, tokens, bad = None, {}, {}, {}, []
    for ts, agent, kind, data in rows:
        fields = json.loads(data) if data else {}
        if agent:
            last[agent] = ts
        if kind == "turn_end":
            turns[agent] = turns.get(agent, 0) + 1
            tokens[agent] = tokens.get(agent, 0) + fields.get("tokens", 0)
        if kind == "environment_state":
            clock = fields.get("state", fields)
        if "fail" in kind or kind in ("error", "agent_stopped", "budget_exhausted", "swarm_budget_exhausted"):
            bad.append(f"{time.strftime('%H:%M', time.localtime(ts))} {agent or 'the run'}: {kind}")
    began, t = rows[0][0], time.time()
    print(f"The team is at work: {now.name}, started {age(t - began)} ago, last sign of life {t - rows[-1][0]:.0f} s ago."
          + (f" {clock['minutes_left']} minutes left." if isinstance(clock, dict) and "minutes_left" in clock else ""))
    try:
        status = json.loads((now / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        status = {}
    print(f"  {'agent':<12} {'state':<10} {'turns':>5} {'tokens':>9}  last seen")
    for agent, what in status.items():
        seen = f"{age(t - last[agent])} ago" if agent in last else "never woken"
        print(f"  {agent:<12} {str(what.get('state')):<10} {turns.get(agent, 0):>5} {tokens.get(agent, 0) / 1e6:>8.1f}M  {seen}")
    print(f"  in all {sum(tokens.values()) / 1e6:.1f}M tokens in finished turns. Trouble: {'; '.join(bad[-5:]) or 'none'}")


def start(args):
    root = project()
    engine()
    now = one(root, None, ("running",))
    if now:
        raise Refused(f"The team is already at work for this project: {now.name}. It sees what is queued by itself.")
    team = pick_team(root, args.team)
    if not (root / "d9r.md").is_file():
        raise Refused("This project has no page, d9r.md, and a team knows nothing else about it: d9r project")
    text = (team / "team.yaml").read_text(encoding="utf-8")
    still = re.findall(r"^\s*TODO,? ?([^:\n]*):", text, re.M)
    if still:
        raise Refused(f"The team {team.name} is not ready: its team.yaml still leaves open {', '.join(still).lower()}. "
                      "Filling them in is a conversation: the d9r:team-design skill.")
    agents = len(set(re.findall(r"^\s*-?\s*\{?.*?\bid:\s*([\w-]+)", text, re.M)))
    part = re.search(r"^swarm:\s*\n((?:[ \t]+.*\n|\s*\n)+)", text, re.M)
    budget = re.search(r"budget_tokens:\s*(\d+)", part.group(1)) if part else None
    minutes = re.search(r"--minutes,\s*(\d+)", text)
    cmd = [ENGINE, "launch", team / "team.yaml", "--project", root, "--max-agents", agents]
    if budget:
        cmd += ["--max-tokens", budget.group(1)]
    dead = one(root, None, ("dead",))
    limits = (f"{agents} agents" + (f", {minutes.group(1)} minutes" if minutes else "")
              + (f", {int(budget.group(1)) / 1e6:.0f} million tokens" if budget else ""))
    if args.dry_run:
        print(f"Would put the team {team.name} to work. At most: {limits}.")
        print("Would run: " + " ".join(str(part) for part in cmd))
        return
    if not args.owner_said_yes:
        raise Refused(f"Nothing was started. Putting the team {team.name} to work spends the owner's tokens, at most: {limits}. "
                      "It needs the owner's yes to starting the team, said in this conversation, after hearing that limit. "
                      "A go on an issue is not that yes, and neither is anything queued. Ask the owner; on a yes: "
                      "d9r team start --owner-said-yes")
    code, out = run(*cmd)
    if code != 0:
        raise Refused(f"The engine did not start the team {team.name}:\n{out}")
    print(f"The team {team.name} is at work: {out.splitlines()[0].strip()}")
    print(f"At most, until it stops by itself: {agents} agents" + (f", {minutes.group(1)} minutes" if minutes else "")
          + (f", {int(budget.group(1)) / 1e6:.0f} million tokens" if budget else "") + ". Only the lead is awake.")
    if dead:
        print(f"An earlier run, {dead.name}, stopped without finishing. It was left as it is: `d9r team stop {dead.name}` ends it.")


def sweep(run_id):
    """Stop what a run's main process left behind: every program whose command line names the run."""
    if os.name == "nt":
        script = ("$p = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -match "
                  f"[regex]::Escape('{run_id}') -and $_.Name -notmatch 'powershell|pwsh' -and $_.CommandLine -notmatch "
                  "' wait ' -and $_.CommandLine -notmatch 'swarm up' }; foreach ($x in $p) { taskkill /T /F /PID "
                  "$x.ProcessId 2>&1 | Out-Null }; @($p).Count")
        code, out = run("powershell", "-NoProfile", "-Command", script)
        return out.strip() if code == 0 else "?"
    code, out = run("pkill", "-f", run_id)
    return "some" if code == 0 else "0"


def in_engine(*parts):
    code, out = run(engine_python(), HERE / "in_engine.py", *parts)
    if code != 0:
        raise Refused(out)
    return out


def stop(args):
    root = project()
    now = one(root, args.run, ("running", "dead"))
    if not now:
        raise Refused("The team is not at work for this project." if not args.run else f"This project has no run {args.run}.")
    if state(now) == "ended":
        raise Refused(f"{now.name} has ended already.")
    if state(now) == "running":
        engine()
        run(ENGINE, "stop", now.name)
        for _ in range(20):
            if state(now) == "ended":
                break
            time.sleep(1)
    if state(now) != "ended":          # on Windows the stop kills the main process, and records no end
        left = sweep(now.name)
        in_engine(now.name)
        print(f"Stopped {left} program(s) that {now.name} left behind.")
    print(f"The team has stopped: {now.name} has ended. What was pushed is on GitHub. " + cleared(root))


def tell(args):
    root = project()
    now = one(root, None, ("running",))
    if not now:
        raise Refused("The team is not at work for this project: there is nobody to tell.")
    code, out = run(engine(), "send", now.name, args.to, args.text, "--from", "operator")
    if code != 0:
        raise Refused(out)
    print(f"Told {args.to} of {now.name}." + (f" {out}" if out else ""))


def revive(args):
    root = project()
    was = one(root, args.run, ("dead",))
    if not was:
        raise Refused("No run of this project stopped without finishing: there is nothing to bring back.")
    how = state(was)
    if how == "running":
        raise Refused(f"{was.name} is running.")
    print(f"Stopped {sweep(was.name)} program(s) that {was.name} left behind.")
    print(in_engine(was.name, BACK))
    print(f"{was.name} is back. Look with `d9r team status` in a minute who really came back, and tell the lead who did not.")


def trouble(folder):
    how = state(folder)
    if how == "ended":
        db = events(folder)
        try:
            row = db.execute("select data from events where type = 'run_done' order by id desc limit 1").fetchone()
        finally:
            db.close()
        return "TEAM FINISHED: " + (row[0][:200] if row and row[0] else "")
    if how == "dead":
        return "TEAM STOPPED WITHOUT FINISHING: its main process is gone. d9r team revive brings it back"
    db = events(folder)
    try:
        last = db.execute("select max(ts) from events").fetchone()[0]
        failed = [agent for agent, in db.execute(
            "select distinct agent from events where type in ('agent_failed','failed') and ts > ?", (time.time() - 90,))]
    finally:
        db.close()
    if time.time() - last > 900:
        return "SILENT: no sign of life for 15 minutes"
    if failed:
        return "AGENT FAILED: " + ", ".join(map(str, failed))
    return None


def for_owner(known):
    code, out = run("gh", "issue", "list", "--state", "open", "--label", rules.NEEDS_OWNER, "--json", "number,title", timeout=60)
    try:
        new = [issue for issue in json.loads(out) if issue["number"] not in known] if code == 0 else []
    except ValueError:
        new = []
    return "NEEDS OWNER: " + "; ".join(f"#{issue['number']} {issue['title']}" for issue in new) if new else None


def watch(args):
    root = project()
    folder = one(root, None, ("running", "dead"))
    if not folder:
        print("The team is not at work for this project.")
        return
    known = {int(number) for number in args.known.split(",") if number.strip()}
    end, look = time.time() + args.minutes * 60, 0

    def once():
        nonlocal look
        look += 1
        for check in ((lambda: trouble(folder)),) + ((lambda: for_owner(known),) if look % 2 else ()):   # GitHub once a minute
            try:
                why = check()
            except Exception:  # noqa: BLE001 - a busy database or a slow GitHub is no alarm: the next look is in 30 seconds
                why = None
            if why:
                return why
        return None

    while time.time() < end:
        why = once()
        if why:
            time.sleep(5)
            look -= 1
            again = once()          # twice the same, five seconds apart: no fluke
            if again:
                print(f"{time.strftime('%H:%M:%S')} {again}")
                if again.startswith("TEAM FINISHED"):
                    print(cleared(root))
                return
        time.sleep(args.every)
    print(f"{time.strftime('%H:%M:%S')} WATCH PERIOD OVER: {folder.name} is still running")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="d9r team", description="A project's team at work.")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("status", help="is the team at work, and how is it doing")
    sub = commands.add_parser("start", help="put the project's team to work")
    sub.add_argument("team", nargs="?", help="which team, when the project has several")
    sub.add_argument("--dry-run", action="store_true", help="show what would be started, and start nothing")
    sub.add_argument("--owner-said-yes", action="store_true",
                     help="the owner said yes to starting the team, in this conversation, after hearing its limits")
    commands.add_parser("stop", help="stop the team").add_argument("run", nargs="?")
    sub = commands.add_parser("tell", help="a message to the team, from the operator")
    sub.add_argument("text")
    sub.add_argument("--to", default="lead")
    sub = commands.add_parser("watch", help="wait until the team needs attention")
    sub.add_argument("--minutes", type=float, default=240)
    sub.add_argument("--known", default="", help="issues that wait on the owner and that the owner knows of: 4,9")
    sub.add_argument("--every", type=float, default=30, help=argparse.SUPPRESS)
    commands.add_parser("revive", help="bring back a team whose main process died").add_argument("run", nargs="?")
    args = parser.parse_args(argv)
    try:
        {"start": start, "stop": stop, "tell": tell, "watch": watch, "revive": revive}.get(args.command, show)(args)
    except Refused as refusal:
        print(f"Refused: {refusal}")
        sys.exit(2)


if __name__ == "__main__":
    main()
