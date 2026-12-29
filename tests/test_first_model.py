"""The smallest building shows how a model is written. It has to work as it stands."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile

import support
import read_model
import room_packs
import solids


def test_the_smallest_building_works():
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(
            [sys.executable, str(support.ROOT / "examples/smallest/room.py")], cwd=d, env=dict(os.environ, PYTHONPATH=str(support.SCRIPTS)), check=True
        )
        model = str(pathlib.Path(d) / "model.json")
        found, open_edges, note, _ = read_model.load(model)
        assert open_edges == [] and len(found) == 5
        assert "not checked" in note.lower()
        front = next(s for s in found if s[1] == "Front wall")[3]
        assert abs(front.volume - (4 * 2.8 - 0.9 * 2.15) * 0.15) < 1e-9
        room = dict(what="A room", box=[0, 4, 0, 3], floor=0.0, views=[])
        tags = dict(hide=[], walls=["04"], not_in_plan=[], cut=1.05, reach=2.5)
        assert room_packs.plan("room", room, found, tags, os.path.join(d, "plan.png")) == 1
        r = subprocess.run([sys.executable, str(support.SCRIPTS / "to_blender.py"), model, os.path.join(d, "m.glb")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        head = (pathlib.Path(d) / "m.glb").read_bytes()
        assert b"not checked" in head[: 20 + int.from_bytes(head[12:16], "little")]


def test_every_file_of_the_house_says_that_it_is_a_draft():
    text = (support.HOUSE / "result/twin-house.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert text == solids.as_text(data), "write the model with solids.write, so that a change shows what it touched"
    assert "NOT FOR CONSTRUCTION" in data["note"]
    for f in (support.HOUSE / "result/reports").glob("*.txt"):
        assert "Not for construction" in f.read_text(encoding="utf-8").splitlines()[0], f.name


support.run(globals())
