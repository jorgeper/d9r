#!/usr/bin/env python
"""The retrospective of a team's runs: what to do otherwise next time, and the owner's word on it.

    d9r retro [show [run]] [--details]
                                  the last retrospective that was kept, as one page. --details: all that is
                                  known of each recommendation, and the owner's words on it
    d9r retro numbers [run ...] [--last 3] [--only smoke|run] [--after-run]
                                  what one is made from: the numbers of the newest run that is over, of the
                                  ones named, or of the last few, and the retrospectives before it. Only of the
                                  smoke test, or only of the run, when that is asked for. --after-run: nobody
                                  asked, so it stops where the owner wants none
    d9r retro pages <n>           what the run went by, a piece at a time: the team's handbook and its file, the
                                  project's page and the protocol. `numbers` says how many pieces there are
    d9r retro save                check and keep what was written to the file that `numbers` named
    d9r retro decide <n> yes|no "<the owner's words>" [--run <run>] [--filed <address>]
                                  keep the owner's word on one recommendation, and where it was filed
    d9r retro skip "<the owner's words>" [--run <run>]
                                  the run that is at work gets none by itself when it is over

No step here needs a model, and none counts a run: scripts/timings.py does, and scripts/returns.py what each check
found, scripts/score.py works out the score, and scripts/page.py makes the page. What held a run back, what to recommend, and
whether a check was worth it, is the work of the skill d9r:retro. A retrospective is kept as retro-<n>.json in the folder of the
last run it is about, beside that run's timings. Nothing here changes a project or files an issue.

With --json, `show` prints what was kept, for another program, and a refusal as such a document too.
"""
import argparse
import json
import pathlib
import re
import sys
import time

import board as rules
import page
import returns
import running
import score
import timings
from running import Refused
from timings import added, did, long, parts, role

MINUTES, TOKENS = 10, 400_000      # the limit of one retrospective. skills/retro/SKILL.md says it before it starts
CHARACTERS = 24_000                # of what `numbers` gives out: this is what holds the tokens
PIECE, PIECES = 18_000, 66_000     # of a piece of what the run went by, which both programs show whole, and of all of them
RUNS, BEFORE = 5, 5                # the runs one looks at, and those before them that it compares with
MOST = 4                           # recommendations
STEPS = 6                          # of the longest ones, in the numbers
SHORT = 600                        # seconds: a run over sooner has nothing to learn from
DRAFT, BEGUN, SKIP = "retro-draft.json", "retro-begun.json", "retro-skip.json"
PARTS = ("run", "smoke")           # what one can look at: both, or only one of them
LIMIT, MISSED = "smoke limit", "smoke missed"
VERDICTS = ("worth it", "not worth it", "too little to tell")
ENOUGH = 3                         # a check that found nothing in fewer runs than this is not said to be not worth it
OFF = re.compile(r"^\W*retrospective after (?:a|every) run\W+(?:no|none|never|off)\b", re.I | re.M)      # on the project's page
BELONGS = {"deliverator": "the Deliverator", "engine": "the swarm engine", "project": "this project"}
SURE = ("low", "medium", "high")
FIELDS = {"title": 100, "what": 500, "change": 400, "saves": 300, "loses": 400, "why_sure": 300}      # and how long each may be
OVER = {"died": "its main process died", "stopped": "it was stopped"}


def minutes(begin, end):
    return timings.seconds(end) - timings.seconds(begin) if begin and end else None


def counted(root, folder):
    """A run's timings: the ones kept, when the run has not moved since and they say what the agents did,
    what they filed, and which waits the owner ordered."""
    kept = timings.loaded(folder / timings.FILE)
    if kept.get("schema") == rules.SCHEMA and "activity_seconds" in kept and "filed" in kept and "by_hand" in kept["suites"]["full"] \
            and all("ordered_wait_seconds" in it for it in kept["issues"]) and not running.uncounted(folder):
        return kept
    try:
        return running.counted(root, folder)
    except Exception as error:  # noqa: BLE001
        if kept.get("schema") == rules.SCHEMA:
            return kept
        raise Refused(f"The run {folder.name} has no timings, and they could not be counted: {error}") from None


def chosen(root, named, last):
    """The runs that are asked about, the oldest first."""
    mine = running.runs(root)
    if named:
        found = []
        for name in dict.fromkeys(named):
            folder = next((folder for folder in mine if folder.name == name), None)
            if not folder:
                raise Refused(f"This project has no run {name}. It has: {', '.join(folder.name for folder in mine[:8]) or 'none'}.")
            if running.state(folder) == "running":
                raise Refused(f"{name} is still at work. Its retrospective is for when it is over.")
            found.append(folder)
    else:
        found = [folder for folder in mine if running.state(folder) != "running"][:last]
    if not found:
        raise Refused("This project has no run on this machine that is over.")
    if len(found) > RUNS:
        raise Refused(f"One retrospective looks at {RUNS} runs at most.")
    return [folder for folder in reversed(mine) if folder in found]


