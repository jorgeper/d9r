"""The plainest mistakes that work on the system they were made on, and break on the other: Windows or a Mac."""
import ast
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import stand_in    # noqa: E402

ONLY_ONE_HAS = {"fcntl", "grp", "pty", "pwd", "resource", "termios", "tty", "msvcrt", "winreg", "winsound", "_winapi"}


def mistakes(code):
    """What is wrong in a script, each with its line."""
    tree = ast.parse(code)
    for node in tree.body:      # an import inside an `if`, a `try` or a function is not here
        names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else []
        for name in ONLY_ONE_HAS.intersection(names):
            yield f"{node.lineno}: {name} is on one system only: import it behind os.name"
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or any(word.arg in ("encoding", None) for word in node.keywords):
            continue
        name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
        mode = node.args[1] if len(node.args) > 1 else next((word.value for word in node.keywords if word.arg == "mode"), None)
        if (name == "read_text" and not node.args or name == "write_text" and len(node.args) < 2
                or isinstance(node.func, ast.Name) and name == "open" and "b" not in str(getattr(mode, "value", ""))):
            yield f'{node.lineno}: {name} without encoding="utf-8"'


class BothSystems(unittest.TestCase):
    def test_no_script_has_a_plain_mistake(self):
        scripts = [file for folder in ("scripts", "tools", "hooks", "teams", "project-types") for file in (ROOT / folder).rglob("*.py")]
        self.assertTrue(scripts)
        found = [f"{file.relative_to(ROOT).as_posix()}:{wrong}" for file in scripts for wrong in mistakes(file.read_text(encoding="utf-8"))]
        self.assertEqual(found, [])

    def test_what_is_a_mistake(self):
        for code in ("import fcntl", "from msvcrt import locking", "p.read_text()", "p.write_text(x)", "open(p)", "open(p, 'w')", "open(p, mode='a')"):
            self.assertEqual(len(list(mistakes(code))), 1, code)
        for code in ("if os.name == 'nt':\n    import msvcrt\nelse:\n    import fcntl", "p.read_text(encoding='utf-8')", "p.read_text('utf-8')",
                     "open(p, 'rb')", "open(p, mode='ab')", "os.open(p, os.O_RDWR)", "webbrowser.open(p)"):
            self.assertEqual(list(mistakes(code)), [], code)

    def test_windows_gets_no_stand_in_for_python(self):
        with tempfile.TemporaryDirectory() as home:
            folder = pathlib.Path(home) / "python"
            with (mock.patch.object(stand_in.shutil, "which", lambda name: name if name == "python3" else None),
                  mock.patch.object(stand_in.os, "name", "nt"), mock.patch.dict(stand_in.os.environ)):
                before = stand_in.os.environ["PATH"]
                stand_in.on_path(folder)
                after = stand_in.os.environ["PATH"]
            self.assertEqual(after, before)
            self.assertFalse(folder.exists())


if __name__ == "__main__":
    unittest.main()
