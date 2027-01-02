#!/usr/bin/env python
"""A project's team at work: one run of it by the swarm engine.

    d9r team status [--json]      is the team at work for this project, and how is it doing. With --json one
                                  JSON document and nothing else, for another program: the project's teams
                                  with their agents and limits, and the run. README.md, "For another program"
    d9r team stop [run]           stop it
    d9r team tell "<text>"        a message to the team's lead, from the operator (--to another agent)
    d9r team timings [run] [--json]
                                  where the time of a run went: the newest one, or the one named, also while it
                                  runs. Counted without a model, and kept as timings.json in the run's folder.
                                  README.md, "The timings of a run", has its fields
    d9r team check [team or file] would the swarm engine take this team.yaml, held against the limits that start gives
                                  it. It starts nothing. It ends with 1 when the file does not pass

The orchestrator's own tools:

    d9r team start [team]         put the team to work on what is queued. It follows from the owner's
                                  go: the owner does not ask for it. Refused in a project whose page or
                                  team is behind, but on the owner's word
    d9r team watch [--minutes 240] [--known 4,9] [--known-no-done-when 5] [--known-plan 20]
                                  waits, and ends with one line when something needs attention: the
                                  team finished, stopped without finishing, went silent, an agent
                                  failed, or an issue newly waits on the owner. Started in the background.
    d9r team revive [run]         bring back a team whose main process died, with each agent's memory

A team at work stops by itself when nothing is queued any more, and costs nothing until the next go. However a
run ends, its timings are kept: watch and stop do it, or else the next status or start.
"""
import argparse
import ctypes
import json
import os
import pathlib
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

import board as rules
import project as pages
import stand_in
import team as copies
import timings

HERE = pathlib.Path(__file__).resolve().parent
RUNS = pathlib.Path(os.environ.get("NEURAL_SWARMS_HOME", "~/.neural-swarms")).expanduser() / "runs"
ENGINE = "neural-swarm"
LOG = "team-log"      # the issue where a team's lead writes its plan and its report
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


def world_has_python():
    """Where `python` is d9r's stand-in, the engine's supervisor has it only when d9r started it. A team put to work by one
    that was started elsewhere would end at once, without its world: refused, and what to do."""
    if not stand_in.used():
        return
    beat = RUNS.parent / "supervisor.alive"
    try:
        number = json.loads(beat.read_text(encoding="utf-8"))["pid"] if time.time() - beat.stat().st_mtime < 5 else None
        its = run("ps", "eww", "-o", "command=", "-p", number)[1] if number else ""
    except (OSError, ValueError, KeyError):
        return
    path = re.search(r" PATH=(.*?)(?= [A-Za-z_]\w*=|$)", its, re.S)
    if path and not shutil.which("python", path=path.group(1)):
        raise Refused("Nothing was started: this machine has no `python`, only `python3`, and the engine's supervisor was not started "
                      "by d9r, which gives it one. End it, and do this again, which starts it anew: neural-swarm down. A run "
                      "that is going on is not ended by that.")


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
        return "running" if alive(int((folder / "harness.pid").read_text(encoding="utf-8").strip())) else "dead"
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
    nowhere else stays, and is named. (how many went, what stayed and why)
    A team may be put to work again while this goes on: its fresh folders are not touched."""
    work, gone, kept = root / ".work", 0, []
    if not work.is_dir():
        return 0, []
    for folder in sorted(path for path in work.iterdir() if path.is_dir()):
        if one(root, None, ("running",)):
            return gone, kept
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


def said(text):
    """What a team.yaml says of one run, as far as it can be read without knowing YAML: the names of its agents,
    the tokens for all of them together, and the minutes."""
    part = re.search(r"^swarm:\s*\n((?:[ \t]+.*\n|\s*\n)+)", text, re.M)
    budget = re.search(r"budget_tokens:\s*(\d+)", part.group(1)) if part else None
    minutes = re.search(r"--minutes,\s*(\d+)", text)
    names = list(dict.fromkeys(re.findall(r"^\s*-?\s*\{?.*?\bid:\s*([\w-]+)", text, re.M)))
    return names, int(budget.group(1)) if budget else None, int(minutes.group(1)) if minutes else None


def limits_for(names, budget):
    """The limits the engine holds a team's file against: what the file says itself, in place of the engine's own."""
    return ["--max-agents", len(names)] + (["--max-tokens", budget] if budget else [])


def parsed(path):
    """A team.yaml as YAML, read by this Python when it can, or else by the engine's. None when neither can."""
    try:
        import yaml
    except ImportError:
        try:
            code, out = run(engine_python(), "-c", "import json, sys, yaml; print(json.dumps(yaml.safe_load("
                            "open(sys.argv[1], encoding='utf-8')), default=str))", path)
            return json.loads(out) if code == 0 else None
        except (Refused, OSError, ValueError):
            return None
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        return None


