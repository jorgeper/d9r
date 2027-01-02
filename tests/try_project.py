"""A made-up project to try a change of this folder in: a repo with a page, a team and issues, and no GitHub behind it.

    python tests/try_project.py start                                make one, and print its folder
    python tests/try_project.py run <folder> [--ends-in 60]          a made-up run of its team that is over, or that will be then
    python tests/try_project.py say <folder> copilot "Go on 38"      a new session there says this to the orchestrator
    python tests/try_project.py say <folder> claude "Hi" "Yes"       the same, and what is said next in that session, once it answered
    python tests/try_project.py clean <folder>                       delete it. --all in its place: every one, also one in use

`say` loads this folder as the plugin, for that session only, and asks a small model, which costs the owner a little.
--agent <name> for another agent, --model <name> for another model. It prints the calls of d9r, the answer and the labels
of the issues as they are then. The whole session is beside it, in `said-<number>.jsonl`.

The run of `run` is a record and nothing else: no agent worked in it. Its smoke test was over the limit and let something
through, and its joint test filed an issue. With --ends-in its team is "at work" until then, so a session can see it end.

On Windows it needs the pip that comes with Python, which makes the stand-ins programs of their own.
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
START = "d9r-try-"
MODELS = {"copilot": "claude-haiku-5.5", "claude": "haiku"}
ISSUES = (
    (45, "The start page is slow on a phone", ["P2"], "Three seconds on a phone. It loads every picture at full size."),
    (43, "The order confirmation shows the wrong date", ["P1"], "It shows the day before, for an order placed in the evening."),
    (38, "The button says Serach", ["P2"], "On the search page. It must say Search."),
)


def command(folder, name):
    """The stand-in as a program called name, which both a terminal and another program find on the PATH."""
    script = HERE / "standins" / f"{name}.py"
    if os.name != "nt":
        (folder / name).write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        (folder / name).chmod(0o755)
        return
    from pip._vendor.distlib.scripts import ScriptMaker      # Windows starts only an .exe by its name: the kind pip makes
    maker = ScriptMaker(None, str(folder))
    maker.variants = {""}
    maker.script_template = f"import runpy\nrunpy.run_path({str(script)!r}, run_name='__main__')\n#%(module)s%(import_name)s%(func)s"
    maker.make(f"{name} = standin:main")


def around(folder):
    """What a session there has around it: the stand-ins first on the PATH, and nothing of the owner's GitHub or runs."""
    env = {name: value for name, value in os.environ.items()
           if not name.startswith(("COPILOT_", "CLAUDE")) or name.endswith(("_TOKEN", "_CONFIG_DIR"))}
    return {**env, "PATH": str(folder / "bin") + os.pathsep + env["PATH"], "D9R_TRY": str(folder),
            "NEURAL_SWARMS_HOME": str(folder / "swarms"), "COPILOT_HOME": str(folder / "copilot"),
            "GH_HOST": "github.invalid", "COPILOT_GH_HOST": "github.com"}      # the real gh, found in another way, reaches nothing


def start(args):
    folder = pathlib.Path(tempfile.mkdtemp(prefix=START)).resolve()
    shop = folder / "shop"
    for made in (folder / "bin", shop):
        made.mkdir()
    sys.path.insert(0, str(HERE))
    from test_json import node
    (folder / "issues.json").write_text(json.dumps([{**node(number, title, labels), "body": body}
                                                    for number, title, labels, body in ISSUES], indent=1), encoding="utf-8")
    for script in (HERE / "standins").glob("*.py"):
        command(folder / "bin", script.stem)
    for cmd in (["git", "init", "-q", "-b", "main"], [sys.executable, ROOT / "scripts" / "d9r.py", "project", "add", "plain"],
                [sys.executable, ROOT / "scripts" / "d9r.py", "team", "add", "software-factory"]):
        subprocess.run([str(part) for part in cmd], cwd=shop, env=around(folder), check=True, stdout=subprocess.DEVNULL)
    page = shop / "d9r.md"      # complete, or the orchestrator speaks of what is missing before anything else
    text = re.sub(r"(?m)^(\| \*\*(\w+) test.*?\| )TODO", lambda row: f"{row[1]}`git {'version' if row[2] == 'Full' else '--version'}`",
                  page.read_text(encoding="utf-8"))
    text = text.replace("not measured yet", "1 second, measured 2026-03-02").replace("TODO", "not needed, a made-up project")
    page.write_text(text, encoding="utf-8")
    print(folder)


