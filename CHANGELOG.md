# What changed

## Unreleased

## 0.12.0 - 2027-01-02

- **The rules about tests are nine, and they are the same in every project**: `protocol.md`, "The levels of test". Every agent of the
  software factory gets them, and no other page says them again. A project's page that says its own rules about tests can take them out.
- **A run of the software factory has no tester, unless you ask for one**, in words: "I want a tester this time". It then tries
  the whole once, after the last merge, by hand and with the integration tests. Without one the report says "Nobody tried this run
  by hand", with what the reviewers would try. There is no tester for a single issue any more, so a go asks and suggests nothing
  about one: `d9r tester`, its skill, and what `d9r go` took about a tester are gone. **Update the team of a project before its
  next run** ("Bring this project up to date"): an older copy asks for what is gone, could merge nothing, and is not started any more,
  also not with "start it anyway".
- **The software factory merges nothing before the full test passed** on exactly that code: its tool `merge` looks for a passed full
  test, or for a smoke test where the project's page has no full one, and merges nothing where the page names neither. A test that
  fails once and then passes does not stop a merge: it is noted in one issue, "Tests that fail now and then".
- **A run with a tester ends green.** A serious bug that the tester finds is fixed in the same run, once. When that does not help,
  the change is taken out of `main` again and its issue is back in the queue, with what was found. The fix of a `P0`, or of an issue
  you hold, waits for your yes like the change did; taking a change out does not. Small bugs go into one new
  issue that waits for your go. The report says whether the run ended green, and what to look at before you install.
- **"Done when" is short, and you see it before an issue is built.** Whoever files an issue writes it and shows it to you, in at most
  five lines that each say who proves it. An issue that has none gets one at your go. You can correct it, and nothing waits for that:
  only a `P0` still needs your yes. The team cannot start an issue without it, also one that was queued before this version.
- An issue says what it waits for, in a line `Waits for #12`, and you hear the lead's plan when a run starts. `d9r team watch` has two new
  lines for the orchestrator, `NO DONE WHEN` and `PLAN`, each with its own list of issues that it need not name again. An issue that
  needs you a second time is named a second time.
- **Any project can have integration tests**, which start the whole and use it as people do. Say "write integration tests" or "update
  the integration tests": the new skill `d9r:integration-tests` does it, with no team running. `d9r check integration` runs them. A
  project without them lacks nothing, and nothing asks for them.
- **A run that no tester tried has an overall score now**, and loses nothing for it. This is version 2 of the score's rules: scores of
  earlier runs cannot be compared with it.
- A developer's turn in the software factory is cut off after one hour, not three.
- For another program: the JSON documents are schema 2, since an issue has no `tester` any more. The timings and retrospectives of
  earlier runs can still be read.
- The Deliverator works on a Mac too, where there is no `python` but only `python3`. A project's tests and its team can go on saying
  `python`: `d9r` gives what it starts one that stands for `python3`, and no project has to change. Copilot CLI's status line is
  set with the name that the machine has. On Windows nothing is different.
- The page of a retrospective ends with how long it took to make, and whether that was within its limit of 10 minutes. Earlier ones
  say it too when they are shown again.
- After a run of a team the retrospective is only offered, in the last line of the report, with its limit. It is made when you say
  yes, and not before. A run too short to learn from, and a project whose page says `Retrospective after a run: no`, get no offer.
  "No retrospective this time" is no longer needed, and `d9r retro skip` is gone, as is `--after-run` of `d9r retro numbers`.
- `d9r team revive`, given again while the run is already being brought back, is refused before it ends anything. It used to end
  the program that was just coming back, and the run could then stay down. A run whose earlier revive died on the way can be
  brought back again.
- `d9r team stop`, given while a run is being brought back, stops it. It used to say that the run had ended already, or was itself
  ended without a word by a `d9r team revive` typed just before, and the team then came back and went on. When the run has not
  started within a minute, the stop says that it is not stopped, and what to do. A second `d9r team revive` typed together with
  the first always says why it did nothing.
- While `d9r team stop` is at work, nobody takes the team for one that died: the watcher waits and then says that it was stopped
  on request, `d9r team status` says that it is being stopped, and `d9r team revive` refuses to bring it back.
  `d9r team start` is refused until the stop is done: the stop could take away the folders of the new team. A watcher that sees the
  old run end leaves the folders of a new team alone too. Without a name, `d9r team revive` no longer brings back a run whose end
  the stop recorded a moment before, and `d9r team status` no longer offers it.
- For another program: a run in `d9r team status --json` has `being_stopped`, which tells a team that is being stopped from one that
  died.

## 0.11.0 - 2027-01-01

- The result of a smoke test or a full test is no longer lost when the tests print a lot. `d9r check` keeps a small record of each
  check in the git folder of the repo, which is never pushed, and the timings and the retrospective of a run read that: whether it
  passed, how long it took, on which code, and which tests failed. A check that was stopped before it ended is said to be cut off.
  Tests that an agent typed by hand are told from `d9r check`. A run from before this is counted from the agents' logs, as it was.

