# Working on the Deliverator

For an agent that changes this repo. It is not read by the Deliverator's own agents while they work:
what they obey is `protocol.md` and their own page under `agents/`.

The Deliverator is a plugin for Claude Code and Copilot CLI, `d9r`: a small staff of agents that builds apps through GitHub
issues. `README.md` says what is in it.

## The rules of its design

1. **One responsibility each.** Every agent, every skill and every command does one thing, and that
   thing can be said in one sentence. The test, before one is added and whenever one is changed:
   - Write the sentence. An agent's is the first paragraph of its page and its row in the README's
     table; a skill's is its description; a command's is its line in `d9r --help`.
   - If the sentence needs an "and" that joins two different jobs, or cannot be written, it does too
     much: split it, or move a part to where it belongs.
   - If two of them have the same sentence, one of them is not needed.
   - What is in the page and does not serve the sentence comes out.
2. **A command, a skill, or an agent.** `protocol.md`, "How a primitive is done", has the rule, and
   its tables say how each primitive is done. In short:
   - It needs no judgement: **a command**, `d9r <command>`.
   - It is one procedure, also when it takes judgement or is a conversation: **a skill**, which the
     owner can run in any session and any agent can run for them. A skill is never also an agent.
   - **An agent only for a role**: a session the owner keeps open or goes to, with instructions and
     limits of its own, which uses skills. Before adding one, ask what it is beyond one procedure.
   - **A skill that needs nothing from the owner once started runs in a helper**, on a cheaper model:
     `context: fork` and `model` in its header. It takes what it would ask as an argument. A skill
     that is a conversation never forks. (Seen in a test: `model` without `context: fork` did not
     change the model of a skill started with `-p`.)
3. **Every command has a skill.** Whatever the owner can type as `d9r <command>`, they can also say:
   a skill of the same name runs the command and says the result in plain words, so that nobody has
   to go to a command line. The skill adds only what a model is good for, and never does by other
   means what the command does. A new command of the owner's is not done until its skill and its row
   in `protocol.md` exist. The steps that agents record their own work with (`start`, `ready`, `ask`,
   `note`, `grades`, `merged`, and `gates`, `setup`, `where`), and the orchestrator's `d9r team start`,
   `watch` and `revive`, are not the owner's, and have no skill.
   - *Later, not now:* these commands are meant to become the calls of a service one day. So a
     command prints plain results, asks no question, and holds no step that needs a model.
4. **Every skill fights for its life.** A skill, and the command under it, exists only when the
   Deliverator has something of its own to say about the step: a state it changes, a gate it holds, a
   record it must leave, a refusal, or a procedure that is worth writing down once. When a plain `gh`
   or `git` call does the step and the protocol has nothing to add, there is no skill: an agent does
   it directly, on the owner's word. Before adding one, write its reason in a sentence, and answer
   three questions: what goes wrong without it, can a skill that exists take it, and is it one of a
   family that one general skill would cover. A skill whose reason is gone is removed. Fewer, more
   general skills are better than one for each thing the owner might say.
5. **Everything is said once.** An agent that hears the owner ask for a primitive that is a command or
   a skill uses that skill: it never repeats the skill's words, and never does the same by other
   means. What `protocol.md` says is not said again anywhere: the page is pointed to.
6. **A new primitive is mapped first.** Before anything is written for it: its target, whose word it
   needs, how it is done (a command, a skill, an agent), how it is recorded. Then its row in `protocol.md`, and then the
   command, the skill or the agent's page.
7. **The protocol is organised by primitives**: what the owner wants done, its target (an issue, the
   project, or this machine), whose word it needs, how it is done, how it is recorded.
8. **One way to build: the project's team.** All work on issues is done by a team that the swarm
   engine runs. There are no single agents that build or review beside it, and no second handbook.
   The protocol is between the owner and the team; a team's handbook is among its agents. Nothing of
   a handbook goes into the protocol, and no handbook repeats or changes the protocol.
