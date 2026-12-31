#!/usr/bin/env python3
"""Builds the solids of the stream house from plan.py.   python3 house.py OUT.json [adults|family|work]     A sketch for taste: only the ways through it were tested."""

import functools
import importlib
import importlib.util
import math
import random
import sys

import joinery
import names
import plan as P
import solids
from shapely.geometry import MultiPolygon, LineString, Point, Polygon, box
from shapely.ops import unary_union
from solids import COMP, INST, block, define, frame_to, parts, place, prism, side

GROUND, FLOORS, WALLS, OPEN, FRAME, ROOF, WATER, FENCES, THINGS, SUN, PIPES = (
    "01 Ground",
    "02 Floors",
    "03 Walls",
    "04 Doors and shutters",
    "05 Posts and beams",
    "06 Roof",
    "07 Water",
    "08 Fences",
    "09 Things",
    "10 Solar panels",
    "11 Pipes and machines",
)
polys = lambda g: [q for q in (g.geoms if hasattr(g, "geoms") else [g]) if q.geom_type == "Polygon" and q.area > 1e-3]
ring = lambda c, z: [(x, y, z(x, y) if callable(z) else z) for x, y in list(c.coords)[:-1]]


def plate(name, tag, mat, shape, z0, thick):
    """A plate over this outline; z0 is its underside, a number or a plane z(x, y)"""
    for i, q in enumerate(polys(shape)):
        q = q.simplify(0.0015)  # SketchUp joins points that lie nearer together than that, and then the body is no longer closed
        holes = [h for h in q.interiors if Polygon(h).area > 1e-4]
        prism("Home", name if i == 0 else f"{name} {i + 1}", tag, mat, ring(q.exterior, z0), (0, 0, thick), [ring(h, z0) for h in holes])


def bx(name, tag, mat, x0, x1, y0, y1, z0, z1):
    solids.box("Home", name, tag, mat, x0, x1, y0, y1, z0, z1)


# ---- things to place
def louvre(w, h):
    f, n = 0.05, max(3, round((h - 0.1) / 0.11))
    step = (h - 2 * f) / n
    slats = [
        side(
            f"slat {k}",
            "Timber",
            [(-0.028, f + step * k + 0.012), (0.028, f + step * k + 0.066), (0.028, f + step * k + 0.078), (-0.028, f + step * k + 0.024)],
            f,
            w - f,
        )
        for k in range(n)
    ]
    rim = [
        block("left", "Timber", 0, f, -0.03, 0.03, 0, h),
        block("right", "Timber", w - f, w, -0.03, 0.03, 0, h),
        block("foot", "Timber", f, w - f, -0.03, 0.03, 0, f),
        block("head", "Timber", f, w - f, -0.03, 0.03, h - f, h),
    ]
    return define(f"Shutter {w * 1000:.0f} x {h * 1000:.0f}", rim + slats)


def glazed(w, h):
    f = 0.05
    more = []
    if h > 1.8:  # a door of full height: it is opened from both sides, and a running child sees it
        more = [block(f"handle {n}", "Bronze", w - 0.035, w - 0.015, y0, y0 + 0.004, 0.95, 1.15) for n, y0 in (("in", 0.023), ("out", -0.027))]
        more += [block("latch", "Bronze", w - 0.004, w, -0.012, 0.012, 1.02, 1.08)]
        more += [block("etched line", "Etched", f, w - f, 0.005, 0.006, 1.0, 1.02)]  # the one band that the rule asks for, etched on one face
    return define(
        f"Sliding glass {w * 1000:.0f} x {h * 1000:.0f}",
        more
        + [
            block("left", "Timber", 0, f, -0.025, 0.025, 0, h),
            block("right", "Timber", w - f, w, -0.025, 0.025, 0, h),
            block("foot", "Timber", f, w - f, -0.025, 0.025, 0, f),
            block("head", "Timber", f, w - f, -0.025, 0.025, h - f, h),
            block("pane", "Glass", f, w - f, -0.005, 0.005, f, h - f),
        ],
    )


def lever(w, side, z=1.0):
    """A lever handle on one face of a leaf of 40 mm: a rose, and a grip that lies along the leaf. side: +1 or -1, the face"""
    y = lambda a, b: sorted((side * a, side * b))
    n = "handle in" if side > 0 else "handle out"
    return [
        block(f"{n}, rose", "Bronze", w - 0.085, w - 0.045, *y(0.02, 0.03), z - 0.02, z + 0.02),
        block(n, "Bronze", w - 0.17, w - 0.05, *y(0.03, 0.052), z - 0.009, z + 0.009),
    ]


def hinges(h, x=0.0):
    """Three butts, let into the hanging edge"""
    return [block(f"hinge {k}", "Steel", x - 0.003, x + 0.003, -0.018, 0.018, z, z + 0.10) for k, z in enumerate((0.18, h / 2, h - 0.28), 1)]


def latch(w, z=1.0):
    return block("latch", "Steel", w - 0.002, w + 0.001, -0.012, 0.012, z - 0.06, z + 0.06)


def leaf(w, h, private=0, front=False):
    """private: the face (+1 or -1) on the side of a bath or a toilet. It turns a lock there, and a coin opens it from the other side"""
    body = [block("leaf", "Timber", 0, w, -0.02, 0.02, 0.005, h), latch(w), *hinges(h)]
    if front:  # one pulls outside, one presses inside, a key locks, and a seal closes the gap below
        body += lever(w, 1)
        body += [block("handle out", "Bronze", w - 0.11, w - 0.08, -0.075, -0.052, 0.80, 1.35)]
        body += [block(f"handle out, foot {k}", "Bronze", w - 0.11, w - 0.08, -0.052, -0.02, z, z + 0.03) for k, z in ((1, 0.85), (2, 1.27))]
        body += [block(f"lock {k}", "Bronze", w - 0.085, w - 0.055, *sorted((s * 0.02, s * 0.032)), 1.10, 1.13) for k, s in ((1, 1), (2, -1))]
        body += [block("seal", "Dark metal", 0.004, w - 0.004, -0.014, 0.014, 0.0, 0.005)]
    else:
        body += lever(w, 1) + lever(w, -1)
    if private:
        body += [block("lock, turn", "Bronze", w - 0.075, w - 0.055, *sorted((private * 0.02, private * 0.04)), 0.93, 0.95)]
        body += [block("lock, coin release", "Bronze", w - 0.075, w - 0.055, *sorted((-private * 0.02, -private * 0.025)), 0.93, 0.95)]
    kind = ", with lock and seal" if front else f", privacy {'in' if private > 0 else 'out'}" if private else ""
    return define(f"Door {w * 1000:.0f} x {h * 1000:.0f}{kind}", body)


def sash(w, h):
    """Frames of 35 mm and one glass: it slides past its neighbour behind the blades"""
    f, t = 0.035, 0.012
    return define(
        f"Window sash {w * 1000:.0f} x {h * 1000:.0f}",
        [
            block("left", "Timber", 0, f, -t, t, 0, h),
            block("right", "Timber", w - f, w, -t, t, 0, h),
            block("foot", "Timber", f, w - f, -t, t, 0, f),
            block("head", "Timber", f, w - f, -t, t, h - f, h),
            block("pane", "Glass", f, w - f, -0.003, 0.003, f, h - f),
            block("grip", "Bronze", w - 0.03, w - 0.01, t, t + 0.001, h / 2 - 0.05, h / 2 + 0.05),
        ],
    )


def hardware(name, comp, w, h, pull=False):
    """A leaf that is built of slats gets what a leaf needs: grips on both faces, a catch, and hinges unless it slides"""
    y = max(abs(p[1]) for b in COMP[comp]["body"] for p in b["outline"])
    body = [block(f"handle {n}", "Bronze", w - 0.04, w - 0.015, *sorted((s * (y - 0.004), s * (y + 0.028))), 0.95, 1.12) for n, s in (("in", 1), ("out", -1))]
    body += [block("latch", "Steel", w - 0.002, w + 0.001, -0.012, 0.012, 0.98, 1.08)]
    body += [] if pull else [block(f"hinge {k}", "Steel", -0.002, 0.004, -0.02, 0.02, z, z + 0.10) for k, z in ((1, 0.20), (2, h - 0.30))]
    return define(f"{name} {w * 1000:.0f} x {h * 1000:.0f}", [*COMP[comp]["body"], *body])


def legs(x0, x1, y0, y1, h, t=0.05):
    return [block(f"leg {i}", "Timber", x, x + t, y, y + t, 0, h) for i, (x, y) in enumerate(((x0, y0), (x1 - t, y0), (x0, y1 - t), (x1 - t, y1 - t)), 1)]


def chair():
    return define(
        "Dining chair",
        [
            *legs(-0.24, 0.24, -0.25, 0.26, 0.42, 0.04),
            block("seat", "Cane", -0.25, 0.25, -0.26, 0.26, 0.42, 0.47),
            block("back", "Cane", -0.20, 0.20, 0.225, 0.255, 0.55, 0.88),
            block("post l", "Timber", -0.24, -0.20, 0.22, 0.26, 0.47, 0.88),
            block("post r", "Timber", 0.20, 0.24, 0.22, 0.26, 0.47, 0.88),
        ],
    )


def lounger():
    """To lie on in the shade: a timber frame with slats, a mat, and a back that is propped up. Feet at y 0, head at y 2.0"""
    slope = lambda name, mat, x, wide, pts: solids.solid(name, mat, [(x, y, z) for y, z in pts], (wide, 0, 0))
    return define(
        "Sun lounger 200 x 68",
        [
            block("rail l", "Timber", -0.34, -0.30, 0, 2.0, 0.24, 0.30),
            block("rail r", "Timber", 0.30, 0.34, 0, 2.0, 0.24, 0.30),
            *legs(-0.34, 0.34, 0.10, 1.90, 0.24, 0.04),
            *(block(f"slat {k + 1}", "Timber", -0.34, 0.34, 0.02 + 0.155 * k, 0.12 + 0.155 * k, 0.30, 0.32) for k in range(8)),
            block("mat", "Linen", -0.31, 0.31, 0.02, 1.24, 0.32, 0.39),
            slope("back", "Timber", -0.34, 0.68, [(1.26, 0.30), (1.96, 0.68), (1.95, 0.70), (1.25, 0.32)]),
            slope("mat of the back", "Linen", -0.31, 0.62, [(1.25, 0.32), (1.95, 0.70), (1.917, 0.762), (1.217, 0.382)]),
            slope("prop l", "Timber", -0.29, 0.03, [(1.76, 0.30), (1.80, 0.30), (1.80, 0.593), (1.76, 0.571)]),
            slope("prop r", "Timber", 0.26, 0.03, [(1.76, 0.30), (1.80, 0.30), (1.80, 0.593), (1.76, 0.571)]),
            block("rest of the props", "Timber", -0.30, 0.30, 1.74, 1.82, 0.27, 0.30),
        ],
    )


def table(l, w, h=0.75):
    return define(  # the height is part of the name: one name is one shape, and a low table and one to eat at may have the same top
        f"Table {l * 100:.0f} x {w * 100:.0f}" + ("" if h == 0.75 else f" at {h * 100:.0f}"),
        [block("top", "Timber", -l / 2, l / 2, -w / 2, w / 2, h - 0.05, h), *legs(-l / 2 + 0.12, l / 2 - 0.12, -w / 2 + 0.1, w / 2 - 0.1, h - 0.05, 0.09)],
    )


def sofa(w, d=0.92):
    n = max(1, round((w - 0.3) / 0.75))
    s = (w - 0.3) / n
    return define(
        f"Sofa {w * 100:.0f}",
        [
            block("base", "Timber", 0, w, 0, d, 0.12, 0.26),
            *legs(0.05, w - 0.05, 0.05, d - 0.05, 0.12, 0.05),
            block("back", "Linen", 0, w, d - 0.2, d, 0.26, 0.78),
            block("arm l", "Timber", 0, 0.12, 0, d - 0.2, 0.26, 0.58),
            block("arm r", "Timber", w - 0.12, w, 0, d - 0.2, 0.26, 0.58),
        ]
        + [block(f"seat {k}", "Linen", 0.15 + s * k, 0.15 + s * (k + 1) - 0.01, 0.02, d - 0.2, 0.26, 0.44) for k in range(n)]
        + [block(f"cushion {k}", "Cushion", 0.22 + s * k, 0.22 + s * k + 0.45, d - 0.32, d - 0.20, 0.44, 0.82) for k in range(n)],
    )


def bed(w, long=2.03):
    """A mattress as it is sold in the country, and a frame 50 mm wider on every side"""
    n = 1 if w < 1.3 else 2
    each = w / n
    return define(
        f"Bed {w * 100:.0f} x {long * 100:.0f}",
        [
            block("frame", "Timber", 0, w + 0.1, 0, long + 0.05, 0.12, 0.30),
            *legs(0.10, w, 0.10, long - 0.10, 0.12, 0.06),
            block("mattress", "Linen", 0.05, w + 0.05, 0.02, long + 0.02, 0.30, 0.54),
            block("head", "Timber", 0, w + 0.1, long + 0.05, long + 0.11, 0, 1.05),
            block("throw", "Cushion", 0.04, w + 0.06, 0.02, 0.62, 0.54, 0.56),
        ]
        + [
            block(f"pillow {k}", "Linen", 0.05 + each * k + (each - 0.66) / 2, 0.05 + each * k + (each + 0.66) / 2, long - 0.46, long - 0.02, 0.54, 0.67)
            for k in range(n)
        ],
    )


def CASE(what, w, d, h, mat="Timber light", parts=None, label=""):
    """A thing of this size, as a joiner builds it. parts: how a row or a tall cupboard is divided, seen by whoever stands before it; label: what makes it different from others of its size"""
    name = f"{what} {w * 100:.0f} x {d * 100:.0f} x {h * 100:.0f}{label and ', ' + label}"
    outdoors = label == "outside"  # fronts and carcass of boards that stand in the weather
    if name in COMP:
        return name
    even = [(w * k / n, w * (k + 1) / n, "drawers" if k % 2 else "doors") for n in (max(1, round(w / 0.6)),) for k in range(n)]
    make = {
        "Row": lambda: joinery.row(w, d, h, parts or even, **({} if mat == "Timber light" else dict(top=mat))),
        "Tall": lambda: joinery.tall(w, d, h, parts or [(a, b, "linen") for a, b, _ in even]),
        "Case": lambda: joinery.wardrobe(w, d, h),
        "Shelves": lambda: joinery.shelves(w, d, h),
        "Island": lambda: joinery.island(w, d, h),
        "Basin": lambda: joinery.vanity(w, d, h, label == "open below"),
        "Shower": lambda: joinery.shower_floor(w, d),
        "Toilet": lambda: joinery.toilet(w, d, h),
        "Corner": lambda: [
            block("kick", "Dark metal", 0, w, 0.06, 0.08, 0, 0.1),
            block("bearer", "Timber light", 0, w, d - 0.05, d - 0.03, 0, 0.1),
            block("body", "Timber light", 0, w, 0.02, d, 0.1, h - 0.03),
            block("top", "Stone light", 0, w, 0, d, h - 0.03, h),
        ],
        "Bench": lambda: joinery.bench(w, d, h, mat),
        "Bunk": lambda: joinery.bunk(w, d),
    }.get(what)
    body = make() if make else [block("body", mat, 0, w, 0, d, 0, h)]
    if outdoors:
        body = [{**b, "material": "Boards"} if b["material"] == "Timber light" else b for b in body]
    return define(name, body)


def parts_of(places, width, at):
    """Cupboards of 600 around what has its place in the plan, and drawers or doors between. places: {what: position}, at: from a position to the distance from the left end"""
    out, x, k = [], 0.0, 0
    for what, q in sorted(places.items(), key=lambda p: at(p[1])):
        a, b = max(x, round(at(q) - 0.3, 3)), min(width, round(at(q) + 0.3, 3))
        fill = a - x
        if fill > 0.02:
            n = max(1, round(fill / 0.6))
            out += [(x + fill * j / n, x + fill * (j + 1) / n, "drawers" if (k + j) % 2 == 0 else "doors") for j in range(n)]
            k += n
        out.append((a, b, what))
        x = b
    if width - x > 0.02:
        n = max(1, round((width - x) / 0.6))
        out += [(x + (width - x) * j / n, x + (width - x) * (j + 1) / n, "drawers" if (k + j) % 2 == 0 else "doors") for j in range(n)]
    return out


TURN = {
    "n": ((1, 0, 0), (0, 1, 0)),
    "s": ((-1, 0, 0), (0, -1, 0)),
    "e": ((0, 1, 0), (-1, 0, 0)),
    "w": ((0, -1, 0), (1, 0, 0)),
}  # where its own y axis points: n = to the sea
seen = {}


def turned(name, comp, x, y, z, turn, by=35):
    """As put, and turned by so many degrees from the other chair towards the sea, which lies at +y"""
    seen[name] = seen.get(name, 0) + 1
    (ax, ay, _), (bx_, by_, _) = TURN[turn]
    a = math.radians(by if bx_ < 0 else -by)  # the back turns away from the sea
    spin = lambda u, v: (u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a), 0)
    ex, ey = spin(ax, ay), spin(bx_, by_)
    place("Home", name if seen[name] == 1 else f"{name} {seen[name]}", THINGS, comp, frame_to((x, y, z), ex, ey))


def put(name, comp, x, y, z, turn="n", tag=THINGS):
    seen[name] = seen.get(name, 0) + 1
    ex, ey = TURN[turn]
    place("Home", name if seen[name] == 1 else f"{name} {seen[name]}", tag, comp, frame_to((x, y, z), ex, ey))


BACK = {
    "sea": ((1, 0, 0), (0, 1, 0)),
    "street": ((-1, 0, 0), (0, -1, 0)),
    "left": ((0, 1, 0), (-1, 0, 0)),
    "stream": ((0, -1, 0), (1, 0, 0)),
}  # where the back of a thing points


def wall_face(back, wall, start, z):
    """The face of the wall that is meant, exactly: whoever sets a thing names the wall roughly, and it closes to it without a gap"""
    way = "x" if back in ("sea", "street") else "y"
    side = 1 if back in ("street", "left") else -1
    faces = [
        w.lo + (w.t if back in ("street", "left") else 0.0) + side * (P.LINED if lined(w) == side else 0.0)  # a thing stands on the lining
        for w in P.WALLS
        if w.way == way and w.floor - 1.0 <= z <= w.floor + 2.6 and w.a - 0.15 <= start <= w.b + 0.15
    ]
    best = min(faces, key=lambda f: abs(f - wall), default=None)
    return best if best is not None and abs(best - wall) < 0.12 else wall


def stand(name, comp, back, wall, start, z, tag=THINGS):
    """A thing with its back at a wall. back: the side where that wall is, as seen from the thing; wall: the face of the wall; start: where the thing begins along it"""
    pts = [[a + b for a, b in zip(q, v)] for s in COMP[comp]["body"] for q in s["outline"] for v in ((0, 0, 0), s["vec"])]
    lo, hi = [min(q[k] for q in pts) for k in range(3)], [max(q[k] for q in pts) for k in range(3)]
    ex, ey = BACK[back]
    wall = wall_face(back, wall, start, z)
    x, y = {
        "sea": (start - lo[0], wall - hi[1]),
        "street": (start + hi[0], wall + hi[1]),
        "left": (wall + hi[1], start - lo[0]),
        "stream": (wall - hi[1], start + hi[0]),
    }[back]
    seen[name] = seen.get(name, 0) + 1
    place("Home", name if seen[name] == 1 else f"{name} {seen[name]}", tag, comp, frame_to((x, y, z), ex, ey))


def table_with_chairs(name, long, wide, x, y, z, along="y", street=0, sea=0, left=0, stream=0, chairs="Chair", high=0.75):
    """A table and the chairs around it. Each chair looks at the table, because it takes its direction from the side on which it stands."""
    put(name, table(long, wide, high), x, y, z, "n" if along == "x" else "e")
    a, b = (long, wide) if along == "x" else (wide, long)  # its size along x and along y
    comp, off = chair(), 0.25
    for side_, n in (("street", street), ("sea", sea), ("left", left), ("stream", stream)):
        run = a if side_ in ("street", "sea") else b
        for k in range(n):
            s = (k + 0.5) * run / n - run / 2
            if n > 3:
                s *= 0.95
            cx, cy = {
                "street": (x + s, y - b / 2 - off),
                "sea": (x + s, y + b / 2 + off),
                "left": (x - a / 2 - off, y + s),
                "stream": (x + a / 2 + off, y + s),
            }[side_]
            seen[chairs] = seen.get(chairs, 0) + 1
            ex, ey = BACK[side_]  # the back points away from the table
            place("Home", chairs if seen[chairs] == 1 else f"{chairs} {seen[chairs]}", THINGS, comp, frame_to((cx, cy, z), ex, ey))


