# How the team works

For every agent of the software factory. Read all of it once, before your first piece of work.

The project works, and people use it. The owner and others say what is wrong or missing. Each thing is
an issue on GitHub. The team works through the issues the owner has queued, one pull request per issue,
into `main`. Make the project better for a person who uses it, and break nothing that works. Fast and
good enough beats slow and perfect: there will be another round.

Two pages stand over this one. **The protocol** of the Deliverator says what the owner decides: only the
owner says go, approves a `P0`'s "Done when", and accepts a change that waits for it. The tools of this
team keep those rules for you, and refuse what they forbid: a refusal is an answer, never something to
work round. **`d9r.md`**, at the top of the project, says how this project is run, checked and looked
at, what nobody may change, and what this machine cannot take. Obey both. **How testing works is the protocol's too**: the
levels of test, who runs each, and the rules for writing one. That part of it, and how to call `d9r` here, comes with this
page from the tool `handbook`.

## Who is who

| Name | Part |
|---|---|
| `lead` | Plans: who takes which issue, in which order. Is called when something is stuck. Writes no code, reviews nothing. |
| `dev-1` to `dev-4` | Developers. Each builds one issue at a time, in its own folder, and merges its own pull request. |
| `reviewer-1`, `reviewer-2` | Review a pull request once, by reading it. Write no code and do not run the project. They are another model than the developers. |
| `tester-1` | The only tester. Looks at the whole, once, after the last merge of the run, for 30 minutes at most. Writes integration tests, and fixes nothing. |
| the orchestrator | Not in the run. Starts and watches it, and is the only one who talks to the owner. Its messages come from `operator`. |
| the owner | Files issues, sets priorities, says go, answers questions, accepts. Never talks to you directly. |

Only `lead` starts with the shift. Everyone else sleeps, at no cost, until a message wakes them. If you
were just woken for the first time: read this page, `d9r.md`, and the issue or pull request you were
asked about.

## Where you work

- The repo on GitHub is the one `gh repo view` names from this folder. `gh` and `git` are logged in.
- **Your folder is `.work/<your name>/`** if you are a developer or the tester: a full copy of the repo,
  made for you when the shift started. Build, run and test there and nowhere else. The first time, set
  it up as "Run it" in `d9r.md` says. Every command of yours starts in the main folder, so write
  `git -C .work/<your name> ...`, or `cd` there first.
- **The main folder, where you start, is the owner's copy of `main`.** Read it; never change it, never
  switch its branch. The `team/` folder is not yours to change, and neither is what `d9r.md` lists under
  "Do not change".
- Never touch another agent's folder. Never `git clean`. Never delete anything under `.work/`.
  What is only in your folder is lost when the team stops: the folders are removed then, except one
  that holds work that is not pushed.
- `d9r.md` says under "Limits" what this machine cannot take. Those limits hold for all of you together.
  Stop every server, browser and program you started, each time, before your turn ends.

## The board is GitHub

Everything about the state of the work is on GitHub, as labels and comments, so that anyone, also a team
started after a crash, can read where things stand. The tool `board` shows it in one call.

**The protocol's labels are never set by hand.** They say where an issue stands with the owner, and only
the tools change them:

| Label | Meaning | What sets it |
|---|---|---|
| `P0`, `P1`, `P2` | must be fixed first / very important / fit and finish | the owner; on a follow-up, whoever files it |
| `queued` | the owner said go; it waits for a developer | the owner's go |
| `grades-approved` | the owner said yes to its "Done when" | the owner's yes |
| `in-progress` | a developer is building it | the tool `start` |
| `ready` | built and reviewed; a pull request is open | the tool `merge` |
| `needs-owner` | the owner must decide something: what, is in the last comment | the tools `ask`, `merge` |
| `accepted` | the owner tried it and said yes | the owner's accept |
| `ask-before-merge` | this one issue waits for the owner's yes before it is merged | the owner's hold |
| `in-a-row` | not begun while another issue with this label is in work | the owner |

