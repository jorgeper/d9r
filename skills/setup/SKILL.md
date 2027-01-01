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

- Its type has changed: `d9r project update`. It brings up to date what was not changed here, and names the files it left.
  Bring the two versions of each of those together, as below. Then `d9r project update --carried-over`, which records it.
- It is behind the protocol: do what the line says. Where a time was not measured, run the `d9r check <level> --write` of that
  line yourself: no time is ever written by hand. Tell the owner of a smoke test over its limit.

**2. The team.** `d9r team`. For each team that is BEHIND: `d9r team update <name>`. When that is refused because the team was
changed here too, bring the two versions of each of its files together, as below, and check the result with
`neural-swarm validate team/<name>/team.yaml`. Then `d9r team update <name> --carried-over`, which records it. A team that is at
work keeps what it started with.

**3. Look again.** `d9r project` and `d9r team` no longer say BEHIND. Tell the owner in a few lines what is new, what of the
project's own was kept, and that nothing is committed: that is theirs to do.

**Two versions of a file are brought together from three.** The project's own; the new one, in `project-types/<type>/` or
`teams/<reference>/` of the folder that `d9r where` prints; and the one both came from, which is the same file as it was in the
version that `.d9r/type.json` or the team's `reference.json` names as `d9r`:

    gh api "repos/jorgeper/d9r/contents/project-types/<type>/<file>?ref=v<version>" -H "Accept: application/vnd.github.raw"
    gh api "repos/jorgeper/d9r/contents/teams/<reference>/<file>?ref=v<version>" -H "Accept: application/vnd.github.raw"

Put the last two in a temporary folder, with the line endings of the project's file, and run
`git merge-file -p <the project's> <the one both came from> <the new one>`: it writes no file, and marks where the two meet.

- Changed on one side only: take it, and do not ask. A file the project added stays. One that is new in the reference is added;
  one that is gone from it goes, unless it was changed here. What the project wrote in the place of a `TODO:` line stays, also
  when that line has changed in the type: it is no question for the owner.
- **Changed on both sides, in the same place: ask the owner**, one place at a time: what the project says, what the new version
  says, and your suggestion. Until they answer, the project's own words stay, and nothing is recorded with `--carried-over`.
- The one both came from cannot be had: compare the other two, and ask about each difference where you cannot tell whose it is.

Nothing that was changed in the project is ever lost without the owner's word for that very thing. Read each file once more
against what it was before (`git diff`).
