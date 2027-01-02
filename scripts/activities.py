"""What an agent was doing while it worked: one activity for each tool it used and each line it gave to a shell.

It is worked out from the tool and the command, by the rules on this page and by no model, so it can be wrong. A line that
does several things counts as the one that most likely took its time, the first in RANK. What no rule knows is "other", and
"thinking" is the time in which no tool was running. A command, a path or a secret never leaves this page: of a step only
its activity goes on, and the agent's own short description when that holds none of them.
"""
import re

import shell

THINKING, CODE, TESTS, TESTING, APP, READING, TALKING, OTHER = ALL = (
    "thinking", "writing code", "writing tests", "running tests", "trying the app", "reading", "GitHub and messages", "other")
SLOW = "slow"      # "other" too, and what a line that has it most likely waited for
RANK = (TESTING, APP, CODE, TESTS, SLOW, TALKING, OTHER, READING)
HOW = "worked out from the tools and the commands that the agents used, by rules that can be wrong"

# The programs, by what they are for. One that is not here and has no rule below says nothing about its line.
FOR = {what: set(names.split()) for what, names in {
    TESTING: "pytest vitest jest mocha ctest tox rspec phpunit",
    APP: "playwright chromium chrome google-chrome firefox msedge electron adb simctl",
    TALKING: "gh d9r d9r.py",
    READING: "cat type get-content gc head tail less more bat nl sed awk grep egrep rg select-string sls findstr ls dir tree get-childitem gci "
             "find fd wc measure-object jq stat file diff compare-object get-item test-path which where get-command curl wget "
             "invoke-webrequest iwr invoke-restmethod irm",
    SLOW: "sleep start-sleep wait wait-process npm yarn pnpm make cmake ninja msbuild gradle mvn cargo go dotnet swift xcodebuild tsc eslint "
          "prettier ruff black mypy pyright pip uv poetry docker podman tar zip unzip compress-archive expand-archive winget brew apt choco "
          "claude copilot codex",
    OTHER: "cp copy copy-item mv move move-item rm del remove-item mkdir new-item stop-process kill taskkill",
}.items()}
OF_GIT = {what: set(names.split()) for what, names in {
    TALKING: "push fetch pull clone ls-remote",
    READING: "diff log show status blame grep branch rev-parse rev-list ls-files ls-tree cat-file describe remote merge-base shortlog reflog",
    CODE: "apply am"}.items()}
RUNS_IT = "python node deno ruby perl php bash sh zsh powershell pwsh".split()      # what runs a file, or what it is given
HAS_TESTS = "npm yarn pnpm bun deno go cargo dotnet make mvn gradle swift flutter".split()      # <program> test
STARTS = re.compile(r"(?:start|dev|serve|preview|app|demo|shots|storybook)\b", re.I)
BEFORE = {"npx", "bunx", "uvx", "pnpx", "exec", "dlx", "xvfb-run"}      # the command is what comes after
WRITERS = "set-content add-content out-file tee tee-object writealltext writealllines writeallbytes".split()
WRITES = re.compile(r"write_text|write_bytes|writeFile|Bun\.write|WriteAll(?:Text|Lines|Bytes)|\bopen\([^)\n]*,\s*(?:mode=)?['\"][wa]")
HERE = re.compile(r"localhost|127\.0\.0\.1|\[::1\]|0\.0\.0\.0")
IN_A_PAGE = re.compile(HERE.pattern + r"|playwright|puppeteer|chromium|connectOverCDP|page\.goto")
NAMED = re.compile(r"""['"]([^\s"'*]*[\w-]\.[A-Za-z]\w{0,5})['"]""")
TEST_FILE = re.compile(r"(?:^|/)(?:tests?|__tests__|specs?|e2e)/|(?:^|[/_.-])(?:tests?|spec)[_.-]|[a-z]Tests?\.\w+$")
A_LOG = re.compile(r"\.(?:log|txt|out|err|jsonl|csv)$", re.I)
IMAGE = re.compile(r"\.(?:png|jpe?g|webp|gif)$", re.I)
SKILL = re.compile(r"(?:^|[\\/])([\w.:-]{1,60})[\\/]SKILL\.md$", re.I)
SHELL_ID = re.compile(r"(?:shellId|with ID):? ([\w-]+(?:\.[\w-]+)*)")

# The tools that are no shell, by the first word of their title: Claude Code has names, Copilot CLI says what it does
EDITS = "write edit multiedit notebookedit creating editing apply_patch".split()
READS = "read viewing reading searching grep glob ls webfetch websearch toolsearch tool_search_tool web_search skill".split()
OF_THE_TEAM = re.compile(r"(?:mcp__)?(?:swarm|factory|clock|github)(?:[-_.]|$)|.*send_message$", re.I)
A_BROWSER = re.compile(r"browser|playwright|puppeteer|chrome|devtools|computer|screenshot|view_image", re.I)

