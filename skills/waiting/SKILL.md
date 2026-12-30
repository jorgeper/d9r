---
name: waiting
description: Say what waits on the owner - the open issues that need them, in this repo or in all of their repos, each with the question, the grades to approve or the change to accept. Use when the owner asks "what waits on me", "what needs me", "what needs my attention", "anything for me".
---

# What waits on the owner

    d9r waiting --full                 # this repo
    d9r waiting --full --everywhere    # every repo of theirs

"What waits on me" inside a repo is that repo; "everywhere", "in all my repos", or asked outside a
repo, is all of them. Change nothing.

What a model adds: say it in plain words, the oldest first, each issue by its title and number. The
first line of what is asked says which of the owner's primitives it waits for:

- `Question:` the question, its options, and what happens without an answer, and from when. The
  owner's reply is written with the `d9r:answer` skill.
- `Grades:` its "Done when" waits for a yes. That conversation is the `d9r:grade` skill.
- `Accept:` a change is ready to be tried: what changed, and how to see it in one minute. The owner's
  yes is the `d9r:accept` skill.
