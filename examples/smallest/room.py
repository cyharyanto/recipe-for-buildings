"""The smallest building: one room, to see how a model is written. Run it with the skill's scripts in PYTHONPATH. It writes model.json here."""

import json
import solids
from solids import COMP, INST, block, box, define, parts, place, prism, rect_xz

WALLS, FURNITURE = "04 Walls", "15 Furniture"
opening = rect_xz(0, 1.0, 1.9, 0.0, 2.15)  # a door, 900 mm wide, in the front wall
front = [(0, 0, 0), *opening[:1], opening[3], opening[2], opening[1], (4, 0, 0), (4, 0, 2.8), (0, 0, 2.8)]
prism("Room", "Front wall", WALLS, "Wall", front, (0, 0.15, 0))
box("Room", "Back wall", WALLS, "Wall", 0, 4, 2.85, 3, 0, 2.8)
box("Room", "Side wall left", WALLS, "Wall", 0, 0.15, 0.15, 2.85, 0, 2.8)
box("Room", "Side wall right", WALLS, "Wall", 3.85, 4, 0.15, 2.85, 0, 2.8)
table = define("Table, 1200 x 600", [block("top", "Wood", 0, 1.2, 0, 0.6, 0.71, 0.75)])
place("Room", "Table", FURNITURE, table, solids.frame_to((2.4, 2.0, 0)))

plan = dict(name="Plan", tags=[WALLS, FURNITURE], eye=(2, 1.5, 20), target=(2, 1.5, 0), ortho=6)
model = dict(
    note="Sketch, not finished and not checked. Not for construction.",
    parts=parts,
    components=list(COMP.values()),
    instances=list(INST.values()),
    tags=[WALLS, FURNITURE],
    materials={"Wall": (244, 241, 234, 1), "Wood": (164, 118, 76, 1)},
    scenes=[plan],
)
with open("model.json", "w") as f:
    json.dump(model, f)
