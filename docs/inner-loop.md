# The inner loop

**This is how it works as of January 2, 2027**, after version 0.11.0 and before the next release.

The inner loop is what happens to one issue between your "go" and its merge. This page explains it in one place, to look
back at. It is a picture of one day and sets no rules: where it differs from [`protocol.md`](../protocol.md), a team's
`HANDBOOK.md` or a project's `d9r.md`, those are right. The loop is that of the reference team
[`software-factory`](../teams/software-factory/); a project can change its own copy.

## The pieces

| Piece | The question it answers | Where it is | Same in every project? |
|---|---|---|---|
| **The protocol**, `protocol.md` | What can you ask for, where does an issue stand, and when is your yes needed? Also the levels of test, and the rules about tests | The plugin | Yes |
| **The handbook**, `HANDBOOK.md` | Who does what between your go and the merge? | The project, in `team/<name>/` | It starts as a copy of a reference team's, and the project can change it |
| **The team's file**, `team.yaml` | Who is on the team, what is each agent told, on which model, and what may a run cost? | Beside the handbook | The same as the handbook |
| **The project's page**, `d9r.md` | How is this project run, tested, released and installed, and what must nobody touch? | The project | No, each has its own |
| **The skills** | How is one thing done that you ask for: file, go, release, look back at a run? | The plugin | Yes |
| **The orchestrator** | Who do you talk to, and who starts and watches the team? | The plugin | Yes |

**How they fit together:**

- You talk to the orchestrator, or type a skill yourself. The orchestrator uses the same skills as you.
- The protocol is between you and the team. The handbook is among the team's agents. They do not use the skills: they
  follow the handbook and have tools of their own.
- The handbook says *when* the smoke test is run. The project's page says *which command* that is.
- The protocol wins over the handbook. Your comment on an issue can change how that one issue is built.
- The tools hold many of the rules by refusing: a change is not merged without a passed review, without a passed full test of
  exactly that code, or without your yes where that is needed.

## The loop, for one issue

```mermaid
flowchart LR
    go(["You say go"]) --> plan["Lead<br/>hands it out"]
    plan --> build["Developer<br/>builds and checks it"]
    build --> review["Reviewer<br/>reads it once"]
    review --> full["Developer<br/>full test"]
    review -.->|must fix| build
    full --> merge(["Merged"])
    merge -.->|when you asked for a tester,<br/>after the last one of the run| test["Tester<br/>tries the whole"]
```

| Step | Who | What happens |
|---|---|---|
| 1. **Go** | You | The issue is queued. When it has no "Done when" yet, the orchestrator writes one and shows it to you. A go does not start the team: that needs a yes of its own |
| 2. **Hand out** | Lead | Writes its plan, which the orchestrator tells you in a few lines, and gives the issue to a developer. One without a "Done when" cannot be started |
| 3. **Build** | Developer | Makes the smallest change that does it, with its unit tests. Then runs the smoke test, and opens a pull request that says which test proves each "Done when" line |
| 4. **Review** | Reviewer | Reads the change and its tests once, and runs nothing. At most three things must be fixed; the rest goes into a follow-up issue |
| 5. **Fix** | Developer | Fixes what was found, in one go. Only the fixes are looked at again |
| 6. **Merge** | Developer | Brings in the latest `main`, runs the full test, and merges with the team's tool |

When the queue is empty and the last change is merged, the run is over. Nobody tried it by hand then, and the report says so, with
what the reviewers would try.

**When you asked for a tester**, it tries all that was merged together, once: first by hand, then with the integration tests, which it
brings up to date.

| The tester finds | What happens |
|---|---|
| A serious bug | It is fixed in the same run, once. When that does not help, the change is taken out of `main` again and its issue is back in the queue |
| Small bugs | They go into one new issue, which waits for your go |

At the end the lead writes its report in the issue labelled `team-log`, and the team stops by itself. The orchestrator tells you
what is in it, and what to look at before you install.

**Where the loop waits for you:**

| Priority | Before it is built | Before it is merged |
|---|---|---|
| `P0` | You approve its "Done when" | You try it and accept it |
| `P1`, `P2` | Nothing | Nothing, unless you said "ask me before it is merged" |

