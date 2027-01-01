"""What an installed commit of a clone is called under the prompt: its version when it is that release, `main` when it is what
is on main, else the commit. `tools/install.py` and `scripts/engine.py` record it, and the two prompts show what is recorded."""
import subprocess


def shown(folder, version, commit="HEAD", uncommitted=False):
    """A release that is also what is on main is called by its version. A + says that changes were not committed."""
    def git(*args):
        done = subprocess.run(["git", "-C", str(folder), "rev-parse", "--verify", "--quiet", *args], capture_output=True, text=True)
        return done.stdout.strip()

    full = git(commit + "^{commit}")
    if not uncommitted:
        if full == git(f"refs/tags/v{version}^{{commit}}"):
            return version
        if full == git("refs/heads/main"):
            return "main"
    return git("--short", full) + ("+" if uncommitted else "")
