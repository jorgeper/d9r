# How this project works

A Space Monkey app. `<app>` is the `name` in `package.json`; `<APP>` is the same in capitals.

## Run it
Needs Bun and Git. In a fresh copy of the repo: `bun install --frozen-lockfile`.

Never start it plainly from a copy you work in: without `<APP>_HOME` it uses the owner's real home
folder and real data. Start it beside the installed one, in a scratch folder of your own:

    <APP>_HOME=<scratch folder> bun src/main.ts setup
    <APP>_HOME=<scratch folder> <APP>_PORT=<a free port> bun src/main.ts serve --as you

The page is then at `http://127.0.0.1:<that port + 1>`, and Administration at `/admin`.
`bun src/main.ts web link` prints a sign-in link that holds for five minutes.

TODO: what this app needs beyond that to be of use: a sign-in to another service, credentials in its
home folder, data to load. Take the line out when it needs nothing.

## Check it
Four levels. What each is, who runs it when, its limit, and how a test is written: the Deliverator's `protocol.md`, "The levels
of test". `d9r check <level>` runs one, and with `--write` it writes the time here. Each prints clearly whether it passed.

| Level | Command | It takes |
|---|---|---|
| **Unit tests** | `bun run typecheck`, then `bun test <the test files nearest to the change>` | not measured yet |
| **Smoke test** | `bun test --parallel` | not measured yet |
| **Integration tests** | TODO | not measured yet |
| **Full test** | `bun run typecheck`, then `bun test --parallel`, then `bun run standard` | not measured yet |

How a test starts the whole, uses it and stands in for what is outside it is in "Try a change", below. A level this project has
not got yet is written "none yet": making it is an issue, and until then the next level down counts for it.

The smoke test is all the unit tests, with their files run in parallel. An integration test starts the app as its user does, with a
home folder and ports of its own, and uses only its page, its command or its API. These are in a folder of their own, and once
there are some, the smoke test names the folder of the others, so that it leaves them out. When the smoke test outgrows the limit, look first at the few
test files that take most of the time. Only when it is still over are tests picked: the smoke test is then
`bun test --parallel <the test files of the change>`, where a changed file brings the test file of its name, and the developer adds
those of anything else the change could affect. `bun test --parallel --changed=origin/main` finds them by following the
code, which helps little where most tests load the whole app.

TODO: the command of the integration tests.

The last command of the full test checks the app against the kit's standard, and says nothing when
nothing departs from it.

TODO: what this app checks besides: the page at a phone's width and a wide one, light and dark, or a
check script of its own. Take the line out when there is nothing.

## Try a change
| To try a change | Here |
|---|---|
| **Start a test copy** | TODO |
| **Clean up after it** | TODO |
| **Kept apart from** | the owner's real data, settings and backups, by `<APP>_HOME`. Not kept apart by that: the logins of whoever is signed in to the computer, which a program that the app starts, such as `gh` or `git`, still finds |
| **Stand-ins** | TODO |
| **Page driver** | TODO |

What each row holds: the Deliverator's `protocol.md`, "The test copy". What this project has not got yet is written
"none yet", and the first change that needs it brings it, into this repo.

TODO: the other rows. One command that does the two lines of "Run it" with a scratch folder, a free port and sample data, and
one that stops it and deletes the folder. How this app's logins are kept away, or which are not.

Until it has those commands: in the copy that holds the change, start it as "Run it" says, with a scratch folder as its home and a
free port, and open the page. Stop it when you are done, and delete the scratch folder.

Never `bun src/main.ts install` from a copy you work in: that replaces the code of the app the owner
uses every day, and runs on its real data. Only the owner asks for that, through "Install".

## Do not change
- `node_modules/spacemonkey` and `node_modules/tofu`: a change there is a change to the kit, which is
  made in the kit, released, and brought in by moving the version this app names.
- `api.json`: the tests write it. `SPACEMONKEY_API=write bun test` records an addition, and
  `SPACEMONKEY_API=break bun test` a break that is meant.
- A migration that has run anywhere: add a new one.
- Never add an install, update or deploy script of the app's own, a launcher, a scheduled task, a
  network setup or a theme choice: the kit has each of these, once, for every app.

TODO: this app's own rules: names and inputs that others rely on, tables that only grow. Take the line
out when there are none.

## Limits
- One server per home folder: a second `serve` on the same home says it is already running there.
- Both ports are open to this machine only. The first of the two is never published.
- Starting and stopping each wait up to 30 seconds.

TODO: what else must not run twice, or what this app keeps open that nothing else may open.

## Team
TODO: which of the project's teams, in `team/`, builds what is queued when the owner names none.

## Release
The version is in `package.json`, as the heading of its part in `CHANGELOG.md`, and as the tag
`vX.Y.Z`. There is no release command of the project's own, and nothing is built or attached.

TODO: any other file that holds the version number.

## Install
The app installs itself, with its own command, `<app>`, which is on the PATH once it is installed.
The first time, from the repo: `bun install`, then `bun src/main.ts install`.

| To | Run |
|---|---|
| install the newest version | `<app> install release` |
| install one version | `<app> install release X.Y.Z` |
| install what is on main | `<app> install main` (the main of the local repo, as committed: pull first) |
| show what would change, and change nothing | the same line with `--plan` |
| say what is installed now | `<app> about --json`; when it is stopped, `install.json` in its home folder |
| go back to what was installed before | `<app> rollback` (`--keep-data` for the code only) |
| start, stop | `<app> start`, `<app> stop`, `<app> restart` |

Its home folder is `.<app>` in the owner's home folder: the installed copy, the one before it, its
data, its settings, its backups and its logs. An install replaces the installed copy.

Three things an install does not decide, and the owner does, each with its own command:

- whether it starts when the owner signs in: `<app> startup on` or `off`;
- how its page is reached from other devices: `<app> network local`, `tailscale` or `dev-tunnel`. An
  exit code of 3 means the owner has to do something first: say what, and run it again after;
- whether a backup is made first: `--backup` or `--no-backup`.
