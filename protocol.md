# The protocol: what can be done, how, and how it is recorded

The Deliverator works through **primitives**: the operations the owner wants done. Each has a target
(one issue, the whole project, or this machine), somebody whose word it needs, one way it is done, and a way it is
recorded. This page defines them. Every agent reads it, and so does every agent it starts.

The record is GitHub, never an agent's memory: a new session, after a crash or after weeks, reads the
issues and knows what the last one knew.

## How a primitive is done

| Way | What it is | What the owner does |
|---|---|---|
| **A command** | A step that needs no judgement: the owner's word is all of it | Types `d9r <command>`. No model is involved |
| **A skill** | A procedure: how one thing is done, also when it takes judgement or is a conversation | Types `/d9r:<skill>` in any session, or says it there, or says it to the orchestrator |
| **An agent** | A role: a session with instructions and limits of its own, which uses skills | Keeps it open, or goes to it, and talks to it |

**Choosing between them:**

1. **Does it need judgement?** No: a command, and a skill of the same name that runs it, so that it
   can be typed or said.
2. Yes: **a skill.** Whatever is one procedure is a skill, so that the owner can run it wherever
   they are and any agent can run it for them. A skill is never also an agent.
3. **An agent only for a role**: something the owner keeps open or goes to, which is more than one
   procedure. There are two. The **orchestrator** is the one the owner talks to all day: it uses
   every skill on the owner's word, and looks after the team. The **thinker** is where the owner goes
   to think something through: it may change nothing.

**Where a skill runs** is decided by one question: does it need anything from the owner once it has
started?

- **It does: it runs in the session the owner is in**, on that session's model. An interview is one:
  grading, designing a team, setting a project up. So is filing an issue, which is written from what
  the owner was just looking at.
- **It does not: it runs by itself in a helper**, on a cheaper model, and its result comes back.
  Releasing and installing are so. Such a skill cannot ask: what it would ask, it takes as an
  argument, or it says in its result and stops. Copilot CLI has no helper: there it runs in the session, and
  what it says goes to the owner directly.

**What follows:**

- The orchestrator has the same skills as the owner. Whatever the owner can type, they can ask the
  orchestrator for, and it uses that skill and adds nothing of its own.
- Nobody does by other means what a command or a skill does.
- What the agents of a team do among themselves is no primitive: it is their handbook's.

## The order

    file -> go -> [grade] -> build -> ready -> [accept] -> merge        on an issue
                                                       release -> install    on the project

