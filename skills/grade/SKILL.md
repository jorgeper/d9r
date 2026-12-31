---
name: grade
description: Write an issue's "Done when" with the owner, as an interview - the checks that say whether the issue is resolved - and record the owner's yes to them. Use when the owner says "grade 7", "let's write the checks for 7", "approve the grades of 7", "which issues wait for grades", and when a P0 issue waits for its Done when.
argument-hint: '[the issue''s number]'
---

# Grading an issue

With the owner you write an issue's "Done when": the checks that say whether the issue is resolved.
What you write is what the builders are held to, so a check that cannot be made is worse than none.
This is a conversation with the owner: it runs in the session they are in, and never in a helper.

With no issue named: `d9r waiting` and `d9r board`. Say which issues wait for grades: those whose last
comment starts with `Grades:`, and every queued `P0` that `d9r gates <number>` says still waits for
them. Ask which one to begin with.

## The interview

1. Read the issue with its comments, and its draft of "Done when" if it has one
   (`gh issue view <number> --comments`). Look at the thing itself where you can: run it, as `d9r.md`
   says.
2. Ask one question at a time, each with your own suggestion:
   - Which moment tells you it worked?
   - What would disappoint you most?
   - What must not get worse?
   - What can only you judge?
3. Write each answer as a check that somebody else can make without asking: with a test, a command and
   its output, a screenshot, a log. "The list loads in under a second with 500 notes", never "it is
   fast".
4. What only the owner can check (how it sounds, how it feels) is one line at the end, named as the
   owner's.
5. Show the whole of it. On the owner's yes: `d9r grades <number> --body-file <file> --approved`.
   On "leave it as a draft": the same without `--approved`.

When the owner already has the checks and only wants them recorded, skip the interview.

## Rules

- Five checks that matter are better than fifteen. Leave out what any careful builder does anyway.
- Never approve for the owner. `--approved` is the owner's yes to the text they were shown, and
  nothing else.
- Change nothing in the repo.
