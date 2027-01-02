---
name: setup
description: Set a project up for the Deliverator as it is installed now - its page (d9r.md) from a project type, its team, its labels - whether nothing is there yet, a setup is half done, or the project is behind a newer version. Use when the owner says "set this project up", "set up d9r here", "get this repo ready", "bring this project up to date", "bring our page up to date", "bring our team up to date", and when an agent found that the project has no page or no team.
---

# Setting a project up

**"Bring this project up to date"** is the last part of this page, and only that: go there.

Go through these in order. Each begins with a look, and is left out when the look shows it is done:
a setup that was half done is finished, and nothing is done twice. Ask one thing at a time, each with
your own suggestion. Commit nothing: what was made is the owner's to commit, and say so at the end.

**1. The machine.** `d9r engine`. Not installed: say that nothing can be built until it is, and what
installs it (`d9r engine install --from <a clone of the engine, or its git address>`). Go on all the
same: the rest needs no engine.

**2. The project's type.** `d9r project`.

- It has a page: say which type it came from. When `d9r project` says that it is behind, say with what, and
  ask whether to bring the project up to date, as the last part of this page says. Then step 3.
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
a change did not break the project, at four levels. What they are, and the limits of two, is in `protocol.md`, "The
levels of test", in the folder that `d9r where` prints: read it, and say it in your own words. A project that has none of them yet
gets the smallest version of each now (propose what, from what the repo holds, and make it on the
owner's yes), since a team cannot work safely without them.

**Ask for the smoke command, and measure it.** Suggest the whole suite. Write the command into the page, then run `d9r check
smoke --write`, which runs it and writes the time down; then the same with `integration` and `full`, and with `unit` and a test file. No time is
ever written by hand. **A smoke test over its limit is never passed over:** tell the owner how long it took and what the limit
is, and go through what `protocol.md` says, in its order: try the suite in parallel and measure again, name the slowest
tests, and only then pick tests. The owner may also keep it as it is, or give this project another limit: do that only when
they said so, after hearing the time.

**Ask for the test copy**, for "Try a change". Say first what it is for: the integration tests start it, and the tester uses it by hand: a copy that runs apart from the
real one. Without one in the repo each of them makes its own, again in every run. `protocol.md`, "The test copy", has
the rows. Look in the repo for what is there already, then ask for each that it does not show: the command that starts a copy, the one
that cleans up after it, where the stand-ins for outside programs and services are, and the script that drives the page. Ask by
name how the copy is kept from the owner's real data and from their logins, and write down what it cannot be kept from. What is not there is
written "none yet", and is no reason to stop: offer to file an issue for it.

**4. The team.** `d9r team`.

- It has one: go on. When `d9r team` says that it is behind, and the owner has not said yes to that in step 2, ask as there.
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

## Bringing a project up to date

"Bring this project up to date": its page first, then its team. Those words are the owner's yes to both; when they name only
the page or only the team, do that one. What is not behind is left alone, whatever was changed in it.

**1. The page.** `d9r project`. Where it says BEHIND:

- Its type has changed: `d9r project update`. It takes what is new and keeps what was changed here, and names each place where
  both changed. Settle those, as below.
- It is behind the protocol: do what the line says. Where a time was not measured, run the `d9r check <level> --write` of that
  line yourself: no time is ever written by hand. Tell the owner of a smoke test over its limit. Rows
  that are missing are asked for as in step 3 of setting up.

**2. The team.** `d9r team`. For each team that is BEHIND: `d9r team update <name>`, and settle what it names. A team that is
at work keeps what it started with. Then check its file, also when nothing was to settle: `d9r team check <name>`. Tell the
owner what does not pass.

**3. Look again.** `d9r project` and `d9r team` no longer say BEHIND. Read `git diff` once: every line that went was the old
version's, and not the project's. Tell the owner in a few lines what is new, what of the project's own was kept, and that
nothing is committed: that is theirs to do.

**The places where both changed** are the only thing you ask the owner about, one at a time: what the project says, what the new
version says, and your suggestion. Where the new version only has a `TODO:` line, which the project has filled in, the project's
words stay, and you do not ask. A file that the project took out is such a place when the new version changed it: it stays out,
unless the owner wants it back. Write what the owner says into the file. When every place of the page, or of that team, is
settled, and not before: `d9r project update --carried-over`, or `d9r team update <name> --carried-over`, which records it.
It is refused when the update has not named these places against the version that is installed now, as after a newer one was
installed in between: run the update again, as the refusal says, and settle what it names.

When a command says that the version both came from is not on GitHub, or could not be asked for, nothing was merged in those files: compare the two
yourself, and ask about each difference where you cannot tell whose it is. Nothing that was changed in the project is ever lost
without the owner's word for that very thing.
