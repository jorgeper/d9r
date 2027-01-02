"""Where the time of one run of a team went: `d9r team timings`, and what is kept in the run's folder.

Everything is counted from two records, and by no model: what the swarm engine wrote while the run was going
(events.db in the run's folder), and what GitHub holds of its issues and pull requests. The result is one
document, timings.json. README.md, "The timings of a run", has its fields.

Four steps. What happened to an issue, from both records, is made into one list of happenings. The turns of the
agents are laid over it, and each part of a turn belongs to the issue it was about. What is left between is a wait,
and what the issue stood for at that moment says what for. What an agent did in each part, and how long, is worked out
in activities.py. What is not known is None or "not known", never 0.
"""
import contextlib
import json
import os
import pathlib
import re
import statistics
import subprocess
import time
from datetime import datetime, timezone

import activities
import board as rules
import check
import shell

if os.name == "nt":
    import msvcrt
else:
    import fcntl

FILE = "timings.json"
READ = (1, rules.SCHEMA)      # the documents of earlier runs that can still be read
UNKNOWN = "not known"
MANY = 4            # a suite that ran this often for one issue stands out
LATER = 120         # seconds without a sign of life, before the end was written: nobody was there to see it
AROUND = 10         # seconds that a check may begin before or after the call, or the run, that it is of
NEAR = 300          # seconds between a comment and a label that say the same result
KINDS = ("review", "test")
CHECKS = {"reviewer": "review", "tester": "test"}
# The labels of the team software-factory on a pull request: teams/software-factory/factory.py has them
ASKS = {"needs-review": "review", "needs-test": "test"}
RESULTS = {f"{kind}-{result}": (kind, result) for kind in KINDS for result in ("passed", "failed")}
BLOCKED, FOLLOW_UP = "blocked", "follow-up"
JOINT = "joint test"      # the tester tries all that was merged, as the lead asks for at the end of a run
# Labels of older runs, in which each issue had a tester or not: the board knows them no more
NO_TESTER, OWNER_CHOSE = "no-tester", "owner-chose"
LIST = re.compile(r"(?m)^ {0,3}\d+[.)] ")
REST = re.compile(r"(?im)^\W*(?:later|to try|questions)\b")      # what a review says beside what must be fixed
SAID = re.compile(r"(review passed|must fix|test passed|test failed)\b", re.I)
MEANS = {"review passed": ("review", "passed"), "must fix": ("review", "failed"),
         "test passed": ("test", "passed"), "test failed": ("test", "failed")}
# How a path begins in what gh or git says, and not an address as https://api.github.com/graphql
PATH = re.compile(r"""['"]?(?:[^\s'"]*\\|\b[A-Za-z]:/(?!/)|(?<![\w/])[.~][\w.-]*/|file:/|(?<![\w./~])/(?!/))(?:.*(?=:\s)|.*)""")
MENTION = re.compile(r"(?:pull/|issues/|#|\bissue-|\b(?:pr|issue) (?:view|edit|comment|diff|checks|review|checkout) )(\d+)")


# The engine's record

def ending(fields, at, last):
    """How a stretch of a run ended, and when: (how, when). One whose main process was gone is written down by
    whoever closed it, perhaps much later: its end was its last sign of life."""
    outcome, note, later = fields.get("outcome"), str(fields.get("note") or ""), at - last > LATER
    if "died" in (outcome, fields.get("ended")) or "died" in note:
        return "died", last
    if outcome == "stopped":      # an older record by d9r does not say which: a stop closes the run at once
        unsaid = note and not fields.get("ended")
        return ("died" if unsaid and later else "stopped"), last if note or later else at
    return {"quiescent": "finished", None: "stopped" if fields.get("stopped") else "finished"}.get(outcome, outcome), at


def read(folder, db, how):
    """What the engine wrote down, as far as it is about time. how: running, ended or dead, as running.state says."""
    it = {"stretches": [], "turns": [], "calls": [], "steers": [], "gone": [], "settled": {}, "agents": {}, "events": 0}
    rows = db.execute("select id, ts, agent, type, data from events order by id")
    last, still, opened = None, {}, {}
    skip = ("text", "usage", "permission", "environment_state")

    def leave(agent, at):
        """Ends the turn of an agent, and with it the steps that have no result yet."""
        if agent in still:
            still.pop(agent)["to"] = at
        for (whose, _), call in opened.items():
            if whose == agent and call["left"] is None:
                call["left"] = at

    def close(how_, at):
        it["stretches"][-1].update(ended=how_, to=at)
        for agent in {*still, *(whose for whose, _ in opened)}:
            leave(agent, at)
        opened.clear()

    for it["events"], ts, agent, kind, data in rows:
        fields = json.loads(data) if data and kind not in skip else {}
        going = it["stretches"] and "to" not in it["stretches"][-1]
        if kind in ("run_start", "run_resumed"):
            if going:
                close("died", last)
            elif it["stretches"] and it["stretches"][-1]["ended"] == "stopped" and it["stretches"][-1]["by_hand"]:
                it["stretches"][-1]["ended"] = "died"
            it["stretches"].append({"from": ts})
        elif kind == "run_done" and going:
            by_hand = bool(fields.get("note")) and fields.get("ended") is None
            close(*ending(fields, ts, last or ts))
            it["stretches"][-1]["by_hand"] = by_hand
        elif kind == "agent_start":
            it["agents"].setdefault(agent, {}).update({key: fields.get(key) for key in ("model", "effort", "command")})
        elif kind == "turn_start":
            leave(agent, ts)
            still[agent] = {"agent": agent, "from": ts, "to": None, "messages": fields.get("messages") or []}
            it["turns"].append(still[agent])
        elif kind in ("turn_end", "agent_error"):
            leave(agent, ts)
        elif kind == "steer":
            it["steers"].append((ts, agent, fields.get("text") or ""))
        elif kind == "completion":
            it["settled"][fields.get("request")] = ts
        elif kind == "tool_call":
            given = fields.get("input")
            call = {"agent": agent, "at": ts, "to": None, "back": None, "left": None, "title": str(fields.get("title") or ""), "input": given,
                    "kind": fields.get("kind"), "output": "", "shell": ""}
            if isinstance(given, dict) and isinstance(given.get("command"), str):
                call["shell"] = given["command"]
            elif fields.get("kind") == "command_execution":
                call["shell"] = unwrapped(call["title"])
            opened[agent, fields.get("call")] = call
            it["calls"].append(call)
        elif kind == "tool_result":
            call = opened.pop((agent, fields.get("call")), None)
            if call:
                call["output"], call["back"] = str(fields.get("output") or ""), ts      # back: the agent goes on, perhaps before it is done
                behind = isinstance(call["input"], dict) and (call["input"].get("run_in_background")
                                                              or call["input"].get("mode") == "async")
                if not behind and not re.search(r"moved to the background|still running", call["output"]):
                    call["to"] = ts
        if kind == "agent_error" or kind == "agent_done" and fields.get("stop") == "out of budget":
            it["gone"].append((ts, agent))
        last = ts
    if it["stretches"] and "to" not in it["stretches"][-1]:
        close(*(("running", time.time()) if how == "running" else ("died", last)))
    for call in it["calls"]:
        call["ran"] = shell.runs(call["shell"]) if call["shell"] else []
    printed(it["calls"])
    it["messages"] = {row[0]: dict(zip(("id", "at", "from", "to", "text", "asks"), row)) for row in db.execute(
        "select id, ts, sender, recipient, text, expect_reply from messages order by id")}
    return it


def printed(calls):
    """To each call all that it printed: also what its agent read later of a command that went on in a shell."""
    left = {}
    for call in calls:
        given = call["input"] if isinstance(call["input"], dict) else {}
        which = given.get("shellId") or given.get("bash_id") or given.get("task_id")
        call["printed"] = call["output"]
        if call["shell"]:
            which = which or next(iter(activities.SHELL_ID.findall(call["output"])), None)
            if which:
                left[call["agent"], str(which)] = call
        elif (call["agent"], str(which)) in left:
            left[call["agent"], str(which)]["printed"] += "\n" + call["output"]