# What a description is left out for: a path or an address, a command or a piece of one, and what may be a secret
PRIVATE = re.compile(r"""[\\/`"$<>|=;@{}\[\]~]|&&|(?<!\w)'|(?<!\S)--?\w|\w\.[A-Za-z_]|:\d|\d+\.\d+\.\d+\.\d+
    | pass(?:word|wd|phrase|code) | secret | credential | api.?key | bearer | \b(?:sk|pk|gh[a-z]|github_pat|xox[a-z]|AKIA)[-_]
    | \b(?=\w*\d)(?=\w*[A-Za-z])\w{6,} | \w{25,}
    | \b(?:git|gh|npm|npx|pnpm|yarn|bun|pip|uv|cargo|docker|kubectl|python3?|node|d9r|pytest|curl)\s+[a-z]""", re.I | re.X)
LONGEST = 120


# What a command is

def wanted(command):
    """What a command of the page runs, to find it among what a line runs: [(words, whether the last one is only how a word begins)].
    What the page leaves open, as in `bun test <the files>`, is anything."""
    command, *is_open = command.split("<", 1)
    its = [(words, False) for words in shell.runs(command) if words[0] != ">"]      # where the page sends the output is not the test
    if is_open and its:
        its[-1] = its[-1][0] + [""] * command.endswith(" "), True
    return its


def same(words, want, is_open):
    """Whether these words are that command: whole, its file under any folder."""
    words, want = ([re.sub(r"^\./", "", word.replace("\\", "/")) for word in of] for of in (words, want))
    if len(words) < len(want) or len(words) > len(want) and not is_open or shell.name(words[0]) != shell.name(want[0]):
        return False
    last = len(want) - 1
    return all(f"/{word}".find(f"/{its}") >= 0 if is_open and at == last else word == its or re.search(r"[/.]", its) and word.endswith(f"/{its}")
               for at, (word, its) in enumerate(zip(words, want)) if at)


def checked(words, output):
    """The level of the project's tests that `d9r check [level]` ran: the smoke test when none is named. None for any other
    command. A file or a level in a variable that its line does not set is told by what stands around it, or by the output."""
    while words and (shell.name(words[0]) == "python" or words[0][:1] == "-"):
        words = words[1:]
    if words[1:2] != ["check"] or not re.fullmatch(r"d9r(?:\.py)?|\$.+", words[0] if words[0][:1] == "$" else shell.name(words[0])):
        return None
    ran = [level for level in ("full", "integration", "smoke", "unit") if re.search(rf"{level} test(?:s)? (?:passed in|FAILED after) ", output, re.I)]
    named = next((word for word in words[2:] if word in ("unit", "smoke", "integration", "full") or word[:1] == "$"), "smoke")
    if named[0] == "$":
        named = next(iter(ran), None)
    if {"--help", "-h", "--dry-run"} & set(words) or "Refused:" in output and named not in ran:
        return None      # of several commands in one line, it may be another that was refused
    return named


