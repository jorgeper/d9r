# How this project works

The Deliverator, `d9r`: a plugin for Claude Code and Copilot CLI, made of pages (`agents/`, `skills/`, `protocol.md`) and
of a command in Python (`bin/`, `scripts/`). **Read `AGENTS.md` before you change anything:** it holds the rules of the
design, and what must be true before a change is done.

Do not mix up two folders: `teams/` holds the reference teams, which are this project's product. `team/` holds the team
that builds this project, which is a copy.

## Run it
`python scripts/d9r.py <command>` runs the command of this folder. A fresh copy needs Python 3.12 or newer and nothing
else. The `d9r` on the PATH is the installed one, not this one.

It works on the repo you are in, and that is a real one. To try a command that writes, put `--dry-run` before it:
`python scripts/d9r.py --dry-run go 13`.

## Check it

What each level is, and when it is run: the Deliverator's `protocol.md`, "The levels of test". `d9r check <level>` runs
one, and with `--write` it writes the time here.

| Level | Command | It takes |
|---|---|---|
| **Unit tests**: the test files near the change | `python tests/run.py <the test files>` | 6 seconds, measured 2027-01-01 |
| **Smoke test**: everything, and does it still load | `python tests/run.py`, then `python tests/smoke.py` | 21 seconds, measured 2027-01-01 |
| **Full test**: the same | `python tests/run.py`, then `python tests/smoke.py` | 19 seconds, measured 2027-01-01 |

While building, name the test file of each script that changed, and of what uses it: `d9r check unit tests/test_check.py` for
`scripts/check.py`. `tests/run.py` finds every `tests/test*.py` by itself and runs several at a time, so a test never counts on
another one, on a folder or a name that another could use, or on how long something takes.

Every change brings its own unit tests, and a fix brings a test that fails without it. No test calls GitHub, asks a model,
or reads or changes what is installed on this machine. What a page tells an agent cannot be tested this way: it is tried,
as below, and the pull request says what was tried and what the agent did. Nobody weakens or removes a test to make a
change pass.

## Try a change
| To try a change | Here |
|---|---|
| **Start a test copy** | none yet: nothing makes a made-up project to try a change in. A changed page or skill is tried as below |
| **Clean up after it** | none yet. A session started as below leaves nothing installed |
| **Kept apart from** | What is installed: `--plugin-dir` loads the folder with the change for that one session. **Not kept apart:** GitHub, since `gh` is signed in as the owner, so a command that writes gets `--dry-run` or a stand-in for `gh`; and the folder of the swarm engine's runs |
| **Stand-ins** | none yet that can be shared: the tests in `tests/` each bring their own, for `gh` and for the engine |
| **Page driver** | not needed: this project has no page in a browser |

In one session, without installing anything, in a repo where nothing can go wrong:

```sh
claude --plugin-dir <the folder with the change> --agent d9r:orchestrator
copilot --plugin-dir <the folder with the change> --agent d9r:orchestrator
```

An agent adds `-p "<what the owner would say>"` and a cheap model (`--model haiku`, or `--model claude-haiku-5.5` in
Copilot). A page that changed is tried in both programs.

## Do not change
- `d9r.md`, `team/` and `.d9r/`: the owner's, unless an issue asks for it. A change to a reference in `teams/` is not made
  in `team/` too: the owner brings that up to date.
- `teams/*/mcp.py` and `mcp.LICENSE`: the swarm engine's own files, copied as they are.
- The rules in `AGENTS.md`, unless an issue asks for it.

## Limits
- Never install, update or remove the plugin or the engine on this machine, and never run `tools/install.py` but with
  `--dry-run`: every project here uses what is installed, and so do you.
- Never start, stop or message a team other than your own.
- This repo is public, and so is what is written on its issues: `AGENTS.md`, "This repo is public".
- Trying a page asks a model, and costs the owner tokens or credits: a few short sessions for a change.

## Team
`software-factory`, in `team/software-factory/`.

## Release
The version is in `.claude-plugin/plugin.json`, and nowhere else. There is no release command of its own.

## Install
`tools/install.py` puts a version in use in Claude Code and in Copilot CLI, on this machine, from this clone. The owner's
word only. It takes what is committed here, pushed or not, and it needs no network.

- install a version, or what is on main: `python tools/install.py 0.5.0`, `python tools/install.py main`
- show what would change, and change nothing: the same with `--dry-run`
- say what is installed now: `python tools/install.py`
- go back to what was installed before: `python tools/install.py back`

The installed copy is used by a session from its next start: say so.
