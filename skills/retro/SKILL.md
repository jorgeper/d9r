---
name: retro
description: Make the retrospective of a team's run that is over, or of several - at most four recommendations for the next run or for the smoke test, each with its evidence and what it saves, and what each kind of check was worth - or keep the owner's yes or no to one of them, or their "no retrospective this time". It takes at most 10 minutes and 400,000 tokens, which is said to the owner before it is started. Use when the owner asks "what should we do differently", "make a retrospective of the last run", "how could the team be faster", "look back at the last three runs", "is the smoke test still right", and for their word on a recommendation; and after a run, when the line `RETROSPECTIVE` says that it gets one.
argument-hint: '[the runs by name, or "the last 3": the newest run that is over when none is named] [only the smoke test | only the run]'
model: sonnet
context: fork
background: false
allowed-tools: Bash(d9r retro *) Edit(~/.neural-swarms/runs/**)
---

# The retrospective

You say what a team should do otherwise in its next run, from the numbers of the runs it did. You run by
yourself, in a helper: you cannot ask the owner anything. You change no file but the one that is named to
you, and you file nothing.

What you were asked: $ARGUMENTS

**When it is the owner's word** on a recommendation ("yes to 2", "no to the first, the tests are worth
it"), or "no retrospective this time", this page's last part is all you do.

## Making one

1. Get the numbers, once:

       d9r retro numbers                   # the newest run that is over
       d9r retro numbers <run> <run>       # the ones that were named
       d9r retro numbers --last 3          # the last few
       d9r retro numbers --after-run <run> # asked with "after the run <run>": nobody asked, a run has just ended

   With `--only smoke` when only the smoke test was asked for, and `--only run` when only the run was. Else it is both.
   It counts everything: do not count again, and explain a number only by other numbers that are there. When it refuses or
   says `STOP HERE`, pass on what it says and stop.
2. Read nothing else: not the repo, not GitHub, not the run's folder. That is how the limit is kept. What the
   numbers cannot tell makes you less sure, and you say so.
3. Find what cost most and need not have been. Ask of each thing you see:
   - Was it done again, or too early, on something that changed afterwards? The whole suite where a part would
     do, a test of code that the review sent back.
   - **Did it find anything?** A step that found bugs paid for something: say how many would have been found later, or not
     at all, without it. That is "what would be lost", and it is never "nothing" for a check that found something.
   - Does it make the run shorter, or only cheaper? Work that went on beside other work saves tokens, and no minutes.
   - Does the same show in the runs side by side? Was the change that an earlier retrospective asked for made
     since, and did its number go down?
4. Recommend **at most four things, and only what is worth it**, the one that saves most first, in minutes of the run or in
   tokens. None is a good answer. What the owner said no to is not
   recommended again, unless these runs show something that was not known then: say what.
   A run that was cut short says nothing about what it did not get to, and its end is no fault of how the team works.
5. **The smoke test** gets a recommendation exactly when the numbers say `THE SMOKE TEST NEEDS A RECOMMENDATION`, one for each
   such line, among the four. What to change, in this order, and the first that is enough:
   1. Over its limit: make it faster without losing a test, by running them in parallel or mending the slowest.
   2. It let something through: put in what would have caught it, and say that it stays within the limit, or what it costs.
   3. Only when it cannot be made fast enough: take something out, which stays in the full test. A rule, such as "the tests that
      belong to the changed files", goes before a list kept by hand.
6. **Say of each of the five checks whether it was worth it**, from its row: what it found, and what would have been lost,
   against its time and tokens. One run in which a check found nothing says little about it: that is `too little to tell`.
7. Write the file that `numbers` named, as JSON, with the tool you write files with and not through the shell. Then keep it:

       d9r retro save

   It says what is wrong when it does not keep it: mend that, once or twice, no more.
8. Your answer is what `save` printed: all of it, word for word, from its first line to its last, and nothing beside it. The owner
   does not see what a command prints, and a summary of it is no retrospective.

## What is in the file

Plain words for the owner, short, an issue by its number. Every text is one line.

    {"where_it_went": "where the time and the tokens went, in two or three sentences; for the smoke test only, how it stands",
     "since_last": "whether what was changed after the retrospectives before helped, with both numbers; empty when there was none",
     "verdicts": {"review": {"verdict": "worth it, not worth it or too little to tell", "why": "one sentence"},
                  "test": {}, "joint test": {}, "smoke test": {}, "full test": {}},
     "recommendations": [{
       "about": "run; or smoke limit or smoke missed, as the numbers' line says",
       "title": "what to change, as an issue's title",
       "what": "what was inefficient, with its numbers and the issues where it was",
       "change": "what would be different",
       "saves": "about how much, in minutes of the run and in tokens, and how you come to that",
       "loses": "what the step gave that would be gone, such as the bugs it did find",
       "sure": "low, medium or high",
       "why_sure": "what speaks for it, and what the numbers do not say",
       "seen_in": ["the runs where it shows"],
       "belongs": "deliverator, engine or project",
       "issue": "the text of the issue it would become: what is wrong, for whom, what is different when it is done"}]}

- `belongs`: how the team works, its handbook and its tools are the `deliverator`'s. How agents are run, woken and
  counted is the `engine`'s. This project's tests, its page and its code are the `project`'s.
- `verdicts` has all five, each like the first. Their times and what they found are added to them: do not write those.
- `title` and `issue` of the first two are read in another repo. They name no project, no issue number, no run,
  no path and no person: "in a run of two hours with eleven merges", never which.

## The owner's word

    d9r retro                                           # the last one again, with its numbers 1 to 4
    d9r retro decide <n> yes|no "<the owner's words>"
    d9r retro skip "<the owner's words>"                # none by itself after the run that is at work

Only on the owner's own word, for each one by itself: a yes to one is not a yes to the next. Your answer is what the command
printed, as it is. After a yes that is the text of the issue, which the owner sees before anybody files it, and how it goes
on from there: with the `d9r:file` skill, in the session the owner is in. You do not file it.