## 0.10.0 - 2027-01-01

- The retrospective of a run is one page now, and its first line is a score from 0 to 10, worked out by fixed rules. Under it: a
  scorecard, what you got and paid, what the tests got you, what held the run back, and what to change, fastest first. Ask "tell
  me more about 2", or use `d9r retro show --details`, for a recommendation in full. A run that no tester tried gets no overall
  score, and a retrospective from before this says "no score".
- "Build 13, then 14, one after the other" is kept as your order, with `d9r go 13 14 --in-a-row`, and `d9r go 14 --at-once` takes
  it back. The timings of a run tell how long an issue waited because of it, and it never counts against the team's score. A project
  that has the team `software-factory` gets the rule for it with `d9r team update`.
- For another program: `d9r retro show [run] --json` gives a retrospective with its score and all the numbers behind it, and an
  issue has `in_a_row`.

## 0.9.0 - 2027-01-01

- "Go on 38 and 43, no testers this time" is kept as your word, so the team cannot turn it over. It was sometimes kept only as
  the agent's suggestion. `d9r go` now takes what you said itself, with `--owner-said-no-tester` or `--owner-said-tester`. What
  an agent suggests is now `--suggest-tester` and `--suggest-no-tester`, in place of `--tester` and `--no-tester`.
- The timings of a run count a smoke test or a full test also when an agent ran it inside `cmd /c "..."` or with the path of
  `d9r` in a variable, as happens all the time on Windows. They no longer count one that only stands in a text. For an issue
  that was merged and whose full test could not be recognised, they and the retrospective say that it is not known, and no
  longer look as if it was not run. `d9r team timings <run>` counts an earlier run again.
- The timings of a run no longer say that an issue had no tester when it was tested in an earlier run. When GitHub did not
  answer, they say how to fill in what is missing, and a path in what went wrong is not kept. A run that you stop while
  something else watches it is no longer written down as one that died.
- The timings of a run say what the agents did while they worked, and how long: thinking, writing code, writing tests, running
  tests, trying the app, reading, GitHub and messages, and other. They say it for each agent, each issue and each round, with
  the single steps and the skills that were read, and the retrospective is given it. It is worked out from the commands, so
  it can be wrong. `d9r team timings <run>` adds it to an earlier run.
- After every run of a team you get its retrospective with the report, without asking. "No retrospective this time" stops it for
  one run, and the line `Retrospective after a run: no` on a project's page for good. Nothing is filed before your yes to it.
- The retrospective also judges the smoke test: its time against its limit, and what the full test caught after the smoke test had
  passed. You can ask for the smoke test only, or the run only. It always says what the review, the test, the joint test, the
  smoke test and the full test each cost and found, and whether that was worth it. `d9r check` now says which files it ran on
  and which tests failed, and a run from before this lacks those numbers.

## 0.8.0 - 2027-01-01

- "Bring this project up to date" and designing a team no longer say that the file of the team `software-factory` fails when
  nothing is wrong with it. They held it against the swarm engine's own limits, and now against those the team is started
  with. A file that is broken is still reported. Under it is `d9r team check`, which checks a team's file and starts nothing.
- The team `software-factory` has four developers in place of three, so a longer queue waits less. Its limits for a whole run
  stay as they are. A project that has the team gets this with `d9r team update`.
- In the team `software-factory` only a big or a risky change gets a tester, and one that you want tested. A small one goes from
  its review to the full test and the merge. When you say go, the answer says for each issue "tester" or "no tester" and why, and
  waits for nothing. "No tester for 9", with `d9r tester`, changes it until the merge. `d9r board` shows it, and whether it was
  your word. A change that outgrew a suggestion gets a tester and you are told; your own word stays. A project that has the
  team gets this with `d9r team update`; until then its team tests every change.
- What it takes to try a change is kept in the project's repo, once, and no longer made by every agent in every run. The
  project's page has a place, under "Try a change", for the command that starts a test copy, the one that cleans up after it,
  what the copy is kept apart from, the stand-ins and the script that drives the page, and `/d9r:setup` asks for them. In
  the team `software-factory` developers and testers use them, and a helper that was missing goes into the repo with the
  change. `d9r project` says that a page from before this is behind: "bring this project up to date", and what is not there
  yet is written "none yet". A project that has the team gets its part with `d9r team update`.
- `d9r team revive <run>` and `d9r team stop <run>` get to their end when the run is named: they ended themselves, and the
  terminal they were typed in, without a word. They still end what the dead run left behind, now also a PowerShell of it, and
  say how many programs that were. When a run cannot be brought back, `revive` says why.
- `d9r team status`, and its `--json`, show the tokens a team has really used, as the swarm engine's record has them. They showed
  far more, and the longer a run went on, the further off they were.
- A team is not started in a project that is behind the installed version: `d9r team start` refuses, and says whether it is
  the page, the team or both. You can have it started anyway, for that one run, when you say so. All else goes on working.
