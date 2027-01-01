#!/usr/bin/env python
"""The teams of a project, and the reference teams they are copied from.

A reference team is a working team kept in this plugin, in teams/<name>/. It names no project. A
project's team is a copy of one, or a team made for that project alone, in the repo's team/<name>/.

    d9r team                        the reference teams, and the teams this project has
    d9r team add factory            copy the reference team "factory" into this project
    d9r team add factory --as dev   the same, under another name here
    d9r team update factory         bring this project's copy up to its reference, and keep what was changed here. Where
                                    both changed the same place, the project's words stay and the place is said
    d9r team update factory --carried-over   those places were settled by hand. Refused when the update did not name them
                                    against the version that is installed now
    d9r team remove factory         take a team out of this project
    d9r team status                 is the team at work, and how is it doing
    d9r team stop                   stop it
    d9r team tell "<text>"          a message to the team's lead
    d9r team timings [run]          where the time of a run went
    d9r team check [team or file]   would the swarm engine take its team.yaml, with the limits it is started with

The last five, and the orchestrator's start, watch and revive, are in running.py.

A copy remembers where it came from, in reference.json in its folder. So `d9r team` can say when the
reference has changed since, and when the copy was changed here. After an update that left places to
settle, it also holds which reference those were named against, as "named".
"""
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

import together

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
REFERENCES = PLUGIN / "teams"
ORIGIN = "reference.json"
# The first is the one that is recorded. The others were, by the system a copy was made on: Windows, then Mac and Linux
ORDERS = (str, pathlib.PureWindowsPath, pathlib.PurePosixPath)


class Refused(Exception):
    pass


def project():
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode != 0:
        raise Refused("This folder is not in a git repo: there is no project here.")
    return pathlib.Path(done.stdout.strip())


def plugin_version():
    try:
        return json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "unknown"


def digest(folder, order=ORDERS[0]):
    """One number for everything in a team's folder, the same on every system, so that two copies can be compared."""
    total = hashlib.sha256()
    for name in sorted(files_in(folder), key=order):
        total.update(name.encode())
        total.update((folder / name).read_bytes().replace(b"\r\n", b"\n"))
    return total.hexdigest()[:16]


def is_what(folder, recorded):
    """Is this folder what was recorded, in whichever order that was counted?"""
    return any(digest(folder, order) == recorded for order in ORDERS)


def first_line(folder):
    readme = folder / "README.md"
    if not readme.is_file():
        return ""
    for line in readme.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


def folders(parent):
    return sorted(path for path in parent.iterdir() if path.is_dir()) if parent.is_dir() else []


def behind(folder):
    """Has the reference of this copy changed since? (what, how it is brought up to date), or None."""
    origin = origin_of(folder)
    reference = REFERENCES / origin["reference"] if origin else None
    if not origin or not reference.is_dir() or is_what(reference, origin["digest"]):
        return None
    here = not is_what(folder, origin["digest"])
    return (f"the reference {reference.name} has changed since" + (", and so has this project's copy" if here else ""),
            "Both were changed, so the two are brought together: say \"bring this project up to date\", the d9r:setup skill" if here
            else f"To bring it up to date: d9r team update {folder.name}")


def show(args):
    references = folders(REFERENCES)
    print("Reference teams, in the Deliverator:")
    for folder in references:
        print(f"  {folder.name}: {first_line(folder)}")
    if not references:
        print("  (none yet)")
    try:
        teams = folders(project() / "team")
    except Refused:
        print("\nThis folder is not in a project.")
        return
    print("\nThis project's teams:")
    for folder in teams:
        origin = origin_of(folder)
        if not origin:
            print(f"  {folder.name}: made for this project, from no reference")
            continue
        notes, late = [], behind(folder)
        reference = REFERENCES / origin["reference"]
        if not reference.is_dir():
            notes.append("that reference is no longer in the Deliverator")
        elif late:
            notes.append("the reference has changed since")
        if not is_what(folder, origin["digest"]):
            notes.append("changed here")
        print(f"  {folder.name}: from the reference {origin['reference']} of d9r {origin['d9r']}"
              + (" (" + ", ".join(notes) + ")" if notes else " (the same as the reference)"))
        if late:
            print(f"    It is BEHIND. {late[1]}")
    if not teams:
        print("  (none: nothing can be built here until it has one. d9r team add <reference>)")
    else:
        print("\nWhether a team is at work: d9r team status")


def add(args):
    reference = REFERENCES / args.reference
    if not reference.is_dir():
        names = ", ".join(folder.name for folder in folders(REFERENCES)) or "none yet"
        raise Refused(f"There is no reference team \"{args.reference}\". The reference teams: {names}.")
    name = args.name or args.reference
    target = project() / "team" / name
    if target.exists():
        raise Refused(f"This project already has a team \"{name}\", in {target.relative_to(project()).as_posix()}. "
                      "Pick another name with --as, or remove that folder first.")
    shutil.copytree(reference, target, ignore=shutil.ignore_patterns("__pycache__"))
    write_origin(target, reference)
    print(f"The team \"{name}\" is in {target.relative_to(project()).as_posix()}, "
          f"from the reference {args.reference} of d9r {plugin_version()}.")
    print("It is not committed. Its README.md says what it needs from this project, and what is left open.")