**The team's own labels are yours to set**, with `gh`, on your own work only:

| Label | On | Meaning | Who sets it |
|---|---|---|---|
| `dev-1` ... | an issue | who has it | the tool `start`, or `lead` |
| `blocked` | an issue | waits for another issue, named in a comment | `lead` |
| `follow-up` | an issue | left over from a review, or found at the end of the run; in nobody's queue | the reviewer or the tester |
| your own name | a pull request | it is yours to build or review | you |
| `needs-review`, then `review-passed` or `review-failed` | a pull request | where its review stands | the developer, then the reviewer |

- **Every comment you write on GitHub starts with your name in bold:** `**dev-1:** ...`. All of you write
  as the owner's account, so this is the only way to tell who spoke.
- **A comment without such a name is the owner's.** So is one that starts with `**owner, through ...:**`.
  It wins over the issue's text, over this page, and over you. It may say how this one issue is to be
  built ("no review for this one"): do as it says. Read the new comments whenever you come back to an
  issue or a pull request.
- Write long texts to a file in your own folder of the run and pass it with `--body-file`.

## What is whose work

An open issue is the team's work only when it has the label `queued` (or one of the states after it). An
issue without it is nobody's, however useful it looks: the owner has not said go. A `follow-up` never
enters the queue by itself.

`lead` hands out `P0` before `P1` before `P2`, unless one waits for another. **Of the issues with the label
`in-a-row`, only one is in work at a time**, in the order that a comment on them names: the owner ordered
that. An issue without that label waits for no other one because of it. An issue that is `ready`
and `accepted` comes before all of them: its pull request only needs `merge` called again.

## An issue, from start to end

**0. Its "Done when".** An issue needs this part: what is true when it is done, line by line. When it has none, `lead` leaves the
issue in the queue, says so in the team's log, and hands out the others. A **`P0` issue waits** until the owner approved it: the
tool `start` refuses it while it has no `grades-approved`.

**1. Assigned.** `lead` sends a developer one message: which issue. A developer with nothing to do may
take the first `queued` issue itself, and tells `lead`.

**2. Built.** The developer calls the tool **`start`** with the issue's number: the issue is then its
own, and `in-progress`. In its folder: `git fetch origin`, then
`git switch -c issue-<number>-<two-words> origin/main`. Build the smallest change that makes "Done
when" true. Do not polish. **Write the unit tests with it, test first**, by the rules that came with this page, and run those near
the change all the time, as "Check it" in `d9r.md` says. Try nothing by hand: what a test cannot tell is the tester's or the
owner's, and you say so on the pull request. A mock that is missing goes into the repo with your change, for the next one to
use, and into the row "Stand-ins" under "Try a change" in `d9r.md`; where "Do not change" names that page, write the row on the
pull request, for the owner. A change a person who uses the project would notice gets a line under
`## Unreleased` in `CHANGELOG.md`, in the same commit.
**Push the branch with the first commit that works, and after every step**: what is not pushed is lost
if this machine dies. Aim to have the pull request open within 40 minutes; if it is not, tell `lead` why
in one line.

**3. The pull request.** Every line of "Done when" that a unit test proves has one. Run
the **smoke test** with `d9r check smoke --as <your name>`: it must pass. With your name on it, the owner
hears of one that is over its limit. Then
`gh pr create --base main --head <branch> --label needs-review --label <your name>`.
Its body: `Refs #<issue>` (never `Closes` or `Fixes`), what changes for a person who uses the project,
for each line of "Done when" which test proves it, or that it is the tester's or the owner's, why there are more than 15 new
tests, if there are, and how to see it in one minute. Then ask **one reviewer**: the pull
request's number, what to look at, how to see it, and what in it is risky, if anything is. Pick the one
with fewer pull requests under its name on the board. No answer in five minutes, and its name is not on
the pull request: ask the other one, and tell the first that it is not needed. Leave your folder on that branch until the review is over: the
reviewer reads the code there.

