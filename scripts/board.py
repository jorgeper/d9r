#!/usr/bin/env python
"""The board: every change the Deliverator's agents make to an issue's labels.

The names of the labels are here and in protocol.md, and nowhere else. An agent never types a label's
name: it runs one of these commands, in the repo the issue belongs to. Needs the GitHub CLI, gh, signed in.

    d9r setup                                   make the labels in this repo
    d9r file "<title>" --priority P1 --body-file <file>
    d9r go 7 9                                  the owner said go
    d9r start 7                                 an agent begins to build it
    d9r grades 7 --body-file <file> --approved  write "Done when" into the issue
    d9r ready 7 --as dev-1 --body-file <file>   built and checked
    d9r ask 7 --as dev-1 --body-file <file>     a question for the owner
    d9r note 7 --as thinker --body-file <file>  something an agent adds to the issue: nothing waits
    d9r answer 7 --body "<text>"                the owner's answer. An agent adds --as <its name>
    d9r accept 7                                the owner said yes to the change
    d9r hold 7                                  the owner wants to say yes before this one is merged
    d9r merged 7                                it is on main: close the issue
    d9r gates 7                                 which steps of this issue wait for the owner
    d9r waiting [--everywhere] [--full]         what waits on the owner
    d9r board                                   where the work stands

`d9r` is bin/d9r, beside this folder: put that folder on the PATH, or write python <this file>.
--dry-run before the command's name shows what would be written, and writes nothing.
--repo owner/name works on another repo than the one of this folder.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

PRIORITIES = ("P0", "P1", "P2")
QUEUED, IN_PROGRESS, READY, ACCEPTED = "queued", "in-progress", "ready", "accepted"
GRADES_APPROVED, NEEDS_OWNER, ASK_BEFORE_MERGE = "grades-approved", "needs-owner", "ask-before-merge"

LABELS = {
    "P0": ("b60205", "Must be done first"),
    "P1": ("d93f0b", "Very important"),
    "P2": ("fbca04", "Fit and finish"),
    QUEUED: ("0e8a16", "The owner said go: it waits for an agent"),
    GRADES_APPROVED: ("5319e7", "The owner said yes to its Done when"),
    IN_PROGRESS: ("1d76db", "An agent is building it"),
    READY: ("0052cc", "Built and checked"),
    ACCEPTED: ("006b75", "The owner said yes to the change"),
    NEEDS_OWNER: ("e99695", "Waits on the owner: see the last comment"),
    ASK_BEFORE_MERGE: ("c5def5", "The owner wants to say yes before this one is merged"),
}

DRY = False
REPO = None


class Refused(Exception):
    """A step the protocol does not allow. Its text is for the agent to pass on."""


def gh(*args, mutate=False, check=True):
    cmd = ["gh", *args]
    if REPO and args[0] in ("issue", "label"):
        cmd += ["--repo", REPO]
    if mutate and DRY:
        print("would run: " + " ".join(f'"{a}"' if " " in a else a for a in cmd))
        return ""
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if done.returncode != 0 and check:
        raise RuntimeError(done.stderr.strip() or done.stdout.strip())
    return done.stdout


def issue(number):
    data = json.loads(gh("issue", "view", str(number), "--json", "number,title,body,state,labels,comments,url"))
    data["labels"] = [label["name"] for label in data["labels"]]
    return data


def relabel(number, add=(), remove=(), have=()):
    remove = [name for name in remove if name in have]
    add = [name for name in add if name not in have]
    if not add and not remove:
        return
    args = ["issue", "edit", str(number)]
    for name in add:
        args += ["--add-label", name]
    for name in remove:
        args += ["--remove-label", name]
    try:
        gh(*args, mutate=True)
    except RuntimeError as error:
        if "not found" not in str(error).lower():
            raise
        setup()  # this repo has not got the labels yet
        gh(*args, mutate=True)


def comment(number, text):
    if DRY:
        print(f"would comment on #{number}:\n{text}\n")
        return
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    try:
        gh("issue", "comment", str(number), "--body-file", handle.name, mutate=True)
    finally:
        os.unlink(handle.name)


def text_of(args):
    if args.body_file:
        with open(args.body_file, encoding="utf-8") as handle:
            return handle.read().strip()
    if args.body:
        return args.body.strip()
    raise Refused("Give the text with --body-file <file> or --body \"<text>\".")


def priority(labels):
    return next((name for name in PRIORITIES if name in labels), None)


def gates(labels):
    """Which steps of an issue wait for the owner. protocol.md, "The gates"."""
    top = priority(labels) == "P0"
    return {"grades": top, "accept": top or ASK_BEFORE_MERGE in labels}


def open_issue(number):
    it = issue(number)
    if it["state"] != "OPEN":
        raise Refused(f"#{number} is closed.")
    return it


def last_comment(it, full=False):
    if not it["comments"]:
        return "(no comment says what is needed)"
    lines = it["comments"][-1]["body"].strip().splitlines()
    if full:
        return "\n    ".join(lines)
    return lines[0] if len(lines[0]) <= 200 else lines[0][:197] + "..."


# The commands

def setup(args=None):
    have = {label["name"] for label in json.loads(gh("label", "list", "--limit", "300", "--json", "name") or "[]")}
    made = [name for name in LABELS if name not in have]
    for name in made:      # a label that is there already is the repo's own: its colour and words are left alone
        color, description = LABELS[name]
        gh("label", "create", name, "--color", color, "--description", description, mutate=True)
    print(f"The {len(LABELS)} labels of the protocol are in this repo" + (f": made {', '.join(made)}." if made else ", and none was missing."))


def file(args):
    body = text_of(args) if (args.body or args.body_file) else ""
    cmd = ["issue", "create", "--title", args.title, "--body", body, "--label", args.priority]
    try:
        out = gh(*cmd, mutate=True)
    except RuntimeError as error:
        if "not found" not in str(error).lower():
            raise
        setup()
        out = gh(*cmd, mutate=True)
    print(out.strip() or f"would file: {args.title} ({args.priority})")
    print("It is backlog: nobody's work until the owner says go.")


def go(args):
    for number in args.numbers:
        it = open_issue(number)
        if not priority(it["labels"]):
            raise Refused(f"#{number} has no priority. Ask the owner for one: P0, P1 or P2.")
        ungraded = gates(it["labels"])["grades"] and GRADES_APPROVED not in it["labels"]
        relabel(number, add=[QUEUED] + ([NEEDS_OWNER] if ungraded else []), have=it["labels"])
        if ungraded and NEEDS_OWNER not in it["labels"]:      # so that it is on the list of what waits on the owner
            comment(number, "**d9r:** Grades: this is a P0, and it is not built before the owner has said yes to its Done when.")
        waits = " It waits for the owner's yes on its Done when before it is built." if ungraded else ""
        print(f"#{number} {it['title']}: queued.{waits}")


def start(args):
    it = open_issue(args.number)
    if QUEUED not in it["labels"]:
        raise Refused(f"#{args.number} is not queued. Only the owner says go.")
    if gates(it["labels"])["grades"] and GRADES_APPROVED not in it["labels"]:
        raise Refused(f"#{args.number} is a P0: it waits for the owner's yes on its Done when.")
    relabel(args.number, add=[IN_PROGRESS], remove=[QUEUED], have=it["labels"])
    print(f"#{args.number} {it['title']}: in progress.")


def grades(args):
    it = open_issue(args.number)
    section = "## Done when\n\n" + text_of(args) + "\n"
    body = it["body"] or ""
    pattern = re.compile(r"^## Done when\b.*?(?=^## |\Z)", re.MULTILINE | re.DOTALL)
    body = pattern.sub(lambda _: section + "\n", body) if pattern.search(body) else body.rstrip() + "\n\n" + section
    if DRY:
        print(f"would write into #{args.number}:\n{section}")
    else:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8", newline="\n") as handle:
            handle.write(body.strip() + "\n")
        try:
            gh("issue", "edit", str(args.number), "--body-file", handle.name, mutate=True)
        finally:
            os.unlink(handle.name)
    if args.approved:
        relabel(args.number, add=[GRADES_APPROVED], remove=[NEEDS_OWNER], have=it["labels"])
        print(f"#{args.number}: Done when is written, and approved by the owner.")
    else:
        relabel(args.number, remove=[GRADES_APPROVED], have=it["labels"])
        print(f"#{args.number}: Done when is written as a draft. The owner has not said yes to it.")


def ready(args):
    it = open_issue(args.number)
    waits = gates(it["labels"])["accept"]
    comment(args.number, f"**{args.name}:** {'Accept' if waits else 'Ready'}: {text_of(args)}")
    relabel(args.number, add=[READY] + ([NEEDS_OWNER] if waits else []), remove=[IN_PROGRESS, QUEUED],
            have=it["labels"])
    print(f"#{args.number}: ready. " + ("It waits for the owner's yes before it is merged."
                                         if waits else "No gate: it may be merged."))


def ask(args):
    it = open_issue(args.number)
    comment(args.number, f"**{args.name}:** {args.kind.capitalize()}: {text_of(args)}")
    relabel(args.number, add=[NEEDS_OWNER], have=it["labels"])
    print(f"#{args.number}: it waits on the owner.")


def note(args):
    open_issue(args.number)
    comment(args.number, f"**{args.name}:** {text_of(args)}")
    print(f"#{args.number}: the note is on the issue.")


def answer(args):
    it = open_issue(args.number)
    # Typed by the owner, it is the owner's own comment and needs no name in front.
    comment(args.number, f"**owner, through {args.name}:** {text_of(args)}" if args.name else text_of(args))
    relabel(args.number, remove=[NEEDS_OWNER], have=it["labels"])
    print(f"#{args.number}: the owner's answer is on the issue.")


def accept(args):
    it = open_issue(args.number)
    if READY not in it["labels"]:
        raise Refused(f"#{args.number} is not ready: there is nothing to accept yet.")
    relabel(args.number, add=[ACCEPTED], remove=[NEEDS_OWNER], have=it["labels"])
    print(f"#{args.number} {it['title']}: accepted. It may be merged.")


def back(args):
    """One step back along the path, on the owner's word: ready, in progress, queued, backlog."""
    it = open_issue(args.number)
    have, why = it["labels"], text_of(args) if (args.body or args.body_file) else ""
    signed = f"**owner, through {args.name}:** " if args.name else ""
    if READY in have and not args.to_backlog:
        if not why:
            raise Refused(f"#{args.number} is ready. To send it back, say what is not right: --body \"<the owner's words>\"")
        comment(args.number, f"{signed}Sent back: {why}")
        relabel(args.number, add=[IN_PROGRESS], remove=[READY, ACCEPTED, NEEDS_OWNER], have=have)
        print(f"#{args.number} {it['title']}: sent back. It is in progress again, and the owner's yes to it is gone.")
        return
    if not any(name in have for name in (READY, IN_PROGRESS, QUEUED)):
        raise Refused(f"#{args.number} is in the backlog already: there is no step back from there.")
    if why:
        comment(args.number, f"{signed}{why}")
    if IN_PROGRESS in have and not args.to_backlog:
        relabel(args.number, add=[QUEUED], remove=[IN_PROGRESS, NEEDS_OWNER], have=have)
        print(f"#{args.number} {it['title']}: nobody builds it now. It is queued again, and what was built is on its branch.")
        return
    relabel(args.number, remove=[READY, ACCEPTED, IN_PROGRESS, QUEUED, NEEDS_OWNER], have=have)
    print(f"#{args.number} {it['title']}: the go is taken back. It is backlog: nobody's work until the owner says go.")