def unwrapped(title):
    """A shell command without the shell that one program puts around it."""
    inner = re.match(r'^"?[^"]*?(?:powershell|pwsh|bash|sh)(?:\.exe)?"?\s+(?:-NoProfile\s+)?-(?:Command|lc|c)\s+(.*)$', title, re.S | re.I)
    return inner.group(1).strip().strip("'\"") if inner else title


def loaded(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {} if default is None else default


# GitHub

def seconds(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp() if stamp else None


def stamp(at):
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if at is not None else None


LABELLED = "... on LabeledEvent{createdAt label{name}} ... on UnlabeledEvent{createdAt label{name}}"
TIMELINE = {
    "issues": ("number title state createdAt updatedAt parent{number} labels(first:50){nodes{name}}",
               "LABELED_EVENT,UNLABELED_EVENT,CLOSED_EVENT,REOPENED_EVENT",
               LABELLED + " ... on ClosedEvent{createdAt} ... on ReopenedEvent{createdAt}"),
    "pullRequests": ("number title body state createdAt updatedAt additions deletions headRefName headRefOid "
                     "mergeCommit{oid} labels(first:50){nodes{name}}",
                     "LABELED_EVENT,UNLABELED_EVENT,ISSUE_COMMENT,PULL_REQUEST_COMMIT,MERGED_EVENT",
                     LABELLED + " ... on IssueComment{createdAt lastEditedAt body} ... on MergedEvent{createdAt} "
                     "... on PullRequestCommit{commit{oid committedDate parents{totalCount}}}"),
}


def timeline(kind, after=None):
    _, types, fields = TIMELINE[kind]
    more = f",after:{json.dumps(after)}" if after else ""
    return f"timelineItems(first:100{more},itemTypes:[{types}]){{pageInfo{{hasNextPage endCursor}} nodes{{__typename {fields}}}}}"


def from_github(repo, kind, begin, end):
    """The issues, or the pull requests, that may have been touched between two times, each with its history."""
    found, after = {}, None
    while True:
        where = "first:25,orderBy:{field:UPDATED_AT,direction:DESC}" + (f",after:{json.dumps(after)}" if after else "")
        page = rules.in_repo(repo, f"{kind}({where}){{pageInfo{{hasNextPage endCursor}} nodes{{{TIMELINE[kind][0]} {timeline(kind)}}}}}")[kind]
        for node in page["nodes"]:
            if seconds(node["updatedAt"]) < begin:
                return found
            if seconds(node["createdAt"]) > end:
                continue
            items = node["timelineItems"]
            node["events"] = list(items["nodes"])
            one = "issue" if kind == "issues" else "pullRequest"
            while items["pageInfo"]["hasNextPage"]:
                items = rules.in_repo(repo, f"{one}(number:{node['number']}){{{timeline(kind, items['pageInfo']['endCursor'])}}}")[one]["timelineItems"]
                node["events"] += items["nodes"]
            found[node["number"]] = node
        if not page["pageInfo"]["hasNextPage"]:
            return found
        after = page["pageInfo"]["endCursor"]


# What happened to each issue, from both records

def role(agent):
    return re.sub(r"[-_]?\d+$", "", agent)


def tool(call):
    """The name of a tool of the team's own world, whichever program called it."""
    return re.split(r"\.|-|__", call["title"])[-1] if "factory" in call["title"] else None


class Issues:
    """The issues of a run: {number: {"title", "pulls", "happenings": [{"at", "what", ...}]}}."""

    def __init__(self, record, issues, pulls):
        self.record, self.all, self.of_pull = record, {}, {}
        self.names = set(record["agents"])
        self.on_github = {"issues": issues, "pulls": pulls}
        for number, node in issues.items():
            self.from_issue(number, node)
        for call in record["calls"]:
            self.from_call(call)
        for number, node in pulls.items():
            named = re.search(r"\bRefs:? #(\d+)", node["body"] or "", re.I) or re.match(r"issue-(\d+)\b", node["headRefName"])
            if named:
                self.of_pull[number] = int(named.group(1))
        for number, node in pulls.items():
            if number in self.of_pull:
                self.from_pull(number, node)
        for it in self.all.values():
            it["happenings"].sort(key=lambda what: what["at"])
        self.from_messages()
        for it in self.all.values():
            it["happenings"].sort(key=lambda what: what["at"])

    def get(self, number):
        return self.all.setdefault(number, {"title": None, "pull": None, "commits": [], "happenings": []})

    def add(self, number, at, what, **more):
        self.get(number)["happenings"].append({"at": at, "what": what, **more})

    def from_issue(self, number, node):
        it = self.get(number)
        it["title"] = node["title"]
        for event in node["events"]:
            at, on = seconds(event["createdAt"]), event["__typename"] == "LabeledEvent"
            if event["__typename"] in ("ClosedEvent", "ReopenedEvent"):
                self.add(number, at, "closed" if event["__typename"] == "ClosedEvent" else "reopened")
                continue
            label = event["label"]["name"]
            what = {rules.QUEUED: "queued", rules.IN_PROGRESS: "started", rules.READY: "ready", rules.NEEDS_OWNER: "owner",
                    rules.ACCEPTED: "accepted", BLOCKED: "blocked", rules.IN_A_ROW: "in a row"}.get(label)
            if what:
                self.add(number, at, what, on=on)
            elif label in self.names and on:
                self.add(number, at, "developer", who=label)

    def from_call(self, call):
        """What an agent did through the team's tools or gh. Of a pull request or an issue that GitHub told about,
        only what GitHub does not know: who it was."""
        agent, name = call["agent"], tool(call)
        if name == "start":
            done = re.search(r"#(\d+) (.*?): in progress", call["output"])
            if done:
                number = int(done.group(1))
                at = call["to"] or call["at"]
                self.add(number, at, "developer", who=agent)
                if number not in self.on_github["issues"]:
                    self.get(number)["title"] = done.group(2)
                    self.add(number, at, "started", on=True)
        elif name == "merge":
            done = re.search(r"Merged pull request #(\d+) into \S+ #(\d+)", call["output"])
            if done:
                pull, number = map(int, done.groups())
                self.of_pull.setdefault(pull, number)
                if pull not in self.on_github["pulls"]:
                    self.get(number)["pull"] = pull
                    self.add(number, call["to"] or call["at"], "merged")
        elif "gh pr create" in call["shell"]:
            made = re.search(r"/pull/(\d+)", call["output"])
            about = re.search(r"Refs:? #(\d+)|--head\s+\S*?issue-(\d+)", call["shell"])
            number = int(about.group(1) or about.group(2)) if about else self.in_hand(agent, call["at"])
            if made and number:
                pull = int(made.group(1))
                self.of_pull.setdefault(pull, number)
                if pull not in self.on_github["pulls"]:
                    self.get(number)["pull"] = pull
                    for label, kind in ASKS.items():
                        if label in call["shell"]:
                            self.add(number, call["to"] or call["at"], "asked", kind=kind)
        else:
            for pull, rest in re.findall(r"gh pr edit (\d+)([^\n;&|]*)", call["shell"]):
                if int(pull) in self.of_pull and int(pull) not in self.on_github["pulls"]:
                    for label in re.findall(r"--add-label[ =][\"']?([\w,-]+)", rest):
                        for one in label.split(","):
                            self.labelled(self.of_pull[int(pull)], call["to"] or call["at"], one, agent)

    def labelled(self, number, at, label, who=None):
        if label in ASKS:
            self.add(number, at, "asked", kind=ASKS[label])
        elif label in RESULTS:
            self.result(number, at, *RESULTS[label], who=who)

    def in_hand(self, agent, at):
        mine = [(what["at"], number) for number, it in self.all.items() for what in it["happenings"]
                if what["what"] == "developer" and what["who"] == agent and what["at"] <= at]
        return max(mine)[1] if mine else None

    def result(self, number, at, kind, result, who=None, commit=None, edited=False, faults=None):
        """A comment and a label about the same are one result, which came when the first of them did. A comment
        that was edited says what it said last: then the label is right."""
        for what in self.get(number)["happenings"]:
            if what["what"] == "result" and what["kind"] == kind and abs(what["at"] - at) <= NEAR \
                    and (what["result"] == result or edited):
                what["at"], what["who"], what["commit"] = min(what["at"], at), who or what["who"], what["commit"] or commit
                what["faults"] = what["faults"] or faults
                return
        self.add(number, at, "result", kind=kind, result=result, who=who, commit=commit, faults=faults)

    def from_pull(self, pull, node):
        number = self.of_pull[pull]
        it = self.get(number)
        commits = [{"sha": event["commit"]["oid"], "at": seconds(event["commit"]["committedDate"]),
                    "merge": event["commit"]["parents"]["totalCount"] > 1}
                   for event in node["events"] if event["__typename"] == "PullRequestCommit"]
        if it["pull"] is None or node["state"] == "MERGED":
            it.update(pull=pull, commits=commits, head=node["headRefOid"], lines=(node["additions"], node["deletions"]),
                      merged_as=(node["mergeCommit"] or {}).get("oid") if node["state"] == "MERGED" else None)
        on_it = [label["name"] for label in node["labels"]["nodes"] if label["name"] in self.names]
        for event in sorted(node["events"], key=lambda event: event["__typename"] == "IssueComment"):      # labels first
            at = seconds(event.get("createdAt"))
            if event["__typename"] == "MergedEvent":
                self.add(number, at, "merged")
            elif event["__typename"] == "LabeledEvent":
                label = event["label"]["name"]
                who = self.author(pull, label, at)
                if label in RESULTS and not who:
                    fits = [name for name in on_it if CHECKS.get(role(name)) == RESULTS[label][0]]
                    who = fits[0] if len(fits) == 1 else None
                self.labelled(number, at, label, who)
            elif event["__typename"] == "UnlabeledEvent" and RESULTS.get(event["label"]["name"], ("", ""))[1] == "passed":
                self.add(number, at, "withdrawn", kind=RESULTS[event["label"]["name"]][0])      # the code changed after it
            elif event["__typename"] == "IssueComment":
                who, _, text = rules.said(event["body"].lstrip("\ufeff"))
                means = SAID.match(text)
                if means and who != "owner":
                    edited = bool(event["lastEditedAt"])
                    named = re.findall(r"\b[0-9a-f]{7,40}\b", event["body"]) if not edited else []
                    had = [commit["sha"] for commit in commits if commit["at"] <= at and any(commit["sha"].startswith(sha) for sha in named)]
                    kind, result = MEANS[means.group(1).lower()]
                    faults = len(LIST.findall(REST.split(text)[0])) if (kind, result) == ("review", "failed") else 0
                    self.result(number, at, kind, result, who=who, commit=had[-1] if had else None, edited=edited, faults=faults or None)

    def author(self, pull, label, at):
        """Which agent put a label on: GitHub knows only the owner, whose login they all have."""
        for call in self.record["calls"]:
            if call["at"] - 5 <= at <= (call["to"] or call["at"] + 600) + 5 and label in call["shell"] \
                    and re.search(rf"(?<!\d){pull}(?!\d)", call["shell"]):
                return call["agent"]
        return None

    def from_messages(self):
        """A developer that asks again after a fix may say so in a message only. One that asks writes to whom."""
        for message in self.record["messages"].values():
            kind = CHECKS.get(role(message["to"]))
            number = self.mentioned(message["text"])
            if not kind or number not in self.all or self.developer(number, message["at"]) != message["from"]:
                continue
            it, before = self.all[number], None
            for what in it["happenings"]:
                if what["at"] <= message["at"] + 60 and what["what"] in ("asked", "result") and what["kind"] == kind:
                    before = what
            fixed = not it["commits"] or any(before and before["at"] < commit["at"] <= message["at"] for commit in it["commits"])
            if before and before["what"] == "asked":
                before.setdefault("who", message["to"])
            elif not before or before["result"] == "failed" and fixed:
                self.add(number, message["at"], "asked", kind=kind, who=message["to"])
                it["happenings"].sort(key=lambda what: what["at"])

    def developer(self, number, at):
        who = None
        for what in self.all.get(number, {}).get("happenings", []):
            if what["what"] == "developer" and (who is None or what["at"] <= at):
                who = what["who"]
        return who

    def mentioned(self, text):
        """The first issue a text is about, also when it names its pull request."""
        for number in map(int, MENTION.findall(text or "")):
            number = self.of_pull.get(number, number)
            if number in self.all:
                return number
        return None


def standing(happenings, at):
    """Where an issue stood at a moment."""
    now = {"queued": False, "started": False, "ready": False, "owner": False, "blocked": False, "over": False,
           "in a row": False, "review": None, "test": None,
           "untested": not any(what.get("kind") == "test" for what in happenings)}      # by itself: the one tester of a run comes after the merges
    for what in happenings:
        if what["at"] > at:
            break
        kind = what["what"]
        if kind in ("queued", "started", "ready", "owner", "blocked", "in a row"):
            now[kind] = what["on"]
        elif kind == "asked":
            now[what["kind"]] = "asked"
        elif kind == "result":
            now[what["kind"]] = what["result"]
        elif kind == "withdrawn" and now[what["kind"]] == "passed":
            now[what["kind"]] = None
        elif kind in ("merged", "closed"):
            now["over"] = True
        elif kind == "reopened":
            now["over"] = False
    now["building"] = now["started"] or now["ready"] or bool(now["review"] or now["test"])
    now["active"] = not now["over"] and (now["queued"] or now["building"])
    return now


def waits_for(now):
    """What an issue nobody works on waits for."""
    if now["owner"]:
        return "owner"
    if now["blocked"]:
        return "issue"
    if not now["building"]:
        return "agent"
    asked = [kind for kind in KINDS if now[kind] == "asked"]
    if asked:
        return " and ".join(asked)
    if "failed" in (now["review"], now["test"]):
        return "agent"
    if now["review"] == "passed":      # the test comes after the review, for an issue that gets one
        return "merge" if now["test"] == "passed" or now["untested"] else "test"
    return UNKNOWN


def rows_before(issues):
    """{number: when the last of the issues that went before it in the owner's row was done}. The owner says with a go that some
    issues are built one after the other: until then an issue of the row waits since that was ordered, and not for the team."""
    def begun(number):
        return first(issues[number]["happenings"], float("-inf"), float("inf"), "started") or float("inf")

    def done(number):
        """When it was out of the way of the next one: merged, closed, or out of the row."""
        in_work = False
        for what in issues[number]["happenings"]:
            now = standing(issues[number]["happenings"], what["at"])
            goes_on = now["in a row"] and now["building"] and not now["over"]
            if in_work and not goes_on:
                return what["at"]
            in_work = goes_on
        return float("inf")
    row = [number for number, it in issues.items() if any(what["what"] == "in a row" for what in it["happenings"])]
    return {number: max((done(other) for other in row if other != number and begun(other) < begun(number)), default=None) for number in row}


# The agents' time

def joined(spans):
    """Without the cuts between two parts that are the same."""
    out = []
    for span in spans:
        if span["to"] <= span["from"]:
            continue
        if out and out[-1]["to"] == span["from"] and all(out[-1][key] == span[key] for key in span if key not in ("from", "to")):
            out[-1]["to"] = span["to"]
        else:
            out.append(dict(span))
    return out


def work(record, issues):
    """{agent: the parts of its turns, each with the issue it was about}."""
    found = {agent: [] for agent in record["agents"]}
    told, steps = {}, {}
    for at, agent, text in record["steers"]:
        told.setdefault(agent, []).append((at, text))
    for call in record["calls"]:
        given = call["input"] if isinstance(call["input"], dict) else {}
        about = next((f"#{given[key]}" for key in ("issue", "pull") if tool(call) and given.get(key)), call["shell"])
        steps.setdefault(call["agent"], []).append((call["at"], about))
    about = {}
    for turn in record["turns"]:
        agent = turn["agent"]
        points = [(turn["from"], record["messages"].get(number, {}).get("text")) for number in turn["messages"]][:1]
        points += [(at, text) for at, text in told.get(agent, []) + steps.get(agent, []) if turn["from"] <= at < turn["to"]]
        points = sorted(points or [(turn["from"], "")], key=lambda point: point[0])
        cursor, spans = turn["from"], []
        for at, text in points + [(turn["to"], None)]:
            spans.append({"from": cursor, "to": at, "state": "working", "issue": about.get(agent), "for": None})
            cursor, named = at, issues.mentioned(text)
            if named and role(agent) != "lead":
                builder = issues.developer(named, at)
                if builder == agent or role(agent) != "dev":
                    about[agent] = named
        found.setdefault(agent, []).extend(spans)
        over = standing(issues.all[about[agent]]["happenings"], turn["to"])["over"] if about.get(agent) else False
        if over:
            about.pop(agent)
    return {agent: joined(spans) for agent, spans in found.items()}


def between(record, issues, worked, rounds):
    """{agent: all of its time}: its work, and between its turns what it waited for, or that it slept."""
    found = {}
    for agent, spans in worked.items():
        asked = [(message["at"], record["settled"].get(message["id"], float("inf"))) for message in record["messages"].values()
                 if message["from"] == agent and message["asks"]]
        mine = [number for number, it in issues.all.items()
                if any(what["what"] == "developer" and what["who"] == agent for what in it["happenings"])]
        points = {at for pair in asked for at in pair} | {what["at"] for number in mine for what in issues.all[number]["happenings"]}
        points |= {at for entry in rounds if entry["who"] == agent for at in (entry["began_at"], entry["ended_at"]) if at}

        def idle(at, gone):
            """What an agent that is not in a turn does, at a moment: (state, issue, what for)."""
            if gone:
                return "gone", None, None
            waits = any(start <= at < end for start, end in asked)
            held = []
            for number in mine:
                now = standing(issues.all[number]["happenings"], at)
                if now["building"] and not now["over"] and issues.developer(number, at) == agent:
                    why = waits_for(now)
                    held.append((why == "owner", number, ("answer" if waits else UNKNOWN) if why in ("agent", UNKNOWN) else why))
            for entry in rounds:
                if entry["who"] == agent and entry["kind"] in KINDS and entry["began_at"] and not standing(
                        issues.all[entry["issue"]]["happenings"], at)["over"] and entry["began_at"] <= at < (entry["ended_at"] or float("inf")):
                    held.append((False, entry["issue"], "answer" if waits else UNKNOWN))
            if held:
                _, number, why = min(held)
                return "waiting", number, why
            return ("waiting", None, "answer") if waits else ("asleep", None, None)

        all_of_it = []
        for stretch in record["stretches"]:
            inside = [span for span in spans if span["from"] >= stretch["from"] and span["to"] <= stretch["to"]]
            gone = next((at for at, name in record["gone"] if name == agent and stretch["from"] <= at <= stretch["to"]), float("inf"))
            cursor = stretch["from"]
            for span in inside + [{"from": stretch["to"], "to": stretch["to"]}]:
                cuts = sorted({cursor, span["from"]} | {at for at in points | {gone} if cursor < at < span["from"]})
                for start, end in zip(cuts, cuts[1:]):
                    state, number, why = idle((start + end) / 2, start >= gone)
                    all_of_it.append({"from": start, "to": end, "state": state, "issue": number, "for": why})
                if "state" in span:
                    all_of_it.append(span)
                cursor = span["to"]
        found[agent] = joined(all_of_it)
    return found


# The issues' time

def had_tester(rounds, on_github):
    """Whether a tester tried an issue, in this run or an earlier one: rounds are all it ever had. None when that is not known."""
    tests = [entry for entry in rounds if entry["kind"] == "test"]
    if any(role(entry["who"] or "") == "tester" for entry in tests):
        return True
    return None if not on_github or any(entry["result"] and not entry["who"] for entry in tests) else False


def rounds_of(number, it, issues, worked):
    """Each time an issue was built, reviewed, tested and merged: who, when, how it went, and of which commit."""
    found, open_, build, passed = [], {}, None, None

    def begin(kind, who, asked_at=None, began_at=None):
        found.append({"issue": number, "kind": kind, "who": who, "asked_at": asked_at, "began_at": began_at,
                      "ended_at": None, "result": None, "faults": None, "commit": None, "commit_from": None, "again_after": None})
        return found[-1]

    def built(at):
        if build:
            build.update(ended_at=at, result="built")

    for what in it["happenings"]:
        at, kind = what["at"], what["what"]
        if kind == "started" and what["on"] and not build and not found:
            build = begin("build", issues.developer(number, at + 60), began_at=at)
        elif kind == "asked":
            built(at)
            build = None
            if what["kind"] not in open_:
                open_[what["kind"]] = begin(what["kind"], what.get("who"), asked_at=at)
            elif what.get("who") and not open_[what["kind"]]["who"]:
                open_[what["kind"]]["who"] = what["who"]
        elif kind == "result":
            entry = open_.pop(what["kind"], None) or begin(what["kind"], None)
            entry.update(who=what["who"] or entry["who"], ended_at=at, result=what["result"], faults=what["faults"], commit=what["commit"],
                         commit_from="comment" if what["commit"] else None)
            passed = at if what["result"] == "passed" else None
            if what["result"] == "failed" and not build:
                build = begin("build", issues.developer(number, at), asked_at=at)
                build["again_after"] = what["kind"]
            elif what["result"] == "passed" and build and build["again_after"] == what["kind"]:
                built(at)
                build = None
        elif kind == "merged":
            built(at)
            build = None
            begin("merge", issues.developer(number, at), asked_at=passed).update(
                ended_at=at, result="merged", commit=it.get("head"), commit_from="merge" if it.get("head") else None)
    for entry in found:
        if entry["began_at"] is None and entry["who"]:
            others = [other for other in found if other is not entry and other["who"] == entry["who"]]
            shared = entry["kind"] == "test" and any(
                other["kind"] == "review" and other["ended_at"] and entry["ended_at"] and abs(other["ended_at"] - entry["ended_at"]) <= NEAR
                for other in others)
            after = max([entry["asked_at"] or 0] + [other["ended_at"] for other in others
                                                    if other["ended_at"] and other["ended_at"] < (entry["ended_at"] or float("inf"))])
            if not shared:      # one agent that gives two results in one go: how long the second took is not known
                its = [max(span["from"], after) for span in worked.get(entry["who"], []) if span["issue"] == number
                       and span["to"] > after and span["from"] < (entry["ended_at"] or float("inf"))]
                if not entry["asked_at"] and len(its) > 1 and its[0] == after:
                    its.pop(0)      # the rest of the turn that gave the result before this one
                entry["began_at"] = its[0] if its else None
        if entry["commit"] is None:
            # known by the time alone only when no commit came while it went on, or while it may have
            since = entry["ended_at"] if entry["kind"] == "build" else entry["began_at"] or entry["asked_at"]
            newest = [next((commit["sha"] for commit in reversed(it["commits"]) if commit["at"] <= at), None)
                      for at in (since, entry["ended_at"]) if at]
            if entry["result"] and len(newest) == 2 and newest[0] == newest[1] is not None:
                entry["commit"], entry["commit_from"] = newest[0], "time"
        shas = [commit["sha"] for commit in it["commits"]]
        merged = any(what["what"] == "merged" for what in it["happenings"])
        entry["of_merged"] = entry["commit"] == it["head"] if merged and it.get("head") and entry["commit"] else None
        entry["commits_after"] = sum(not commit["merge"] for commit in it["commits"][shas.index(entry["commit"]) + 1:]) \
            if entry["commit"] in shas else None
    return found


def time_of_issue(it, number, record, worked, before_it=None):
    """All of an issue's time in the run: worked on, and by whom, or waiting, and for what. before_it: when the last of those
    that the owner ordered to go before it was done."""
    spans, before = [], None
    its_work = [(span["from"], span["to"], agent) for agent, mine in worked.items() for span in mine if span["issue"] == number]
    for stretch in record["stretches"]:
        if before is not None and standing(it["happenings"], before)["active"]:
            spans.append({"from": before, "to": stretch["from"], "state": "waiting", "by": None, "for": "run", "ordered": False})
        points = {what["at"] for what in it["happenings"]} | {before_it or 0} | {at for start, end, _ in its_work for at in (start, end)}
        cuts = sorted({stretch["from"], stretch["to"]} | {at for at in points if stretch["from"] < at < stretch["to"]})
        for start, end in zip(cuts, cuts[1:]):
            middle = (start + end) / 2
            now = standing(it["happenings"], middle)
            if not now["active"]:
                continue
            by = sorted({agent for from_, to, agent in its_work if from_ <= middle < to})
            why = None if by else waits_for(now)
            spans.append({"from": start, "to": end, "state": "working" if by else "waiting", "by": by or None, "for": why,
                          "ordered": why in ("agent", "issue") and not now["building"] and now["in a row"] and middle < (before_it or 0)})
        before = stretch["to"]
    return joined(spans)


def totals(spans, state):
    return round(sum(span["to"] - span["from"] for span in spans if span["state"] == state))


def waited(spans):
    found = {}
    for span in spans:
        if span["state"] == "waiting":
            found[span["for"]] = found.get(span["for"], 0) + span["to"] - span["from"]
    return {why: round(took) for why, took in sorted(found.items(), key=lambda pair: -pair[1]) if round(took)}


# The project's own suites

def git(root, *args):
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def as_it_was(root, path, at):
    """A file of the project as the run found it, or else as it is now."""
    was = (git(root, "rev-list", "-1", f"--before={int(at)}", "HEAD") or "").strip()
    text = git(root, "show", f"{was}:{path}") if was else None
    if text is None:
        try:
            text = (pathlib.Path(root) / path).read_text(encoding="utf-8")
        except (OSError, ValueError):
            return None
    return text


def commands(page):
    """The tests of a project, from the table "Check it" in its d9r.md: {level: [command]}."""
    rows, found = [], {"unit": [], "smoke": [], "full": []}
    for name, cell in re.findall(r"^\|\s*\*\*([^*|]+)\*\*[^|]*\|([^|]*)\|", page or "", re.M):
        its = re.findall(r"`([^`]+)`", cell)
        if not its and "above" in cell:
            its = [command for row in rows for command in row]
        rows.append(its)
        level = {"unit tests": "unit", "smoke test": "smoke", "full test": "full"}.get(name.strip().lower())
        if level:
            found[level] = its
    return found


def recorded(record, kept, going):
    """The checks of this run that `d9r check` kept a record of, as runs of their level, and the calls of the agents that they were
    found in. A record that names no agent of the run is somebody else's, unless an agent's own call fits it. going: whether the
    run is, and with it perhaps a check that has no end yet."""
    import running      # which needs this page itself
    calls = [(call, levels) for call in record["calls"] if (levels := {activities.checked(words, call["printed"]) for words in call["ran"]} - {None})]
    runs, of = [], {}
    for one in sorted(kept, key=lambda one: one["agent"] not in record["agents"]):
        at, level, named = one["started_at"], one["level"], one["agent"] in record["agents"]
        if level not in ("smoke", "full") or not any(stretch["from"] - AROUND <= at <= stretch["to"] + AROUND for stretch in record["stretches"]):
            continue
        fits = [call for call, levels in calls if level in levels and (call["agent"] == one["agent"] or not named and not of.get(id(call)))
                and call["at"] - AROUND <= at <= (call["to"] or float("inf")) + AROUND]
        call = min(fits, key=lambda call: abs(call["at"] - at), default=None)
        if not call and not named:
            continue
        if call:
            of.setdefault(id(call), named)
        ended, its = one["ended_at"], {"passed": one["passed"], "test_seconds": one["seconds"], "code": one["code"], "failed_tests": one["failed_tests"]}
        goes_on = not ended and going and running.alive(one["pid"])
        runs.append({"level": level, "at": at, "agent": call["agent"] if call else one["agent"], "times": 1,
                     "seconds": round(ended - at, 1) if ended else round(call["to"] - at, 1) if call and call["to"] and not goes_on else None,
                     **its, "by_hand": 0, "cut_off": None if goes_on else not ended})
    return runs, set(of)


def suites(record, have, worked, merged=(), limit=check.LIMIT, kept=(), going=False):
    """How often the smoke test and the full test ran, and how long. What `d9r check` kept a record of is counted from that.
    The rest is found in the calls of the agents, where one call counts at the highest level it holds; where both levels have
    the same command, as the smoke test. An issue that was merged without a full test that could be recognised is named: it is
    not known that there was none."""
    have = {level: have[level] for level in ("smoke", "full")}
    look = {level: [each for command in its for each in activities.wanted(command)] for level, its in have.items()}
    if have["full"] == have["smoke"]:
        look["full"] = []
    found = {level: {"command": its or None, "runs": [] if its else None} for level, its in have.items()}
    smoke = []      # every result of it, also of one that is counted as a part of a full test
    runs, known = recorded(record, kept, going)
    for run in runs:
        its = found[run.pop("level")]
        run["issue"] = about(worked, run["agent"], run["at"])
        its["runs"] = [*(its["runs"] or []), run]
        smoke += [run] if its is found["smoke"] and run["passed"] is not None else []
    for call in record["calls"]:
        ran = call["ran"]
        by_hand = {level: min((sum(activities.same(words, *each) for words in ran) for each in its), default=0) for level, its in look.items()}
        times = dict(by_hand)
        for words in ran if id(call) not in known else ():
            level = activities.checked(words, call["printed"])
            if level in times:
                times[level] += 1
        level = "full" if times["full"] else "smoke" if times["smoke"] else None
        said = results(call["printed"]) if level and id(call) not in known else {}
        if level:
            issue = about(worked, call["agent"], call["at"])
            smoke += [{**said["smoke"], "at": call["at"], "issue": issue}] if "smoke" in said else []
            found[level]["runs"] = found[level]["runs"] or []
            found[level]["runs"].append({"at": call["at"], "agent": call["agent"], "issue": issue, "times": times[level],
                                         "seconds": round(call["to"] - call["at"], 1) if call["to"] else None,
                                         **(said.get(level) or NOT_SAID), "by_hand": by_hand[level], "cut_off": None})
    for its in (smoke, *(its["runs"] or [] for its in found.values())):
        its.sort(key=lambda one: one["at"])
    seen = found["full"]["runs"]
    unseen = [number for number in merged if all(run["issue"] != number for run in seen)] if seen is not None else None
    for its in found.values():
        runs = its["runs"]
        if its is found["full"] and unseen and not runs:
            runs = None
        its["times"] = sum(run["times"] for run in runs) if runs is not None else None
        its["by_hand"] = sum(run["by_hand"] for run in runs) if runs is not None else None
        its["cut_off"] = sum(bool(run["cut_off"]) for run in runs) if runs is not None else None
        its["seconds"] = round(sum(run["seconds"] or 0 for run in runs)) if runs is not None and any(run["seconds"] is not None for run in runs) else None
        its["seconds_not_known_for"] = sum(run["seconds"] is None for run in runs) if runs is not None else None
    took = [one["test_seconds"] for one in smoke if one["passed"]]
    found["smoke"].update(limit_seconds=limit if have["smoke"] else None, middle_seconds=statistics.median(took) if took else None, over_limit=sum(each > limit for each in took) if took else None)
    found["full"]["not_seen_for"] = unseen
    for run in found["full"]["runs"] or []:
        earlier = [one["passed"] for one in smoke if run["issue"] and one["issue"] == run["issue"] and one["at"] <= run["at"]]
        run["smoke_passed_before"] = earlier[-1] if earlier else None
        run["smoke_let_it_through"] = let_through(run, found["full"]["runs"], smoke) if have["full"] != have["smoke"] else False
    return found


NOT_SAID = {"passed": None, "test_seconds": None, "code": None, "failed_tests": None}


def results(text):
    """What `d9r check` said of each level, as far as it can be read in what was printed: {level: its last result}."""
    return {level.lower(): {"passed": how == "passed in", "test_seconds": float(took), "code": code,
                            "failed_tests": re.findall(r"<([^<>]*)>", failed or "") or None}
            for level, how, took, _, code, failed in (match.groups() for match in check.RESULT.finditer(text))}


def let_through(run, full, smoke):
    """Whether the smoke test had let through what this full test caught. None when that cannot be told: it is known only when
    both were of the same code. A full test that passes another time on the same code found nothing that smoke could miss."""
    if run["passed"] is not False or not run["code"]:
        return None
    if any(other["passed"] and other["code"] == run["code"] for other in full):
        return False
    same = [one["passed"] for one in smoke if one["code"] == run["code"]]
    return any(same) if same else None


# What the checks filed, and the test of several changes together

def about(worked, agent, at):
    return next((span["issue"] for span in worked.get(agent, []) if span["from"] <= at < span["to"]), None)


def joint_tests(record, issues, rounds, worked):
    """The tests in which the tester tried what was merged. What asks for one is a message of nobody who builds or checks, that is
    first about a merged issue and names two of them or more, or no other. It goes on until the tester gets other work."""
    found = []
    merged = {number: at for number, it in issues.all.items() if (at := first(it["happenings"], 0, float("inf"), "merged"))}
    for message in record["messages"].values():
        who, at = message["to"], message["at"]
        if CHECKS.get(role(who)) != "test" or role(message["from"]) in ("dev", *CHECKS):
            continue
        named = [issues.of_pull.get(number, number) for number in map(int, MENTION.findall(message["text"] or ""))]
        named = [number for number in dict.fromkeys(named) if number in issues.all]
        its = [number for number in named if merged.get(number, float("inf")) <= at]
        if not its or named[0] not in its or len(its) == 1 < len(named):
            continue
        other = [begun for entries in rounds.values() for entry in entries if entry["who"] == who and entry["kind"] in KINDS
                 and (begun := entry["began_at"] or entry["asked_at"]) and begun > at]
        until = min(other, default=float("inf"))
        before = next((one for one in found if one["who"] == who and one["until"] > at), None)
        if before:      # more words about the same one
            before["issues"] = sorted({*before["issues"], *its})
            continue
        spans = [(max(span["from"], at), min(span["to"], until)) for span in worked.get(who, []) if span["to"] > at and span["from"] < until]
        found.append({"who": who, "asked_at": at, "ended_at": spans[-1][1] if spans else None, "issues": sorted(its),
                      "working_seconds": round(sum(to - start for start, to in spans)), "until": until})
    return found


def filed(record, on_github, asked, worked, joint, begin, end):
    """The issues that the agents filed while the run went on, each with the check it came from. asked: whether GitHub
    answered, which then knows every one of them."""
    found = {}
    for call in record["calls"]:
        for number in map(int, re.findall(r"/issues/(\d+)", call["printed"])):
            node, by_hand = on_github.get(number), "issue create" in call["shell"]
            if number in found or node and not call["at"] - 5 <= seconds(node["createdAt"]) <= (call["to"] or call["at"] + 600) + 5 or not node and (asked or not by_hand):
                continue
            title, label = (re.search(pattern, call["shell"]) for pattern in (r"(?:--title|-t)[ =](['\"])(.+?)\1", r"\bP[0-2]\b"))
            found[number] = {"number": number, "title": title and title.group(2), "priority": label and label.group(0), "at": call["at"], "by": call["agent"],
                             "check": None, "issue": about(worked, call["agent"], call["at"]), "state": None}
    for number, node in on_github.items():
        labels = [label["name"] for label in node["labels"]["nodes"]]
        if begin <= seconds(node["createdAt"]) <= end and (number in found or FOLLOW_UP in labels):
            one = found.setdefault(number, {"number": number, "by": None, "check": None, "issue": None})
            one.update(title=node["title"], priority=rules.priority(labels), at=seconds(node["createdAt"]), state=node["state"].lower())
    for one in found.values():
        one["check"] = CHECKS.get(role(one["by"] or ""))
        if any(one["by"] == test["who"] and test["asked_at"] <= one["at"] <= min(test["until"], (test["ended_at"] or 0) + LATER) for test in joint):
            one["check"], one["issue"] = JOINT, None      # which of them it is in is known only when the issue says so
        parent = (on_github.get(one["number"], {}).get("parent") or {}).get("number")
        one["issue"] = parent or one["issue"]
    return [{key: one[key] for key in ("number", "title", "priority", "state", "at", "by", "check", "issue")} for _, one in sorted(found.items())]


# The document

def program(command):
    """The name of an agent's program, without where it is on this machine."""
    first = command[0] if isinstance(command, list) and command else command
    return re.split(r"[\\/]", str(first))[-1].rsplit(".", 1)[0].lower() if first else None


def team_of(swarm, root, begin):
    place = next((str(part).replace("\\", "/") for part in (swarm.get("environment") or {}).get("command") or []
                  if re.search(r"[\\/]team[\\/][\w.-]+[\\/]", str(part))), None)
    name = re.search(r"/team/([\w.-]+)/", place).group(1) if place else swarm.get("name")
    try:
        origin = json.loads(as_it_was(root, f"team/{name}/reference.json", begin) or "{}")
    except ValueError:
        origin = {}
    return {"name": name, "reference": origin.get("reference"), "d9r": origin.get("d9r")}


def first(happenings, begin, end, what, **more):
    return next((one["at"] for one in happenings if one["what"] == what and begin <= one["at"] <= end
                 and one.get("on", True) and all(one.get(key) == value for key, value in more.items())), None)


def whole(folder, db, how, root):
    """The timings of a run, as the document that is kept and printed. Its times are in seconds until they are public."""
    record = read(folder, db, how)
    if not record["stretches"]:
        raise ValueError(f"The record of {folder.name} holds no start of a run: there is nothing to count.")
    swarm, state = loaded(folder / "swarm.json"), loaded(folder / "state.json").get("agents") or {}
    for agent in swarm.get("agents") or []:
        mine = record["agents"].setdefault(agent.get("id"), {})
        for key in ("model", "effort", "command"):
            mine[key] = mine.get(key) or agent.get(key)
    begin, end = record["stretches"][0]["from"], record["stretches"][-1]["to"]
    missing, repo, from_hub = [], None, {"issues": {}, "pullRequests": {}}
    try:
        repo = rules.this_repo()
        for kind in from_hub:
            from_hub[kind] = from_github(repo, kind, begin, end)
    except Exception as error:  # noqa: BLE001 - whatever is wrong with GitHub, the engine's own record is kept
        missing.append({"what": "from GitHub: when an issue was queued, waited for the owner or was accepted, the commits, the "
                                "lines changed, and what an agent's own commands do not show",
                        "why": PATH.sub("(a file)", (str(error).strip().splitlines() or [type(error).__name__])[0])[:200]})
    on_github = not missing
    issues = Issues(record, from_hub["issues"], from_hub["pullRequests"])
    for it in issues.all.values():
        it["happenings"] = [what for what in it["happenings"] if what["at"] <= end]
    everything = issues.all
    live = {number for number, it in issues.all.items()
            if any(standing(it["happenings"], at)["active"] for at in [begin] + [what["at"] for what in it["happenings"] if what["at"] >= begin])}
    issues.all = {number: it for number, it in sorted(issues.all.items()) if number in live}
    worked = work(record, issues)
    rounds = {number: rounds_of(number, it, issues, worked) for number, it in issues.all.items()}
    before, issues.all = issues.all, everything      # a test of several changes may be of some that an earlier run merged
    joint = joint_tests(record, issues, rounds, worked)
    issues.all = before
    tried = {number: had_tester(its, on_github) for number, its in rounds.items()}
    for number, its in rounds.items():      # what came before this run is that other run's
        rounds[number] = [entry for entry in its if entry["ended_at"] is None or entry["ended_at"] >= begin]
        for entry in rounds[number]:
            for key in ("asked_at", "began_at"):
                if entry[key] and entry[key] < begin:
                    entry[key], entry["began_before"] = None, True
            if entry.get("began_before") and entry["began_at"] is None:
                entry["began_at"] = next((span["from"] for span in worked.get(entry["who"], []) if span["issue"] == number), None)
    spans = between(record, issues, worked, [entry for its in rounds.values() for entry in its])
    page = as_it_was(root, "d9r.md", begin)
    tests = commands(page)
    steps = activities.steps_of(record["calls"], activities.Page(page, [command for its in tests.values() for command in its], root))
    done = {agent: [(span, activities.laid(span, steps.get(agent, []))) for span in its if span["state"] == "working"] for agent, its in spans.items()}

    def doing(number, agent=None, begin=begin, end=end):
        """What was done on an issue, by one agent or by all of them."""
        return activities.between([piece for name, its in done.items() if agent in (None, name)
                                   for span, pieces in its if span["issue"] == number for piece in pieces], begin, end)
    for number, its in rounds.items():
        for entry in its:
            took = activities.seconds(doing(number, entry["who"], entry["began_at"], entry["ended_at"] or end)) if entry["who"] and entry["began_at"] else None
            entry.update(working_seconds=None if took is None else sum(took.values()), activity_seconds=took)

    listed, before = [], rows_before(everything)
    for number, it in issues.all.items():
        happened, its = it["happenings"], time_of_issue(it, number, record, worked, before.get(number))
        labels = [label["name"] for label in from_hub["issues"].get(number, {}).get("labels", {}).get("nodes", [])]
        passed = {kind: max((entry["ended_at"] for entry in rounds[number] if entry["kind"] == kind and entry["result"] == "passed"), default=None) for kind in KINDS}
        opened = max((what["at"] for what in happened if what["what"] == "reopened" and what["at"] <= end), default=begin)
        merged = first(happened, max(begin, opened), end, "merged")      # not one that was taken out again
        if standing(happened, end)["untested"] and all(entry["kind"] != "test" for entry in rounds[number]):
            del passed["test"]
        queued = max((what["at"] for what in happened if what["what"] == "queued" and what["on"]), default=None)
        listed.append({
            "number": number, "title": it["title"], "priority": rules.priority(labels), "pull": it["pull"], "developer": issues.developer(number, end),
            "started_before": standing(happened, begin)["building"],
            "queued_at": queued, "started_at": first(happened, begin, end, "started"),
            "ready_for_review_at": first(happened, begin, end, "asked"),
            "passed_at": max(passed.values()) if all(passed.values()) else None,
            "accepted_at": first(happened, begin, end, "accepted"), "merged_at": merged,
            "commit": it.get("head") if merged else None, "merged_as": it.get("merged_as") if merged else None,
            "had_tester": tried[number],
            "no_tester_from": None if NO_TESTER not in labels else "owner" if OWNER_CHOSE in labels else "suggestion",
            "lines": dict(zip(("added", "removed"), it["lines"])) if it.get("lines") else None,
            "working_seconds": totals(its, "working"), "waiting_seconds": waited(its),
            "ordered_wait_seconds": round(sum(span["to"] - span["from"] for span in its if span["ordered"])) if on_github else None,
            "activity_seconds": activities.seconds(doing(number)),
            "rounds": [{key: value for key, value in entry.items() if key != "issue"} for entry in rounds[number]], "spans": its})

    merged = [it["number"] for it in sorted(listed, key=lambda it: it["merged_at"] or 0) if it["merged_at"]]
    last = last_of(listed, worked, begin) if how != "running" else None
    tests = suites(record, tests, worked, merged, check.limit_of(page or ""), check.records(root, begin - AROUND, end + AROUND), how == "running")
    team = team_of(swarm, root, begin)
    agents = []
    for name, facts in record["agents"].items():
        mine, skills = spans.get(name, []), {}
        for span, pieces in done.get(name, []):
            within = [step for step in steps.get(name, []) if span["from"] <= step["at"] < span["to"]]
            span.update(activity_seconds=activities.seconds(pieces), steps=[
                {"at": step["at"], "seconds": round(step["seconds"], 1), "activity": step["activity"], "description": step["description"]} for step in within])
        for step in steps.get(name, []):
            for skill in step["skills"]:
                skills.setdefault(skill, step["at"])
        agents.append({
            "name": name, "program": program(facts.get("command")), "model": facts.get("model"), "effort": facts.get("effort"),
            "tokens": (state.get(name) or {}).get("tokens"), "turns": sum(turn["agent"] == name for turn in record["turns"]),
            "working_seconds": totals(mine, "working"), "waiting_seconds": waited(mine), "asleep_seconds": totals(mine, "asleep"),
            "gone_seconds": totals(mine, "gone"), "activity_seconds": activities.seconds([piece for _, pieces in done.get(name, []) for piece in pieces]),
            "skills": [{"name": skill, "at": at} for skill, at in skills.items()], "spans": mine})

    def lacks(what, why):
        missing.append({"what": what, "why": why})
    if not team["d9r"]:
        lacks("the version of the team", "its folder in the project says no reference it was copied from")
    if any(not agent["effort"] for agent in agents):
        lacks("the effort of " + ", ".join(agent["name"] for agent in agents if not agent["effort"]), "the run's record does not say it")
    if any(agent["tokens"] is None for agent in agents):
        lacks("the tokens of " + ", ".join(agent["name"] for agent in agents if agent["tokens"] is None), "the run's record does not say them")
    for level, its in tests.items():
        if its["command"] is None:
            lacks(f"how often the {level} test ran", 'd9r.md names no command for it under "Check it"')
    if tests["full"]["command"] and tests["full"]["command"] == tests["smoke"]["command"]:
        lacks("which runs of the whole suite were a full test", "it is the command of the smoke test too, and only `d9r check full` tells them apart")
    elif tests["full"]["not_seen_for"]:
        lacks("whether the full test was run for " + ", ".join(f"#{number}" for number in tests["full"]["not_seen_for"]),
              "no command that was seen could be told to be it, which does not mean that it was not run")
    unseen = sum(entry["kind"] in KINDS and not entry["began_at"] for its in rounds.values() for entry in its)
    if unseen:
        lacks(f"when {unseen} of the reviews and tests began", "no turn of an agent could be told to be about them")
    ran = [stretch["to"] - stretch["from"] for stretch in record["stretches"]]
    return dated(rules.document(
        "team timings", run=folder.name, repo=repo, team=team, state=record["stretches"][-1]["ended"], made_at=time.time(),
        record_events=record["events"], from_github=on_github, began_at=begin, ended_at=end, seconds=round(sum(ran)), down_seconds=round(end - begin - sum(ran)),
        stretches=[{"from": one["from"], "to": one["to"], "ended": one["ended"]} for one in record["stretches"]],
        merged=merged, activities_are=activities.HOW,
        activity_seconds=activities.seconds([piece for its in done.values() for _, pieces in its for piece in pieces]),
        ended_on=last, suites=tests, joint_tests=[{key: value for key, value in test.items() if key != "until"} for test in joint],
        filed=filed(record, from_hub["issues"], on_github, worked, joint, begin, end), issues=listed, agents=agents, missing=missing))


def last_of(listed, worked, begin):
    """The issue the end of the run waited for: the one merged last, or one that was still worked on after that."""
    def until(it):
        return it["merged_at"] or max((span["to"] for agent, spans in worked.items() for span in spans if span["issue"] == it["number"]), default=0)
    last = max(listed, key=until, default=None)
    if not last or not until(last):
        return None
    before = max((it["merged_at"] for it in listed if it["merged_at"] and it is not last and it["merged_at"] < until(last)), default=None)
    return {"issue": last["number"], "merged": bool(last["merged_at"]), "until": until(last),
            "seconds": round(until(last) - (begin if last["started_before"] else last["started_at"] or begin)),
            "seconds_after_the_one_before": round(until(last) - before) if before else None}


def dated(what):
    """Every moment as GitHub writes it."""
    if isinstance(what, dict):
        return {key: stamp(value) if isinstance(value, (int, float)) and (key.endswith("_at") or key in ("at", "from", "to", "until"))
                else dated(value) for key, value in what.items()}
    return [dated(one) for one in what] if isinstance(what, list) else what


@contextlib.contextmanager
def alone(path, wait=True):
    """No other program that asks for the same file goes on until this is done, or this program has ended. With
    wait=False it gives False at once when another program is at it, and with a number after so many seconds."""
    until = time.monotonic() + (0 if wait is True else wait)
    with open(path, "a+b") as file:
        file.seek(0)
        while True:
            try:
                if os.name == "nt":
                    msvcrt.locking(file.fileno(), msvcrt.LK_LOCK if wait is True else msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(file, fcntl.LOCK_EX if wait is True else fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if wait is True:
                    raise
                if time.monotonic() >= until:
                    yield False
                    return
                time.sleep(0.1)
        try:
            yield True
        finally:
            if os.name == "nt":
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def keep(folder, doc):
    """Write the document into the run's folder, and return the one that is there now. What was counted from more of the
    run's record stays, as when a watcher and a stop count at once. So does what was made with GitHub, for a run that has
    not moved since."""
    with alone(folder / "timings.lock"):
        had = loaded(folder / FILE)
        if had.get("schema") in READ and (
                had.get("record_events", 0) > doc["record_events"]
                or had.get("from_github") and not doc["from_github"]
                and (had.get("ended_at"), had.get("state")) == (doc["ended_at"], doc["state"])):
            return had
        return written(folder / FILE, doc)


def written(path, doc):
    new = path.with_name(f"{FILE}.{os.getpid()}")
    new.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for again in range(5):
        try:
            os.replace(new, path)
            break
        except PermissionError:      # Windows: another program has it open for a moment
            if again == 4:
                new.unlink(missing_ok=True)
                raise
            time.sleep(0.2)
    return doc


# What a person reads

def long(took):
    if took < 60:
        return f"{took:.0f} s"
    minutes = round(took / 60)
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02} min"


WAITS = {"agent": "for a free agent", "issue": "for another issue", "owner": "for the owner", "review": "for a review", "test": "for a test",
         "review and test": "for a review and a test", "merge": "for its turn to merge", "answer": "for an answer",
         "run": "for the team to come back", UNKNOWN: "for something that is not known"}


def parts(took):
    return ", ".join(f"{long(time_)} {WAITS.get(why, why)}" for why, time_ in sorted(took.items(), key=lambda pair: -pair[1]) if time_)


def did(took, most=None):
    """The activities, the longest first."""
    return ", ".join(f"{what} {long(time_)}" for what, time_ in sorted(took.items(), key=lambda pair: -pair[1])[:most])


def added(maps):
    found = {}
    for one in maps:
        for key, value in one.items():
            found[key] = found.get(key, 0) + value
    return found


def lines(doc):
    """Where the time went, in a few lines."""
    ends = {"finished": "and finished", "stopped": "and was stopped", "died": "and its main process died", "running": "so far, and goes on"}
    out = [f"{doc['run']} took {long(doc['seconds'])} {ends.get(doc['state'], 'and ended: ' + str(doc['state']))}"
           + (f", without the {long(doc['down_seconds'])} that it was down" if doc["down_seconds"] else "") + ". "
           + (f"It merged {len(doc['merged'])}: {', '.join(f'#{number}' for number in doc['merged'])}." if doc["merged"] else "It merged nothing.")]
    agents = doc["agents"]
    by_role = added({role(agent["name"]): agent["working_seconds"]} for agent in agents)
    worked = ", ".join(f"{name} {long(took)}" for name, took in sorted(by_role.items(), key=lambda pair: -pair[1]) if took)
    waits = added(agent["waiting_seconds"] for agent in agents)
    out.append(f"The agents worked {long(sum(by_role.values()))} in all" + (f": {worked}" if worked else "") + ". "
               + (f"With work in hand they waited {long(sum(waits.values()))}: {parts(waits)}." if waits else "None waited with work in hand."))
    last = doc["ended_on"]
    if last:
        it = next(it for it in doc["issues"] if it["number"] == last["issue"])
        out.append(f"The end waited for #{last['issue']}, " + ("begun before this run, " if it["started_before"] else "") + f"{long(last['seconds'])} "
                   + ("from the start of this run" if it["started_before"] or not it["started_at"] else "from its start") + (" to its merge" if last["merged"] else ", and it is not merged")
                   + (f", {long(last['seconds_after_the_one_before'])} after the merge before it" if last["seconds_after_the_one_before"] else "")
                   + f". It was worked on for {long(it['working_seconds'])}" + (f", and waited {parts(it['waiting_seconds'])}" if any(it["waiting_seconds"].values()) else "") + ".")
    going = [it for it in doc["issues"] if not it["merged_at"] and it["working_seconds"]] if doc["state"] == "running" else []
    if going:
        out.append("Not merged yet: " + "; ".join(f"#{it['number']}, worked on for {long(it['working_seconds'])}" for it in going) + ".")
    ordered = [f"#{it['number']} {long(it['ordered_wait_seconds'])}" for it in doc["issues"] if it.get("ordered_wait_seconds")]
    if ordered:
        out.append(f"Waited since the owner ordered to build them in a row, which is a part of the waits above: {', '.join(ordered)}.")
    if doc.get("activity_seconds"):
        out.append(f"What the agents did, {doc['activities_are']}: {did(doc['activity_seconds'])}.")
    odd = stands_out(doc)
    if odd:
        out.append("What stands out: " + "; ".join(odd) + ".")
    if doc["missing"]:
        out.append("Not found: " + "; ".join(f"{one['what']} ({one['why']})" for one in doc["missing"]) + ".")
    if not doc["from_github"]:
        out.append(f"What GitHub did not say is filled in by asking again once it answers: d9r team timings {doc['run']}")
    return out


def stands_out(doc):
    odd = []
    for kind in reversed(KINDS):
        late = [(it["number"], entry) for it in doc["issues"] for entry in it["rounds"]
                if entry["kind"] == kind and entry["result"] == "passed" and entry["commits_after"]]
        if late:
            odd.append(f"{len(late)} {kind}{'s' * (len(late) > 1)} that passed {'were' if len(late) > 1 else 'was'} of code that changed afterwards ("
                       + ", ".join(f"#{number}" for number in dict.fromkeys(number for number, _ in late)) + ")")
    for level, its in doc["suites"].items():
        per = added({run["issue"]: run["times"]} for run in its["runs"] or [] if run["issue"])
        typed = added({run["issue"]: run.get("by_hand", 0)} for run in its["runs"] or [])
        many = [f"{times} times for #{number}" + (f" ({typed[number]} of them typed by hand)" if typed[number] else "")
                for number, times in sorted(per.items(), key=lambda pair: -pair[1]) if times >= MANY]
        if many:
            odd.append(f"the {level} test ran " + ", ".join(many[:3]) + (f", and {MANY} times or more for {len(many) - 3} others" if many[3:] else ""))
        if its.get("cut_off"):
            odd.append(f"the {level} test was cut off {its['cut_off']} time{'s' * (its['cut_off'] > 1)}")
    again = {it["number"]: sum(entry["result"] == "failed" for entry in it["rounds"]) for it in doc["issues"]}
    often = [f"#{number} ({times} times)" for number, times in sorted(again.items(), key=lambda pair: -pair[1]) if times > 1]
    if often:
        odd.append("sent back more than once: " + ", ".join(often))
    return odd


def make(folder, db, how, root):
    """Count, keep, and give the document: what every caller does."""
    return keep(folder, whole(folder, db, how, root))