def team_facts(folder):
    """A team of the project: who is in it, and its limits for one run. None where its team.yaml does not say,
    or cannot be read."""
    facts = {"name": folder.name, "agents": None, "limits": {"tokens": None, "minutes": None}}
    try:
        names, tokens, minutes = said((folder / "team.yaml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return facts
    whole = parsed(folder / "team.yaml")
    listed = whole.get("agents") if isinstance(whole, dict) else None
    by_name = {agent.get("id"): agent for agent in listed or [] if isinstance(agent, dict)}
    facts["limits"] = {"tokens": tokens, "minutes": minutes}
    facts["agents"] = []
    for name in names:
        agent, program = by_name.get(name, {}), by_name.get(name, {}).get("command")
        facts["agents"].append({"name": name, "program": " ".join(map(str, program)) if isinstance(program, list) else program,
                                "model": agent.get("model"), "tokens": agent.get("budget_tokens")})
    return facts


def stamp(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds)) if seconds is not None else None


def run_facts(folder, how, stopping=False):
    """One run, whether it is running, ended or dead: the same fields, None where there is nothing to say. A
    key that starts with _ is for the text a person reads, and is not in the JSON."""
    facts = {"name": folder.name, "state": how, "being_stopped": stopping, "started_at": None, "last_sign_at": None, "minutes_left": None,
             "tokens": None, "agents": None, "trouble": None, "_began": None,
             "_last_sign": (folder / "events.db").stat().st_mtime}
    try:
        db = events(folder)
        try:
            rows = db.execute("select ts, agent, type, data from events order by id").fetchall()
        finally:
            db.close()
    except sqlite3.Error:
        if how == "running":
            raise
        rows = []
    clock, last, turns, tokens, bad = None, {}, {}, {}, []
    for ts, agent, kind, data in rows:
        fields = json.loads(data) if data else {}
        if agent:
            last[agent] = ts
        if kind == "turn_end":
            turns[agent] = turns.get(agent, 0) + 1
            tokens[agent] = fields.get("tokens") or tokens.get(agent, 0)      # the agent's total so far, not this turn's
        if kind == "environment_state":
            clock = fields.get("state", fields)
        if "fail" in kind or kind in ("error", "agent_stopped", "budget_exhausted", "swarm_budget_exhausted"):
            bad.append({"at": stamp(ts), "agent": agent or None, "what": kind, "_at": ts})
    for agent, saved in (timings.loaded(folder / "state.json").get("agents") or {}).items():
        if saved.get("tokens") is not None:       # newer: it also has a turn that failed, or is not finished
            tokens[agent] = saved["tokens"]
    try:
        status = json.loads((folder / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        status = {}
    if rows:
        facts["_began"] = rows[0][0]
        if how == "running":      # a run that is over was last heard of when its record was last written
            facts["_last_sign"] = rows[-1][0]
            if isinstance(clock, dict) and "minutes_left" in clock:
                facts["minutes_left"] = clock["minutes_left"]
        facts["tokens"] = sum(tokens.values())
        facts["trouble"] = bad
        facts["agents"] = [{"name": agent, "state": what.get("state"), "turns": turns.get(agent, 0),
                            "tokens": tokens.get(agent, 0), "last_seen_at": stamp(last.get(agent)),
                            "_last_seen": last.get(agent)} for agent, what in status.items()]
    facts["started_at"], facts["last_sign_at"] = stamp(facts["_began"]), stamp(facts["_last_sign"])
    return facts


def public(facts):
    """Without the keys that are for the text only, at every depth."""
    if isinstance(facts, dict):
        return {key: public(value) for key, value in facts.items() if not key.startswith("_")}
    return [public(item) for item in facts] if isinstance(facts, list) else facts


def counted(root, folder):
    """A run's timings, made now and kept in its folder."""
    db = events(folder)
    try:
        return timings.make(folder, db, state(folder), root)
    finally:
        db.close()


def where_it_went(root, folder):
    """The same in a few lines. It never stands in the way of what it is said with."""
    try:
        return "\n".join(timings.lines(counted(root, folder)))
    except Exception as error:  # noqa: BLE001
        return f"Where the time of {folder.name} went could not be counted: {error}. To try again: d9r team timings {folder.name}"


def its_retrospective(root, folder):
    import retro      # it imports this module
    return retro.cue(root, folder)


def uncounted(folder):
    """Has this run, which goes on no more, ended or moved since its timings were kept?"""
    try:
        kept = (folder / timings.FILE).stat().st_mtime
        moved = [file.stat() for file in folder.glob("events.db*") if file.name in ("events.db", "events.db-wal")]
    except OSError:
        return True
    return any(file.st_size and file.st_mtime > kept for file in moved) or timings.loaded(folder / timings.FILE).get("state") == "running"


def show_timings(args):
    root = project()
    folder = one(root, args.run, ("running", "dead", "ended"))
    if not folder:
        raise Refused(f"This project has no run {args.run}." if args.run else "This project's team has not been at work on this machine: there is no run to count.")
    doc = counted(root, folder)
    if args.json:
        rules.emit(doc)
        return
    print("\n".join(timings.lines(doc)))
    print(f"All of it is in {timings.FILE}, in the run's folder.")


def show(args):
    root = project()
    mine = runs(root)
    last = one(root, None, ("running",)) or (mine[0] if mine else None)
    how, stopping = standing(last) if last else (None, False)
    now = how == "running"
    it = run_facts(last, how, stopping) if last else None
    if getattr(args, "json", False):
        rules.emit(rules.document("team status", teams=[team_facts(folder) for folder in teams(root)],
                                  at_work=now, run=public(it)))
        return
    t = time.time()
    if not now:
        print("The team is not at work: nothing is running for this project.")
        if it:
            since = age(t - it["_last_sign"])
            if stopping:
                print(f"Its last run, {it['name']}, is being stopped just now, with `d9r team stop`.")
                return
            print(f"Its last run, {it['name']}, " + (f"finished {since} ago." if how == "ended" else
                  f"stopped without ending, {since} ago: `d9r team revive` brings it back, `d9r team stop` ends it."))
            if uncounted(last):
                print(where_it_went(root, last))
                if how == "ended":      # nobody was told yet as it ended
                    print(its_retrospective(root, last))
        return
    print(f"The team is at work: {it['name']}, started {age(t - it['_began'])} ago, last sign of life {t - it['_last_sign']:.0f} s ago."
          + (f" {it['minutes_left']} minutes left." if it["minutes_left"] is not None else "")
          + (" It is being stopped just now, with `d9r team stop`." if stopping else ""))
    print(f"  {'agent':<12} {'state':<10} {'turns':>5} {'tokens':>9}  last seen")
    for agent in it["agents"]:
        seen = f"{age(t - agent['_last_seen'])} ago" if agent["_last_seen"] is not None else "never woken"
        print(f"  {agent['name']:<12} {str(agent['state']):<10} {agent['turns']:>5} {agent['tokens'] / 1e6:>8.1f}M  {seen}")
    bad = [f"{time.strftime('%H:%M', time.localtime(what['_at']))} {what['agent'] or 'the run'}: {what['what']}" for what in it["trouble"]]
    print(f"  in all {it['tokens'] / 1e6:.1f}M tokens used so far. Trouble: {'; '.join(bad[-5:]) or 'none'}")


def start(args):
    root = project()
    engine()
    stopping = next(filter(being_stopped, runs(root)), None)
    if stopping:
        raise Refused(f"Nothing was started: {stopping.name} is being stopped just now, with `d9r team stop`. Try again in a minute, when the stop is done.")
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
    names, budget, minutes = said(text)
    cmd = [ENGINE, "launch", team / "team.yaml", "--project", root, *limits_for(names, budget)]
    dead, before = one(root, None, ("dead",)), runs(root)[:1]
    limits = (f"{len(names)} agents" + (f", {minutes} minutes" if minutes else "")
              + (f", {budget / 1e6:.0f} million tokens" if budget else ""))
    late = [f"its page, d9r.md: {what}" for what in pages.all_behind(root)]
    late += [f"its team {team.name}: {what}" for what, _ in filter(None, [copies.behind(team)])]
    tools = [text for text in (file.read_text(encoding="utf-8") for file in team.glob("*.py")) if "import board as rules" in text]
    used = {name for text in tools for name in re.findall(r"\brules\.(\w+)", text)}
    gone = sorted(name for name in used if not hasattr(rules, name))
    if gone:
        raise Refused(f"Nothing was started. The team {team.name} is a copy for an older Deliverator, and could merge nothing: its tools "
                      f"ask the board for what is gone ({', '.join(gone)}). So it is not started anyway either. To bring it up to date, the owner "
                      "says \"bring this project up to date\": the d9r:setup skill.")
    if late and not args.owner_said_anyway:
        raise Refused(f"Nothing was started. This project is behind the Deliverator, d9r {copies.plugin_version()}, and the team "
                      f"{team.name} would work by old rules, at the owner's cost:\n" + "".join(f"  - {what}.\n" for what in late)
                      + "To bring it up to date, the owner says \"bring this project up to date\": the d9r:setup skill.\n"
                      "To start the team anyway, for this one run, is the owner's word only, said in this conversation after hearing "
                      f"what is behind and the limit, at most: {limits}. Ask the owner; never add the flag by yourself: "
                      "d9r team start --owner-said-yes --owner-said-anyway")
    if args.dry_run:
        print(f"Would put the team {team.name} to work. At most: {limits}.")
        print("Would run: " + " ".join(str(part) for part in cmd))
        return
    if not args.owner_said_yes:
        raise Refused(f"Nothing was started. Putting the team {team.name} to work spends the owner's tokens, at most: {limits}. "
                      "It needs the owner's yes to starting the team, said in this conversation, after hearing that limit. "
                      "A go on an issue is not that yes, and neither is anything queued. Ask the owner; on a yes: "
                      "d9r team start --owner-said-yes")
    world_has_python()
    code, out = run(*cmd)
    if code != 0:
        raise Refused(f"The engine did not start the team {team.name}:\n{out}")
    print(f"The team {team.name} is at work: {out.splitlines()[0].strip()}")
    print(f"At most, until it stops by itself: {limits}. Only the lead is awake.")
    if dead:
        print(f"An earlier run, {dead.name}, stopped without finishing. It was left as it is: `d9r team stop {dead.name}` ends it.")
    for folder in filter(uncounted, before):
        where_it_went(root, folder)


def check_file(args):
    file = pathlib.Path(args.team or "")
    if not file.is_file():
        file = pick_team(project(), args.team) / "team.yaml"
    names, budget, _ = said(file.read_text(encoding="utf-8"))
    code, out = run(engine(), "validate", file, *limits_for(names, budget))
    print(f"{file.as_posix()} " + ("passes." if code == 0 else "does NOT pass, and a team could not be started with it.")
          + f" The swarm engine says:\n{out}")
    if code != 0:
        sys.exit(1)


def programs():
    """Every program at work on this machine, by its number: the number of its parent, when it began (0 where its
    parent is sure to be alive), its file (None where nobody asks for it) and its command line."""
    if os.name == "nt":
        script = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; ConvertTo-Json -Compress @(Get-CimInstance Win32_Process "
                  "| ForEach-Object { ,@($_.ProcessId, $_.ParentProcessId, $(if ($_.CreationDate) { $_.CreationDate.Ticks } "
                  "else { 0 }), $_.ExecutablePath, $_.CommandLine) })")
        code, out = run("powershell", "-NoProfile", "-Command", script)
        if code != 0:
            raise OSError(out or f"PowerShell ended with {code}")
        return {number: (parent, began, file, line or "") for number, parent, began, file, line in json.loads(out)}
    code, out = run("ps", "-axww", "-o", "pid=,ppid=,command=")
    if code != 0:
        raise OSError(out or f"ps ended with {code}")
    rows = [line.split(None, 2) for line in out.splitlines()]
    return {int(row[0]): (int(row[1]), 0, None, row[2]) for row in rows if len(row) == 3 and row[0].isdigit() and row[1].isdigit()}


def started_by(everything, number):
    """This program and the ones that started it, up to the first one that is still there."""
    chain = []
    while number is not None and number not in chain:
        chain.append(number)
        above, began, file, _ = everything[number]
        # Windows gives a number out again, so a parent that began later is somebody else
        number = above if above in everything and everything[above][1] <= began else in_git_bash(everything, chain, file)
    return chain


def in_git_bash(everything, chain, file):
    """Git Bash starts a program in the place of another one, and Windows is left with a parent that is gone. Its own
    list knows who started it, under the number of the program that took the place: one further down the chain."""
    ps = pathlib.Path(file).with_name("ps.exe") if file else None
    if not ps or not ps.with_name("msys-2.0.dll").is_file() or not ps.is_file():
        return None
    # its own number, its parent's, its group's, and the number Windows has for it
    rows = [tuple(map(int, row)) for row in re.findall(r"^\s*[A-Z]?\s*(\d+)\s+(\d+)\s+\d+\s+(\d+)\s", run(ps, "-a")[1], re.M)]
    windows = {its: real for its, _, real in rows}
    above = {real: windows.get(its_parent) for _, its_parent, real in rows}
    return next((above[number] for number in reversed(chain) if above.get(number) in everything and above[number] not in chain), None)


def left_behind(everything, run_id, me):
    """What a run whose main process is gone left behind: every program whose command line names the run, and what
    those started. Not this command and the programs that started it, which name the run as well when it was typed, and
    not another stop or revive of this run: whoever typed that is told what became of it."""
    typed = re.compile(rf"\bteam[\"']?\s+[\"']?(stop|revive)[\"']?\s+[\"']?{re.escape(run_id)}(?![\w-])")
    chain = {number for command in [me, *(number for number, it in everything.items() if typed.search(it[3]))]
             for number in started_by(everything, command)}
    spared = set(chain)
    for number, (above, _, _, line) in everything.items():
        # a shell makes a copy of itself for the other side of a pipe; and the engine's supervisor is every run's, and
        # whoever waits for the run sees its end
        if above in chain and line == everything[above][3] or re.search(r"swarm(\.exe)?[\"']? (up|wait)\b", line):
            spared.add(number)
    found = [number for number, it in everything.items() if run_id in it[3] and number not in spared]
    for number in found:      # it grows while it is read: the children of the children
        found += [child for child, it in everything.items() if it[0] == number and it[1] >= everything[number][1]
                  and child not in spared and child not in found]
    return found


def sweep(run_id):
    """End what a run left behind, and say how much that was."""
    try:
        found = left_behind(programs(), run_id, os.getpid())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return f"What {run_id} left behind could not be looked for, and may still be at work: {error}"
    ended, kept = 0, []
    for number in found:
        try:
            os.kill(number, signal.SIGTERM)      # on Windows this ends it at once
            ended += 1
        except OSError:
            if alive(number):
                kept.append(str(number))
    return f"Stopped {ended} program(s) that {run_id} left behind." + (
        f" Could not stop {len(kept)}, by number: {', '.join(kept)}." if kept else "")


def held(lock):
    """Is a command at work that holds this lock? One that was cut off is not: the system lets go of its lock."""
    if not lock.exists():
        return False
    with timings.alone(lock, wait=False) as free:
        return not free


def being_stopped(folder):
    """Is `d9r team stop` at work on this run? Its main process may be gone then, before its end is recorded."""
    return held(folder / "stop.lock")


def standing(folder):
    """state(), and whether the run is being stopped. A stop may record the end between the two looks, so a run that seems
    dead is looked at once more."""
    how = state(folder)
    stopping = how != "ended" and being_stopped(folder)
    return (state(folder) if how == "dead" and not stopping else how), stopping


def coming_back(folder):
    """Is the engine bringing this run back? Its mark for that, .resuming, is there until the new main process has
    recorded that the run goes on. When that process died before it did, the mark is left over, and means nothing."""
    def written(file):
        try:
            return file.stat().st_mtime
        except OSError:
            return None

    now = time.time()      # before the programs are listed, which can take longer than the mark stays fresh
    asked = written(folder / ".resuming")
    if asked is None:
        return False
    # in the order in which the engine goes on, so that no step is missed: asked for, taken, started
    requests = RUNS.parent / "requests"
    if (requests / f"{folder.name}.json").exists():
        return True
    taken, began = (requests / f"{folder.name}.claimed").exists(), written(folder / "harness.pid")
    started = began is not None and began >= asked
    if taken and not started:
        return True
    try:
        main_process = re.compile(rf"swarm(\.exe)?[\"']? run {re.escape(folder.name)}(?![\w-])")
        if any(main_process.search(line) for _, _, _, line in programs().values()):
            return True
    except (OSError, ValueError, subprocess.SubprocessError):
        try:
            if alive(int((folder / "harness.pid").read_text(encoding="utf-8"))):
                return True
        except (OSError, ValueError):
            pass
    return not started and now - asked < 10      # the engine writes its request right after the mark


def last_coming_back(root):
    """The project's last run, when it is being brought back: it counts as ended until it has started."""
    last = runs(root)[:1]
    return last[0] if last and (held(last[0] / "revive.lock") or coming_back(last[0])) else None


def caught(folder, seconds=60):
    """A run that is coming back, before it is stopped: take the request to start it away while the engine has not taken
    it, or else wait until the run has started. True when it was taken away: the run stays ended."""
    request, mark, end = RUNS.parent / "requests" / f"{folder.name}.json", folder / ".resuming", time.time() + seconds
    while mark.exists() and time.time() < end:
        try:
            request.unlink()      # the engine takes it by renaming it: only one of the two can
            mark.unlink(missing_ok=True)
            return True
        except OSError:
            time.sleep(0.5)
    return False


def in_engine(*parts):
    code, out = run(engine_python(), HERE / "in_engine.py", *parts)
    if code != 0:
        raise Refused(out or f"The swarm engine ended with {code} and did not say why.")
    return out


def stop(args):
    root = project()
    now = one(root, args.run, ("running", "dead")) or (None if args.run else last_coming_back(root))
    if not now:
        raise Refused("The team is not at work for this project." if not args.run else f"This project has no run {args.run}.")
    # held until the end is recorded and the agents' folders are gone: being_stopped() asks for it, a revive gives way to it
    # and no team is started. It waits a second, since whoever asks holds the lock for a moment too
    with timings.alone(now / "stop.lock", wait=1) as mine:
        if not mine:
            raise Refused(f"{now.name} is being stopped already, by an earlier stop. Look with `d9r team status` in a minute.")
        stop_it(root, now)
        print(f"The team has stopped: {now.name} has ended. What was pushed is on GitHub. " + cleared(root), flush=True)
    print(where_it_went(root, now))
    print(its_retrospective(root, now))


def stop_it(root, now):
    """Stop the run and record its end, with no revive at work on it."""
    again = f"Stop it again in a minute: d9r team stop {now.name}"
    if held(now / "revive.lock"):
        print(f"{now.name} is being brought back just now, by `d9r team revive`. It is stopped as soon as that is done or has given way.", flush=True)
    with timings.alone(now / "revive.lock", wait=60) as free:
        if not free:
            raise Refused(f"{now.name} is NOT stopped: a `d9r team revive` is still bringing it back. {again}")
        if state(now) == "ended" and coming_back(now):
            print(f"{now.name} is coming back just now. It is stopped before it starts, or as soon as it has.", flush=True)
            if caught(now):
                return
            if state(now) == "ended" and coming_back(now):
                raise Refused(f"{now.name} is NOT stopped: it is coming back, and has not started yet. {again}. If it has not started by "
                              "then, the engine's supervisor, which starts it, may not be running: neural-swarm up")
        if state(now) == "ended":
            raise Refused(f"{now.name} has ended already.")
        ended = "died" if state(now) == "dead" else "stopped"
        if ended == "stopped":
            engine()
            run(ENGINE, "stop", now.name)
            for _ in range(20):
                if state(now) == "ended":
                    break
                time.sleep(1)
        if state(now) != "ended":          # on Windows the stop kills the main process, and records no end
            print(sweep(now.name), flush=True)
            in_engine(now.name, ended)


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
    world_has_python()
    was, last = one(root, args.run, ("dead",)), runs(root)[:1]
    if not was and not args.run:
        was = last_coming_back(root)
    nothing = ("No run of this project stopped without finishing: there is nothing to bring back."
               + (f" Its last run, {last[0].name}, has ended. To bring it back all the same: d9r team revive {last[0].name}" if last else ""))
    if not was:
        raise Refused(f"This project has no run {args.run}." if args.run else nothing)
    with timings.alone(was / "revive.lock", wait=False) as mine:
        back = not mine or coming_back(was)      # before the state: a run that came back in between is running
        if being_stopped(was):
            raise Refused(f"{was.name} is being stopped, with `d9r team stop`. Nothing was changed.")
        if state(was) == "running":
            raise Refused(f"{was.name} is running.")
        if back:
            raise Refused(f"{was.name} is already resuming: an earlier revive is bringing it back. Nothing was changed. Look with "
                          "`d9r team status` in a minute. If it is not back by then, the engine's supervisor, which starts it, "
                          "may not be running: neural-swarm up")
        if not args.run and state(was) == "ended":      # since it was chosen, by a stop: only its name brings it back
            raise Refused(nothing)
        (was / ".resuming").unlink(missing_ok=True)      # left over, and the engine would refuse because of it
        print(sweep(was.name), flush=True)
        if being_stopped(was):      # typed after this revive: it waits for this one to be done
            raise Refused(f"{was.name} is being stopped, with `d9r team stop`. It was not brought back.")
        print(in_engine(was.name, "died", BACK))
    print(f"{was.name} is back. Look with `d9r team status` in a minute who really came back, and tell the lead who did not.")


def trouble(folder):
    how, stopping = standing(folder)
    if how == "dead" and stopping:
        return None      # its end is recorded in a moment, and the next look says it
    if how == "ended":
        db = events(folder)
        try:
            row = db.execute("select data from events where type = 'run_done' order by id desc limit 1").fetchone()
        finally:
            db.close()
        fields = json.loads(row[0]) if row and row[0] else {}
        asked = fields.get("outcome") == "stopped" and fields.get("ended") != "died"
        return "TEAM FINISHED: " + ("it was stopped on request, and is not to be brought back. " if asked else "") + (
            row[0][:200] if row and row[0] else "")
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


def labelled(label, known, *fields):
    """The open issues with this label that whoever watches does not know of yet. One that has lost the label is known no
    more: when it gets it again, that is news."""
    code, out = run("gh", "issue", "list", "--state", "open", "--label", label, "--json", ",".join(("number", "title", *fields)), timeout=60)
    if code != 0:
        raise OSError(out)
    found = json.loads(out)
    known &= {issue["number"] for issue in found}
    return [issue for issue in found if issue["number"] not in known]


def line(what, issues):
    return f"{what}: " + "; ".join(f"#{issue['number']} {issue['title']}" for issue in issues) if issues else None


def for_owner(known):
    return line("NEEDS OWNER", labelled(rules.NEEDS_OWNER, known))


def no_done_when(known):
    return line("NO DONE WHEN", [issue for issue in labelled(rules.QUEUED, known, "body") if not rules.has_done_when(issue["body"])])


def plan(folder, known):
    """What the lead writes in the team's log first in a run is its plan."""
    logs = labelled(LOG, known)
    if not logs:
        return None
    db = events(folder)
    try:
        began = db.execute("select min(ts) from events").fetchone()[0]
    finally:
        db.close()
    said = json.loads(run("gh", "issue", "view", logs[0]["number"], "--json", "comments", timeout=60)[1])["comments"]
    return line("PLAN", logs[:1]) if any(timings.seconds(one["createdAt"]) >= int(began) for one in said) else None


def watch(args):
    root = project()
    folder = one(root, None, ("running", "dead"))
    if not folder:
        print("The team is not at work for this project.")
        return
    asked, undone, planned = ({int(number) for number in known.split(",") if number.strip()}
                              for known in (args.known, args.known_no_done_when, args.known_plan))
    end, look = time.time() + args.minutes * 60, 0

    def once():
        nonlocal look
        look += 1
        on_github = (lambda: for_owner(asked), lambda: no_done_when(undone), lambda: plan(folder, planned)) if look % 2 else ()      # once a minute
        for check in (lambda: trouble(folder), *on_github):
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
                if again.startswith(("TEAM FINISHED", "TEAM STOPPED")):
                    print(where_it_went(root, folder))
                if again.startswith("TEAM FINISHED"):
                    print(its_retrospective(root, folder))
                return
        time.sleep(args.every)
    print(f"{time.strftime('%H:%M:%S')} WATCH PERIOD OVER: {folder.name} is still running")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    rules.Parser.json, rules.Parser.command = "--json" in argv, "team timings" if argv[:1] == ["timings"] else "team status"
    parser = rules.Parser(prog="d9r team", description="A project's team at work.")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("status", help="is the team at work, and how is it doing").add_argument(
        "--json", action="store_true", help="for another program: one JSON document on stdout and nothing else, with "
        "the project's teams, the agents and limits of each, whether one is at work, and the run with each agent's "
        "state, turns and tokens. A refusal or a failure is such a document too, and its \"result\" says which. "
        "README.md, \"For another program\", has the fields")
    sub = commands.add_parser("start", help="put the project's team to work")
    sub.add_argument("team", nargs="?", help="which team, when the project has several")
    sub.add_argument("--dry-run", action="store_true", help="show what would be started, and start nothing")
    sub.add_argument("--owner-said-yes", action="store_true",
                     help="the owner said yes to starting the team, in this conversation, after hearing its limits")
    sub.add_argument("--owner-said-anyway", action="store_true",
                     help="the owner heard, in this conversation, what this project is behind in, and said to start the team anyway, "
                     "for this one run")
    commands.add_parser("check", help="would the swarm engine take a team's file, with the limits that start gives it").add_argument(
        "team", nargs="?", help="a team of this project, or any team.yaml: this project's team when none is named")
    commands.add_parser("stop", help="stop the team").add_argument("run", nargs="?")
    sub = commands.add_parser("tell", help="a message to the team, from the operator")
    sub.add_argument("text")
    sub.add_argument("--to", default="lead")
    sub = commands.add_parser("watch", help="wait until the team needs attention")
    sub.add_argument("--minutes", type=float, default=240)
    for known, news in (("--known", "NEEDS OWNER"), ("--known-no-done-when", "NO DONE WHEN"), ("--known-plan", "PLAN")):
        sub.add_argument(known, default="", metavar="4,9", help=f"issues that need not be named again after {news}")
    sub.add_argument("--every", type=float, default=30, help=argparse.SUPPRESS)
    sub = commands.add_parser("timings", help="where the time of a run went, and keep it in the run's folder")
    sub.add_argument("run", nargs="?", help="a run of this project: the newest one when none is named")
    sub.add_argument("--json", action="store_true", help="for another program: the document that is kept, and nothing "
                     "else. README.md, \"The timings of a run\", has its fields")
    commands.add_parser("revive", help="bring back a team whose main process died").add_argument("run", nargs="?")
    args = parser.parse_args(argv)
    as_json = getattr(args, "json", False)
    try:
        {"start": start, "check": check_file, "stop": stop, "tell": tell, "watch": watch, "revive": revive,
         "timings": show_timings}.get(args.command, show)(args)
    except Refused as refusal:
        rules.emit(rules.document(rules.Parser.command, "refused", message=str(refusal))) if as_json else print(f"Refused: {refusal}")
        sys.exit(2)
    except Exception as error:  # noqa: BLE001 - another program is told in JSON, whatever went wrong
        if not as_json:
            raise
        rules.emit(rules.document(rules.Parser.command, "failed", message=f"{type(error).__name__}: {error}"))
        sys.exit(1)


if __name__ == "__main__":
    main()
