"""`python` on a machine that has only `python3`, as a Mac does. The pages and the teams of projects say `python`, which
is the name that Windows has too. d9r gives what it starts a small `python` of its own, last on the PATH: one that is there
already, or comes first later, such as a virtual environment's, is the one that is used. Nothing else on the machine sees it.
"""
import os
import pathlib
import shutil

FOLDER = pathlib.Path.home() / ".d9r" / "python"      # not in the plugin's folder, which goes away with the next version
SCRIPT = '#!/bin/sh\nexec python3 "$@"\n'


def on_path(folder=FOLDER):
    """Make `python` something that can be started, by this program and by all that it starts."""
    if os.name == "nt" or shutil.which("python") or not shutil.which("python3"):
        return
    file = folder / "python"
    try:
        if not (file.is_file() and os.access(file, os.X_OK) and file.read_text(encoding="utf-8") == SCRIPT):
            folder.mkdir(parents=True, exist_ok=True)
            new = folder / f".python.{os.getpid()}"      # whole at once: another d9r may start it just now
            new.write_text(SCRIPT, encoding="utf-8")
            new.chmod(0o755)
            new.replace(file)
    except OSError:
        return
    os.environ["PATH"] = os.pathsep.join(filter(None, [os.environ.get("PATH"), str(folder)]))


def used(folder=FOLDER):
    found = shutil.which("python")
    return bool(found) and pathlib.Path(found).parent == folder
