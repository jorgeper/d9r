"""Two versions of a file brought together: a project's own copy, and the new one in the Deliverator.

Both came from one version, which is on GitHub at that release's tag when the copy was made from a release. Whoever calls this
makes sure of that first, by what the project recorded. With it, every change is known to be the project's or the new version's. What only one side changed is taken. Where both changed the same place the project's words stay, and the
place is given back, for whoever asks the owner.
"""
import pathlib
import subprocess
import tempfile
import urllib.parse

REPO = "jorgeper/d9r"
MARK = 53      # of a length that no line of a page or a team has


class NotKnown(Exception):
    """The version both came from cannot be had, or is another one, or a file is no text: nothing can be told apart."""


def lines(path):
    return path.read_bytes().replace(b"\r\n", b"\n") if path.is_file() else None


def before(place, version):
    """A file of the Deliverator as it was in that version, or None when it had no such file."""
    where = f"repos/{REPO}/contents/{urllib.parse.quote(place)}?ref=v{version}"
    try:
        done = subprocess.run(["gh", "api", where, "-H", "Accept: application/vnd.github.raw"], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise NotKnown(str(error)) from None
    if done.returncode == 0:
        return done.stdout.replace(b"\r\n", b"\n")
    said = (done.stdout + done.stderr).decode("utf-8", "replace")
    if "HTTP 404" in said and "No commit found" not in said:
        return None
    raise NotKnown(said.strip())


def three(ours, base, new):
    """(the two brought together, each place where they meet as (the project's words, the new version's))"""
    with tempfile.TemporaryDirectory() as home:
        files = [pathlib.Path(home) / name for name in ("ours", "base", "new")]
        for file, text in zip(files, (ours, base, new)):
            file.write_bytes(text)
        # the owner's own style could be one that prints the old version's words as well
        done = subprocess.run(["git", "-c", "merge.conflictStyle=merge", "merge-file", "-p", f"--marker-size={MARK}", *map(str, files)], capture_output=True)
    if done.returncode > 127:
        raise NotKnown(done.stderr.decode("utf-8", "replace").strip())
    kept, meet, side = [], [], None
    for line in done.stdout.splitlines(keepends=True):
        if line.startswith(b"<" * MARK):
            side = 0
            meet.append(([], []))
        elif line.rstrip() == b"=" * MARK and side == 0:
            side = 1
        elif line.startswith(b">" * MARK) and side == 1:
            side = None
        else:
            if side is not None:
                meet[-1][side].append(line)
            if side != 1:
                kept.append(line)
    return b"".join(kept), [tuple(b"".join(part).decode("utf-8", "replace") for part in place) for place in meet]


def bring(target, source, base):
    """(what the project's file `target` becomes, None for no file; each place where the two meet). Writes nothing.
    `base` is the file both came from, None for no file."""
    ours, new = lines(target), lines(source)
    if base == ours:
        return new, []
    if ours == new or base == new:
        return ours, []
    if ours is None or new is None:
        return ours, [("(this file was taken out)\n" if ours is None else "(this file, changed)\n",
                       "(this file was taken out)\n" if new is None else "(this file, changed)\n")]
    return three(ours, base or b"", new)


def write(target, text):
    """With the line endings the file had."""
    if text is None:
        target.unlink(missing_ok=True)
    elif text != lines(target):
        ends = target.is_file() and b"\r\n" in target.read_bytes()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.replace(b"\n", b"\r\n") if ends else text)


def say(name, meet):
    for ours, new in meet:
        print(f"Both changed, in {name}. The project's words, which stay until the owner says otherwise:")
        print("".join(f"    | {line}\n" for line in ours.splitlines()) + "The new version's:\n"
              + "".join(f"    | {line}\n" for line in new.splitlines()), end="")
