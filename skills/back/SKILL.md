---
name: back
description: Move an issue one step back, on the owner's word - send a change back after trying it ("no, that is not right"), stop the building of one ("stop work on 13"), or take a go back ("not this round"). Only ever on the owner's own word.
argument-hint: <issue number> [what is not right]
---

# Back

What was asked: $ARGUMENTS. When the issue is named in words, find its number first (`d9r board`), and
say which one you took it to be.

    d9r back <number> --as <your name> --body "<the owner's words>"
    d9r back <number> --as <your name> --to-backlog          all the way back, not one step

It moves the issue one step back from where it stands:

| It was | It becomes | The owner's words |
|---|---|---|
| ready | in progress, and the owner's yes to it is gone | needed: what is not right, as the owner said it |
| in progress | queued | welcome |
| queued | backlog | welcome |

Say what it said, with the issue by its title and number. What a model adds: put what the owner said
is wrong into words a developer can act on, without adding a wish of your own; and when the team is at
work, tell it: `d9r team tell "<what the owner said, and on which issue>"`.

Why this is a skill: it changes where an issue stands, so the labels and the owner's yes must change
with it, and the owner's words must be on the issue.
