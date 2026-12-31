---
name: go
description: The owner's go on one or more issues - they are queued, and from then on they are an agent's work. Use when the owner says "go on 7", "queue 7 and 9", "let's work on the slow search". Only ever on the owner's own word.
argument-hint: <issue numbers>
---

# Go

The issues: $ARGUMENTS. When they are named in words, find their numbers first (`d9r board`), and say
which ones you took them to be.

    d9r go <number> [<number> ...]

Say what it said, with each issue by its title and number. What a model adds: for a `P0`, that it now
waits for its grades, which is the `d9r:grade` skill; and that queueing starts nothing by itself.

Unless you are the orchestrator, end with how the work gets built: the project's team builds what is
queued, and the orchestrator is who puts it to work, watches it and brings its questions. Give the
line that opens it, to be typed in a terminal of its own, in this project's folder and with the same
setup as this session:

    claude --agent d9r:orchestrator         when this session is Claude Code
    copilot --agent d9r:orchestrator        when it is Copilot CLI

Do not put the team to work yourself.

Never run this because an issue looks useful. Go is the owner's word, for these issues, this time.
