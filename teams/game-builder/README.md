# The game builder

A team of ten that builds a whole game from its script in one sitting, against a clock: nine build a part each, and one plays the game, grades it and tells the others what is weakest.

It is not a team that works through issues. It builds from a script, uses no git and no GitHub while it runs, and asks the owner nothing. Use it to make the first version of a game; after that, the software factory improves it issue by issue.

## What it needs from a project

- **`SCRIPT.md`** at the top of the repo: the game, with a checklist of what must be in it.
- **`concept/ART.md`**: the art direction. **`concept/RUBRIC.md`**: what the game is graded on.
- On the machine: the swarm engine, `claude`, Node, and Chrome, which the tests drive.

## What it leaves open

Three places in `team.yaml` are marked `TODO`, and the team is not ready before they are written. The
`d9r:team-design` skill fills them in with you.

- **The direction:** what kind of game this is and what carries it.
- **The inputs:** what else the owner gives: finished models, pictures, guides.
- **The cast:** the file has the cast any game has. A real game splits the parts that are too big for
  one agent and names the part it stands or falls with. The game this team was taken from had
  fourteen builders.

## What to look at before it runs

- **The limits.** Five hours and 1.25 billion tokens at most, and each agent has 250 million. It is
  the most expensive thing in here: change `--minutes` and `budget_tokens` to what you mean to spend.
- **It writes straight into the project's folder**, and makes no commit. Start it on a branch or in a
  copy of the repo that holds nothing you would miss.

## The files

| File | What it is |
|---|---|
| `team.yaml` | The ten agents, the message every builder gets, the grader's message, the limits |
| `HANDBOOK.md` | How the team works, for a person. The agents are told the same in `team.yaml` |
| `clock.py` | The team's world: a clock, and a reminder every ten minutes of how much time is left |
| `mcp.py` | What makes `clock.py` a world. It is the swarm engine's own file, copied as it is; `mcp.LICENSE` is its license |
