"""For the trials by hand: end a program with all that it started, as when somebody closes its terminal."""
import contextlib
import os
import signal
import subprocess


def end_all(its):
    """its: a Popen that was made with start_new_session=True, which Windows does without."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(its.pid)], capture_output=True)
    else:
        with contextlib.suppress(ProcessLookupError, PermissionError):      # all of them had ended: a Mac says it either way
            os.killpg(its.pid, signal.SIGKILL)