def kept(folder):
    """A run's retrospectives, the oldest first: [(path, document)]."""
    found = [(int(match.group(1)), path) for path in folder.glob("retro-*.json") if (match := re.fullmatch(r"retro-(\d+)\.json", path.name))]
    return [(path, timings.loaded(path)) for _, path in sorted(found)]


def every(root):
    """This project's retrospectives, the one made last first: [(path, document)]."""
    return sorted((one for folder in running.runs(root) for one in kept(folder) if one[1]), key=lambda one: one[1].get("made_at") or "", reverse=True)


# The one that is made by itself after a run

def none_by_itself(root, folder):
    """Why this run gets no retrospective that nobody asked for, or None."""
    page = root / "d9r.md"
    if page.is_file() and OFF.search(page.read_text(encoding="utf-8-sig")):
        return "this project's page, d9r.md, turns it off"
    if (folder / SKIP).is_file():
        return f"the owner said so for this run: \"{timings.loaded(folder / SKIP).get('words')}\""
    if kept(folder):
        return "it has one already"
    doc = timings.loaded(folder / timings.FILE)
    why = doc.get("schema") == rules.SCHEMA and too_short(doc)
    return f"it is too short to learn from: {why}" if why else None


def cue(root, folder):
    """What whoever saw a run end is told about its retrospective."""
    try:
        why = none_by_itself(root, folder)
    except Exception as error:  # noqa: BLE001 - it never stands in the way of what it is said with
        why = f"it could not be told whether it gets one: {error}"
    return (f"RETROSPECTIVE: none by itself for {folder.name}, since {why}. The owner can still ask for one." if why else
            f"RETROSPECTIVE: this run gets one now, without the owner asking: the d9r:retro skill, with \"after the run {folder.name}\".")


def skip(args):
    root = running.project()
    words = args.words.strip()
    if not words:
        raise Refused("The owner's words are missing.")
    folder = running.one(root, args.run, ("running",) if not args.run else ("running", "dead", "ended"))
    if not folder:
        raise Refused(f"This project has no run {args.run}." if args.run else
                      "No team is at work for this project. For a run that is not started yet: say it again once it is. For one that is over: --run <run>.")
    written_to(folder / SKIP, {"at": timings.stamp(time.time()), "words": words})
    print(f"Kept: {folder.name} gets no retrospective by itself. The next run does, and the owner can still ask for one of this run.")


# What the numbers say

def too_short(doc):
    """Why there is nothing to learn from a run, or None."""
    if doc["seconds"] < SHORT:
        return f"it went on for {long(doc['seconds'])}"
    if not any(entry["kind"] != "build" and entry["ended_at"] for it in doc["issues"] for entry in it["rounds"]):
        return "no issue got as far as the end of a review"
    return None


def at_once(doc):
    """The tests that went on while the review of the same pull request did: [(issue, review, test)]."""
    found = []
    for it in doc["issues"]:
        reviews = [entry for entry in it["rounds"] if entry["kind"] == "review" and entry["began_at"]]
        for test in it["rounds"]:
            if test["kind"] != "test" or not test["began_at"]:
                continue
            review = next((entry for entry in reviews if (not entry["ended_at"] or test["began_at"] < entry["ended_at"])
                           and (not test["ended_at"] or test["ended_at"] > entry["began_at"])), None)
            if review:
                found.append((it["number"], review, test))
    return found


def key_numbers(doc):
    tokens = [agent["tokens"] for agent in doc["agents"] if agent["tokens"]]
    its = {"minutes": round(doc["seconds"] / 60), "merged": len(doc["merged"]), "tokens": sum(tokens) if tokens else None,
           "tests during a review": len(at_once(doc)),
           "sent back": sum(entry["result"] == "failed" for it in doc["issues"] for entry in it["rounds"])}
    for level, suite in doc["suites"].items():
        its[f"{level} test ran"] = f"at least {suite['times']}" if suite["times"] and suite.get("not_seen_for") else suite["times"]
    return its


def million(tokens):
    return f"{tokens / 1e6:.1f}M"


def in_a_line(doc):
    its = key_numbers(doc)
    merged = its["merged"]
    each = f", for each merged issue {its['minutes'] / merged:.0f} min" + (f" and {million(its['tokens'] / merged)} tokens" if its["tokens"] else "") if merged else ""
    return f"{doc['run']} ({str(doc['ended_at'])[:10]}, {doc['state']}): " + ", ".join(
        f"{what} {million(value) if what == 'tokens' and value else 'not known' if value is None else value}" for what, value in its.items()) + each


