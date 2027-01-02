# The software factory

A team of eight that works through the issues the owner has queued: a developer builds each one with its unit tests, another model reviews it once, and it is merged into main. When you ask for a tester, one tries the whole at the end of the run, and what it finds broken is fixed once or taken out again.

| Who | How many | Runs on |
|---|---|---|
| `lead` | 1 | Claude |
| developers, `dev-1` to `dev-4` | 4 | Claude |
| reviewers, `reviewer-1`, `reviewer-2` | 2 | Codex: another model's eyes |
| the tester, `tester-1`, only in a run you ask one for | 1 | Claude |

Only `lead` starts when the team is put to work. The others sleep, at no cost, until a message wakes them, so a small
queue wakes few of them. The team stops by itself when the queue is empty, and after four hours at most.

## What it needs from a project

- **`d9r.md`**, at the top of the repo, with "Run it", "Check it", "Try a change", "Do not change" and
  "Limits" filled in. It is the only thing the team knows about the project. Where "Check it" names no command that runs all
  the tests, nothing can be merged.
- A `CHANGELOG.md` with a part `## Unreleased`.
- On the machine: the swarm engine (`d9r engine`), `gh` signed in, and the agent programs this team
  file names: `claude` and `codex`.

## What it leaves open

Nothing: it can be started as it is copied. These are worth a look, in `team.yaml`:

- **The models.** Each agent names its program and model. A project with no Codex gives the reviewers
  another model than the developers' in some other way, or loses the second pair of eyes.
- **The limits.** 240 minutes and 600 million tokens for one run of the team, at most; each agent has its own share. A developer's turn is cut off after an hour.
- **The size.** Four developers suit a queue of several issues that do not touch each other.

## What it makes in a project

When the team is put to work, its world makes what no commit holds: the team's own labels on GitHub, an
issue called "The team's log", and a folder for each developer and the tester, `.work/<name>/`, which is a
git worktree and is kept out of git.

## The files

| File | What it is |
|---|---|
| `team.yaml` | Who the agents are, what each is told, the models and the limits |
| `HANDBOOK.md` | How an issue gets from the owner's go to merged. The agents read it through the tool `handbook` |
| `factory.py` | The team's world: the clock, the board, the steps of the protocol, the gate in front of main |
| `mcp.py` | What makes `factory.py` a world. It is the swarm engine's own file, copied as it is; `mcp.LICENSE` is its license |
