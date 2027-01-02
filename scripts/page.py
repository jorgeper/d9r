"""The page of a retrospective, from what was kept of it: five sections in markdown, with the columns of its tables lined up,
and a last line on how long it took to make.

Nothing is worked out here but sums, and nothing is made up: what was not kept is said to be not known. A text that a model
wrote has a limit for its cell, so that no line is wider than WIDE. README.md, "Look back at a run", says what is on it.
"""
import re
import textwrap

import returns
from score import counted, million
from timings import JOINT, long

WIDE = 120
MINUTES = 10      # the limit of one retrospective. skills/retro/SKILL.md says it before it starts
WHERE = {"orders": "My orders", "handbook": "Handbook", "d9r.md": "d9r.md", "team": "Team", "protocol": "Protocol"}      # what can be changed
ANSWERS = ("yes", "maybe", "no")
WHY = 88                                                 # characters, of why one of them held the run back or did not
SHORT = {"change": 40, "saves": 18, "loses": 25}         # and of the cells of a recommendation
NAMES = {"smoke test": "Smoke test", "full test": "Full test", "test": "Test of an issue", JOINT: "Test of the whole", "review": "**Review**"}
WORTH = {"worth it": "yes", "not worth it": "no", "too little to tell": "can't tell"}
UNKNOWN = "not known"


def cell(text):
    """A text as it can stand in a table."""
    return re.sub(r"\s+", " ", str(text)).strip().replace("|", "\\|")


def cut(text, most):
    text = cell(text)
    return text if len(text) <= most else text[:most - 3].rstrip("\\ ") + "..."


def table(head, rows, right=()):
    """Lines of a markdown table. right: the columns whose cells stand to the right."""
    wide = [max(3, *(len(row[at]) for row in [head, *rows])) for at in range(len(head))]

    def line(cells):
        return "| " + " | ".join(text.rjust(wide[at]) if at in right else text.ljust(wide[at]) for at, text in enumerate(cells)) + " |"
    return [line(head), "|" + "|".join("-" * (size + 1) + ":" if at in right else ":" + "-" * (size + 1) for at, size in enumerate(wide)) + "|", *map(line, rows)]


def mark(score):
    return "?" if score is None else "10" if score == 10 else f"{score:.1f}"


def making(doc):
    """How long it took to make, to the second: in whole minutes one just over its limit would look as if it had kept it."""
    took = doc["took_seconds"]
    return (f"Making this retrospective took {f'{took // 60} min ' * (took >= 60)}{took % 60} s, "
            f"{'over' if took > MINUTES * 60 else 'within'} its limit of {MINUTES} minutes.")


def page(doc):
    """A retrospective as the owner reads it: [line]."""
    card, runs = doc.get("scorecard"), doc["runs"]
    name = cut(runs[0] if len(runs) == 1 else f"{runs[0]} to {runs[-1]}, {len(runs)} runs", 90)
    if not card:
        why = "only the smoke test was looked at" if doc.get("looks_at") == ["smoke"] else "it was made before there were scores"
        out = [f"# {name}: no score", "", f"This retrospective has no score: {why}."]
    else:
        whole = card["overall"]
        out = [f"# {name}: " + (f"{mark(whole['score'])} / 10" if whole["score"] is not None else "can't tell"), ""]
        if whole["score"] is None:
            out += [f"OVERALL can't tell: {whole['why_none']}.", ""]
        out += textwrap.wrap(whole["summary"], WIDE)
        if whole["limited_to"]:
            out += ["", f"A serious bug was found after a merge: that limits the score to {whole['limited_to']}."]
    score = {its["part"]: mark(its["score"]) if its["score"] is not None else "can't tell" for its in card["parts"]} if card else {}
    none = ["", "No score."]
    out += ["", "## 1. Scorecard", *(["", *table(("Part", "Score", "Why"), [(its["part"].capitalize(), mark(its["score"]), cut(its["why"], 95)) for its in card["parts"]], (1,))]
                                     if card else none)]
    out += ["", "## 2. What I got, what I paid" + (f": {score['value']}" if card else ""), *(["", *table(("What", "How much"), paid(card))] if card else ["", "Not known."])]
    out += ["", "## 3. What the tests got me" + (f": {score['tests']}" if card else ""), *checks(doc, card)]
    out += ["", "## 4. What held it back", "", *(table(("Where", "Held it back?", "Why"), [(WHERE[its["where"]], its["answer"], cut(its["why"], WHY)) for its in card["held_back"]])
                                             if card else ["Not known."])]
    return [*out, "", "## 5. What to change, fastest first", "", *changes(doc), "", making(doc)]


