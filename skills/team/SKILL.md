---
name: team
description: Show the reference teams and the teams this project has, copy a reference team into the project, update or remove one, say whether the team is at work and how it is doing, stop it, or pass a message to it. Use when the owner asks "what teams are there", "give this project the software factory", "is our team up to date", "is the team working", "how is the team doing", "stop the team", "tell the lead that...".
argument-hint: '[add <reference> | update <name> | remove <name> | status | stop | tell "<text>"]'
---

# Teams

    d9r team                    # the reference teams, and this project's teams
    d9r team add <reference>    # copy a reference team into this project, in team/<name>/
    d9r team update <name>      # bring this project's copy up to its reference
    d9r team remove <name>      # take a team out of this project
    d9r team status             # is the team at work, and how each agent is doing
    d9r team stop               # stop it
    d9r team tell "<text>"      # a message to the team's lead, from the operator

The first and `status` answer a question. Run any other only when the owner asks for it.

- An update is refused when the copy was changed here and the reference changed too: that is the
  `d9r:team-design` skill.
- A removal of a team that exists nowhere else is refused without `--yes`: add it only on the owner's
  word for that.
- Nobody asks for the team to start: it is put to work by the owner's go on an issue, and stops by
  itself when nothing is queued any more.

What a model adds: say the result in two or three plain lines. After a copy, read the new team's
`README.md` and say what it needs from this project's `d9r.md`, and what it leaves open. Commit
nothing: a new or changed folder is the owner's to commit.
