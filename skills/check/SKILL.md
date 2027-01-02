---
name: check
description: Run one level of this project's tests, the smoke test unless another is named, and say how long it took and whether the smoke test is within its time limit. Use when the owner asks "is the smoke test still fast", "how long do the tests take", "run the smoke test", "run the integration tests", "run the full test", "are our tests too slow".
argument-hint: '[unit <files> | smoke | integration | full] [--write]'
---

# The project's tests, run and timed

    d9r check                  # the smoke test
    d9r check integration      # when the project has some: writing them is the skill d9r:integration-tests
    d9r check full             # everything but the integration tests
    d9r check unit <files>     # the files go where the page's command leaves them open
    d9r check smoke --write    # also write the time into the project's page

Add `--write` only when the owner wants the page's times brought up to date. Add `--as <your name>` only when the owner is
not in this session: it puts a smoke test over its limit on the list of what waits on them.

What a model adds: say in a line or two whether it passed, how long it took, and the limit. When it failed, name the tests that
failed. **When it warns, the owner hears it first**, with what `protocol.md` in the folder that `d9r where` prints says to do
about it, "The levels of test", in its order. Change no test and no command by yourself.
