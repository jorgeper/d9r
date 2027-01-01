---
name: tester
description: Say whether an issue's change gets a tester before it is merged, by the owner's word. Use when the owner says "no tester for 9", "test 7 too", "test them all", "none of these needs a tester". Only ever on the owner's own word.
argument-hint: <issue numbers> [no tester]
---

# Tester

What was asked: $ARGUMENTS. When the issues are named in words, or as "all of them", find their numbers first
(`d9r board`), and say which ones you took them to be.

    d9r tester <number> [<number> ...]          these get a tester
    d9r tester <number> [<number> ...] --off    these get none

Say what it said, with each issue by its title and number. From now on this is the owner's word: the team goes by it
whatever the change becomes, and only the owner changes it, until the change is merged.

Said together with a go, it is the `d9r:go` skill's, which records both in one call. What an agent thinks of a tester is a
suggestion, which that skill makes too. Never run this for one.
