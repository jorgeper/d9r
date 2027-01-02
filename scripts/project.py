#!/usr/bin/env python
"""A project's page, d9r.md, and the project types it can be copied from.

Everything that differs from one project to the next is in the project's own repo: its page, d9r.md,
at the top, and whatever scripts the page names. A project type (a web game, a command-line tool)
is a reference kept in this plugin, in project-types/<type>/: a page that is filled in as far as it is
true for every project of that type, and the files such a project needs. It names no project.

    d9r project                 the types there are, and how this project's page stands
    d9r project add <type>      copy that type's page and files into this project
    d9r project update          bring this project's files up to the type, and keep what was changed here. Where both changed
                                the same place, the project's words stay and the place is said
    d9r project update --carried-over   those places were settled by hand. Refused when the update did not name them against
                                the version that is installed now

A type's folder mirrors a repo: each file in it goes to the same place in the project. Its README.md
is about the type, and is not copied. .d9r/type.json in the project says which type it came from, and
after an update that left places to settle, which file of the type those were named against, as "named".
"""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

import check
import together

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
TYPES = PLUGIN / "project-types"
PAGE = "d9r.md"
ORIGIN = pathlib.Path(".d9r") / "type.json"
PARTS = ("Run it", "Check it", "Try a change", "Do not change", "Limits", "Team", "Release", "Install")
TEST_COPY = ("Start a test copy", "Clean up after it", "Kept apart from", "Stand-ins", "Page driver")    # protocol.md, "The test copy"
NEEDED = {"Run it": "a team cannot start the project", "Check it": "nobody can tell whether a change is ready",
          "Try a change": "nobody can try the whole, by a test or by hand", "Release": "no version can be cut",
          "Install": "nothing can be installed"}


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


def mark(path):
    return mark_of(path.read_bytes())


def mark_of(text):
    return hashlib.sha256(text.replace(b"\r\n", b"\n")).hexdigest()[:16]


def files_of(kind):
    """Each file of a type, as its place in a project."""
    return sorted(path.relative_to(kind).as_posix() for path in kind.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts and path.relative_to(kind).as_posix() != "README.md")


def first_line(folder):
    readme = folder / "README.md"
    for line in readme.read_text(encoding="utf-8").splitlines() if readme.is_file() else []:
        if line.strip() and not line.startswith("#"):
            return line.strip()
    return ""


def types():
    return sorted(folder for folder in TYPES.iterdir() if (folder / PAGE).is_file()) if TYPES.is_dir() else []


