#!/usr/bin/env python
"""The board: every change the Deliverator's agents make to an issue's labels.

The names of the labels are here and in protocol.md, and nowhere else. An agent never types a label's
name: it runs one of these commands, in the repo the issue belongs to. Needs the GitHub CLI, gh, signed in.

    d9r setup                                   make the labels in this repo
    d9r file "<title>" --priority P1 --body-file <file>
    d9r go 7 9 --suggest-no-tester "9: a text"  the owner said go. What an agent suggests about a tester, and why
    d9r go 7 9 --owner-said-no-tester 9         the same, and what the owner said about one
    d9r go 7 9 --in-a-row                       the same, and the owner ordered to build them one after the other
    d9r start 7                                 an agent begins to build it
    d9r grades 7 --body-file <file> --approved  write "Done when" into the issue
    d9r ready 7 --as dev-1 --body-file <file>   built and checked
    d9r ask 7 --as dev-1 --body-file <file>     a question for the owner
    d9r note 7 --as thinker --body-file <file>  something an agent adds to the issue: nothing waits
    d9r answer 7 --body "<text>"                the owner's answer. An agent adds --as <its name>
    d9r accept 7                                the owner said yes to the change
    d9r hold 7                                  the owner wants to say yes before this one is merged
    d9r tester 7 [--off]                        the owner wants a tester for this one, or with --off none
    d9r merged 7                                it is on main: close the issue
    d9r gates 7                                 which steps of this issue wait for the owner
    d9r waiting [--everywhere] [--full]         what waits on the owner
    d9r board [--closed]                        where the work stands

The last three only read. With --json each of them prints one JSON document and nothing else, for another
program: where every issue stands and what it waits on the owner for, as fields of their own. A refusal
or a failure is such a document too. README.md, "For another program", has the fields.

`d9r` is bin/d9r, beside this folder: put that folder on the PATH, or write python <this file>.
--dry-run before the command's name shows what would be written, and writes nothing.
--repo owner/name works on another repo than the one of this folder, from any folder.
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
TESTER, NO_TESTER, OWNER_CHOSE = "tester", "no-tester", "owner-chose"     # the last one: it is not only suggested
IN_A_ROW = "in-a-row"
BACKLOG, MERGED, CLOSED = "backlog", "merged", "closed"      # where an issue stands when no label says it
STEPS = ("file", "go", "grade", "build", "ready", "accept", "merge")      # protocol.md, "The order"
ASKED = {"question": "answer", "grades": "grade", "accept": "accept"}     # what a comment asks with: the owner's primitive
SCHEMA = 1      # of the JSON documents. A field may be added within it; one that is removed or changed makes it 2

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
    TESTER: ("bfd4f2", "Its change gets a tester"),
    NO_TESTER: ("bfd4f2", "Its change is merged without a tester"),
    OWNER_CHOSE: ("bfd4f2", "Tester or no tester is the owner's word, and not a suggestion"),
    IN_A_ROW: ("c5def5", "The owner ordered: not begun while another one with this label is in work"),
}

DRY = False
REPO = None
JSON = False


class Refused(Exception):
    """A step the protocol does not allow. Its text is for the agent to pass on."""


def gh(*args, mutate=False, check=True):
    cmd = ["gh", *args]
    if REPO and args[0] in ("issue", "label"):
        cmd += ["--repo", REPO]
    if mutate and DRY:
        print("would run: " + " ".join(f'"{a}"' if " " in a else a for a in cmd))
        return ""
    try:      # what only reads may be given up
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=None if mutate else 120)
    except subprocess.TimeoutExpired:
        raise RuntimeError("GitHub did not answer within two minutes.") from None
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


def testing(labels):
    """Whether an issue gets a tester, and whether that is the owner's word. None when nobody has said."""
    if TESTER not in labels and NO_TESTER not in labels:
        return None
    return {"needed": TESTER in labels, "owner_chose": OWNER_CHOSE in labels}


def open_issue(number):
    it = issue(number)
    if it["state"] != "OPEN":
        raise Refused(f"#{number} is closed.")
    return it


