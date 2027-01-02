"""That the plugin loads in both programs, Claude Code and Copilot CLI: what each reads of it, without starting either.

    python -m unittest discover tests
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Programs(unittest.TestCase):
    def test_every_header_is_text_in_yaml(self):
        """Copilot loads no skill whose argument-hint starts with a bare [, which YAML reads as a list."""
        for page in [*ROOT.glob("skills/*/SKILL.md"), *ROOT.glob("agents/*.md")]:
            header = page.read_text(encoding="utf-8").split("---")[1]
            for key, value in re.findall(r"^([\w-]+): *(.*)$", header, re.M):
                self.assertNotRegex(value, r"^[\[{&*!|>%@`]", f"{page.relative_to(ROOT)}: {key} needs quotes")
                if value[:1] not in "'\"":
                    self.assertNotRegex(value, r": | #", f"{page.relative_to(ROOT)}: {key} has a colon or a # that ends it")

    def test_no_page_counts_on_what_one_program_fills_in(self):
        for page in [*ROOT.glob("skills/*/SKILL.md"), *ROOT.glob("agents/*.md"), ROOT / "protocol.md"]:
            self.assertNotIn("CLAUDE_PLUGIN_ROOT", page.read_text(encoding="utf-8"), page.name)

    def test_where_is_the_folder_of_the_protocol(self):
        with tempfile.TemporaryDirectory() as home:  # d9r writes where it is into the home folder: not into the real one
            out = subprocess.run([sys.executable, ROOT / "scripts" / "d9r.py", "where"], capture_output=True, text=True, check=True,
                                 env={**os.environ, "HOME": home, "USERPROFILE": home}).stdout
        self.assertTrue((pathlib.Path(out.strip()) / "protocol.md").is_file())

    def test_where_in_a_folder_of_any_alphabet(self):
        with tempfile.TemporaryDirectory() as home:
            scripts = pathlib.Path(home) / "\u0141ukasz \u03a9" / "scripts"
            shutil.copytree(ROOT / "scripts", scripts, ignore=shutil.ignore_patterns("__pycache__"))
            env = {**os.environ, "HOME": home, "USERPROFILE": home, "PYTHONIOENCODING": "", "PYTHONUTF8": "0"}
            out = subprocess.run([sys.executable, scripts / "d9r.py", "where"], capture_output=True, check=True, env=env).stdout
        self.assertIn("\u0141ukasz \u03a9", out.decode("utf-8"))

    def test_a_clone_does_not_take_the_place_of_what_is_installed(self):
        with tempfile.TemporaryDirectory() as home:
            home = pathlib.Path(home).resolve()
            for name in ("installed", "clone"):
                shutil.copytree(ROOT / "scripts", home / name / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
                (home / name / "protocol.md").touch()
            (home / "clone" / ".git").touch()  # an agent's own copy, a worktree, has a file there
            for name, known in (("clone", "clone"), ("installed", "installed"), ("clone", "installed")):
                subprocess.run([sys.executable, home / name / "scripts" / "d9r.py", "where"], capture_output=True, check=True,
                               env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
                self.assertEqual((home / ".d9r" / "home").read_text(encoding="utf-8"), str(home / known), name)

    def test_the_version_comes_after_the_persons_own_status_line(self):
        script = ROOT / "scripts" / "copilot_status.py"
        version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home, "USERPROFILE": home}
            ask = lambda: subprocess.run([sys.executable, script], input=b'{"cwd": "shop"}', capture_output=True, check=True, env=env).stdout.decode("utf-8")
            self.assertEqual(ask(), f"🍕 d9r {version}\n")
            own = pathlib.Path(home) / "own.py"
            own.write_text("import json, sys\nprint(json.load(sys.stdin)['cwd'])", encoding="utf-8")
            (pathlib.Path(home) / ".d9r").mkdir()
            (pathlib.Path(home) / ".d9r" / "copilot-status-line").write_text(f'"{sys.executable}" ~/own.py', encoding="utf-8")
            said = ask()
        self.assertTrue(said.startswith("shop") and said.endswith(f"d9r {version}\n"), said)

    def test_the_line_says_what_the_installs_recorded(self):
        script = ROOT / "scripts" / "copilot_status.py"
        version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home, "USERPROFILE": home}
            folder = pathlib.Path(home) / ".d9r"
            folder.mkdir()
            for plugin, engine, said in (
                    ({"now": {"version": version, "shown": "main"}}, {"version": "0.1.0", "shown": "abc1234+"}, "🍕 d9r main · 🐝 engine abc1234+"),
                    ({"now": {"version": version}}, {"version": "0.1.0"}, f"🍕 d9r {version} · 🐝 engine 0.1.0"),  # from before it was recorded
                    ({"now": {"version": "0.0.1", "shown": "main"}}, {}, f"🍕 d9r {version}")):  # installed in another way since
                (folder / "plugin.json").write_text(json.dumps(plugin), encoding="utf-8")
                (folder / "engine.json").write_text(json.dumps(engine), encoding="utf-8")
                out = subprocess.run([sys.executable, script], input=b"{}", capture_output=True, check=True, env=env).stdout.decode("utf-8")
                self.assertEqual(out, said + "\n")
            (folder / "engine.json").write_text("not json", encoding="utf-8")
            out = subprocess.run([sys.executable, script], input=b"{}", capture_output=True, check=True, env=env).stdout.decode("utf-8")
            self.assertEqual(out, f"🍕 d9r {version}\n")

    def test_copilot_is_told_where_the_command_is(self):
        hook = json.loads((ROOT / "hooks.json").read_text(encoding="utf-8"))["hooks"]["sessionStart"][0]
        for shell in ("powershell", "bash"):
            self.assertIn("scripts/copilot_start.py", hook[shell])
        said = json.loads(subprocess.run([sys.executable, ROOT / "scripts" / "copilot_start.py"], capture_output=True, text=True,
                                         check=True).stdout)["additionalContext"]
        self.assertTrue(pathlib.Path(re.search(r'"([^"]+)"', said).group(1)).is_file())


if __name__ == "__main__":
    unittest.main()