def paid(card):
    got, cost, each = card["got"], card["paid"], card["each_issue"]
    by = got["by_priority"]
    sorts = UNKNOWN if None in by.values() else ", ".join(f"{count} {name}" for name, count in by.items() if count)
    lines = f"{got['lines_changed']:,} lines changed" if got["lines_changed"] is not None else "lines changed not known"
    merged = counted(got["merged"], "issue") if got["merged"] == got["issues"] else f"{got['merged']} of {counted(got['issues'], 'issue')}"
    roles = [its for its in cost["by_role"] if its["tokens"] != 0]
    shown = roles if len(roles) <= 5 else sorted(roles, key=lambda its: -(its["tokens"] or 0))[:4]

    def share(tokens):
        return "?" if tokens is None else f"{100 * tokens / cost['tokens']:.0f}%" if cost["tokens"] else million(tokens)
    who = [f"{cut(its['role'], 12)} {share(its['tokens'])}" for its in shown]
    if len(shown) < len(roles):
        rest = [its["tokens"] for its in roles if its not in shown]
        who.append(f"others {share(None if None in rest else sum(rest))}")
    return [("Got", (f"{merged} merged" + (", their priorities not known" if sorts == UNKNOWN else f": {sorts}" if sorts else "") + f"; {lines}") if got["merged"] else f"nothing: 0 of {counted(got['issues'], 'issue')} merged"),
            ("Paid", f"{long(cost['seconds'])}, " + (f"{million(cost['tokens'])} tokens" if cost["tokens"] is not None else "tokens not known") + (f": {', '.join(who)}" if who else "")),
            ("Each issue", f"{long(each['seconds'])} and " + (f"{million(each['tokens'])} tokens" if each["tokens"] is not None else "tokens not known")
             if each["seconds"] is not None else "nothing was merged")]


def became(rows):
    """What became of what some checks found: (fixed, serious ones filed, small ones filed, nothing)."""
    fixed, filed, nothing = (sum(its["became"][key] for its in rows) for key in ("fixed", "filed", "nothing"))
    serious = min(filed, sum(one["priority"] in returns.BAD for its in rows for one in its["filed"]))
    return fixed, serious, filed - serious, nothing


def found(its):
    """What one check found, as a cell."""
    if its["ran"] == 0:
        return "did not run" + (f": {its['why_not_run']}" if its.get("why_not_run") else "")
    if its["ran"] is None or its["found"] is None:
        return "not known whether it ran" if its["ran"] is None else UNKNOWN
    if not its["found"]:
        return "nothing known" if its["at_least"] else "nothing"
    fixed, serious, small, nothing = became([its])
    parts = [(fixed, "", "fixed before merge"), (serious, " serious", "filed for later"), (small, " small", "filed for later"), (nothing, "", "never fixed")]
    parts = [part for part in parts if part[0]]
    most = "at least " * its["at_least"]
    if len(parts) == 1:
        return f"{most}{its['found']}{parts[0][1]}, {parts[0][2]}"
    return f"{most}{its['found']}" + (": " + ", ".join(f"{count}{kind} {what}" for count, kind, what in parts) if parts else "")


def took(rows):
    """The minutes of some checks. What did not run took none."""
    ran = [its["seconds"] for its in rows if its["ran"] != 0]
    known = [seconds for seconds in ran if seconds is not None]
    return "-" if not ran else "?" if not known else "<1" if sum(known) < 30 else f"{sum(known) / 60:.0f}"


def used(rows, tokens=None):
    """The tokens of some checks, or those that are known of them together."""
    ran = [its["tokens"] for its in rows if its["ran"] != 0]
    tokens = tokens if None in ran else sum(ran)
    return "-" if not ran else "?" if tokens is None else f"{tokens / 1e6:.1f}M"


