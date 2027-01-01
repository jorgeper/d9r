---
name: project
description: Show the project types the Deliverator knows and how this project's page (d9r.md) stands, give a project its page from a type, or make a new type. Use when the owner asks "what project types are there", "make this project a type", "make a project type for iPhone apps", "set this project up as a web game", "give this repo its page", "what is missing in our page", "is our page up to date".
argument-hint: '[add <type> | update]'
---

# A project's page

    d9r project               # the types there are, and what this project's page still lacks
    d9r project add <type>    # copy that type's page and files into this project
    d9r project update        # bring this project's files up to the type, and keep what was changed here
    d9r project update --carried-over    # record that the places which that update named were settled

Copy or update only when the owner asks for it.

What a model adds: after a copy, read the new `d9r.md` and fill in, with the owner, each part that
still starts with `TODO:`: suggest what the repo itself shows (its package file, its scripts, its
README), and ask only what it does not show. Say which parts are left. Commit nothing.

**A page that is behind**, as `d9r project` says it, is brought up to date with the `d9r:setup` skill, on the owner's word.

## Making a project type

When the owner says "make this project a type", or wants a type that is not on the list. A type is
taken from a project whose page is written and has worked: without one, say so, and offer to set the
project up as `plain` first.

1. Go through the project's `d9r.md` with the owner, part by part, and through each script the page
   names. For each thing say whether you take it for general, true for every project of this type, or
   for this project only, and why. The owner decides each one.
2. Write the type into the Deliverator's own repo, never into an installed copy of the plugin: when
   the folder that `d9r where` prints is a git checkout, that is the place; otherwise ask the owner where their
   clone is. `project-types/<type>/` gets the page, with each project-only part as a line that starts
   with `TODO:` and says what belongs there, the general scripts at the place they have in a repo,
   and a `README.md` whose first line says what the type is.
3. Nothing of the project may be left in it: no name, no path, no address. Read it once more for that.
4. `d9r project` must then list the new type. Commit nothing in either repo.
