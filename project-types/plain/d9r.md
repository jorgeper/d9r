# How this project works

The page of a project that is of no known type: every part is still to be written. A line that starts
with `TODO:` says what belongs there. Replace it, or take the whole part out when the project has no
such thing. `d9r project` lists the ones that are left.

## Run it
TODO: the command that starts it, and where it is then seen. What a fresh copy of the repo needs first.

## Check it
Four levels. What each is, who runs it when, its limit, and how a test is written: the Deliverator's `protocol.md`, "The levels
of test". `d9r check <level>` runs one, and with `--write` it writes the time here. Each prints clearly whether it passed.

| Level | Command | It takes |
|---|---|---|
| **Unit tests** | TODO | not measured yet |
| **Smoke test** | TODO | not measured yet |
| **Integration tests** | TODO | not measured yet |
| **Full test** | TODO | not measured yet |

How a test starts the whole, uses it and stands in for what is outside it is in "Try a change", below. A level this project has
not got yet is written "none yet": making it is an issue, and until then the next level down counts for it.

TODO: the four commands, and who the user is that an integration test plays: a person at a page or a command, or a program that calls
it. How the unit tests are made faster when they are over the limit: the option that runs the test
files in parallel. And only when it is still over: how the tests around a change are picked.

## Try a change
| To try a change | Here |
|---|---|
| **Start a test copy** | TODO |
| **Clean up after it** | TODO |
| **Kept apart from** | TODO |
| **Stand-ins** | TODO |
| **Page driver** | TODO |

What each row holds: the Deliverator's `protocol.md`, "The test copy". What this project has not got yet is written
"none yet", and the first change that needs it brings it, into this repo.

TODO: the five rows, and how a person sees one change in a minute, without touching what they use every day.

## Do not change
TODO: the files and folders that are the owner's: nobody edits them without being asked.

## Limits
TODO: what this machine cannot take: how many browsers at once, how much memory, what must not run twice.

## Team
TODO: which of the project's teams, in `team/`, builds what is queued when the owner names none.

## Release
TODO: where the version is kept (which files hold the number), and the project's own release command
when it has one.

## Install
TODO: one command, and how to ask it for each of these. Say which of them it cannot do.
- install a version, or what is on main
- show what would change, and change nothing
- say what is installed now
- go back to what was installed before