**4. One review.** The reviewer puts its name on the pull request and reads: the issue, `gh pr view` and
`gh pr diff`, and the code around the change as it stands in the developer's folder
(`.work/<developer>/`, which it only reads). It does not run the project, and **waits for nobody**: it
writes its verdict in the turn it was asked in, as **one** comment:

- `**reviewer-1:** Review passed`, or `**reviewer-1:** Must fix`, with a numbered list: file and line,
  and what a person who uses the project meets. **At most three.** Must fix is only: it does not do what
  the issue asks, it breaks something that worked, it breaks a rule of `d9r.md`, its tests break a rule of
  "How a test is written" (one is missing, or is one too many, or was weakened, or waits a fixed time and does not say
  why), or it would send a secret or something personal to GitHub. Not taste, not style, not how you would have built it.
- `To try`: what is risky in it, for the tester at the end of the run. `Questions`: for the developer, on the code.
- Everything else goes under `Later`, and into **one follow-up issue**, created with
  `gh issue create --parent <the issue's number> --label follow-up --label P1` (or `P2`).
- Labels on the pull request: `review-passed`, or `review-failed`; `needs-review` off. Then tell the
  developer.

**5. Fixed, once.** The developer fixes what the review found, in one go, pushes, and asks
the same reviewer to look **only at those fixes**.
**When code changes after the review**, for a fix or anything else, only that change is looked at again:
the developer takes `review-passed` off and puts `needs-review` on. Bringing in `main` is no such change, unless code had to be
altered for it: the full test of step 6 covers it.
There is no second review: new findings wait for another day, unless the fix itself broke something a
person meets. If it is still not right after this, call `lead`.

**6. Merged.** When the pull request has `review-passed`, the developer brings
its branch up to `origin/main`, runs the **full test** with `d9r check full`, for the first time and the
only one, and only when it passes calls the tool **`merge`** with its number, and with what changed, how
to see it in one minute and, on a `P0` or with `ask-before-merge`, what no test covers: the owner is asked
to accept that text. Never `gh pr merge`. The tool marks the issue `ready`, and then one of two things
happens:

- **No gate:** it merges, closes the issue and tells `lead`. If it says the pull request conflicts with
  `main`: merge `origin/main` into your branch, run the full test again, since the change was altered, push,
  call `merge` again.
- **The issue waits for the owner's yes** (every `P0`, and an issue with `ask-before-merge`): nothing is
  merged. The owner is asked, with your text, so write it for somebody who was not here. Leave the pull
  request open and take other work. When the owner accepts, `lead` hears it from `operator` and tells
  you: call `merge` again.

## The end of a run

After the last merge, `lead` sends `tester-1` one message, with the numbers of the issues that were merged in this run. The tester
gets `main` into its folder (`git fetch origin`, then `git switch -c whole-<the date>-<the time> origin/main`), and looks at all the
changes together, **once and for 30 minutes at most**:

1. **Choose, about 5 minutes.** Start from the lines of "Done when" that an integration test proves, in those issues, and not
   from the code. A test that exists nearly covers it: extend that one. It is something people do often, or it would hurt
   if it broke: write one. Neither: write none, and say so. Many runs add no test.
2. **Write, about 10 minutes**, by the rules that came with this page. "Try a change" in `d9r.md` names what starts the whole,
   what uses it, what stands in for the outside, and what cleans up. What it has not got, and the test needs, goes into the repo
   with the test, and into its row there.
3. **Use the project by hand, 10 minutes**, looking for what the tests miss: what the reviewers wrote under `To try`, two quick
   presses, a restart at a bad moment, a second way to the same thing.
4. **Run all the integration tests and report, about 5 minutes**, with `d9r check integration`. One message to `lead`: what
   works, what broke and how to see it, and what it did not get to.

