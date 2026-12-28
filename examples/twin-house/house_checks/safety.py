"""What somebody could trip over, climb on, bump into or be blown at by."""

import numpy as np
import trimesh
from checking import Seen, check
from layers import ANY_WALL, DECK, FACADE, FLASH, FRAME, FSTAIR, FURN, RAIN, SKIN, SKINJ, SPLIT, STORM, SWINGS, UFLOOR, UOPEN, WATER, WEQ, numbers
from levels import DEPTH, F2
from measure import boxes_overlap, heights, shared_with_box, top_at
from shapely.geometry import box as area

from .view import TODAY

HEADROOM = 2.0
FROM_A_RAIL = 0.60
STAIR_ENDS = 2.95  # the wall between stair and living room
FOOT_OF_THE_STAIR = area(2.92, 6.31, STAIR_ENDS, 7.155)
PART_OF_THE_HOUSE = numbers(FRAME, UFLOOR, UOPEN, RAIN, SPLIT, FLASH, STORM, WATER, SKIN, SKINJ) + ANY_WALL + SWINGS


@check("no air conditioner blows at a pillow", serves=["good-nights"])
def no_draught(house):
    units = [d for d in house.devices if d["kind"] == "ac"]
    yield Seen(f"{len(units)} in each unit")
    for unit in house.units:
        pillows = [s for s in unit if "pillow" in s.name]
        for d in units:
            body = house.device(unit, d)
            axis = 0 if "x" in d["f"] else 1
            way = (1 if d["f"][0] == "+" else -1) * (-1 if unit.turned and axis == 0 else 1)
            for p in pillows:
                off = (p.middle[axis] - body.middle[axis]) * way
                side = min(body.hi[1 - axis], p.hi[1 - axis]) - max(body.lo[1 - axis], p.lo[1 - axis])
                if 0 < body.lo[2] - p.hi[2] < 2.4 and 1.0 < off < 4 and side > 0.10:
                    yield f"{unit.name} {d['id']} blows at {p.name} from {off:.1f} m"


@check("a person on a ladder gets through the hatch to the roof space", serves=["others-can-go-on"])
def hatch(house):
    yield Seen("the space 2.3 m below it")
    for unit in house.units:
        h = unit.named("Hatch to the roof space")
        lo, hi = np.array([*(h.lo[:2] + 0.005), h.lo[2] - 2.3]), np.array([*(h.hi[:2] - 0.005), h.lo[2] - 0.001])
        for s in unit.off(*numbers(DECK, FSTAIR, SPLIT), *SWINGS, *FACADE):
            if shared_with_box(s, lo, hi, by=0.005, least=1e-6):
                yield f"{unit.name} {s.name} is in the way"


@check("nothing to climb on stands near a balcony rail", serves=["nobody-gets-hurt"])
def nothing_to_climb(house):
    rails = [(u, s) for u in house.units for s in u if s.name.endswith("balcony rail")]
    yield Seen(f"{len(rails)} rails, {FROM_A_RAIL} m")
    for unit, rail in rails:
        for s in unit.off(*PART_OF_THE_HOUSE):
            too_low, too_high = s.hi[2] < F2 + 0.10, s.hi[2] > rail.hi[2] + 0.6 or s.lo[2] > F2 + 0.9
            if s is rail or too_low or too_high:
                continue
            at_the_front = rail.lo[1] < DEPTH / 2
            inside = s.lo[1] > rail.hi[1] if at_the_front else s.hi[1] < rail.lo[1]
            away = max(s.lo[1] - rail.hi[1], rail.lo[1] - s.hi[1], s.lo[0] - rail.hi[0], rail.lo[0] - s.hi[0], 0)
            if inside and away < FROM_A_RAIL:
                yield f"{unit.name} {s.name}: {away:.2f} m from the {rail.name}, a child can climb on it"


@check("one unbroken handrail runs from the first step to the hall", serves=["nobody-trips-on-the-stair"])
def handrail(house):
    parts = [s for s in house.left.starting("Stair handrail") if "bracket" not in s.name]
    yield Seen(f"{len(parts)} parts")
    if len(parts) < 7:
        yield "too short"
    for a, b in zip(parts, parts[1:]):
        if not boxes_overlap(a.lo, a.hi, b.lo, b.hi, -0.002):
            yield f"a gap between {a.name} and {b.name}"


@check("there is headroom over every step", serves=["nobody-trips-on-the-stair"])
def headroom(house):
    above = trimesh.util.concatenate([s.mesh for s in house.left.off(*TODAY.gone) if "handrail" not in s.name])
    least, where = 9.0, None
    for step in house.left.starting("Stair flight", "Stair winder"):
        for x in np.arange(step.lo[0] + 0.05, step.hi[0] - 0.04, 0.08):
            for y in np.arange(step.lo[1] + 0.0537, step.hi[1] - 0.04, 0.08):
                if not len(heights(step.mesh, x, y)):
                    continue  # beside a winder, which does not fill its box
                foot = top_at(step, x, y)
                over = above.ray.intersects_location([[x, y, foot + 1e-3]], [[0, 0, 1]])[0][:, 2]
                if len(over) and over.min() - foot < least:
                    least, where = over.min() - foot, [round(float(v), 2) for v in (x, y, foot)]
    yield Seen(f"at least {least:.2f} m, at {where}")
    if least < HEADROOM:
        yield f"{least:.2f} m at {where}, {HEADROOM} needed"


@check("no step stands out into the living room, and its foot is free", serves=["nobody-trips-on-the-stair"])
def stair_out_of_the_way(house):
    yield Seen("1.2 m before the first step")
    for unit in house.units:
        for s in unit:
            if s.name.startswith("Stair") and s.lo[2] < 2.6:
                out = max(unit.x(s.lo[0]), unit.x(s.hi[0])) - STAIR_ENDS
                if out > 0.001:
                    yield f"{unit.name} {s.name}: {out * 1000:.0f} mm"
    for s in house.on(*numbers(FURN, WEQ)):
        in_the_hall = s.lo[2] < 1 and s.hi[0] > STAIR_ENDS and 5.15 < s.hi[1] < 12.35
        if in_the_hall and not s.group.startswith(house.right.name) and (away := house.left.plan(s).distance(FOOT_OF_THE_STAIR)) < 1.2:
            yield f"{s.name} is {away:.2f} m from the foot of the stair"
