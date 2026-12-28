# The SketchUp model

*How to read this: an **outcome** holds for every building. A **mechanism** is one way to reach it, and may be replaced by a better one that passes the same test. An **example** is what the twin house did, and never a rule.*

**Outcome:** **the file opens in the person's own program, reads like something a draughtsman made, and can be changed without breaking.**

**Mechanism,** one way to get there:

- **Send a plain first model early,** only to find out whether it opens. Everything later depends on that. The 2017 format opens in every version since.
- **Components, not loose shapes.** Repeated things are defined once: a door is a component made of a frame and a leaf, drawn half open, so that its swing shows and turning one leaf turns all. The structure of a unit is one component, made of columns, beams and slabs that are components themselves. The second unit is the same component turned over.
- **Real sizes.** A car, a bed or a fridge that is a guessed box hides that it does not fit.
- **Tags are layers to switch.** Number them in the order of building: ground, frame, walls, openings, services, furniture. Give one tag each to what exists only before a change and only after it. Then one file shows both states, with a scene for each.
- **The facade is a layer on a sound building.** Hide it and the base building is complete. *Example, twin house: `facade.py` adds pieces and takes nothing away, and a check proves both.*
- **Plans are cut through the walls** at 1.2 m. Seen from above the wall tops, every door and window is invisible, and a sofa was placed in front of a glass door.
- **What they change by hand is theirs.** Your calculations do not follow it. Ask what they changed, and bring it into the data.

## How it is made and tested

Solids are written as data first, a JSON file. So checks run on any computer, without SketchUp. `sketchup.py` then hands them to SketchUp's own library, which refuses what is not valid. `read_model.py` reads the saved file again with openskp, a separate program. The checks run on both.

Closed is not enough. Two edges that differ by a rounding error leave a skin without thickness. Its edges all match, so it counts as closed, and it flickers on screen as a black patch. `solids.tidy` prevents it, and the example's checks look for it.

`to_blender.py` carries a saved file on into Blender, for pictures.

## The format of the data

**Must hold:** a new building starts from this page, without reading the first one. **Why:** otherwise each agent copies a house with 2,400 solids to draw a room.

A model is one JSON file, in metres, x and y on the ground and z upwards:

| Key | Holds |
|---|---|
| `note` | what the file is, such as "Sketch, not checked". It travels into SketchUp and Blender |
| `parts` | every solid: `group` (such as a unit), `name`, `tag`, `material`, `outline` (points in one plane), `holes`, and `vec`, the way along which the outline is pushed out |
| `tags` | the layers, in order. **The first two characters are a number,** and checks and room packs choose by it: `03` frame, `04` walls, `15` furniture. The numbers are yours, and `rooms.json` says which ones to hide or to draw as walls |
| `materials` | name to red, green, blue (0 to 255) and opacity (0 to 1) |
| `components`, `instances` | what is defined once and placed often. `solids.define` and `solids.place` fill them |
| `scenes` | saved views: `name`, visible `tags`, `eye`, `target`, and `ortho`, the height of the view in metres for a plan, or 0 for perspective |

A whole small building. Run it with this skill's `scripts` in `PYTHONPATH`:

```python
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
    note="Sketch, not checked. Not for construction.",
    parts=parts,
    components=list(COMP.values()),
    instances=list(INST.values()),
    tags=[WALLS, FURNITURE],
    materials={"Wall": (244, 241, 234, 1), "Wood": (164, 118, 76, 1)},
    scenes=[plan],
)
with open("model.json", "w") as f:
    json.dump(model, f)
```

Then `sketchup.py model.json model.skp`, `to_blender.py model.json model.glb`, or `room_packs.py` with a `rooms.json` as its first lines describe.
