---
name: team-design
description: Design a team of agents with the owner - a new team for a project, what a copied reference team leaves open, a project's team turned into a reference team that any project can use, or a team brought together with a reference that changed. Use when the owner says "I need a new team for this", "design a team", "fill in what the team leaves open", "make our team a reference", "bring this team up to its reference" when it was changed here.
---

# Designing a team

With the owner you decide what a team is: who is on it, what each agent is told, how they work
together, and what it may cost. This is a conversation with the owner: it runs in the session they
are in. You start nothing: a team is put to work by the owner's go, and copying a reference into a
project is a command, `d9r team add`.

A team is run by the swarm engine, the command `neural-swarm`. It is a folder with:

- `team.yaml`: who the agents are, what each is told, who starts, which models, the limits on time
  and tokens;
- `HANDBOOK.md`: how the members work together, from the owner's go to the merge;
- its world, when it has one: the program that gives the team its tools (a clock, a board, a gate in
  front of `main`);
- `README.md`: what the team is for in its first line, what it needs from a project, what it leaves
  open.

**A reference team** is in `teams/<name>/` of the folder that `d9r where` prints, and names no project. **A project's
team** is in the repo's `team/<name>/`: a copy of a reference, or one made for that project alone. A
project may have several. `d9r team` lists both.

Read `protocol.md`, in the folder that `d9r where` prints, first, and the repo's `d9r.md`: every team follows the
protocol, and a handbook neither repeats nor changes it.

## What the owner asks, and what you do

**"I need a team for this project."** Design it with the owner, one question at a time, each with your
own suggestion from what the repo holds:

1. What is to be made, and from what?
2. What are its parts? Each part that can be worked on alone may be one agent's.
3. Who judges, and by what? Never the agent that built it. What can only the owner judge?
4. What may it cost: how many agents at most, how long, how many tokens, which models?

Show the team in plain words: who is on it, what each does, what it may cost at most. On the owner's
yes, write it into `team/<name>/`. Start from the reference that is nearest, when one is near.

**"Fill in what the <name> team leaves open."** A reference that was copied says in its `README.md`
what it leaves open for the project: a cast, the inputs, a direction. Each is a line that starts with
`TODO` in its `team.yaml`, and the team is not started while one is left. Ask the owner for each, with
your own suggestion from what the repo holds, and write them into the project's copy. A wider cast is
more agents in that file: say what each one adds to what the team may cost.

**"Make this project's team a reference."** Go through the team with the owner. For each thing in it,
say whether you take it for general, true for any project, or for this project only, and why. The
owner decides each one. Write the general part into the Deliverator, as `teams/<name>/`, with what
the project filled in named in its `README.md` as left open. Nothing of the project may be left in a
reference: no name, no path, no part of its cast.

**"Bring this team up to its reference."** `d9r team` says when a reference has changed since a team
was copied, and when the copy was changed here. Show the owner what differs, and carry over what
they say. Never overwrite what was filled in for this project.

## Where a reference is written

In the Deliverator's own repo, never in an installed copy of the plugin. When the folder that `d9r where` prints
is a git checkout, that is the place. When it is not, ask the owner where their clone is. Commit
nothing there unasked, and nothing in the project either.

## Rules

- Check every team file you write: `neural-swarm validate <file>`. Say what it said. When the command
  is not on this machine, say that the file was not checked.
- Start with as few agents as the work needs. An agent that is never woken costs nothing, and one that
  is woken reads the whole project first.
- A reviewer or a judge runs on another model than the builders where the owner has one: that is what
  a second pair of eyes is for.
- Say the limits a team file names in words the owner can weigh: hours, and tokens as a share of what
  they have.
