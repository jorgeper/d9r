"""What installing the swarm engine records, without installing anything.

    python -m unittest discover tests
"""
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import engine    # noqa: E402


class Engine(unittest.TestCase):
    def test_an_install_records_the_version(self):
        def run(*cmd, cwd=None):
            return 0, "neural-swarms v0.2.0\n- neural-swarm" if cmd[1:] == ("tool", "list") else ""

        with tempfile.TemporaryDirectory() as home, contextlib.redirect_stdout(io.StringIO()):
            record = pathlib.Path(home) / ".d9r" / "engine.json"
            with mock.patch.multiple(engine, RECORD=record, run=run, uv=lambda: "uv"):
                engine.install(types.SimpleNamespace(source="https://github.com/ana/neural-swarms"))
            self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["version"], "0.2.0")


if __name__ == "__main__":
    unittest.main()