class Page:
    """What a project's d9r.md says of its commands: those that test it, and those under "Run it" and "Try a change"."""

    def __init__(self, text, tests, root):
        self.root = place(str(root)).rstrip("/").lower() + "/"
        self.away = False      # whether the line that is read has gone to a folder outside the project
        self.tests = [each for command in tests for each in wanted(command)]
        self.runs = []
        for title, under in re.findall(r"(?ms)^## ([^\n]+)\n(.*?)(?=^## |\Z)", text or ""):
            if title.strip().lower() not in ("run it", "try a change"):
                continue
            fenced = [line for block in re.findall(r"(?ms)^```\w*\n(.*?)^```", under) for line in block.splitlines()]
            for command in fenced + re.findall(r"`([^`\n]+)`", re.sub(r"(?ms)^```.*?^```", "", under)):
                for words, _ in wanted(command):
                    if len(words) > 1 and re.match(r"[\w.]", words[0]) and self.of(words) in (None, OTHER, SLOW, APP):
                        self.runs.append(words)

    def file(self, path):
        """What writing this file is. None for one outside the project, such as a note, a draft or the text of a comment."""
        path = place(path)
        if re.match(r"[$~%]|/dev/|nul$", path, re.I):
            return None
        if re.match(r"[A-Za-z]:|/", path):
            if not path.lower().startswith(self.root):
                return None
            path = path[len(self.root):]
        elif self.away:
            return None
        return TESTS if TEST_FILE.search(path) else CODE

    def files(self, paths):
        return best(self.file(path) for path in paths)

    def script(self, text):
        """What a program does that is given in the line itself."""
        if WRITES.search(text):
            named = NAMED.findall(text)
            return self.files(named) if named else CODE
        return APP if IN_A_PAGE.search(text) else None

    def line(self, call):
        """What a line for a shell is: the one of its commands that most likely took its time."""
        self.away, found = False, []
        for words in call["ran"]:
            to = place(next((word for word in words[1:] if word[:1] != "-"), ""))
            if shell.name(words[0]) in ("cd", "set-location", "pushd") and re.match(r"[A-Za-z]:|[/$~]", to):
                self.away = not f"{to.lower()}/".startswith(self.root)
            found.append(self.of(words, call["shell"], call["output"]))
        self.away, what = False, best(found)
        return OTHER if what in (None, SLOW) else what

    def of(self, words, line="", output=""):
        """What one command of a line is, or None when it says nothing."""
        program, rest = shell.name(words[0]), words[1:]
        first = next((word for word in rest if word[:1] != "-"), "")
        if program == ">":
            return None if A_LOG.search(first) else self.file(first)
        if program in BEFORE or (program in ("uv", "poetry") and first == "run") or (program in ("pnpm", "npm", "yarn") and first in BEFORE):
            rest = rest if program in BEFORE else rest[rest.index(first) + 1:]
            inner = rest[next((at for at, word in enumerate(rest) if word[:1] != "-"), len(rest)):]
            return self.of(inner, line, output) if inner else SLOW
        if checked(words, output) or any(same(words, *each) for each in self.tests):
            return TESTING
        if any(same(words, each, True) for each in self.runs):
            return APP
        if program in HAS_TESTS and re.match(r"(?:run )?(?:test|smoke|e2e)", " ".join(word for word in rest if word[:1] != "-")) \
                or program == "playwright" and first == "test" or program == "node" and "--test" in rest \
                or program == "python" and rest[:1] == ["-m"] and rest[1:2] in (["unittest"], ["pytest"]):
            return TESTING
        if program in RUNS_IT or program == "bun":
            return self.started(program, rest, first, line)
        if program == "git":
            rest = re.sub(r"(?:^| )-[Cc] \S+", "", " ".join(rest)).split()
            named = next((word for word in rest if word[:1] != "-"), "")
            return next((what for what, names in OF_GIT.items() if named in names), OTHER)
        if program in ("npm", "yarn", "pnpm"):
            return APP if STARTS.match(re.sub(r"^run ", "", " ".join(rest))) else SLOW
        if program in WRITERS:
            return self.files(word for word in rest if re.search(r"\.\w+$", word))
        if program == "sed" and any(re.match(r"-\w*i|--in-place", word) for word in rest):
            return self.files(rest[-1:])
        if any(HERE.search(word) for word in rest) and program in FOR[READING]:
            return APP
        found = next((what for what, names in FOR.items() if program in names), None)
        if not found and re.search(r"[\\/]", words[0]) and re.fullmatch(r"[\w.:\\/$ -]+\w", words[0]):      # a program of the project's, or the agent's own
            return TESTING if TEST_FILE.search(place(words[0])) else APP
        return found

    def started(self, program, rest, first, line):
        """A file that python, node or a shell runs, or a program that stands in the line."""
        if program == "bun" and (first in ("run", "") or "." not in first):
            named = next((word for word in rest if word[:1] != "-" and word != "run"), "")
            if "." not in named:
                return APP if STARTS.match(named) else SLOW if first else None
            first = named
        if rest[:1] == ["-m"]:
            return FOR_MODULE.get(rest[1].split(".")[0], APP) if rest[1:] else None
        if {"--check", "-n", "--version", "-V", "-v"} & set(rest[:1]):
            return OTHER
        if program == "perl" and any(re.match(r"-\w*i", word) for word in rest):
            return self.files(rest[-1:])
        if not first or set(rest[:rest.index(first) + 1]) & {"-", "-c", "-e", "-p", "--eval", "-Command"} or not re.search(r"[./\\]", first):
            return self.script(line)
        return TESTING if TEST_FILE.search(place(first)) else APP


FOR_MODULE = {name: SLOW for name in "pip venv build mypy ruff black isort py_compile compileall json ensurepip".split()}


def place(path):
    """A path as all the shells of this machine would write it."""
    return re.sub(r"^/(?:mnt/)?([A-Za-z])/", r"\1:/", path.replace("\\", "/"))


def best(found):
    found = set(found)
    return next((what for what in RANK if what in found), None)


# What a step is

def word(call):
    return (re.split(r"[\s(]", call["title"].strip()) or [""])[0].lower()


