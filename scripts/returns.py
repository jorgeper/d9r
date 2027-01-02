"""What each kind of check cost in a run, and what it found: the part of a retrospective that is counted and not judged.

It reads the timings of a run, which scripts/timings.py makes, and nothing else. What it cannot tell is None, and is said to
be not known. Whether a check was worth it is for the one who makes the retrospective: see scripts/retro.py.

What counts as found: what had to be fixed before the merge, an issue that was filed as P0 or P1, and everything that a joint
test filed, since it files only faults. A lesser issue that a review or a test of one issue filed was only noticed. A smoke
test or a full test that fails again and again until it passes found one thing.
"""
import timings
from timings import added, long, role

CHECKS = ("review", "test", timings.JOINT, "smoke test", "full test")
GROUPS = {"review": "review", "test": "manual", timings.JOINT: "manual", "smoke test": "automated", "full test": "automated"}
BAD = ("P0", "P1")
WHOLE = "one tester tries the whole"      # why no issue had a tester of its own


def total(values):
    known = [value for value in values if value is not None]
    return sum(known) if known else None


def row(check, **fields):
    return {"check": check, "group": GROUPS[check], "why_not_run": None, "ran": None, "seconds": None, "tokens": None, "found": None, "at_least": False, "issues": [], "filed": [], "noticed": 0,
            "became": {"fixed": 0, "filed": 0, "nothing": 0}, "let_through": 0, "by_hand": None, "cut_off": None, **fields}


def by_an_agent(doc, check):
    """The row of a review, of a test of one issue, or of a joint test."""
    joint = check == timings.JOINT
    if joint and "joint_tests" not in doc:      # counted before there were any, and not to be counted again
        return row(check)

    def its_own(it, entry):
        """A test passed by the label alone, for an issue without a tester, is none. What a joint test says of each pull request is its own."""
        return check != "test" or it["had_tester"] is not False and not any(
            entry["who"] == one["who"] and (entry["ended_at"] or "") >= one["asked_at"] and it["number"] in one["issues"] for one in doc.get("joint_tests", []))
    rounds = [(it, entry) for it in doc["issues"] for entry in it["rounds"]
              if entry["kind"] == check and (entry["began_at"] or entry["ended_at"]) and its_own(it, entry)]
    ran = doc["joint_tests"] if joint else [entry for _, entry in rounds]
    its = row(check, ran=len(ran), found=0, seconds=total(one["working_seconds"] for one in ran))
    for it, entry in rounds:
        if entry["result"] == "failed":
            its["found"] += entry.get("faults") or 1
            its["at_least"] |= not entry.get("faults")
            its["became"]["fixed" if it["merged_at"] else "nothing"] += entry.get("faults") or 1
            its["issues"].append(it["number"])
    for one in doc.get("filed", []):
        if one["check"] != check:
            continue
        its["filed"].append({key: one[key] for key in ("number", "priority", "state")})
        if joint or one["priority"] in BAD:
            its["found"] += 1
            its["became"]["filed"] += 1
            its["issues"] += [one["issue"]] if one["issue"] else []
        else:
            its["noticed"] += 1
    who = [agent for agent in doc["agents"] if timings.CHECKS.get(role(agent["name"])) == ("review" if check == "review" else "test") and agent["turns"]]
    both = check != "review" and doc.get("joint_tests") and (rounds or joint and by_an_agent(doc, "test")["ran"])
    if ran and who and not both and all(agent["tokens"] is not None for agent in who):      # what a tester used is not known for each thing it tested
        its["tokens"] = sum(agent["tokens"] for agent in who)
    return its


def by_a_command(doc, level):
    """The row of the smoke test or of the full test."""
    runs = doc["suites"][level]["runs"]
    if runs is None:
        return row(f"{level} test")
    its = row(f"{level} test", ran=doc["suites"][level]["times"], seconds=total(run.get("test_seconds") or run["seconds"] for run in runs), found=0,
              **{key: doc["suites"][level].get(key) for key in ("by_hand", "cut_off")})
    merged = {it["number"] for it in doc["issues"] if it["merged_at"]}
    groups = {}
    for run in runs:
        groups.setdefault(run["issue"] or run["agent"], []).append(run)
    for issue, mine in groups.items():
        before = None
        for at, run in enumerate(mine):
            if run.get("passed") is False and run["code"] and any(other["passed"] and other["code"] == run["code"] for other in runs):
                its["noticed"] += 1      # the same code passed another time: the test is unsteady, and the code is not at fault
                continue
            if run.get("passed") is False and before is not False:
                its["found"] += 1
                its["became"]["fixed" if issue in merged or any(later["passed"] for later in mine[at + 1:]) else "nothing"] += 1
                its["issues"] += [run["issue"]] if run["issue"] else []
            before = run.get("passed") if run.get("passed") is not None else before
    unknown = not_known(runs)
    if runs and all(run.get("passed") is None for run in runs):
        its["found"] = None
    its["at_least"] = bool(unknown and its["found"] is not None or doc["suites"][level].get("not_seen_for"))
    return its