def last_comment(body, full=False):
    if body is None:
        return "(no comment says what is needed)"
    lines = body.strip().splitlines()
    if full:
        return "\n    ".join(lines)
    return lines[0] if len(lines[0]) <= 200 else lines[0][:197] + "..."


# What is read: one issue's facts, the same for a person and for another program

SIGNED = re.compile(r"\*\*([^*\n]+):\*\*[ \t]*")
ISSUE = ("number title url state stateReason updatedAt repository{nameWithOwner} "
         "labels(first:100){nodes{name}} comments(last:1){nodes{body createdAt}}")


def opening(kind):
    """The word a comment that asks the owner for something starts with. protocol.md, "What waits on the owner"."""
    return kind.capitalize() + ":"


def said(body):
    """A comment taken apart: who signed it, which of the owner's primitives it asks for, and the rest of it."""
    text = body.strip()
    signed = SIGNED.match(text)
    if signed:
        text = text[signed.end():]
    kind = next((kind for kind in ASKED if text.startswith(opening(kind))), None)
    return (signed.group(1) if signed else "owner"), kind, text


def facts(node):
    """Where an issue stands and what it waits for, from what GitHub holds of it. A key that starts with _ is
    for the text a person reads, and is not in the JSON."""
    labels = [label["name"] for label in node["labels"]["nodes"]]
    last = (node["comments"]["nodes"] or [None])[-1]
    is_open = node["state"] == "OPEN"
    if is_open:
        state = next((name for name in (READY, IN_PROGRESS, QUEUED) if name in labels), BACKLOG)
    else:
        state = MERGED if node.get("stateReason") == "COMPLETED" or node["state"] == "MERGED" else CLOSED
    which = gates(labels)
    latest = waits = None
    if last:
        by, kind, text = said(last["body"])
        latest = {"by": by, "at": last["createdAt"], "text": (text.splitlines() or [""])[0]}
    if is_open and NEEDS_OWNER in labels:
        waits = {"for": None, "asked_by": None, "asked_at": None, "text": None}
        if last:
            waits = {"for": ASKED.get(kind), "asked_by": by, "asked_at": last["createdAt"],
                     "text": text[len(opening(kind)):].lstrip() if kind else text}
    return {
        "repo": node["repository"]["nameWithOwner"], "number": node["number"], "title": node["title"],
        "url": node["url"], "priority": priority(labels), "state": state, "hold": ASK_BEFORE_MERGE in labels,
        "in_a_row": IN_A_ROW in labels,
        "tester": testing(labels), "changed_at": node["updatedAt"], "labels": [name for name in labels if name not in LABELS],
        "gates": {"grade": {"needed": which["grades"], "passed": GRADES_APPROVED in labels},
                  "accept": {"needed": which["accept"], "passed": ACCEPTED in labels}},
        "waits_on_owner": waits, "latest": latest,
        "_labels": labels, "_last": last["body"] if last else None,
    }


def steps(it):
    """The steps of the protocol this issue goes through, and how far it is: done, next or later."""
    state, labels = it["state"], it["_labels"]
    done = {"file"}
    if state in (QUEUED, IN_PROGRESS, READY, MERGED):
        done.add("go")
    if GRADES_APPROVED in labels or state in (IN_PROGRESS, READY, MERGED):
        done.add("grade")
    if state in (READY, MERGED):
        done.update(("build", "ready"))
    if ACCEPTED in labels or state == MERGED:
        done.add("accept")
    if state == MERGED:
        done.add("merge")
    path, upcoming = [], "next" if state != CLOSED else "later"
    for step in STEPS:
        if step in it["gates"] and not it["gates"][step]["needed"]:
            continue
        status = "done" if step in done else upcoming
        if status == "next":
            upcoming = "later"
        path.append({"step": step, "status": status, **({"gate": True} if step in it["gates"] else {})})
    return path


def github(query):
    return json.loads(gh("api", "graphql", "-f", "query=" + query))["data"]


def in_repo(repo, inner):
    owner, _, name = repo.partition("/")
    return github("query{repository(owner:%s,name:%s){nameWithOwner %s}}" % (json.dumps(owner), json.dumps(name), inner))["repository"]


def this_repo():
    return REPO or gh("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner").strip()


