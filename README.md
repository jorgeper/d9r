# The Deliverator

The Deliverator (`d9r`) is a bundle of skills and a protocol for running a software factory with
agents. I file issues on GitHub and say go. A team of agents builds each one, reviews it and merges it, and
comes back to me only for what is mine to decide. It is a plugin for
[Claude Code](https://claude.com/claude-code) and for
[GitHub Copilot CLI](https://github.com/features/copilot/cli), and its teams are run by a swarm engine,
[neural-swarms](https://github.com/jorgeper/neural-swarms).

It is the latest form of how I develop software with agents: these skills, these teams and this
protocol. It is written for the way I work, so take from it what suits yours.

```mermaid
flowchart TB
    owner(["You"])

    subgraph plugin["The Deliverator, a plugin for Claude Code and Copilot CLI"]
        orch["Orchestrator<br/>the agent you talk to"]
        skills["Skills<br/>file, go, grade, accept,<br/>release, install, setup ..."]
        cmd["The d9r command<br/>no model involved"]
        refs["References<br/>teams and project types"]
    end

    subgraph repo["One project, one repo"]
        page["d9r.md<br/>how this project is run,<br/>checked, released, installed"]
        teamdir["team/<br/>the project's team<br/>and its handbook"]
    end

    gh[("GitHub<br/>issues, labels, comments,<br/>pull requests")]

    subgraph engine["neural-swarms, the swarm engine"]
        team["The team at work<br/>lead, developers,<br/>reviewers, a tester<br/>when you want one"]
    end

    owner -->|talks to| orch
    owner -.->|or types a skill<br/>in any session| skills
    orch -->|uses| skills
    skills -->|run| cmd
    cmd -->|writes the protocol's<br/>states| gh
    refs -.->|copied into| repo
    orch -->|puts to work,<br/>watches| team
    teamdir -->|defines| team
    page -->|is read by| team
    team -->|builds, reviews,<br/>tests, merges| gh
    gh -->|what waits on you| orch
```

## Get started

### 1. Once for a machine

You need [Claude Code](https://claude.com/claude-code) or
[Copilot CLI](https://github.com/features/copilot/cli), Python 3, git, and
[`gh`](https://cli.github.com/) signed in to GitHub.

1. **Install `uv`**, which installs the swarm engine. On Windows, in PowerShell:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   On a Mac or Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`. Open a new terminal afterwards.

2. **Install this plugin**, in Claude Code:

   ```
   /plugin marketplace add jorgeper/d9r
   /plugin install d9r@deliverator
   ```

   It is then there in every repo. To have it in one repo only, run this in that repo's folder
   instead of the second line: `claude plugin install d9r@deliverator --scope project`.

   **In Copilot CLI**, in a terminal: `copilot plugin marketplace add jorgeper/d9r`, then
   `copilot plugin install d9r@deliverator`. "In Copilot CLI", below, says what differs there.

   **From a clone**, to work on the plugin itself, `python tools/install.py main` in the clone puts what is on its `main`
   in use in both programs, pushed or not; `python tools/install.py` says what is installed, and `back` goes back. On a Mac
   it is `python3`. Do not add the clone itself as a marketplace: both programs then run it as it stands, with whatever is half done in it. To try
   a change in one session of either, without installing: `--plugin-dir <the clone>`.

3. **Install the swarm engine**, from my fork. In any session, type:

   ```
   /d9r:engine install it from https://github.com/jorgeper/neural-swarms
   ```

   To change the engine yourself, clone the fork and name the clone's folder instead of the address.

4. **Sign in to the programs the team runs on.** The software factory uses `claude` for most of its
   agents and `codex` for its reviewers, also when you talk to the orchestrator in Copilot. Each must
   work in a terminal by itself.

### 2. Once for a repo

The repo is on GitHub and cloned on this machine.

1. Start `claude`, or `copilot`, in the repo's folder.
2. Type `/d9r:setup`. It asks one thing at a time:
   - **which type of project this is**, and copies that type's page into the repo as `d9r.md`;
   - **what the page still leaves open** for this project: it reads the repo first and asks only
     what the repo does not show;
   - **which team**: the software factory, unless you ask for another. It is copied to `team/`;
   - and it makes the protocol's labels in the repo on GitHub.
3. Commit what it made: `d9r.md`, `team/`, and whatever files the type brought.

Setup that was half done can be run again: it does only what is missing.

**After a new version of the Deliverator**, a project's page and its team can be behind it. The orchestrator says so when a
session starts, and a team is not started there until it is put right:

> Bring this project up to date.

It brings up the page, then the team, keeps what was changed in the project, and asks you only where your change and the new
version meet. It commits nothing, and an install never does it by itself. Everything else goes on working in the meantime. To
have the team started as it is, for one run, say "start it anyway": only a copy too old to merge anything is refused. Skill: `/d9r:setup`.

### 3. Every day

Keep one session open in the repo, and ask it for everything:

```
claude --agent d9r:orchestrator
copilot --agent d9r:orchestrator      # the same, in Copilot CLI
```

It greets you, tells you what waits on you and where every issue stands, and waits. It starts nothing
by itself: the team is put to work when you say so. One orchestrator per repo, in one program or the other.

### In Copilot CLI

Everything here works the same in both programs, but for this:

- **The `d9r` command** is not on the PATH of a Copilot session. The plugin tells the agent where it is when a session
  starts, so nothing has to be set up. To type it yourself in a terminal, put the plugin's `bin/` on your PATH.
- **A session that is taken up again** needs its role again: `copilot --resume --agent d9r:orchestrator`. Without it,
  Copilot goes on as itself.
- **The version under the prompt** comes with the plugin in Claude Code, and is the one that session runs. Copilot CLI
  shows the one that is installed, in its status line, after your own. `tools/install.py` sets that; after an install from
  GitHub, set it yourself: `/statusline`, or `statusLine` in its settings, with
  `python <the installed plugin>/scripts/copilot_status.py`, or `python3` on a Mac. Both show the swarm engine after it:
  `🍕 d9r 0.5.3 & 🐝 engine main`.
  Each is called as its install recorded it: by its version when it is exactly that release, `main` when it was what was on
  main at that moment, else by its commit, with a `+` when the engine's clone held changes that were not committed. What was
  installed from GitHub is called by its version.
- **`release`, `install` and `retro` run in your session**, on its model, and not in a helper on a cheaper one.
- **A team's agents can run on Copilot too**, on Windows and on a Mac. The reference teams come with `claude` and `codex`. In the
  project's `team.yaml`, give an agent `command: [copilot, --acp]` and a model by Copilot's name for it, such as
  `claude-opus-5.6`. Copilot's sandbox makes commands slow; the engine's `docs/sandbox.md` says how to turn it off.

## Working on a project

Everything below is said to the orchestrator. Each can also be typed as a skill in any
session in the repo, and the ones marked with a command need no model at all.

### File an issue

> File an issue: the search takes five seconds on a large list.

It writes an issue somebody else can work from, gives it a priority, and files it. You see its "Done when", a few lines on what is
true when it is done, and what it waits for. You can correct both; when you say nothing, they stand. Nobody works on it
yet: it is backlog. Skill: `/d9r:file`.

### Have it built

> Work on the slow search.

That is your go. The issue is queued. When it has no "Done when" yet, the orchestrator writes one and shows it to you.
If the team is not at work, the orchestrator tells you what the
team may cost at most and asks whether to put it to work: it never starts a team without your yes. If the team is at work, "this one too" only queues: the
lead sees the issue within minutes and plans it in. You start and stop nothing, and you need not set an order:
the lead does, `P0` before `P1` before `P2`, and you hear its plan in a few lines. Command: `d9r go 13`.

> Build 13, then 14, one after the other. &nbsp;?&nbsp; 14 need not wait any more.

The first holds 14 back until 13 is merged or closed, and a project has one such row at a time. It costs time, so say it only of
what must wait. How long each waited because of it is in the run's retrospective, and never counts against the team. Commands:
`d9r go 13 14 --in-a-row` and `d9r go 14 --at-once`.

Each change is built with its unit tests and reviewed once, and nothing is merged before the full test passed. When the last one of
a run is merged the run is over, and its report says that nobody tried it by hand, and what is worth trying.

> I want a tester this time. &nbsp;?&nbsp; With a tester, for 30 minutes.

Say it when the run starts, or while it goes on. Then a tester tries all that was merged together, by hand and with integration
tests. What it finds badly broken is fixed in the same run, or taken out again and back in the queue; the small things go into one
new issue that waits for your go. The rules about tests are in [`protocol.md`](protocol.md), "The levels of test".

### See where things stand

> Where are we? &nbsp;·&nbsp; What waits on me? &nbsp;·&nbsp; Is the team working? &nbsp;·&nbsp; Where did the time go?

Commands: `d9r board`, `d9r waiting` (`--everywhere` for all your repos), `d9r team status`, `d9r team timings`.
With `--json` each of them answers for another program instead: "For another program", below.

Where the time of a run went comes by itself when the team is done: how long it took and what it merged, where the
agents' time went, which issue the end waited for, and what stands out. Ask for it during a run, or for an earlier
one by its name.

### Answer the team

When an agent cannot decide something that is yours, the orchestrator brings you the question with
its options, and what the agent will do without an answer.

> Once per round.

Your answer is written on the issue and the team is told. Command: `d9r answer 13 --body "once per round"`.

The same way you say how one issue is to be built: "no review for this one", "wait for me before it
is merged" (command: `d9r hold 13`).

### An important issue: grade it, then accept it

A `P0` has two gates. Before anybody builds it:

> Grade 7.

An interview: what must be true when it is done, turned into checks somebody else can make. Your yes
is recorded, and the issue can be built. Skill: `/d9r:grade 7`.

When it is built, it is not merged. You are told how to see the change in a minute. You try it:

> Accept 7.

Then it is merged. Command: `d9r accept 7`.

### Say no, change your mind, tidy up

> No, she walks too fast. &nbsp;·&nbsp; Stop work on 13. &nbsp;·&nbsp; Not this round.

All three move an issue one step back: a change you tried is sent back to be fixed with your words on
it, the building of one is stopped, or your go is taken back. Command: `d9r back 13`.

> Close 17, it is part of 19 now. &nbsp;·&nbsp; We are not doing that one.

The issue is closed without being built, with the reason on it. Command: `d9r close 17 --into 19`.

Anything that does not change where an issue stands has no command, and the orchestrator does it
directly: a new title or text, making one issue a child of another, opening a closed one again.

### Stop the team, or tell it something

> Stop the team. &nbsp;·&nbsp; Tell the team the demo is on Friday, so nothing risky.

Commands: `d9r team stop`, `d9r team tell "<text>"`. A team with nothing queued stops by itself.

### Look back at a run

After a run of the team, also one that was stopped or that died, you are offered a retrospective in the last line of the report.
It is made only when you say yes, and takes ten minutes and 400,000 tokens at most. A run too short to learn from gets no offer.
It is one page:

1. **The scorecard**: a score from 0 to 10 for the run, and for what was delivered, its quality, its value, the speed and the
   tests. A command works them out by fixed rules, so that two runs can be compared: "The score of a run", below.
2. **What you got, and what you paid**: issues, lines, time and tokens.
3. **What the tests got you**: for the smoke test, the full test, the tester's look at the whole and the review, what each
   cost, what it found, what became of that, and whether it was worth it. When the smoke test is over its limit, or let something
   through that the full test caught, there is a recommendation for it.
4. **What held it back**: your orders, the handbook, `d9r.md`, the team and the protocol, each with yes, maybe or no.
5. **What to change**, fastest first: four recommendations at most, or none, with what each saves, what you would lose and how
   sure it is.

Its last line says how long it took to make, and whether that was within its limit of ten minutes.

Sections 1 and 2 and the numbers in 3 are counted. A helper, a model, writes the rest from those numbers and from what the run
went by: the handbook, the team's file, the project's page and the protocol. A number that is not known is shown as `?`.

> How good was that run? &nbsp;?&nbsp; Tell me more about 2.

The second gives a recommendation in full: what was inefficient, what would be different and why it is that sure. Commands:
`d9r retro show`, for an earlier run `d9r retro show <run>`, and with `--details` the recommendations in full. One that was made
before there were scores says "no score".

> Look back at the last three runs. &nbsp;·&nbsp; Is the smoke test still right? Only that.

You can ask for one at any time: of a run, of several, of the smoke test only or the run only. To get no more offers in a
project, put a line of its own on its page, `d9r.md`: `Retrospective after a run: no`.

> Yes to 1. &nbsp;·&nbsp; No to 2, the tests are worth it.

Nothing is changed or filed before you say so, for each one. Your word is kept with it: what you said no to does not come
again without something new, and the next one says whether what was changed has helped. Skill: `/d9r:retro`, or
`/d9r:retro <run>`. Command, to read the last one again: `d9r retro`.

### The score of a run

The rules are fixed and no model is asked, so the same run always gets the same score. Each part goes from 0 to 10.

**Overall** is the share of the run's issues that were merged, times the plain average of Quality, Value, Speed and Tests. A part
that cannot be told drops out, and the others share its weight.

| Part | Rule |
|---|---|
| Delivered | 10 x merged issues / issues of the run, which are all that were in it, also one that was never begun |
| Quality | 10 - 5 x (`P0` and `P1` bugs found after a merge / merged issues). `P2` bugs are shown and do not count |
| Value | 7 x normal tokens / tokens used. Normal is 2M for each merged issue, and 0.8M for each 100 changed lines |
| Speed | 10 x (1 - 2 x the share of time lost). Lost is building again after a failed review or test, and waiting, also for you. The share is of the working and waiting time of all merged issues, added up |
| Tests | 7 x 1M / tokens of review and manual tests for each bug they found. With fewer than 3 bugs it cannot be told |

- **A serious bug**, a `P0` or `P1` found after a merge, limits the overall score to 5. Found after a merge is what a tester
  filed when it tried the whole, and what was filed in the run about an issue that was merged by then.
- **A run without a tester loses nothing for it.** Quality counts the bugs that are known, whoever found them.
- **What you ordered never counts against the team.** A wait for an issue before it in a row comes out of the lost time and out of
  the time it is a share of. So does the time in which the team was down. Section 4 still says what an order cost.
- **When GitHub did not answer**, nobody knows how long the issues waited or every bug that was found after a merge, so Speed and
  Quality cannot be told. A serious bug that is known still limits the overall score.
- The tokens of the smoke test and the full test are not known, so the two are shown and do not count in Tests.
- Several runs are scored added together.

| Overall | Merged | Tokens against normal | Time lost | Tokens for a bug |
|---|---|---|---|---|
| 9 | 5 of 5 | 20% below | 7% | 0.8M |
| 6 | 5 of 5 | 60% above | 30% | 1.2M |
| 3 | 3 of 5 | 80% above | 35% | 2M |

"Normal" was fitted to five runs of one project, and the 1M for a bug to three. Quality was never tried on a run with a serious
bug. They are numbers to look at again after more runs, so each score is kept with the version of its rules, and only scores of
the same version can be compared. Version 1 gave a run that no tester tried no overall score. The rules are in [`scripts/score.py`](scripts/score.py).

### See whether the tests are still fast

> How long does the smoke test take?

It runs the smoke test, says how long it took, and warns when that is over its limit: 30 seconds, unless the project's page names
another. The team runs it the same way, and when it is over the limit you are told: an issue waits on you, once. Other levels:
"run the full test", and "run the integration tests" where there are some. What the levels are is in [`protocol.md`](protocol.md), "The levels of test". Command: `d9r check`,
`d9r check full`.

Each check leaves a small record in the git folder of the repo on this machine, `.git/d9r-checks`: the level, the agent, which code, when
it began and ended, whether it passed, and the tests that failed. Nothing of it is committed or pushed. The timings of a run are made from it.

### Have the whole tested by a script

> Write integration tests. &nbsp;?&nbsp; Update the integration tests.

Integration tests start the whole project and use it as people do. Any project can have them, and none is asked for them. The first time
you see a list of what people do with the project, and which of it would be tested, and say yes to it. Later they are brought up to
date with what changed since. Then all of them are run. It works with no team running, on a branch of its own, and nothing is
committed, pushed or merged before you say so. A tester in a run of the team does the same. Skill: `/d9r:integration-tests`.

### Cut a release, and install it

> Cut a release.

A helper works out the next number from the changelog and comes back with it. On your yes it cuts
it: the number, the tag, the GitHub release. Skill: `/d9r:release`, or `/d9r:release 0.4.0`.

> Install it.

A helper runs the project's own install command, the one `d9r.md` names. Skill: `/d9r:install`.
A yes to a release is not a yes to an install: each is asked for by name.

### Get another team

> Add the game builder team. &nbsp;·&nbsp; I need a team for writing the script.

The first copies a reference team into the repo (command: `d9r team add game-builder`). The second is
a conversation that designs one (skill: `/d9r:team-design`). With several teams, say which builds:
"work on 13 with the factory".

### Think something through

For a long conversation, open the **thinker** in another terminal: `claude --agent d9r:thinker`, or `copilot --agent d9r:thinker`. It
changes nothing in the project: it talks with you, writes what was decided on the issue, and files
issues.

## The protocol

The protocol is the set of rules between you and whoever does the work. It defines **primitives**,
the things you want done; **gates**, the points where work waits for your word; and **states**, where
an issue stands. Together they are a small state machine, and it is kept on GitHub: a state is a
label, a question is a comment, a merged issue is closed. Nothing is kept in an agent's memory, so
any session, also one started after a crash, can read where things stand.

That gives every project the same shape: one project is one repo, its work is its GitHub issues, and
every agent, in a team or not, moves an issue through the same states.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> backlog: file
    backlog --> queued: go
    queued --> in_progress: a developer starts
    in_progress --> ready: built, reviewed
    ready --> merged: merge
    merged --> [*]

    note right of queued
        Gate, P0 only:
        your yes to its
        "Done when" (grade)
    end note
    note right of ready
        Gate, P0 or a hold:
        your accept
    end note
```

**Primitives.** On an issue: file, go, grade, answer, hold, accept and merge, and the two that leave
the straight path, back and close. On a project: release,
install, set up, give it a team. Each one says whose word it needs, how it is done and how it is
recorded.

**Gates.** Only you say go. Beyond that, the priority decides:

| Priority | Before it is built | Before it is merged |
|---|---|---|
| `P0` | You approve its "Done when" | You accept the change |
| `P1`, `P2` | nothing | nothing, unless you put a hold on that issue |

**States.** `queued`, `in-progress`, `ready` and `accepted` are labels. One more label,
`needs-owner`, marks everything that waits on you, whatever its state: a question, grades to approve,
a change to accept.

**Three examples.**

- *A small fix.* You file "the list jumps" as a `P2` and say go. It is built, reviewed,
  merged and closed. You hear about it when it is done.
- *An important change.* You file a `P0` and say go. Nobody builds it until you have approved its
  "Done when". When it is ready it is not merged: you are told how to see it in a minute, you try
  it, you say accept.
- *A question.* A developer cannot tell which of two behaviours you meant. It writes the question
  with the options and what it will do without an answer, and takes other work. You answer when you
  are back.

The whole of it is in [`protocol.md`](protocol.md).

## The orchestrator

The orchestrator is the one agent you talk to. It does none of the work: it builds nothing, merges
nothing and reviews nothing. It does two things.

- **It carries out your word, with skills.** Everything in the table above is a skill, and it uses
  the skill and adds nothing of its own.
- **It looks after the team.** It asks before it puts the team to work, every time, then keeps a
  watcher running that costs nothing, and is woken when the team needs something: a question for
  you, an issue without a "Done when", the lead's plan, the team finished, an agent failed, the program that runs the
  team died. It brings a dead
  team back once, with its memory, and tells you. When the team is done you also hear where the time went.

A team is never started without your yes. One that has nothing queued stops by itself, and costs
nothing until you start it again.

```mermaid
sequenceDiagram
    actor You
    participant O as Orchestrator
    participant G as GitHub
    participant T as The team

    You->>O: work on 13
    O->>G: queued
    O-->>You: the team is not at work. Start it? At most 600 million tokens
    You->>O: yes
    O->>T: put to work
    T->>G: in-progress, a pull request, review, test
    T->>G: a question, needs-owner
    O-->>You: issue 13 asks: once, or every round?
    You->>O: once
    O->>G: your answer
    O->>T: the owner answered on 13
    T->>G: ready, merged, closed
    T-->>O: finished, nothing queued
    O-->>You: green, 13 is merged, look at this before you install
```

## The protocol and the handbook

They are two different sets of rules, and it helps to keep them apart.

| | The protocol | A handbook |
|---|---|---|
| It is between | you and whoever does the work | the agents of one team |
| It says | where an issue stands, what waits for you, who may decide what | who builds, who reviews, how often, who asks whom |
| There is | one, for every project | one per team |
| It lives in | this plugin | the team's folder |

The protocol holds over every handbook. A team may organise itself as it likes, and still cannot
start a `P0` you have not approved or merge one you have not accepted: its tools refuse.

[`docs/inner-loop.md`](docs/inner-loop.md) explains, as of January 2, 2027, how these pieces work together: what happens to an
issue from your go to its merge, who tests what and when, and the retrospective.

## Teams

A team is a neural-swarms idea: a set of agents that work together and talk to each other. One team
is one folder:

- **`team.yaml`**: who the agents are, what each is told, which model each runs on, who may message
  whom, and the limits on time and tokens, for each agent and for the team.
- **`HANDBOOK.md`**: how they work together.
- **its world**: a small program that gives the team its shared tools, such as a clock, the board,
  and the gate in front of `main`.

The Deliverator comes with one team, the **software factory**: a lead who plans and orders the work,
four developers, two reviewers on another model, and a tester for the runs you ask one for. Only the lead starts. The others
sleep, at no cost, until a message wakes them, so a small queue wakes few of them. It knows the
protocol: its world writes the protocol's states through the `d9r` command and in no other way.

```mermaid
flowchart LR
    lead["lead<br/>plans, orders, unblocks"]
    dev["developer<br/>builds one issue,<br/>opens a pull request"]
    rev["reviewer<br/>another model,<br/>reads it once"]
    test["tester, when you ask for one<br/>tries the whole once,<br/>after the last merge"]
    main[("main")]

    lead -->|assigns| dev
    dev -->|asks first| rev
    rev -->|at most three must-fix| dev
    dev -->|merge tool:<br/>the gates hold| main
    main -.->|all that was merged| test
    test -.->|green or red,<br/>what is badly broken| lead
```

## neural-swarms

[neural-swarms](https://github.com/avbiswas/neural-swarms) is the engine that runs a team: it starts
each agent, carries their messages, keeps each one's budget, and records everything. It is another
person's project and is not part of this plugin. I use
[my fork of it](https://github.com/jorgeper/neural-swarms), which holds a fix for long runs on
Windows.

**On a Mac there is only `python3`**, and the teams and pages of projects say `python`. Where it is missing, `d9r` gives what it
starts a small `python` that stands for `python3`, kept in `~/.d9r/python`; nothing else on the machine sees it. So let `d9r`
start the engine's supervisor, and not `neural-swarm up` in a terminal: a team started by that one would be without it, and
`d9r` refuses and says what to do.

It is installed once for a machine, with [`uv`](https://docs.astral.sh/uv/), as a command of its own:

```sh
d9r engine install --from <a clone of the engine, or its git address>
d9r engine          # what is installed, from where, and at which commit
```

An install takes a copy. So a change in the clone is in use only after `d9r engine install` is run
again, and a team that is at work keeps the engine it started with. The skill is `d9r:engine`.

## Managing teams

Teams are kept as **references**: working teams in this plugin, in [`teams/`](teams/), that name no
project. A project gets its own copy, in its repo, which it may change.

```mermaid
flowchart LR
    ref["teams/software-factory<br/>a reference, in the plugin"]
    copy["team/software-factory<br/>in the project's repo"]
    own["team/my-team<br/>made for one project"]
    newref["a new reference"]

    ref -->|d9r team add| copy
    ref -->|d9r team update| copy
    own -->|team-design:<br/>make it a reference| newref
```

| You want | You use |
|---|---|
| To see the references, and this project's teams | `d9r team` |
| A reference team in this project | `d9r team add software-factory` |
| The copy brought up to its reference, when `d9r team` says that it is behind | "Bring this project up to date", the `d9r:setup` skill. `d9r team update software-factory` does it alone: it keeps what was changed here, and names the places where both changed, which are yours to settle. `--carried-over` then records that they are, and is refused when a newer version was installed after they were named |
| A team that does not exist yet | the `d9r:team-design` skill, a conversation |
| This project's team to be reusable | the same skill: it goes through the team with you and takes out what is the project's |
| To know whether the team is at work | `d9r team status`. With `--json`, for another program: the teams, their agents and limits, and the run |
| To know whether the swarm engine takes a team's file, after a change to it | `d9r team check`, or `d9r team check <team or file>`. It uses the limits that the team is started with, and starts nothing |
| To know where the time of a run went | `d9r team timings`, or `d9r team timings <run>` for an earlier one. "The timings of a run", below |
| To know what to do otherwise in the next run | Say yes when it is offered after a run, or ask at any time: the `d9r:retro` skill. "Look back at a run", above |

A project may have several teams, a folder each. There are two references:

| Reference | What it is | Works from |
|---|---|---|
| [`software-factory`](teams/software-factory/README.md) | Eight agents that work through queued issues: build, review once and merge; one of them tries the whole at the end, when you ask for it | GitHub issues, by the protocol |
| [`game-builder`](teams/game-builder/README.md) | Ten agents that build a whole game from its script in one sitting, against a clock, with a grader that plays it | a script. No git and no GitHub while it runs |

The game builder is a different kind of team: nothing in it is approved or accepted on the way. It
makes the first version of a game, and the software factory improves it afterwards. It leaves its
direction and its cast open, and is not started before they are written.

## What is general, and what is one project's

The Deliverator knows nothing about any project. How a project is run, checked, tried, released and
installed differs from one to the next, so each project says it in one page at the top of its repo:
**`d9r.md`**. Wherever a skill or a team needs such a thing, it reads that page. Releasing reads
"Release", installing runs the one command under "Install", the tester follows "Try a change".

"Try a change" also names what it takes to try one, so that no agent makes its own: the command that starts a **test copy**
with sample data, the one that cleans up after it, what the copy is kept apart from (your real data and your logins) and what
it is not, and where the stand-ins for outside programs and the script that drives the page are kept, in the repo. What a
project has not got yet says "none yet". [`protocol.md`](protocol.md), "The test copy", has the table.

Projects of one type have most of that page in common. So the plugin keeps **project types**, in
[`project-types/`](project-types/): for each, the page as far as it is true for every project of
that type. What is true for one project only is left open, and filled in there.

| Type | What it is | How much is filled in |
|---|---|---|
| `space-monkey` | An app on my Space Monkey kit: a small server with a page, installed by its own command | nearly all |
| `native-app` | An app for Windows and the Mac, built with Tauri, released by pushing a tag | releasing and installing |
| `web-game` | A game that runs in the browser from the repo, with no build step | running it, and the limits on test browsers |
| `plain` | The empty page, for anything else | nothing |

`/d9r:setup` asks which type a project is and fills in the rest with you. When a type changes later, or the protocol does, `d9r project`
says that a project's page is behind, and "bring this project up to date" carries over what is new. A new type is taken from a
project that already works, never written before the first one.

## Commands, skills and agents

Everything you can ask for is done in one of three ways.

| | What it is | Example |
|---|---|---|
| **A command** | A step that needs no judgement. No model is involved | `d9r accept 9` |
| **A skill** | A procedure: how one thing is done. The atom of the system | `/d9r:release` |
| **An agent** | A role: a session with its own instructions and limits, which uses skills | the orchestrator |

Every primitive has a skill, and every command has a skill of the same name, so anything can be
typed or said. An agent is added only for a role: a session you keep open or go to, whose
conversation is worth keeping in one place. The line is a little blurry, since a skill can be a
conversation too: grading is an interview, and it is a skill. Today there are two agents, the
orchestrator and the thinker.

A skill runs in one of two places. One that needs something from you once it has started, such as an
interview, runs in the session you are in. One that does not, such as a release, runs by itself in a
helper on a cheaper model, and its result comes back.

## For another program

An app that shows the board, what waits, an issue's gates or the team does not pick apart the text a person
reads, and keeps no copy of the protocol's labels and rules. It asks for JSON:

    d9r board --json [--closed]          every open issue. --closed: also the 100 closed ones that changed last
    d9r waiting --json [--everywhere]    the issues that wait on the owner, in one repo or in all of theirs
    d9r gates 7 --json                   one issue, with the steps of the protocol it goes through
    d9r team status --json               this project's teams, and the run of the one at work
    d9r team timings [run] --json        where the time of a run went
    d9r retro show [run] --json          the last retrospective that was kept, or a run's last one, with its score

`--repo owner/name`, before or after the command, makes the first three work from any folder, also for a
repo that is not on this computer. The last three are about the project of the folder they are run in.

**Stdout holds one JSON document and nothing else.** Every document has these three:

| Field | What it holds |
|---|---|
| `schema` | `2`. A field may be added within schema 2, so a reader ignores what it does not know. A field that is removed, or whose meaning changes, makes it schema 3. Schema 1 had `tester` in an issue, which was removed: an issue has no tester of its own |
| `command` | `board`, `waiting`, `gates`, `team status`, `team timings` or `retro show` |
| `result` | `ok`; `refused`: the protocol does not allow it; `failed`: it could not be done, GitHub did not answer or the command line could not be read. The last two have a `message`, and nothing else |

The exit code is what it is without `--json`: 0, 2 for a refusal and 1 for a failure. A command line that
cannot be read exits with 2 as well, so `result` says which it is, not the exit code. Times are UTC, as
`2026-03-02T09:14:00Z`. What is not known is `null`.

**An issue** is the same object in the first three commands:

| Field | What it holds |
|---|---|
| `repo`, `number`, `title`, `url` | which issue |
| `priority` | `P0`, `P1`, `P2`, or `null` when it has none |
| `state` | where it stands: `backlog`, `queued`, `in-progress` or `ready`; a closed one is `merged`, or `closed` when it was closed without being built |
| `hold` | the owner wants to say yes to this one before it is merged |
| `in_a_row` | the owner wants it built one after the other with the others that have this, and not at the same time |
| `gates` | `grade` and `accept`, each with `needed`: the issue waits for that yes of the owner's, and `passed`: the owner gave it |
| `waits_on_owner` | `null`, or what it waits for. `for`: `answer`, `grade` or `accept`, and `null` when the last comment does not say which. `asked_by`, `asked_at`, and `text`: the whole of what is asked, without the name and the word in front |
| `latest` | the last comment, or `null`. `by`: the name it is signed with, and `owner` for one without a name; `at`; `text`: its first line |
| `labels` | the labels that are not the protocol's, as they are: a team's own, and the repo's |
| `changed_at` | when anything of it last changed |

`board` and `waiting` have `repo`, `issues`, and `truncated`: there are more open issues than were read,
200 for the board and 100 for what waits. `board` has `more_closed`: `null` without `--closed`, and with it
whether there are more closed issues than the 100. `waiting` has `everywhere`, and with it `repo` is `null`.

`gates` has `repo` and one `issue`, which also has `steps`: the steps this issue goes through, in their
order, each with its `step` and its `status`: `done`, `next` or `later`. A step that is a gate has
`"gate": true`. An issue without a gate does not have that step, and one that was closed has no `next`.

**`team status`** has:

| Field | What it holds |
|---|---|
| `teams` | the project's teams. Each has its `name`; `agents`, each with `name`, `program`, `model` and `tokens`, its limit, as `team.yaml` has them; and `limits` for one run: `tokens` and `minutes`. What a `team.yaml` does not say, or what could not be read of it, is `null` |
| `at_work` | whether a team is at work for this project |
| `run` | the run that is at work, or else the last one, or `null` when there never was one. The same fields whatever its `state`: `running`, `ended`, or `dead`, which is stopped without ending. A run that `d9r team stop` is ending just now can look `dead` for a moment: `being_stopped` tells it from one that died |

A run has `name`, the engine's own id of it; `being_stopped`, whether `d9r team stop` is ending it just now;
`started_at`; `last_sign_at`; `minutes_left`, while it runs;
`tokens`, what was used so far, as the engine's record had it when an agent last began or ended a turn; `agents`, each with
`name`, `state` (the engine's own word), `turns`, those that were finished, `tokens`, its own part of them, and
`last_seen_at`; and `trouble`, each with `at`, `agent` and `what`.

### The timings of a run

`d9r team timings` counts where the time of a run went, and keeps it as `timings.json` in the run's folder, among the
swarm engine's records. That file and `--json` are the same document. It is made without a model, from what the engine
wrote down and what GitHub holds, and by itself however a run ended: finished, stopped, or dead. Each time it is counted
anew, so the command also works for a run from before there were timings, and fills in later what was missing because
GitHub did not answer. It holds no text of a message, and no command or path that an
agent typed.

**What is not known is `null`, never 0**, and `missing` says in words what could not be found and why.

| Field | What it holds |
|---|---|
| `run`, `repo`, `made_at`, `from_github`, `record_events` | which run, and when this was counted. `from_github`: whether GitHub answered. `record_events`: the last event of the engine's record that was counted. What was counted from fewer never replaces it |
| `team` | its `name`, the `reference` it was copied from, and `d9r`, the version of that |
| `state` | `finished`, `stopped`, `died`, `running`, or the engine's own word, as `out of budget` |
| `began_at`, `ended_at`, `seconds`, `down_seconds`, `stretches` | a run that was brought back has several stretches, each with `from`, `to` and how it `ended`. `seconds` is without the time in between, `down_seconds`. A run that died ended at its last sign of life |
| `merged` | the numbers of the issues it merged, in that order |
| `ended_on` | the `issue` the end of the run waited for: the last one merged, or one that was worked on after that. `merged`, `until`, `seconds` since it was started, or since this run began when it was `started_before` or its start is not known, and `seconds_after_the_one_before`, which was merged before it. `null` while the run goes on |
| `suites` | `smoke` and `full`, by the commands on the project's page or by `d9r check`. Each has its `command`; `runs`, each with `at`, `agent`, `issue`, `times`, `seconds`, `by_hand`, how many of its `times` were the page's command typed by hand and not `d9r check`, and `cut_off`, `true` when it was stopped before it ended, and `null` when that is not known or it still goes on; the totals `times`, `seconds`, `by_hand` and `cut_off`; and `seconds_not_known_for`: how many of the runs have no known time, as one that went on in the background. A test is counted also inside `cmd /c "..."`, and with the path of `d9r` in a variable. `full` has `not_seen_for` too: the issues that were merged and for which no command could be told to be the full test, which does not mean that it was not run. Its `times` is then the least there were, and `null` when none was seen for any. What `d9r check` itself says is more, next row. What was typed by hand is only found in the agents' commands, so it is a rough count |
| in `suites`, by `d9r check` | from the record that each check keeps, or for an older run from what it printed: each of `runs` has `passed`; `test_seconds`; `code`, a name for the files it ran on, the same for two runs on the same files; and `failed_tests`, the names of those that failed. `smoke` has `limit_seconds`; `middle_seconds`, the middle one of the runs that passed; and `over_limit`, how many of those took longer than the limit. Each run of `full` has `smoke_passed_before`, when the smoke test last passed for that issue before it, and `smoke_let_it_through`: `true` when this one failed and the smoke test had passed on the same code. All are `null` when they cannot be told, as in a run from before `d9r check` said them |
| `joint_tests` | each time the tester tried what was merged, as a whole: once at the end of a run that had a tester, and else none. `who`, `asked_at`, `ended_at`, `issues` and `working_seconds` |
| `filed` | the follow-ups filed in the run: `number`, `title`, `priority`, `state`, `at`, `by`, the `check` that found it (`review`, `test` or `joint test`) and the `issue` that was checked. The last three are `null` when they are not known |
| `activity_seconds`, `activities_are` | what all agents together did while they worked, and that this is worked out. "What an agent did", below |
| `issues`, `agents`, `missing` | below. Each of `missing` has `what` and `why` |

An issue has `number`, `title`, `pull`, `developer`, and `started_before`: it was begun in an earlier run. An issue of
two runs has in each the times of that run. Then its moments, `queued_at`, `started_at`, `ready_for_review_at`,
`passed_at`, `accepted_at` and `merged_at`; `commit`, the one that was merged, and `merged_as`; `had_tester`,
a tester tried it by itself, in this run or an earlier one, which is so only in older runs, and `no_tester_from`, whose word it
was there that it gets none: `owner`, `suggestion`, or `null`; `priority`; `lines`, `added` and `removed`; and its time, as below.

**Its `rounds`** are each time it was built, reviewed, tested or merged, in order, also where two went on at once:

| Field | What it holds |
|---|---|
| `kind`, `who` | `build`, `review`, `test` or `merge`, and the agent |
| `asked_at`, `began_at`, `ended_at` | asked for, begun, and done. `began_before`: it was begun in an earlier run |
| `result` | `built`, `passed`, `failed` or `merged`; `null` when the run ended first |
| `again_after` | of a build: `review` or `test`, the one that had failed and made it necessary. `null` for a first build |
| `faults` | how many faults a review or a test that failed wrote down under "Must fix". `null` when that is not known |
| `commit`, `commit_from` | what it was done on, and how that is known: `comment`, the agent named it; `time`, the newest one, and no other came while it went on; `merge`. `null` when that cannot be told |
| `of_merged`, `commits_after` | whether that is the commit that was merged, and how many came after it, without merges |
| `working_seconds`, `activity_seconds` | how long `who` worked on the issue between `began_at` and `ended_at`, and what it did. `null` when it is not known who or from when |

An agent has `name`, `program`, `model`, `effort`, `tokens`, `turns`, `skills` and its time. Its `skills`
are those it read in the run, each with `name` and `at`, when first. How long one was used is not known.

**The time of an issue and of an agent** is told in the same way: `working_seconds`; `waiting_seconds`, a number for each
thing waited for; and `spans`, the whole of it in order, each with `from`, `to`, `state` and what it waits `for`. An
agent's says which `issue` it was about, an issue's who worked on it, `by`. An agent is also `asleep`, with nothing in
hand, or `gone`: `asleep_seconds`, `gone_seconds`. What is waited for is one of: `agent`, one that is free; `issue`,
another one; `owner`; `review`; `test`; `review and test`; `merge`, its turn; `answer`, another agent's; `run`, the team
was down; `not known`.

**A wait that the owner ordered** has `ordered` in an issue's span: before it was begun, while an issue before it in the owner's
row was not done. `ordered_wait_seconds` of the issue is all of them together. They are in `waiting_seconds` as well, under what
was waited for. `null` when GitHub did not answer.

**What an agent did** while it worked is `activity_seconds`, a number for each activity, which add up to the time it worked:
of each agent, of each of its spans in which it was `working`, of each round, and of the run. Waiting is never in it. An
issue has it too, of all its agents together, so there it can be more than its `working_seconds`: two worked at once. The
activities are `thinking`, `writing code`, `writing tests`, `running tests`, `trying the app`, `reading`,
`GitHub and messages` and `other`.

They are worked out from the tools and the commands that the agents used, by the rules in
[`scripts/activities.py`](scripts/activities.py) and by no model, so they can be wrong. A command that does several things
counts as the one that most likely took its time. **`thinking` is the time in which no tool was running.** An agent makes up
what it writes before the tool that writes it runs, so most of the work of writing is in there, and `writing code` is only
the writing of the files: a few seconds of it do not mean that little was written.

A `working` span of an agent also has its `steps`, one for each use of a tool: `at`, `seconds`, `activity`, and
`description`, the agent's own short words for it. That is `null` when it gave none, and when it holds a command, a path or
what may be a secret. Of steps that overlap, each second goes to the first that is not done yet; one that goes on in the
background has only the time until the agent went on.

### What a retrospective keeps

Each retrospective is a file `retro-<n>.json` in the folder of the last run it is about, beside its `timings.json`: 1, 2 and so
on. To list them all, look for that name in every run's folder. `d9r retro show --json` gives the same fields. What is not known is
`null`.

| Field | What it holds |
|---|---|
| `schema` | the version of these fields, now 2, as in every document. The fields here are those of 1 as well: an older file may only lack some |
| `made_at`, `took_seconds` | when it was made, and how long that took |
| `runs` | the names of the runs it is about |
| `looks_at` | `run`, `smoke`, or both |
| `by_itself` | `false`: it is made only when the owner says so. `true` in an older one that was made after a run without the owner asking |
| `where_it_went`, `since_last` | a few sentences: where the time went, and whether what was changed after an earlier one has helped |
| `recommendations` | none to four, below |
| `smoke` | how the smoke test did in each run, below. `null` when it was not looked at |
| `return` | what each kind of check cost and found, below: always five |
| `scorecard` | the score, and sections 1, 2 and 4 of the page, below. `null` when only the smoke test was looked at. The file of a retrospective from before there were scores does not have it, and `--json` then gives `null` |

**A recommendation** has `n`, its number; `about`: `run`, `smoke limit` or `smoke missed`; the texts `title`, `what`, `change`,
`saves`, `loses` and `why_sure`; `sure`: `low`, `medium` or `high`; `seen_in`, the runs that show it; `belongs`: `deliverator`,
`engine` or `project`; and `issue`, the text of the issue it would become. For section 5 of the page it has `where` it belongs,
`orders`, `handbook`, `d9r.md`, `team` or `protocol`; `short`, the cells of its row, `change`, `saves` and `loses`; and
`saves_seconds`, `from` and `to`, or `null` when that is not known. They are in the order of the page, what saves most first. Its `decision` is `null` until the owner has said
something, and then has `answer`, `yes` or `no`, the owner's `words`, `at`, and `filed`, the address of the issue it became, or `null`.

**One of `smoke`** has the `run`; `limit_seconds`, `middle_seconds` and `over_limit`, as in the timings; `missed`, each with the
`issue` and the `tests` that failed in the full test after the smoke test had passed on the same code; `perhaps_missed`, the
same where the code had changed or is not known; and `full_not_known`, how many full tests have no known result, without those that were cut off.

**One of `return`**, added up over the runs:

| Field | What it holds |
|---|---|
| `check` | `review`, `test`, which is a tester's of one issue, in older runs only, `joint test`, the tester's of the whole, `smoke test` or `full test` |
| `group` | `automated`, `manual` or `review` |
| `ran`, `seconds`, `tokens` | how often, and what it cost |
| `by_hand`, `cut_off` | of a smoke test or a full test: how many of those were typed by hand and not as `d9r check`, and how many were stopped before they ended |
| `why_not_run` | why it did not run, as `my order`, or `null` when it did |
| `found`, `at_least` | how many faults it found, and whether there may have been more |
| `issues` | those in which it found them |
| `filed` | what it filed for later, each with `number`, `priority` and `state` |
| `noticed` | what it saw and is not counted as a fault: small things left for later, and a test that fails only sometimes |
| `became` | what became of what it found: `fixed` before the merge, `filed`, or `nothing` |
| `let_through` | how many faults came out later in what it had passed |
| `verdict`, `why` | `worth it`, `not worth it` or `too little to tell`, and why in a sentence. These two are a model's, the rest is counted |

**The `scorecard`.** Times are in seconds.

| Field | What it holds |
|---|---|
| `rules` | the version of the rules of the score, now 2 |
| `overall` | `score`, or `null` and `why_none`; `limited_to`, 5 when a serious bug limited the score, or else `null`; and `summary`, the run in one sentence |
| `parts` | always five, in this order: `delivered`, `quality`, `value`, `speed`, `tests`. Each has its `part`, its `score` or `why_none`, `why`, which is its cell on the page, and the `numbers` that went into it, below |
| `got` | `issues` of the run, `merged`, `by_priority` of the merged ones, and `lines_changed` |
| `paid` | `seconds` and `tokens` of the run, and `by_role`, each with its `role` and `tokens` |
| `each_issue` | `seconds` and `tokens` of the run for each merged issue |
| `tests` | all five checks together: bugs `found`, `fixed` before the merge and `filed`; `seconds`; `tokens` of the review and the manual tests; and `tokens_not_known`, the checks whose tokens are not in there |
| `held_back` | always five, in this order: `orders`, `handbook`, `d9r.md`, `team`, `protocol`. Each has `where`, `answer`, which is `yes`, `maybe` or `no`, `why`, and the `issues` where it shows. These are a model's |

| Part | Its `numbers` |
|---|---|
| `delivered` | `merged`, `issues` |
| `quality` | `serious_bugs` and `small_bugs`, both found after a merge, and `merged` |
| `value` | `tokens`, `normal_tokens` |
| `speed` | `lost_seconds`, which is `redoing_seconds` and `waiting_seconds`; `of_seconds`, which it is a share of; and `ordered_wait_seconds`, which the owner ordered and which is in none of the others |
| `tests` | `tokens`, `bugs`, `tokens_per_bug`, of the review and the manual tests only |

Two samples with made-up runs, which a test holds to these fields:
[`retro-scored.json`](tests/samples/retro-scored.json), and [`retro-no-score.json`](tests/samples/retro-no-score.json), one that
was made by version 1 of the score's rules, which gave a run that no tester tried no overall score. It is shown as it was kept.

## The skills

| Skill | What it does | Runs |
|---|---|---|
| `d9r:setup` | Sets a project up, or brings it up to date: its type and page, its team, its labels | with you |
| `d9r:file` | Files an issue, with a priority and its "Done when", into the backlog | with you |
| `d9r:go` | Says go on issues, with a "Done when" for one that has none, and keeps your order to build some in a row | one command |
| `d9r:grade` | Writes an issue's "Done when" with you, and records your yes | with you |
| `d9r:answer` | Writes your answer, or your word on how to build it, on an issue | one command |
| `d9r:hold` | Makes one issue wait for your yes before it is merged | one command |
| `d9r:priority` | Changes how much an issue matters: `P0`, `P1` or `P2` | one command |
| `d9r:accept` | Records that you tried a change and say yes | one command |
| `d9r:back` | Moves an issue one step back: sends a change back, stops the building of one, or takes a go back | one command |
| `d9r:close` | Closes an issue that will not be built: part of another, a duplicate, not wanted | one command |
| `d9r:waiting` | Lists what waits on you, here or in every repo | one command |
| `d9r:board` | Says where every issue stands | one command |
| `d9r:release` | Cuts a version: a number, a tag, a GitHub release | in a helper; in Copilot CLI in your session |
| `d9r:install` | Puts a version where it is used, with the project's own command | in a helper; in Copilot CLI in your session |
| `d9r:team` | Lists, adds, updates and removes teams; says how the team at work is doing, and where the time of a run went; stops it | one command |
| `d9r:retro` | Makes one page on runs of a team that are over: their score, what they gave and cost, what held them back and what to change. Shows it again, and keeps your word on it. After a run it is offered, and made only on your yes | in a helper; in Copilot CLI in your session |
| `d9r:team-design` | Designs a team with you, or makes a project's team a reference | with you |
| `d9r:project` | Lists the project types, gives a project its page, makes a new type | one command, or with you |
| `d9r:check` | Runs one level of the project's tests, and says how long it took and whether the smoke test is within its limit | one command |
| `d9r:integration-tests` | Writes the project's integration tests, or brings them up to date, and runs them | with you |
| `d9r:engine` | Says which swarm engine is installed, and installs it | one command |

## What is in here

| Path | What it is |
|---|---|
| [`protocol.md`](protocol.md) | The primitives, the gates and the states, in full |
| [`docs/inner-loop.md`](docs/inner-loop.md) | How an issue gets from your go to its merge, and who tests what when, as of January 2, 2027 |
| [`agents/`](agents/) | The orchestrator and the thinker |
| [`skills/`](skills/) | The skills above |
| [`bin/`](bin/), [`scripts/`](scripts/) | The `d9r` command: the board, teams, the timings of their runs and the retrospectives, project types, the tests of a project, the engine |
| [`hooks.json`](hooks.json) | For Copilot CLI only: tells an agent there where the `d9r` command is |
| [`hooks/`](hooks/) | For Claude Code only: the versions under the prompt, of the Deliverator and of the engine |
| [`tests/`](tests/) | The tests: none calls GitHub, asks a model or needs a team at work |
| [`tools/`](tools/) | `install.py`, which puts a version of this clone in use in both programs |
| [`teams/`](teams/) | The reference teams |
| [`project-types/`](project-types/) | The project types |
| [`AGENTS.md`](AGENTS.md) | The design rules, for whoever changes the Deliverator itself |
| [`d9r.md`](d9r.md), [`team/`](team/), `.d9r/` | The Deliverator is a project of its own too: its page and its team, not the references |
| [`CHANGELOG.md`](CHANGELOG.md) | What changed, version by version |

## Where it stands

Teams have been at work under the Deliverator, and have taken issues from filed to merged, in this project too. It is
used on Windows, and has been tried on a Mac: the `d9r` command, its tests, and a small team of Codex and Copilot agents that was
started, brought back and stopped. Linux has hardly been tried. What is new in the last version is in
[`CHANGELOG.md`](CHANGELOG.md).
