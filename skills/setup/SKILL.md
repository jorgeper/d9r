---
name: setup
description: Set a project up for the Deliverator, or finish a setup that is half done - check the swarm engine, give the project its page (d9r.md) from a project type, give it a team, and make the labels. Use when the owner says "set this project up", "set up d9r here", "get this repo ready", and when an agent found that the project has no page or no team.
---

# Setting a project up

Go through these in order. Each begins with a look, and is left out when the look shows it is done:
a setup that was half done is finished, and nothing is done twice. Ask one thing at a time, each with
your own suggestion. Commit nothing: what was made is the owner's to commit, and say so at the end.

**1. The machine.** `d9r engine`. Not installed: say that nothing can be built until it is, and what
installs it (`d9r engine install --from <a clone of the engine, or its git address>`). Go on all the
same: the rest needs no engine.

**2. The project's type.** `d9r project`.

- It has a page: say which type it came from, and go to step 3.
- It has none: show the project types, and ask which this project is. Suggest one from what the repo
  holds. Then `d9r project add <type>`.
- It is of no type on the list: `d9r project add plain`, the empty page. Say that when this project's
  page is written and has worked for a while, it can be made a project type for the next one of its
  kind ("make this project a type", the `d9r:project` skill): a type is better taken from a project
  that works than written before the first one.

**3. The page.** `d9r project` again lists the parts still to be written. Fill each in with the owner:
read the repo first (its package file, its scripts, its README), write what it shows, and ask only
what it does not show. A part the project has no use for is taken out. "Run it", "Check it" and "Try a
change" are what a team needs; "Release" and "Install" can wait until the first version.

**4. The team.** `d9r team`.

- It has one: go on.
- It has none: `d9r team add software-factory`, the team every project can use, and say so in one
  line. Ask whether another one is wanted only when the list has others. Read the new team's
  `README.md`, and say what it needs that this machine or this project lacks.
- When the project then has several teams, write under "Team" in `d9r.md` which one builds.

**5. The labels.** `d9r setup` makes the labels of the protocol in the project's repo on GitHub. It
changes none that exist.

**6. Say where things stand**, in a few lines: the type, the team, which parts of the page are still
open and what each blocks, what is not committed. Then what the owner can do now: file an issue, and
say go.
