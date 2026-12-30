---
name: hold
description: Make one issue wait for the owner's yes before its change is merged, whatever its priority. Use when the owner says "ask me before 7 is merged", "I want to try that one first", "hold 7".
argument-hint: <issue number>
---

# Hold

The issue: $ARGUMENTS.

    d9r hold <number>
    d9r hold <number> --off     to take the hold off again, on the owner's word

Say what it said. From now on the issue's change is merged only after the owner's accept (the
`d9r:accept` skill).
