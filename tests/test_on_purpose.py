"""A heavy file comes into the repository when a line of .gitignore names its kind, and not by accident."""

import pathlib
import shutil
import subprocess
import tempfile

import support


def test_a_heavy_file_that_nobody_named_is_noticed():
    with tempfile.TemporaryDirectory() as d:
        at = pathlib.Path(d)
        git = lambda *what: subprocess.run(["git", "-C", d, *what], check=True, capture_output=True, text=True).stdout.split()
        git("init", "-q")
        shutil.copy(support.ROOT / ".gitignore", at)
        meant = ["docs/images/a.jpg", *(f"examples/a-house/result/{n}" for n in ("cover.jpg", "drawings.pdf", "quantities.xlsx", "a-house.skp", "a-house.glb"))]
        slipped = ["render.png", "docs/photo.jpg", "examples/a-house/result/pictures/bath.jpg", "examples/a-house/scan.ply", "notes.pdf"]
        for name in [*meant, *slipped, "examples/a-house/house.py"]:
            (at / name).parent.mkdir(parents=True, exist_ok=True)
            (at / name).write_text("x")
        git("add", "-f", ".")
        assert sorted(git("ls-files", "-ci", "--exclude-standard")) == sorted(slipped)


if __name__ == "__main__":
    support.run(globals())