def checks(doc, card):
    rows = {its["check"]: its for its in doc.get("return") or []}
    if not rows:
        return ["", "Not known."]
    out, groups = [], {}
    for name, its in rows.items():
        groups.setdefault(returns.GROUPS[name], []).append(its)
    if card:
        its, ran = card["tests"], [one for one in rows.values() if one["found"]]
        fixed, serious, small, nothing = became(rows.values())
        filed = " and ".join(f"{count} {kind}" for count, kind in ((serious, "serious"), (small, "small")) if count)
        parts = [f"{fixed} fixed before merge"] * bool(fixed) + [f"{filed} one{'s' * (serious + small != 1)} filed for later"] * bool(filed) + [f"{nothing} never fixed"] * bool(nothing)
        got = ("how many bugs they found is not known" if its["found"] is None else "at least " * any(one["at_least"] for one in ran)
               + counted(its["found"], "bug") + " found" + (": " + ", ".join(parts) if parts else "")) if its["found"] != 0 else "no bug that is known"
        cost = (f"{million(its['tokens'])} tokens for review and manual tests" + ", the rest not known" * bool(its["tokens_not_known"])) if its["tokens"] is not None else "tokens not known"
        out += ["", *table(("What", "How much"), [("Got", got), ("Paid", f"{long(its['seconds']) if its['seconds'] is not None else 'time not known'}; {cost}")])]

    def verdict(its):
        return WORTH.get(its.get("verdict"), "can't tell")

    def together(name):
        its = groups[name]
        known = [one["found"] for one in its if one["found"] is not None and one["ran"] != 0]
        said = "did not run" if all(one["ran"] == 0 for one in its) else UNKNOWN if not known else \
            "at least " * any(one["at_least"] and one["found"] for one in its) + str(sum(known)) if sum(known) else \
            "nothing known" if any(one["at_least"] or one["found"] is None for one in its) else "nothing"
        # what the testers used is not known for each thing they tested, and it is for all of it
        tokens = card["tests"]["tokens"] if card and name == "manual" else None
        review = groups["review"][0]
        tokens = None if tokens is None or review["ran"] != 0 and review["tokens"] is None else tokens - (review["tokens"] if review["ran"] else 0)
        return f"**{name.capitalize()}**", took(its), used(its, tokens), said, ""
    body = []
    for group, names in (("automated", ("smoke test", "full test")), ("manual", ("test", JOINT)), (None, ("review",))):
        body += [together(group)] if group else []
        names = [name for name in names if rows[name].get("why_not_run") != returns.WHOLE]
        body += [(NAMES[name], took([rows[name]]), used([rows[name]]), cut(found(rows[name]), 65), verdict(rows[name])) for name in names]
    out += ["", *table(("Check", "Min", "Tokens", "Found", "Worth it?"), body, (1, 2))]
    if doc.get("looks_at") == ["run"]:
        out += ["", "The smoke test itself was not looked at, as you asked."]
    if doc.get("looks_at") == ["smoke"]:
        out += ["", *(line for its in doc.get("smoke") or [] for line in textwrap.wrap(returns.smoke_line(its), WIDE))]
    return out


def changes(doc):
    its = doc["recommendations"]
    if not its:
        return ["Nothing to recommend: nothing in these numbers is worth a change."]
    rows = []
    for one in its:
        short = one.get("short") or {"change": one["title"], "saves": one["saves"], "loses": one["loses"]}      # an older one has only its long texts
        rows.append((str(one["n"]), WHERE.get(one.get("where"), UNKNOWN), *(cut(short[key], most) for key, most in SHORT.items()), one["sure"]))
    said = [f"{one['decision']['answer']} to {one['n']}" + " (filed)" * bool(one["decision"].get("filed")) for one in its if one.get("decision")]
    waits = "" if len(said) == len(its) else "Nothing was changed or filed: each waits for your yes or no. " if not said else "The others wait for your yes or no. "
    return [*table(("#", "Where", "Change", "Saves", "We'd lose", "Sure"), rows, (0,)), "",
            (f"You said {', '.join(said)}. " if said else "") + waits + "The details: d9r retro show --details"]
