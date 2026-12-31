---
name: answer
description: Write the owner's word on an issue - an answer to something an agent asked there, or what the owner wants about how it is built - so that whoever works on it reads it. Use when the owner says "for 7, take option A", "tell it once per round", "no review for 13".
argument-hint: <issue number> <the answer>
---

# Answer

The issue and the answer: $ARGUMENTS.

1. Read the issue's last comments, so that the owner's word fits what was asked:
   `gh issue view <number> --comments`. When it answers a question and does not settle it, say what
   is still open, and write nothing yet.
2. Write the answer to a file, in the owner's meaning and close to their words. Read it: nothing
   personal, as the `d9r:file` skill says of an issue's text.
3. Post it:

       d9r answer <number> --as <your name> --body-file <file>

   `<your name>` is your agent's name (`orchestrator`), or in a session that is none of the
   Deliverator's agents the program's: `claude` or `copilot`.

Say that the answer is on the issue. An agent that asked and still runs is told by whoever started it.