def close(args):
    """Off the path without being built: folded into another issue, a duplicate, or not wanted."""
    it = open_issue(args.number)
    have, why = it["labels"], text_of(args) if (args.body or args.body_file) else ""
    if not args.into and not why:
        raise Refused("Say why it is closed without being built: --into <the issue it is now part of>, or --body \"<why>\"")
    if (IN_PROGRESS in have or READY in have) and not args.yes:
        raise Refused(f"#{args.number} is {'ready' if READY in have else 'being built'}: closing it throws that work away. "
                      "Ask the owner; on a yes: the same command with --yes")
    if args.into:
        other = issue(args.into)
        if other["state"] != "OPEN":
            raise Refused(f"#{args.into} is closed: nothing can become part of it.")
        why = f"It is part of #{args.into} ({other['title']}) from now on." + (f" {why}" if why else "")
    signed = f"**owner, through {args.name}:** " if args.name else ""
    comment(args.number, f"{signed}Closed without being built. {why}")
    relabel(args.number, remove=[READY, ACCEPTED, IN_PROGRESS, QUEUED, NEEDS_OWNER, ASK_BEFORE_MERGE], have=have)
    gh("issue", "close", str(args.number), "--reason", "not planned", mutate=True)
    print(f"#{args.number} {it['title']}: closed without being built. {why}")


