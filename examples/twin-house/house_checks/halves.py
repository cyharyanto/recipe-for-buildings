"""The border between the halves, the earthquake gap, the seam that hides it, and the plot."""

import numpy as np
from checking import Seen, check
from layers import CANOPY, FIT, FRAME, FURN, OPEN, RAIN, ROOF, SKIN, STAIR, SWINGS, UFIT, UFLOOR, UFURN, UOPEN, UWALLS, WALLS, numbers
from levels import BORDER, F1, F2, GAP, WIDTH
from measure import boxes_overlap, box, shared
from project import PLOT

from .view import AFTER, TODAY

SHAKES = numbers(FRAME, WALLS, OPEN, UFLOOR, UWALLS, UOPEN, ROOF, RAIN, CANOPY, FIT, UFIT, STAIR, SKIN)  # moves with the frame
NOT_PUSHING = numbers(FURN, UFURN) + TODAY.gone + AFTER.gone + SWINGS  # loose things, and what is not there now
MOVE = 2 * GAP  # both roofs lean towards each other
LAP = 0.04
COLUMNS, COLUMN_AREA = 11, 0.09  # of one unit
PLOT_AREA = 90.0


def outside(solids, low, high):
    return [s.name for s in solids if s.lo[0] < low - 1e-4 or s.hi[0] > high + 1e-4]


@check("nothing of one unit crosses the border or its side line", serves=["one-home-two-later"])
def on_its_own_land(house):
    yield Seen(f"{len(house.left)} and {len(house.right)} solids")
    yield from outside(house.left, 0, BORDER)
    yield from outside(house.right, BORDER, WIDTH)


@check("all that moves in an earthquake keeps the gap to both lines", serves=["safe-in-an-earthquake", "one-home-two-later"])
def keeps_the_gap(house):
    yield Seen(f"{GAP * 1000:.0f} mm")
    for unit, low, high in ((house.left, 0, BORDER), (house.right, BORDER, WIDTH)):
        moving = [s for s in unit.on(*SHAKES) if not s.name.startswith(("Footing", "Yard"))]
        yield from outside(moving, low + GAP, high - GAP)


@check("panels hide the seam and let the units move", serves=["no-seam-to-see", "safe-in-an-earthquake"])
def seam(house):
    panels = [s for s in house if s.group.startswith("Seam")]
    yield Seen(f"{len(panels)} panels, units moving {MOVE * 1000:.0f} mm towards each other")
    left, right, move = BORDER - GAP, BORDER + GAP, np.array([MOVE, 0, 0])
    for panel in panels:
        if panel.lo[0] > left - LAP or panel.hi[0] < right + LAP:
            yield f"{panel.name} does not lap both sides: x {panel.lo[0]:.3f}..{panel.hi[0]:.3f}"
        for s in house.right.off(*NOT_PUSHING):
            arrives = boxes_overlap(s.lo - move, s.hi - move, panel.lo, panel.hi, 0.002)
            if arrives and not boxes_overlap(s.lo, s.hi, panel.lo, panel.hi, 0.002):
                if shared(s.mesh.copy().apply_translation(-move), box(panel.lo, panel.hi), 1e-6):
                    yield f"{panel.name}: pushed by {s.name}"
    for z, y0, y1, what in ((F1, 5.62, 8.07, "living room floor"), (F2, 7.18, 8.02, "upper hallway floor")):
        for y in np.linspace(y0, y1, 9):
            for x in np.linspace(BORDER - 0.2, BORDER + 0.2, 21):
                covered = any(p.lo[0] <= x <= p.hi[0] and p.lo[1] <= y <= p.hi[1] and abs(p.hi[2] - z) < 0.002 for p in panels)
                if left - 5e-4 < x < right + 5e-4 and not covered:
                    yield f"open slot in the {what} at {x:.2f}, {y:.2f}"


@check("the house covers no more of the plot than allowed", serves=["as-large-as-allowed"])
def coverage(house):
    slab = sum(s.mesh.volume for s in house.left.starting("Floor slab")) / 0.15
    share = (slab + COLUMNS * COLUMN_AREA) / PLOT_AREA
    yield Seen(f"{share:.1%}, limit {PLOT['coverage_limit']:.0%}")
    if share > PLOT["coverage_limit"]:
        yield f"{share:.1%} of the plot is covered"


@check("no wall stands in the setback", serves=["as-large-as-allowed"])
def setback(house):
    walls = [s for u in house.units for s in u.on(*numbers(WALLS, OPEN, UWALLS, UOPEN)) if not s.name.startswith("Yard")]
    yield Seen(f"{PLOT['setback']} m, the nearest wall at {min(s.lo[1] for s in walls):.2f} m")
    yield from (s.name for s in walls if s.lo[1] < PLOT["setback"] - 0.11)
