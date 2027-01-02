# How this project works

An app for Windows and the Mac, built with Tauri 2: Rust underneath, a web page as its face.

## Run it
Needs Rust, and the tools Tauri needs on each system. Windows: the MSVC build tools, the Windows SDK
and WebView2. Mac: the Xcode command line tools.

TODO: the package manager and its install line for a fresh copy (`bun install --frozen-lockfile`, or
`npm ci`), the line that starts the app from the repo on Windows and on the Mac, what else must be on
the machine, and where the app is then seen: a window, the tray, the menu bar.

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

The smoke test is the unit tests of both sides, without the release build: that alone is over the limit. An integration test starts
the app under an identifier of its own, as below, and uses its window as a person does. To make the unit tests faster, before any test is
left out: the page's test files in parallel (`bun test --parallel`; Vitest and Jest do it by themselves), and for the Rust side
`cargo nextest run`, which runs the tests of all its crates at once, where `cargo test` takes one test program after the other.
If it is still over the limit, the smoke test is the tests around the change: `cargo test -p <the crate that changed>`, and the
page's test files by name.

TODO: the four commands, in order where one needs another. Say what must
not run at the same time as a check.

## Try a change
| To try a change | Here |
|---|---|
| **Start a test copy** | TODO |
| **Clean up after it** | TODO |
| **Kept apart from** | the settings and data of the installed app, by an identifier of its own, as below. Not kept apart by that: logins that the system keeps for the user, in its keychain or credential store |
| **Stand-ins** | TODO |
| **Page driver** | TODO |

What each row holds: the Deliverator's `protocol.md`, "The test copy". What this project has not got yet is written
"none yet", and the first change that needs it brings it, into this repo.

A copy built from the repo is the same app as the installed one: it shares its settings and its data,
and where the app allows only one running copy, it hands over to the installed one and exits. So a
change is tried under another identifier, which gives it a data folder of its own:

    TAURI_CONFIG='{"identifier":"com.example.<app>.try"}' <the line that builds or runs the app>

TODO: the other rows: a command that starts such a copy with sample data, and one that stops it and deletes its data folder. The
whole line for this app on Windows and on the Mac, and how a person reaches the part that
changed. If this app cannot be run beside the installed one, say so, and say what a try touches.

## Do not change
- `node_modules/`, `target/`, `gen/`, and the lock files by hand.
- What is generated: change its source and run the command that makes it.

TODO: which files and folders are generated here, and the command for each (the page's bundled parts,
the icons, the notices of other people's licences). And what is the owner's: specifications, existing
tests that may not be weakened.

## Limits
A release build is heavy: one at a time on a machine, and never beside the check.

TODO: whether only one copy of the app can run, the ports its development server and its tests take,
and any command that deletes the app's settings or data.

## Team
TODO: which of the project's teams, in `team/`, builds what is queued when the owner names none.

## Release
The tag is `v<version>`. Pushing it starts the release workflow on GitHub, which checks the tag against
the version in the files, builds the Windows installer and the Mac disk image on GitHub's own
machines, and attaches them to a GitHub release. Nothing is built on this machine for a release. The
Windows installer is not signed; the Mac app is signed ad hoc and not notarized.

TODO: every file that holds the version number, and the command that moves them all, when there is
one. Whether a suffix such as `-alpha.3` is in the files or in the tag only. Whether the release is
published at once or left as a draft for the owner to publish. Where the notes come from: the
project's `CHANGELOG.md`, or GitHub's own list. What is done after the push: watching the workflow,
trying the installer.

## Install
A version is installed from its GitHub release: download the file for this system, and

- Windows: run the `setup.exe`;
- Mac: drag the app to Applications, then `xattr -dr com.apple.quarantine "/Applications/<App>.app"`,
  because it is not notarized.

Its data is kept under the app's identifier, in the user's application data folder, and an install
leaves it alone.

TODO: the one command, and how to ask it for each of these. Until the project has one, say which of
them have no command:
- install a version, or what is on main
- show what would change, and change nothing
- say what is installed now
- go back to what was installed before