def not_known(runs):
    """How many runs ended in a way that is not known. One that was cut off did not end."""
    return sum(run.get("passed") is None and not run.get("cut_off") for run in runs)


def rows(doc):
    """One row for each kind of check of a run."""
    out = {check: by_an_agent(doc, check) for check in CHECKS[:3]}
    out.update({f"{level} test": by_a_command(doc, level) for level in ("smoke", "full")})
    for run in doc["suites"]["full"]["runs"] or []:
        out["smoke test"]["let_through"] += run.get("smoke_let_it_through") is True
    for one in doc.get("filed", []):      # a fault that came out after the merge is one that the checks of that issue let through
        it = next((it for it in doc["issues"] if it["number"] == one["issue"]), None) if one["check"] == timings.JOINT else None
        if not it or not it["merged_at"] or it["merged_at"] > one["at"]:
            continue
        for check in ("review", "test"):
            out[check]["let_through"] += any(entry["kind"] == check and entry["result"] == "passed" for entry in it["rounds"])
        for level in ("smoke", "full"):
            out[f"{level} test"]["let_through"] += any(run["issue"] == it["number"] and run.get("passed") for run in doc["suites"][level]["runs"] or [])
    for its in out.values():
        its["issues"] = sorted(set(its["issues"]))
        its["why_not_run"] = why_not(doc, its["check"]) if its["ran"] == 0 else None
    return list(out.values())


def why_not(doc, check):
    """Why a check did not run at all, in a few words of the owner's."""
    if GROUPS[check] == "automated":
        return "nobody ran it"
    if check == timings.JOINT:
        return "the team asked for none" if any(it["merged_at"] for it in doc["issues"]) else "nothing was merged"
    chose = {it.get("no_tester_from") for it in doc["issues"] if it["merged_at"] or it.get("ready_for_review_at")}
    if check == "test" and chose and chose <= {"owner", "suggestion"}:
        return "my order" if chose == {"owner"} else "no change was big or risky" if chose == {"suggestion"} else "my order, or no change was big or risky"
    if check == "test" and any(it["merged_at"] for it in doc["issues"]):
        return WHOLE
    return f"no change got as far as a {check}"


def together(of_runs):
    """The rows of several runs as one of each kind."""
    out = []
    for its in zip(*of_runs):
        known = [one for one in its if one["found"] is not None]
        why = list(dict.fromkeys(one["why_not_run"] for one in its if one["why_not_run"]))
        out.append(row(its[0]["check"], why_not_run="; ".join(why) if all(one["ran"] == 0 for one in its) else None, **{key: total(one[key] for one in its) for key in ("ran", "seconds", "found", "by_hand", "cut_off")},
                       tokens=None if any(one["tokens"] is None and one["ran"] for one in its) else total(one["tokens"] for one in its),
                       at_least=bool(known) and (len(known) < len(its) or any(one["at_least"] for one in its)),
                       issues=sorted({number for one in its for number in one["issues"]}), filed=[filed for one in its for filed in one["filed"]],
                       noticed=sum(one["noticed"] for one in its), became=added(one["became"] for one in its), let_through=sum(one["let_through"] for one in its)))
    return out


def times(count):
    return f"{count} time{'s' * (count != 1)}"


def found(its):
    if its["found"] is None:
        return "not known"
    return f"{'at least ' * its['at_least']}{its['found']}" if its["found"] else "nothing" + " that is known" * its["at_least"]


