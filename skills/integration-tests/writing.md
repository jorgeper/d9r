# How integration tests are written and updated

For the team's tester, and for the skill `d9r:integration-tests`. The rules about tests are in `protocol.md`, "The levels of
test", and hold here too.

**What one is.** It starts the whole project in its test copy, as "Try a change" in `d9r.md` says, and uses it the way a person
or another program does: it opens the page, types the command, reads what comes out. Only what is outside the project is played
by a stand-in. One test for each thing that people do with the project, from its start to what they get from it.

**Which first.** What people do most, then what hurts most when it breaks.

**Where they are.** In a folder of their own, in the language and with the test tools that the project has already, run by one
command that works on every system the project runs on. The full test must not run them: look at how its command finds tests, and
leave this folder out.

**The row in `d9r.md`.** Whoever writes the first one adds it to the table under "Check it". The time is written by
`d9r check integration --write`:

    | **Integration tests** | `<the command>` | not measured yet |

**Bringing them up to date.** Find the last commit that touched them, `git log -1 --format=%H -- <their folder>`, and read what
changed in the project since. Then, for what people do with it:

- it is new: add a test;
- it works differently on purpose: update its test;
- it is gone: remove its test.

**Run them all** with `d9r check integration`. Of each one that fails, look at the project itself and say which it is:

- **The project is broken:** the test stays as it is, and what is broken is told, with how to see it.
- **The test is out of date:** the test is updated.
