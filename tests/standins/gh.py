"""Stands in for gh, the GitHub CLI, in a made-up project: `tests/try_project.py` puts it on the PATH. It never calls GitHub.

One call goes on to the real gh: `gh auth token`, with which Copilot CLI signs itself in. Nothing of it is kept or logged.

The issues are in `issues.json`, in the folder that D9R_TRY names, those of a made-up run in `made_up_run.py`, and every call that writes is added to `gh.log` there.
It knows the calls that `scripts/board.py` makes and the few that an agent makes beside them. Any other is refused, and says so.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from test_json import GitHub, node    # noqa: E402 - the made-up GitHub of the unit tests, for what is read with GraphQL

REPO = "acme/shop"


def options(args):
    """The words of a call, and its options: every one a list, since --add-label may be given twice."""
    words, found, rest = [], {}, list(args)
    while rest:
        word = rest.pop(0)
        if not word.startswith("-"):
            words.append(word)
            continue
        name, equals, value = word.partition("=")
        name = {"-R": "--repo", "-l": "--label", "-b": "--body", "-F": "--body-file", "-t": "--title", "-L": "--limit",
                "-s": "--state", "-q": "--jq", "-c": "--comments"}.get(name, name)
        if name != "--comments":
            value = value if equals else rest.pop(0) if rest else ""
        found.setdefault(name, []).append(value)
    return words, found


def text(given):
    if "--body-file" in given:
        return pathlib.Path(given["--body-file"][0]).read_text(encoding="utf-8")
    return given.get("--body", [""])[0]


def plain(it):
    """An issue as `gh issue view --json` gives it."""
    return {**{key: it[key] for key in ("number", "title", "url", "state", "updatedAt")}, "body": it.get("body", ""),
            "labels": it["labels"]["nodes"], "comments": it["comments"]["nodes"]}


def main(args):
    place = pathlib.Path(os.environ["D9R_TRY"])
    if args[:2] == ["auth", "token"]:
        others = [part for part in os.environ["PATH"].split(os.pathsep) if part and pathlib.Path(part) != place / "bin"]
        real = shutil.which("gh", path=os.pathsep.join(others))
        sys.exit(subprocess.run([real, *args]).returncode if real else "gh is not on this machine")
    kept = place / "issues.json"
    nodes = json.loads(kept.read_text(encoding="utf-8"))
    (area, verb), given = (args + ["", ""])[:2], options(args[2:])
    words, given = given
    if (area, verb) == ("api", "graphql"):
        if "timelineItems(" in args[-1]:      # only the timings of a run ask for a history
            import made_up_run
            began = place / "run-began"
            return made_up_run.github(float(began.read_text(encoding="utf-8")))(*args) if began.exists() else sys.exit("there is no made-up run")
        return GitHub(nodes, repo=REPO)(*args)
    if (area, verb) == ("repo", "view"):
        return REPO + "\n" if "--jq" in given else json.dumps({"nameWithOwner": REPO})
    if "--jq" in given:
        sys.exit("the stand-in for gh has no --jq: read the JSON")
    if (area, verb) == ("label", "list"):
        return json.dumps([{"name": name} for name in sorted({label["name"] for it in nodes for label in it["labels"]["nodes"]})])
    if (area, verb) == ("issue", "list"):
        state = given.get("--state", ["open"])[0].upper()
        found = [plain(it) for it in nodes if state in ("ALL", it["state"])
                 and set(given.get("--label", [])) <= {label["name"] for label in it["labels"]["nodes"]}]
        return show(found, given)
    if area == "issue" and verb == "view" and words:
        return show([plain(one(nodes, words[0]))], given, alone=True)

    with open(place / "gh.log", "a", encoding="utf-8") as log:
        log.write(" ".join(args) + "\n")
    if (area, verb) == ("label", "create"):
        return ""
    if (area, verb) == ("issue", "create"):
        number = max(it["number"] for it in nodes) + 1
        it = node(number, given["--title"][0], given.get("--label", []), repo=REPO)
        nodes.insert(0, {**it, "body": text(given)})
        said = it["url"] + "\n"
    elif area == "issue" and verb in ("edit", "comment", "close") and words:
        it, said = one(nodes, words[0]), ""
        if verb == "comment":
            it["comments"]["nodes"].append({"body": text(given), "createdAt": it["updatedAt"]})
        elif verb == "close":
            it.update(state="CLOSED", stateReason="NOT_PLANNED" if "not planned" in given.get("--reason", []) else "COMPLETED")
        else:
            names = [label["name"] for label in it["labels"]["nodes"] if label["name"] not in given.get("--remove-label", [])]
            it["labels"]["nodes"] = [{"name": name} for name in dict.fromkeys(names + given.get("--add-label", []))]
            it["title"] = given.get("--title", [it["title"]])[0]
            it["body"] = text(given) if {"--body", "--body-file"} & set(given) else it.get("body", "")
    else:
        sys.exit(f"the stand-in for gh does not know: gh {' '.join(args)}")
    kept.write_text(json.dumps(nodes, indent=1), encoding="utf-8")
    return said


def one(nodes, number):
    found = next((it for it in nodes if str(it["number"]) == number.lstrip("#")), None)
    return found or sys.exit(f"GraphQL: Could not resolve to an issue or pull request with the number of {number}.")


def show(found, given, alone=False):
    if "--json" in given:
        fields = given["--json"][0].split(",")
        found = [{key: it[key] for key in fields if key in it} for it in found]
        return json.dumps(found[0] if alone else found)
    return "\n\n".join(f"#{it['number']} {it['title']} ({it['state']})\nlabels: "
                       f"{', '.join(label['name'] for label in it['labels'])}\n\n{it['body']}" for it in found) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(main(sys.argv[1:]), end="")