def issues(states, limit, labelled=None, order="CREATED_AT"):
    """A repo's issues, the newest first, with one call to GitHub for each hundred, and none for each issue.
    (the repo's name, the issues, whether there are more than the limit)"""
    repo, found, after, more = this_repo(), [], None, True
    while more and len(found) < limit:
        which = f"first:{min(100, limit - len(found))},states:[{states}],orderBy:{{field:{order},direction:DESC}}"
        if labelled:
            which += ",labels:" + json.dumps([labelled])
        if after:
            which += ",after:" + json.dumps(after)
        data = in_repo(repo, f"issues({which}){{pageInfo{{hasNextPage endCursor}} nodes{{{ISSUE}}}}}")
        repo, page = data["nameWithOwner"], data["issues"]
        found += [facts(node) for node in page["nodes"]]
        more, after = page["pageInfo"]["hasNextPage"], page["pageInfo"]["endCursor"]
    return repo, found, more


def everywhere():
    """What waits on the owner in every repo of theirs, with one call. (the issues, whether there are more)"""
    search = json.dumps(f"is:issue is:open label:{NEEDS_OWNER} user:@me")
    found = github(f"query{{search(query:{search},type:ISSUE,first:100){{pageInfo{{hasNextPage}} "
                   f"nodes{{... on Issue{{{ISSUE}}}}}}}}}")["search"]
    return [facts(node) for node in found["nodes"] if node], found["pageInfo"]["hasNextPage"]


# What another program reads: one JSON document on stdout, and nothing else

def document(command, result="ok", **more):
    return {"schema": SCHEMA, "command": command, "result": result, **more}


def public(it):
    return {key: value for key, value in it.items() if not key.startswith("_")} if it else None


def emit(doc):
    print(json.dumps(doc, indent=2, ensure_ascii=False))


class Parser(argparse.ArgumentParser):
    """A command line that cannot be read is told in JSON too, when JSON was asked for. It exits with 2, as always."""
    json, command = False, None

    def error(self, message):
        if not Parser.json:
            super().error(message)
        emit(document(Parser.command, "failed", message=message))
        sys.exit(2)


# The commands

def setup(args=None):
    have = {label["name"] for label in json.loads(gh("label", "list", "--limit", "300", "--json", "name") or "[]")}
    made = [name for name in LABELS if name not in have]
    for name in made:      # a label that is there already is the repo's own: its colour and words are left alone
        color, description = LABELS[name]
        gh("label", "create", name, "--color", color, "--description", description, mutate=True)
    print(f"The {len(LABELS)} labels of the protocol are in this repo" + (f": made {', '.join(made)}." if made else ", and none was missing."))


def new_issue(title, body, labels):
    """A new issue with these labels. Its address, or nothing with --dry-run."""
    cmd = ["issue", "create", "--title", title, "--body", body, *(part for name in labels for part in ("--label", name))]
    try:
        return gh(*cmd, mutate=True).strip()
    except RuntimeError as error:
        if "not found" not in str(error).lower():
            raise
        setup()
        return gh(*cmd, mutate=True).strip()


def file(args):
    body = text_of(args) if (args.body or args.body_file) else ""
    print(new_issue(args.title, body, [args.priority]) or f"would file: {args.title} ({args.priority})")
    print("It is backlog: nobody's work until the owner says go.")


def suggested(args):
    """What was suggested with a go: {the issue's number: (whether it gets a tester, why)}."""
    found = {}
    for needed, given in ((True, args.suggest_tester), (False, args.suggest_no_tester)):
        for text in given:
            number, _, why = text.partition(":")
            number, why = number.strip().lstrip("#"), why.strip().rstrip(".")
            if not number.isdecimal() or not why:
                raise Refused(f"\"{text}\" does not say which issue, and why: --suggest-no-tester \"9: only a text changes\"")
            if int(number) not in args.numbers or int(number) in found:
                raise Refused(f"#{number} is " + ("given twice." if int(number) in found else "not one of the issues of this go."))
            found[int(number)] = needed, why
    return found


def owner_said(args):
    """What the owner said of a tester with a go: {the issue's number: whether it gets one}."""
    found = {}
    for needed, numbers in ((True, args.owner_said_tester), (False, args.owner_said_no_tester)):
        for number in numbers:
            if number not in args.numbers or found.get(number, needed) != needed:
                raise Refused(f"#{number} is " + ("given both ways." if number in found else "not one of the issues of this go."))
            found[number] = needed
    return found


