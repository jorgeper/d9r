---
name: go
description: The owner's go on one or more issues - they are queued, and from then on they are an agent's work - and their order to build some of them in a row. Use when the owner says "go on 7", "queue 7 and 9", "let's work on the slow search", "go, use your judgement", "7, then 9, one after the other", "9 need not wait any more". Only ever on the owner's own word.
argument-hint: <issue numbers> [no tester for ..., or use your judgement] [in a row]
---

# Go

The issues: $ARGUMENTS. When they are named in words, find their numbers first (`d9r board`), and say
which ones you took them to be.

**What the owner said about a tester, for one issue or for all, goes into the go as their word**: `--owner-said-no-tester`
or `--owner-said-tester`, with the numbers of the issues it was said of. Only what they said themselves, never your own view.

**For every other issue, suggest whether its change gets a tester.** Be quick: read its title, text and labels
(`gh issue view <number> --json title,body,labels`), no code, and start no agent. What is big and what is risky
is in the handbook of the project's team, `team/<name>/HANDBOOK.md`, "Which changes get a tester". A change that
sounds big or risky gets one, and so does one you cannot tell. When there is no such part, suggest nothing.

All of it in one call. Here the owner said "no tester for 12", and nothing of the other two:

    d9r go 7 9 12 --owner-said-no-tester 12 --suggest-tester "7: it changes how people sign in" --suggest-no-tester "9: only the text of one page"

**Only when the owner said that they are built one after the other** ("in a row", "9 after 7"), add `--in-a-row`, with the
numbers in the order they named. Name also the one that is in work already: it stays in work. The
order holds the later ones up, so never add it on your own view. "9 need not wait any more" is `d9r go 9 --at-once`.

Say what it said, with each issue by its title and number, "tester" or "no tester", and the reason in a few words. Of a
suggestion, say that a few words change it ("no tester for 7"), and **ask nothing and wait for nothing**. When the
owner left it to you ("use your judgement"), the whole answer is one line.

What a model also adds: for a `P0`, that it now waits for its grades, which is the `d9r:grade` skill; and that
queueing starts nothing by itself.

Unless you are the orchestrator, end with how the work gets built: the project's team builds what is
queued, and the orchestrator is who puts it to work, watches it and brings its questions. Give the
line that opens it, to be typed in a terminal of its own, in this project's folder and with the same
setup as this session:

    claude --agent d9r:orchestrator         when this session is Claude Code
    copilot --agent d9r:orchestrator        when it is Copilot CLI

Do not put the team to work yourself.

Never run this because an issue looks useful. Go is the owner's word, for these issues, this time.
