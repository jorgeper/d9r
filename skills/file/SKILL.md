---
name: file
description: File an issue in this repo's backlog, the Deliverator's way - a title, a priority (P0, P1 or P2) and a text somebody else can work from. Use when the person says "file an issue for ...", "put that in the backlog", or mentions in passing something that should not be lost.
---

# Filing an issue

An issue that is filed is backlog: nobody's work until the owner says go.

1. **The title** says what is wrong or missing, in the words of a person who uses the project.
2. **The priority.** One the person named, or one you suggest and say: `P0` must be done first, `P1`
   very important, `P2` fit and finish.
3. **The text**, for somebody who was not in this conversation: what is wrong or missing, for whom, how
   to see it. Leave out how to build it, unless the person decided that. When another issue must be merged first, one line says so:
   `Waits for #12`. The last part is its **"Done when"**, by the rules of that name in `protocol.md`, in the folder that
   `d9r where` prints. Write it all to a file.
4. **Read it before it leaves this machine.** No key, token, password, email address, real person's
   name, path under a home folder, or name of a machine or of a private repo. What the person told
   you in conversation is not for GitHub unless they say so.
5. **File it**, in the repo it belongs to:

       d9r file "<title>" --priority <P> --body-file <file>

   What a model adds is steps 1 to 4. The command alone files whatever it is given.

6. **Say** the issue by its title and number, with its link, and that it waits for the owner's go. Show its "Done when" and what it
   waits for, and ask, in one question, whether to correct either. Wait for no answer: go on with what you were doing, and do not
   start work on the issue. A correction goes into the issue with `d9r grades <number> --body-file <file>`, or for the
   line `Waits for` with `gh issue edit`.