def merged(args):
    it = open_issue(args.number)
    if READY not in it["labels"]:
        raise Refused(f"#{args.number} is not ready.")
    if gates(it["labels"])["accept"] and ACCEPTED not in it["labels"]:
        raise Refused(f"#{args.number} waits for the owner's yes before it is merged.")
    relabel(args.number, remove=[READY, NEEDS_OWNER], have=it["labels"])
    gh("issue", "close", str(args.number), mutate=True)
    print(f"#{args.number} {it['title']}: merged and closed.")


def hold(args):
    it = open_issue(args.number)
    if args.off:
        relabel(args.number, remove=[ASK_BEFORE_MERGE], have=it["labels"])
        still = " It is a P0, so it waits for the owner's yes all the same." if priority(it["labels"]) == "P0" else ""
        print(f"#{args.number} {it['title']}: the hold is off.{still}")
        return
    relabel(args.number, add=[ASK_BEFORE_MERGE], have=it["labels"])
    print(f"#{args.number} {it['title']}: it waits for the owner's yes before it is merged.")


def set_priority(args):
    it = open_issue(args.number)
    was = priority(it["labels"])
    if was == args.priority:
        print(f"#{args.number} {it['title']}: it is {was} already.")
        return
    ungraded = args.priority == "P0" and QUEUED in it["labels"] and GRADES_APPROVED not in it["labels"]
    relabel(args.number, add=[args.priority] + ([NEEDS_OWNER] if ungraded else []),
            remove=[name for name in PRIORITIES if name != args.priority], have=it["labels"])
    if ungraded and NEEDS_OWNER not in it["labels"]:
        comment(args.number, "**d9r:** Grades: this is a P0 now, and it is not built before the owner has said yes to its Done when.")
    gate = gates([args.priority])
    print(f"#{args.number} {it['title']}: {args.priority}" + (f", was {was}" if was else "") + ". "
          + ("It waits for the owner's yes on its Done when before it is built, and again before it is merged."
             if gate["grades"] else "No gate of its own."))