# ---- the ground as it will lie
def ground():
    outer = {k: P.stream(*p[:2]).buffer(0.10) for k, p in enumerate(P.POOLS)}
    wet = unary_union(list(outer.values()))
    way = P.trail()
    wet = wet.union(way).union(P.trail_beds())  # the trail takes its own strip out of the banks
    house = box(P.W0, P.FRONT, P.E2, P.BACK)
    front = box(0, 0, P.WIDE, P.FRONT).difference(wet)
    drive = box(P.CAR_GATE[0] - 0.2, 0, P.CAR_GATE[1] + P.STEP_OUT, P.CARS[3]).union(
        box(P.CAR_GATE[0], P.TO_PORCH[1], P.CAR_GATE[1] + P.TO_PORCH[0], P.CARS[3])
    )
    lane = drive.union(box(0, 6.0, P.ARRIVE - P.GATE_WIDE / 2, P.FRONT)).union(box(0.15, 4.4, 2.0, 6.0))
    path, aside = box(P.ARRIVE - P.GATE_WIDE / 2, 0, P.ARRIVE + P.GATE_WIDE / 2, P.FRONT), box(P.ARRIVE + P.GATE_WIDE / 2, 4.2, 17.3, 5.3).difference(wet)
    walk = path.union(aside)
    grade = lambda x, y: 0.05 * y / P.FRONT  # soil stays 150 mm below the floor
    court = lambda x: (
        0.195 - 0.0075 * (P.ARRIVE - P.GATE_WIDE / 2 - x)
    )  # the forecourt is one plane: level with the path at the door, and 50 mm below the floor where rooms begin
    kneel = [box(x + 0.22, y + 0.38, x + 0.82, y + 0.98) for x, y in P.COOLERS]
    plate(
        "Front garden",
        GROUND,
        "Soil",
        front.difference(lane).difference(walk).difference(unary_union(kneel)).intersection(box(0, 0.0, 20, 9)),
        lambda x, y: grade(x, y) - 0.62,
        0.60,
    )
    for k, stone in enumerate(kneel, 1):  # one kneels here to work on the outdoor unit
        plate(f"Stone to kneel on before outdoor unit {k}", GROUND, "Paving", stone, lambda x, y: grade(x, y) - 0.62, 0.62)
    plate(
        "Drive",
        GROUND,
        "Paving",
        drive.difference(box(P.TANK_HATCH[0], P.TANK_HATCH[2], P.TANK_HATCH[1], P.TANK_HATCH[3])),
        lambda x, y: court(x) * y / 6.0 - 0.6,
        0.6,
    )
    cover = box(
        P.TANK_HATCH[0] + 0.002, P.TANK_HATCH[2] + 0.002, P.TANK_HATCH[1] - 0.002, P.TANK_HATCH[3] - 0.002
    )  # a tray of stainless steel with the paving in it: a car may stand on it, two keys lift it
    for what, mat, shape in (
        ("frame", "Steel", cover.difference(cover.buffer(-0.012, join_style=2))),
        ("paving", "Paving", cover.buffer(-0.012, join_style=2)),
    ):
        plate(f"Cover over the rain tank, {what}", GROUND, mat, shape, lambda x, y: court(x) * y / 6.0 - 0.07, 0.07)
    plate(
        "Way before the house",
        GROUND,
        "Paving",
        lane.difference(walk).difference(drive).difference(box(P.YARD[0] + 0.2, P.FRONT - 1.85, P.YARD[1] - 0.2, P.FRONT)),
        lambda x, y: court(x) - 0.6,
        0.6,
    )
    for k, (a, b) in enumerate(((0, 6.0), (6.0, P.FRONT)), 1):
        plate(
            f"Way from the gate {k}", GROUND, "Paving", path.intersection(box(0, a, 20, b)), lambda x, y, k=k: (0.195 * y / 6.0 if k == 1 else 0.195) - 0.6, 0.6
        )
    plate("Way to the spring", GROUND, "Paving", aside, lambda x, y: 0.195 * y / 6.0 - 0.6, 0.6)
    # the way for the shopping, the bins and the gardener, and to the door of suite 1. No step from the cars to the garden
    stops = [
        (P.FRONT, court(P.W0)),
        (17.4, P.M - 0.05),
        (19.5, P.M - 0.05),
        (28.4, P.D - 0.05),
        (31.2, P.D - 0.05),
        (P.STEPS_END, P.GARDEN),
    ]  # 50 mm below the floors, and falling away from them
    for k, ((y0, z0), (y1, z1)) in enumerate(zip(stops, stops[1:]), 1):
        plate(
            f"Way beside the home {k}",
            GROUND,
            "Paving",
            box(0, y0, P.W0, y1),
            lambda x, y, a=y0, b=y1, c=z0, d=z1: c + (d - c) * (y - a) / (b - a) - 0.015 * (P.W0 - x) - 0.6,
            0.6,
        )
    for k, (y0, y1, level) in enumerate(P.POOLS[1:-1], 1):  # the banks go down beside each fall, and lie level beside each pool
        before = P.POOLS[k - 1][2]
        a, b = max(y0, P.FRONT), y0 + 0.9
        fall = lambda x, y, y0=y0, z0=before, z1=level: z0 + (z1 - z0) * (y - y0) / 0.9 + 0.07 - 0.82
        plate(f"Bank beside fall {k}", GROUND, "Soil", box(P.E2, a, P.WIDE, b).difference(wet), fall, 0.82)
        plate(f"Bank beside pool {k + 1}", GROUND, "Soil", box(P.E2, b, P.WIDE, y1).difference(wet), level - 0.75, 0.82)
    # the garden at the back: level beside the swimming pool, sloping to the pond
    a, b, c, d = P.SWIM
    back = box(0, P.STEPS_END, P.WIDE, P.EDGE).union(box(P.E2, 34.2, P.WIDE, P.STEPS_END + 0.1)).difference(wet)
    east = back.intersection(box(P.E2, 34.2, P.WIDE, P.STEPS_END))
    bed = P.bank_bed()
    around_the_skimmer("Bank of the pond", GROUND, "Soil", east.difference(bed), P.POOLS[-1][2] - 0.6, 0.75)
    # behind the rocks a low wall of concrete holds the soil, also in a cyclone's rain; pebbles behind it lead the water to weep holes above the lawn
    x, y = P.E2 + P.BANK_WIDE, P.CHAMBER[3] + P.BANK_WIDE  # the two outer faces of the bed; at the lawn it ends at 15.3
    wall = unary_union([box(x, 34.2, x + 0.10, y + 0.10), box(15.2, y, x + 0.10, y + 0.10), box(15.2, P.CHAMBER[3], 15.3, y + 0.10)])
    spots = [(x + 0.05, 34.8 + 1.4 * k) for k in range(int((y - 34.8) / 1.4) + 1)] + [(15.9, y + 0.05)]
    weeps = unary_union([box(a - 0.14, b - 0.14, a + 0.14, b + 0.14) for a, b in spots]).intersection(wall)
    foot, top, hole = P.POOLS[-1][2] - 0.6, P.BANK_BED - 0.03, P.GARDEN + 0.02
    drain = bed.intersection(wall.buffer(0.06, join_style="mitre"))
    around_the_skimmer("Wall that holds the bed at the dining place", GROUND, "Concrete", wall, foot, hole - foot)
    around_the_skimmer("Wall that holds the bed at the dining place, between the weep holes", GROUND, "Concrete", wall.difference(weeps), hole, 0.05)
    around_the_skimmer("Wall that holds the bed at the dining place, head", GROUND, "Concrete", wall, hole + 0.05, top - hole - 0.05)
    around_the_skimmer("Drain of pebbles behind the wall of the bed", GROUND, "Pebbles", drain, foot, top - foot)
    around_the_skimmer("Bed between the dining place and the pond", GROUND, "Soil", bed.difference(drain), foot, P.BANK_BED - foot)
    back = back.difference(east).difference(bed)
    strip = box(0, P.GLASS_Y + 0.1, P.STRIP, P.EDGE)  # soft leaves along the neighbour, outside the glass
    end = box(P.STRIP, 48.2, P.TURN_X, P.EDGE)  # and low ones at the end of the garden, below the line of sight to the sea
    plate("Bed along the neighbour at the pool", GROUND, "Soil", strip, P.GARDEN - 0.5, 0.47)
    plate("Bed at the end of the garden", GROUND, "Soil", end, P.GARDEN - 0.5, 0.47)
    deck = box(0, P.STEPS_END, P.TURN_X, 48.2).difference(strip)
    plate("Deck of the swimming pool", GROUND, "Paving", deck.difference(box(a - 0.38, c - 0.38, b + 0.38, d + 0.38)), P.GARDEN - 0.5, 0.5)
    for name, (x0, x1) in zip(("left", "right"), P.SEA_BEDS):  # leaves instead of stone between the terrace and the pool, and a wall to sit on before them
        y0, y1 = 41.12 if name == "left" else P.STEPS[2], P.STEPS_END  # before the parents the terrace is deeper
        wall = y1 - P.SEAT_DEEP + 0.03
        bx(f"Bed below the terrace, {name}", GROUND, "Soil", x0, x1, y0, wall, P.GARDEN - 0.5, P.GARDEN + P.BED_SOIL)
        bx(f"Seat wall before the pool, {name}", GROUND, "Stone", x0, x1, wall, y1 - 0.03, P.GARDEN - 0.5, P.GARDEN + P.SEAT - 0.05)
        bx(f"Seat wall before the pool, {name}, cap", GROUND, "Granite", x0, x1, wall - 0.03, y1, P.GARDEN + P.SEAT - 0.05, P.GARDEN + P.SEAT)
    lawn = back.difference(deck).difference(strip).difference(end).difference(box(15.0, 46.05, 16.2, 46.6))  # nothing lies on the grate of the overflow
    for name, y0, y1 in (
        ("street", P.STEPS_END, P.GLASS_Y),
        ("sea", P.GLASS_Y, P.EDGE),
    ):  # nothing from the pool runs into the pond: a kerb, and a channel before it
        bx(
            f"Kerb between pool and pond, {name}",
            GROUND,
            "Stone",
            P.TURN_X - 0.02,
            P.TURN_X + 0.10,
            y0,
            y1,
            P.GARDEN - 0.3,
            P.GARDEN,
        )
    slope = lambda x, y: P.GARDEN - 0.02 - max(0.0, (x - P.TURN_X)) * 0.015
    plate("Lawn to the pond", GROUND, "Grass", lawn.intersection(box(P.TURN_X, 0, 20, 50)), lambda x, y: slope(x, y) - 0.6, 0.6)
    bx("Low wall at the end of the garden", GROUND, "Stone", 0, P.WIDE, P.EDGE, P.EDGE + 0.25, P.land(50) - 0.3, P.GARDEN + 0.02)
    soil = box(P.COURT_AT[0], P.COURT_AT[2], P.COURT_AT[1], P.COURT_AT[3])  # not under the way across and the steps, which have their own beds
    soil = soil.difference(box(P.W2, P.CROSS[0] + 0.1, P.E0, P.CROSS[1] - 0.1)).difference(box(P.W2 + 0.08, P.F1, P.E0 - 0.08, P.F1 + 1.28))
    plate("Court", GROUND, "Soil", soil, P.COURT - 0.6, 0.6)
    for k in range(4):  # stones from the steps to the way across
        bx(
            f"Stone in the court {k + 1}",
            GROUND,
            "Paving",
            P.TO_THE_SEA - 0.3,
            P.TO_THE_SEA + 0.3,
            17.0 + k * 0.75,
            17.6 + k * 0.75,
            P.COURT - 0.1,
            P.COURT + P.PAVED,
        )
    paved = P.COURT + P.PAVED
    bx("Paving before the stair", GROUND, "Paving", P.W2 + 0.06, P.UP + 0.82, P.CROSS[1] - 0.1, P.STAIR[2], P.COURT - 0.3, paved)
    bx("Paving at the foot of the steps", GROUND, "Paving", P.W2 + 0.08, P.E0 - 0.12, P.F1 + 0.32 * 4, P.F1 + 0.32 * 4 + 0.75, P.COURT - 0.3, paved)
    bx("Seat in the court", GROUND, "Granite", P.E0 - 0.62, P.E0 - 0.14, 22.6, 24.6, P.COURT - 0.2, P.COURT + 0.45)
    return house


def hand_rail(name, x, side_, y0, y1, z0, z1, post=False):
    """A rail of spotted gum, 0.90 above the nosings of a flight that goes down along y from z0 to z1. It begins before the first step and ends after the
    last. side_: +1 or -1, the rail hangs on the wall whose face is x; 0: it stands free on two posts. post: its upper end stands on a post"""
    at = x + side_ * 0.07
    line = [(y0 - 0.30, z0 + 0.90), (y0, z0 + 0.90), (y1, z1 + 0.90), (y1 + 0.30, z1 + 0.90)]
    pts = [(at - 0.022, y, z) for y, z in line] + [(at - 0.022, y, z - 0.045) for y, z in reversed(line)]
    prism("Home", f"Hand rail {name}", FENCES, "Timber", pts, (0.044, 0, 0))
    height = lambda y: z0 + 0.90 if y <= y0 else z1 + 0.90 if y >= y1 else z0 + 0.90 + (z1 - z0) * (y - y0) / (y1 - y0)
    going = lambda y: z0 if y <= y0 else z1 if y >= y1 else z0 + (z1 - z0) * min(1.0, (math.floor((y - y0) / ((y1 - y0) / 4)) + 1) / 4)
    for k, y in enumerate((y0 - 0.22, y1 + 0.22), 1):
        if side_ == 0 or (post and k == 1):
            bx(f"Hand rail {name}, post {k}", FENCES, "Bronze green", at - 0.018, at + 0.018, y - 0.018, y + 0.018, going(y), height(y) - 0.045)
    if side_:
        for k, y in enumerate((y0 + 0.10, (y0 + y1) / 2, y1 + 0.15), 1):
            z = height(y)
            bx(f"Hand rail {name}, bracket {k}", FENCES, "Bronze", *sorted((x, at + side_ * 0.006)), y - 0.008, y + 0.008, z - 0.085, z - 0.070)
            bx(f"Hand rail {name}, bracket {k}, arm", FENCES, "Bronze", at - 0.006, at + 0.006, y - 0.008, y + 0.008, z - 0.070, z - 0.040)


def shoe(post_, x, y, foot):
    """Timber that stands outside stands on stainless steel, 50 mm above what it stands on: it never stands in water"""
    bx(
        f"Shoe, {post_[0].lower()}{post_[1:]}",
        FRAME,
        "Steel",
        (max(x - 0.05, P.W2 + 0.1) if x > P.W2 + 0.1 and x - 0.05 < P.W2 + 0.1 else x - 0.05),
        x + 0.05,
        y - 0.05,
        y + 0.05,
        foot,
        foot + 0.05,
    )


def pump_screen(at_):
    """Slats of timber hide the hot water unit from terrace, balcony and pool, with air through them; the side towards the pool is a leaf, for service,
    and stands on the lip of the footing of the glass fence. Upright slats give no foot a hold"""
    g = P.GARDEN
    lip = -2.24  # the top of that lip
    post = lambda n, x, y, foot: bx(f"Screen of the hot water unit, post {n}", FENCES, "Timber", x, x + 0.045, y, y + 0.045, foot, g + 2.15)
    post(1, 0.83, 42.02, g + 0.08)  # on the base of the unit: the sewer of the side way runs below
    post(2, 0.83, 42.78, lip)
    # a flat batten at the ground and a rail above reach: nothing between 0.1 and 1.1 m gives a foot a hold beside the pool fence
    for k, (z, h, hinge) in enumerate(((g + 0.08, 0.019, g + 0.069), (g + 2.06, 0.07, g + 2.08)), 1):
        bx(f"Screen of the hot water unit, side rail {k}", FENCES, "Timber", 0.83, 0.855, 42.065, 42.70, z, z + h)
        bx(f"Screen of the hot water unit, leaf rail {k}", FENCES, "Timber", 0.16, 0.83, 42.78, 42.80, z, z + h)
        bx(f"Screen of the hot water unit, hinge {k}", FENCES, "Steel", 0.80, 0.83, 42.775, 42.78, hinge, hinge + 0.03)
    for k in range(10):
        y = 42.07 + 0.065 * k
        bx(f"Screen of the hot water unit, side slat {k + 1}", FENCES, "Timber", 0.855, 0.874, y, y + 0.045, g + 0.09, g + 2.15)
    for k in range(10):
        x = 0.165 + 0.064 * k
        bx(f"Screen of the hot water unit, leaf slat {k + 1}", FENCES, "Timber", x, x + 0.045, 42.80, 42.819, lip, g + 2.15)
    bx("Screen of the hot water unit, latch", FENCES, "Steel", 0.20, 0.26, 42.819, 42.831, g + 1.98, g + 2.01)  # at the top, out of a child's reach


POND_HATCH = (15.45, 41.05, 16.20, 41.80)  # x, y, x, y: the way down to the pump and filter of the stream


def floors():
    base = lambda y: P.land(y) - 0.45
    A, M, D = P.A, P.M, P.D
    a, b, c, d = P.RAMPS
    for name, x0, x1, y0, y1, z in (
        ("Floor of the front terrace", P.W0, P.E1, P.FRONT, P.F1, A),
        ("Floor of the porch", P.E1, P.E2, P.FRONT, a, A),
        ("Floor of the suites", P.W0, P.W2, P.F1, P.WEST2, M),
        ("Floor beside the stream", P.E0, P.E1, P.F1, P.EAST2, M),
        ("Floor of the parents", P.W0, P.W2, P.WEST2, P.BACK, D),
        ("Floor of kitchen and living", P.W2, P.E0, P.KITCHEN, P.BACK, D),
        ("Floor of the dining place", P.E0, P.E1, P.DINING, P.BACK, D),
        ("Floor of the dining place, at the water", P.E1, P.E2, d, P.BACK, D),
    ):
        bx(name, FLOORS, "Floor", x0, x1, y0, y1, base(y1), z)
    bx("Terrace", FLOORS, "Paving", P.W0 - P.STONE / 2, P.CHAMBER[0], P.BACK, P.STEPS[2], base(40), D - P.LIP)
    bx("Terrace of the parents", FLOORS, "Paving", 1.9, 6.985, P.STEPS[2], 41.12, base(40), D - P.LIP)
    deck_ = box(P.CHAMBER[0], P.BACK, P.E2, P.CHAMBER[3])
    hatch_ = unary_union([box(*POND_HATCH), box(*machine_hatch())])  # the two lids carry the boards of the deck and lie flush in it
    hatch_ = hatch_.union(unary_union([box(x - 0.082, y - 0.082, x + 0.082, y + 0.082) for x, y in P.SPINDLES]))  # and so do the small ones of the valves
    plate(
        "Tray under the boards of the terrace, over the chamber",
        FLOORS,
        "Dark metal",
        deck_.difference(hatch_),
        D - 0.08,
        0.004,
    )
    plate("Terrace over the chamber", FLOORS, "Timber", deck_.difference(hatch_), D - 0.076, 0.076 - P.LIP)
    n = 5
    landing = P.WEST2 + 0.75  # one is through the door and has both feet down before the first step
    bx("Landing of the closed way", FLOORS, "Timber light", P.W1, P.W2, P.WEST2, landing, D, M)
    for k in range(n - 1):  # stairs for those in a hurry
        z = A - (A - M) * (k + 1) / n
        bx(f"Step inside {k + 1}", FLOORS, "Timber light", P.W1, P.W2 - 0.055, P.F1 + 0.3 * k, P.F1 + 0.3 * (k + 1), M, z)
        bx(
            f"Step to the court {k + 1}",
            FLOORS,
            "Paving",
            P.W2 + 0.08,
            P.E0 - 0.08,
            P.F1 + 0.32 * k,
            P.F1 + 0.32 * (k + 1),
            P.COURT - 0.3,
            A - (A - P.COURT - P.PAVED) * (k + 1) / n,
        )
        bx(f"Step down to the kitchen {k + 1}", FLOORS, "Timber light", P.W1, P.W2, landing + 0.3 * k, landing + 0.3 * (k + 1), D, M - (M - D) * (k + 1) / n)
    for name, y, half in (
        ("guests", 16.7, 1.085),
        ("grandparents", 26.42, 1.612),
    ):  # a step of timber before their glass: from the court one steps in without a lip of stones
        bx(f"Threshold step of the {name}", FLOORS, "Timber", P.E0 - 0.70, P.E0 - 0.10, y - half, y + half, P.COURT - 0.1, M - 0.02)
    bx("Floor of the WC at the dining place", FLOORS, "Floor", P.E0, P.POWDER, P.EAST2, P.DINING, D - 0.5, D)
    bx("Floor of the lobby at the dining place", FLOORS, "Floor", P.POWDER, P.E1, P.EAST2, P.DINING, D - 0.5, D)
    # a hand rail beside every flight that an old hand closes around
    face = lambda x, side_: x + side_ * P.T / 2
    hand_rail("in the closed way", face(P.W1, 1), 1, P.F1, P.F1 + 1.2, A, M, post=True)
    hand_rail("to the court", P.W2 + 1.25, 0, P.F1 + 0.37, P.F1 + 1.28, A, P.COURT + P.PAVED)
    hand_rail("down to the kitchen", P.W2 - 0.10, -1, landing, landing + 1.2, M, D)
    x0, x1, y0, n = P.STEPS
    for k in range(n - 1):
        z = D - P.LIP - (D - P.LIP - P.GARDEN) * (k + 1) / n
        bx(f"Step to the garden {k + 1}", FLOORS, "Paving", x0, x1, y0 + P.STEPS_GO * k, y0 + P.STEPS_GO * (k + 1), P.GARDEN - 0.4, z)
    for name, y0, y1, z0, z1 in (("First ramp", a, b, A, M), ("Resting place", b, c, M, M), ("Second ramp", c, d, M, D)):
        foot = P.land(y1) - 0.45
        prism("Home", name, FLOORS, "Floor", [(P.E1, y0, foot), (P.E1, y1, foot), (P.E1, y1, z1), (P.E1, y0, z0)], (P.E2 - P.E1, 0, 0))
    # the upper room: floor, balcony, and the stair in the court
    wet_ = box(8.875, 29.67, 10.88, 31.445)  # the upper bath, between the faces of its walls
    plate("Floor of the upper room", FLOORS, "Floor boards", box(P.W2 - 0.075, P.KITCHEN - 0.075, P.E0 + 0.075, 37.96).difference(wet_), P.U - 0.28, 0.28)
    plate("Floor of the upper bath, under its membrane", FLOORS, "Timber", wet_, P.U - 0.28, 0.25)
    # one tiled tray through the whole room: it falls from the door to the grate of the shower, 6 mm over a metre
    x0_, y0_, x1_, y1_ = wet_.bounds
    for n_, p_, q_, z0_, z1_ in (("", x0_, 9.96, P.U, P.U - 0.006), (", in the shower", 9.96, x1_, P.U - 0.006, P.U - 0.006)):
        side_ = [(p_, y0_, P.U - 0.03), (q_, y0_, P.U - 0.03), (q_, y0_, z1_), (p_, y0_, z0_)]
        prism("Home", f"Floor of the upper bath, tiles falling to the grate{n_}", FLOORS, "Floor", side_, (0, y1_ - y0_, 0))
    # the balcony is a roof: a tray with a membrane that falls 1:80 to its outlet, and open boards on battens above it
    x0_, x1_, far_ = P.W2 - 0.075, P.E0 + 0.075, P.BACK + 0.06
    bx("Floor of the balcony, deck below the membrane", FLOORS, "Timber", x0_, x1_, 37.96, far_, P.U - 0.28, P.U - 0.13)
    fall_ = lambda x, y: P.U - 0.13 + (far_ - y) / 80
    plate("Membrane of the balcony", FLOORS, "Dark metal", box(x0_, 37.96, x1_, far_), fall_, 0.004)
    for k, x in enumerate((x0_ + 0.05, x0_ + 1.1, (x0_ + x1_) / 2, x1_ - 1.1, x1_ - 0.05), 1):
        prism(
            "Home",
            f"Batten of the balcony {k}",
            FLOORS,
            "Timber",
            [
                (x - 0.025, 37.96, fall_(0, 37.96) + 0.004),
                (x - 0.025, far_, fall_(0, far_) + 0.004),
                (x - 0.025, far_, P.U - 0.075),
                (x - 0.025, 37.96, P.U - 0.075),
            ],
            (0.05, 0, 0),
        )
    n_ = int((far_ - 37.96 + 0.006) / 0.096)
    for k in range(n_):
        y = 37.96 + (far_ - 37.96) * k / n_
        bx(f"Floor of the balcony, board {k + 1}", FLOORS, "Timber", x0_, x1_, y, y + (far_ - 37.96) / n_ - 0.005, P.U - 0.075, P.U - 0.05)
    x0, x1, y0, n, going = P.STAIR
    top = y0 + n * going
    for k in range(n):
        z = P.COURT + P.PAVED + (k + 1) * (P.U - P.COURT - P.PAVED) / (n + 1)
        bx(f"Stair to the upper room, tread {k + 1}", FLOORS, "Timber", x0, x1, y0 + going * k, y0 + going * (k + 1) + 0.01, z - 0.042, z)
    for x in (x0 + 0.05, x1 - 0.115):
        prism(
            "Home",
            f"Stair to the upper room, beam {x:.2f}",
            FRAME,
            "Timber",
            [(x, y0, P.COURT + P.PAVED + 0.05), (x, y0 + 0.3, P.COURT + P.PAVED + 0.05), (x, top, P.U - 0.42), (x, top, P.U - 0.12)],
            (0.065, 0, 0),
        )
    bx("Landing of the stair", FLOORS, "Timber", P.W2 + 0.06, P.UP + 1.02, top, P.KITCHEN - 0.075, P.U - 0.12, P.U)
    y0, y1 = P.CROSS  # across the court, without a step, under a light roof
    bx("Way across the court", FLOORS, "Paving", P.W2, P.E0, y0 + 0.1, y1 - 0.1, P.COURT - 0.4, M)


def top_of(floor):
    """Walls end at the ceiling of their terrace"""
    return P.EAVES[floor] + 0.36


def shape_of(n, w):
    """The wall without its openings, in its own plane"""
    z1 = w.top if w.top is not None else top_of(w.floor)
    if w.top is None and w.floor == P.D and (w.way == "y" and w.at in (P.W2, P.E0) or w.way == "x" and w.at in (P.KITCHEN, P.BACK) and w.a == P.W2):
        z1 = P.U - 0.28  # these carry the floor of the upper room
    if w.top is None and P.POWDER in (w.at, w.b):
        z1 = P.D + 2.55  # the small room at the dining place ends below the roof
    # where two outer walls meet, one of them ends 2 mm behind the face of the other: two faces in one place flicker, and turn black in a picture
    from_, to = w.a + 0.002 * (w.way == "y" and w.a == P.FRONT), w.b - 0.002 * (w.way == "y" and w.b == P.BACK)
    shape = box(from_, w.floor - (0.02 if w.floor < 1 else 0), to, z1)
    run = [from_ + (to - from_) * k / max(1, round((to - from_) / 0.05)) for k in range(max(1, round((to - from_) / 0.05)) + 1)]
    line = [(s, min(z1, P.seat(w, s) or z1)) for s in run]  # no part of a wall is higher than what lies on it
    shape = shape.intersection(Polygon([(from_, -9), *line, (to, -9)])).simplify(0.001)
    for a, b, sill, head, what in w.openings:
        shape = shape.difference(box(a, w.floor + sill - (0.05 if sill == 0 else 0), b, head_of(w, a, b, head)))
    return shape, z1


def head_of(w, a, b, head):
    """An opening ends below the lintel, whatever comes down upon the wall"""
    z1 = w.top if w.top is not None else top_of(w.floor)
    low = min([z1, *(q for q in (P.seat(w, a), P.seat(w, (a + b) / 2), P.seat(w, b)) if q is not None)])
    return min(w.floor + head, low - 0.12)


def lined(w):
    """+1 or -1: the side of a timber wall of the upper storey that looks into its rooms and carries the lining. 0: none"""
    return P.inward(w, (w.a + w.b) / 2) if w.floor == P.U and w.mat == "Boards" else 0