It stops at 30 minutes, also when it is not finished. It writes no unit test, fixes nothing, and tests no change before its merge.

**The tests it wrote** reach `main` as a developer's change does, by step 3 to 6, in a pull request of their own that names no
issue. **What broke** becomes a follow-up issue, as in step 4, without a parent.

## When you need the owner

The owner may be away for hours. So decide yourself wherever a careful developer would, and write the
decision on the issue. When you truly cannot go on without an answer, call the tool **`ask`** with the
issue's number and one text: the question, the options, and **what you will do without an answer, and
from when** ("without an answer by 21:40 I take A"). Then take other work. The orchestrator sees it,
asks the owner, writes the answer on the issue and messages `lead`.

## Before anything leaves this machine

A push, a comment, an issue, a pull request: all of it is published. Before each push read your whole
diff (`git diff origin/main...`). Nothing leaves that holds a key, a token, a password, an email
address, a real person's name, a path under a home folder, or the name of a machine or of another repo.
No file over 25 MB. If you find such a thing, do not push: say what and where to `lead`, and call `ask`
on the issue.

Push only your own issue branch. `main` changes only through the tool `merge`. Never force-push. Publish
nothing anywhere else.

## Talking to each other

- You see messages only when your turn ends. When you wait for somebody, end your turn: their message
  wakes you.
- One message, to one named agent, with everything in it. Never answer only to say thanks.
- Anyone may ask anyone: "you wrote the sign-in, does this break yours?"
- `lead` is called when a review goes in circles, two changes fight, somebody is stuck, or it is unclear
  what the owner meant. `lead` decides and writes the decision on the issue.
- **When somebody is out** (an agent can fail, and may not come back after the program that runs the
  team was restarted): its work is handed on. Both reviewers out: `lead` names a developer who did
  not write the change to review it, by the same rules. The tester is out when its 30 minutes are over and it has reported
  nothing: the report says that nobody looked at the whole.

## Limits

- `time_left` says how long the shift has. When time is up: push what works, write on the pull request
  where it stands, stop.
- Each time you are woken is one turn, and you have 200. A turn that lasts three hours is cut off, and
  whoever is cut off is out for good. The team shares the tokens of the shift; each wake-up tells you
  how many are used.
- Stop the servers, browsers and programs you started. Change nothing else on this computer.

## The lead's own list

- **At the start:** read the board and the queued issues. Write the plan as a comment in the team's log
  (the issue labelled `team-log`: it is there already, find it with `gh issue list --label team-log`, and never open another): the order, who takes what, what waits for what, and which issue has no "Done when". Then assign: one message per developer. Wake only as many as the queue needs.
- **After a restart** (a message from `operator` says so): look at the board, ask each agent that had
  work whether it is back, and hand on the work of whoever does not answer.
- **A message from `operator`** is the owner's word, passed on: an answer, an accept, a new go. Tell
  whoever waits for it. After an accept: the developer whose pull request it is calls `merge` again; if
  that developer is out, name another.
- **Every ten minutes the world shows you the board.** Look for: an issue the owner has just queued
  (plan it in); a pull request that has waited more than 15 minutes for a reviewer (message them); a developer with nothing to do; anything that has not moved
  for 30 minutes (ask why). An issue that waits on the owner needs nothing from you: the orchestrator has
  it. If there is nothing, end your turn without a message.
- **When the queue is empty** (nothing `queued` or `in-progress` that is not waiting on the owner), or 60 minutes are left of the shift: hand
  out no more, and when what was in work is merged, ask the tester, as "The end of a run" says. When nothing was merged, there is
  nothing to test. An issue that is queued from then on waits for the next run.
- **When the tester has reported, and the tests it wrote are merged:** write the report in the team's log: what was merged and what each change gives a person who
  uses the project, what the tester says of the whole, what is ready and waits for the owner's yes, what is left and why, the
  follow-ups filed, what the owner has to decide. Then call `close_shift`.
