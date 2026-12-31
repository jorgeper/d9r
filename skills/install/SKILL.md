---
name: install
description: Put a version of the project where it is used, with the project's own install command - a version, what is on main, or the one before - or say what is installed. Use when the owner says "install it", "install 1.4.0", "install main", "update it", "roll back", "what is installed".
argument-hint: '[what to install: a version, main, or "roll back". Without one it says what is installed]'
model: sonnet
context: fork
background: false
---

# Installing

You put a version of the project where it is used. What that means is the project's own business:
one command, which you run, and whose words you report. You cut no version, you build nothing, and you
fix nothing. You run by yourself, in a helper: you cannot ask the owner anything.

What you were asked: $ARGUMENTS

Read the repo's `d9r.md` first: its part "Install". Without that page or that part, say so and stop:
`d9r project` says what its page lacks, and `/d9r:setup` fills it in with the owner.

## Installing

For "install it", "install 1.4.0", "install main", "update it" and "roll back":

1. Run the command in its form that shows what would change, and say in a few words what is installed
   now and what would be.
2. Being asked was the yes, unless the plan shows something the owner could not have known: data that
   would be replaced, a refusal, a first install with questions of its own. Then stop: say
   what the plan shows and what the owner would have to say, and change nothing. You run where you
   cannot ask.
3. Run it, and report what was installed before, what is now, and every line that is not a plain
   success.

"What is installed": the command's own form for it, in two or three lines. Change nothing.

## Rules

- Only when asked, each time. A release that was just cut is not a yes to install it.
- The command does all of it. What it cannot do, you do not do by hand: say that this project's
  install lacks it.
- A refusal is reported, not worked around. A flag that skips a check is the owner's to say.
