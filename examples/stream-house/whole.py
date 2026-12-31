"""Is there ground everywhere? The other questions ask about things that are there. This one asks about places where nothing is.

    whole.py MODEL.json               every spot of the plot, seen from above, up to the wall in which the garden ends
    whole.py MODEL.json --planted     does it notice a bed that is missing, and paving that ends too early?

Something has to lie under every spot, no deeper than DEEP below the land as it lies today: soil, paving, a floor, water, a cover. Roofs do not
count, because whoever walks below them falls all the same. It happened: a bed ended a metre before a gate, the gate was taken away, and beside the
steps to the garden stayed a hole of a square metre that twelve checks passed over. The owner's agent saw it as a white spot on the planting plan.
"""

import json
import sys

import plan as P
from planting import flat
from shapely.geometry import box
from shapely.ops import unary_union

DEEP = 1.0  # metres below the land: the pool and the pond have their water higher than that
SMALL = 0.01  # m2, a foot does not get into less. Narrow joints are closed first
JOINT = 0.02


def holes(parts):
    """(x0, x1, y0, y1, m2) of every spot with nothing under it"""
    under = []
    for p in parts:
        if p["tag"].startswith("06"):
            continue
        shape = flat(p)
        top = max(q[2] + max(0.0, p["vec"][2]) for q in p["outline"])
        if shape.area > 1e-3 and top > P.land(shape.centroid.y) - DEEP:
            under.append(shape)
    left = box(0, 0, P.WIDE, P.EDGE).difference(unary_union(under).buffer(JOINT / 2, join_style=2))
    out = []
    for g in getattr(left, "geoms", [left]):
        if g.area > SMALL and not g.buffer(-JOINT).is_empty:
            x0, y0, x1, y1 = g.bounds
            out.append((round(x0, 2), round(x1, 2), round(y0, 2), round(y1, 2), round(g.area, 2)))
    return out


def main():
    parts = json.load(open(sys.argv[1]))["parts"]
    got = holes(parts)
    if "--planted" in sys.argv:
        missed = False
        for what, name in (
            ("the bed along the neighbour at the pool is missing", "Bed along the neighbour"),
            ("the way beside the home ends too early", "Way beside the home 4"),
        ):
            fewer = [p for p in parts if not p["name"].startswith(name)]
            ok = len(fewer) < len(parts) and sum(h[4] for h in holes(fewer)) > sum(h[4] for h in got) + 0.5
            missed |= not ok
            print("noticed" if ok else "MISSED", f"  {what}")
        return missed
    for x0, x1, y0, y1, area in got:
        print(f"nothing lies at x {x0} to {x1}, y {y0} to {y1}: {area} m2 where somebody falls")
    print(f"=> {len(got)} holes in the ground of the plot")
    return bool(got)


if __name__ == "__main__":
    sys.exit(main())
