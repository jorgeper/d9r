---
name: priority
description: Change how much an issue matters - P0, P1 or P2. Use when the owner says "make 7 a P0", "this is more important", "that one can be a P2". Only ever on the owner's own word.
argument-hint: <issue number> <P0, P1 or P2>
---

# Priority

What was asked: $ARGUMENTS. When the issue is named in words, find its number first (`d9r board`), and
say which one you took it to be.

    d9r priority <number> <P0|P1|P2>

Say what it said, with the issue by its title and number. What a model adds: when it became a `P0`,
that nobody builds it before the owner has said yes to its "Done when" (the `d9r:grade` skill), and
that the owner tries the change before it is merged.

Never set a priority by a label, and never because an issue looks important: it is the owner's word.