9. **Where an issue stands is changed only through the board.** No label and no close by hand. The
   names of the labels are in `scripts/board.py` and in `protocol.md`, and nowhere else. Labels are
   kebab-case. What does not change where an issue stands (its text, its parent, reopening it) has no
   command, and an agent does it directly.
10. **Nothing of one project is in here.** What differs from one project to the next is in that
   project's `d9r.md`. A reference team, in `teams/`, and a project type, in `project-types/`, name no
   project, no path and no part of a project's cast. A type may be the owner's own (a type of app only
   they build): it is still general, true for every project of that type.
   A type is taken from a project that works, never written before the first one.
11. **GitHub only, for now.** No layer for other trackers before somebody needs a second one.
12. **Keep it small.** A page that grows is a sign that something belongs elsewhere, or nowhere.

## The engine is worked on in the owner's fork

neural-swarms, the swarm engine, is another person's project. Everything of ours is done in the owner's
fork, `jorgeper/neural-swarms`: its issues, its branches, its pull requests. Nothing is written to the
repo it was forked from. `protocol.md`, "Primitives on this machine", has the rule for every agent.

## It works on Windows and on a Mac

The owner works on either, one at a time, and no machine tests the other one for you. So a change is made for both, and
before it is done its diff is read once more with the other system in mind:

- **`python`**: a Mac may have only `python3`. A page or a team says `python`, and `scripts/stand_in.py` makes that work in
  all that `d9r` starts. A script starts another with `sys.executable`. What the owner types outside `d9r` is given for both.
- **Files**: `pathlib`, `Path.home()` and `tempfile`, never a `\`, a drive letter or `/tmp` written out. Text is read and
  written with `encoding="utf-8"`, which is not what Windows does by itself. Two paths are compared after `resolve()`: a
  Mac's temporary folder is a link.
- **Programs**: `taskkill` and PowerShell are on Windows only; `ps`, `killpg` and a shell script that is started by its name are
  not on Windows. What only one system has stands behind `os.name == "nt"`, with what the other one does beside it. That
  includes the import of a module that only one has, such as `fcntl` or `msvcrt`.
- **What works on the other system stays as it is.** A branch for the system you are not on is not changed, removed or
  tidied on a guess. A test is skipped on one system only when what it tests is not there, and it says so.
- **Say what was not tried.** The commit or the pull request names the system the tests ran on, and what of the change could
  differ on the other.

`tests/test_both_systems.py` finds the plainest mistakes, on either system. That it passes does not prove the rest.

## Before a change is done

- It was read for the other system too: "It works on Windows and on a Mac", above.
- The two tests that `d9r.md` names under "Check it" pass. The unit tests call no GitHub and need no team at work. A change to what
  `--json` gives has its test there, and its field in `README.md`, "For another program": a field that is
  removed or changed raises `SCHEMA` in `scripts/board.py`.
- A change to `scripts/board.py` was tried with `--dry-run`, in a repo that has issues. A new command
  of the owner's there has its skill and its row in `protocol.md`.
- An agent's page that changed was loaded once in each program: `claude --plugin-dir . --agent d9r:<name>`, and the same
  with `copilot`. `copilot --plugin-dir . skill list` shows every skill without an error.
- **`README.md` says what is true now.** A change to a primitive, a command, a skill, an agent, a
  team or a project type changes its row or its section there in the same commit: the table of
  skills, "Working on a project", and whatever section describes the thing. A README that describes
  what was is a defect.
- **A change the owner would notice has its line** under `## Unreleased` in `CHANGELOG.md`. The version in
  `.claude-plugin/plugin.json` is raised by the release, not by the change: two changes at once would both take the
  same number. That number is how a copy installed from GitHub learns there is something new.

## This repo is public

Nothing personal goes in it: no email address, no real person's name, no path under a home folder, no
name of a machine or of a private repo. Examples use made-up ones.

**Allowed by name: Space Monkey**, the owner's own family of apps. A project type for it, in
`project-types/`, may name it and say how such an app is run, released and installed, though its code
is in private repos. That is the owner's decision, and it covers the name and the procedure only: a
machine's name, an address, a path under a home folder and the name of any single app or repo stay
out, there as everywhere.
