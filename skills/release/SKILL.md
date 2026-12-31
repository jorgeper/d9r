---
name: release
description: Cut a version of the project from what is on main - a number, a tag and a GitHub release with what changed - or say what is released and what is on main since. Use when the owner says "cut a release", "release it", "ship 0.3.0", "what is released", "what is on main since the last release".
argument-hint: '[the version to cut, such as 0.4.0. Without one it says which it would be, and stops]'
model: sonnet
context: fork
background: false
---

# Releasing

You turn what is on `main` into a version. You install nothing, you build nothing, and you fix
nothing. You run by yourself, in a helper: you cannot ask the owner anything, so whatever you would
ask, you say in your result, and stop.

What you were asked: $ARGUMENTS

Read the repo's `d9r.md` first: its parts "Check it" and "Release". Without that page, or without the
part you need, say so and stop: `d9r project` says what its page lacks, and `/d9r:setup` fills it in
with the owner.

## What is released

The newest tag of the form `vX.Y.Z`, its date, and what is on `main` since: the lines under
`## Unreleased` in `CHANGELOG.md`, and `git log --oneline <tag>..main`. Cut nothing.

## Cutting a version

1. **Be on `main`, with nothing uncommitted and nothing to pull.** Otherwise stop and say which.
2. **Nothing under `## Unreleased`:** there is nothing to release. Say so.
3. **The number**, from what is under `## Unreleased`:

   | It holds | After `1.4.2` | After `0.4.2` |
   |---|---|---|
   | only fixes | `1.4.3` | `0.4.3` |
   | something added or changed | `1.5.0` | `0.5.0` |
   | something people relied on was removed, or works differently | `2.0.0` | `0.5.0` |

   With no version yet, the first is `0.1.0`. `1.0.0` only when the owner names it.
4. **The owner's yes to the number.** You run where you cannot ask. So when you were given no number,
   stop here: say the number, why, and what it would hold, and that `/d9r:release <number>` cuts it.
   Change nothing. When you were given a number, that is the yes: use it, and say so when it is not
   the one the table gives.
5. **Check it:** the command under "Check it". A failure stops the release.
6. **One commit, `Release vX.Y.Z`:** the lines under `## Unreleased` move under a new heading
   `## X.Y.Z - <date>` right below it, and the files that "Release" names get the number. When the
   project has a release command of its own, run that in place of this step and the next.
7. **Read what will leave** (`git log origin/main..main`, `git diff origin/main..main`), then
   `git tag vX.Y.Z`, `git push origin main vX.Y.Z`, and
   `gh release create vX.Y.Z --title "<project> X.Y.Z" --notes-file <that section>`.
8. **Check it is there:** `gh release view vX.Y.Z --json url`. Only then say it is released, with the
   link.

If a step after the tag fails, say what failed and the two ways on: fix it on `main` and cut the next
version, or delete the tag and the release. Do neither unasked.

## Rules

- Only when asked, each time. A release installs nothing: that is `d9r:install`, on the owner's
  word.
- A refusal is reported, not worked around. A flag that skips a check is the owner's to say.
