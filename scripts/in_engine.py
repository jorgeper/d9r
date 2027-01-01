"""Run by the swarm engine's own Python, for `d9r team`: what the engine has no command for.

  <the engine's python> in_engine.py <run id> stopped               record that the run was stopped
  <the engine's python> in_engine.py <run id> died ["<message>"]    record that its main process died, and
                                                                    resume it when there is a message for it

The engine resumes only a run that is recorded as ended, and a run whose main process was killed is
not. On Windows `neural-swarm stop` kills the main process too, and leaves the run listed as running.

Only agents that had already been woken are resumed; the ones still asleep stay asleep. The team's
clock starts again at its full time; the count of tokens does not.
"""
import json
import sqlite3
import sys

import neural_swarms.swarm as s

rid, ended, message = sys.argv[1], sys.argv[2], sys.argv[3:]
run = s.RUNS / rid
db = sqlite3.connect(run / "events.db", isolation_level=None)
if not s.run_finished(db):
    s.log(db, None, "run_done", stopped=True, outcome="stopped", ended=ended,
          note="the main process was gone; closed by d9r so that the run is ended, or can be resumed")
    print("recorded as ended")
db.close()
(run / "status.tmp").unlink(missing_ok=True)
(run / "harness.pid").unlink(missing_ok=True)   # a killed main process leaves its mark behind
if message:
    state = json.loads((run / "state.json").read_text(encoding="utf-8"))
    awake = [name for name, agent in state.get("agents", {}).items() if agent.get("session")]
    if not awake:
        sys.exit("No agent of this run has a saved session: put the team to work anew instead.")
    s.resume(rid, [(name, message[0]) for name in awake], sender="operator")
    print("resumed: " + ", ".join(awake))