- "Bring this project up to date" is one thing to say, and brings up both the page and the team. What was changed in the project
  is kept, and you are asked only where your change and the new version meet. The orchestrator offers it when a session starts.
  Under it, `d9r project update` and `d9r team update` now bring what is new also into files that were changed here, and name the
  places where both changed; `--carried-over` records that those are settled, now for a team too.
- A team can look back at its runs. Ask "what should we do differently next time", for the last run, an earlier one or several
  together: a helper reads their timings and recommends four things at most, each with what was inefficient, what it saves,
  what would be lost and how sure it is. Your yes or no to each is kept, and the next one takes it into account. Nothing is
  filed or changed before you say so, and it never starts by itself. Skill `/d9r:retro`; `d9r retro` shows the last one again.
- `--carried-over`, for a project and for a team, records only what was settled. It is refused, and says what to run, when the
  update never named the places where both changed, or a newer version was installed after it did.
- A file of the project type that you took out of the project no longer comes back when the type changes it: `d9r project update`
  names it as a place where both changed, and it stays out until you say otherwise. A file that is new in the type still comes.
- A team that was copied on Windows is no longer called behind on a Mac or Linux, nor the other way round, so it is started on
  both. Nothing has to be done for the teams that projects have already.

## 0.7.0 - 2027-01-01

- Every run of a team keeps its timings, however it ended: each time an issue was built, reviewed, tested and merged, and for
  each issue and each agent when it was worked on and what it waited for. You get where the time went in a few lines when the
  team is done, and `d9r team timings` says it again, during a run, or for a run from before this. `README.md`, "The timings of a
  run", has what is in the file.
- The smoke test has a time limit, 30 seconds unless a project's page names another, and `d9r check` measures it: it runs a
  level of the project's tests, says how long it took, and warns. When an agent of a team ran it, the warning comes to you as
  an issue that waits on you. `protocol.md`, "The levels of test", says once what smoke and full are and when each is run.
- `d9r go` on an issue where an agent's question is still open says so: a go is no answer, and the question stays on your list.
- In the team `software-factory` the full test is run once for a change, by the developer, right before the merge. A project
  that has the team gets this with `d9r team update`.
- `d9r project` and `d9r team` say when a project's page or team is behind, and what brings it up to date, and the orchestrator
  passes it on. A page that was filled in is brought up to its type with the `d9r:project` skill, and
  `d9r project update --carried-over` records it.
- In the team `software-factory` the review comes first, and a tester is called only when it has passed. The developer
  shows on the pull request what was seen for each line of "Done when", the reviewer checks that it is there and waits for
  nobody, and the tester, in ten minutes at most, tries to break the change instead of going through the list again. Code
  that changes after its test is reviewed and tried again before the merge, and a bug that a tester found gets an
  automated test. A project that has the team gets this with `d9r team update`.
- In the team `software-factory`, when a tester drops out in the middle of a test, `lead` asks the other one and tells the
  developer, so that no pull request waits for nothing. A project that has the team gets this with `d9r team update`.

## 0.6.0 - 2026-12-31

- In the team `software-factory` a test stops at 15 minutes. Each line of "Done when" is tried once, by one tester, and a
  new "Done when" has about five. A line that was not tried does not hold up the merge: it is named on the pull request,
  and in what you are asked to accept. A project that has the team gets this with `d9r team update`.
- In the same team, a line that failed stays failed until it is tried again and holds, a full test that was not run is
  named, and a tester that drops out is replaced. In a project that had the team before, the team's own labels get
  today's descriptions when a shift starts, and keep the colours they have there.

## 0.5.3 - 2026-12-31

- The line under the prompt says for the Deliverator and for the engine the same three things: the version when it is exactly
  a release, `main` when it was what is on main when it was installed, else the commit. 🍕 is the Deliverator, 🐝 the engine.

## 0.5.2 - 2026-12-31

- The engine's commit is under the prompt only when what is installed is not exactly a release, with a `+` when the clone
  held changes that were not committed. An engine that an older d9r installed shows its version alone, or nothing when
  that was not recorded, until the next `d9r engine install`.

## 0.5.1 - 2026-12-31

- The Deliverator can be used in Copilot CLI as well as in Claude Code, with nothing to set up: the orchestrator, the
  thinker and every skill. A team's agents still run on Claude and Codex.
- `d9r where` says where the Deliverator is on this machine.
- `python tools/install.py` puts a version of a clone in use in both programs, says what is installed, and goes back.
- Both programs show under the prompt which Deliverator they run: Claude Code by itself, at the right end of the bottom
  line, and Copilot CLI in its status line, which `tools/install.py` sets, after the person's own.
- Both programs also show under the prompt which swarm engine is installed: its version, and the commit it came from. The
  version is there after the next `d9r engine install`; until then the commit alone.
- Running `d9r` from a clone no longer changes which Deliverator the teams at work use.

What came before is in the messages of the commits, up to the tag `v0.4.1`.
