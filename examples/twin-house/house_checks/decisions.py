"""What the owner decided. Nobody may change these in silence, so each one that can be measured is measured."""

import numpy as np
from checking import Seen, check
from layers import ANY_WALL, OPEN, numbers
from levels import BORDER, C1, F1, F2
from measure import boxes_overlap
from project import PLOT

from .view import TODAY

PILLARS, PILLAR = 11, 0.300  # of one unit; metres along each side
BACK_WALL = 12.0  # everything behind this belongs to the back wall or the yard
OPEN_BAY = (np.array([BORDER - 0.35, 5.65, F1 + 0.1]), np.array([BORDER + 0.35, 8.05, C1 - 0.3]))  # between the front and middle pillars


@check("the pillars stay", serves=["pillars-stay", "safe-in-an-earthquake"])
def pillars(house):
    for unit in house.units:
        columns = unit.starting("Column")
        yield Seen(f"{unit.name}: {len(columns)}")
        if len(columns) != PILLARS:
            yield f"{unit.name} has {len(columns)} pillars, and not {PILLARS}"
        yield from (f"{unit.name} {c.name} is no longer {PILLAR * 1000:.0f} mm square" for c in columns if abs(c.hi[:2] - c.lo[:2] - PILLAR).max() > 1e-3)


@check("the bay between the halves is open today", serves=["open-bay"])
def bay_open(house):
    yield Seen("no wall and no door between the front and middle pillars")
    for s in house.on(*ANY_WALL, *numbers(OPEN)).off(*TODAY.gone):
        if boxes_overlap(s.lo, s.hi, *OPEN_BAY):
            yield f"{s.group} {s.name} stands in it"


@check("the ground floor has one flat ceiling that hides every beam", serves=["flat-ceiling"])
def ceiling(house):
    for unit in house.units:
        heights = [s.lo[2] for s in unit.starting("Ground floor ceiling")]
        beams = min(s.lo[2] for s in unit.starting("Floor beam"))
        yield Seen(f"{unit.name}: {min(heights) - F1:.2f} m clear, storey {F2 - F1:.2f} m, the lowest beam {beams - min(heights):.2f} m above it")
        if max(heights) - min(heights) > 1e-3 or abs(min(heights) - C1) > 1e-3:
            yield f"{unit.name}: the ceiling lies at {sorted({round(float(h), 3) for h in heights})}, and not at {C1}"
        if beams < C1:
            yield f"{unit.name}: a beam hangs {C1 - beams:.2f} m through the ceiling"


@check("the stair turns with winders in its middle", serves=["turning-steps"])
def winders(house):
    steps = house.left.starting("Stair winder")
    yield Seen(f"{len(steps)} winders")
    if len(steps) != 4:
        yield f"{len(steps)} winders, and not 4"


@check("only glass doors lead to the yard", serves=["glass-doors-to-the-yard"])
def yard_doors(house):
    for unit in house.units:
        if not [s for s in unit.off(*TODAY.gone) if s.name == "Glass doors to the garden frame"]:
            yield f"{unit.name} has no way to the yard"
    at_the_back = [d["name"] for d in house.doors if d["ax"] == 1 and d["w"][0] > BACK_WALL]
    yield Seen(f"{len(house.doors)} hinged doors, none in the back wall")
    yield from (f"{name} is a back door" for name in at_the_back)


@check("the television stands at the wall between the halves", serves=["television-at-the-border"])
def television(house):
    tv = house.right.named("TV cabinet")
    wall = house.right.starting("Border wall, back bay")[0]
    away = tv.lo[0] - wall.hi[0]
    yield Seen(f"{away * 100:.0f} cm from it")
    if abs(away) > 0.05:
        yield f"it stands {away:.2f} m away"


@check("a reception for guests lies across both halves", serves=["one-reception"])
def reception(house):
    seats = [s for s in house.off(*TODAY.gone) if s.name.startswith("Reception sofa seat")]
    yield Seen(f"{len(seats)} seats")
    if not any(s.lo[0] < BORDER - 0.1 for s in seats) or not any(s.hi[0] > BORDER + 0.1 for s in seats):
        yield "there are not seats on both sides of the border"


@check("the outdoor units of the front are hidden behind the balcony rail", serves=["outdoor-units-out-of-sight"])
def units_hidden(house):
    for unit in house.units:
        rail = unit.named("Carport balcony rail")
        for number in (1, 2):
            s = unit.named(f"AC outdoor unit {number} unit")
            yield Seen(f"{unit.name} {number}: {rail.hi[2] - s.hi[2]:.2f} m below the top of the rail")
            if s.hi[2] > rail.hi[2] or s.lo[1] < rail.hi[1]:
                yield f"{unit.name}: outdoor unit {number} can be seen from the street"


@check("the design stands on the earthquake value that the owner chose", serves=["earthquake-value"])
def earthquake_value(house):
    yield Seen(f"SDS {PLOT['SDS']:.2f} g")
    if PLOT["SDS"] != 0.80:
        yield f"project.json says {PLOT['SDS']}, and the owner said 0.80"
