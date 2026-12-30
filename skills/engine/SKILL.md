---
name: engine
description: Say what version of the swarm engine (neural-swarm) is installed on this machine and where it came from, or install it again from its source. Use when the owner asks "what engine is installed", "is the engine up to date", "install the engine", "update the engine", "put my engine changes in use".
---

# The swarm engine on this machine

    d9r engine                            # what is installed, from where, and whether the clone has moved on
    d9r engine install                    # install again, from the source used last
    d9r engine install --from <source>    # the first time, or from another folder or git address

Run the first for a question. Run an install only when the owner asks for one: it replaces what every
project on this machine uses.

What a model adds: say the result in two or three plain lines, with what was installed before and
what is now. Say it when what was installed is in no commit, and when a new terminal is needed before
the command is found. A team that is at work keeps the engine it started with.