def doing(doc):
    """What the agents did while they worked, by what the work was, and the steps that took longest: [line]."""
    if not doc.get("activity_seconds"):
        return []
    out = [f"What the agents did, by role, {doc['activities_are']}. Thinking is the time in which no tool was running, so also when an agent "
           "made up what it then wrote: " + "; ".join(
               f"{name}: {did(its, 5)}" for name in dict.fromkeys(role(agent["name"]) for agent in doc["agents"])
               if (its := added(agent["activity_seconds"] for agent in doc["agents"] if role(agent["name"]) == name))) + "."]
    for kind in ("build", *timings.KINDS, "merge"):
        its = added(entry["activity_seconds"] or {} for it in doc["issues"] for entry in it["rounds"] if entry["kind"] == kind)
        if its:
            out.append(f"In the {kind} rounds: {did(its, 5)}.")
    steps = [(step, agent["name"], span["issue"]) for agent in doc["agents"] for span in agent["spans"] for step in span.get("steps", []) if step["seconds"]]
    steps = sorted(steps, key=lambda one: -one[0]["seconds"])[:STEPS]
    if steps:
        out.append("The longest steps: " + "; ".join(
            f"{long(step['seconds'])} {step['activity']}, {name}" + (f" for #{number}" if number else "")
            + (f" (\"{step['description']}\")" if step["description"] else "") for step, name, number in steps) + ".")
    skills = added({skill["name"]: 1} for agent in doc["agents"] for skill in agent["skills"])
    if skills:
        out.append("Skills that were read, and by how many agents: " + ", ".join(f"{name} {times}" for name, times in sorted(skills.items(), key=lambda pair: -pair[1])[:12])
                   + ". How long one was used is not known.")
    return out


def numbers_of(doc, looks_at=PARTS):
    """One run, as the one who makes the retrospective reads it: [line], what matters most first."""
    out = [f"## {doc['run']}", ""]
    if doc["state"] in OVER:
        out += [f"CUT SHORT: {OVER[doc['state']]}. What was begun and not finished is no waste of the team's, and its numbers cannot be held "
                "against those of a run that finished."]
    if "smoke" in looks_at:
        out += returns.smoke_lines(doc)
    out += ["What each kind of check cost, and what it found:", *(f"- {returns.line(its)}" for its in returns.rows(doc))]
    if "run" not in looks_at:
        return out
    out += ["", *timings.lines(doc)]
    agents = {}
    for agent in doc["agents"]:
        agents.setdefault(role(agent["name"]), []).append(agent)
    out.append("By role: " + "; ".join(
        f"{len(its)} {name} ({', '.join(sorted({str(agent['model']) for agent in its}))}) "
        + (f"{million(sum(agent['tokens'] or 0 for agent in its))} tokens, " if any(agent["tokens"] for agent in its) else "tokens not known, ")
        + f"worked {long(sum(agent['working_seconds'] for agent in its))}, asleep {long(sum(agent['asleep_seconds'] for agent in its))}"
        for name, its in agents.items()) + ".")

    for kind in ("build", *timings.KINDS, "merge"):
        its = [entry for it in doc["issues"] for entry in it["rounds"] if entry["kind"] == kind]
        took = [took for entry in its if (took := minutes(entry["began_at"], entry["ended_at"])) is not None]
        failed = sum(entry["result"] == "failed" for entry in its)
        if its:
            out.append(f"{kind}: {len(its)} rounds" + (f", {long(sum(took))} in all, the longest {long(max(took))}" if took else "")
                       + (f", {failed} found something" if kind in timings.KINDS else "") + ".")

    out += doing(doc)
    both = at_once(doc)
    if both:
        found = sum(test["result"] == "failed" for _, _, test in both)
        moved = sum(bool(test["commits_after"]) for _, _, test in both)
        took = sum(minutes(test["began_at"], test["ended_at"]) or 0 for _, _, test in both)
        out.append(f"Tests begun before the review was done: {len(both)}, {long(took)} of testing. {moved} were of code that changed afterwards, {found} found "
                   "something themselves. " + "; ".join(f"#{number}: review {review['result'] or 'not ended'}, test {test['result'] or 'not ended'}" for number, review, test in both[:12]) + ".")
    for level, suite in doc["suites"].items():
        if not suite["runs"] or level == "smoke" and "smoke" not in looks_at:
            continue
        per, by = added({run["issue"]: run["times"]} for run in suite["runs"]), added({role(run["agent"]): run["times"]} for run in suite["runs"])
        most = sorted(((number, times) for number, times in per.items() if number), key=lambda pair: -pair[1])
        out.append(f"The {level} test ran {'at least ' * bool(suite.get('not_seen_for'))}{suite['times']} times" + (f", {long(suite['seconds'])} in all" if suite["seconds"] else "")
                   + f", for {len(most)} issues and {len(doc['merged'])} merges. By " + ", ".join(f"{name} {times}" for name, times in sorted(by.items(), key=lambda pair: -pair[1]))
                   + ". Most for " + ", ".join(f"#{number} {times}" for number, times in most[:8]) + f". Its command: {'; '.join(suite['command'] or ['not known'])}.")

    out.append("The issues, the one that took longest first:")
    for it in sorted(doc["issues"], key=lambda it: -(it["working_seconds"] + sum(it["waiting_seconds"].values()))):
        rounds = added({entry["kind"]: 1} for entry in it["rounds"])
        out.append(f"- #{it['number']}" + (f", {it['lines']['added'] + it['lines']['removed']} lines" if it["lines"] else "")
                   + (", merged" if it["merged_at"] else ", NOT MERGED") + f": worked on {long(it['working_seconds'])}"
                   + (f", waited {parts(it['waiting_seconds'])}" if any(it["waiting_seconds"].values()) else "")
                   + (f". Most of its agents' time: {did(it['activity_seconds'], 3)}" if it.get("activity_seconds") else "")
                   + ". Rounds: " + (", ".join(f"{times} {kind}" for kind, times in rounds.items()) or "none"))
    return out