def go(args):
    asked, word = suggested(args), owner_said(args)
    row = (f"**d9r:** In a row, on the owner's word: {', '.join(f'#{one}' for one in args.numbers)}. "
           f"It is not begun while another issue with the label `{IN_A_ROW}` is in work.")      # the label has no order, and the owner may have named one
    asks = {}      # what the issues that wait on the owner already ask: it must stay their last comment
    for number in args.numbers:
        it = open_issue(number)
        if not priority(it["labels"]):
            raise Refused(f"#{number} has no priority. Ask the owner for one: P0, P1 or P2.")
        ungraded = gates(it["labels"])["grades"] and GRADES_APPROVED not in it["labels"]
        was = testing(it["labels"])
        if number in word:
            needed, why = word[number], "the owner's word"
        elif was and (was["owner_chose"] or number not in asked):      # the owner's word stands, also against a suggestion
            needed, why = was["needed"], "the owner's word" if was["owner_chose"] else "suggested before"
        else:
            needed, why = asked.get(number, (True, "nobody has judged how big or risky it is"))
        begun = (args.in_a_row or args.at_once) and (IN_PROGRESS in it["labels"] or READY in it["labels"])      # "9 after 7", and 7 is in work
        relabel(number, add=[*([] if begun else [QUEUED]), TESTER if needed else NO_TESTER] + ([OWNER_CHOSE] if number in word else [])
                + ([NEEDS_OWNER] if ungraded else []) + ([IN_A_ROW] if args.in_a_row else []),
                remove=[NO_TESTER if needed else TESTER] + ([IN_A_ROW] if args.at_once else []), have=it["labels"])
        if NEEDS_OWNER in it["labels"]:
            asks[number] = it["comments"][-1]["body"] if it["comments"] else None
        elif args.in_a_row:
            comment(number, row)
        if ungraded and NEEDS_OWNER not in it["labels"]:      # so that it is on the list of what waits on the owner
            comment(number, f"**d9r:** {opening('grades')} this is a P0, and it is not built before the owner has said yes to its Done when.")
        waits = " It waits for the owner's yes on its Done when before it is built." if ungraded else ""
        print(f"#{number} {it['title']}: {'in work already' if begun else 'queued'}. {'Tester' if needed else 'No tester'}: {why}.{waits}"
              + (" In a row: it is not begun while another one of the row is in work." if args.in_a_row else ""))
        if NEEDS_OWNER in it["labels"] and not ungraded:      # a go is no answer: what was asked may be something else
            print(f"  What was asked on it still waits for the owner's answer: d9r answer {number}")
    if args.in_a_row and len(asks) == len(set(args.numbers)):      # no other issue has the order: it goes before what is asked, which is said again
        comment(args.numbers[0], row)
        if asks[args.numbers[0]]:
            comment(args.numbers[0], asks[args.numbers[0]])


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
    comment(args.number, f"**{args.name}:** {opening('accept') if waits else 'Ready:'} {text_of(args)}")
    relabel(args.number, add=[READY] + ([NEEDS_OWNER] if waits else []), remove=[IN_PROGRESS, QUEUED],
            have=it["labels"])
    print(f"#{args.number}: ready. " + ("It waits for the owner's yes before it is merged."
                                         if waits else "No gate: it may be merged."))


def ask(args):
    it = open_issue(args.number)
    comment(args.number, f"**{args.name}:** {opening(args.kind)} {text_of(args)}")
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
    relabel(args.number, remove=[READY, ACCEPTED, IN_PROGRESS, QUEUED, NEEDS_OWNER, IN_A_ROW], have=have)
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
    relabel(args.number, remove=[READY, ACCEPTED, IN_PROGRESS, QUEUED, NEEDS_OWNER, ASK_BEFORE_MERGE,
                                 TESTER, NO_TESTER, OWNER_CHOSE, IN_A_ROW], have=have)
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