def show_gates(args):
    it = issue(args.number)
    which = gates(it["labels"])
    print(f"#{args.number} {it['title']} ({priority(it['labels']) or 'no priority'})")
    print("  waits for the owner's yes on Done when before it is built: " + ("yes" if which["grades"] else "no"))
    print("  waits for the owner's yes before it is merged: " + ("yes" if which["accept"] else "no"))


def waiting(args):
    if args.everywhere:
        login = gh("api", "user", "--jq", ".login").strip()
        found = json.loads(gh("search", "issues", "--owner", login, "--label", NEEDS_OWNER, "--state", "open",
                              "--limit", "100", "--json", "number,title,repository"))
        rows = [(item["repository"]["nameWithOwner"], item["number"], item["title"]) for item in found]
    else:
        found = json.loads(gh("issue", "list", "--label", NEEDS_OWNER, "--state", "open", "--limit", "100",
                              "--json", "number,title"))
        rows = [(None, item["number"], item["title"]) for item in found]
    if not rows:
        print("Nothing waits on the owner.")
        return
    global REPO
    for repo, number, title in sorted(rows, key=lambda row: (row[0] or "", row[1])):
        if repo:
            REPO = repo
        print(f"{repo + ' ' if repo else ''}#{number} {title}\n    {last_comment(issue(number), args.full)}")


