"""The score of a retrospective: what a run gave and cost, by fixed rules on its numbers. No model is asked.

README.md, "The score of a run", has the rules in words. A rule or a number here that changes raises RULES, which is kept with
each score: two scores can be compared only when they were worked out in the same way.

Three steps: `facts` reads one run from its timings, `added_up` makes one of several runs, and `card` works out the scores. They
are worked out from numbers that are not rounded, and rounded only in what is kept. What is not known is None: a part that needs
it has no score, and says why.
"""
import returns
import timings
from returns import BAD, total

RULES = 1
PER_ISSUE, PER_LINE = 2_000_000, 8_000      # the normal tokens for a merged issue, and for a changed line. Fitted to five runs
PER_BUG = 1_000_000                         # the normal tokens of a review or a test for each bug it finds. Fitted to three runs
NORMAL = 7                                  # the score of a normal price
ENOUGH = 3                                  # bugs: with fewer, what one cost says nothing
SERIOUS = 5                                 # the most that a run with a serious bug after a merge can get
ROLES = {"dev": "developers", "reviewer": "review", "tester": "testers", "lead": "lead"}
UNTESTED, UNSURE = "no tester tried these changes", "it is not known whether a tester tried these changes"
UNCOUNTED = "the bugs found after a merge are not known"
PRICES = ((0.9, "at a low price"), (1.1, "at a normal price"), (1.3, "at a slightly high price"), (2, "at a high price"))


def sure(values):
    """The sum, or None when one of them is not known."""
    values = list(values)
    return None if any(value is None for value in values) else sum(values)


# The numbers of a run

def after_merge(doc):
    """The bugs that were found after a merge: {the issue's number: whether it is a serious one}. A joint test is of what is merged."""
    merged = {it["number"]: it["merged_at"] for it in doc["issues"] if it["merged_at"]}
    return {one["number"]: one["priority"] in BAD for one in doc.get("filed", [])
            if one["check"] == timings.JOINT or one["issue"] in merged and merged[one["issue"]] <= one["at"]}


def tested(doc):
    """Whether a tester tried any of the changes, before or after the merge. None when that is not known."""
    had = [it.get("had_tester") for it in doc["issues"]]
    if any(had) or any(one["working_seconds"] for one in doc.get("joint_tests", [])):
        return True
    return None if None in had or "joint_tests" not in doc else False


def time_of(it, on_github):
    """The time of one issue, as the score needs it. That the team was down is no time of the run."""
    again = [entry["working_seconds"] if "again_after" in entry else None for entry in it["rounds"]
             if entry["kind"] == "build" and entry.get("again_after", True)]
    return {"working": it["working_seconds"], "redoing": sure(again), "ordered": it.get("ordered_wait_seconds"),
            "waiting": sum(took for why, took in it["waiting_seconds"].items() if why != "run") if on_github else None}      # without GitHub nobody knows when it was queued


def facts(doc):
    """One run, from its timings."""
    rows = {its["check"]: its for its in returns.rows(doc)}
    used = {}
    for agent in doc["agents"]:
        used.setdefault(timings.role(agent["name"]), []).append(agent["tokens"] if agent["turns"] else 0)
    used = {name: sure(its) for name, its in used.items()}
    checks = {"reviewer": rows["review"]["ran"], "tester": sure(rows[check]["ran"] for check in ("test", timings.JOINT))}
    return {
        "issues": {it["number"]: {"merged": bool(it["merged_at"]), "priority": it.get("priority"), "time": time_of(it, doc["from_github"]),
                                  "lines": sum(it["lines"].values()) if it["lines"] else None}
                   for it in doc["issues"]},
        # older timings have no priorities, and without GitHub nobody knows every issue that was filed
        "priorities_known": doc["from_github"] and all("priority" in it for it in doc["issues"]), "bugs_known": doc["from_github"] and "filed" in doc,
        "seconds": doc["seconds"], "used": used, "tested": tested(doc), "bugs": after_merge(doc),
        "checks_used": sure(0 if ran == 0 else None if ran is None else used.get(name) for name, ran in checks.items())}