def inner_lining():
    """Painted boards on the inner face of the timber walls upstairs, so that wall and floor are told apart. Outside the boards stay as they are;
    in the bath the lining begins above the tiles"""
    tiles = {("x", P.KITCHEN): (8.875, P.E0), ("y", P.E0): (P.KITCHEN, 31.5)}
    for n, w in enumerate(P.WALLS, 1):
        side = lined(w)
        if not side:
            continue
        shape, _ = shape_of(n, w)
        for a, b, sill, head, _what in w.openings:  # the trim of each opening stays timber
            shape = shape.difference(box(a - 0.045, w.floor + sill - (0.045 if sill else 0.1), b + 0.045, head_of(w, a, b, head) + 0.045))
        others = [v for v in P.WALLS if v.floor == w.floor and v.way != w.way and abs(v.at - w.a) > 0.2 and abs(v.at - w.b) > 0.2]
        for v in others:  # a wall that runs into this one
            if v.a - 0.1 <= w.at <= v.b + 0.1:
                shape = shape.difference(box(v.lo, w.floor - 1, v.lo + v.t, w.floor + 5))
        if (w.way, w.at) in tiles:
            a, b = tiles[w.way, w.at]
            shape = shape.difference(box(a, w.floor - 1, b, w.floor + P.BATH_TILES))
        shape = shape.intersection(box(-9, w.floor, 99, w.floor + P.CLEAR))  # up to the flat ceilings
        if (w.way, w.at) == ("y", P.E0):
            shape = shape.difference(box(P.KITCHEN, w.floor, 30.62, w.floor + 2.2))  # the tiles of the shower reach higher
        face = w.lo + w.t if side > 0 else w.lo - P.LINED
        for i, q in enumerate((q for q in polys(shape) if q.area > 0.01), 1):
            pt = (lambda s, z, face=face: (s, face, z)) if w.way == "x" else (lambda s, z, face=face: (face, s, z))
            prism(
                "Home",
                f"Lining boards, wall {n}.{i}",
                WALLS,
                "Lining boards",
                [pt(s, z) for s, z in list(q.exterior.coords)[:-1]],
                (0, P.LINED, 0) if w.way == "x" else (P.LINED, 0, 0),
                [[pt(s, z) for s, z in list(h.coords)[:-1]] for h in q.interiors],
            )


def edge_of_the_terrace():
    """A low kerb along the dining place, so that no wheel and no stick slips off; beyond it lies the bed (plan.bank_bed)"""
    posts = sorted(y for x, y in P.POSTS if abs(x - P.E2) < 0.25 and 34.0 < y < P.CHAMBER[3])
    ends = [34.2, *(v for y in posts for v in (y - 0.09, y + 0.09)), P.CHAMBER[3]]
    for n, (a, b) in enumerate(((a, b) for a, b in zip(ends[::2], ends[1::2]) if b - a > 0.1), 1):
        floor = P.D if b <= P.BACK else P.D - P.LIP  # the boards outside lie a lip lower
        bx(f"Kerb of the terrace beside the pond {n}", FENCES, "Timber", P.E2 - 0.07, P.E2 - 0.01, a, b, floor, P.D + 0.075)


def child_catches():
    """Every outer door, and every window that opens lower than 1.0 m, has a second catch at 1.50 m, which a child of three does not reach: the home
    is what holds a small child, the stream and the pond are open. (Louvres pass no child.)"""
    for n, w in enumerate(P.WALLS, 1):
        for a, b, sill, head, what in w.openings:
            if not (what == "front door" or what.startswith(("door", "slide", "glass"))) or sill >= 1.0 or head < 1.6:
                continue
            inner = P.inward(w, (a + b) / 2)
            if not inner:
                continue
            face = (w.lo + w.t if inner > 0 else w.lo) + (inner * P.LINED if lined(w) else 0.0)
            across = sorted((face, face + inner * 0.018))
            z = w.floor + 1.50
            name = f"Catch a child cannot open, wall {n} at {(a + b) / 2:.2f}"
            # beside the opening, on the side where nothing stands on the wall
            taken = [
                box(v.a, v.lo, v.b, v.lo + v.t) if v.way == "x" else box(v.lo, v.a, v.lo + v.t, v.b)
                for v in P.WALLS
                if v is not w and abs(v.floor - w.floor) < 1.0
            ]
            taken += [box(6.6, 31.4, 7.4, 32.9), box(5.11, 31.6, 5.19, 32.6)]  # the tall cupboards of the kitchen, the mirror of the parents
            m = 0.046 if lined(w) else 0.006  # upstairs there is no lining beside an opening, where its trim is
            trim = [(a_ - m, b_ + m) for a_, b_, *_ in w.openings]
            for s0 in (b + 0.07, a - 0.108, b + 0.2, a - 0.24, b + 0.4, a - 0.44, b + 0.012, a - 0.050):
                q = (s0, s0 + 0.038, *across) if w.way == "x" else (*across, s0, s0 + 0.038)
                clear = not any(s0 < b_ and s0 + 0.038 > a_ for a_, b_ in trim) and w.a <= s0 and s0 + 0.038 <= w.b
                if clear and not any(t.intersection(box(q[0], q[2], q[1], q[3])).area > 1e-5 for t in taken):
                    break
            else:
                raise SystemExit(f"{name}: no bare wall beside the opening for it; give it a place in house.child_catches()")
            bx(name, OPEN, "Bronze", *q, z, z + 0.05)


def walls():
    for n, w in enumerate(P.WALLS, 1):
        name = f"Wall {n}"
        shape, z1 = shape_of(n, w)
        lo = w.lo
        for i, q in enumerate(polys(shape)):
            pt = (lambda s, z: (s, lo, z)) if w.way == "x" else (lambda s, z: (lo, s, z))
            out = [pt(s, z) for s, z in list(q.exterior.coords)[:-1]]
            prism(
                "Home",
                name if i == 0 else f"{name} {i + 1}",
                WALLS,
                w.mat,
                out,
                (0, w.t, 0) if w.way == "x" else (w.t, 0, 0),
                [[pt(s, z) for s, z in list(h.coords)[:-1]] for h in q.interiors],
            )
        for a, b, sill, head, what in w.openings:
            opening(n, w, a, b, w.floor + sill, head_of(w, a, b, head) - w.floor - sill, what)


def beside(w, s, d):
    """How much wall is bare from the edge s of an opening, going the way d: up to the next wall that runs into this one, or the next opening"""
    stops = [(v.lo if d > 0 else v.lo + v.t) for v in P.WALLS if v.way != w.way and abs(v.floor - w.floor) < 1.0 and v.a - 0.2 < w.at < v.b + 0.2]
    stops += [p if d > 0 else q for p, q, *_ in w.openings]
    return min(((t - s) * d for t in stops if (t - s) * d >= -0.001), default=9.0)


def storm_shutters(n, w, a, b, z, h, inner, inward, box_):
    """No glass: leaves of steel that close from inside and hold back what a cyclone throws. Open, they are slid aside and lie flat on the wall beside
    the opening, painted like it: nothing stands into the room at the height of a head. Where the wall beside is short, they lie over each other"""
    room = {-1: beside(w, a, -1), 1: beside(w, b, 1)}
    edge = {-1: a, 1: b}
    share = {d: (b - a) / 2 for d in room}
    for d in room:
        if room[d] < 0.3:  # no wall on this side: both leaves go to the other
            share = {d: 0.0, -d: b - a}
    for d, side_ in ((-1, "left"), (1, "right")):
        if not share[d]:
            continue
        leaves = max(1, math.ceil(share[d] / (room[d] - 0.015)))
        wide, s = share[d] / leaves, edge[d]
        for k in range(leaves):
            tag_ = f"Steel shutter, wall {n} {a:.2f}, {side_} {k + 1}"
            along = sorted((s + 0.008 * d, s + (wide + 0.008) * d))
            face = inner + inward * 0.022 * k
            box_(f"{tag_}, leaf", OPEN, "Wall", *along, face, face + inward * 0.02, z - 0.02, z + h + 0.02)
            if k + 1 == leaves:  # the others are drawn by their edge
                grip = sorted((s + (wide - 0.05) * d, s + (wide - 0.02) * d))
                box_(f"{tag_}, grip", OPEN, "Steel", *grip, face + inward * 0.02, face + inward * 0.03, z + h / 2 - 0.05, z + h / 2 + 0.05)
        track = sorted((edge[d] - (b - a) / 2 * d, edge[d] + (wide + 0.012) * d))
        for k, zz in ((1, z - 0.045), (2, z + h + 0.02)):
            box_(f"Steel shutter, wall {n} {a:.2f}, {side_}, track {k}", OPEN, "Steel", *track, inner, inner + inward * 0.022 * leaves, zz, zz + 0.025)


