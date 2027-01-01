#!/usr/bin/env python
"""The teams of a project, and the reference teams they are copied from.

A reference team is a working team kept in this plugin, in teams/<name>/. It names no project. A
project's team is a copy of one, or a team made for that project alone, in the repo's team/<name>/.

    d9r team                        the reference teams, and the teams this project has
    d9r team add factory            copy the reference team "factory" into this project
    d9r team add factory --as dev   the same, under another name here
    d9r team update factory         bring this project's copy up to its reference
    d9r team update factory --carried-over   what the reference has new was brought by hand into a copy that was changed here
    d9r team remove factory         take a team out of this project
    d9r team status                 is the team at work, and how is it doing
    d9r team stop                   stop it
    d9r team tell "<text>"          a message to the team's lead
    d9r team timings [run]          where the time of a run went

The last four, and the orchestrator's start, watch and revive, are in running.py.

A copy remembers where it came from, in reference.json in its folder. So `d9r team` can say when the
reference has changed since, and when the copy was changed here.
"""
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
REFERENCES = PLUGIN / "teams"
ORIGIN = "reference.json"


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


def digest(folder):
    """One number for everything in a team's folder, so that two copies can be compared."""
    total = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name != ORIGIN and "__pycache__" not in path.parts:
            total.update(path.relative_to(folder).as_posix().encode())
            total.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return total.hexdigest()[:16]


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
    if not origin or not reference.is_dir() or digest(reference) == origin["digest"]:
        return None
    here = digest(folder) != origin["digest"]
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
        if digest(folder) != origin["digest"]:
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


def update(args):
    target = mine(args.name)
    origin = origin_of(target)
    if not origin:
        raise Refused(f"The team \"{args.name}\" was made for this project, from no reference: there is nothing to bring it up to.")
    reference = REFERENCES / origin["reference"]
    if not reference.is_dir():
        raise Refused(f"The reference team \"{origin['reference']}\" is no longer in the Deliverator.")
    if digest(reference) == origin["digest"]:
        print(f"The team \"{args.name}\" is up to date with the reference {reference.name}."
              + (" It was changed here." if digest(target) != origin["digest"] else ""))
        return
    if digest(target) != origin["digest"]:
        if not args.carried_over:
            raise Refused(f"The team \"{args.name}\" was changed in this project, and its reference has changed too. A copy over "
                          "it would lose what was changed here. To bring the two together, say \"bring this project up to "
                          f"date\": the d9r:setup skill. Then: d9r team update {args.name} --carried-over")
        write_origin(target, reference)
        print(f"Recorded: the team \"{args.name}\" has what is new in the reference {reference.name} of d9r {plugin_version()}, "
              "brought in by hand. None of its other files was touched. It is not committed.")
        return
    shutil.rmtree(target)
    shutil.copytree(reference, target, ignore=shutil.ignore_patterns("__pycache__"))
    write_origin(target, reference)
    print(f"The team \"{args.name}\" is now the reference {reference.name} of d9r {plugin_version()}. It is not committed. "
          "A team that is at work keeps the files it started with.")


def remove(args):
    target = mine(args.name)
    origin = origin_of(target)
    if (not origin or digest(target) != origin["digest"]) and not args.yes:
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
    if argv and argv[0] in ("status", "start", "stop", "tell", "watch", "revive", "timings"):
        import running
        return running.main(argv)
    parser = argparse.ArgumentParser(prog="d9r team", description="A project's teams, and the reference teams.")
    commands = parser.add_subparsers(dest="command")
    sub = commands.add_parser("add", help="copy a reference team into this project")
    sub.add_argument("reference")
    sub.add_argument("--as", dest="name", help="the team's name in this project, when not the reference's")
    sub = commands.add_parser("update", help="bring a team of this project up to its reference")
    sub.add_argument("name")
    sub.add_argument("--carried-over", action="store_true", help="what is new in the reference was brought by hand into a copy that was changed here")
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
