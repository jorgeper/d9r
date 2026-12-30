---
name: close
description: Close an issue that will not be built, on the owner's word - it was folded into another issue, it is a duplicate, or it is not wanted. Use when the owner says "close 17, it is part of 19", "17 is a duplicate", "we are not doing that one". An issue whose change was merged is closed by the merge, not by this.
argument-hint: <issue number> [why, or the issue it is now part of]
---

# Close

What was asked: $ARGUMENTS. When the issue is named in words, find its number first (`d9r board`), and
say which one you took it to be.

    d9r close <number> --as <your name> --into <the issue it is now part of>
    d9r close <number> --as <your name> --body "<why it will not be built>"

Say what it said, with each issue by its title and number. What a model adds:

- **Folded into another:** before closing, check that nothing is lost. What the closed issue asks for
  must be in the other one, in its text or its "Done when". When it is not, say what is missing and
  ask the owner whether to add it. A "Done when" the owner approved is changed with the `d9r:grade`
  skill and nothing else.
- **It is being built, or ready:** the command refuses, because closing throws that work away. Say
  so, and ask. On the owner's yes: the same command with `--yes`.
- **The team is at work:** tell it: `d9r team tell "<which issue was closed, and why>"`.

Why this is a skill: a plain close on GitHub leaves the issue's labels on it, so the board would show
a closed issue as queued or in progress, and nothing would say why it was never built.

To open a closed issue again, use `gh issue reopen`: it comes back into the backlog, and no command
is needed for that.