def line(its):
    """A row as a person reads it."""
    if not its["ran"]:
        return f"{its['check']}: " + ("did not run" if its["ran"] == 0 else "not known whether it ran")
    apart = [f"{its[key]} {what}" for key, what in (("by_hand", "typed by hand"), ("cut_off", "cut off")) if its.get(key)]
    became = [f"{count} {what}" for key, what in (("fixed", "fixed before the merge"), ("filed", "filed for later"), ("nothing", "of which nothing became")) if (count := its["became"][key])]
    return (f"{its['check']}: ran {times(its['ran'])}" + (f" ({', '.join(apart)})" if apart else "") + ", " + (long(its["seconds"]) if its["seconds"] is not None else "its time not known")
            + (f", {its['tokens'] / 1e6:.1f}M tokens" if its["tokens"] else "") + f"; found {found(its)}".replace("found not known", "what it found is not known")
            + (f" (in {', '.join(f'#{number}' for number in its['issues'])})" if its["issues"] else "") + (": " + ", ".join(became) if became else "")
            + (f"; only noticed {its['noticed']}" if its["noticed"] else "")
            + ("; it filed " + ", ".join(f"#{one['number']} {one['priority'] or 'without a priority'}" for one in its["filed"]) if its["filed"] else "")
            + (f"; let through {its['let_through']}" if its["let_through"] else ""))


# The smoke test by itself

def smoke(doc):
    """How the smoke test of a run stands against its limit, and what the full test caught after it had passed."""
    its, full = doc["suites"]["smoke"], doc["suites"]["full"]["runs"] or []
    failed = [run for run in full if run.get("passed") is False]
    return {"run": doc["run"], "limit_seconds": its.get("limit_seconds"), "middle_seconds": its.get("middle_seconds"), "over_limit": its.get("over_limit"),
            "missed": [{"issue": run["issue"], "tests": run["failed_tests"]} for run in failed if run["smoke_let_it_through"]],
            "perhaps_missed": [{"issue": run["issue"], "tests": run["failed_tests"]} for run in failed if run["smoke_let_it_through"] is None and run["smoke_passed_before"]],
            "full_not_known": not_known(full)}


def over(its):
    return its["middle_seconds"] is not None and its["middle_seconds"] > its["limit_seconds"]


def smoke_lines(doc):
    its = smoke(doc)
    if doc["suites"]["smoke"]["command"] is None:
        return ["The smoke test: the project's page names none that could be told."]
    if its["middle_seconds"] is None:
        out = [f"The smoke test against its limit of {its['limit_seconds'] or 'not known'} seconds: cannot be told, since no run of it with `d9r check smoke` that passed was seen."]
    else:
        out = [f"The smoke test against its limit of {its['limit_seconds']} seconds: {'OVER IT' if over(its) else 'within it'}. It took {its['middle_seconds']:.1f} seconds "
               f"in the middle, and was over the limit {times(its['over_limit'])}."]

    def each(missed):
        return "; ".join((f"for #{one['issue']}" if one["issue"] else "for no issue that is known") + ", failed: "
                         + (", ".join(one["tests"]) if one["tests"] else "tests that their runner did not name") for one in missed)
    if its["missed"]:
        out.append(f"The smoke test passed and the full test then failed on the same code {times(len(its['missed']))}: {each(its['missed'])}.")
    if its["perhaps_missed"]:
        out.append(f"The full test failed {times(len(its['perhaps_missed']))} after the smoke test had passed for the same issue, on code that had changed or is not known, "
                   f"so it cannot be told whether the smoke test missed it: {each(its['perhaps_missed'])}.")
    if not its["missed"] and not its["perhaps_missed"]:
        runs = doc["suites"]["full"]["runs"]
        out.append("Whether the smoke test missed something cannot be told: no result of a full test is known." if all(run.get("passed") is None for run in runs or [])
                   else "No full test that is known to have failed did so after the smoke test had passed.")
    if its["full_not_known"]:
        typed = sum(run.get("passed") is None and bool(run.get("by_hand")) for run in doc["suites"]["full"]["runs"])
        out.append(f"How {its['full_not_known']} of the full tests ended is not known" + (f": {typed} of them typed by hand, which leaves no record" if typed else "") + ".")
    return out


def smoke_line(its):
    """The same from what was kept of it, in one line."""
    took = ("its time against its limit is not known" if its["middle_seconds"] is None else
            f"{its['middle_seconds']:.1f} seconds in the middle, {'over' if over(its) else 'within'} its limit of {its['limit_seconds']}")
    tests = list(dict.fromkeys(test for one in its["missed"] for test in one["tests"] or []))
    return (f"The smoke test in {its['run']}: {took}. " + (f"It let something through {times(len(its['missed']))}" + (f": {', '.join(tests)}" if tests else "")
            if its["missed"] else "Nothing is known that it let through")
            + (f", and {times(len(its['perhaps_missed']))} that cannot be told" if its["perhaps_missed"] else "") + ".")
