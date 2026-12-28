"""What the tests have in common. Importing it lets them find the tools."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/design-buildings/scripts"
HOUSE = ROOT / "examples/twin-house"
sys.path[:0] = [str(SCRIPTS), str(HOUSE), str(HOUSE / "structure")]


def run(tests):
    """Runs every function of a module whose name starts with test_."""
    for name, f in list(tests.items()):
        if name.startswith("test_") and callable(f):
            f()
            print("ok", name)


def stops(f, *words):
    """The message with which f stops the program. It has to hold each of the words."""
    try:
        f()
    except SystemExit as e:
        assert all(w in str(e) for w in words), str(e)
        return str(e)
    raise AssertionError("it went on")