def tester(args):
    """Whether the change of an issue gets a tester: the owner's word, or with --suggested an agent's."""
    if args.suggested and not args.name:
        raise Refused("Say who suggests it: --as <the agent's name>")
    why = text_of(args) if (args.body or args.body_file) else ""
    add, remove = (NO_TESTER, TESTER) if args.off else (TESTER, NO_TESTER)
    for number in args.numbers:
        it = open_issue(number)
        if args.suggested and OWNER_CHOSE in it["labels"]:
            raise Refused(f"#{number}: whether it gets a tester is the owner's word, and only the owner changes it.")
        if why:
            comment(number, (f"**{args.name}:** " if args.suggested else f"**owner, through {args.name}:** " if args.name else "")
                    + f"{'No tester' if args.off else 'Tester'}: {why}")
        relabel(number, add=[add] + ([] if args.suggested else [OWNER_CHOSE]), remove=[remove], have=it["labels"])
        print(f"#{number} {it['title']}: it gets {'no' if args.off else 'a'} tester, "
              + ("suggested." if args.suggested else "by the owner's word."))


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
        comment(args.number, f"**d9r:** {opening('grades')} this is a P0 now, and it is not built before the owner has said yes to its Done when.")
    gate = gates([args.priority])
    print(f"#{args.number} {it['title']}: {args.priority}" + (f", was {was}" if was else "") + ". "
          + ("It waits for the owner's yes on its Done when before it is built, and again before it is merged."
             if gate["grades"] else "No gate of its own."))


def show_gates(args):
    data = in_repo(this_repo(), f"issueOrPullRequest(number:{args.number}){{... on Issue{{{ISSUE}}} "      # a pull request
                   f"... on PullRequest{{{ISSUE.replace('stateReason ', '')}}}}}")                      # has a number too
    it = facts(data["issueOrPullRequest"])
    if JSON:
        return emit(document("gates", repo=data["nameWithOwner"], issue={**public(it), "steps": steps(it)}))
    print(f"#{args.number} {it['title']} ({it['priority'] or 'no priority'})")
    print("  waits for the owner's yes on Done when before it is built: " + ("yes" if it["gates"]["grade"]["needed"] else "no"))
    print("  waits for the owner's yes before it is merged: " + ("yes" if it["gates"]["accept"]["needed"] else "no"))


def waiting(args):
    if args.everywhere:
        repo, (found, more) = None, everywhere()
    else:
        repo, found, more = issues("OPEN", 100, labelled=NEEDS_OWNER)
    found.sort(key=lambda it: (it["repo"] if args.everywhere else "", it["number"]))
    if JSON:
        return emit(document("waiting", repo=repo, everywhere=args.everywhere, truncated=more,
                             issues=[public(it) for it in found]))
    if not found:
        print("Nothing waits on the owner.")
        return
    for it in found:
        print(f"{it['repo'] + ' ' if args.everywhere else ''}#{it['number']} {it['title']}\n    {last_comment(it['_last'], args.full)}")


def board(args):
    repo, found, more = issues("OPEN", 200)
    more_closed = None
    if args.closed:      # the hundred that changed last: a repo's closed issues have no end
        _, shut, more_closed = issues("CLOSED", 100, order="UPDATED_AT")
        found += shut
    if JSON:
        return emit(document("board", repo=repo, truncated=more, more_closed=more_closed,
                             issues=[public(it) for it in found]))
    groups = {NEEDS_OWNER: [], READY: [], IN_PROGRESS: [], QUEUED: [], BACKLOG: [], MERGED: [], CLOSED: []}
    for it in found:
        line = f"  #{it['number']} {it['title']} ({it['priority'] or 'no priority'}"
        if it["state"] in (QUEUED, IN_PROGRESS):
            test = it["tester"]
            line += ", tester not chosen" if not test else (", tester" if test["needed"] else ", no tester") + (
                ", the owner's word" if test["owner_chose"] else ", suggested")
            line += ", in a row" * it["in_a_row"]
        line += ")"
        if it["waits_on_owner"]:
            groups[NEEDS_OWNER].append(line)
        groups[it["state"]].append(line)
    for name, lines in groups.items():
        if name in (MERGED, CLOSED) and not args.closed:
            continue
        print(f"{name}: {len(lines)}")
        if name not in (BACKLOG, MERGED, CLOSED):
            print("\n".join(lines) if lines else "  (none)")