def run(args):
    folder = pathlib.Path(args.folder).resolve()
    sys.path.insert(0, str(HERE))
    import made_up_run
    runs, kept = folder / "swarms" / "runs", folder / "issues.json"
    here = runs / f"software-factory-{len(list(runs.glob('*'))) + 1}a1b"
    begin = made_up_run.write(here, folder / "shop", over=args.ends_in is None)
    (folder / "run-began").write_text(str(begin), encoding="utf-8")
    issues = json.loads(kept.read_text(encoding="utf-8"))
    there = {it["number"] for it in issues}
    kept.write_text(json.dumps([it for it in made_up_run.issues() if it["number"] not in there] + issues, indent=1), encoding="utf-8")
    if args.ends_in is not None:
        engine = subprocess.Popen([sys.executable, made_up_run.__file__, str(here / "events.db"), str(args.ends_in)], cwd=folder,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (here / "harness.pid").write_text(str(engine.pid), encoding="utf-8")
    print(here.name)


def told(lines):
    """What was said in a session, and every command that ran d9r, in order. The two programs write it differently."""
    for line in lines.splitlines():
        if not line.startswith("{"):      # an error of the program's own
            yield line
            continue
        event = json.loads(line)
        if event.get("type") == "assistant.message":
            said, calls = event["data"].get("content"), [call.get("arguments") for call in event["data"].get("toolRequests") or []]
        elif event.get("type") == "assistant":
            parts = event["message"]["content"]
            said = "".join(part.get("text", "") for part in parts)
            calls = [part["input"] for part in parts if part["type"] == "tool_use"]
        else:
            continue
        yield from [said] if said else []
        yield from ("  $ " + call["command"] for call in calls if isinstance(call, dict) and "d9r" in call.get("command", ""))


def talk(args, folder, cmd, words=()):
    """All that one program printed. Each of words is given to it once it has answered the one before."""
    words, out = list(words), []
    with subprocess.Popen(cmd, cwd=folder / "shop", env=around(folder), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as program:
        late = threading.Timer(args.timeout, program.kill)
        late.start()

        def next_one():
            if words:
                program.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": words.pop(0)}}) + "\n")
                program.stdin.flush()
            else:
                program.stdin.close()

        next_one()
        for line in program.stdout:
            out.append(line)
            if line.startswith("{") and json.loads(line).get("type") == "result" and not program.stdin.closed:
                next_one()
        late.cancel()
    return "".join(out)


def say(args):
    folder = pathlib.Path(args.folder).resolve()
    cmd = [shutil.which(args.program) or sys.exit(f"{args.program} is not on this machine"), "--plugin-dir", str(ROOT),
           "--agent", f"d9r:{args.agent}", "--model", args.model or MODELS[args.program], "-p"]
    if args.program == "copilot":
        flags = ["--allow-all-tools", "--allow-all-paths", "--disable-builtin-mcps", "--output-format", "json"]
        if len(args.words) > 1:      # a session that goes on finds nothing of --plugin-dir, but does find what is in its home
            home = folder / "copilot"
            shutil.copytree(ROOT / "skills", home / "skills", dirs_exist_ok=True)
            (home / "agents").mkdir(exist_ok=True)
            shutil.copy(ROOT / "agents" / f"{args.agent}.md", home / "agents" / f"{args.agent}.agent.md")
            cmd[cmd.index("--agent") + 1] = args.agent
        said = "".join(talk(args, folder, [*cmd, words, *flags, *["--continue"] * bool(at)]) for at, words in enumerate(args.words))
    else:      # without the owner's own settings, and so without the plugin that is installed
        cmd += ["--dangerously-skip-permissions", "--setting-sources", "project", "--no-session-persistence",
                "--strict-mcp-config", "--verbose", "--output-format", "stream-json", "--input-format", "stream-json"]
        said = talk(args, folder, cmd, args.words)
    (folder / f"said-{len(list(folder.glob('said-*'))) + 1}.jsonl").write_text(said, encoding="utf-8")
    print("\n".join(told(said)))
    for it in json.loads((folder / "issues.json").read_text(encoding="utf-8")):
        print(f"#{it['number']}: {', '.join(label['name'] for label in it['labels']['nodes'])}")


def clean(args):
    for folder in pathlib.Path(tempfile.gettempdir()).glob(START + "*") if args.all else [pathlib.Path(args.folder)]:
        if not folder.name.startswith(START):
            sys.exit(f"{folder} was not made by this command")
        shutil.rmtree(folder, onexc=lambda remove, path, _: (os.chmod(path, stat.S_IWRITE), remove(path)))
        print(f"deleted: {folder}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    commands.add_parser("start").set_defaults(run=start)
    sub = commands.add_parser("run")
    sub.set_defaults(run=run)
    sub.add_argument("folder")
    sub.add_argument("--ends-in", type=float, metavar="SECONDS")
    sub = commands.add_parser("say")
    sub.set_defaults(run=say)
    sub.add_argument("folder")
    sub.add_argument("program", choices=MODELS)
    sub.add_argument("words", nargs="+")
    sub.add_argument("--agent", default="orchestrator")
    sub.add_argument("--model")
    sub.add_argument("--timeout", type=int, default=600)
    sub = commands.add_parser("clean")
    sub.set_defaults(run=clean)
    which = sub.add_mutually_exclusive_group(required=True)
    which.add_argument("folder", nargs="?")
    which.add_argument("--all", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    args.run(args)