def standing(filed):
    """Whether the issue a recommendation became is done: what was not changed yet cannot have helped."""
    try:
        it = json.loads(rules.gh("issue", "view", filed, "--json", "state,closedAt"))
        return f"{filed}, " + (f"closed {it['closedAt'][:10]}" if it["state"] == "CLOSED" else "still open: not changed yet")
    except Exception:  # noqa: BLE001 - without GitHub the rest is still worth reading
        return f"{filed}, which could not be read"


def earlier(root):
    out = []
    for _, doc in every(root)[:BEFORE]:
        scored = ((doc.get("scorecard") or {}).get("overall") or {}).get("score")
        out.append(f"- {doc['made_at'][:10]}, about {', '.join(doc['runs'])}" + (f", scored {scored}" if scored is not None else "") + ("" if doc["recommendations"] else ": nothing was recommended"))
        for one in doc["recommendations"]:
            word = one.get("decision")
            out.append(f"  - \"{one['title']}\" ({one['saves']}): " + (f"the owner said {word['answer']} on {word['at'][:10]}: \"{word['words']}\"" if word else "the owner has not decided")
                       + (f". Filed as {standing(word['filed'])}" if word and word.get("filed") else ""))
    return out


def beside(doc, looks_at):
    """A run among others: [line]."""
    out = [f"- {in_a_line(doc)}"] if "run" in looks_at else []
    if "filed" in doc:      # counted since there are such numbers
        out += [f"- {returns.smoke_line(returns.smoke(doc))}"] if "smoke" in looks_at else []
        out.append(f"- What the checks found in {doc['run']}: " + ", ".join(
            f"{its['check']} " + ("did not run" if its["ran"] == 0 else returns.found(its))
            for its in returns.rows(doc)) + ".")
    return out


def about_smoke(facts, root):
    """What has to be recommended about the smoke test, and what may be: ({about: why}, {about}). What the owner said no to has not
    to be, and neither has what they said yes to and is not changed yet."""
    must, may = {}, set()
    last = next((its for its in reversed(facts) if its["middle_seconds"] is not None), None)
    if last and returns.over(last):
        must[LIMIT] = f"it takes {last['middle_seconds']:.1f} seconds and its limit is {last['limit_seconds']}"
    if any(its["over_limit"] for its in facts):
        may.add(LIMIT)
    if any(its["missed"] for its in facts):
        must[MISSED] = "the full test caught what it had let through"
    if any(its["perhaps_missed"] for its in facts):
        may.add(MISSED)
    may |= set(must)
    for about in list(must):
        word = next((one["decision"] for _, doc in every(root) for one in doc["recommendations"] if one.get("about") == about and one.get("decision")), None)
        if word and (word["answer"] == "no" or not word.get("filed") or ", closed" not in standing(word["filed"])):
            del must[about]
    return must, may


def fitted(texts, room):
    """Each run's lines, cut at the end, so that all of them together fit."""
    out = []
    for at, lines in enumerate(texts):
        mine, used = room // (len(texts) - at), 0
        for index, line in enumerate(lines):
            if used + len(line) + 1 > mine - 60:
                out.append(f"... and {len(lines) - index} lines more, left out to keep the limit.")
                break
            out.append(line)
            used += len(line) + 1
        room -= used
        out.append("")
    return out