def origin_of(root):
    try:
        return json.loads((root / ORIGIN).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def parts_of(text):
    """Each part of a page: its heading, and what is under it."""
    found = {}
    for match in re.finditer(r"^## (.+?)\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M):
        found[match.group(1).strip()] = match.group(2).strip()
    return found


def no_test_copy(text):
    """What a page's "Try a change" does not say of protocol.md, "The test copy". "none yet" says it."""
    part = parts_of(text).get("Try a change")
    if not part:
        return []
    rows = [[cell.strip("* ") for cell in check.split(line)[1:3]] for line in part.splitlines() if line.startswith("|")]
    there = [row[0].lower() for row in rows if len(row) == 2 and row[1]]
    lacks = [name for name in TEST_COPY if not any(label.startswith(name.lower()) for label in there)]
    return [f"\"Try a change\" has no row for: {', '.join(lacks)}. The table is in protocol.md, \"The test copy\", and what "
            "the project has not got yet is written \"none yet\""] if lacks else []


def behind(text):
    """What in a page does not follow protocol.md, "The levels of test" and "The test copy"."""
    part, found, said = parts_of(text).get("Check it"), check.levels(text), no_test_copy(text)
    if part and not found:
        return [*said, "\"Check it\" has no table of the levels of test that d9r check can read"]
    if re.search(r"^\|.*who runs it", part or "", re.I | re.M):
        said.append("\"Check it\" has a column for who runs each level: the protocol says that now, and the column comes out")
    missing = [name for level, name in check.LEVELS.items() if level not in found]
    if part and missing:
        said.append(f"\"Check it\" has no row for: {', '.join(missing)}. What each level is, is in protocol.md, \"The levels of test\", and "
                    "one that the project has not got yet is written \"none yet\"")
    for level, row in found.items():
        name = check.LEVELS[level].lower()
        try:
            takes_files = any(map(check.OPEN.search, re.findall(r"`[^`]+`", row["command"])))
            check.commands(text, level, ["x"] if takes_files else [])
        except check.NotThere:
            continue
        except check.Refused:
            said.append(f"d9r check cannot run the {name}: its cell holds more than commands in backticks")
            continue
        if "measured 2" not in row["takes"]:
            said.append(f"the time of the {name} was not measured: d9r check {level}{' <files>' if takes_files else ''} --write")
    return said


def changed_here(root, origin):
    return sorted(name for name, was in origin["files"].items() if (root / name).is_file() and mark(root / name) != was)


def both_changed(root, kind, origin):
    """Each file that the type and this project both changed since. One that was taken out here is one of them."""
    found = []
    for name in files_of(kind):
        new, was, target = mark(kind / name), origin["files"].get(name), root / name
        if was != new and (mark(target) not in (was, new) if target.exists() else was is not None):
            found.append(name)
    return found


def behind_type(root):
    """Where the type this project came from has changed since: each as (what, how it is brought up to date)."""
    origin = origin_of(root)
    kind = TYPES / origin["type"] if origin else None
    if not origin or not kind.is_dir():
        return []
    moved = {name for name in files_of(kind) if origin["files"].get(name) != mark(kind / name)}
    by_hand = set(both_changed(root, kind, origin))
    said = []
    if moved - by_hand:
        said.append((f"the type has changed since, in {', '.join(sorted(moved - by_hand))}", "To bring it up to date: d9r project update"))
    if by_hand:
        said.append((f"the type has changed since, in {', '.join(sorted(by_hand))}, and so has this project's",
                     "The two are brought together: say \"bring this project up to date\", the d9r:setup skill"))
    return said


def all_behind(root):
    """Everything this project's page is behind in, its type or the protocol: what `d9r project` calls BEHIND."""
    return ([what for what, _ in behind_type(root)]
            + [f"behind the protocol, {what}" for what in behind((root / PAGE).read_text(encoding="utf-8"))])


def show(args):
    print("Project types, in the Deliverator:")
    for folder in types():
        print(f"  {folder.name}: {first_line(folder)}")
    if not types():
        print("  (none yet)")
    try:
        root = project()
    except Refused:
        print("\nThis folder is not in a project.")
        return
    page = root / PAGE
    if not page.is_file():
        print(f"\nThis project has no page, {PAGE}: no agent knows how it is run, checked, released or installed. "
              "d9r project add <type>")
        return
    origin = origin_of(root)
    print(f"\nThis project's page, {PAGE}: " + (f"from the type {origin['type']} of d9r {origin['d9r']}." if origin
                                                 else "written for this project, from no type."))
    if origin:
        kind = TYPES / origin["type"]
        if not kind.is_dir():
            print("  That type is no longer in the Deliverator.")
        for what, how in behind_type(root):
            print(f"  It is BEHIND: {what}. {how}")
        here = changed_here(root, origin)
        if kind.is_dir() and here:
            print(f"  Changed here, as it should be where the project differs: {', '.join(here)}.")
    text = page.read_text(encoding="utf-8")
    for what in behind(text):
        print(f"  It is BEHIND the protocol: {what}.")
    parts = parts_of(text)
    open_parts = [name for name, body in parts.items() if re.search(r"^TODO:", body, re.M)]
    missing = [f"{name} ({why})" for name, why in NEEDED.items() if not parts.get(name)]
    if open_parts:
        print(f"  Still to be written: {', '.join(open_parts)}.")
    if missing:
        print(f"  Not there: {'; '.join(missing)}.")
    if not open_parts and not missing:
        print("  Every part an agent needs is written.")


def add(args):
    kind = TYPES / args.type
    if not (kind / PAGE).is_file():
        raise Refused(f"There is no project type \"{args.type}\". The types: "
                      f"{', '.join(folder.name for folder in types()) or 'none yet'}.")
    root = project()
    names = files_of(kind)
    there = [name for name in names if (root / name).exists()]
    if there:
        raise Refused(f"This project already has {', '.join(there)}. Nothing was copied: a file of the project's is "
                      "never written over. Move it away first, or bring the two together by hand.")
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kind / name, root / name)
    (root / ORIGIN).parent.mkdir(exist_ok=True)
    (root / ORIGIN).write_text(json.dumps({"type": args.type, "d9r": plugin_version(),
                                           "files": {name: mark(kind / name) for name in names}}, indent=2) + "\n",
                               encoding="utf-8")
    print(f"This project is now of the type {args.type}: {', '.join(names)}. Nothing is committed.")
    print("What is true for this project only is still to be written into its page: d9r project")


def came_from(origin, name):
    """A file of the type as this project got it, or None when the type had no such file then."""
    was = origin["files"].get(name)
    if was is None:
        return None
    text = together.before(f"project-types/{origin['type']}/{name}", origin["d9r"])
    # a copy that was not made from a release has the number of the release before it
    if text is None or mark_of(text) != was:
        raise together.NotKnown(f"{name} of d9r {origin['d9r']} is not what this project got")
    return text


def update(args):
    root = project()
    origin = origin_of(root)
    if not origin:
        raise Refused("This project's page came from no type: there is nothing to bring it up to.")
    kind = TYPES / origin["type"]
    if not kind.is_dir():
        raise Refused(f"The type \"{origin['type']}\" is no longer in the Deliverator.")
    both, named = both_changed(root, kind, origin), origin.pop("named", {})
    if args.carried_over:
        unnamed = [name for name in both if named.get(name) != mark(kind / name)]
        if unnamed:
            raise Refused(f"Nothing was recorded. This project and its type both changed {', '.join(unnamed)}, and no update has named where "
                          f"against the version that is installed now, d9r {plugin_version()}: what is new in it would be lost without a "
                          "word.\nRun this first: d9r project update. When each place it names is settled: d9r project update --carried-over")
    done, kept, meet, same = [], [], {}, 0
    for name in files_of(kind):
        new, was, target = mark(kind / name), origin["files"].get(name), root / name
        if was == new:
            same += 1
        elif args.carried_over and named.get(name) == new:
            origin["files"][name] = new
            done.append(f"{name} (by hand)")
        elif name not in both:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(kind / name, target)
            origin["files"][name] = new
            done.append(name)
        elif not target.exists():
            meet[name] = [(together.TAKEN_OUT, together.CHANGED)]
        else:
            try:
                text, places = together.bring(target, kind / name, came_from(origin, name))
            except together.NotKnown:
                kept.append(name)
                continue
            together.write(target, text)
            if places:
                meet[name] = places
            else:
                origin["files"][name] = new
                done.append(f"{name} (what was changed here is kept)")
    if not kept and not meet:
        origin["d9r"] = plugin_version()
    else:
        origin["named"] = {name: mark(kind / name) for name in (*meet, *kept)}
    (root / ORIGIN).write_text(json.dumps(origin, indent=2) + "\n", encoding="utf-8")
    print(f"Brought up to the type {origin['type']}: {', '.join(done) or 'nothing'}." + (f" {same} file(s) were up to date." if same else ""))
    for name, places in meet.items():
        together.say(name, places)
    if meet:
        there = [name for name in meet if (root / name).exists()]
        print((f"All else that is new is in {', '.join(there)}. " if there else "")
              + "When each of these places is settled: d9r project update --carried-over")
    if kept:
        print(f"Left as they are, because they were changed in this project and in the type, and the version both came from "
              f"is not on GitHub, or GitHub could not be asked: {', '.join(kept)}. Compare each with {(kind).as_posix()}/<file> and carry over by hand what the project wants. "
              "Then: d9r project update --carried-over")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="d9r project", description="A project's page, and the project types.")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("add", help="copy a type's page and files into this project").add_argument("type")
    commands.add_parser("update", help="bring this project's files up to the type, and keep what was changed here").add_argument(
        "--carried-over", action="store_true", help="each place where both were changed was settled by hand")
    args = parser.parse_args(argv)
    try:
        {"add": add, "update": update}.get(args.command, show)(args)
    except Refused as refusal:
        print(f"Refused: {refusal}")
        sys.exit(2)


if __name__ == "__main__":
    main()
