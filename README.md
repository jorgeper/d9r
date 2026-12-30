# The Deliverator

The Deliverator (`d9r`) is a bundle of skills and a protocol for running a software factory with
agents. I file issues on GitHub and say go. A team of agents builds each one, reviews it, tests it
and merges it, and comes back to me only for what is mine to decide. It is a plugin for
[Claude Code](https://claude.com/claude-code), and its teams are run by a swarm engine,
[neural-swarms](https://github.com/jorgeper/neural-swarms).

It is the latest form of how I develop software with agents: these skills, these teams and this
protocol. It is written for the way I work, so take from it what suits yours.

```mermaid
flowchart TB
    owner(["You"])

    subgraph plugin["The Deliverator, a Claude Code plugin"]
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
        team["The team at work<br/>lead, developers,<br/>reviewers, testers"]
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

## The day to day

Set a project up once, then keep one session open in its repo and ask it for everything.

1. **Set up**, once for a project: start `claude` in the repo and type `/d9r:setup`. It asks what
   type of project this is, gives it its page and a team, and makes the labels.
2. **Keep the orchestrator open**: `claude --agent d9r:orchestrator`, in that repo. One per repo.
3. **Say what you want:**

| You say | What happens |
|---|---|
| "File an issue: the search is slow" | An issue is filed, with a priority. Nobody works on it yet |
| "Work on the slow search" | That is your go. The team is put to work if it is not already, and builds it |
| "This one too" | It is queued. The team sees it by itself |
| "What waits on me?" | The questions and approvals the team has for you, across the project |
| "Once per round" | Your answer is written on the issue and passed to the team |
| "Grade 7" | An interview: you agree the checks that say issue 7 is done |
| "Accept 9" | You tried the change and say yes. It is merged |
| "Cut a release", "install it" | A helper does it on a cheaper model and reports back |
| "I need a new team for this" | A conversation that designs one |

The orchestrator has the same skills you have. So you can also skip it: in any Claude Code session
in the repo, type the skill yourself, such as `/d9r:file` or `/d9r:release 0.4.0`. And what needs no
thinking is a plain command that involves no model at all: `d9r accept 9`, `d9r waiting`.

For thinking something through at length there is a second agent, the **thinker**
(`claude --agent d9r:thinker`). It changes nothing in the project: it talks with you, writes what was
decided on the issue, and files issues.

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
    in_progress --> ready: built, reviewed, tested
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

**Primitives.** On an issue: file, go, grade, answer, hold, accept, and merge. On a project: release,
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

- *A small fix.* You file "the list jumps" as a `P2` and say go. It is built, reviewed, tested,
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
- **It looks after the team.** It puts the team to work when you say go and none is working, keeps a
  watcher running that costs nothing, and is woken when the team needs something: a question for
  you, the team finished, an agent failed, the program that runs the team died. It brings a dead
  team back once, with its memory, and tells you.

You never start or stop "a run". A team that has nothing queued stops by itself and costs nothing
until your next go.

```mermaid
sequenceDiagram
    actor You
    participant O as Orchestrator
    participant G as GitHub
    participant T as The team

    You->>O: work on 13
    O->>G: queued
    O->>T: put to work, if it is not
    T->>G: in-progress, a pull request, review, test
    T->>G: a question, needs-owner
    O-->>You: issue 13 asks: once, or every round?
    You->>O: once
    O->>G: your answer
    O->>T: the owner answered on 13
    T->>G: ready, merged, closed
    T-->>O: finished, nothing queued
    O-->>You: 13 is merged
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

## Teams

A team is a neural-swarms idea: a set of agents that work together and talk to each other. One team
is one folder:

- **`team.yaml`**: who the agents are, what each is told, which model each runs on, who may message
  whom, and the limits on time and tokens, for each agent and for the team.
- **`HANDBOOK.md`**: how they work together.
- **its world**: a small program that gives the team its shared tools, such as a clock, the board,
  and the gate in front of `main`.

The Deliverator comes with one team, the **software factory**: a lead who plans and orders the work,
three developers, two reviewers on another model, and two testers. Only the lead starts. The others
sleep, at no cost, until a message wakes them, so a small queue wakes few of them. It knows the
protocol: its world writes the protocol's states through the `d9r` command and in no other way.

```mermaid
flowchart LR
    lead["lead<br/>plans, orders, unblocks"]
    dev["developer<br/>builds one issue,<br/>opens a pull request"]
    rev["reviewer<br/>another model,<br/>reads it once"]
    test["tester<br/>really uses it,<br/>against Done when"]
    main[("main")]

    lead -->|assigns| dev
    dev -->|asks, at the same time| rev
    dev -->|asks, at the same time| test
    rev -->|at most three must-fix| dev
    test -->|passed or failed, line by line| dev
    dev -->|merge tool:<br/>the gates hold| main
```

## neural-swarms

[neural-swarms](https://github.com/avbiswas/neural-swarms) is the engine that runs a team: it starts
each agent, carries their messages, keeps each one's budget, and records everything. It is another
person's project and is not part of this plugin. I use
[my fork of it](https://github.com/jorgeper/neural-swarms), which holds a fix for long runs on
Windows.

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
| The copy brought up to its reference | `d9r team update software-factory` |
| A team that does not exist yet | the `d9r:team-design` skill, a conversation |
| This project's team to be reusable | the same skill: it goes through the team with you and takes out what is the project's |
| To know whether the team is at work | `d9r team status` |

A project may have several teams, a folder each. The one reference today is the software factory.

## What is general, and what is one project's

The Deliverator knows nothing about any project. How a project is run, checked, tried, released and
installed differs from one to the next, so each project says it in one page at the top of its repo:
**`d9r.md`**. Wherever a skill or a team needs such a thing, it reads that page. Releasing reads
"Release", installing runs the one command under "Install", a tester follows "Try a change".

Projects of one type have most of that page in common. So the plugin keeps **project types**, in
[`project-types/`](project-types/): for each, the page as far as it is true for every project of
that type. What is true for one project only is left open, and filled in there.

| Type | What it is | How much is filled in |
|---|---|---|
| `space-monkey` | An app on my Space Monkey kit: a small server with a page, installed by its own command | nearly all |
| `native-app` | An app for Windows and the Mac, built with Tauri, released by pushing a tag | releasing and installing |
| `web-game` | A game that runs in the browser from the repo, with no build step | running it, and the limits on test browsers |
| `plain` | The empty page, for anything else | nothing |

`/d9r:setup` asks which type a project is and fills in the rest with you. A new type is taken from a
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

## The skills

| Skill | What it does | Runs |
|---|---|---|
| `d9r:setup` | Sets a project up: its type and page, its team, its labels | with you |
| `d9r:file` | Files an issue, with a priority, into the backlog | with you |
| `d9r:go` | Says go on an issue | one command |
| `d9r:grade` | Writes an issue's "Done when" with you, and records your yes | with you |
| `d9r:answer` | Writes your answer, or your word on how to build it, on an issue | one command |
| `d9r:hold` | Makes one issue wait for your yes before it is merged | one command |
| `d9r:accept` | Records that you tried a change and say yes | one command |
| `d9r:waiting` | Lists what waits on you, here or in every repo | one command |
| `d9r:board` | Says where every issue stands | one command |
| `d9r:release` | Cuts a version: a number, a tag, a GitHub release | in a helper |
| `d9r:install` | Puts a version where it is used, with the project's own command | in a helper |
| `d9r:team` | Lists, adds, updates and removes teams; says how the team at work is doing; stops it | one command |
| `d9r:team-design` | Designs a team with you, or makes a project's team a reference | with you |
| `d9r:project` | Lists the project types, gives a project its page, makes a new type | one command, or with you |
| `d9r:engine` | Says which swarm engine is installed, and installs it | one command |

## Install it

Once for a machine:

1. [`gh`](https://cli.github.com/), signed in, and Python 3.
2. This plugin, in Claude Code: `/plugin install d9r --marketplace jorgeper/d9r`. Or load it from a
   clone: `claude --plugin-dir <a clone of this repo>`.
3. The swarm engine: `d9r engine install --from <a clone of it, or its git address>`.

Then, in a project's repo, `/d9r:setup`, and after that `claude --agent d9r:orchestrator`.

## What is in here

| Path | What it is |
|---|---|
| [`protocol.md`](protocol.md) | The primitives, the gates and the states, in full |
| [`agents/`](agents/) | The orchestrator and the thinker |
| [`skills/`](skills/) | The skills above |
| [`bin/`](bin/), [`scripts/`](scripts/) | The `d9r` command: the board, teams, project types, the engine |
| [`teams/`](teams/) | The reference teams |
| [`project-types/`](project-types/) | The project types |
| [`AGENTS.md`](AGENTS.md) | The design rules, for whoever changes the Deliverator itself |

## Where it stands

Every piece has been tried by itself, and nothing end to end yet: no team has been at work under the
Deliverator, and no issue has gone from filed to merged with it. It works in Claude Code only.
