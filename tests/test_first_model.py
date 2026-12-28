"""The small building in references/model.md is what a new agent starts from. It has to work as it is written."""

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

import support
import read_model
import room_packs


def test_the_model_in_the_guide_works():
    code = re.search(r"```python\n(.*?)```", (support.SCRIPTS.parent / "references/model.md").read_text(encoding="utf-8"), re.S).group(1)
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([sys.executable, "-c", code], cwd=d, env=dict(os.environ, PYTHONPATH=str(support.SCRIPTS)), check=True)
        model = str(pathlib.Path(d) / "model.json")
        found, open_edges, _, _ = read_model.load(model)
        assert open_edges == [] and len(found) == 5
        assert "not checked" in read_model.note(model).lower()
        front = next(s for s in found if s[1] == "Front wall")[3]
        assert abs(front.volume - (4 * 2.8 - 0.9 * 2.15) * 0.15) < 1e-9
        room = dict(what="A room", box=[0, 4, 0, 3], floor=0.0, views=[])
        tags = dict(hide=[], walls=["04"], not_in_plan=[])
        assert room_packs.plan("room", room, found, tags, os.path.join(d, "plan.png")) == 1
        r = subprocess.run([sys.executable, str(support.SCRIPTS / "to_blender.py"), model, os.path.join(d, "m.glb")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        head = (pathlib.Path(d) / "m.glb").read_bytes()
        assert b"not checked" in head[: 20 + int.from_bytes(head[12:16], "little")]


def test_every_file_of_the_house_says_that_it_is_a_draft():
    data = json.loads((support.HOUSE / "result/twin-house.json").read_text(encoding="utf-8"))
    assert "NOT FOR CONSTRUCTION" in data["note"]
    for f in (support.HOUSE / "result/reports").glob("*.txt"):
        assert "Not for construction" in f.read_text(encoding="utf-8").splitlines()[0], f.name


support.run(globals())
