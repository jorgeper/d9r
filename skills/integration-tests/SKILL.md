---
name: integration-tests
description: Write this project's first integration tests with the owner, or bring the ones it has up to date with what changed, and run them all. Use when the owner says "write integration tests", "update the integration tests", "test the whole thing by a script". Only to run them as they are is the skill check.
---

# The integration tests, outside a team's run

It needs no team at work. What the owner said: $ARGUMENTS.

Read [`writing.md`](writing.md), beside this file, first: what an integration test is, how one is written and updated, and what a
failing one means. Then read `d9r.md`. A row for integration tests under "Check it" means that the project has some.

1. **Work on a branch of your own**, in a folder of its own, so that the owner's folder and a team at work are left alone:
   `git fetch origin`, then `git worktree add -b integration-tests-<date> <a folder outside the repo> origin/main`.
2. **The project has none:** list what people do with it, one line each, the most important first, and mark which of them you
   would test. Show the owner the list and wait for their yes, or for what they change in it. Then write those.
   **It has some:** bring them up to date, as `writing.md` says.
3. **Run them all**, and say what passed, and what you added, updated and removed.
   **The project itself is broken:** say what, and how to see it, and offer to file an issue, with the `d9r:file` skill. Leave the
   project as it is.
4. **Commit, push and merge only on the owner's word**, each by itself. Say which branch and folder the work is in until then, and
   take the folder away when it is merged.

You change only the integration tests, what they need to run, and their row in `d9r.md`.
