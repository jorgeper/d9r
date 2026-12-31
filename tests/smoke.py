"""Does the plugin still load? Asks Claude Code and Copilot CLI themselves, and no model.

    python tests/smoke.py
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS = sorted(page.parent.name for page in ROOT.glob("skills/*/SKILL.md"))


def ask(name, *args, **env):
    found = shutil.which(name)
    if not found:
        sys.exit(f"FAILED: {name} is not on this machine, so it was not tried there")
    done = subprocess.run([found, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT,
                          stdin=subprocess.DEVNULL, env={**os.environ, **env}, timeout=60)
    said = done.stdout + done.stderr
    if done.returncode:
        sys.exit(f"FAILED in {name}:\n{said}")
    return said


ask("claude", "plugin", "validate", ".")
ask("claude", "plugin", "test", ".")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:  # a home of its own: what is installed is not looked at
    said = ask("copilot", "--plugin-dir", str(ROOT), "skill", "list", COPILOT_HOME=home)
missing = [skill for skill in SKILLS if f" {skill} - " not in said]
if missing:
    sys.exit(f"FAILED: Copilot CLI does not load {', '.join(missing)}:\n{said}")
print(f"PASSED: Claude Code accepts the plugin and shows its version, and Copilot CLI loads its {len(SKILLS)} skills")
