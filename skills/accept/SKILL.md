---
name: accept
description: The owner's yes to a change that is ready, after trying it - the issue is marked accepted and may be merged. Use when the owner says "accept 7", "7 is good", "that works, merge it". Only ever on the owner's own word.
argument-hint: <issue number>
---

# Accept

The issue: $ARGUMENTS.

    d9r accept <number>

Say what it said. If it refuses, say why in its words: an issue that is not ready has nothing to
accept.

What a model adds: before it, when the owner has not tried the change yet, the last comment of the
issue says how to see it in one minute (`gh issue view <number> --comments`): offer that, and accept
nothing meanwhile. After it, say that the team merges it. Merge nothing yourself.
