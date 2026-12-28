"""A design that fails is not drawn: no file for others appears, and the reason is told."""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

import support


def test_a_design_that_fails_is_not_handed_over():
    with tempfile.TemporaryDirectory() as d:
        copy = pathlib.Path(d)
        shutil.copytree(support.ROOT / "skills", copy / "skills")
        shutil.copytree(support.HOUSE, copy / "examples/twin-house", ignore=shutil.ignore_patterns("result", "out"))
        project = copy / "examples/twin-house/project.json"
        data = json.loads(project.read_text(encoding="utf-8"))
        data["plot"]["SDS"]["value"], data["plot"]["SD1"]["value"] = 1.0, 0.625  # a stronger earthquake than this frame can take
        project.write_text(json.dumps(data), encoding="utf-8")
        r = subprocess.run([sys.executable, copy / "examples/twin-house/build.py", "drawings", "--out", copy / "out"], capture_output=True, text=True)
        assert r.returncode != 0 and "FAIL" in r.stdout, r.stdout + r.stderr
        assert not list(copy.glob("out/*.pdf")), "a drawing was made of a design that fails"


support.run(globals())
