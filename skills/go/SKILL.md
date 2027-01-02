---
name: go
description: The owner's go on one or more issues - they are queued, and from then on they are an agent's work - and their order to build some of them in a row. Use when the owner says "go on 7", "queue 7 and 9", "let's work on the slow search", "go, use your judgement", "7, then 9, one after the other", "9 need not wait any more". Only ever on the owner's own word.
argument-hint: <issue numbers> [in a row]
---

# Go

The issues: $ARGUMENTS. When they are named in words, find their numbers first (`d9r board`), and say
which ones you took them to be.

    d9r go 7 9 12

**Only when the owner said that they are built one after the other** ("in a row", "9 after 7"), add `--in-a-row`, with the
numbers in the order they named. Name also the one that is in work already: it stays in work. The
order holds the later ones up, so never add it on your own view. "9 need not wait any more" is `d9r go 9 --at-once`.

**When it says that an issue has no "Done when"**, write one: read the issue with its comments, and the part "Done when" of
`protocol.md`, in the folder that `d9r where` prints. Record it with `d9r grades <number> --body-file <file>`.

Say what the command said, with each issue by its title and number. When the
owner left it to you ("use your judgement"), that is one line. Under it, show each "Done when" that you wrote, all on one screen, and ask
whether to correct any. Wait for no answer.

What a model also adds: for a `P0`, its "Done when", and that nobody builds it before they say yes to that text. Their yes is recorded by
the `d9r:grade` skill. And that queueing starts nothing by itself.

Unless you are the orchestrator, end with how the work gets built: the project's team builds what is
queued, and the orchestrator is who puts it to work, watches it and brings its questions. Give the
line that opens it, to be typed in a terminal of its own, in this project's folder and with the same
setup as this session:

    claude --agent d9r:orchestrator         when this session is Claude Code
    copilot --agent d9r:orchestrator        when it is Copilot CLI

Do not put the team to work yourself.

Never run this because an issue looks useful. Go is the owner's word, for these issues, this time.
