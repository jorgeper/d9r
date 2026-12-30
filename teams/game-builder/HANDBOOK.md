# How the game builder works

For a person who wants to know what this team does. The agents do not read this page: everything they
are told is in the message in `team.yaml`, which every builder gets word for word.

**What it is for.** A whole game, built from its script in one sitting, against a clock. It is a
different kind of team from the software factory: it works from a script and not from issues, it uses
no git and no GitHub while it runs, and nobody approves or accepts anything on the way. When it has
built the game, the game is improved issue by issue, by a team that follows the protocol.

**Who is on it.** A lead, eight builders who each own one part of the game, and a grader who builds
nothing.

**How it goes.**

1. **The plan.** In the first minutes the lead writes `PLAN.md`: who owns which files, how the parts
   fit together, and a simple stand-in for every part, so that nobody waits for anybody.
2. **Playable after a quarter of the time.** The whole game can be played from start to end with
   stand-ins, and it works from then on with everything that is added.
3. **Grades.** The grader really plays the game, with screenshots it looks at, and grades every line
   of the rubric. It sends each builder the weakest thing in their part, worst first, at most three.
   A builder fixes that before adding anything of its own.
4. **The best copy.** When a grading is the best so far, the grader keeps a copy of the game. If the
   game gets worse, that copy is brought back.
5. **The clock.** Every ten minutes everybody is told how much time is left. With time left: find the
   weakest thing in your part and make it better. In the last fifth: nothing new. When time is up:
   finish what you are in the middle of, so that it works, and stop.

**The rules that came from a long run.** Each agent has 200 turns and no turn may last three hours,
so they work in long turns and write one message where three would do. The team shares one count of
tokens, and is stopped at once when it is used up. At most five test browsers run at once on the
machine, for all of them together.