def paths(given):
    """The files that an edit or a read names."""
    if isinstance(given, str):
        return re.findall(r"(?m)^\*\*\* (?:Update|Add|Delete) File: (.+?)\s*$", given)
    return [str(given[key]) for key in ("file_path", "path", "notebook_path") if isinstance(given, dict) and given.get(key)]


def of_call(call, page, shells):
    """The activity of one use of a tool. shells: what runs in the shells that this agent left open, by their names."""
    given, tool = call["input"] if isinstance(call["input"], dict) else {}, word(call)
    if call["shell"]:
        found = page.line(call)
        left = given.get("shellId") or next(iter(SHELL_ID.findall(call["output"])), None)
        if left:
            shells[str(left)] = found
        return found
    which = given.get("shellId") or given.get("bash_id") or given.get("task_id")
    if which:      # waiting for what runs there
        return shells.get(str(which), OTHER)
    if OF_THE_TEAM.match(tool):
        return READING if tool.endswith("handbook") else TALKING
    if A_BROWSER.search(tool):
        return APP
    if call["kind"] in ("edit", "delete", "move", "file_change") or tool in EDITS:
        named = paths(call["input"])
        return (page.files(named) if named else CODE) or OTHER
    if call["kind"] in ("read", "search", "fetch", "web_search") or tool in READS:
        return APP if any(IMAGE.search(path) for path in paths(call["input"])) else READING      # what the app showed
    return OTHER


def skills_of(call):
    """The skills that this step read: the one it asked for, or whose page it opened."""
    given, tool = call["input"] if isinstance(call["input"], dict) else {}, word(call)
    if call["shell"]:
        opened = [each for words in call["ran"] if shell.name(words[0]) in ("cat", "type", "get-content", "gc", "head", "tail", "less", "more", "bat", "sed")
                  for each in words[1:]]
    elif tool.split(":")[0] == "skill":
        return [name for name in [str(given.get("skill") or "")] if re.fullmatch(r"[\w.:-]{1,60}", name)]
    else:
        opened = paths(given) if tool in ("read", "viewing") else []
    return [found.group(1) for path in opened if (found := SKILL.search(path))]


def description(call):
    """The agent's own words for a step, when they hold no command, no path and nothing that may be a secret."""
    given = call["input"] if isinstance(call["input"], dict) else {}
    text = given.get("description") if call["shell"] or word(call) in ("agent", "task") else None
    text = " ".join(text.split()) if isinstance(text, str) else ""
    if not text or len(text) > LONGEST or PRIVATE.search(text):
        return None
    typed = (f"{shell.name(words[0])} {next((each for each in words[1:] if each[:1] != '-'), '')}".strip() for words in call["ran"] if words[1:])
    return None if any(" " in each and each.lower() in text.lower() for each in typed) else text


def steps_of(calls, page):
    """{agent: each use of a tool, in order, with when it began and until when the agent had to do with it}."""
    found, shells = {}, {}
    for call in calls:
        agent = call["agent"]
        found.setdefault(agent, []).append({
            "at": call["at"], "until": call["left"] or call["back"] or call["at"], "left": bool(call["left"]), "seconds": 0,
            "activity": of_call(call, page, shells.setdefault(agent, {})), "description": description(call), "skills": skills_of(call)})
    return found


# How long each took

def laid(span, steps):
    """The time of a span by what was done in it: [(from, to, activity)], and to each step its own part of that time. Steps that
    were asked for at once are often done one after the other, so each second goes to the first that is not done yet."""
    mine = [step for step in steps if step["at"] < span["to"] and step["until"] > span["from"]]
    cuts = sorted({span["from"], span["to"]} | {at for step in mine for at in (step["at"], step["until"]) if span["from"] < at < span["to"]})
    found, open_, next_ = [], [], 0
    for start, end in zip(cuts, cuts[1:]):
        while next_ < len(mine) and mine[next_]["at"] <= start:
            open_.append(mine[next_])
            next_ += 1
        open_ = [step for step in open_ if step["until"] > start]
        step = min(open_, key=lambda step: step["left"], default=None)      # one without a result hides no other
        if step:
            step["seconds"] += end - start
        found.append((start, end, step["activity"] if step else THINKING))
    return found


def between(pieces, begin, end):
    return [(max(start, begin), min(stop, end), what) for start, stop, what in pieces if stop > begin and start < end]


def seconds(pieces):
    """How long each activity took, in whole seconds that add up to the whole."""
    took = {}
    for start, end, what in pieces:
        took[what] = took.get(what, 0) + end - start
    found = {what: int(its) for what, its in took.items()}
    short = round(sum(took.values())) - sum(found.values())
    for what in sorted(took, key=lambda what: found[what] - took[what])[:short]:
        found[what] += 1
    return {what: found[what] for what in ALL if found.get(what)}
