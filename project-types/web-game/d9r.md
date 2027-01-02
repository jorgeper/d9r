# How this project works

A game that runs in the browser, straight from this repo.

## Run it
Needs Node 20 or newer, and a desktop browser. In a fresh copy of the repo: `npm install`.

    npm start

It prints the address, by default `http://localhost:5173`. There is no build step: a change is seen
on the next reload. In a copy you work in, start it on a port of your own, `PORT=<a free port> npm start`,
so that it does not meet the one the owner is playing.

TODO: what the address takes to get somewhere fast: how to skip the title, start at a level, pin the
camera, fix the seed.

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

For a game the unit tests cover its logic without a browser, and the smoke test is all of them. An integration test opens the
game in a hidden browser and does one thing a player does, with the keys, the mouse or the touch a player has; any error on the
page is a failure. None of them needs to play a whole game. To make them faster, before any test is left out: the unit tests'
files in parallel (`node --test` does it by itself), one browser kept open for all the integration tests, and the game's own clock
moved on by the test. If the unit tests are still over the limit, the smoke test runs the test files named after the files that changed.

TODO: the four commands.

## Try a change
| To try a change | Here |
|---|---|
| **Start a test copy** | TODO |
| **Clean up after it** | TODO |
| **Kept apart from** | the game the owner is playing, by a port of its own: a browser keeps what a page saves for each port by itself |
| **Stand-ins** | TODO |
| **Page driver** | TODO |

What each row holds: the Deliverator's `protocol.md`, "The test copy". What this project has not got yet is written
"none yet", and the first change that needs it brings it, into this repo.

Start the copy that holds the change on a port of its own, as "Run it" says, and play the part that
changed. Look at it: a game that starts is not a game that works. Close the browser and stop the
server when you are done.

TODO: the other rows, and whether the game uses a login or a service that a test copy would share. How to see one change
in a minute without playing through: the script that takes a picture of a
given place, the one that plays a whole game by itself, and what cannot be judged that way (sound, the
feel of the controls) and is the owner's to judge.

## Do not change
TODO: what is the owner's: the script or design the game follows, the art direction, bought or made
models and sounds, the grades. And who owns which part of the code, when the parts have owners.

## Limits
A test browser draws with the graphics card and holds a lot of memory. Agents that each start their
own run a machine out of both.

- Start a test browser only through the project's own helper, and always close it, also when the
  test fails. Leave no browser and no server running when your turn ends.
- Keep a test under a minute: step the game forward in code, never wait in real time.
- No sound through the speakers.

TODO: how many test browsers this machine takes at once, for everybody together, and the name of the
helper that counts them.

## Team
TODO: which of the project's teams, in `team/`, builds what is queued when the owner names none.

## Release
The version is in `package.json`, as the heading of its part in `CHANGELOG.md`, and as the tag
`vX.Y.Z`. Nothing is built.

TODO: where a version is published for others to play, when it is, and the command that does it.

## Install
To install a game on this machine is to have that version in a folder of its own and to start it.

TODO: the one command, and how to ask it for each of these. Until the project has one, say that it has
none: the owner plays what is in the repo with `git pull`, then `npm start`.
- install a version, or what is on main
- show what would change, and change nothing
- say what is installed now
- go back to what was installed before
