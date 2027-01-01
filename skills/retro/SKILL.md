---
name: retro
description: Make the retrospective of a team's run that is over, or of several - at most four recommendations for the next run, each with its evidence and what it saves - or keep the owner's yes or no to one of them. It takes at most 10 minutes and 400,000 tokens, which is said to the owner before it is started. Use when the owner asks "what should we do differently", "make a retrospective of the last run", "how could the team be faster", "look back at the last three runs", and for their word on a recommendation. Only ever when the owner asks, never by itself after a run.
argument-hint: '[the runs by name, or "the last 3": the newest run that is over when none is named]'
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

**When it is the owner's word on a recommendation** ("yes to 2", "no to the first, the tests are worth
it"), this page's last part is all you do.

## Making one

1. Get the numbers, once:

       d9r retro numbers                   # the newest run that is over
       d9r retro numbers <run> <run>       # the ones that were named
       d9r retro numbers --last 3          # the last few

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
5. Write the file that `numbers` named, as JSON, with the tool you write files with and not through the shell. Then keep it:

       d9r retro save

   It says what is wrong when it does not keep it: mend that, once or twice, no more.
6. Your answer is what `save` printed, as it is, and nothing beside it.

## What is in the file

Plain words for the owner, short, an issue by its number. Every text is one line.

    {"where_it_went": "where the time and the tokens went, in two or three sentences",
     "since_last": "whether what was changed after the retrospectives before helped, with both numbers; empty when there was none",
     "recommendations": [{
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
- `title` and `issue` of the first two are read in another repo. They name no project, no issue number, no run,
  no path and no person: "in a run of two hours with eleven merges", never which.

## The owner's word on one

    d9r retro                                           # the last one again, with its numbers 1 to 4
    d9r retro decide <n> yes|no "<the owner's words>"

Only on the owner's own word, for each one by itself: a yes to one is not a yes to the next. Your answer is what the command
printed, as it is. After a yes that is the text of the issue, which the owner sees before anybody files it, and how it goes
on from there: with the `d9r:file` skill, in the session the owner is in. You do not file it.