def main():
    global DRY, REPO, JSON
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    Parser.json = "--json" in sys.argv[1:]
    parser = Parser(prog="d9r", description="The board of the Deliverator: the labels of protocol.md.")
    parser.add_argument("--dry-run", action="store_true", help="show what would be written, and write nothing")
    parser.add_argument("--repo", help="owner/name, when it is not the repo of this folder")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, run, number=False, text=False, name_needed=False, reads=None):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run, json=False)
        if reads:
            sub.add_argument("--json", action="store_true", help="for another program: one JSON document on stdout and "
                             f"nothing else, with {reads}. A refusal or a failure is such a document too, and its "
                             "\"result\" says which. README.md, \"For another program\", has the fields")
            sub.add_argument("--repo", default=argparse.SUPPRESS, help="owner/name, when it is not the repo of this folder")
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
    sub = command("go", go)
    sub.add_argument("numbers", type=int, nargs="+")
    sub.add_argument("--owner-said-tester", type=int, nargs="+", action="extend", default=[], metavar="NUMBER",
                     help="the owner's word: these get a tester")
    sub.add_argument("--owner-said-no-tester", type=int, nargs="+", action="extend", default=[], metavar="NUMBER",
                     help="the owner's word: these get none")
    sub.add_argument("--suggest-tester", action="append", default=[], metavar='"7: WHY"', help="an agent's suggestion: this one "
                     "gets a tester. So does one that nothing is said of. What the owner chose stands")
    sub.add_argument("--suggest-no-tester", action="append", default=[], metavar='"9: WHY"', help="an agent's suggestion: this one gets none")
    row = sub.add_mutually_exclusive_group()
    row.add_argument("--in-a-row", action="store_true", help="the owner's word: these are built one after the other, in this order")
    row.add_argument("--at-once", action="store_true", help="the owner's word: these are in no row any more")
    command("start", start, number=True)
    command("grades", grades, number=True, text=True).add_argument("--approved", action="store_true")
    command("ready", ready, number=True, text=True, name_needed=True)
    command("ask", ask, number=True, text=True, name_needed=True).add_argument(
        "--kind", choices=tuple(ASKED), default="question")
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
    sub = command("tester", tester, text=True)
    sub.add_argument("numbers", type=int, nargs="+")
    sub.add_argument("--off", action="store_true", help="no tester")
    sub.add_argument("--suggested", action="store_true", help="not the owner's word, but an agent's: refused where the owner chose")
    sub.add_argument("--as", dest="name", help="the agent that suggests it or heard the owner. Left out when the owner types it")
    command("priority", set_priority, number=True).add_argument("priority", choices=PRIORITIES)
    command("gates", show_gates, number=True, reads="the issue: where it stands, its gates, what it waits on the "
            "owner for, and the steps of the protocol it goes through")
    sub = command("waiting", waiting, reads="every issue that waits on the owner: for an answer, the grades or an "
                  "accept, and the whole of what is asked")
    sub.add_argument("--everywhere", action="store_true", help="every repo of the owner's, not only this one")
    sub.add_argument("--full", action="store_true", help="the whole of what is asked, not only its first line")
    command("board", board, reads="every open issue: where it stands, its priority and gates, and what it waits on "
            "the owner for").add_argument("--closed", action="store_true", help="also the hundred closed issues that "
                                          "changed last: merged, or closed without being built")

    Parser.command = next((word for word in sys.argv[1:] if word in commands.choices), None)
    args = parser.parse_args()
    DRY, REPO, JSON = args.dry_run, args.repo, args.json
    try:
        args.run(args)
    except Refused as refusal:
        emit(document(args.command, "refused", message=str(refusal))) if JSON else print(f"Refused: {refusal}")
        sys.exit(2)
    except RuntimeError as error:
        emit(document(args.command, "failed", message=str(error))) if JSON else print(f"gh failed: {error}")
        sys.exit(1)
    except Exception as error:  # noqa: BLE001 - another program is told in JSON, whatever went wrong
        if not JSON:
            raise
        emit(document(args.command, "failed", message=f"{type(error).__name__}: {error}"))
        sys.exit(1)


if __name__ == "__main__":
    main()
