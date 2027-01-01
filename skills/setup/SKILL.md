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

- It has a page: say which type it came from. When `d9r project` says that it is behind, say with what, and bring it up to
  date with the `d9r:project` skill when the owner says yes. Then step 3.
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

Never ask about a part by its heading alone: the owner has not read the page. Say first, in a sentence
or two, what the part is for and who uses it, then ask. For "Check it": it is how an agent knows that
a change did not break the project, at three levels. What they are, and the limit of the smoke test, is in `protocol.md`, "The
levels of test", in the folder that `d9r where` prints: read it, and say it in your own words. A project that has none of them yet
gets the smallest version of each now (propose what, from what the repo holds, and make it on the
owner's yes), since a team cannot work safely without them.

**Ask for the smoke command, and measure it.** Suggest the whole suite. Write the command into the page, then run `d9r check
smoke --write`, which runs it and writes the time down; then the same with `full`, and with `unit` and a test file. No time is
ever written by hand. **A smoke test over its limit is never passed over:** tell the owner how long it took and what the limit
is, and go through what `protocol.md` says, in its order: try the suite in parallel and measure again, name the slowest
tests, and only then pick tests. The owner may also keep it as it is, or give this project another limit: do that only when
they said so, after hearing the time.

**Ask for the test copy**, for "Try a change". Say first what it is for: agents try every change in a copy that runs apart from the
real one, and without one in the repo each of them makes its own, again in every run. `protocol.md`, "The test copy", has
the rows. Look in the repo for what is there already, then ask for each that it does not show: the command that starts a copy, the one
that cleans up after it, where the stand-ins for outside programs and services are, and the script that drives the page. Ask by
name how the copy is kept from the owner's real data and from their logins, and write down what it cannot be kept from. What is not there is
written "none yet", and is no reason to stop: offer to file an issue for it.

**4. The team.** `d9r team`.

- It has one: go on. When `d9r team` says that it is behind, say so, and bring it up to date as it says when the owner
  says yes.
- It has none: `d9r team add software-factory`, the team every project can use, and say so in one
  line. Ask whether another one is wanted only when the list has others. Read the new team's
  `README.md`, and say what it needs that this machine or this project lacks.
- When the project then has several teams, write under "Team" in `d9r.md` which one builds.

**5. The labels.** `d9r setup` makes the labels of the protocol in the project's repo on GitHub. It
changes none that exist.

**6. Say where things stand**, in a few lines: the type, the team, which parts of the page are still
open and what each blocks, what is not committed. Then what comes next, as three numbered steps:

1. File an issue, and say go on it: both work in this session.
2. Open the orchestrator, in a terminal of its own, in this folder and with the same setup as
   this session: `claude --agent d9r:orchestrator`, or `copilot --agent d9r:orchestrator` when this session is Copilot
   CLI. It is the one session to keep open for this
   project: it puts the team to work when the owner says so, watches it, and brings its questions.
3. Tell it what to work on.

Say that line as a command to type in a terminal, not here.
