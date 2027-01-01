---
name: team
description: Show the reference teams and the teams this project has, copy a reference team into the project, update or remove one, say whether the team is at work and how it is doing, say where the time of a run went, check a team's file, stop it, or pass a message to it. Use when the owner asks "what teams are there", "give this project the software factory", "is our team up to date", "is the team working", "how is the team doing", "where did the time go", "why did the last run take so long", "is our team's file all right", "stop the team", "tell the lead that...".
argument-hint: '[add <reference> | update <name> | remove <name> | status | timings [<run>] | check [<name or file>] | stop | tell "<text>"]'
---

# Teams

    d9r team                    # the reference teams, and this project's teams
    d9r team add <reference>    # copy a reference team into this project, in team/<name>/
    d9r team update <name>      # bring this project's copy up to its reference, and keep what was changed here
    d9r team remove <name>      # take a team out of this project
    d9r team status             # is the team at work, and how each agent is doing
    d9r team timings            # where the time of the newest run went; an earlier one by its name
    d9r team check <name>       # would the swarm engine take its team.yaml, or any other team's file
    d9r team stop               # stop it
    d9r team tell "<text>"      # a message to the team's lead, from the operator

The first, `status`, `timings` and `check` answer a question. Run any other only when the owner asks for it.

- An update that names places where the copy and the reference both changed is finished with the `d9r:setup` skill ("bring this
  project up to date").
- A removal of a team that exists nowhere else is refused without `--yes`: add it only on the owner's
  word for that.
- Nobody asks for the team to start: it is put to work by the owner's go on an issue, and stops by
  itself when nothing is queued any more.

What a model adds: say the result in two or three plain lines. The lines of `timings` are short
already: pass them on with their numbers, and never fill in what they say is not known. After a copy, read the new team's
`README.md` and say what it needs from this project's `d9r.md`, and what it leaves open. Commit
nothing: a new or changed folder is the owner's to commit.