def board(args):
    found = json.loads(gh("issue", "list", "--state", "open", "--limit", "200", "--json", "number,title,labels"))
    groups = {NEEDS_OWNER: [], READY: [], IN_PROGRESS: [], QUEUED: [], "backlog": []}
    for item in found:
        labels = [label["name"] for label in item["labels"]]
        line = f"  #{item['number']} {item['title']} ({priority(labels) or 'no priority'})"
        if NEEDS_OWNER in labels:
            groups[NEEDS_OWNER].append(line)
        state = next((name for name in (READY, IN_PROGRESS, QUEUED) if name in labels), "backlog")
        groups[state].append(line)
    for name, lines in groups.items():
        print(f"{name}: {len(lines)}")
        if name != "backlog":
            print("\n".join(lines) if lines else "  (none)")


def main():
    global DRY, REPO
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="d9r", description="The board of the Deliverator: the labels of protocol.md.")
    parser.add_argument("--dry-run", action="store_true", help="show what would be written, and write nothing")
    parser.add_argument("--repo", help="owner/name, when it is not the repo of this folder")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, run, number=False, text=False, name_needed=False):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run)
        if number:
            sub.add_argument("number", type=int)
        if name_needed:
            sub.add_argument("--as", dest="name", required=True, help="the agent's name, as it signs its comments")
        if text:
            sub.add_argument("--body")
            sub.add_argument("--body-file")
        return sub

    command("setup", setup)
    sub = command("file", file, text=True)
    sub.add_argument("title")
    sub.add_argument("--priority", choices=PRIORITIES, required=True)
    command("go", go).add_argument("numbers", type=int, nargs="+")
    command("start", start, number=True)
    command("grades", grades, number=True, text=True).add_argument("--approved", action="store_true")
    command("ready", ready, number=True, text=True, name_needed=True)
    command("ask", ask, number=True, text=True, name_needed=True).add_argument(
        "--kind", choices=("question", "grades", "accept"), default="question")
    command("note", note, number=True, text=True, name_needed=True)
    command("answer", answer, number=True, text=True).add_argument(
        "--as", dest="name", help="the agent that heard the answer. Left out when the owner types it")
    command("accept", accept, number=True)
    command("merged", merged, number=True)
    sub = command("back", back, number=True, text=True)
    sub.add_argument("--to-backlog", action="store_true", help="all the way back, not one step")
    sub.add_argument("--as", dest="name", help="the agent that heard the owner. Left out when the owner types it")
    sub = command("close", close, number=True, text=True)
    sub.add_argument("--into", type=int, help="the issue this one is now part of")
    sub.add_argument("--yes", action="store_true", help="the owner said yes to throwing away work that was begun")
    sub.add_argument("--as", dest="name", help="the agent that heard the owner. Left out when the owner types it")
    command("hold", hold, number=True).add_argument("--off", action="store_true", help="take the hold off again")
    command("priority", set_priority, number=True).add_argument("priority", choices=PRIORITIES)
    command("gates", show_gates, number=True)
    sub = command("waiting", waiting)
    sub.add_argument("--everywhere", action="store_true", help="every repo of the owner's, not only this one")
    sub.add_argument("--full", action="store_true", help="the whole of what is asked, not only its first line")
    command("board", board)

    args = parser.parse_args()
    DRY, REPO = args.dry_run, args.repo
    try:
        args.run(args)
    except Refused as refusal:
        print(f"Refused: {refusal}")
        sys.exit(2)
    except RuntimeError as error:
        print(f"gh failed: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