def opening(n, w, a, b, z, h, what):
    """What is built into one opening of a wall"""
    lo = w.lo
    mid = lo + w.t / 2
    at = lambda s, off=0.0: (s, mid + off, z) if w.way == "x" else (mid + off, s, z)
    turn = "n" if w.way == "x" else "e"
    box_ = lambda n_, tag, m, s0, s1, t0, t1, z0, z1: bx(n_, tag, m, *((s0, s1, *sorted((t0, t1))) if w.way == "x" else (*sorted((t0, t1)), s0, s1)), z0, z1)
    if what in ("louvre", "high", "vent", "storm"):
        inward = P.inward(w, (a + b) / 2)
        n_ = max(1, round((b - a) / 0.8))
        low = 0.70 if what == "louvre" and z - w.floor < 1.2 and h > 1.2 else 0.0  # two banks: the lower closes by itself while the upper gives air
        face = mid - inward * w.t / 2  # the face of the wall towards the weather. Between two rooms the blades stand in the middle
        for k in range(n_):
            for z0, high_ in ((0.0, low), (low, h - low)) if low else ((0.0, h),):
                px, py, pz = at(a + (b - a) * k / n_, face + inward * 0.031 - mid if inward else 0.0)
                put("Shutter", louvre(round((b - a) / n_, 3), round(high_, 3)), px, py, pz + z0, turn, OPEN)
        if not inward:
            return
        if what == "storm":
            storm_shutters(n, w, a, b, z, h, mid + inward * w.t / 2, inward, box_)
            return
        pairs = max(1, math.ceil((b - a) / 2.4))
        half = (b - a) / pairs / 2
        comp = sash(round(half + 0.0175, 3), round(h, 3))
        for k in range(pairs):  # behind every shutter is glass, and every window opens: two sashes on two tracks, one drawn in part open
            for j, (s, depth) in enumerate(((a + 2 * half * k, 0.072), (a + 2 * half * k + half - 0.0175 - 0.6 * half, 0.098)), 1):
                put(f"Sash, wall {n} {a:.2f}, {j}", comp, *at(s, face + inward * depth - mid), turn, OPEN)
    elif what == "glass":  # half of it stands open
        n_ = P.PANELS[round(b - a, 3)]
        each = (b - a) / n_
        for k in range(n_):
            s = k % ((n_ + 1) // 2)
            put("Glass door", glazed(round(each, 3), round(h, 3)), *at(a + each * min(s, n_ - 1), 0.055 * (1 if k >= n_ // 2 else -1) * 0.5), turn, OPEN)
    elif what == "servery":  # three panes that fold aside, and a counter on both sides
        each = (b - a) / 3
        for k in range(3):
            x_, y_, z_ = at(a + each * min(k, 1), 0.055 * (k - 1))
            put("Servery window", glazed(round(each, 3), round(h - 0.04, 3)), x_, y_, z_ + 0.04, turn, OPEN)  # it stands on the counter
        bx("Counter of the servery", THINGS, "Stone light", lo - 0.32, lo + w.t + 0.32, a + 0.002, b - 0.002, z, z + 0.04)  # it lies on the sill
    elif what == "slide":
        slide(n, w, a, b, z, h)
    elif "door" in what:
        hinged(n, w, a, b, z, h, what)


def is_private(w, s):
    """The room of the two beside a door in which one wants to be alone, if there is one: -1 the low side, +1 the high side, 0 none"""
    for side_, room in zip((-1, 1), P.sides(w, s)):
        if room and ("bath" in room or room.startswith("WC")):
            return side_
    return 0


def slide(n, w, a, b, z, h):
    """The leaf runs on a rail before the wall. Here it stands open; a catch with a lock holds it, and in a bath a coin frees it from outside"""
    name, lo = f"Wall {n}", w.lo
    size, out = round(b - a - P.JAMB + 0.05, 3), 0.028
    toward_high = (w.way, w.at) == ("y", P.BATH)  # which way the leaf goes, and on which side of the wall it runs
    s0 = b + 0.02 if toward_high else a - size - 0.02
    face = lo + w.t + out if toward_high else lo - out
    q = (face - 0.02, face + 0.02)
    part = lambda n_, m, p, r, z0_, z1_, t0=q[0], t1=q[1]: bx(
        f"Sliding door, {name}, {n_}", OPEN, m, *((p, r, t0, t1) if w.way == "x" else (t0, t1, p, r)), z0_, z1_
    )
    part("leaf", "Timber", s0, s0 + size, z + 0.008, z + h - 0.02)
    grip = (s0 + 0.04, s0 + 0.07) if toward_high else (s0 + size - 0.07, s0 + size - 0.04)
    part("handle in", "Bronze", *grip, z + 0.90, z + 1.20, q[1], q[1] + 0.012)
    part("handle out", "Bronze", *grip, z + 0.90, z + 1.20, q[0] - 0.012, q[0])
    part("latch", "Steel", *((s0, s0 + 0.004) if toward_high else (s0 + size - 0.004, s0 + size)), z + 0.98, z + 1.08, face - 0.008, face + 0.008)
    if is_private(w, (a + b) / 2):
        part("lock, turn and coin release", "Bronze", *grip, z + 0.84, z + 0.87, q[0] - 0.012, q[1] + 0.012)
    part("rail", "Dark metal", min(a, s0), max(b, s0 + size), z + h - 0.02, z + h + 0.04, *((lo + w.t, face + 0.02) if toward_high else (face - 0.02, lo)))


def hinged(n, w, a, b, z, h, what):
    name, lo = f"Wall {n}", w.lo
    mid = lo + w.t / 2
    at = lambda s: (s, mid, z) if w.way == "x" else (mid, s, z)
    turn = "n" if w.way == "x" else "e"
    j, half = P.JAMB / 2, 0.02  # the frame, and half a leaf: open, it lies with its face at the frame
    front = what == "front door"
    x, y, z_ = at(a + j) if front else at(b - j - half if "other" in what else a + j + half)
    for part, p, q, low, up in (("l", a, a + j, z, z + h - 0.03), ("r", b - j, b, z, z + h - 0.03), ("head", a, b, z + h - 0.03, z + h)):
        across = lo - 0.004, lo + w.t + 0.004
        bx(f"Door frame, {name} {a:.2f}, {part}", OPEN, "Timber", *((p, q, *across) if w.way == "x" else (*across, p, q)), low, up)
    turned = turn if front else {"n": "ew", "e": "sn"}[turn]["back" in what]
    private, room = 0, is_private(w, (a + b) / 2)
    if room and not front:  # which face of the open leaf looks into that room when it is closed
        ex, ey = TURN[turned]
        swing = 1 if ex[1 if w.way == "x" else 0] > 0 else -1
        u = (-1 if "other" in what else 1) * (1 if w.way == "x" else 1)
        inside = (-u if swing == room else u) * (ey[0] if w.way == "x" else ey[1])
        private = 1 if inside > 0 else -1
    comp = leaf(round(b - a - P.JAMB, 3), round(h - 0.06, 3), private, front)
    put("Front door" if front else "Door", comp, x, y, z_, turned, OPEN)


# the beams of timber that the roofs lie on beside the walls: (name, the eave, x, x, y, y)
_e = P.E2 - 0.1
BEAMS = (
    ("Beam in front", P.EAVES[P.A], P.W2 + 0.1, _e - 0.065, 8.435, 8.565),
    ("Beam at the porch", P.EAVES[P.A], _e - 0.065, _e + 0.065, 8.5, 14.5),
    ("Beam along the ramps", P.EAVES[P.M], _e - 0.065, _e + 0.065, 14.9, 28.6),
    ("Beam of the dining place, at the water", P.EAVES[P.D], _e - 0.065, _e + 0.065, 30.2, 39.4),
    ("Beam of the dining place, to the pool", P.EAVES[P.D], P.E0 + 0.1, _e - 0.065, 39.235, 39.365),
    ("Beam of the dining place, behind", P.EAVES[P.D], P.E0 + 0.1, _e - 0.065, 30.235, 30.365),
)


def frame():
    for k, (x, y) in enumerate(P.POSTS, 1):
        foot = P.gallery(y) if x > 15 else P.A if y < P.F1 else P.D
        if any(
            w.mat == "Stone" and abs((w.way == "x" and y or x) - (w.lo + w.t / 2)) <= w.t / 2 and w.a - 0.07 <= (x if w.way == "x" else y) <= w.b + 0.07
            for w in P.WALLS
        ):
            continue  # it would stand inside a wall of block: the wall carries what the post would
        shoe(f"Post {k}", x, y, foot)
        under = min(
            (eave - 0.09 for _, eave, x0, x1, y0, y1 in BEAMS if x0 - 0.02 <= x <= x1 + 0.02 and y0 - 0.02 <= y <= y1 + 0.02), default=P.eave_at(x, y) + 0.09
        )
        bx(f"Post {k}", FRAME, "Timber", x - 0.07, x + 0.07, y - 0.07, y + 0.07, foot + 0.05, under)  # a beam lies on its head
    for name, eave, *b in BEAMS:
        bx(name, FRAME, "Timber", *b, eave - 0.09, eave + 0.095)  # its top under the rafters
    for name, x, y, z0, z1 in (
        ("balcony", P.W2 + 0.1, 39.3, P.U - 0.05, 4.45),
        ("balcony", P.E0 - 0.1, 39.3, P.U - 0.05, 4.45),
        ("landing", P.W2 + 0.17, 28.46, P.COURT, 4.40),  # under the eave beam of the landing
        ("landing", P.UP + 0.95, 28.46, P.COURT, 4.40),
    ):
        shoe(f"Post of the {name} {x:.2f}", x, y + 0.01, z0)
        bx(f"Post of the {name} {x:.2f}", FRAME, "Timber", x - 0.07, x + 0.07, y - 0.06, y + 0.08, z0 + 0.05, z1)
    x0, x1, y0, n, going = P.STAIR
    y1, rise = y0 + n * going, (P.U - P.COURT) / (n * going)
    over = lambda x, y: P.COURT + 2.42 + rise * (y - y0)
    a, b, c, d = x0 - 0.07, x1 + 0.07, y0 - 0.18, 28.30
    plate("Roof over the stair", ROOF, "Roof", box(a, c, b, d), over, 0.05)
    plate(
        "Lining under the roof of the stair", ROOF, "Ceiling", box(a + 0.06, c + 0.05, b - 0.06, d), lambda x, y: over(x, y) - P.LINING, P.LINING
    )  # no bare metal over one's head
    for x in (a + 0.01, b - 0.06):  # two steel frames carry it, on posts at the foot and at the landing
        prism(
            "Home",
            f"Steel of the stair roof {x:.2f}",
            FRAME,
            "Dark metal",
            [(x, c, over(x, c) - 0.10), (x, d, over(x, d) - 0.10), (x, d, over(x, d)), (x, c, over(x, c))],
            (0.05, 0, 0),
        )
        for y in (y0 - 0.10, 28.05):
            bx(f"Post of the stair roof {x:.2f} {y:.1f}", FRAME, "Dark metal", x, x + 0.05, y, y + 0.05, P.COURT + P.PAVED, over(x, y) - 0.06)
    x0, x1, y0, y1, z, slope = P.PORCH
    # boards under it, as under every eave: nobody comes home under bare sheet, and rain is not loud. The sheet lies that much higher
    plate("Porch roof", ROOF, "Roof", box(x0, y0, x1, y1), lambda x, y: z + 0.02 + slope * (y - y0), 0.06)
    plate("Ceiling of the porch roof", ROOF, "Ceiling", box(x0 + 0.015, y0 + 0.015, x1 - 0.015, y1), lambda x, y: z + slope * (y - y0), 0.02)
    bx("Beam of the porch roof", FRAME, "Timber", x0 + 0.1, x1 - 0.1, y0 + 0.21, y0 + 0.275, z - 0.12, z + 0.006)
    for k, x in enumerate((2.0, 4.5, 7.6, 10.1, x1 - 0.17), 1):
        shoe(f"Post of the porch {k}", x, y0 + 0.245, 0.0)
        bx(f"Post of the porch {k}", FRAME, "Timber", x - 0.07, x + 0.07, y0 + 0.175, y0 + 0.315, 0.05, z - 0.12)
    y0, y1 = P.CROSS  # a light roof of glass over the way across the court
    for name, y in (("street", y0), ("sea", y1)):  # from wall to wall, and what lies across rests on them
        low = 0.0 if name == "street" else 0.09
        bx(f"Beam over the way across, {name}", FRAME, "Timber", P.W2 + 0.055, P.E0 - 0.1, y - 0.0425, y + 0.0425, 1.62 - low, 1.835 - low)
    for k in range(5):
        x = P.W2 + 0.12 + k * 1.015
        side_ = [(x, y0 - 0.05, 1.835), (x, y1 + 0.05, 1.745), (x, y1 + 0.05, 1.835), (x, y0 - 0.05, 1.925)]
        prism("Home", f"Rafter over the way across {k + 1}", FRAME, "Timber", side_, (0.045, 0, 0))
    plate(
        "Glass roof over the way across",
        ROOF,
        "Glass",
        box(P.W2 + 0.06, y0 - 0.07, P.E0 - 0.11, y1 + 0.07),
        lambda x, y: 1.925 - 0.09 * (y - y0) / (y1 - y0),  # below the rafter ends of the two roofs that reach over it
        0.02,
    )


# ---- roofs
def planes(rect, eave):
    """The four sides of a hipped roof: (outline, a, b, c) with z = a x + b y + c on it"""
    x0, x1, y0, y1 = rect
    h, m, e = min(x1 - x0, y1 - y0) / 2, P.SLOPE, eave
    r = [(x0 + h, y0 + h), (x0 + h, y1 - h)] if x1 - x0 <= y1 - y0 else [(x0 + h, y0 + h), (x1 - h, y0 + h)]
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if x1 - x0 <= y1 - y0:
        s = [[c[0], c[1], r[0]], [c[1], c[2], r[1], r[0]], [c[2], c[3], r[1]], [c[3], c[0], r[0], r[1]]]
    else:
        s = [[c[0], c[1], r[1], r[0]], [c[1], c[2], r[1]], [c[2], c[3], r[0], r[1]], [c[3], c[0], r[0]]]
    eq = [(0, m, e - m * y0), (-m, 0, e + m * x1), (0, -m, e + m * y1), (m, 0, e - m * x0)]
    return [(Polygon(q), *k) for q, k in zip(s, eq)]


def above(p, q):
    """Where plane q lies above plane p, as a half of the world"""
    a, b, c = (q[i] - p[i] for i in (1, 2, 3))
    n = math.hypot(a, b)
    if n < 1e-9:
        return box(-99, -99, 199, 199) if c > 1e-6 else Polygon()
    ux, uy, d = a / n, b / n, -c / n
    x, y = ux * d, uy * d
    L = 300
    return Polygon([(x - uy * L, y + ux * L), (x + uy * L, y - ux * L), (x + uy * L + ux * L, y - ux * L + uy * L), (x - uy * L + ux * L, y + ux * L + uy * L)])


def seen_roofs(roofs):
    """seen() for each roof, worked out once: the trades ask at every step along their runs"""
    return roofs_seen(tuple(roofs.items()))


@functools.cache
def roofs_seen(items):
    return list(_seen(dict(items)))


def _seen(roofs):
    """What one sees of each roof. A roof ends where another one lies above it; a lower terrace goes on below the higher one, up to its wall."""
    all_ = {n: [(q[0].intersection(box(r.clip[0], r.clip[2], r.clip[1], r.clip[3])), *q[1:]) for q in planes(r.rect, r.eave)] for n, r in roofs.items()}
    order = list(all_)
    for n, ps in all_.items():
        for k, p in enumerate(ps):
            region = p[0]
            for m, qs in all_.items():
                if m == n:
                    continue
                x0, x1, y0, y1 = roofs[m].walls
                reach = box(x0, y0, x1, y1) if roofs[m].eave > roofs[n].eave else box(-99, -99, 199, 199)
                for q in qs:
                    same = max(abs(p[i] - q[i]) for i in (1, 2, 3)) < 1e-6
                    hide = q[0] if same and order.index(m) < order.index(n) else Polygon() if same else q[0].intersection(above(p, q))
                    region = region.difference(hide.intersection(reach))
                    if roofs[m].eave > roofs[n].eave:  # past the wall it goes on under the higher roof, as long as there is room for both
                        near = above(p, q).difference(above((p[0], p[1], p[2], p[3] + 0.32), q))
                        region = region.difference(q[0].intersection(near))
            for higher in roofs.values():
                rect, wall = higher.rect, higher.walls[3]
                if higher.eave > roofs[n].eave and abs(roofs[n].walls[2] - wall) < 1.8 and rect[0] < roofs[n].rect[1] and rect[1] > roofs[n].rect[0]:
                    # it begins at the wall of the terrace above. Before that wall it only shows where it rises out of the roof of that terrace
                    before = region.intersection(box(-9, -9, 99, wall - 0.05))
                    rises = unary_union([before.intersection(q[0]).intersection(above(q, p)) for q in planes(rect, higher.eave)])
                    region = unary_union([region.difference(before), rises])
            if n == "second_kitchen":  # its eave would run through the landing of the stair
                region = region.difference(box(P.W2 - 0.07, 28.3, 9.0, P.KITCHEN + 0.2))
            if n == "second_kitchen":
                region = region.difference(box(6.55, 27.4, 6.7, 27.62))  # where the wall goes on past the eave of the suites
            if n == "water":  # nor into the floor of the upper room
                region = region.difference(box(10.9, 29.5, 11.03, 30.0))
            yield n, k, region, p[1:]


SIDES = ("street", "stream", "sea", "left")
# walls beside an open place, above which one would look into the roof: the way they run, their line, from, to, floor
OPEN_BESIDE = (
    ("x", 9.9, P.W2, P.E1, P.A),
    ("y", P.W2, P.FRONT, 9.9, P.A),
    ("y", P.E1, 9.9, P.F1, P.A),
    ("y", P.E1, P.F1, P.CROSS[0], P.M),
    ("y", P.E1, P.CROSS[1], P.EAST2, P.M),
    ("x", P.CROSS[0], P.E0, P.E1, P.M),
    ("x", P.CROSS[1], P.E0, P.E1, P.M),
    ("x", P.EAST2, P.E0, P.E1, P.M),
    ("x", P.KITCHEN, P.W2, P.E0, P.U),
    ("x", 37.9, P.W2, P.E0, P.U),
)


# walls that end below their roof with a room beyond that has its own flat ceiling: boards from the top of the wall to the roof, or one looks into
# the roof space over that room. The way they run, their line, from, to, floor, the top of the wall
ABOVE_LOW_WALLS = (("x", 30.17, P.E0 + 0.15, P.E1, P.D, P.D + 2.55),)  # from the inner face of the wall that goes on upwards


def under_a_higher_roof():
    """The stretches of outer walls that end below the lining of the roof above them, because that roof belongs to a higher terrace: the slot between
    would let birds, possums and driven rain into the roof. So would the space between the rafters over a wall with a flat ceiling behind it: no lining
    runs up there that would close it. (way, line, from, to, floor, top of the wall)"""
    out, ceilings = [], flat_ceilings().values()
    for w in P.WALLS:
        top_ = w.top if w.top is not None else top_of(w.floor)
        mid, run = w.lo + w.t / 2, []
        for k in range(int((w.b - w.a) / 0.05) + 1):
            s = min(w.a + 0.05 * k, w.b)
            top = min(top_, P.seat(w, s) or top_)
            roof = P.roof_under(*((s, mid) if w.way == "x" else (mid, s)), w.floor)
            inner = P.inward(w, min(max(s, w.a + 0.02), w.b - 0.02))
            behind = (s, mid + inner * (w.t / 2 + 0.15)) if w.way == "x" else (mid + inner * (w.t / 2 + 0.15), s)
            void = any(x0 < behind[0] < x1 and y0 < behind[1] < y1 and abs(under - top) < 1.2 for x0, x1, y0, y1, under in ceilings)
            if inner and roof is not None and roof - top < 0.8 and (top + 0.01 < roof - P.RAFTER_SEAT - P.LINING or void and roof - top > 0.15):
                run.append((s, top))
                continue
            if len(run) > 6:  # a shorter one is a corner that the flashing closes
                out.append((w.way, mid, run[0][0], run[-1][0], w.floor, min(t for _, t in run)))
            run = []
        if len(run) > 6:  # a shorter one is a corner that the flashing closes
            out.append((w.way, mid, run[0][0], run[-1][0], w.floor, min(t for _, t in run)))
    joined = []
    for one in out:  # where another wall meets this one, the boards run on across its end
        last = joined[-1] if joined else None
        if last and (last[0], last[1], last[4]) == (one[0], one[1], one[4]) and one[2] - last[3] <= 0.15:
            joined[-1] = (*last[:3], one[3], last[4], min(last[5], one[5]))
        else:
            joined.append(one)
    # the wall was tried every 50 mm: the boards reach that much further at both ends
    return [(way, line, max(a - 0.05, 0), b + 0.05, floor, top) for way, line, a, b, floor, top in joined]


def saddle(plane, xa, xb, eave, gap):
    """A folded sheet on the lowest corner of a roof, from the slope to the wall close behind its eave. It falls along the eave to the gutter
    round the corner, 1 in 7, so no rain and no leaf comes into the slot. Returns the ground it covers"""
    top = lambda x, y: plane(x, y) + P.SHEET + 0.002
    fall = 0.15
    up = fall * (xb - xa) / (plane(xa, eave - 1) - plane(xa, eave))  # so far up the slope it meets the sheet
    lies = lambda x: top(xa, eave) + fall * (x - xa)
    lip = xa - 0.01  # over the edge of the sheet, into the gutter
    name, t = "Roof saddle at the wall of the upper room", 0.002
    prism("Home", name, ROOF, "Roof", [(x, y, lies(x)) for x, y in ((lip, eave), (xa, eave), (xb, eave - up), (xb, eave + gap), (lip, eave + gap))], (0, 0, t))
    at_wall = [(x, eave + gap - t, lies(x) + z) for x, z in ((lip, t), (xb, t), (xb, 0.10), (lip, 0.10))]
    prism("Home", f"{name}, turned up the wall", ROOF, "Roof", at_wall, (0, t, 0))
    end = [(xb - t, eave - up, lies(xb)), (xb - t, eave, top(xa, eave)), (xb - t, eave + gap, top(xa, eave)), (xb - t, eave + gap, lies(xb))]
    prism("Home", f"{name}, end", ROOF, "Roof", end, (t, 0, 0))
    return Polygon([(lip, eave), (xb, eave - up), (xb, eave + gap), (lip, eave + gap)])


def close_the_roof(got):
    """Boards from the top of a wall to the underside of the roof, so that no bird and no storm gets into it"""

    def under(x, y, which=max, above=-9.0):
        hit = [a * x + b * y + c for region, (a, b, c) in got.values() if region.buffer(0.02).contains(Point(x, y))]
        return which((z for z in hit if z > above), default=-9) - 0.002

    made = []  # (way, line, what is boarded there): two boards in one place flicker black
    for n, (way, line, a, b, floor, *tops) in enumerate((*OPEN_BESIDE, *ABOVE_LOW_WALLS, *under_a_higher_roof()), 1):
        run = [a + (b - a) * k / 60 for k in range(61)]
        at = lambda s, off=0.0: (s, line + off) if way == "x" else (line + off, s)
        foot = []  # where the wall or the beam below ends
        for s in run:
            seats = [P.roof_under(*at(s, off), floor) for off in (-0.055, 0.055)]
            foot.append(tops[0] if tops else min([top_of(floor) - 0.01, *(z - P.RAFTER_SEAT for z in seats if z is not None)]))
        # beside a higher terrace the boards go to the first roof above the wall: a roof that runs below its top closes nothing there
        high = [max(z + 0.001, under(*at(s), min, z + 0.05) if tops else under(*at(s))) for s, z in zip(run, foot)]
        shape = Polygon([*zip(run, foot), *reversed(list(zip(run, high)))]).buffer(0)
        for region, (ra, rb, rc) in got.values():  # a lower roof runs through: they are cut round it
            inside = [s for s in run if region.buffer(0.05).covers(Point(*at(s)))]  # a plane carried further cuts where no roof is
            if len(inside) > 1:
                z = lambda s, ra=ra, rb=rb, rc=rc: ra * at(s)[0] + rb * at(s)[1] + rc
                band = [(s, z(s) + BATTEN - 0.02) for s in inside] + [(s, z(s) + P.SHEET + 0.045) for s in reversed(inside)]
                shape = shape.difference(Polygon(band).buffer(0))
        for region, (ra, rb, rc) in got.values():  # past the low edge of a roof the boards stay under its gutter
            g = ra if way == "x" else rb
            if abs(g) < 0.01:
                continue
            x0, y0, x1, y1 = region.bounds
            edge = (x0 if g > 0 else x1) if way == "x" else (y0 if g > 0 else y1)
            if not (a < edge < b and region.buffer(0.02).covers(Point(*at(edge)))):
                continue
            x, y = at(edge)
            z, out = ra * x + rb * y + rc, edge - 0.15 if g > 0 else edge + 0.15
            shape = shape.difference(box(min(edge, out), z - 0.12, max(edge, out), z + 0.2))
        thick = 0.10
        for _name, _eave, x0, x1, y0, y1 in BEAMS:  # boards end at a beam that runs along them: thinner, up to its face
            face, from_, to = (y0, x0, x1) if way == "x" else (x0, y0, y1)
            if line - 0.05 < face < line + 0.05 and from_ < b and to > a:
                thick = min(thick, face - (line - 0.05))
        whole = unary_union(  # a sliver at a junction is closed by the flashing
            [q for q in polys(shape.simplify(0.004)) if q.area > 0.012 and q.bounds[2] - q.bounds[0] > 0.32]
        )
        there = [done for way_, line_, done in made if way_ == way and abs(line_ - line) < 0.099]
        new = [q for q in polys(whole.difference(unary_union(there))) if q.area > 0.002]
        made.append((way, line, unary_union(new)))
        for i, q in enumerate(new, 1):
            pt = (lambda s, z: (s, line - 0.05, z)) if way == "x" else (lambda s, z: (line - 0.05, s, z))
            prism(
                "Home",
                f"Boards up to the roof {n}.{i}",
                WALLS,
                "Timber light",
                [pt(s, z) for s, z in list(q.exterior.coords)[:-1]],
                (0, thick, 0) if way == "x" else (thick, 0, 0),
            )


def walled(way, at, a, b, floor):
    """Whether a wall stands along most of this side of a room"""
    covered = sum(max(0.0, min(b, w.b) - max(a, w.a)) for w in P.WALLS if w.way == way and abs(w.at - at) < 0.2 and abs(w.floor - floor) < 1.0)
    return covered > 0.6 * (b - a)


def inset(way, at, a, b, floor, towards):
    """How far the face of the wall on this side of a room stands into it, so that no slot stays between ceiling and wall. towards: +1 or -1, the side of the room"""
    if not walled(way, at, a, b, floor):
        return 0.0
    faces = [
        ((w.lo + w.t) - at) if towards > 0 else at - w.lo
        for w in P.WALLS
        if w.way == way and abs(w.at - at) < 0.2 and abs(w.floor - floor) < 1.0 and min(b, w.b) > max(a, w.a)
    ]
    return max(0.0, min(faces))


STEP_HEAD = 2.79  # the underside of the ceiling over the steps of the closed way, above its lower floor


def flat_ceilings():
    """A flat ceiling with insulation closes each room and each way indoors, with a void above it for cables and ducts; the open places look up into the
    roof. Along a wall it ends at the face of the wall; where a room is open to the next, the two ceilings meet: {name: (x0, x1, y0, y1, underside)}"""
    wet_rooms = ("Laundry, technical", "Helper's bath", "Guests' bath", "Grandparents' bath", "Bath 1", "Bath 2", "Second kitchen", "WC", "Upper bath")
    out = {}
    for name in dict.fromkeys((*P.COOL, *wet_rooms, *P.WAYS_INSIDE, "WC at the dining place")):
        x0, x1, y0, y1, floor = P.ROOMS[name]
        under = 1.40 if name in ("Kitchen", "Living") else floor + P.CLEAR  # below the upper room it hangs 120 mm under the floor
        if name == "Closed way":  # over the steps: it stays level with the head of the opening above them, so one walks down with 2.0 m over the nosings
            under = floor + STEP_HEAD
        if name == "WC at the dining place" or name == "Lobby at the dining place":
            under = floor + 2.45
        if name == "Lobby at the dining place":  # the room is measured from where one stands; its ceiling runs to the wall
            x0 = min(x0, *(w.lo + w.t for w in P.WALLS if w.way == "y" and abs(w.at - P.POWDER) < 0.05))
        out[name] = (
            x0 + inset("y", x0, y0, y1, floor, 1),
            x1 - inset("y", x1, y0, y1, floor, -1),
            y0 + inset("x", y0, x0, x1, floor, 1),
            y1 - inset("x", y1, x0, x1, floor, -1),
            under,
        )
    return out


BRIDGE_END = 19.0  # the far end of the bridge, where the trail begins
BATTEN = 0.035  # structure/ draws them, from the plane of the roof upwards
HX, HY = P.SPOTS["Grill of the cooking place outside"]
FLUE = box(HX - 0.24, HY - 0.08, HX - 0.08, HY + 0.08)  # the flue of the grill passes through the roof in its collar


def deep_rafters(name):
    """Where, under this roof, a rafter is deeper than the lining lies below the plane: as strips in plan"""
    if not importlib.util.find_spec("structure"):
        return Polygon()
    design = importlib.import_module("structure.design")
    _faces, rafters, hips, *_ = design.roof_framing()
    r = P.ROOFS[name]  # its own hips and ridges, as structure/ lays them: they end a hand's breadth before the corner and before a wall
    within = box(max(r.rect[0], r.clip[0]) + 0.1, max(r.rect[2], r.clip[2]) + 0.1, min(r.rect[1], r.clip[1]) - 0.1, min(r.rect[3], r.clip[3]) - 0.1)
    strips = [LineString([h["p"], h["q"]]).buffer(0.0245, cap_style=3).intersection(within) for h in hips if h["roof"] == name]
    for r in rafters:
        wide, deep = design.RAFTER[r["size"]]
        if r["roof"] == name and deep > P.RAFTER_SEAT + 0.001:
            g = r["at"]
            strips.append(box(r["s0"], g - wide / 2, r["s1"], g + wide / 2) if r["way"] == "x" else box(g - wide / 2, r["s0"], g + wide / 2, r["s1"]))
    return unary_union(strips) if strips else Polygon()


def hips_of(name):
    """The lines of the hips and ridges of this roof, as structure/ lays them"""
    if not importlib.util.find_spec("structure"):
        return Polygon()
    _faces, _rafters, hips, *_ = importlib.import_module("structure.design").roof_framing()
    return unary_union([LineString([h["p"], h["q"]]) for h in hips if h["roof"] == name])


def cover_strips(name, x0, x1, y0, y1, under):
    """Where a wall runs up under a raked roof and ends a little below the ceiling of the room, one would see the raw boards above it: a painted strip stands on
    the wall, flush with its face. A gap up to 30 mm is a shadow line"""
    k = 0
    for w in P.WALLS:
        top_ = w.top if w.top is not None else top_of(w.floor)
        a, b, edges = (max(w.a, x0), min(w.b, x1), (y0, y1)) if w.way == "x" else (max(w.a, y0), min(w.b, y1), (x0, x1))
        if not 0 < under - w.floor < 3.2 or b - a < 0.1:
            continue
        thin = min(0.012, (w.t - 0.1) / 2)
        for face, inside in ((w.lo, 0), (w.lo + w.t - thin, 1)):  # the room lies before the lower or behind the upper face
            if abs(edges[1 - inside] - (face + inside * thin)) > 0.02:
                continue
            tops = [(a + (b - a) * i / 100, min(top_, P.seat(w, a + (b - a) * i / 100) or top_)) for i in range(101)]
            low = [(s, z) for s, z in tops if 0.03 < under - z < 0.4]
            if len(low) < 3:
                continue
            k += 1
            at = (lambda s, z, face=face: (s, face, z)) if w.way == "x" else (lambda s, z, face=face: (face, s, z))
            ring = [at(*q) for q in low] + [at(low[-1][0], under), at(low[0][0], under)]
            prism("Home", f"Cover strip below the ceiling, {name} {k}", WALLS, "Wall", ring, (0, thin, 0) if w.way == "x" else (thin, 0, 0))


def open_ends(name):
    """Where a lower roof ends under a higher one, at the step of the terraces, beside its outer walls and with no wall there: between its lining and
    its sheet one would look into it from the street side, and birds would move in. (from x, to x, from y, to y)"""
    r, out = P.ROOFS[name], []
    high = lambda x, y: r.eave + P.SLOPE * min(x - r.rect[0], r.rect[1] - x)
    shut = standing(lambda x, y: high(x, y) - P.RAFTER_SEAT, 0.0)
    steps = [q.walls[3] for q in P.ROOFS.values() if q.eave > r.eave]
    for g in polys(unary_union([region.buffer(1e-6) for n, _k, region, _p in seen_roofs(P.ROOFS) if n == name])):
        for (xa, ya), (xb, yb) in zip(g.exterior.coords, g.exterior.coords[1:]):
            if abs(ya - yb) > 2e-3 or not any(abs(ya - y) < 0.12 for y in steps):
                continue
            for x0, x1 in (
                (r.rect[0] + 0.019, r.walls[0] - 0.1),
                (r.walls[1] + 0.1, min(r.rect[1], P.TIMBER_TO.get(name, 99)) - 0.019),
            ):  # to the left and to the right of the house
                x0, x1 = max(x0, min(xa, xb)), min(x1, max(xa, xb))
                if x1 - x0 > 0.05 and shut.intersection(LineString([(x0, ya + 0.01), (x1, ya + 0.01)])).length < 0.5 * (x1 - x0):
                    out.append((x0, x1, ya))
    inner = max((y for *_, y in out), default=0.0) + 0.019  # where the edge jumps, the boards still meet
    return [(x0, x1, y, inner) for x0, x1, y in sorted(out)]


@functools.cache
def pieces_of_walls():
    """Every 50 mm of every wall: (its two faces, how high it reaches there, its place in plan). The walls stand still, and many ask"""
    out = []
    for w in P.WALLS:
        top = w.top if w.top is not None else top_of(w.floor)
        n = max(1, round((w.b - w.a) / 0.05))
        for k in range(n):
            a, b = w.a + (w.b - w.a) * k / n, w.a + (w.b - w.a) * (k + 1) / n
            s = (a + b) / 2
            faces = [(s, q) if w.way == "x" else (q, s) for q in (w.lo, w.lo + w.t)]
            place = box(a - 0.012, w.lo, b + 0.012, w.lo + w.t) if w.way == "x" else box(w.lo, a - 0.012, w.lo + w.t, b + 0.012)
            out.append((faces, min(top, P.seat(w, s) or top), place))
    return out


def standing(plane, over):
    """Where, in plan, a wall rises above this plane (by more than over): there the roof or its lining ends at the face of the wall"""
    out = [place for faces, high, place in pieces_of_walls() if high > min(plane(*p) for p in faces) + over]
    for x in (P.W2 - 0.085, P.E0 - 0.025):  # the solid sides of the balcony, see upper_rails()
        if plane(x, 38.65) + over < P.U + 1.08:
            out.append(box(x, 37.9, x + 0.11, P.BACK))
    return unary_union(out)


def roofs():
    # what the raked linings are cut for, each with the heights that it fills: what stands in the storey below cuts no lining of the storey above
    always, low = -math.inf, P.U + 2.0
    seen_ = [(n, region.buffer(0.02), plane) for n, _k, region, plane in seen_roofs(P.ROOFS)]
    boards = []  # (place, the roof up to which the boards there go), as close_the_roof() draws them
    for way, line, a, b, _floor, *tops in (*OPEN_BESIDE, *ABOVE_LOW_WALLS, *under_a_higher_roof()):
        for k in range(60):
            s0, s1 = a + (b - a) * k / 60, a + (b - a) * (k + 1) / 60
            place = box(s0, line - 0.05, s1, line + 0.05) if way == "x" else box(line - 0.05, s0, line + 0.05, s1)
            for s in (s0, (s0 + s1) / 2, s1):
                x, y = (s, line) if way == "x" else (line, s)
                over = [(pa * x + pb * y + pc, n) for n, region, (pa, pb, pc) in seen_ if region.contains(Point(x, y))]
                over = [h for h in over if not tops or h[0] > tops[0] + 0.05]
                if over:
                    boards.append((place, (min if tops else max)(over)[1]))
    boards = {n: unary_union([q for q, m in boards if m == n]) for n in P.ROOFS}
    fills = [
        (box(x - 0.07, y - 0.07, x + 0.07, y + 0.07), always, 4.49)
        for x, y in ((P.W2 + 0.21, 28.47), (P.UP + 0.95 - 0.07, 28.47), (P.W2 + 0.17, 28.47), (8.75, 28.47))
    ]  # the posts of the landing
    fills += [
        (box(P.W2 + 0.03, 39.255, P.E0 - 0.03, 39.345), 4.45, 4.62),
        (box(P.W2 + 0.07, 28.415, P.E0 - 0.055, 28.505), 4.40, 4.49),
    ]  # the eave beams of the upper roof
    fills += [
        (box(x - 0.045, y0_, x + 0.045, y1_), z, z + 0.19)
        for x, y0_, y1_, z in ((P.W2 + 0.1, 37.85, 39.4, 4.45), (P.E0 - 0.1, 37.85, 39.4, 4.45), (P.E0 - 0.1, 28.42, 29.66, 4.31))
    ]  # side beams, outrigger
    fills += [(box(4.43, P.KITCHEN, P.W2 - 0.055, P.KITCHEN + 0.15), always, low)]  # the small gable above the second kitchen
    ends = {n: open_ends(n) for n in P.ROOFS}
    for n, those in ends.items():
        for m, (xa, xb, ya, yb) in enumerate(those, 1):  # a board closes the end of a lower roof under a higher one, from the lining to the sheet
            r = P.ROOFS[n]
            high = lambda x, r=r: r.eave + P.SLOPE * min(x - r.rect[0], r.rect[1] - x)
            pts = [(x, ya, high(x) - P.RAFTER_SEAT - P.LINING) for x in (xa, xb)] + [(x, ya, high(x) + BATTEN) for x in (xb, xa)]
            prism("Home", f"Fascia {n}, end under the higher roof {m}", FRAME, "Timber", pts, (0, yb - ya, 0))
    got = {}
    for n, k, region, (a, b, c) in seen_roofs(P.ROOFS):
        plane = lambda x, y, a=a, b=b, c=c: a * x + b * y + c
        plate(
            f"Roof {n}, side to the {SIDES[k]}",
            ROOF,
            "Roof",
            region.difference(FLUE).difference(standing(plane, BATTEN + 0.001)),
            lambda x, y, f=plane: f(x, y) + BATTEN,
            P.SHEET - BATTEN,
        )  # on its battens
        timbered = region.intersection(box(-99, -99, P.TIMBER_TO.get(n, 99), 199))  # as far as its fascia and lining go
        lining = timbered.buffer(-0.024, join_style=2)  # it ends at the hips and ridges
        x0, x1, y0, y1 = P.ROOFS[n].rect
        x1 = min(x1, P.TIMBER_TO.get(n, 99))
        near = unary_union([box(x - 0.2, y - 0.2, x + 0.2, y + 0.2) for x in (x0, x1) for y in (y0, y1)] + [hips_of(n).buffer(0.06)])
        lining = lining.union(timbered.intersection(near).intersection(box(x0 + 0.024, y0 + 0.024, x1 - 0.024, y1 - 0.024)))  # up to the side of the hip
        for xa, xb, ya, yb in ends[n]:
            lining = lining.difference(box(xa, ya - 0.1, xb, yb))
        lining = lining.difference(FLUE)
        whole = lining
        low = min((plane(*q) for g in polys(region) for q in g.exterior.coords), default=0.0)
        for x0, x1, y0, y1, under in FLAT.values():  # the raked lining ends where a flat ceiling of its own storey begins
            if under < low - 0.6:
                continue  # a ceiling of the storey below
            over = lining.intersection(box(x0, y0, x1, y1))
            if not over.is_empty and plane(over.centroid.x, over.centroid.y) > under:
                lining = lining.difference(box(x0 - 0.03, y0 - 0.03, x1 + 0.03, y1 + 0.03))
        if lining is not whole:  # slivers left beside a flat ceiling hang from nothing
            lining = MultiPolygon([q for q in polys(lining) if q.area > 0.25])
        under_all = lambda x, y, f=plane: f(x, y) - P.RAFTER_SEAT - P.LINING
        lining = lining.difference(standing(under_all, 0.001))
        lining = lining.difference(boards[n])
        for fill, bottom, top in fills:
            over = lining.intersection(fill)
            if not over.is_empty and bottom < under_all(over.centroid.x, over.centroid.y) + P.LINING and top > under_all(over.centroid.x, over.centroid.y):
                lining = lining.difference(fill)
        for _n, eave, x0, x1, y0, y1 in BEAMS:  # it ends at a beam that reaches up to it, and runs on over one that stays below
            if eave + 0.095 > max(under_all(x, y) for x in (x0, x1) for y in (y0, y1)):
                lining = lining.difference(box(x0, y0, x1, y1))
        lining = lining.difference(deep_rafters(n))  # and at the beams that are deeper than the others
        lining = MultiPolygon([q for q in polys(lining) if q.area > 0.05 and not q.buffer(-0.018).is_empty])  # a strip of 36 mm still closes a slot
        plate(f"Ceiling {n}, side to the {SIDES[k]}", ROOF, "Ceiling", lining, under_all, P.LINING)
        got[n, k] = region, (a, b, c)
        # a fascia board closes every eave from the lining to the sheet: no bird, bat or driven rain gets in between
        x0, x1, y0, y1 = P.ROOFS[n].rect
        x1 = min(x1, P.TIMBER_TO.get(n, 99))
        rim = Polygon() if timbered.is_empty else timbered.boundary.intersection(box(x0, y0, x1, y1).exterior.buffer(0.002))
        edge = rim.difference(standing(under_all, 0.001))
        m = 0
        for run in (g for g in getattr(edge, "geoms", [edge]) if g.geom_type == "LineString"):
            for p, q in zip(run.coords, list(run.coords)[1:]):
                if math.dist(p, q) < 0.09:
                    continue
                along_x = abs(p[1] - q[1]) < 1e-3
                if not along_x:  # the boards along x run through, those across end against them
                    step = 0.019 if q[1] > p[1] else -0.019
                    p, q = (p[0], p[1] + step), (q[0], q[1] - step)
                m += 1
                inward = (0.019 if p[0] < (x0 + x1) / 2 else -0.019, 0, 0) if abs(p[0] - q[0]) < 1e-3 else (0, 0.019 if p[1] < (y0 + y1) / 2 else -0.019, 0)
                pts = [(*p, under_all(*p)), (*q, under_all(*q)), (*q, plane(*q) + BATTEN), (*p, plane(*p) + BATTEN)]
                prism("Home", f"Fascia {n}, side to the {SIDES[k]} {m}", FRAME, "Timber", pts, inward)
        ribs = []
        x0, y0, x1, y1 = region.bounds if not region.is_empty else (0, 0, 0, 0)
        if a == 0:
            ribs = [LineString([(x, y0 - 1), (x, y1 + 1)]) for x in [x0 + 0.15 + 0.305 * i for i in range(int((x1 - x0) / 0.305) + 1)]]
        else:
            ribs = [LineString([(x0 - 1, y), (x1 + 1, y)]) for y in [y0 + 0.15 + 0.305 * i for i in range(int((y1 - y0) / 0.305) + 1)]]
        lines = unary_union([r.intersection(region.buffer(-0.02)).buffer(0.012, cap_style=2) for r in ribs]) if ribs else Polygon()
        lines = lines.difference(FLUE.buffer(0.012))
        lines = lines.difference(standing(plane, 0.10))
        for roof, xa, xb, gap in P.SADDLES if SIDES[k] == "sea" else ():
            if roof == n:
                lines = lines.difference(saddle(plane, xa, xb, region.bounds[3], gap).buffer(0.01))
        plate(f"Seams {n}, side to the {SIDES[k]}", ROOF, "Roof seam", lines, lambda x, y, f=plane: f(x, y) + 0.10, 0.025)
    for k, (q, a, b, c) in enumerate(planes(P.GATE, 2.42)):  # the gate is a little higher than the wall
        plate(f"Roof over the gate, side to the {SIDES[k]}", ROOF, "Roof", q, lambda x, y, a=a, b=b, c=c: a * x + b * y + c + P.LINING, 0.08 - P.LINING)
        plate(
            f"Ceiling of the roof over the gate, side to the {SIDES[k]}", ROOF, "Ceiling", q, lambda x, y, a=a, b=b, c=c: a * x + b * y + c, P.LINING
        )  # boards on the rafters
    close_the_roof(got)
    panel, run = 0, 1.134 / math.hypot(1, P.SLOPE)  # solar panels: the left slopes look north, the right one of the suites south
    for n, k in (("suites", 3), ("second_kitchen", 3), ("parents", 3), ("suites", 1)):
        region, (a, b, c) = got[n, k]
        x0, x1 = P.ROOFS[n].rect[:2]
        low = region.bounds[1] + 0.25
        for row in range(5):
            for i in range(12):
                y = low + i * 1.78
                x = (x1 - 0.35 - (row + 1) * (run + 0.03)) if k == 1 else (x0 + 0.35 + row * (run + 0.03))
                q = box(x, y, x + run, y + 1.762)
                if region.buffer(-0.10).contains(q):
                    panel += 1
                    for e_ in (0.20, run - 0.24):  # across the seams, which run down the slope: clamped on them, and water runs under
                        rail = box(x + e_, y, x + e_ + 0.04, y + 1.762)
                        plate(
                            f"Rail of solar panel {panel}, {e_:.1f}", SUN, "Steel", rail, lambda x, y, a=a, b=b, c=c: a * x + b * y + c + P.SHEET + 0.025, 0.045
                        )
                    plate(f"Solar panel {'south' if k == 1 else 'north'} {panel}", SUN, "Solar", q, lambda x, y, a=a, b=b, c=c: a * x + b * y + c + 0.17, 0.035)
    # where the roof of the second kitchen ends and that of the parents rises to the upper room, a small gable closes the step
    low = lambda x: P.EAVES[P.D] + P.SLOPE * (P.ROOFS["second_kitchen"].rect[1] - x) + P.SHEET
    high = lambda x: P.EAVES[P.D] + P.SLOPE * (x - P.ROOFS["parents"].rect[0]) + BATTEN
    a = (sum(P.ROOFS[q].rect[i] for q, i in (("second_kitchen", 1), ("parents", 0))) + (P.SHEET - BATTEN) / P.SLOPE) / 2  # where the two meet
    b = P.W2 - 0.055
    prism(
        "Home",
        "Small gable above the second kitchen",
        WALLS,
        "Wall",
        [(a, P.KITCHEN, low(a)), (b, P.KITCHEN, low(b)), (b, P.KITCHEN, high(b))],
        (0, 0.15, 0),
    )
    for name, (x0, x1, y0, y1, under) in FLAT.items():
        high = under + (0.026 if under == 1.40 else 0.045 if under > 4 else 0.08)  # upstairs the rafters come close above it
        through_ = []
        if under < P.U + 1:  # they rise from the kitchens and end below the floor of the upper storey or beside it: no ceiling up there is cut for them
            through_ += [box(10.52, 29.7, 10.85, 30.02)]  # the duct in the corner of the kitchen
            through_ += [box(10.42, 29.72, 10.85, 31.09)]  # the pipes of the bath above, closed from below by their box of hoop pine
            through_ += [box(7.515, 29.935, 7.685, 30.105), box(3.365, 26.925, 3.535, 27.095)]  # the ducts of the two hoods, over their chimneys
        for w in P.WALLS:
            top = w.top if w.top is not None else top_of(w.floor)
            if w.floor < under and top > under + 0.002 and min(top, P.seat(w, (w.a + w.b) / 2) or top) > under + 0.002:
                through_.append(box(w.a, w.lo, w.b, w.lo + w.t) if w.way == "x" else box(w.lo, w.a, w.lo + w.t, w.b))
        if name == "Closed way":
            high = under + 0.03  # the rafters come down close behind it
        plate_ = box(x0, y0, x1, y1)
        for x2, x3, y2, y3, other in FLAT.values():  # where rooms are open to each other no strip is left between their ceilings
            if abs(other - under) < 0.01:
                if 0.005 < y2 - y1 < 0.12 and min(x1, x3) > max(x0, x2):
                    plate_ = plate_.union(box(max(x0, x2), y1, min(x1, x3), y2))
                if 0.005 < x2 - x1 < 0.12 and min(y1, y3) > max(y0, y2):
                    plate_ = plate_.union(box(x1, max(y0, y2), x2, min(y1, y3)))
        plate(f"Flat ceiling, {name}", ROOF, "White", plate_.difference(unary_union(through_)), under, high - under)
        cover_strips(name, x0, x1, y0, y1, under)
    return panel


FLAT = flat_ceilings()


def piers_in_the_water():
    """The granite piers of the bridge stand on the shell, through shelves and water: structure/ says where"""
    if not importlib.util.find_spec("structure"):
        return Polygon()
    return unary_union([Point(x, y).buffer(0.128) for x, y in importlib.import_module("structure.design").BRIDGE_PIERS])


def boulder(kind):
    """A stone of about one metre, as three rough slices. The picture puts a real one in its place, just as large and turned the same way."""
    import random

    r = random.Random(kind)
    n, wide = 9, [r.uniform(0.80, 1.08) for _ in range(9)]
    slices = []
    for name, z0, z1, s in (("foot", 0.0, 0.22, 1.0), ("body", 0.22, 0.44, 0.88), ("top", 0.44, 0.60, 0.58)):
        slices.append(
            solids.solid(
                name,
                "Rock",
                [(0.50 * s * wide[k] * math.cos(2 * math.pi * k / n), 0.38 * s * wide[k] * math.sin(2 * math.pi * k / n), z0) for k in range(n)],
                (0, 0, z1 - z0),
            )
        )
    return define(f"Boulder {kind + 1}", slices)


def around_the_skimmer(name, tag, mat, shape, z0, thick):
    """A plate that leaves the niche of the skimmer free: each cut is (outline, from, to)"""
    cuts = [(box(*q), za, zb) for q, za, zb in P.SKIMMER_NICHE]
    here = shape.intersection(unary_union([c for c, _, _ in cuts]))
    if here.area < 1e-4:
        return plate(name, tag, mat, shape, z0, thick)
    plate(name, tag, mat, shape.difference(unary_union([c for c, _, _ in cuts])), z0, thick)
    levels = sorted({z0, z0 + thick, *(z for _, za, zb in cuts for z in (za, zb) if z0 < z < z0 + thick)})
    for k, (p, q) in enumerate(zip(levels, levels[1:]), 1):
        taken = [c for c, za, zb in cuts if za < (p + q) / 2 < zb]
        plate(f"{name}, at the skimmer {k}", tag, mat, here.difference(unary_union(taken)) if taken else here, p, q - p)


def water():
    piers = piers_in_the_water()
    pools = [P.stream(*p[:2]) for p in P.POOLS]
    every, done = unary_union(pools), Polygon()
    for k, (shape, (y0, y1, level)) in enumerate(zip(pools, P.POOLS)):
        floors, last = P.depths(k), k + 1 == len(pools)
        deep = floors[-1][1]
        outer = shape.buffer(0.10)
        # the rim stands 50 mm above the water, save where it spills: over the fall, and over the grate of the overflow
        spills = box(P.centre(y1) - P.SPILL / 2, y1 - 0.3, P.centre(y1) + P.SPILL / 2, y1 + 0.3) if not last else box(15.0, 46.0, 16.2, 46.65)
        rim = outer.difference(every).difference(done).difference(piers)
        around_the_skimmer(f"Rim of pool {k + 1}", WATER, "Pebbles", rim.difference(spills), level - deep - 0.12, deep + 0.17)
        plate(f"Rim of pool {k + 1}, spill", WATER, "Pebbles", rim.intersection(spills), level - deep - 0.12, deep + 0.11)
        for n, (inset, down) in enumerate(floors):  # from the bank inwards: a shelf for plants, then deeper
            ring_ = shape.buffer(-inset) if inset else shape
            inner = shape.buffer(-floors[n + 1][0]) if n + 1 < len(floors) else Polygon()
            what = "Shelf" if n + 1 < len(floors) else "Bed"
            plate(
                f"{what} of pool {k + 1}" + (f", {n + 1}" if len(floors) > 2 and what == "Shelf" else ""),
                WATER,
                "Pebbles",
                ring_.difference(inner).difference(piers),
                level - deep - 0.12,
                deep + 0.12 - down,
            )
        if not last:
            c, half, nxt = P.centre(y1), P.SPILL / 2, P.POOLS[k + 1][2]
            plate(f"Stone of fall {k + 1}", WATER, "Rock", box(c - half - 0.05, y1, c + half + 0.05, y1 + 0.16), nxt - 0.5, level - 0.012 - nxt + 0.5)
            # the water comes down as one thin sheet, and a second one before a part of it
            for n, (a, b, off) in enumerate(((-0.92, -0.34, 0.0), (-0.18, 0.56, 0.03), (0.72, 0.94, 0.01)), 1):
                bx(
                    f"Fall {k + 1}, sheet {n}",
                    WATER,
                    "Falling water",
                    c + a * half,
                    c + b * half,
                    y1 + 0.162 + off,
                    y1 + 0.180 + off,
                    nxt - 0.02,
                    level + 0.004,
                )
        seen_ = shape.intersection(box(0, y0 + 0.17, 20, 50)) if k else shape
        plate(f"Water of pool {k + 1}", WATER, "Water", seen_.difference(piers), level - 0.03, 0.03)
        done = done.union(outer)
    for n, (x, y, z, size, turn, kind) in enumerate(P.boulders(), 1):
        c, s = size * math.cos(turn), size * math.sin(turn)
        solids.place("Home", f"Stone {n}", WATER, boulder(kind), [[c, -s, 0, x], [s, c, 0, y], [0, 0, size, z], [0, 0, 0, 1]])
    a, b, c, d = P.SWIM
    z = P.GARDEN
    ring_ = lambda out, in_: box(a - out, c - out, b + out, d + out).difference(box(a - in_, c - in_, b + in_, d + in_))
    plate("Swimming pool, shell", WATER, "Concrete", ring_(0.215, 0.015), z - P.SWIM_DEEP - 0.3, P.SWIM_DEEP + 0.26)
    plate("Swimming pool, mosaic on the walls", WATER, "Pool tile", ring_(0.015, 0.0), z - P.SWIM_DEEP, P.SWIM_DEEP - 0.04)
    plate("Coping of the swimming pool", WATER, "Granite", ring_(0.38, -0.02), z - 0.04, 0.04)  # honed, with a round edge that a hand holds
    bx("Swimming pool, floor of the shell", WATER, "Concrete", a - 0.015, b + 0.015, c - 0.015, d + 0.015, z - P.SWIM_DEEP - 0.3, z - P.SWIM_DEEP - 0.015)
    bx("Swimming pool, floor", WATER, "Pool tile", a, b, c, d, z - P.SWIM_DEEP - 0.015, z - P.SWIM_DEEP)
    for k in range(4):  # one walks into the water, on the line of the gate
        bx(
            f"Swimming pool, step {k + 1}",
            WATER,
            "Pool tile",
            P.TO_THE_SEA - 0.75,
            P.TO_THE_SEA + 0.75,
            c + 0.3 * k,
            c + 0.3 * (k + 1),
            z - P.SWIM_DEEP,
            z - 0.27 * (k + 1),
        )
    x = P.TO_THE_SEA + 0.62
    for name, y, foot, top in (("dry", c - 0.10, z - 0.02, z + 0.90), ("wet", c + 1.05, z - 1.08, z + 0.12)):
        bx(f"Hand rail of the pool, {name}", FENCES, "Steel", x, x + 0.034, y, y + 0.034, foot, top)
    prism(
        "Home",
        "Hand rail of the pool",
        FENCES,
        "Steel",
        [(x, c - 0.10, z + 0.90), (x + 0.034, c - 0.10, z + 0.90), (x + 0.034, c - 0.10, z + 0.934), (x, c - 0.10, z + 0.934)],
        (0, 1.19, -0.78),
    )
    bx("Swimming pool, water", WATER, "Pool water", a, b, c, d, P.SWIM_LEVEL - 0.03, P.SWIM_LEVEL)


POSTED = [(x, y) for x, y in P.POSTS]  # where a post stands already: a fence ends at it, and needs none of its own there


def post(name, x, y, foot, top, half=0.015, mat="Bronze green"):
    """A post on the floor, with its base plate"""
    bx(name, FENCES, mat, x - half, x + half, y - half, y + half, foot + 0.008, top)
    bx(f"{name}, base plate", FENCES, mat, x - 0.05, x + 0.05, y - 0.05, y + 0.05, foot, foot + 0.008)


def bars(name, a, b, z_of, high=P.FENCE_HIGH, foot=None, mat="Timber", rods=False, low=0.05, posts=True, apart=1.5, floor=None):
    """Upright bars with less than 0.10 m between them, and nothing to climb on, carried by posts on the floor at both ends and at most `apart` between.
    z_of: the line that the fence follows; floor: what it stands on, when that is another, as under the rail of a stair; foot: where the bars begin.
    Where a post of the house stands in the line, the fence ends at its faces"""
    L = math.dist(a, b)
    along = 0 if abs(b[0] - a[0]) > abs(b[1] - a[1]) else 1
    for q in sorted(P.POSTS, key=lambda q: q[along]):  # the post carries what comes to it
        if abs(q[1 - along] - a[1 - along]) < 0.09 and min(a[along], b[along]) + 0.07 < q[along] < max(a[along], b[along]) - 0.07:
            s = math.copysign(0.07, b[along] - a[along])
            end = lambda v, along=along, a=a: (v, a[1]) if along == 0 else (a[0], v)
            bars(name, a, end(q[along] - s), z_of, high, foot, mat, rods, low, posts, apart, floor)
            bars(f"{name}, on {end(q[along] + s)[along]:.1f}", end(q[along] + s), b, z_of, high, foot, mat, rods, low, posts, apart, floor)
            return
    n = max(1, math.ceil(L / (0.106 if rods else 0.135)))
    mat, thick = ("Bronze green", 0.012) if rods else (mat, 0.042)
    at = lambda s: (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)
    hx, hy = (0.021, 0.0155) if along == 0 else (0.0155, 0.021)  # balusters of 42 x 31, rails of 66 x 42, as shops sell them
    if rods:  # rods of 12 mm and flat rails of 38 x 12 in stainless steel, coated in the dull green of old bronze: they step back before the leaves
        hx = hy = 0.006
    stands = []
    if posts:
        half = 0.015 if rods else 0.022
        m = max(1, math.ceil((L - 0.1) / apart))
        for k in range(m + 1):
            s = (half + (L - 2 * half) * k / m) / L
            x, y = at(s)
            if any(math.hypot(x - p, y - q) < 0.12 for p, q in POSTED):
                continue
            POSTED.append((x, y))
            stands.append(s)
            # the rail lies on the post: two faces at one height would show as one
            post(f"{name}, post {k + 1}", x, y, (floor or z_of)(x, y), z_of(x, y) + high - thick, half, "Bronze green" if rods else mat)
    for k in range(n + 1):
        s = min(1, max(0, k / n))
        if any(abs(s - q) * L < (0.015 if rods else 0.022) + max(hx, hy) for q in stands):
            continue
        x, y = at(s)
        z = z_of(x, y)
        bx(f"{name}, bar {k + 1}", FENCES, mat, x - hx, x + hx, y - hy, y + hy, z + low + 0.01 if foot is None else foot, z + high - thick)
    za, zb = z_of(*a), z_of(*b)
    ux, uy = ((b[1] - a[1]) / L * (0.019 if rods else 0.033), (b[0] - a[0]) / L * (0.019 if rods else 0.033))
    for what, z in (("rail", high - thick), ("foot", low)):
        if what == "foot" and foot is not None:
            continue
        lo = [(a[0] - ux, a[1] - uy, za + z), (a[0] + ux, a[1] + uy, za + z)]
        prism("Home", f"{name}, {what}", FENCES, mat, [*lo, (*lo[1][:2], za + z + thick), (*lo[0][:2], za + z + thick)], (b[0] - a[0], b[1] - a[1], zb - za))


def gate(what, hinge_at, latch_at, floor_at, title=None):
    """A gate to water, in a line along x or y: two hinges, a closer that shuts it from anywhere, and a latch that catches by itself, pulled open at
    1.50 m above the floor, where no small child reaches. hinge_at, latch_at: the two posts; floor_at: what lies below a point along the line"""
    name = title or f"Gate to the water, {what}"
    k = 0 if abs(latch_at[0] - hinge_at[0]) > abs(latch_at[1] - hinge_at[1]) else 1
    d = 1 if latch_at[k] > hinge_at[k] else -1
    line, h0, l0 = hinge_at[1 - k], hinge_at[k], latch_at[k]
    pt = lambda s: (s, line) if k == 0 else (line, s)
    floor = max(floor_at(h0), floor_at(l0))  # on a slope the leaf stands level with the higher post
    for n, (s, top) in enumerate(((h0, P.FENCE_HIGH + 0.02), (l0, 1.58)), 1):  # they stand clear above the rail of the leaf
        POSTED.append(pt(s))
        post(f"Post of the {f'gate at the {what}' if title else f'gate to the {what}'} {n}", *pt(s), floor_at(s), floor + top, 0.025)
    a, b = h0 + 0.04 * d, l0 - 0.04 * d
    bars(name, pt(a), pt(b), lambda x, y: floor, rods=True, posts=False, low=0.04)
    part = lambda n_, s0, s1, t0, t1, z0, z1, m="Steel": bx(
        f"{name}, {n_}",
        FENCES,
        m,
        *((*sorted((s0, s1)), line + t0, line + t1) if k == 0 else (line + t0, line + t1, *sorted((s0, s1)))),
        floor + z0,
        floor + z1,
    )
    for n, (z0, z1) in enumerate(((0.040, 0.075), (P.FENCE_HIGH - 0.025, P.FENCE_HIGH)), 1):
        part(f"hinge {n}", h0 + 0.015 * d, a + 0.03 * d, -0.012, 0.012, z0, z1)
    part("closer", h0 + 0.015 * d, a + 0.16 * d, 0.019, 0.035, 0.040, 0.085)
    part("latch, body", l0 - 0.027 * d, l0 - 0.052 * d, -0.015, 0.015, 1.05, 1.54)
    part("latch, release", l0 - 0.027 * d, l0 - 0.052 * d, -0.022, 0.022, 1.54, 1.58)
    part("latch, striker", b - 0.02 * d, l0 - 0.045 * d, -0.012, 0.012, 1.14, 1.19)
    part("latch, striker stem", b - 0.02 * d, b - 0.002 * d, -0.006, 0.006, 0.052, 1.14, "Bronze green")


def channel(name, k, line, lo, hi, floor, deep=0.12, wide=0.030):
    """A channel of stainless steel, sunk flush: the glass stands 100 mm deep in it, and no foot is seen"""
    for side_, t0, t1 in (("left cheek", -wide, -0.008), ("right cheek", 0.008, wide), ("bed", -0.008, 0.008)):
        top = floor + 0.001 if side_ != "bed" else floor - 0.10
        bx(
            f"Channel of the {name}, {side_}",
            GROUND,
            "Steel",
            *((lo, hi, line + t0, line + t1) if k == 0 else (line + t0, line + t1, lo, hi)),
            floor - deep,
            top,
        )


def glass_run(name, k, line, lo, hi, floor, tight=None, top=1.20):
    """Clear panes from lo to hi along x (k = 0) or y, in their channel"""
    for n, (a, b) in enumerate(panes(lo, hi, tight=tight), 1):
        bx(
            f"Glass fence to the {name} {n}",
            FENCES,
            "Glass",
            *((a, b, line - 0.006, line + 0.006) if k == 0 else (line - 0.006, line + 0.006, a, b)),
            floor - 0.10,
            floor + top,
        )
        for m, (p, q) in enumerate(((a, a + 0.03), (b - 0.03, b)), 1):  # wedges hold each pane in the channel
            bx(
                f"Wedge of the glass, {name} {n}.{m}",
                GROUND,
                "Dark metal",
                *((p, q, line - 0.008, line + 0.008) if k == 0 else (line - 0.008, line + 0.008, p, q)),
                floor - 0.03,
                floor,
            )
    channel(f"glass, {name}", k, line, lo, hi, floor)


def panes(a, b, gap=0.035, tight=None):
    """Fills a line with glass as the shops sell it: the same width all along and one other, and gaps too narrow for a head. tight: the end at which no gap is left"""
    if tight == "end":
        return [(round(a + b - hi, 4), round(a + b - lo, 4)) for lo, hi in reversed(panes(a, b, gap, "start"))]
    ends = 0 if tight else 1
    best = None
    for n in range(1, 40):
        for w in P.PANES:
            for last in P.PANES:
                g = (b - a - (n - 1) * w - last) / (n + ends)
                if 0.018 <= g <= 0.085:
                    worth = abs(g - gap) - w / 10 - last / 40
                    best = min(best or (9,), (worth, n, w, last, g))
    if len(best or ()) < 5:
        raise SystemExit(f"house.py: no glass of the shops fills {b - a:.2f} m. Move an end of this fence.")
    _, n, w, last, g = best
    out, x = [], a + g * ends
    for k in range(n):
        wide = last if k == n - 1 else w
        out.append((round(x, 4), round(x + wide, 4)))
        x += wide + g
    return out


def sign_for_resuscitation():
    """A board of 300 x 450 with what one knows it by: a heading, the figure who kneels beside the one who lies, and lines of what to do"""
    ink = lambda n, u0, u1, v0, v1: block(n, "Dark metal", u0, u1, -0.001, 0.0, v0, v1)
    lines = ((0.17, 0.11), (0.13, 0.095), (0.09, 0.11), (0.05, 0.08))
    return define(
        "Sign for resuscitation",
        [
            block("board", "White", -0.15, 0.15, 0.0, 0.006, 0.0, 0.45),
            ink("heading", -0.12, 0.12, 0.385, 0.425),
            ink("who lies, head", -0.11, -0.07, 0.228, 0.268),
            ink("who lies, body", -0.062, 0.11, 0.228, 0.256),
            ink("who kneels, head", 0.01, 0.05, 0.335, 0.375),
            ink("who kneels, back", 0.014, 0.062, 0.268, 0.330),
            ink("who kneels, arms", -0.022, 0.014, 0.256, 0.315),
            *(ink(f"line {k}", -half, half, v, v + 0.014) for k, (v, half) in enumerate(lines, 1)),
        ],
    )


def pool_gate(name, k, line, g0, g1, wet):
    """A gate of glass in the fence of the swimming pool, along x (k = 0) or y. It hangs from the pane at g0, closes by itself, opens away from the
    water and latches by itself at g1. wet: +1 or -1, on which side of the line the water is. The latch is on that side: one reaches over the glass"""
    z = P.GARDEN

    def part(n, s0, s1, t0, t1, z0, z1, mat="Steel", tag=FENCES):
        t0, t1 = sorted((line + t0 * wet, line + t1 * wet))
        bx(n, tag, mat, *((s0, s1, t0, t1) if k == 0 else (t0, t1, s0, s1)), z0, z1)

    part(f"Strip below the glass, gate{name[len('Gate to the water, pool') :]}", g0 + 0.022, g1 - 0.022, -0.06, 0.06, z - 0.04, z + 0.001, "Granite", GROUND)
    part(name, g0 + 0.03, g1 - 0.03, -0.006, 0.006, z + 0.05, z + 1.20, "Glass")
    for n, h in enumerate((0.25, 1.00), 1):
        part(f"{name}, hinge {n}", g0 - 0.05, g0 + 0.09, -0.014, 0.014, z + h, z + h + 0.09)
    part(f"{name}, closer", g0 - 0.03, g0 + 0.07, -0.026, -0.014, z + 0.27, z + 0.31)
    part(f"{name}, latch", g1 - 0.10, g1 + 0.04, 0.006, 0.034, z + 0.95, z + 1.04)


def pool_fence():
    """Glass around the swimming pool alone: the home is what holds a small child, and the stream and the pond are open. Two gates that close by
    themselves and open away from the water: one from the home, and one where the path along the pond arrives, so that path and pool make one round"""
    Y, C = P.GLASS_Y, P.TURN_X
    g0, g1 = P.GATES["pool"]
    e0, e1 = P.GATES["pool by the pond"]
    L, z = P.POOL_EDGE, P.GARDEN
    last = P.EDGE + 0.238
    for name, k, line, lo, hi, tight in (  # 9 mm to a gate, on both sides: no small hand gets to the latch
        ("pool, street, left", 0, Y, L, g0 + 0.021, "end"),
        ("pool, street, right", 0, Y, g1 - 0.021, C, "start"),
        ("pool, left", 1, L, Y + 0.035, last, None),
        ("pool, right", 1, C, Y + 0.035, e0 + 0.021, "end"),
        ("pool, right, beyond the gate", 1, C, e1 - 0.021, last, "start"),
    ):
        glass_run(name, k, line, lo, hi, z, tight)
        bx(
            f"Strip below the glass, {name} a",
            GROUND,
            "Granite",
            *((lo, hi, line - 0.06, line - 0.03) if k == 0 else (line - 0.06, line - 0.03, lo, hi)),
            z - 0.04,
            z + 0.001,
        )
        bx(
            f"Strip below the glass, {name} b",
            GROUND,
            "Granite",
            *((lo, hi, line + 0.03, line + 0.06) if k == 0 else (line + 0.03, line + 0.06, lo, hi)),
            z - 0.04,
            z + 0.001,
        )
    pool_gate("Gate to the water, pool", 0, Y, g0, g1, 1)
    pool_gate("Gate to the water, pool by the pond", 1, C, e0, e1, -1)
    # on the glass beside the latch of the gate, facing the water: whoever stands at the gate or swims reads it, and it hides no view from the house
    put("Sign for resuscitation, beside the pool gate", sign_for_resuscitation(), g1 + 0.36, Y + 0.012, z + 0.72, "s", FENCES)
    gate("service", (0.19, Y), (L - 0.055, Y), lambda s: z)  # who gardens behind the glass gets there through this one


def before_the_parents():
    """Two chairs and a small table behind their screens: coffee before anybody sees them"""
    z = P.D - P.LIP
    put("Table before the parents", table(0.6, 0.6), 3.3, 40.72, z, "n")  # two have their breakfast here, not only coffee
    for x, turn in ((2.62, "e"), (4.0, "w")):
        turned("Chair before the parents", chair(), x, 40.72, z, turn)


def shower_outside():
    """A screen of boards between the shower at the side and the louvres of the parents"""
    z = P.land(38.4)
    for k, y in enumerate((37.82, 38.94), 1):
        bx(f"Screen of the outdoor shower, post {k}", FENCES, "Timber", 0.70, 0.76, y, y + 0.06, z - 0.4, z + 1.95)
    for k in range(9):
        bx(f"Screen of the outdoor shower, board {k + 1}", FENCES, "Boards", 0.76, 0.782, 37.82, 39.0, z + 0.12 + 0.20 * k, z + 0.12 + 0.20 * k + 0.19)


def bridge_line():
    """Between which y the bridge leaves the way"""
    return P.RAMPS[1] + 0.03, P.RAMPS[2] - 0.03


def trail_way():
    """The garden path from the bridge to the pond and the lawn: single flat stones laid in gravel, and at each fall a few stone steps. Beside it one
    seat, with the wall at one's back"""
    b0, b1 = bridge_line()
    way = P.trail().difference(box(P.E2, b0, BRIDGE_END, b1))
    r, line, s, slabs = random.Random(5), LineString(P.TRAIL), 0.45, []
    while s < line.length:  # one stone to a pace, never two alike
        at, ahead = line.interpolate(s), line.interpolate(min(line.length, s + 0.1))
        turn = math.atan2(ahead.y - at.y, ahead.x - at.x) + r.uniform(-0.25, 0.25)
        u, v = r.uniform(0.21, 0.25), r.uniform(0.24, 0.30)
        corners = [(-u, -v * 0.8), (-u * 0.5, -v), (u * 0.9, -v * 0.85), (u, v * 0.6), (u * 0.3, v), (-u * 0.9, v * 0.8)]
        cos, sin = math.cos(turn), math.sin(turn)
        slabs.append(Polygon([(at.x + p * cos - q * sin, at.y + p * sin + q * cos) for p, q in corners]))
        s += r.uniform(0.56, 0.62)
    stones = unary_union(slabs).intersection(way)
    for k, (a, b, z) in enumerate(P.trail_treads(), 1):
        here = way.intersection(box(0, a, P.WIDE, b))
        if here.is_empty:
            continue
        step = any(first <= (a + b) / 2 < last for first, last, _ in P.TRAIL_STEPS)
        flat = here if step else stones.intersection(here)  # a step is one stone across the path
        plate(f"Trail, {'step' if step else 'stone'} {k}", GROUND, "Rock", flat, z - 0.09, 0.09)
        plate(f"Trail, gravel under the stones {k}", GROUND, "Pebbles", flat, z - 0.75, 0.66)
        plate(f"Trail, gravel {k}", GROUND, "Pebbles", here.difference(flat), z - 0.75, 0.735)
    y0, y1 = P.TRAIL_SEAT
    beds = P.trail_beds().difference(box(19.2, y0, 19.83, y1))
    for k, (a, b, z) in enumerate(P.trail_treads(), 1):
        beside = beds.intersection(box(0, a, P.WIDE, b))
        if not beside.is_empty:
            plate(f"Bed beside the trail {k}", GROUND, "Soil", beside, z - 0.75, 0.72)
    z = next(h for a, b, h in P.trail_treads() if a <= (y0 + y1) / 2 < b)
    plate("Trail, stone at the seat", GROUND, "Rock", box(19.2, y0, 19.83, y1).difference(P.trail()), z - 0.75, 0.75)
    for k, y in enumerate((y0 + 0.15, y1 - 0.25), 1):
        bx(f"Seat beside the trail, leg {k}", FENCES, "Timber", 19.40, 19.74, y, y + 0.10, z, z + 0.41)
        bx(f"Seat beside the trail, back post {k}", FENCES, "Timber", 19.74, 19.80, y, y + 0.10, z, z + 0.85)
        for n, x in enumerate((19.45, 19.69), 1):  # a dowel into the stone: nobody tips or walks the seat away
            bx(f"Seat beside the trail, leg {k}, dowel {n}", FENCES, "Steel", x - 0.006, x + 0.006, y + 0.044, y + 0.056, z - 0.10, z)
    bx("Seat beside the trail, board", FENCES, "Timber", 19.34, 19.74, y0 + 0.05, y1 - 0.05, z + 0.41, z + 0.45)
    bx("Seat beside the trail, back", FENCES, "Timber", 19.72, 19.74, y0 + 0.05, y1 - 0.05, z + 0.65, z + 0.85)


def ramp_rail():
    """A hand rail of spotted gum beside both ramps, on the side of the water, at 0.90"""
    x, (a, _b, _c, d) = P.WATER_X - 0.115, P.RAMPS  # clear of the posts of the roof
    g0, g1 = bridge_line()
    for k, (p, q) in enumerate(((a, g0), (g1, d)), 1):  # a low kerb, so that no wheel and no stick slips off the side
        ys = sorted({p, q, *(y for y in (_b, _c) if p < y < q)})
        line = [(y, P.gallery(y)) for y in ys]
        pts = [(P.WATER_X - 0.03, y, z) for y, z in line] + [(P.WATER_X - 0.03, y, z + 0.075) for y, z in reversed(line)]
        posts = sorted(y for x, y in P.POSTS if abs(x - P.WATER_X) < 0.12 and p - 0.1 < y < q + 0.1)
        ends = [p, *(v for y in posts for v in (y - 0.09, y + 0.09)), q]  # it ends at each post of the roof
        for n, (s0, s1) in enumerate(((max(s0, p), min(s1, q)) for s0, s1 in zip(ends[::2], ends[1::2])), 1):
            if s1 - s0 < 0.1:
                continue
            run = sorted({s0, s1, *(y for y in ys if s0 < y < s1)})
            pts = [(P.WATER_X - 0.03, y, P.gallery(y)) for y in run] + [(P.WATER_X - 0.03, y, P.gallery(y) + 0.075) for y in reversed(run)]
            prism("Home", f"Kerb beside the ramps {k}.{n}", FENCES, "Timber", pts, (0.06, 0, 0))
    spots = []
    for run, (p, q) in enumerate(((a, g0), (g1, d)), 1):  # it ends on both sides of the gate to the bridge
        ys = sorted({p, q, *(y for y in (_b, _c) if p < y < q)})
        line = [(y, P.gallery(y) + 0.90) for y in ys]
        pts = [(x - 0.022, y, z) for y, z in line] + [(x - 0.022, y, z - 0.045) for y, z in reversed(line)]
        prism("Home", f"Hand rail beside the ramps {run}", FENCES, "Timber", pts, (0.044, 0, 0))
        n = math.ceil((q - p) / 1.5)
        spots += [p + 0.04 + (q - p - 0.08) * k / n for k in range(n + 1)]
    for k, y in enumerate(spots):
        bx(f"Hand rail beside the ramps, post {k + 1}", FENCES, "Bronze green", x - 0.012, x + 0.012, y - 0.012, y + 0.012, P.gallery(y), P.gallery(y) + 0.855)


def machine_hatch():
    """The lid over the filters: (x, y, x, y)"""
    x0, x1, y0, y1 = P.CHAMBER
    return (x0 + 0.2, y1 - 1.2, x0 + 1.1, y1 - 0.4)  # a hand's width from the small lids of the valves beside it


def pond_room_ways():
    """One gets down into the room of the pond by a fixed ladder, through a locked cover that springs lift; a tray under the boards keeps rain out"""
    x0, x1, y0, y1 = P.CHAMBER
    low, top = P.POOLS[-1][2] - 0.55, P.D - P.LIP
    inside = (
        box(x0, y0, x1, y1).difference(P.stream(*P.POOLS[-1][:2]).buffer(0.2)).buffer(-0.15, join_style=2).intersection(box(x0, y0, x1, y1 - 0.21))
    )  # the walls follow the stream
    lx = min(x1 - 0.45, *(inside.intersection(LineString([(x0, y), (x1, y)])).bounds[2] - 0.17 for y in (y1 - 0.27, y1 - 0.22)))  # the ladder clears them
    a, b, c, d = POND_HATCH
    lock = box(a + 0.05, (b + d) / 2 - 0.02, a + 0.11, (b + d) / 2 + 0.02)  # sunk, with the hinges, into the boards of the lid: nothing to stub a toe on
    hinges = [box(c - 0.06, y, c, y + 0.03) for y in (b + 0.08, d - 0.11)]
    cover = box(a + 0.004, b + 0.004, c - 0.004, d - 0.004)
    plate("Cover of the pond room", PIPES, "Timber", cover.difference(unary_union([lock, *hinges])), top - 0.03, 0.03)

    bx("Cover of the pond room, frame", PIPES, "Steel", a, c, b, d, top - 0.042, top - 0.03)
    bx("Cover of the pond room, lock", PIPES, "Steel", *(lock.bounds[i] for i in (0, 2, 1, 3)), top - 0.012, top)
    for k, y in enumerate((b + 0.08, d - 0.11), 1):
        bx(f"Cover of the pond room, hinge {k}", PIPES, "Steel", c - 0.06, c, y, y + 0.03, top - 0.012, top)
        bx(f"Cover of the pond room, lifting spring {k}", PIPES, "Steel", c - 0.34, c - 0.04, y, y + 0.02, top - 0.062, top - 0.042)
    # the damp air leaves at the top of the room, through its wall and a grille under the edge of the deck: nothing stands up in floor or bed
    bx("Air pipe of the pond room", PIPES, "Steel", 16.10, 16.385, 39.95, 40.05, -1.61, -1.51)
    bx("Air pipe of the pond room, grille", PIPES, "Grate", 16.385, 16.395, 39.90, 40.10, -1.66, -1.46)
    for k, x in enumerate((lx - 0.235, lx + 0.135), 1):
        bx(f"Ladder of the pond room, side {k}", PIPES, "Steel", x, x + 0.03, y1 - 0.27, y1 - 0.22, low, top - 0.042)
    for k in range(int((top - 0.25 - low) / 0.28)):
        z = low + 0.28 * (k + 1)
        bx(f"Ladder of the pond room, rung {k + 1}", PIPES, "Steel", lx - 0.205, lx + 0.135, y1 - 0.26, y1 - 0.23, z - 0.012, z + 0.012)


def terrace_rail():
    """Where the way beside the home lies deeper than the terrace"""
    x = P.W0 - 0.06
    bars("Rail of the terrace", (x, P.BACK + 0.05), (x, 41.12), lambda x, y: P.D - P.LIP, 1.05)
    r = (P.D - P.LIP - P.GARDEN) / P.STEPS[3]
    down = lambda x, y: P.D - P.LIP - r * (y - P.STEPS[2]) / P.STEPS_GO  # the line over the noses of the steps
    x = P.STEPS[0] + 0.05  # for the hand of who is old, tired or carries something: one rail on two posts, one on the terrace, one in the garden
    a, b = P.STEPS[2] - 0.12, P.STEPS_END + 0.06
    for k, (y, foot) in enumerate(((a, P.D - P.LIP), (b, P.GARDEN)), 1):
        bx(f"Hand rail of the garden steps, post {k}", FENCES, "Timber", x - 0.021, x + 0.021, y - 0.021, y + 0.021, foot, down(x, y) + 0.90)
    side = [(x - 0.024, a - 0.10, down(x, a - 0.10) + 0.90), (x + 0.024, a - 0.10, down(x, a - 0.10) + 0.90)]
    side += [(x + 0.024, a - 0.10, down(x, a - 0.10) + 0.935), (x - 0.024, a - 0.10, down(x, a - 0.10) + 0.935)]
    prism("Home", "Hand rail of the garden steps, rail", FENCES, "Timber", side, (0, b - a + 0.20, down(x, b + 0.10) - down(x, a - 0.10)))


def upper_rails():
    x0, x1, y0, n, going = P.STAIR
    top, wall = y0 + n * going, P.KITCHEN - 0.10
    base = P.COURT + P.PAVED
    each = (P.U - base) / (n + 1)
    slope = lambda x, y: base + each * (1 + (y - y0) / going)  # the line over the noses of the treads
    level = lambda x, y: P.U
    tread = lambda x, y: base + each * (1 + min(n - 1, max(0, math.floor((y - y0) / going))))  # the tread on which a post stands
    for x in (x0 + 0.02, x1 - 0.02):
        bars(f"Rail of the stair {x:.1f}", (x, y0 + 0.1), (x, top), slope, 0.98, low=0.0, floor=tread)
    a, b = P.W2 + 0.27, P.UP + 0.88  # from post to post
    for name, p, q in (
        ("street, left", (a, top + 0.03), (x0, top + 0.03)),
        ("street, right", (x1, top + 0.03), (b, top + 0.03)),
        ("side", (b, top + 0.24), (b, wall)),
        ("left", (a, top + 0.24), (a, wall)),
    ):
        bars(f"Rail of the landing, {name}", p, q, level, 1.05)
    c, d, f = P.W2 + 0.17, P.E0 - 0.17, P.BACK - 0.06
    bars("Rail of the balcony, sea", (c, f), (d, f), lambda x, y: P.U - 0.05, 1.10, apart=1.45)  # on the boards, which lie 50 mm below the room
    for name, x in (("left", P.W2 - 0.085), ("right", P.E0 - 0.025)):  # solid, so that they close the roofs beside the balcony
        bx(f"Side of the balcony, {name}", WALLS, "Boards", x, x + 0.11, 37.9, P.BACK, P.U - 0.02, P.U + 1.08)  # clad like the storey it belongs to


def fences():
    (x0, x1), y0, y1, (g0, g1) = P.CAR_GATE, 0.55, 0.75, P.about(P.ARRIVE, P.GATE_WIDE)
    top = 1.95  # with the slope of the land less than 2 m, from where the council has to agree
    cap = 0.04  # a capping of granite that drips clear of both faces
    for name, a, b in (("left", 0, x0), ("middle", x1, g0), ("right", g1, P.WIDE)):
        meters = (("electricity", 0.70, 0.60, 0.70, 0.80), ("water", 0.15, 0.45, 0.02, 0.33))
        slot = (g1 + 0.25, 0.36, 1.08, 0.045)
        cut = [(x, w, z, h) for _, x, w, z, h in meters] if name == "left" else [slot] if name == "right" else []
        holes = [[(x, y0, z), (x + w, y0, z), (x + w, y0, z + h), (x, y0, z + h)] for x, w, z, h in cut]
        prism(
            "Home",
            f"Wall to the street, {name}",
            FENCES,
            "Stone",
            [(a, y0, -0.2), (b, y0, -0.2), (b, y0, top - cap), (a, y0, top - cap)],
            (0, y1 - y0, 0),
            holes,
        )
        bx(f"Capping of the wall, {name}", FENCES, "Granite", a, b, y0 - 0.02, y1 + 0.02, top - cap, top)
    for what, x, w, z, h in meters:
        bx(f"Meter box, {what}", FENCES, "Dark metal", x, x + w, y0 + 0.012, y1 - 0.03, z, z + h)
    n = round((x1 - x0 + 0.1) / 0.12)
    each = (x1 - x0 + 0.1) / n
    for k in range(n):  # it slides aside behind the wall
        bx(f"Gate for cars, slat {k + 1}", FENCES, "Timber", x0 - 0.05 + each * k + 0.01, x0 - 0.05 + each * (k + 1) - 0.01, 0.80, 0.84, 0.05, top)
    bx("Gate for cars, rail", FENCES, "Timber", x0 - 0.05, x1 + 0.05, 0.84, 0.88, 0.95, 1.05)
    bx("Gate for cars, foot", FENCES, "Timber", x0 - 0.05, x1 + 0.05, 0.84, 0.88, 0.07, 0.17)
    bx("Gate for cars, rail in the ground", FENCES, "Steel", x0 - 0.05, 2 * x1 - x0 + 0.05, 0.85, 0.87, -0.10, 0.034)
    for k, x in enumerate((x0 + 0.40, x1 - 0.52), 1):
        bx(f"Gate for cars, wheel {k}", FENCES, "Steel", x, x + 0.12, 0.846, 0.874, 0.034, 0.10)
    # shut, the gate is held at both ends against the storm: by rollers on the two posts that the structure draws beside its ends,
    # and open, by these on the right one and on a post of its own where its way ends
    far = 2 * x1 - x0 - 0.05
    paint = "Bronze green"  # as the other ironwork: the street sees gate and wall only
    bx("Guide post of the gate for cars, end of the way", FENCES, paint, far, far + 0.05, 0.91, 0.96, -0.2, top + 0.05)
    left, right = x0 - 0.22, x1 + 0.22  # the middles of the two posts that the structure draws, behind the line of the wall
    # at the left a channel that the end of the gate runs into when it shuts: held towards the street and towards the house
    for what, a_, b_ in (("front", 0.776, 0.80), ("back", 0.88, 0.904)):
        bx(f"Receiving channel of the gate for cars, cheek {what}", FENCES, paint, x0 - 0.09, x0, a_, b_, 0.20, top - 0.05)
    bx("Receiving channel of the gate for cars, web", FENCES, paint, x0 - 0.09, x0 - 0.065, 0.80, 0.88, 0.20, top - 0.05)
    for n, z in enumerate((0.40, 1.60), 1):
        bx(
            f"Receiving channel of the gate for cars, bracket {n}", FENCES, paint, left + 0.0625, x0 - 0.09, 0.88, 0.93, z, z + 0.08
        )  # from the post to the back cheek
    # at the right, and where its way ends, rollers on both faces over which it slides
    for k, (x, post_) in enumerate(((x1 + 0.015, right), (far, None)), 1):
        if post_ is not None:  # the post ends below the top of the gate: a head on it carries the rollers over it
            bx(f"Guide of the gate for cars {k}, head on the post", FENCES, paint, x, post_, 0.91, 0.96, 1.9, top + 0.05)
        bx(f"Guide of the gate for cars {k}, arm", FENCES, paint, x, x + 0.05, 0.76, 0.91, top + 0.01, top + 0.05)
        for what, a_, b_ in (("front", 0.76, 0.80), ("back", 0.88, 0.91)):
            bx(f"Guide of the gate for cars {k}, roller {what}", FENCES, "Dark metal", x, x + 0.05, a_, b_, top - 0.08, top + 0.01)
    for name, a in (("left", g0 - 0.2), ("right", g1)):
        bx(f"Pier of the gate, {name}", FENCES, "Stone", a, a + 0.2, 0.75, 2.45, -0.2, 2.42)  # under the roof of the gate
    for name, a, b, turn in (("left", g0, P.ARRIVE - 0.005, "n"), ("right", P.ARRIVE + 0.005, g1, "s")):  # each hung at its pier
        wide = round(b - a, 3)
        comp = hardware("Gate leaf", louvre(wide, top - 0.03), wide, top - 0.03)  # as high as the wall
        put("Gate leaf", comp, a if turn == "n" else b, 0.65, 0.03, turn, FENCES)
        bx(f"Gate leaf {name}, closer", FENCES, "Dark metal", *((a, a + 0.30) if turn == "n" else (b - 0.30, b)), 0.682, 0.71, 1.70, 1.75)
    bx(
        "Gate leaf right, catch a child cannot open", FENCES, "Bronze", P.ARRIVE + 0.01, P.ARRIVE + 0.07, 0.676, 0.70, 1.50, 1.54
    )  # nobody small walks in to the water
    bx("Gate leaf right, lock", FENCES, "Bronze", P.ARRIVE + 0.01, P.ARRIVE + 0.07, 0.676, 0.70, 1.02, 1.12)
    lx, lz = g1 + 0.25, 1.08
    bx("Letters, plate below the slot", FENCES, "Dark metal", lx - 0.02, lx + 0.38, y0 - 0.008, y0, lz - 0.04, lz)
    bx("Letters, plate above the slot", FENCES, "Dark metal", lx - 0.02, lx + 0.38, y0 - 0.008, y0, lz + 0.045, lz + 0.08)
    bx("Letters, box behind the wall", FENCES, "Dark metal", lx - 0.02, lx + 0.38, y1, y1 + 0.14, lz - 0.30, lz + 0.07)
    nx = g1 + 0.80  # the number, 0.18 high, plain: read from the road
    for n, (a, b, c, d) in enumerate(  # the strokes of "12"
        (
            (0.04, 0.065, 0.0, 0.18),
            (0.11, 0.20, 0.155, 0.18),
            (0.175, 0.20, 0.09, 0.155),
            (0.11, 0.20, 0.065, 0.09),
            (0.11, 0.135, 0.025, 0.065),
            (0.11, 0.20, 0.0, 0.025),
        ),
        1,
    ):
        bx(f"Street number, stroke {n}", FENCES, "Steel", nx + a, nx + b, y0 - 0.008, y0, 1.35 + c, 1.35 + d)
    bx("Bell with a camera", FENCES, "Dark metal", g1 + 0.38, g1 + 0.48, 0.53, 0.55, 1.35, 1.55)
    for name, x in (("left", 0.0), ("right", P.WIDE - 0.15)):  # it goes down in steps, nowhere more than 2 m above the natural ground
        ends = [0.75, *range(4, 48, 4), P.DEEP]
        for k, (a, b) in enumerate(zip(ends, ends[1:]), 1):
            # it stands on its footing beam, which falls with the land, and is notched over the capping beam of the end wall
            foot = lambda y: P.land(y) - 0.3
            cap = P.GARDEN + 0.02
            under = [(a, foot(a))]
            if a < P.EDGE < b:
                under += [(P.EDGE, foot(P.EDGE)), (P.EDGE, cap), (min(b, P.EDGE + 0.25), cap)] + (
                    [(P.EDGE + 0.25, foot(P.EDGE + 0.25))] if b > P.EDGE + 0.25 else []
                )
            if not (a < P.EDGE < b and b <= P.EDGE + 0.25):
                under.append((b, foot(b)))
            outline = [(x, y, z) for y, z in [*under, (b, P.land(b) + 2.0), (a, P.land(b) + 2.0)]]
            prism("Home", f"Garden wall, {name} {k}", FENCES, "Wall", outline, (0.15, 0, 0))
    pool_fence()
    trail_way()
    child_catches()
    inner_lining()
    edge_of_the_terrace()
    terrace_rail()
    y = (
        P.EDGE + 0.238
    )  # near the outer face of the wall below it. Glass at the end of the garden: one sees the sea from the water, and nobody falls or climbs in from the coast
    for k, (a, b) in enumerate(panes(0.15, P.WIDE - 0.15), 1):
        bx(f"Glass at the end of the garden {k}", FENCES, "Glass", a, b, y - 0.006, y + 0.006, P.GARDEN - 0.08, P.GARDEN + 1.25)
    channel("glass at the end of the garden", 0, y, 0.15, P.WIDE - 0.15, P.GARDEN + 0.02, wide=0.012)
    y0, y1 = bridge_line()  # from the resting place over the stream to the trail. Nowhere steeper than 1 in 12
    a, b, high = P.E2 + 0.02, BRIDGE_END, 0.045
    arch = lambda x, h=high: max(0.0, h * (1 - ((x - (a + b) / 2) / ((b - a) / 2)) ** 2))
    k = 0
    while a + k * 0.14 < b - 0.01:
        x = a + k * 0.14
        z = P.M - 0.01 + arch(x + 0.08)
        bx(f"Bridge, board {k + 1}", FLOORS, "Timber", x, min(x + 0.135, b), y0, y1, z - 0.032, z)
        k += 1
    xs = [a + (b - a) * k / 12 for k in range(13)]
    for y in (y0 + 0.08, y1 - 0.165):
        under_ = [(x, y, P.M - 0.043 + arch(x)) for x in xs] + [(x, y, P.M - 0.22 + arch(x)) for x in reversed(xs)]  # flat on its pier
        prism("Home", f"Bridge, beam {y:.1f}", FRAME, "Timber", under_, (0, 0.085, 0))
        rail = [(x, y - 0.01, P.M + 0.95 + arch(x)) for x in xs]  # one slim rail to hold on each side
        prism("Home", f"Bridge, rail {y:.1f}", FENCES, "Timber", rail + [(x, y_, z - 0.06) for x, y_, z in reversed(rail)], (0, 0.07, 0))
        for k in (1, 6, 11):
            x = xs[k]
            bx(f"Bridge, post {y:.1f} {k}", FENCES, "Timber", x - 0.025, x + 0.025, y, y + 0.05, P.M - 0.01 + arch(x), P.M + 0.89 + arch(x))


def for_the_family():
    """What a family asks for on the first day: a gate at the stair, a place for the garden tools, shade at the pool"""
    x0, x1, y0, n, going = P.STAIR
    floor = P.COURT + P.PAVED
    # one pair of posts; it shuts and latches by itself, and its latch is out of a small child's reach, as at the pool
    gate("stair", (x0 - 0.02, y0 - 0.13), (x1 + 0.02, y0 - 0.13), lambda s: floor, title="Gate at the foot of the stair")
    rise = (P.U - floor) / (n + 1)  # the store: under the upper half of the stair, closed with boards, for hose, tools and what the pool needs
    a, b = y0 + going * 6.7, y0 + going * n
    under = lambda y: floor + rise * ((y - y0) / going) - 0.36
    for side_, x in (("left", x0 + 0.02), ("right", x1 - 0.04)):
        wall = [(x, a - 0.02, floor), (x, b, floor), (x, b, under(b)), (x, a - 0.02, under(a - 0.02))]  # the front board is fixed between the two
        prism("Home", f"Store under the stair, side {side_}", WALLS, "Boards", wall, (0.02, 0, 0))
    bx("Store under the stair, front", WALLS, "Boards", x0 + 0.04, x1 - 0.04, a - 0.02, a, floor, under(a))  # closed: here it is knee high
    m = (x0 + x1) / 2
    for k in range(2):  # the doors are at the high end, behind the stair, where the store is as high as a door and nobody crawls under the flight
        p, q = (x0 + 0.045, m - 0.002) if k == 0 else (m + 0.002, x1 - 0.045)
        bx(f"Store under the stair, door {k + 1}", OPEN, "Boards", p, q, b, b + 0.02, floor + 0.01, under(b))
        for n, z in enumerate((0.3, under(b) - floor - 0.3), 1):
            bx(
                f"Store under the stair, hinge {k + 1}.{n}",
                OPEN,
                "Dark metal",
                (x0 + 0.03 if k == 0 else x1 - 0.047),
                (x0 + 0.047 if k == 0 else x1 - 0.03),
                b - 0.004,
                b + 0.02,
                floor + z,
                floor + z + 0.08,
            )
    bx("Store under the stair, lock a child cannot open", OPEN, "Bronze", m - 0.05, m - 0.02, b + 0.02, b + 0.032, floor + 1.50, floor + 1.54)  # with a key
    # between the louvre of the helper and that of suite 1, side by side on the side way: without it talk at night is understood next door
    bx("Fin between the louvres of the helper and suite 1", WALLS, "Stone", P.W0 - 0.38, P.W0 - 0.10, P.F1 - 0.04, P.F1 + 0.04, P.A, 1.99)
    (x, y, wide), g = P.SHADE, P.GARDEN  # between the heads of the two loungers at the end of the pool: who lies there watches the water in the shade
    h = wide / 2
    canvas = [(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)]
    bx("Umbrella at the pool, sleeve in the ground", GROUND, "Steel", x - 0.035, x + 0.035, y - 0.035, y + 0.035, g - 0.45, g + 0.06)
    # the pole comes apart in the middle before a storm, and each half lies in the store under the stair
    bx("Umbrella at the pool, pole", THINGS, "Timber", x - 0.022, x + 0.022, y - 0.022, y + 0.022, g + 0.06, g + 1.32)
    bx("Umbrella at the pool, pole joint", THINGS, "Bronze", x - 0.028, x + 0.028, y - 0.028, y + 0.028, g + 1.32, g + 1.40)
    bx("Umbrella at the pool, pole, upper half", THINGS, "Timber", x - 0.022, x + 0.022, y - 0.022, y + 0.022, g + 1.40, g + 2.62)
    for k, ((ax, ay), (cx, cy)) in enumerate(zip(canvas, canvas[1:] + canvas[:1]), 1):  # four fields of canvas; it is carried in when a storm comes
        top, low = g + 2.60, g + 2.18
        prism("Home", f"Umbrella at the pool, canvas {k}", THINGS, "Linen", [(x, y, top), (ax, ay, low), (cx, cy, low)], (0, 0, 0.012))
    for q in P.LOUNGERS:
        put("Sun lounger at the pool", lounger(), q, y + 1.35, g, "s")
    low = define("Small table 32 x 32", [block("top", "Timber", -0.16, 0.16, -0.16, 0.16, 0.34, 0.37), *legs(-0.14, 0.14, -0.14, 0.14, 0.34, 0.03)])
    put("Small table between the loungers", low, x, y + 0.42, g, "n")


def fans():
    """Moving air costs a tenth of cooled air, and people in the tropics sleep under it"""
    blade = lambda k: solids.solid(
        f"blade {k}",
        "Timber",
        [(0.08 * math.cos(a) - s * 0.06 * math.sin(a), 0.08 * math.sin(a) + s * 0.06 * math.cos(a), 0.0) for a in (2 * math.pi * k / 3,) for s in (-1, 1)]
        + [(0.65 * math.cos(a) - s * 0.05 * math.sin(a), 0.65 * math.sin(a) + s * 0.05 * math.cos(a), 0.0) for a in (2 * math.pi * k / 3,) for s in (1, -1)],
        (0, 0, 0.012),
    )
    fan = define(
        "Ceiling fan 1300",
        [
            blade(0),
            blade(1),
            blade(2),
            block("hub", "Dark metal", -0.08, 0.08, -0.08, 0.08, -0.05, 0.07),
            block("rod", "Dark metal", -0.012, 0.012, -0.012, 0.012, 0.07, 0.26),
        ],
    )
    for name, x, y, z in (
        ("reception", 9.2, 12.4, P.A + 2.35),
        ("helper", 3.4, 12.9, P.A + 2.35),
        ("guests", 12.9, 16.6, P.M + 2.45),
        ("grandparents", 12.6, 26.2, P.M + 2.45),
        ("suite 1", 3.7, 17.0, P.M + 2.45),
        ("suite 2", 3.7, 24.3, P.M + 2.45),
        ("parents", 4.4, 37.0, P.D + 2.45),
        ("living, street", 8.8, 35.0, P.D + 2.45),
        ("living, sea", 8.8, 37.6, P.D + 2.45),
        ("dining place, street", P.TABLE[0], 32.7, P.D + 2.95),
        ("dining place, sea", P.TABLE[0], 37.3, P.D + 2.95),
        ("upper room", 8.8, 34.6, P.U + 2.45),
    ):
        put(f"Ceiling fan, {name}", fan, x, y, z, tag=PIPES)


def yard():
    """Before the laundry, under the porch roof and behind slats: a room for the machines, a place to dry, bins"""
    a, b, c, y0 = P.YARD
    y1, top = P.FRONT - 0.01, 2.33
    level = P.MACHINE_FLOOR
    for name, *q in (
        ("left", a, a + 0.2, y0 + 0.2, y1),
        ("right, street", b - 0.2, b, y0 + 0.2, 7.05),
        ("right, house", b - 0.2, b, 7.97, y1),
    ):
        bx(f"Room for the machines, wall to the {name}", WALLS, "Stone", *q, -0.1, top)
    face = [(a, y0, -0.1), (b, y0, -0.1), (b, y0, top), (a, y0, top)]
    vents = [[(x, y0, z), (x + 0.5, y0, z), (x + 0.5, y0, z + 0.22), (x, y0, z + 0.22)] for x, z in ((3.75, 0.30), (3.75, 1.85))]
    prism("Home", "Room for the machines, wall to the street", WALLS, "Stone", face, (0, 0.2, 0), vents)
    bx("Room for the machines, floor", FLOORS, "Paving", a + 0.2, b - 0.2, y0 + 0.2, y1, -0.1, level)
    bx("Room for the machines, sill", FLOORS, "Paving", b - 0.2, b, 7.05, 7.97, -0.1, level)
    bx("Room for the machines, over its door", WALLS, "Stone", b - 0.2, b, 7.05, 7.97, level + 1.99, top)
    bx("Room for the machines, lid", ROOF, "White", a, b, y0, y1, top, top + 0.03)
    put("Door of the room for the machines", louvre(0.92, 1.98), b - 0.1, 7.05, level + 0.005, "e", OPEN)  # air passes through it
    n = round((c - b) / 0.066)
    for k in range(n):  # slats of 42 x 19 with gaps of 24
        x = b + (c - b) * (k + 0.5) / n
        bx(f"Screen of the yard, slat {k + 1}", FENCES, "Timber", x - 0.021, x + 0.021, y0, y0 + 0.019, 0.14, 2.0)
    for z in (0.35, 1.75):
        bx(f"Screen of the yard, rail {z}", FENCES, "Timber", b, c, y0 + 0.019, y0 + 0.061, z, z + 0.066)
    roof = lambda y: P.PORCH[4] + P.PORCH[5] * (y - P.PORCH[2])  # the underside of the porch roof
    for k in range(6):
        y = 7.30 + 0.17 * k  # clear of the heat pump for hot water
        bx(f"Line for the washing {k + 1}", THINGS, "Dark metal", b + 0.55, c - 0.07, y, y + 0.004, 2.14, 2.144)
    for x in (b + 0.55, c - 0.07):  # clear of the door of the machines: nobody comes out of it into a line
        bx(f"Arm of the lines {x:.2f}", THINGS, "Dark metal", x - 0.02, x + 0.02, 7.25, 8.2, 2.10, 2.14)
        for n, y in enumerate((7.25, 8.18), 1):
            bx(f"Arm of the lines {x:.2f}, hanger {n}", THINGS, "Dark metal", x - 0.006, x + 0.006, y, y + 0.012, 2.14, roof(y))
    # the yard is closed to the porch: who comes home sees timber, and air still goes through. A fixed part, and a leaf that slides behind it
    n = 14
    for k in range(n):
        y = y0 + 0.05 + 0.95 * (k + 0.5) / n
        bx(f"Screen of the yard, side, slat {k + 1}", FENCES, "Timber", c, c + 0.019, y - 0.021, y + 0.021, 0.14, 2.30)
    for z in (0.35, 2.10):
        bx(f"Screen of the yard, side, rail {z}", FENCES, "Timber", c - 0.042, c, y0 + 0.05, y0 + 1.0, z, z + 0.066)
    wide, high = 1.04, 2.13
    put(
        "Sliding screen of the yard", hardware("Sliding screen", louvre(wide, high), wide, high, pull=True), c + 0.055, y0 + 0.95, 0.197, "e", OPEN
    )  # clear of the paving
    bx("Screen of the yard, track", FENCES, "Dark metal", c, c + 0.09, y0 + 0.05, y1, 2.33, 2.36)
    for k, y in enumerate((y0 + 0.15, y1 - 0.12), 1):
        bx(f"Screen of the yard, track hanger {k}", FENCES, "Dark metal", c + 0.03, c + 0.042, y, y + 0.012, 2.36, roof(y))
    for k in range(2):
        put("Bin", CASE("Bin", 0.58, 0.73, 1.07, "Dark metal"), 1.30, 6.62 + 0.80 * k, 0.10, "n")


def below_front_terrace():
    """The two rooms under the front terrace end in a finished wall, and not in the edge of a beam and a slab"""
    for name, x0, x1, deep in (("suite 1", P.W0 + 0.10, P.W1 - 0.055, 14.98), ("the guests", P.E0 + 0.10, P.E1 - 0.10, P.F1 + 0.10)):
        bx(f"Lining below the front terrace, {name}", WALLS, "Wall", x0, x1, P.F1 + 0.055, deep, P.M, P.A - 0.001)


def screens():
    """Before the glass of the parents: louvres that slide, so that they wake, dress and leave the doors open unseen"""
    panel = hardware("Sliding screen", louvre(1.2, 2.3), 1.2, 2.3, pull=True)
    for k, x in enumerate((2.12, 3.36, 4.60)):
        put("Sliding screen of the parents", panel, x, 40.25 + 0.07 * (k % 2), P.D, "n", OPEN)
    for k, x in enumerate((2.72, 3.96, 5.20), 1):  # in a storm each panel is bolted to the floor where it stands, and cannot bang along its track
        y = 40.25 + 0.07 * ((k - 1) % 2)
        bx(f"Drop bolt of the sliding screen {k}", OPEN, "Steel", x - 0.01, x + 0.01, y - 0.042, y - 0.030, P.D - P.LIP, P.D + 0.16)
    put("Side screen of the parents", hardware("Side screen", louvre(0.83, 2.3), 0.83, 2.3, pull=True), P.W2 - 0.07, 39.42, P.D, "e", OPEN)
    bx("Track of the screens", FRAME, "Dark metal", 2.0, 6.62, 40.23, 40.35, P.D + 2.30, P.D + 2.36)
    # a beam of timber on two posts carries the track and closes the gap up to the eave: in region C nothing that catches the wind hangs on rods
    lining = P.eave_at(4.3, 40.23) - P.RAFTER_SEAT
    bx("Beam over the shutters of the parents", FRAME, "Timber", 2.0, 6.62, 40.23, 40.35, P.D + 2.36, lining)
    for n, x in enumerate((2.0, 6.52), 1):
        bx(f"Post of the beam over the shutters {n}", FRAME, "Timber", x, x + 0.10, 40.255, 40.35, P.D - P.LIP, P.D + 2.30)
    for name, *q in (
        ("to the water", P.E2 - 0.248, P.E2 - 0.168, 30.5, 39.1),
        ("to the sea", P.E0 + 0.2, P.E2 - 0.25, 39.24, 39.32),
    ):  # against rain that the wind drives in
        z = P.EAVES[P.D] - (0.085 if name == "to the water" else 0.172)  # to the water on the face of the beam, to the sea under it
        bx(f"Blind of the dining place {name}, rolled up", OPEN, "Linen", *q, z, z + 0.08)


def things():
    A, M, D, U = P.A, P.M, P.D, P.U
    wood = "Timber light"
    case = lambda w: CASE("Case", w, 0.60, 2.36, wood)
    w0 = P.W0 + 0.11  # the faces of the walls towards the rooms
    bath1, bath2 = P.BATHS - 0.065, P.BATHS + 0.065
    w2k = P.W2 + 0.11  # the wall of block that carries the upper room
    toilet, wide_basin, basin_ = CASE("Toilet", 0.36, 0.655, 0.42, "White"), CASE("Basin", 0.9, 0.46, 0.85, "White"), CASE("Basin", 0.6, 0.46, 0.85, "White")
    high_pan, open_basin = (
        CASE("Toilet", 0.36, 0.655, 0.46, "White"),
        CASE("Basin", 0.9, 0.46, 0.82, "White", label="open below"),
    )  # for eighty, and for a wheelchair
    tray, small = CASE("Shower", 1.2, 1.2, 0.004, "Tile rough"), CASE("Shower", 0.9, 0.9, 0.004, "Tile rough")
    # the table for all
    table_with_chairs("Dining table", 3.0, 1.10, P.TABLE[0], P.TABLE[1], D, "y", street=1, sea=1, left=5, stream=5, chairs="Dining chair")
    # living and kitchen
    stand("Sofa of the family", sofa(2.3), "street", 33.80, 7.65, D)
    put("Low table", table(1.2, 0.7, 0.38), 8.8, 35.85, D)
    stand("Sofa beside", sofa(1.8), "left", w2k, 35.0, D)
    spot = P.SPOTS
    named = lambda room: {
        what: spot[f"{long} of the {room}"]
        for what, long in (("sink", "Sink"), ("dishwasher", "Dishwasher"), ("hob", "Hob"))
        if f"{long} of the {room}" in spot
    }
    # from the hall: drawers, the hob of 900, the bins, a bowl and a half with its drainer, the dishwasher. Given from the left as one stands before it
    kitchen = [(0.0, 0.3, "drawers"), (0.3, 0.9, "dishwasher"), (0.9, 1.8, "sink"), (1.8, 2.46, "bins"), (2.46, 3.36, "hob"), (3.36, 3.75, "drawers")]
    stand("Kitchen row", CASE("Row", 3.75, 0.60, 0.90, wood, kitchen), "street", 29.71, 6.76, D)
    bx("Duct in the corner of the kitchen", WALLS, "Wall", 10.52, 10.85, 29.70, 30.02, D, P.U - 0.28)
    stand("Tall cupboards", CASE("Tall", 2.1, 0.60, 2.2, wood, [(0, 0.75, "fridge"), (0.75, 1.35, "oven"), (1.35, 2.1, "pantry")]), "left", w2k, 31.42, D)
    put(
        "Kitchen island", CASE("Island", 1.5, 0.90, 0.90, "Stone light"), 8.45, 32.95, D, "w"
    )  # along the room: drawers to the tall cupboards, seats to the servery
    hob, rest = {"hob": spot["Hob of the second kitchen"]}, {k: v for k, v in named("second kitchen").items() if k != "hob"}
    stand("Corner of the second kitchen", CASE("Corner", 0.6, 0.60, 0.90), "street", 26.81, 2.11, D)
    stand(
        "Second kitchen row", CASE("Row", 1.2, 0.60, 0.90, wood, parts_of(rest, 1.2, lambda q: q[1] - 27.31), "sink"), "left", w0, 27.31, D
    )  # below the window
    stand("Second kitchen row, hob", CASE("Row", 1.65, 0.60, 0.90, wood, parts_of(hob, 1.65, lambda q: 2.71 + 1.65 - q[0]), "hob"), "street", 26.81, 2.71, D)
    stand(
        "Fridge of the second kitchen",
        define(
            "Fridge 600 x 650 x 1850",
            [
                block("body", "Steel", 0, 0.6, 0.018, 0.65, 0.02, 1.85),
                block("feet", "Dark metal", 0.03, 0.57, 0.05, 0.62, 0, 0.02),
                block("doors", "Steel", 0.002, 0.598, 0, 0.018, 0.03, 1.848),
            ],
        ),
        "street",
        26.81,
        4.36,
        D,
    )
    stand(
        "Laundry row",
        CASE(
            "Row",
            2.4,
            0.60,
            0.90,
            wood,
            parts_of({"sink": spot["Laundry tub"], "washer": spot["Washing machine"], "dryer": spot["Dryer"]}, 2.4, lambda q: 2.85 + 2.4 - q[0]),
        ),
        "street",
        8.61,
        2.85,
        A,
    )
    # reception
    stand("Sofa of the guests", sofa(2.3), "street", 10.45, 6.75, A)  # whoever waits looks into the court
    put("Low table", table(1.2, 0.45, 0.38), 7.9, 12.30, A, "n")  # one gets to the seat between it and the sofa
    stand("Armchair", sofa(0.95, 0.85), "stream", 10.45, 10.5, A)
    stand("Armchair", sofa(0.95, 0.85), "stream", 10.45, 11.75, A)
    stand("Shelves of the reception", CASE("Shelves", 1.2, 0.35, 2.1, wood), "sea", 14.79, 11.05, A)
    stand("Bench at the door", CASE("Bench", 1.4, 0.40, 0.45, "Timber"), "sea", 9.78, 7.4, A)
    # along the side of the way, at its end: one rests looking across to the other wall, and more than 1.0 m stays free past it
    stand("Bench of the resting place", CASE("Bench", 0.75, 0.42, 0.45, "Timber"), "street", 20.11, 11.15, M)
    # where people sleep. In Australia a king is 1830 wide, a queen 1530, a king single 1070, and all are 2030 long
    stand("Bed of the parents", bed(1.83), "street", 35.07, 2.80, D)
    stand("Wardrobes of the parents", case(3.0), "sea", 34.93, 2.20, D)
    stand("Bed of the grandparents", bed(1.83), "sea", 28.49, 11.87, M)  # from the pillow one sees the stream; 1.0 m free towards the bath and the door
    stand("Wardrobe of the grandparents", case(2.25), "street", 24.27, 11.25, M)  # the curtain of the glass hangs beside its end
    stand("Bed of the guests", bed(1.53), "street", 15.01, 12.58, M)
    stand("Wardrobe of the guests", case(1.0), "street", 15.01, 11.232, M)  # beside the curtain, which hangs open at this end
    # no chair to dress: beside the bed or at its foot it closes a way or a wardrobe; one sits on the bed
    stand("Bed of the helper", bed(1.07), "sea", 14.83, 2.20, A)
    stand("Wardrobe of the helper", case(1.25), "left", w0, 11.10, A)  # frames of 500 and 750
    # baths
    for what, comp, back, wall, start, z in (
        ("Shower of the parents", tray, "street", 31.67, 2.12, D),
        ("Toilet of the parents", toilet, "street", 31.67, 3.75, D),
        ("Basin of the parents", wide_basin, "street", 31.67, 4.36, D),
        ("Shower of the grandparents", tray, "sea", 24.13, 11.07, M),
        ("Toilet of the grandparents", high_pan, "sea", 24.13, 12.34, M),
        ("Basin of the grandparents", open_basin, "street", 21.81, 11.20, M),
        ("Shower of the guests", small, "street", 18.32, 11.07, M),
        ("Toilet of the guests", toilet, "sea", 19.89, 12.08, M),
        ("Basin of the guests", basin_, "street", 18.32, 12.60, M),
        ("Shower 1", small, "sea", 21.93, 2.12, M),
        ("Toilet 1", toilet, "stream", bath1, 20.42, M),
        ("Basin 1", basin_, "stream", bath1, 19.66, M),
        ("Shower 2", small, "street", 19.57, 4.492, M),
        ("Toilet 2", toilet, "left", bath2, 20.36, M),
        ("Basin 2", basin_, "left", bath2, 21.25, M),
        ("Shower of the helper", small, "street", 11.07, 5.63, A),
        ("Toilet of the helper", toilet, "stream", P.W2 - 0.065, 12.88, A),
        ("Basin of the helper", basin_, "street", 11.07, 4.96, A),
        ("Toilet of the WC", toilet, "sea", 31.53, 3.36, D),
        ("Basin of the WC", basin_, "sea", 31.53, 4.12, D),
        ("Toilet at the dining place", toilet, "left", P.E0 + 0.11, 29.46, D),
        ("Basin at the dining place", basin_, "street", 28.71, 12.88, D),
        ("Shower above", small, "street", 29.71, 9.96, U - 0.006),
        ("Toilet above", toilet, "stream", P.E0 - 0.079, 30.82, U - 0.006),  # before the tiles, on the tray
        ("Basin above", basin_, "street", 29.719, 9.22, U),
    ):
        stand(what, comp, back, wall, start, z)
    outside = [(0.0, 0.6, "grill"), (0.6, 0.75, "drawers"), (0.75, 1.35, "sink")]
    # it stands out from the wall: the cook looks past it to the pond, with the table at their side. The hood hangs by its flue from the roof
    stand(
        "Cooking place outside", CASE("Row", 1.35, 0.60, 0.90, "Stone light", outside, "outside"), "stream", 13.00, 30.31, D
    )  # 1.05 m to the counter behind the cook
    hx, hy = P.SPOTS["Grill of the cooking place outside"]
    above = min(a * hx + b * hy + c for q, a, b, c in planes(P.ROOFS["water"].rect, P.ROOFS["water"].eave) if q.buffer(0.01).contains(Point(hx, hy)))
    bx("Lid of the grill", "40 Joinery", "Steel", hx - 0.235, hx + 0.235, hy - 0.255, hy + 0.255, D + 0.90, D + 1.04)
    bx("Grip of the grill", "40 Joinery", "Dark metal", hx - 0.26, hx - 0.235, hy - 0.18, hy + 0.18, D + 0.97, D + 0.99)
    bx("Hood over the grill", PIPES, "Steel", hx - 0.28, hx + 0.27, hy - 0.35, hy + 0.35, D + 1.85, D + 2.05)
    bx("Hood over the grill, flue", PIPES, "Steel", hx - 0.24, hx - 0.08, hy - 0.08, hy + 0.08, D + 2.05, above + 0.45)
    bx("Hood over the grill, cowl", PIPES, "Steel", hx - 0.29, hx - 0.03, hy - 0.13, hy + 0.13, above + 0.45, above + 0.50)
    bx(
        "Access door to the manifold of the laundry", "40 Joinery", "White", 4.26, 4.78, 11.055, 11.067, P.A + 0.30, P.A + 1.00
    )  # flush, on the side of the helper
    stand("Cupboard of the lobby", CASE("Tall", 0.9, 0.40, 2.2, wood), "street", P.EAST2 + P.STONE / 2, 13.88, P.D)  # the esky, the rods, the cushions
    stand("Linen cupboard", CASE("Tall", 0.9, 0.60, 2.2, wood), "sea", 10.93, 4.95, A)  # beside the manifold, not before it
    stand("Cupboard for brooms", CASE("Tall", 0.6, 0.60, 2.2, wood, [(0, 0.6, "brooms")]), "sea", 10.93, 5.90, A)
    fans()
    for_the_family()
    yard()
    screens()
    # two cars, as large as they are sold, with their mirrors
    wheel = lambda k, x, y: side(
        f"wheel {k}", "Dark metal", [(y + 0.32 * math.cos(math.pi * i / 8), 0.32 + 0.32 * math.sin(math.pi * i / 8)) for i in range(16)], x, x + 0.22
    )
    body = side("body", "Car", [(0, 0.35), (0, 0.85), (0.95, 1.0), (1.75, 1.62), (3.6, 1.66), (4.45, 1.05), (4.6, 0.9), (4.6, 0.35)], 0.08, 1.77)
    wheels = (wheel(k, x, y) for k, (x, y) in enumerate(((0.05, 0.85), (1.58, 0.85), (0.05, 3.7), (1.58, 3.7))))
    car = define("Car, 4.60 x 1.85", [body, block("mirrors", "Dark metal", -0.05, 1.90, 1.55, 1.72, 0.95, 1.12), *wheels])
    put("Car", car, 2.12, 0.98, 0.05)
    put("Car", car, 4.92, 0.98, 0.05)


def wing(use):
    """The same two suites and the upper room, furnished for three ways of living"""
    M, U = P.M, P.U
    wood = "Timber light"
    case, shelf = lambda w: CASE("Case", w, 0.60, 2.36, wood), lambda w: CASE("Shelves", w, 0.35, 2.1, wood)
    w0, w2 = P.W0 + 0.11, P.W2 + 0.08
    stand("Bed of suite 2", bed(1.53), "sea", P.WEST2 - 0.11, 2.88, M)  # head to the wall towards the sea, a side free left and right
    if use == "adults":  # two grown children who come and go; the upper room is a study
        stand("Bed of suite 1", bed(1.53), "street", P.F1 + 0.185, 3.12, M)
        stand("Wardrobe of suite 1", case(1.5), "sea", 19.43, 3.85, M)
        # no desk in suite 1: a chair at a desk does not fit between the bed, the two doors and the wardrobe; one works at the long desk upstairs
        # nor in suite 2: between the wardrobe, the bed and the two doors a chair closes one of the ways
    elif use == "family":  # relatives stay for months: suite 1 is their living room with a small kitchen and a sofa bed, suite 2 their bedroom
        # the door of bath 1 opens over the other end of this wall: 1.5 m of wardrobe would leave no room for the small kitchen. Both in widths that
        # are sold: drawers of 450 and a sink of 600, and one frame of 1000
        halves = [(0, 0.45, "drawers"), (0.45, 1.05, "sink")]
        stand("Small kitchen of the apartment", CASE("Row", 1.05, 0.60, 0.90, wood, halves, "with a sink"), "sea", 19.43, 3.30, M)
        # 50 mm shallower than the others: one stands before it beside the open leaf of the door
        stand("Wardrobe of suite 1", CASE("Case", 1.0, 0.555, 2.36, wood), "sea", 19.43, 4.37, M)
        # its back to the wall towards the entrance: the winders of the louvre to the left and of the high one towards the way stay free
        stand("Sofa bed of the apartment", sofa(2.0), "street", P.F1 + 0.185, 2.97, M)
        table_with_chairs("Table of the apartment", 1.2, 0.7, 2.65, 16.80, M, "y", street=1, stream=2, chairs="Chair of the apartment")
        # suite 2 is furnished as in the adults' use. A bunk beside the double bed does not leave a stretcher its way, nor 1.5 m of wardrobe its place
    else:  # one works at home and receives visitors, who come in by the side way
        table_with_chairs("Desk of suite 1", 1.4, 0.65, w0 + 0.34, 15.9, M, "y", stream=1, chairs="Chair of suite 1")
        table_with_chairs("Table for talks", 1.1, 0.7, 4.50, 16.09, M, "x", street=2, sea=1, chairs="Chair for talks")
        stand("Shelves of suite 1", shelf(1.7), "sea", 19.43, 3.55, M)
    stand("Wardrobe of suite 2", case(1.5), "left", w0, 22.08, M)
    if use != "family":
        # the desk ends near the glass to the sea, and whoever works has the sea beside them and the room before them, no sun on the screen
        table_with_chairs("Long desk of the upper room", 2.6, 0.75, 9.73, 36.0, U, "y", stream=2, chairs="Chair of the upper room")
        stand("Wardrobe of the upper room", case(1.0), "street", 31.57, 8.95, U)  # for whoever sleeps here
        stand("Shelves of the upper room", shelf(0.9), "street", 31.57, 9.97, U)
        stand("Sofa bed of the upper room", sofa(2.0), "street", 33.3, 6.9, U)  # one sits looking at the sea
        put("Low table of the upper room", table(0.9, 0.45, 0.38), 7.9, 35.12, U, "n")
    else:  # one more place to sleep, with its own bath
        stand("Bed of the upper room", bed(1.53), "left", w2, 33.0, U)
        stand("Wardrobe of the upper room", case(1.25), "street", 31.57, 9.0, U)  # the high louvre beside it stays in reach
        table_with_chairs("Desk of the upper room", 1.4, 0.65, 9.73, 36.4, U, "y", stream=1, chairs="Chair of the upper room")
    # one looks to the sea from it, the wall at one's back. Shallow, so that 0.95 m is left to the rail: a child who climbs it does not reach over
    bench = define("Bench of the balcony", [block("seat", "Timber", -0.55, 0.55, -0.19, 0.19, 0.40, 0.45), *legs(-0.52, 0.52, -0.17, 0.17, 0.40, 0.05)])
    stand("Seat on the balcony", bench, "street", 37.97, 7.40, U - 0.05)  # before the leaf that stays; the way out is beside it


def machines():
    """What makes the water go round, and the cool. The stream and the swimming pool share nothing."""
    x0, x1, y0, y1 = P.CHAMBER
    low = P.POOLS[-1][2] - 0.55
    room = box(x0, y0, x1, y1).difference(P.stream(*P.POOLS[-1][:2]).buffer(0.2))
    plate("Room of the pond, floor", PIPES, "Concrete", room, low - 0.15, 0.15)
    clear = room.buffer(-0.15, join_style=2).intersection(
        box(x0, y0, x1, y1 - 0.21)
    )  # the front wall holds back earth and water: 150 of concrete behind the stone
    walls_ = room.difference(clear).difference(box(x0, y1 - 0.06, P.E2, y1))
    slot = box(16.10, 39.95, 16.60, 40.05)  # where the air pipe leaves through the wall
    plate("Room of the pond, walls", PIPES, "Concrete", walls_.difference(slot), low, P.D - 0.08 - low)
    plate("Room of the pond, walls, below the air pipe", PIPES, "Concrete", walls_.intersection(slot), low, -1.61 - low)
    plate("Room of the pond, walls, over the air pipe", PIPES, "Concrete", walls_.intersection(slot), -1.51, P.D - 0.08 + 1.51)
    dry = low + 0.45  # on a plinth, so that a leak does not drown it
    bx("Plinth in the room of the pond", PIPES, "Concrete", x0 + 0.88, x1 - 0.16, y0 + 0.16, y0 + 0.95, low, dry)
    bx(
        "Plinth under the drum filter", PIPES, "Concrete", x0 + 0.20, x0 + 0.86, y0 + 0.18, y0 + 0.84, low, dry - 0.25
    )  # it stands lower, at the level of the water
    for name, x, w, d, h, mat in (
        ("Drum filter", 0.22, 0.62, 0.62, 0.65, "Dark metal"),
        ("Biofilter", 0.92, 0.65, 0.60, 0.85, "Return pipe"),  # for 19 m3 turned over in 2 h; size assumed, ask the supplier
        ("Pump of the stream", 1.80, 0.40, 0.25, 0.30, "Car"),
        ("Pump of the pond", 2.28, 0.40, 0.25, 0.30, "Car"),
        ("Lamp against algae", 1.80, 0.85, 0.12, 0.12, "White"),
        ("Air pump, on a battery", 1.80, 0.30, 0.22, 0.20, "Dark metal"),
    ):
        lift = {"Drum filter": -0.25, "Lamp against algae": 0.62, "Air pump, on a battery": 0.90}.get(name, 0.0)
        bx(name, PIPES, mat, x0 + x, x0 + x + w, y0 + 0.20, y0 + 0.20 + d, dry + lift, dry + lift + h)
    bx("Front of the room of the pond", FENCES, "Stone", x0, P.E2, y1 - 0.06, y1, P.POOLS[-1][2] - 0.1, P.D - 0.08)
    a, b, c, d = machine_hatch()
    bx("Hatch to the room of the pond, frame", FLOORS, "Steel", a, c, b, d, P.D - P.LIP - 0.042, P.D - P.LIP - 0.03)
    bx("Hatch to the room of the pond", FLOORS, "Timber", a + 0.004, c - 0.004, b + 0.004, d - 0.004, P.D - P.LIP - 0.03, P.D - P.LIP)
    bx(
        "Machines of the swimming pool, in a box", PIPES, "Boards", *P.POOL_MACHINES, P.GARDEN - 0.05, P.GARDEN + 0.75
    )  # low, lined and vented, far from every bed
    paving = lambda x, y: P.D - 0.05 + (P.GARDEN - P.D + 0.05) * (y - 31.2) / (P.STEPS_END - 31.2) - 0.015 * (P.W0 - x)
    plate("Pumps for the waste water, shaft", PIPES, "Concrete", Point(1.30, 31.6).buffer(0.55, 8), -3.90, 3.90 + paving(1.30, 32.0) - 0.045)
    plate("Pumps for the waste water, lid", PIPES, "Dark metal", Point(1.30, 31.6).buffer(0.40, 8), lambda x, y: paving(x, y) - 0.04, 0.045)
    hot = define(
        "Heat pump for hot water, 315 l",
        [solids.solid("body", "White", [(0.33 * math.cos(math.pi * k / 8), 0.33 * math.sin(math.pi * k / 8), 0.0) for k in range(16)], (0, 0, 1.90))],
    )
    bx("Heat pump for hot water, base", PIPES, "Concrete", 6.76, 7.48, 6.50, 7.22, -0.1, 0.17)
    put("Heat pump for hot water, front", hot, 7.12, 6.86, 0.17, tag=PIPES)
    at_ = (0.485, 42.35)  # at the garden end of the side way: far from every bed, and the way stays free for a stretcher
    bx(
        "Heat pump for hot water, back, base",
        PIPES,
        "Concrete",
        at_[0] - 0.33,
        at_[0] + 0.395,
        at_[1] - 0.33,
        at_[1] + 0.33,
        P.GARDEN - 0.3,
        P.GARDEN + 0.08,  # above the paving of the way and the deck, not sunk in it
    )
    put("Heat pump for hot water, back", hot, *at_, P.GARDEN + 0.08, tag=PIPES)
    pump_screen(at_)
    if not there("dry"):
        bx("Boards, inverter and network", PIPES, "White", 2.12, 2.36, 6.70, 7.50, 0.9, 1.9)
        bx("Battery", PIPES, "White", 3.0, 4.1, 6.62, 6.87, 0.30, 1.35)
    if not there("wet"):  # else that trade draws the pipes of the stream
        deep = lambda x, y: min(-0.45, P.land(max(y, 6)) - 0.35)
        for k, ((xa, ya), (xb, yb)) in enumerate(zip(P.RETURN, P.RETURN[1:]), 1):
            n = 12 if abs(yb - ya) > 10 else 1
            for i in range(n):
                p, q = [(xa + (xb - xa) * s / n, ya + (yb - ya) * s / n) for s in (i, i + 1)]
                v = (q[0] - p[0], q[1] - p[1], deep(*q) - deep(*p))
                across = (-(v[1]), v[0])
                L = math.hypot(*across)
                ux, uy = across[0] / L * 0.055, across[1] / L * 0.055
                z = deep(*p)
                prism(
                    "Home",
                    f"Return pipe {k}.{i + 1}",
                    PIPES,
                    "Return pipe",
                    [(p[0] - ux, p[1] - uy, z), (p[0] + ux, p[1] + uy, z), (p[0] + ux, p[1] + uy, z + 0.11), (p[0] - ux, p[1] - uy, z + 0.11)],
                    v,
                )
    unit = define(
        "Outdoor unit, 1.05 x 0.33 x 1.34, coil coated for the coast, fixings of 316",
        [block("body", "White", 0, 1.05, 0, 0.33, 0.06, 1.398), block("grille", "Dark metal", 0.08, 0.80, -0.01, 0.0, 0.14, 1.34)],
    )
    for k, (x, y) in enumerate(P.COOLERS, 1):
        solids.place("Home", f"Outdoor unit {k}", PIPES, unit, frame_to((x + 1.05, y + 0.33, 0.16), (-1, 0, 0), (0, -1, 0)))  # it blows to the garden
        bx(f"Base of outdoor unit {k}", PIPES, "Concrete", x - 0.05, x + 1.10, y - 0.05, y + 0.40, -0.1, 0.16)
        for n, dx in enumerate((0.10, 0.85), 1):
            bx(f"Outdoor unit {k}, foot {n}", PIPES, "Dark metal", x + dx, x + dx + 0.10, y, y + 0.33, 0.16, 0.22)
    cooler = lambda w, d, h: define(
        f"Cooling unit, {w * 1000:.0f} x {d * 1000:.0f} x {h * 1000:.0f}",
        [block("body", "White", 0, w, 0, d, 0, h), block("slot", "Dark metal", 0.05, w - 0.05, 0.02, 0.10, -0.004, 0.0)],
    )
    for room, back, wall, start, floor in (
        ("reception", "left", P.W2 + 0.065, 11.4, P.A),
        ("helper", "sea", 14.83, 2.4, P.A),
        ("guests", "sea", 18.18, 12.3, P.M),
        ("grandparents", "street", 24.255, 13.6, P.M),  # beside the wardrobe, back to back with their bath: its drain falls without crossing a lintel
        ("suite 1", "street", 14.97, 2.6, P.M),
        ("suite 2", "sea", 26.49, 2.6, P.M),
        ("parents", "street", 35.07, 3.3, P.D),
        ("living", "left", P.W2 + 0.11, 37.2, P.D),
        ("kitchen", "left", P.W2 + 0.11, 33.6, P.D),
        ("upper room", "left", P.W2 + 0.08, 34.2, P.U),
    ):
        large = room in ("reception", "living", "upper room")
        high = 0.325 if large else 0.299
        base = floor + (2.35 if floor == P.D and "parents" not in room else 2.42)
        ceiling = next((q[4] for name, q in FLAT.items() if name.lower() == room), None)
        if ceiling:  # it hangs below a flat ceiling, with the air over it that its maker asks
            base = min(base, ceiling - high - 0.05)
        stand(f"Cooling unit, {room}", cooler(*((1.1, 0.257, high) if large else (0.798, 0.219, high))), back, wall, start, base, PIPES)
    outer = box(
        2.30, 1.90, 6.90, 4.20
    )  # 4.3 x 2.0 x 1.2 m of water inside: 10 m3. Its lid and floor reach out, so that the ground holds it down when it is empty
    plate("Rainwater tank under the cars, walls", PIPES, "Concrete", outer.difference(outer.buffer(-0.15, join_style=2)), -2.10, 1.20)
    plate("Rainwater tank under the cars, floor", PIPES, "Concrete", outer.buffer(0.25, join_style=2), -2.30, 0.20)
    hatch = box(P.TANK_HATCH[0], P.TANK_HATCH[2], P.TANK_HATCH[1], P.TANK_HATCH[3])
    plate("Rainwater tank under the cars, lid", PIPES, "Concrete", outer.buffer(0.25, join_style=2).difference(hatch), -0.90, 0.20)


MATERIALS = {
    "Soil": (92, 88, 60, 1),
    "Grass": (112, 142, 74, 1),
    "Gravel": (168, 160, 145, 1),
    "Paving": (196, 184, 162, 1),
    "Floor": (206, 194, 172, 1),
    "Stone": (214, 200, 172, 1),
    "Stone light": (226, 218, 202, 1),
    "Rock": (120, 114, 102, 1),
    "Pebbles": (150, 146, 132, 1),
    "Wall": (238, 232, 220, 1),
    "Timber": (134, 92, 58, 1),
    "Boards": (150, 112, 76, 1),
    "Timber light": (178, 138, 96, 1),
    "Lining boards": (223, 230, 219, 1),
    "Ceiling": (170, 128, 86, 1),
    "Roof": (112, 116, 120, 1),
    "Roof seam": (96, 100, 104, 1),
    "Solar": (28, 36, 58, 1),
    "Glass": (190, 215, 220, 0.3),
    "Water": (70, 110, 104, 0.7),
    "Falling water": (225, 238, 240, 0.7),
    "Pool water": (72, 168, 184, 0.7),
    "Pool tile": (120, 190, 200, 1),
    "Steel": (176, 176, 170, 1),
    "Dark glass": (24, 25, 27, 1),
    "Etched": (232, 238, 238, 0.22),
    "Bronze green": (74, 72, 58, 1),
    "Concrete": (158, 156, 150, 1),
    "Floor boards": (172, 128, 84, 1),
    "Granite": (142, 140, 134, 1),
    "Dark metal": (48, 48, 50, 1),
    "Linen": (232, 224, 208, 1),
    "Cushion": (168, 150, 118, 1),
    "Cane": (206, 172, 120, 1),
    "Return pipe": (60, 110, 170, 1),
    "White": (246, 246, 244, 1),
    "Tile rough": (180, 172, 158, 1),
    "Car": (150, 156, 160, 1),
}


TRADES = {  # module: the layers that belong to it
    "structure.members": ("12 Below ground", "13 Frame", "14 Roof framing"),
    "wet": ("20 Gutters", "21 Storm water", "22 Waste water", "23 Cold water", "24 Hot water", "25 Stream and pond", "26 Swimming pool"),
    "dry": ("30 Power", "31 Lights", "32 Switches and sockets", "33 Network and alarms", "34 Cooling and air"),
    "finish": ("40 Joinery", "41 Edges and trims"),
}


there = lambda trade: importlib.util.find_spec(trade) is not None  # is that trade already at work? Then it draws its own things, and the place holders go


def clear_bars():
    """Where two runs of a fence meet, or a post of the house stands in one: a bar that would stand inside a post is left out, one that only grazes it
    is moved to its face, and of two bars in one place one stays"""

    def box_of(p):
        c = [[q[i] + v[i] for i in range(3)] for q in p["outline"] for v in ((0, 0, 0), p["vec"])]
        return [min(q[i] for q in c) for i in range(3)], [max(q[i] for q in c) for i in range(3)]

    posts = [box_of(p) for p in parts if ("Post" in p["name"] or ", post" in p["name"]) and "base plate" not in p["name"]]
    kept, bars_ = [], []
    for p in parts:
        if ", bar " not in p["name"] and ", rod " not in p["name"]:
            kept.append(p)
            continue
        lo, hi = box_of(p)
        meets = lambda a, b: all(min(hi[i], b[i]) - max(lo[i], a[i]) > 0.002 for i in range(3))
        if any(meets(a, b) for a, b in bars_):
            continue
        gone = False
        for a, b in posts:
            if not meets(a, b):
                continue
            mid = [(lo[i] + hi[i]) / 2 for i in (0, 1)]
            if all(a[i] - 0.002 <= mid[i] <= b[i] + 0.002 for i in (0, 1)):
                gone = True
                break
            k = 0 if not a[0] <= mid[0] <= b[0] else 1
            shift = (b[k] - lo[k]) if mid[k] > b[k] else (a[k] - hi[k])
            p["outline"] = [[c + (shift if i == k else 0) for i, c in enumerate(q)] for q in p["outline"]]
            lo, hi = box_of(p)
        if not gone:
            kept.append(p)
            bars_.append((lo, hi))
    parts[:] = kept


def build(use="adults"):
    names.check()  # before anything is built
    ground()
    floors()
    walls()
    frame()
    n = roofs()
    water()
    fences()
    upper_rails()
    before_the_parents()
    shower_outside()
    below_front_terrace()
    ramp_rail()
    things()
    wing(use)
    machines()
    pond_room_ways()
    clear_bars()
    for trade in TRADES:  # each trade has a module of its own and adds its parts here
        if importlib.util.find_spec(trade):
            importlib.import_module(trade).build(use)
    return n


if __name__ == "__main__":
    n = build(*sys.argv[2:3])
    tags = [GROUND, FLOORS, WALLS, OPEN, FRAME, ROOF, WATER, FENCES, THINGS, SUN, PIPES]
    for trade, layers in TRADES.items():
        if importlib.util.find_spec(trade):
            tags += layers
            MATERIALS.update(getattr(sys.modules[trade], "MATERIALS", {}))
    used = {p["material"] for p in parts}
    model = dict(
        note="A first draft, for taste. NOT FINISHED and not checked. Not for construction.",
        parts=parts,
        components=list(COMP.values()),
        instances=list(INST.values()),
        tags=tags,
        materials={k: v for k, v in MATERIALS.items() if k in used},
        scenes=[
            dict(name="From the street", tags=tags, eye=(10, -30, 24), target=(10, 22, 0), ortho=0),
            dict(name="Plan", tags=[t for t in tags if t not in (ROOF, SUN)], eye=(10, 25, 60), target=(10, 25, 0), ortho=56),
        ],
    )
    assert not used - set(MATERIALS), used - set(MATERIALS)
    solids.write(sys.argv[1], model)
    print(len(parts), "solids,", n, "solar panels")
