# How this project works

The page of a project that is of no known type: every part is still to be written. A line that starts
with `TODO:` says what belongs there. Replace it, or take the whole part out when the project has no
such thing. `d9r project` lists the ones that are left.

## Run it
TODO: the command that starts it, and where it is then seen. What a fresh copy of the repo needs first.

## Check it
Three levels. Each is one command, and each prints clearly whether it passed.

| Level | Command | It takes | Who runs it, and when |
|---|---|---|---|
| **Unit tests** | TODO | seconds | the developer, all the time while building |
| **Smoke test**: does it still start | TODO | under half a minute | the developer, before asking for a review and after every fix |
| **Full test**: everything | TODO | a few minutes at most | the tester, and the developer again right before the merge |

Every change brings its own unit tests, and a fix brings a test that fails without it. What can only
be seen or heard needs none, and the developer says so on the pull request. Nobody weakens or removes
a test to make a change pass. A level this project has not got yet is written "none yet": making it is
an issue, and until then the next level down counts for it.

TODO: the three commands, and how long each takes on this machine.

## Try a change
TODO: how a person sees one change in a minute, without touching what they use every day.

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