def added_up(runs):
    """Several runs as one. An issue that two of them worked on is one issue, with the time of both."""
    issues, used, bugs = {}, {}, {}
    for its in runs:
        for number, it in its["issues"].items():
            had = issues.setdefault(number, {**it, "time": dict.fromkeys(it["time"], 0)})
            had.update(merged=had["merged"] or it["merged"], **{key: it[key] if it[key] is not None else had[key] for key in ("priority", "lines")},
                       time={key: sure((had["time"][key], it["time"][key])) for key in it["time"]})
        for name, tokens in its["used"].items():
            used[name] = sure((used.get(name, 0), tokens))
        bugs.update(its["bugs"])
    had = [its["tested"] for its in runs]
    return {"issues": issues, "used": used, "bugs": bugs, **{key: all(its[key] for its in runs) for key in ("priorities_known", "bugs_known")},
            "seconds": sum(its["seconds"] for its in runs), "tested": True if any(had) else None if None in had else False,
            "checks_used": sure(its["checks_used"] for its in runs)}


# The rules. Each gives a part with its score not rounded yet

def part(name, score, why, why_none=None, **numbers):
    score = None if why_none else max(0, min(10, score))
    return {"part": name, "score": score, "why_none": why_none, "why": f"can't tell: {why_none}" if why_none else why, "numbers": numbers}


def delivered(merged, issues):
    return part("delivered", 10 * merged / issues if issues else None, f"{merged} of {counted(issues, 'issue')} merged",
                None if issues else "no issue was in work", merged=merged, issues=issues)


def quality(serious, small, merged, tried):
    found = f"{counted(serious, 'serious bug')} found after merge" if serious else "no serious bug known after merge"
    return part("quality", 10 - 5 * serious / merged if merged and serious is not None else None, found + (f"; {counted(small, 'small one')}" if small else ""),
                UNTESTED if tried is False else UNSURE if tried is None else UNCOUNTED if serious is None else None if merged else "nothing was merged",
                serious_bugs=serious, small_bugs=small, merged=merged)


def value(tokens, merged, lines):
    normal = None if lines is None else PER_ISSUE * merged + PER_LINE * lines
    unknown = "the tokens are not known" if not tokens else "how many lines changed is not known" if normal is None else None
    return part("value", None if unknown else NORMAL * normal / tokens, f"{million(tokens)} tokens; {million(normal)} is normal for this much work",
                unknown, tokens=tokens, normal_tokens=normal)


def speed(redoing, waiting, of, ordered):
    """waiting and of are without what the owner ordered."""
    lost = sure((redoing, waiting))
    unknown = ("how long the issues waited, without what you ordered, is not known" if waiting is None else "how long the work that was done again took is not known" if redoing is None
               else None if of else "nothing was merged")
    its = [(round(took / 60), what) for took, what in ((redoing, "redoing work"), (waiting, "waiting")) if took and round(took / 60)]
    return part("speed", None if unknown else 10 * (1 - 2 * lost / of),
                f"{sum(took for took, _ in its)} of {round((of or 0) / 60)} min lost" + (": " + ", ".join(f"{took} {what}" for took, what in its) if its else ""),
                unknown, lost_seconds=lost, redoing_seconds=redoing, waiting_seconds=waiting, of_seconds=of, ordered_wait_seconds=ordered)


def tests(tokens, bugs):
    unknown = ("how many bugs they found is not known" if bugs is None else
               f"{counted(bugs, 'bug')} found, and it takes {ENOUGH}" if bugs < ENOUGH else
               "the tokens of the review and the manual tests are not known" if not tokens else None)
    each = tokens / bugs if tokens and bugs else None
    return part("tests", None if unknown else NORMAL * PER_BUG / each, f"{million(each)} tokens per bug found; about {million(PER_BUG)} is normal",
                unknown, tokens=tokens, bugs=bugs, tokens_per_bug=None if each is None else round(each))


def overall(parts, serious):
    """The share that was merged, times the plain average of the other parts that can be told. serious: whether a serious bug is
    known, also when it is not known that it was the only one."""
    by = {its["part"]: its for its in parts}
    known = [its["score"] for its in parts[1:] if its["score"] is not None]
    untried = by["quality"]["why_none"] if by["quality"]["why_none"] in (UNTESTED, UNSURE) else None
    why = by["delivered"]["why_none"] or untried or (None if known else "none of its parts can be told")
    score = None if why else by["delivered"]["score"] / 10 * sum(known) / len(known)
    limited = score is not None and serious and score > SERIOUS
    return {"score": SERIOUS if limited else score, "why_none": why, "limited_to": SERIOUS if limited else None, "summary": summary(by)}