def origin_of(folder):
    try:
        return json.loads((folder / ORIGIN).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def mine(name):
    target = project() / "team" / name
    if not target.is_dir():
        raise Refused(f"This project has no team \"{name}\".")
    return target


def write_origin(target, reference):
    (target / ORIGIN).write_text(json.dumps(
        {"reference": reference.name, "d9r": plugin_version(), "digest": digest(reference)}, indent=2) + "\n",
        encoding="utf-8")


def write_named(target, origin, reference):
    """What both changed was named to the owner, against this very reference: --carried-over settles that, and nothing newer."""
    (target / ORIGIN).write_text(json.dumps({**origin, "named": digest(reference)}, indent=2) + "\n", encoding="utf-8")


def files_in(folder):
    return {path.relative_to(folder).as_posix() for path in folder.rglob("*")
            if path.is_file() and path.name != ORIGIN and "__pycache__" not in path.parts}


def came_from(names, reference, origin):
    """These files of the reference as this project got them, None for one that it did not have then."""
    files = {name: together.before(f"teams/{reference.name}/{name}", origin["d9r"]) for name in names}
    with tempfile.TemporaryDirectory() as home:
        for name, text in files.items():
            if text is not None:
                together.write(pathlib.Path(home) / name, text)
        # a copy that was not made from a release has the number of the release before it
        if not is_what(pathlib.Path(home), origin["digest"]):
            raise together.NotKnown("the team of that version is not what this project got")
    return files


def bring_together(target, reference, origin):
    """Bring what the reference has new into a copy that was changed here. Each file where both changed one place."""
    try:
        files = came_from(sorted(files_in(target) | files_in(reference)), reference, origin)
        found = {name: together.bring(target / name, reference / name, base) for name, base in files.items()}
    except together.NotKnown as why:
        write_named(target, origin, reference)
        raise Refused(f"The team \"{target.name}\" was changed in this project, and its reference has changed too. The version both "
                      f"came from, d9r {origin['d9r']}, is not on GitHub, or GitHub could not be asked, so none of its files was changed: {why}\n"
                      f"Compare it by hand with {reference.as_posix()}, and then: d9r team update {target.name} --carried-over") from None
    for name, (text, _) in found.items():
        together.write(target / name, text)
    return {name: places for name, (_, places) in found.items() if places}


def update(args):
    target = mine(args.name)
    origin = origin_of(target)
    if not origin:
        raise Refused(f"The team \"{args.name}\" was made for this project, from no reference: there is nothing to bring it up to.")
    reference = REFERENCES / origin["reference"]
    if not reference.is_dir():
        raise Refused(f"The reference team \"{origin['reference']}\" is no longer in the Deliverator.")
    if is_what(reference, origin["digest"]):
        print(f"The team \"{args.name}\" is up to date with the reference {reference.name}."
              + (" It was changed here." if not is_what(target, origin["digest"]) else ""))
        return
    settled = args.carried_over and origin.get("named") == digest(reference)
    if settled or not is_what(target, origin["digest"]):
        if args.carried_over and not settled:
            raise Refused(f"Nothing was recorded. The team \"{args.name}\" and its reference were both changed, and no update has named where "
                          f"against the version that is installed now, d9r {plugin_version()}: what is new in it would be lost without a word.\n"
                          f"Run this first: d9r team update {args.name}. When each place it names is settled: "
                          f"d9r team update {args.name} --carried-over")
        meet = {} if settled else bring_together(target, reference, origin)
        for name, places in meet.items():
            together.say(name, places)
        if meet:
            write_named(target, origin, reference)
            print(f"All else that is new is in the team \"{args.name}\", and what was changed here is kept. It is not committed. "
                  f"When each of these places is settled: d9r team update {args.name} --carried-over")
            return
        write_origin(target, reference)
        print(f"The team \"{args.name}\" has what is new in the reference {reference.name} of d9r {plugin_version()}, and what was "
              "changed here is kept. It is not committed. A team that is at work keeps the files it started with.")
        return
    shutil.rmtree(target)
    shutil.copytree(reference, target, ignore=shutil.ignore_patterns("__pycache__"))
    write_origin(target, reference)
    print(f"The team \"{args.name}\" is now the reference {reference.name} of d9r {plugin_version()}. It is not committed. "
          "A team that is at work keeps the files it started with.")


def remove(args):
    target = mine(args.name)
    origin = origin_of(target)
    if (not origin or not is_what(target, origin["digest"])) and not args.yes:
        raise Refused(f"The team \"{args.name}\" " + ("was made for this project" if not origin else "was changed in this project")
                      + ": what is in it is nowhere else, unless it is committed. To remove it all the same: "
                      f"d9r team remove {args.name} --yes")
    shutil.rmtree(target)
    if not any((project() / "team").iterdir()):
        (project() / "team").rmdir()
    import running
    print(f"The team \"{args.name}\" is out of this project. The removal is not committed. " + running.cleared(project()))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("status", "start", "check", "stop", "tell", "watch", "revive", "timings"):
        import running
        return running.main(argv)
    parser = argparse.ArgumentParser(prog="d9r team", description="A project's teams, and the reference teams.")
    commands = parser.add_subparsers(dest="command")
    sub = commands.add_parser("add", help="copy a reference team into this project")
    sub.add_argument("reference")
    sub.add_argument("--as", dest="name", help="the team's name in this project, when not the reference's")
    sub = commands.add_parser("update", help="bring a team of this project up to its reference, and keep what was changed here")
    sub.add_argument("name")
    sub.add_argument("--carried-over", action="store_true", help="each place where both were changed was settled by hand")
    sub = commands.add_parser("remove", help="take a team out of this project")
    sub.add_argument("name")
    sub.add_argument("--yes", action="store_true", help="also when what is in it is nowhere else")
    args = parser.parse_args(argv)
    try:
        {"add": add, "update": update, "remove": remove}.get(args.command, show)(args)
    except Refused as refusal:
        print(f"Refused: {refusal}")
        sys.exit(2)


if __name__ == "__main__":
    main()