## Who tests what, and when

There are two types of test:

- **Automated:** a script runs them and says pass or fail. **Unit** tests are those nearest to the change.
  **Integration** tests start the whole and use it, as people do. **Smoke** is the quick set, 30 seconds at most unless the
  project's page says otherwise. **Full** is everything but the integration tests.
- **Manual:** somebody really uses the thing and looks at what happens. That is you, or a tester when you ask for one.

| Type | Test | Who | When |
|---|---|---|---|
| Automated | **Unit** | Developer | While building, as often as it wants |
| Automated | **Smoke** | Developer | While building, before the review, and after every fix |
| Automated | **Full** | Developer | Once, right before the merge. Again only when it failed, when the change was altered after it, or when `main` moved on |
| Automated | **Integration** | Tester, or the skill `d9r:integration-tests` | At the end of a run you asked a tester for, or when you ask for it |
| Manual | **Use it**, looking for what the tests miss | Tester | Once, at the end of a run you asked one for |
| Manual | **Try it yourself**, and accept it | You | Before the merge, for a `P0` or when you said "ask me first" |

The reviewer is not in the table: a reviewer reads, and tests nothing. The nine rules that all of them go by are in
[`protocol.md`](../protocol.md), "The levels of test".

**What is in the smoke test:**

1. When the full test fits in the limit, smoke is the full test.
2. When it does not, the tests are made faster first, for example by running them in parallel.
3. Only when that is not enough are some picked, best by a rule: "the tests that belong to the changed files".

| Question about smoke | Who or what answers it |
|---|---|
| What is the limit? | The protocol: 30 seconds. A project's page can name another |
| Which command is it, and what is in it? | The project's page, which is yours |
| Is it fast enough? | `d9r check` measures it. When an agent of the team finds it over the limit, you get an issue |
| Does it still catch what matters? | The retrospective: it names what the full test caught after smoke had passed |

## The retrospective

After a run you are offered one page on it, which is made only when you say yes: how good the run was, what it gave and cost, and
what to do differently next time. The score is worked out by a command, by fixed rules. A helper that had no part in the work
writes the rest, and suggests **four things at most**, or none.

| Question | Answer |
|---|---|
| Who starts it? | You. The orchestrator offers it at the end of its report, and makes it on your yes. Or ask at any time: say "what should we do differently next time?", or type `/d9r:retro` |
| How do you turn the offer off? | For a project: the line `Retrospective after a run: no` on its page |
| What is on the page? | Five sections: the scorecard; what you got and paid; what the tests got you; what held it back; what to change, fastest first |
| What is the score? | From 0 to 10: the share of the issues that were merged, times the average of quality, value, speed and tests. What you ordered never counts against the team. The rules are in the README, "The score of a run" |
| What can hold a run back? | Your orders, the handbook, the project's page, the team, the protocol. Each always gets a yes, maybe or no |
| What does the helper read? | The numbers of the run, and the project's page, the team's file, its handbook and the protocol |
| What does it look at? | The run, and the smoke test: its time against the limit, and what the full test caught that smoke had let through. You can ask for one of the two |
| What does it always say? | What each kind of check cost and found, and whether it was worth it |
| Which run? | The newest one that is over. Or name one, `/d9r:retro <run>`, or say "the last 3" |
| What does each suggestion say? | One row: what to change, what it saves, what would be lost, and how sure it is. Ask for more and you get what was inefficient, and why it is that sure |
| Where can a suggestion belong? | The Deliverator, the swarm engine, or the project itself |
| What happens with it? | You say yes or no to each. A yes becomes an issue, once you have seen its text |
| Does it remember? | Your answers are kept, and the next one says whether what was changed has helped |
| What may it cost? | It aims for 10 minutes and 400,000 tokens at most. The first tries took 210,000 at most |
| Where does it run? | In Claude Code in a helper, on a cheaper model. In Copilot CLI in your session |

It is not a member of the team, for two reasons: it needs the numbers of a run that is over, and it should judge the work
from outside.