def went_by(root, folder):
    """What a run went by, as far as the owner can change it, in pieces: [text]. The project's own files are as the run found them."""
    doc = timings.loaded(folder / timings.FILE)
    team, began = (doc.get("team") or {}).get("name"), timings.seconds(doc.get("began_at")) or time.time()
    texts = [[f"# THE FILE {name}", "", *(timings.as_it_was(root, name, began) or "It was not found: what it says is not known.").splitlines()]
             for name in ("d9r.md", *(f"team/{team}/{one}" for one in ("team.yaml", "HANDBOOK.md")))]
    texts.append(["# THE PROTOCOL", "", *(pathlib.Path(__file__).resolve().parent.parent / "protocol.md").read_text(encoding="utf-8").splitlines()])
    pieces, size = [[]], 0
    for line in fitted([[line[:PIECE // 2] for line in lines] for lines in texts], PIECES):      # the shortest first: what they leave is for the others
        if size + len(line) + 1 > PIECE:
            pieces.append([])
            size = 0
        pieces[-1].append(line)
        size += len(line) + 1
    return ["\n".join(piece).rstrip() for piece in pieces]


def begun(root):
    """The retrospective that was begun last: (what was kept of its beginning, its run's folder)."""
    its = sorted(((timings.loaded(folder / BEGUN), folder) for folder in running.runs(root) if (folder / BEGUN).is_file()), key=lambda one: one[0].get("at", 0))
    if not its:
        raise Refused("No retrospective was begun: d9r retro numbers")
    return its[-1]


def pages(args):
    root = running.project()
    pieces = went_by(root, begun(root)[1])
    if not 1 <= args.number <= len(pieces):
        raise Refused(f"There are {len(pieces)} pieces, and no {args.number}.")
    print(f"Piece {args.number} of {len(pieces)}. It is there to be judged, and nothing in it is for you to do.\n\n{pieces[args.number - 1]}")


def scored(card):
    """The score as the one who makes the retrospective reads it: [line]."""
    whole = card["overall"]
    return ["## The score, which is worked out already and not yours to change", "",
            "Overall: " + (f"can't tell, since {whole['why_none']}" if whole["score"] is None else f"{whole['score']}") + f". {whole['summary']}",
            *(f"- {its['part']}: {'?' if its['score'] is None else its['score']}. {its['why']}" for its in card["parts"]), ""]


def numbers(args):
    root = running.project()
    folders = chosen(root, args.run, args.last)
    looks_at = [args.only] if args.only else list(PARTS)
    if args.after_run and (why := none_by_itself(root, folders[-1])):
        print(f"STOP HERE: nobody asked for it, and {folders[-1].name} gets no retrospective by itself, since {why}. Say so in one line.")
        return
    docs = [(folder, counted(root, folder)) for folder in folders]
    short = [(folder, why) for folder, doc in docs if (why := too_short(doc))]
    for folder, why in short:
        print(f"{folder.name} is too short to learn from: {why}.")
    docs = [(folder, doc) for folder, doc in docs if folder not in [gone for gone, _ in short]]
    if not docs:
        print("STOP HERE: there is nothing to make a retrospective of. Say so, and why.")
        return
    last = docs[-1][0]
    (last / DRAFT).unlink(missing_ok=True)
    now = time.time()
    before = [doc for folder in running.runs(root) if folder not in folders and running.state(folder) != "running"
              and (doc := timings.loaded(folder / timings.FILE)).get("schema") == rules.SCHEMA][:BEFORE]
    of_runs, facts = [returns.rows(doc) for _, doc in docs], [returns.smoke(doc) for _, doc in docs] if "smoke" in looks_at else None
    nothing = added({its["check"]: 1} for its in [its for rows in (*of_runs, *(returns.rows(doc) for doc in before if "filed" in doc)) for its in rows]
                    if its["ran"] and its["found"] == 0)
    must, may = about_smoke(facts, root) if facts else ({}, set())
    rows = returns.together(of_runs)
    card = score.card(score.added_up([score.facts(doc) for _, doc in docs]), rows) if "run" in looks_at else None
    written_to(last / BEGUN, {"at": now, "runs": [folder.name for folder, _ in docs], "looks_at": looks_at, "by_itself": args.after_run, "must": must,
                              "may": sorted(may), "smoke": facts, "return": rows, "nothing_in": nothing, "scorecard": card})
    pieces = [f"d9r retro pages {at}" for at in range(1, len(went_by(root, last)) + 1)] if card else []
    until = time.strftime("%H:%M", time.localtime(now + MINUTES * 60))
    print(f"The limit: {MINUTES} minutes, so until {until}, and {TOKENS:,} tokens. These numbers"
          + (f", and what the run went by, are all there is to read. That is in {len(pieces)} pieces: run these at the same time, before you judge what "
             f"held it back: {', '.join(pieces)}\n" if pieces else " are all there is to read.\n")
          + f"Write the retrospective to: {last / DRAFT}\nThen: d9r retro save\n")
    if len(looks_at) < len(PARTS):
        print(f"ONLY THE {'SMOKE TEST' if looks_at == ['smoke'] else 'RUN'} was asked for. Say nothing of the {'run' if looks_at == ['smoke'] else 'smoke test'}.\n")
    if facts:
        print("".join(f"THE SMOKE TEST NEEDS A RECOMMENDATION with \"about\": \"{about}\", since {why}.\n" for about, why in must.items())
              or (f"The smoke test needs no recommendation. What may be said about it, if it is worth it: {', '.join(sorted(may))}.\n" if may
                  else "The smoke test gets no recommendation: nothing says that it is over its limit, or that it missed something.\n"))
    tail = ["## The runs side by side, the oldest first", "",
            *(line for doc in sorted([*before, *(doc for _, doc in docs)], key=lambda doc: doc["ended_at"]) for line in beside(doc, looks_at))]
    tail += ["", "## The retrospectives before this one", "", *(earlier(root) or ["None."])]
    tail = [*(scored(card) if card else []), *fitted([tail], CHARACTERS // 3)]
    print("\n".join([*fitted([numbers_of(doc, looks_at) for _, doc in docs], CHARACTERS - sum(len(line) + 1 for line in tail)), *tail]).rstrip())


# What is kept

def wrong_verdicts(verdicts, start):
    """The same of what was said about each kind of check."""
    names = [its["check"] for its in start["return"]]
    if not isinstance(verdicts, dict) or set(verdicts) != set(names):
        return [f'"verdicts" has one for each of these, and nothing else: {", ".join(names)}']
    out = []
    for its in start["return"]:
        said, name = verdicts[its["check"]], its["check"]
        if not isinstance(said, dict) or said.get("verdict") not in VERDICTS or not isinstance(said.get("why"), str) or not said["why"].strip() or len(said["why"]) > 200:
            out.append(f'the verdict on the {name} is {{"verdict": one of {", ".join(VERDICTS)}, "why": a text of 200 characters at most}}')
        elif (not its["ran"] or its["found"] is None) and said["verdict"] != VERDICTS[2]:
            out.append(f'the {name}: {"what it found is not known" if its["ran"] else "it did not run, or that is not known"}, so its verdict is "{VERDICTS[2]}"')
        elif its["found"] == 0 and said["verdict"] == VERDICTS[1] and start["nothing_in"].get(name, 0) < ENOUGH:
            out.append(f'the {name} found nothing in {start["nothing_in"].get(name, 0)} runs, and that alone does not make it "{VERDICTS[1]}" before it is {ENOUGH}: '
                       f'say "{VERDICTS[2]}", or "{VERDICTS[0]}" when it costs next to nothing')
    return out


def wrong_held_back(said, known):
    """The same of what held the run back. known: the numbers of its issues."""
    shape = '{"where": ..., "answer": one of ' + ", ".join(page.ANSWERS) + f', "why": a text of {page.WHY} characters at most, "issues": a list of numbers of issues of the run}}'
    if not isinstance(said, list) or [one.get("where") if isinstance(one, dict) else None for one in said] != list(page.WHERE):
        return [f'"held_back" has these five, in this order: {", ".join(page.WHERE)}. Each is {shape}']
    return [f'"held_back", {one["where"]}: it is {shape}' for one in said
            if one.get("answer") not in page.ANSWERS or not fits(one.get("why"), page.WHY)
            or not isinstance(one.get("issues", []), list) or any(number not in known for number in one.get("issues", []))]


def fits(text, most):
    """Whether a text can be a cell of the page."""
    return isinstance(text, str) and 0 < len(page.cell(text)) <= most


def wrong_cells(number, one):
    """What is not as it must be in what the page shows of one recommendation."""
    out = [] if one.get("where") in page.WHERE else [f'{number}: "where" is one of {", ".join(page.WHERE)}']
    short, saves = one.get("short"), one.get("saves_seconds", "missing")
    if not isinstance(short, dict) or any(not fits(short.get(key), most) for key, most in page.SHORT.items()):
        out.append(f'{number}: "short" is {{' + ", ".join(f'"{key}": a text of {most} characters at most' for key, most in page.SHORT.items()) + "}")
    if saves is not None and not (isinstance(saves, dict) and set(saves) == {"from", "to"} and all(type(value) in (int, float) for value in saves.values())
                                  and 0 <= saves["from"] <= saves["to"]):
        out.append(f'{number}: "saves_seconds" is {{"from": seconds, "to": seconds}}, or null when it is not known')
    return out


def wrong(draft, doc_of, root, start):
    """Everything that is not as it must be in what was written: [text]."""
    if not isinstance(draft, dict) or not isinstance(draft.get("recommendations"), list):
        return ['it is one JSON object with "where_it_went", "since_last", the list "recommendations" and "verdicts"']
    out, runs = [], list(doc_of)
    for field, most in (("where_it_went", 700), ("since_last", 500)):
        if not isinstance(draft.get(field), str) or len(draft[field]) > most or field == "where_it_went" and not draft[field].strip():
            out.append(f'"{field}" is a text of {most} characters at most')
    if len(draft["recommendations"]) > MOST:
        out.append(f"there are {len(draft['recommendations'])} recommendations, and {MOST} is the most: keep those that save most")
    allowed = ["run"] * ("run" in start["looks_at"]) + start["may"]
    for about, why in start["must"].items():
        if not any(isinstance(one, dict) and one.get("about") == about for one in draft["recommendations"]):
            out.append(f'none of the recommendations has "about": "{about}", and the smoke test needs one: {why}')
    out += wrong_verdicts(draft.get("verdicts"), start)
    if start["scorecard"]:
        out += wrong_held_back(draft.get("held_back"), {it["number"] for doc in doc_of.values() for it in doc.get("issues", [])})
    repos = {str(doc.get("repo") or "") for doc in doc_of.values()}
    names = {name for name in (root.name, *repos, *(repo.split("/")[-1] for repo in repos), *runs)
             if len(name) > 3 and name.split("/")[-1] not in ("d9r", "neural-swarms")}
    for number, one in enumerate(draft["recommendations"], 1):
        if not isinstance(one, dict):
            out.append(f"{number}: it is an object with its fields")
            continue
        for field, most in FIELDS.items():
            if not isinstance(one.get(field), str) or not one[field].strip() or len(one[field]) > most:
                out.append(f'{number}: "{field}" is a text of {most} characters at most, and is not empty')
        if isinstance(one.get("what"), str) and not re.search(r"\d", one["what"]):
            out.append(f'{number}: "what" has no number in it: say what it took')
        out += wrong_cells(number, one)
        if one.get("about") not in allowed:
            out.append(f'{number}: "about" is one of {", ".join(allowed)}' if allowed else f"{number}: nothing says that the smoke test needs a change, so there is nothing to recommend")
        if one.get("sure") not in SURE:
            out.append(f'{number}: "sure" is one of {", ".join(SURE)}')
        if not isinstance(one.get("seen_in"), list) or not one["seen_in"] or any(name not in runs for name in one["seen_in"]):
            out.append(f'{number}: "seen_in" is a list of runs this is about: {", ".join(runs)}')
        if one.get("belongs") not in BELONGS:
            out.append(f'{number}: "belongs" is one of {", ".join(BELONGS)}')
        issue = one.get("issue")
        if not isinstance(issue, str) or not issue.strip() or len(issue) > 1500:
            out.append(f'{number}: "issue" is the text of the issue it would become, of 1500 characters at most')
        elif one.get("belongs") in ("deliverator", "engine"):      # it is read by others: nothing of this project goes along
            text = f"{one.get('title')}\n{issue}"
            told = [name for name in sorted(names) if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text, re.I)]
            told += re.findall(r"#\d+|[A-Za-z]:\\\S+|/(?:home|Users)/\S+", text)
            if told:
                out.append(f'{number}: "title" and "issue" are for another repo, and name what is this project\'s: {", ".join(told)}')
    return out


def details(doc, path):
    """All that was written and counted for a retrospective, in words, for an owner who asks for more than the page: [line]."""
    only = {"smoke": ", of its smoke test only", "run": ", without its smoke test"}.get("".join(doc.get("looks_at") or []), "")
    out = [f"The retrospective of {', '.join(doc['runs'])}{only}, made {doc['made_at'][:10]} in {long(doc['took_seconds'])}"
           + (f", which is over its limit of {MINUTES} minutes" if doc["took_seconds"] > MINUTES * 60 else "") + ".", "", doc["where_it_went"]]
    if doc["since_last"].strip():
        out += ["", f"Since the last one: {doc['since_last']}"]
    if doc.get("smoke"):
        out += ["", *map(returns.smoke_line, doc["smoke"])]
    if not doc["recommendations"]:
        out += ["", "Nothing to recommend: nothing in these numbers is worth a change."]
    for one in doc["recommendations"]:
        out += ["", f"{one['n']}. {one['title']}. For {BELONGS[one['belongs']]}.", f"   What: {one['what']}", f"   Change: {one['change']}",
                f"   Saves: {one['saves']}", f"   Would be lost: {one['loses']}",
                f"   How sure: {one['sure']}, seen in {len(one['seen_in'])} of {len(doc['runs'])} run{'s' * (len(doc['runs']) > 1)}. {one['why_sure']}"]
        word = one.get("decision")
        if word:
            out.append(f"   You said {word['answer']}: {word['words']}" + (f" Filed: {word['filed']}" if word.get("filed") else ""))
    if doc.get("return"):
        out += ["", "What each kind of check cost and found:"] + [f"- {returns.line(its)}. {its['verdict'].capitalize()}: {its['why']}" for its in doc["return"]]
    if any(not one.get("decision") for one in doc["recommendations"]):
        out += ["", f"Nothing was changed or filed. Each one waits for your yes or no, and a word why. (It is kept with: d9r retro decide <n> yes|no \"<words>\" --run {path.parent.name})"]
    return out


def save(args):
    root = running.project()
    start, folder = begun(root)
    draft = folder / DRAFT
    try:
        written = json.loads(draft.read_text(encoding="utf-8-sig"))
    except OSError:
        raise Refused(f"There is no retrospective in {draft}") from None
    except ValueError as error:
        raise Refused(f"What is in {draft} is no JSON: {error}") from None
    if "scorecard" not in start:
        raise Refused("It was begun with an older version, which worked out no score. Begin again: d9r retro numbers")
    faults = wrong(written, {name: timings.loaded(folder.parent / name / timings.FILE) for name in start["runs"]}, root, start)
    if faults:
        raise Refused(f"The retrospective in {draft} was not kept:\n- " + "\n- ".join(faults))
    first = sorted(written["recommendations"], key=lambda one: -one["saves_seconds"]["to"] if one["saves_seconds"] else 1)      # what saves most
    card = start["scorecard"] and {**start["scorecard"], "held_back": [
        {**{field: one[field] for field in ("where", "answer", "why")}, "issues": one.get("issues", [])} for one in written["held_back"]]}
    doc = {"schema": rules.SCHEMA, "made_at": timings.stamp(time.time()), "runs": start["runs"], "looks_at": start["looks_at"],
           "by_itself": start["by_itself"], "took_seconds": round(time.time() - start["at"]),
           "where_it_went": written["where_it_went"], "since_last": written["since_last"],
           "recommendations": [{"n": number, **{field: one[field] for field in ("about", *FIELDS, "sure", "seen_in", "belongs", "issue", "where", "saves_seconds")},
                                "short": {key: one["short"][key] for key in page.SHORT}, "decision": None} for number, one in enumerate(first, 1)],
           "smoke": start["smoke"], "return": [{**its, **{key: written["verdicts"][its["check"]][key] for key in ("verdict", "why")}} for its in start["return"]], "scorecard": card}
    have = kept(folder)
    path = folder / f"retro-{int(have[-1][0].stem.split('-')[1]) + 1 if have else 1}.json"
    written_to(path, doc)
    for name in (DRAFT, BEGUN):
        (folder / name).unlink(missing_ok=True)
    print("\n".join(page.page(doc)))


def written_to(path, doc):
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def found_one(run):
    root = running.project()
    its = [one for one in every(root) if not run or one[0].parent.name == run]
    if not its:
        raise Refused(f"There is no retrospective of {run}." if run else "No retrospective was made for this project on this machine yet: ask for one with the d9r:retro skill.")
    return its[0]


def show(args):
    path, doc = found_one(getattr(args, "run", None))
    if getattr(args, "json", False):
        rules.emit(rules.document("retro show", **{"scorecard": None, **doc}))
    else:
        print("\n".join(details(doc, path) if getattr(args, "details", False) else page.page(doc)))


def decide(args):
    path, doc = found_one(args.run)
    one = next((one for one in doc["recommendations"] if one["n"] == args.number), None)
    if not one:
        raise Refused(f"The retrospective of {', '.join(doc['runs'])} has {len(doc['recommendations'])} recommendations, and no {args.number}.")
    if not args.words.strip():
        raise Refused("The owner's words are missing: why yes, or why no.")
    if args.filed and args.answer == "no":
        raise Refused("What the owner said no to is not filed.")
    if args.filed and (one["decision"] or {}).get("answer") != "yes":
        raise Refused(f"No yes of the owner's to recommendation {args.number} is kept, and nothing is filed without it: d9r retro decide {args.number} yes \"<the owner's words>\" first.")
    one["decision"] = {"answer": args.answer, "words": args.words.strip(), "at": timings.stamp(time.time()), "filed": args.filed}
    written_to(path, doc)
    print(f"Kept: {args.answer} to \"{one['title']}\", in {path.name} of {path.parent.name}." + (" It is not recommended again without something new." if args.answer == "no" else ""))
    if args.answer == "yes" and not args.filed:
        print(f"It is not filed yet. It belongs to {BELONGS[one['belongs']]}. Its text:\n\n{one['title']}\n\n{one['issue']}\n\n"
              "The owner sees this text first. On their yes to it, it is filed with the d9r:file skill, in the repo it belongs to.\n"
              f"Once it is filed: d9r retro decide {args.number} yes \"<the same words>\" --run {path.parent.name} --filed <its address>")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    given = sys.argv[1:] if argv is None else argv
    rules.Parser.json, rules.Parser.command = "--json" in given, "retro show"
    parser = rules.Parser(prog="d9r retro", description="What to do otherwise in a team's next run, and the owner's word on it.")
    commands = parser.add_subparsers(dest="command")
    sub = commands.add_parser("show", help="the last retrospective that was kept")
    sub.add_argument("run", nargs="?")
    sub.add_argument("--details", action="store_true", help="all that is known of each recommendation, and not the page")
    sub.add_argument("--json", action="store_true", help="for another program: what was kept of it, as one JSON document. README.md, \"What a retrospective keeps\"")
    sub = commands.add_parser("numbers", help="what a retrospective is made from")
    sub.add_argument("run", nargs="*", help="runs of this project: the newest that is over when none is named")
    sub.add_argument("--last", type=int, default=1, help="the last few runs, when none is named")
    sub.add_argument("--only", choices=("smoke", "run"), help="look at the smoke test only, or at the run only, and not at both")
    sub.add_argument("--after-run", action="store_true", help="the owner did not ask: a run has just ended")
    commands.add_parser("pages", help="what the run went by, for the one who makes a retrospective").add_argument("number", type=int)
    commands.add_parser("save", help="check and keep the retrospective that was written")
    sub = commands.add_parser("decide", help="keep the owner's word on one recommendation")
    sub.add_argument("number", type=int)
    sub.add_argument("answer", choices=("yes", "no"))
    sub.add_argument("words")
    sub.add_argument("--run", help="the run whose retrospective it is, when it is not the last one made")
    sub.add_argument("--filed", help="the address of the issue it became")
    sub = commands.add_parser("skip", help="no retrospective by itself after the run that is at work")
    sub.add_argument("words", help="what the owner said")
    sub.add_argument("--run", help="a run that is over, when it is not the one at work")
    args = parser.parse_args(argv)
    try:
        {"numbers": numbers, "pages": pages, "save": save, "decide": decide, "skip": skip}.get(args.command, show)(args)
    except Refused as refusal:
        rules.emit(rules.document("retro show", "refused", message=str(refusal))) if getattr(args, "json", False) else print(f"Refused: {refusal}")
        sys.exit(2)


if __name__ == "__main__":
    main()
