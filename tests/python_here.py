"""For a test whose page says `python`, on a machine that has only `python3`: d9r's stand-in, in a folder made for the tests."""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import stand_in    # noqa: E402

MADE = tempfile.TemporaryDirectory()      # it goes when this Python ends
stand_in.on_path(pathlib.Path(MADE.name).resolve())