# What is kept

def card(its, rows):
    """All of the scorecard but what held the run back, which is for the one who makes the retrospective to say. its: a run, as
    `facts` or `added_up` gives it; rows: what its checks cost and found, as returns.py gives it."""
    merged = {number: it for number, it in its["issues"].items() if it["merged"]}
    time = {key: sure(it["time"][key] for it in merged.values()) for key in ("working", "waiting", "redoing", "ordered")}
    lines, tokens, number = sure(it["lines"] for it in merged.values()), sure(its["used"].values()), len(merged)
    waiting = None if None in (time["waiting"], time["ordered"]) else max(0, time["waiting"] - time["ordered"])
    serious = sum(its["bugs"].values())
    bugs = (serious, len(its["bugs"]) - serious) if its["bugs_known"] else (None, None)
    parts = [delivered(number, len(its["issues"])), quality(*bugs, number, its["tested"]), value(tokens, number, lines),
             speed(time["redoing"], waiting, sure((time["working"], waiting)), time["ordered"]),
             tests(its["checks_used"], sure(one["found"] for one in rows if one["group"] != "automated"))]
    whole = overall(parts, serious > 0)
    found = [one for one in rows if one["found"] is not None]
    for one in (*parts, whole):
        one["score"] = rounded(one["score"])
    roles = [name for name in ROLES if name in its["used"]] + sorted(name for name in its["used"] if name not in ROLES)
    unseen = [one["check"] for one in rows if one["ran"] != 0 and one["tokens"] is None and (one["group"] == "automated" or its["checks_used"] is None)]
    return {
        "rules": RULES, "overall": whole, "parts": parts,
        "got": {"issues": len(its["issues"]), "merged": number, "by_priority": {
            name: sum(it["priority"] == name for it in merged.values()) if its["priorities_known"] else None for name in ("P0", "P1", "P2")}, "lines_changed": lines},
        "paid": {"seconds": its["seconds"], "tokens": tokens, "by_role": [{"role": ROLES.get(name, name), "tokens": its["used"][name]} for name in roles]},
        "each_issue": {"seconds": round(its["seconds"] / number) if number else None, "tokens": round(tokens / number) if number and tokens else None},
        "tests": {"found": total(one["found"] for one in rows), "fixed": total(one["became"]["fixed"] for one in found),
                  "filed": total(one["became"]["filed"] for one in found), "seconds": total(one["seconds"] for one in rows),
                  "tokens": its["checks_used"], "tokens_not_known": unseen}}


def rounded(score):
    if score is None:
        return None
    return 10 if round(score, 1) == 10 else round(float(score), 1)


# In words

def counted(number, what):
    return f"{number} {what}{'s' * (number != 1)}"


def million(tokens):
    """Tokens, as short as they can be said: 42M, 1.2M, 40k."""
    if tokens is None:
        return "?"
    if tokens < 50_000:
        return f"{tokens / 1000:.0f}k"
    return (f"{tokens / 1e6:.1f}" if tokens < 9.95e6 else f"{tokens / 1e6:.0f}").removesuffix(".0") + "M"


def summary(by):
    """The run in one sentence."""
    (merged, issues), (tokens, normal) = by["delivered"]["numbers"].values(), by["value"]["numbers"].values()
    serious = by["quality"]["numbers"]["serious_bugs"]
    price = "at a price that is not known" if not tokens or normal is None else f"for {million(tokens)} tokens" if not normal else next(
        (said for most, said in PRICES if tokens / normal <= most), "at a very high price")
    bugs = f"{counted(serious, 'serious bug')} found after a merge" if serious else by["quality"]["why_none"] if by["quality"]["why_none"] in (UNTESTED, UNSURE, UNCOUNTED) else "no serious bug known"
    return ("Everything" if merged == issues else f"{merged} of {counted(issues, 'issue')}" if merged else "Nothing") + f" got merged, {price}, {bugs}."
