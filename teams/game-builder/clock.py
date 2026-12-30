"""A world with nothing in it but a clock. The agents get one tool, `time_left`.

  command: [python, clock.py, --minutes, 60]

Until the time is up the clock ticks, which keeps the run open even when every agent is asleep, and every
--nudge minutes it tells everyone how much is left, which wakes those who stopped early. Then it goes quiet:
whoever is still working finishes in peace, and the run ends when the last one is done. It stops nobody.
"""
import math
import threading
import time

from mcp import args, send, serve, show

began = time.time()


def options(parser):
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--nudge", type=float, default=10)


a = args(options)
TOOLS = [{
    "name": "time_left",
    "description": "How many minutes the team has left. Check it whenever you finish something.",
    "inputSchema": {"type": "object", "properties": {}},
}]


def left():
    return a.minutes - (time.time() - began) / 60


def advice(minutes):
    if minutes <= 0:
        return "Time is up. If you are in the middle of something, finish it so that it works. Don't start anything new. Then stop."
    text = f"{math.ceil(minutes)} of {a.minutes:g} minutes left. "
    if minutes <= a.minutes * 0.2:
        return text + "Nothing new now: go through the whole thing once more, fix what is broken, polish what is there."
    return text + "There is time for more: look at the work as it is now, find the weakest thing in your part, and make it better."


def call(caller, tool, arguments):
    return advice(left()), False


def tick():
    nudges = 1
    while left() > 0:
        show({"minutes_left": math.ceil(left())})   # the engine writes it down only when it changed
        if (time.time() - began) / 60 >= nudges * a.nudge:
            nudges += 1
            for agent in a.agents:
                send(agent, advice(left()))
        time.sleep(min(1, max(0.05, left() * 60)))
    show({"minutes_left": 0})


threading.Thread(target=tick, daemon=True).start()
serve("clock", TOOLS, call)