The steps in brackets are **gates**: they wait for the owner, and only some issues have them ("The
gates", below). `build`, `ready` and `merge` are the team's own steps.

## Primitives on an issue

| Primitive | What it means | Whose word it needs | How it is done | How it is recorded |
|---|---|---|---|---|
| **file** | Something is wrong or missing, and must not be lost. It goes to the backlog: nobody's work | anyone's: the owner's, or an agent's that found something | skill `d9r:file`, which writes the issue's text and its "Done when" (below) | a new issue with a priority, `P0`, `P1` or `P2` |
| **go** | The owner wants this issue worked on now | the owner's only | command `d9r go` | the label `queued` |
| **grade** | The owner agrees to the checks that say the issue is resolved: its "Done when" | the owner's only | skill `d9r:grade`, an interview when the owner wants one | a part "Done when" in the issue's text, and the label `grades-approved` |
| **build** | The issue is built, checked, and brought to a pull request | the owner's go, and nothing more | the project's team, as its handbook says | the labels `in-progress`, then `ready` with a comment: what changed, and how to see it in one minute |
| **answer** | The owner's reply to something an agent asked | the owner's only | command `d9r answer` | a comment on the issue, and `needs-owner` comes off |
| **hold** | The owner wants to say yes to this one issue before it is merged, whatever its priority | the owner's only | command `d9r hold` | the label `ask-before-merge`. `d9r hold <number> --off` takes it off again |
| **in a row** | The owner wants some issues built one after the other, and not at the same time. One of them is begun when no other one of the row is in work, in the order the owner named. A project has one row at a time | the owner's only | command `d9r go`, with `--in-a-row`, and `--at-once` to take issues out of the row again | the label `in-a-row` on each, and a comment with the order, but not on one that waits on the owner: its last comment stays what is asked. When all of them wait, it is on the first, and what is asked there is written again after it. The timings tell from it which waits the owner ordered |
| **priority** | How much the issue matters is changed: `P0`, `P1` or `P2`. A `P0` has both gates from then on | the owner's only | command `d9r priority <number> <P0, P1 or P2>` | the priority label |
| **accept** | The owner tried the change and says yes to it | the owner's only | command `d9r accept` | the label `accepted` |
| **merge** | The change goes into `main`, and the issue is done | nobody's, when no gate holds it back | the project's team: its own merge gate | the issue is closed, and nothing of it is left behind: its branch is gone, here and on GitHub, and no folder is kept for it. The change brought its line under `## Unreleased` in `CHANGELOG.md` |
| **back** | The issue goes one step back: a change the owner tried is sent back to be fixed, the building of one is stopped, or a go is taken back | the owner's only | command `d9r back` | the labels of the step before, and the owner's words as a comment. A sent-back issue loses its `accepted` |
| **close** | The issue is taken off the path without being built: it is part of another issue now, a duplicate, or not wanted | the owner's only | command `d9r close` | a comment that says why, every label of the path off, and the issue closed as not planned |

An issue that nobody said **go** on is nobody's work, however useful it looks.

## Primitives on the project

| Primitive | What it means | Whose word it needs | How it is done | How it is recorded |
|---|---|---|---|---|
| **waiting** | See what waits on the owner, in this repo or in all of them | nobody's | command `d9r waiting` | nothing: it only reads |
| **board** | See where the work stands | nobody's | command `d9r board` | nothing: it only reads |
| **release** | What is on `main` becomes a version | the owner's, each time | skill `d9r:release`, in a helper | a commit `Release vX.Y.Z`, the tag `vX.Y.Z`, and a GitHub release with that version's part of `CHANGELOG.md` |
| **install** | A version is put where it is used. What that means is the project's own business | the owner's, each time | skill `d9r:install`, in a helper, by running the project's install command | by that command: it knows what is installed, and what was there before |
| **set up** | A project is made ready for the Deliverator: its page, its team, its labels. It finishes a setup that is half done | the owner's | skill `d9r:setup`: it is done in the session the owner is in, with a few questions | what its steps record: `d9r.md`, the team's folder, the labels |
| **bring up to date** | A project that is behind the Deliverator is brought up to it, its page and then its team. What was changed in the project is kept | the owner's: an install never does it | skill `d9r:setup`, which asks only where the project's own changes and the new version meet | the page and the team's folder, with `.d9r/type.json` and `reference.json`. Nothing is committed |
| **project** | See the project types, and what this project's page, `d9r.md`, still lacks | nobody's | command `d9r project` | nothing: it only reads |
| **set a project up** | The page and the files of a project type are copied into the project | the owner's | command `d9r project add` | `d9r.md` and the type's files in the repo, and `.d9r/type.json`: which type, and of which version |
| **update a project** | The project's files are brought up to their type, and what was changed in the project is kept. Where both changed the same place the project's words stay, until it is settled and recorded with `--carried-over`, which is refused when the update did not name that place against the version installed now. A file that was taken out here and changed in the type is such a place | the owner's | command `d9r project update` | the same files |
| **check** | One level of the project's tests is run and timed, the smoke test unless another is named, and a smoke test over its limit is said ("The levels of test", below) | nobody's | command `d9r check` | a small record of the check, in the repo's git folder on this machine, for the merge gate and the timings of a run; with `--write` the time on the project's page; and with `--as <agent>` a smoke test over its limit as an issue that waits on the owner |
| **integration tests** | The project gets its first integration tests, or those it has are brought up to date with what changed, and all are run. In a run with a tester they are the tester's ("The rules about tests", below) | the owner's, and again for each commit, push and merge | skill `d9r:integration-tests`, in the session the owner is in | the tests, and their row in `d9r.md`, on a branch of their own |
| **team** | See the reference teams, and the teams this project has | nobody's | command `d9r team` | nothing: it only reads |
| **add a team** | A reference team is copied into the project, as it is | the owner's | command `d9r team add` | the folder `team/<name>/` in the repo, with `reference.json`: which reference it came from, and of which version |
| **update a team** | A copy is brought up to its reference, in the same way | the owner's | command `d9r team update` | the same folder, and its `reference.json` |
| **remove a team** | A team is taken out of the project | the owner's | command `d9r team remove` | the folder is gone from the repo |
| **design a team** | A new team is made for the project, or what a copied one leaves open is filled in | the owner's | skill `d9r:team-design` | the folder `team/<name>/` in the repo |
| **make a reference** | A project's team becomes a reference team, with everything of the project taken out | the owner's | skill `d9r:team-design` | the folder `teams/<name>/` in the Deliverator's own repo |
| **team status** | See whether the project's team is at work, and how each agent is doing | nobody's | command `d9r team status` | nothing: it only reads |
| **timings** | See where the time of a run went, the newest one or one that is named | nobody's | command `d9r team timings` | `timings.json` in the run's folder, among the engine's records. However a run ends, it is kept by itself |
| **retrospective** | One page on a run that is over, or on several: its score, worked out by fixed rules; what it gave and cost; what each kind of check gave and cost; what held it back; and what to change, about the run, the smoke test or both. Four recommendations at most, and the owner's yes or no to each | the owner's. After a run of the team it is offered to them ("The retrospective after a run", below). The owner's again for each recommendation. A yes to one is no yes to file it before the owner has seen its text | skill `d9r:retro`, in a helper, with the command `d9r retro` | `retro-<n>.json` in the folder of the last run it is about, beside its timings: all of the page, the numbers behind it, and what the owner said to each recommendation. One the owner wants becomes an issue, by **file** |
| **check a team** | See whether the swarm engine would take a team's file, held against the limits the team is started with | nobody's | command `d9r team check` | nothing: it only reads |
| **stop the team** | The team is stopped before its queue is empty | the owner's | command `d9r team stop` | the swarm engine's record of the run |
| **tell the team** | The owner's word is passed to the team's lead, also that this run gets a tester | the owner's | command `d9r team tell` | the swarm engine's record of the run, and a tester in the team's log too |
| **start the team** | The project's team is put to work on what is queued. It spends tokens, up to the limits in its `team.yaml` | the owner's, each time: a go on an issue is not it | agent: the orchestrator, which asks first and says the limit, with `d9r team start`. It refuses in a project that is behind, unless the owner said to start the team anyway, for that one run | the engine's record of the run |
| **look after the team** | The team is watched while it works, and brought back once when the program that runs it dies | nobody's: it follows from the start | agent: the orchestrator, with `d9r team watch` and `revive` | what it did, said to the owner |
| **think** | Think something through with the owner, before it is anybody's work | the owner's | agent: the thinker | what was decided, as a comment on the issue it was about, and the issues it files |

A yes for one of these is not a yes for the next: "release it" installs nothing.

**For another program.** `d9r board`, `d9r waiting`, `d9r team status`, `d9r team timings`, `d9r retro show`, and `d9r gates` of the board, answer
with `--json` as one JSON document: where each issue stands, and what it waits on the owner for, are fields
of their own, so that no program keeps a copy of this page's labels. The fields are in `README.md`, "For
another program".

## Primitives on this machine

| Primitive | What it means | Whose word it needs | How it is done | How it is recorded |
|---|---|---|---|---|
| **engine** | See which version of the swarm engine is installed, and from where | nobody's | command `d9r engine` | nothing: it only reads |
| **install the engine** | The engine is installed, or installed again, from its source: a clone of it on this machine, or a git address. Every project here uses it from then on | the owner's, each time | command `d9r engine install` | by `uv`, which holds the installed copy, and in `.d9r/engine.json` in the home folder: the source, its commit, and when |

The engine is another project's program, and is not part of this plugin. An install takes a copy: a
change made in the clone afterwards is in use only after the next install.

**Work on the engine goes to the owner's fork, never to the original.** The owner uses a fork of the
engine. The repo it was forked from is another person's, and nothing of ours is written there: no issue,
no comment, no pull request, no push. An agent that finds something wrong with the engine, or changes
it, does so in the fork, and names that repo in every call: in a clone of a fork, `gh` writes to the
original unless it is told otherwise (`--repo <owner>/<fork>`). `README.md`, "neural-swarms", names the fork.

## Projects and their types

The Deliverator knows nothing of any project. What differs from one project to the next is in the
project's own repo: its page, `d9r.md`, and the scripts the page names, such as its install command.
Every agent reads there how the project is run, checked, tried, released and installed.

A **project type** (a web game, a command-line tool) is a reference kept in this plugin, in
`project-types/<type>/`: the page as far as it is true for every project of that type, and the files such
a project needs. It names no project. What is true for one project only is written into that
project's copy.

A new type is taken from a project that works: its page is gone through with the owner, and what is
true for every project of that type becomes the type (the `d9r:project` skill).

**A project that is not set up** has no page or no team. Filing an issue, and asking what waits, work
there all the same. An agent that needs what is missing, to build, release or install, does not guess
it: it says what is missing and that `/d9r:setup` makes it.

**A project that is behind** has a page that is behind its type or this protocol, or a team that is behind its reference, as
`d9r project` and `d9r team` say it. What the project changed itself does not make it behind. Everything works there as
before, also a team that is at work already; only a team is not started.

## The levels of test

What each level is, and when it is run, is the same in every project. The command of each is on the project's page,
under "Check it".

| Level | What it is | Who runs it, and when |
|---|---|---|
| **Unit tests** | The tests nearest to the change | Whoever builds, while building |
| **Smoke test** | The quick check that the change has broken nothing. Where the app can be started in the time, it checks that too. **It has a limit: 30 seconds**, unless the page names another | Whoever builds: while building, before a review is asked for, and after every fix |
| **Integration tests** | The whole project, started and used as it really is. Whoever writes the first one gives their command a row on the page: no row means that there are none yet, and nothing asks for one | Rule 9, below |
| **Full test** | All tests but the integration tests. It catches what the smoke test missed | Whoever builds: **once for a change, right before the merge**, on the branch as it will be merged. Again only when it failed, when the change was altered after it, or when `main` moved on |

**What the smoke test is** follows from how long the full test takes:

1. **The full test fits in the limit: it is the smoke test.** Nothing is picked, so nothing is missed by picking.
2. **It does not: it is made faster first.** The test files are run in parallel, where the language has that, and the
   few tests that take most of the time are looked at.
3. **Only when it is still over the limit are tests picked**, and the page says how: by name, where a changed file runs
   the test file that belongs to it, or by following the code, where a tool finds the tests that use what changed. The
   developer always adds the tests of anything else the change could affect.

**`d9r check` measures it.** It runs the page's command of a level and says how long it took. The times on a page are
written by it, with `--write`, and are never a guess. A page that needs another limit has a line of its own under
"Check it": `Smoke limit: 45 seconds`. A smoke test over its limit is the owner's to hear of: an agent that runs it while
the owner is not there adds `--as <its name>`, and the command puts it on the list of what waits on the owner, once.

### The rules about tests

1. Developers write unit tests with the code, and decide which, how many and when to run them.
2. Tests use a part the way its callers do, and mock only what is outside the project.
3. A bug fix brings a test that fails without the fix.
4. Tests wait for a thing, never for a length of time, and never use real accounts or the owner's data.
5. No test is weakened or removed to get to green. A test of something that was changed on purpose is updated.
6. After three tries at the same failing test, the developer stops and tells the lead.
7. Nothing is merged until the full test passes. The full test is all tests but the integration tests.
8. Developers try nothing by hand. A tester does, only in a run the owner asked one for: once, at the end, for 15 minutes at most,
   or the time the owner names.
9. Any project can have integration tests, and nobody decides that per project. Only the tester writes, updates and runs them, or
   the skill `d9r:integration-tests` when the owner asks for it. Developers and reviewers never do.

## The retrospective after a run

When a run of the team is over, the owner is offered a retrospective of it, in one line that says what it may take at most. It is
made only on their yes. The line that says the run has ended, from `d9r team watch` or `d9r team stop`, also says whether
there is one to offer, and who looks after the team passes that on. When nobody was there as it ended, the next `d9r team status`
says it, once.

There is no offer for a run too short to learn from, and none in a project whose page has this line of its own:
`Retrospective after a run: no`. The owner can still ask for one.

**Its score is worked out by a command, by fixed rules, and never by a model.** What the owner ordered never counts against the
team: a wait for an issue before it in a row is no lost time. `README.md`, "The score of a run", has the rules.

It files nothing: each recommendation waits for the owner's yes to that very one.

## The test copy

To try the project by hand, and for its integration tests, a copy of it is needed that runs apart from the real one. How it is
made is the project's, and is kept in its repo, so that it is made once and not by every agent again. Its page says where, in a
table under "Try a change":

| To try a change | Here |
|---|---|
| **Start a test copy** | one command: it makes the copy with sample data, starts it, and prints where it is seen. Two copies can run at once |
| **Clean up after it** | one command: it stops what the first one started and deletes the copy's data, also after a crash |
| **Kept apart from** | the owner's real data, and the owner's logins: how each is kept away. **What cannot be kept apart is named here**, so that nobody takes it for safe |
| **Stand-ins** | the folder with what plays an outside program or service |
| **Page driver** | the script that opens the page and uses it |

Every row is there. What the project has not got yet is "none yet", and what it has no use for is "not needed", with the
reason. A home folder of its own does not keep a copy from the logins: a program that it starts can still find those of
whoever is signed in to the computer.

## Teams and their handbooks

All work on issues is done by a project's team: agents that the swarm engine runs, and that talk to
each other. A project's teams are in its repo, a folder each, `team/<name>/`. A **reference team** is
a working team kept in this plugin, in `teams/<name>/`, that names no project and can be copied into
any. A team's folder holds `team.yaml`, `HANDBOOK.md`, its world when it has one, and a `README.md`.

A team writes the labels of this page through the board and in no other way. The labels it needs for
its own work, who has what and how a review went, are its handbook's, and must not be any of this
page's.

This page is between the owner and a team. How the work gets from **go** to **merge** inside it, who
builds, who reviews, how often, who asks whom, is not here: that is the team's **handbook**,
`HANDBOOK.md` in its folder. Whatever a handbook says, this page holds over it.

## The board

Everything that is written on an issue is written by one program, `scripts/board.py` in this plugin,
which is what `d9r` runs. Besides the owner's commands above it has the steps that agents record their
own work with. They are not primitives: the owner never asks for them.

| Step | Who | What it records |
|---|---|---|
| `d9r file` | the `d9r:file` skill | the new issue, once the skill has written its text |
| `d9r start` | the team's agent that takes a queued issue | `in-progress` on, `queued` off. Refused when nobody said go, when the issue has no "Done when", or when a gate still waits |
| `d9r ready` | the team's agent that built it | `ready`, and the comment that says what changed. The fix of a merged issue that waits for **accept** opens it again, and it waits for a new one |
| `d9r ask` | an agent that cannot go on without the owner | a comment that starts `Question:`, with the options and what it will do without an answer, and `needs-owner` |
| `d9r note` | an agent that adds something to an issue, as the thinker does after a conversation | a comment signed with its name. Nothing waits, and no label changes |
| `d9r grades` | the `d9r:grade` skill, and whoever drafts a missing one at the go | the part "Done when", and with `--approved` the label `grades-approved` |
| `d9r merged` | the team's merge gate | the issue is closed. Refused while a gate holds it back |
| `d9r requeue` | the team's merge gate, when the change was taken out of `main` again | the issue is open and `queued` again, with a comment that says what was found, and `accepted` is off, also while its fix still waits. Refused for one that was not merged |
| `d9r where` | anyone | nothing: it prints the folder this page and the reference teams are in |
| `d9r gates` | anyone | nothing: it says which gates an issue has, and with `--json` which steps it goes through |

**Where an issue stands is changed only through the board.** No label by hand, and no closing by
hand. The names of the labels are in that program and on this page, and nowhere else. When it refuses
a step, say what it said: never do its work by other means.

**Everything else about an issue is done directly**, on the owner's word, with `gh`: its title and
text, making it a child of another issue, opening a closed one again. The protocol has nothing to add
to those, so they have no command. One exception: the "Done when" of an issue whose grades the owner
approved is changed with the `d9r:grade` skill only, since it is what the owner said yes to.

## The gates

A gate is a primitive of the owner's that an issue waits for. Which issues wait depends on the
priority:

| Priority | Waits for **grade** before it is built | Waits for **accept** before it is merged |
|---|---|---|
| `P0` | yes | yes |
| `P1` | no | no: the owner is told when it is merged |
| `P2` | no | no |

**hold** adds the second gate to any one issue. A fix of a merged issue waits for what its change waited for; taking a change
out of `main` again waits for nobody.

## Done when

The last part of an issue's text, `## Done when`, says what is true when it is done. **The team cannot start an issue without it.**

- **Each line is one sentence**: what is true, and who proves it, which is a unit test or the owner. It has no steps, no list of
  situations, and nothing on how to check it:
  `- [ ] The list is there in a second with 500 notes. *Proved by: a unit test*`
- **At most five lines** for a `P0` or a `P1`, and one or two for a `P2`.
- **Whoever files the issue writes it**, shows it to the owner and asks whether to correct it. It waits for no answer: when the owner
  says nothing, it stands. An agent of a team can show it to nobody, and leaves it out.
- **Where it is missing at the go**, whoever hears the go writes it and shows it in the same way, those of one go together on one
  screen. It asks a question only when it cannot tell what is wanted, and the other issues do not wait for the answer.
- **Silence is never an approval.** A `P0` waits for the owner's real yes to the text they were shown.

**What an issue waits for** is asked with it, and is one line in the text: `Waits for #12`.

## What waits on the owner

**Everything that waits on the owner is an open issue labelled `needs-owner`.** There is no other
list, and **waiting** shows it. The first line of the issue's last comment says which primitive is
asked for:

- `Question:` an **answer**.
- `Grades:` a **grade**.
- `Accept:` an **accept**.

An agent that asks takes other work meanwhile: a question never stops the rest. Something that belongs
to no issue (a run broke, the tokens are nearly used up) gets a small issue of its own, with that
label.

## Rules for everyone

- **Who spoke.** All agents write as the owner's account. So every comment an agent writes starts with
  its name in bold: `**orchestrator:**`, `**dev-1:**`, and an answer it passes on with
  `**owner, through orchestrator:**`. The board does that. A comment without such a name is the owner's
  own, and it wins over the issue's text and over this page.
- **The project's page.** A repo that is worked on has a page `d9r.md` at its top: how to run it, how
  to check it, what nobody may change, how it is released and installed. `d9r project` gives a project its page, from a project type, and says what it lacks. An agent that builds, tests, releases or installs reads it first.
- **Work on an issue is done in a worktree.** Whoever changes files for an issue, an agent of a team or a
  session that the owner asked directly, does it in a git worktree of its own, on a branch of its own,
  without being told to. The copy the owner works in is never changed for it. Where worktrees go is on the
  project's page or in the team's handbook.
- **Nothing leaves without being read.** A push, a comment, an issue: all of it is published. Read it
  first. No key, token, password, email address, real person's name, path under a home folder, or
  name of a machine or of a private repo.
