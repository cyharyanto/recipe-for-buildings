#!/usr/bin/env python3
"""Looks at every single thing: does it stand the right way round, can it be used, and does it leave its place to others?

  python3 details.py MODEL.json [MODEL.json ...]
  python3 details.py MODEL.json --planted        does it notice what somebody could get wrong?

A thing knows its own front: it is the side of its negative y axis. What it needs there depends on what it is.
"""

import json
import re
import sys

import held
import manifold3d
import numpy as np
import plan as P
from shapely.geometry import Polygon, box

KINDS = {  # by the name of the component: what it is
    "Dining chair": "chair",
    "Sofa": "sofa",
    "Bed": "bed",
    "Case": "cupboard",
    "Tall": "cupboard",
    "Table": "table",
    "Shelves": "shelf",
    "Row": "worktop",
    "Toilet": "toilet",
    "Basin": "basin",
    "Bench": "bench",
    "Shower": "shower",
    "Island": "island",
}
FREE = dict(cupboard=0.60, worktop=0.80, toilet=0.50, basin=0.55, shelf=0.50)  # what one needs before it, in metres: our own measure


class Thing:
    def __init__(s, instance, component):
        s.name, s.comp = instance["name"], component["name"]
        s.kind = next((k for n, k in KINDS.items() if s.comp.startswith(n)), "other")
        s.M = np.array(instance["M"], float)
        pts = np.array([np.add(p, v) for b in component["body"] for p in b["outline"] for v in ((0, 0, 0), b["vec"])], float)
        s.lo, s.hi = pts.min(0), pts.max(0)

    def at(s, *p):
        return (s.M @ np.array([*p, 1.0]))[:3]

    def box(s, lo=None, hi=None):
        """A box of its own axes, as it lies in the house: lowest and highest corner"""
        a, b = s.at(*(s.lo if lo is None else lo)), s.at(*(s.hi if hi is None else hi))
        return np.minimum(a, b), np.maximum(a, b)

    def before(s, deep, high=1.0):
        """The room before its front"""
        return s.box((s.lo[0] + 0.03, s.lo[1] - deep, s.lo[2] + 0.05), (s.hi[0] - 0.03, s.lo[1] - 0.02, s.lo[2] + high))

    def behind(s, deep):
        return s.box((s.lo[0] + 0.05, s.hi[1] + 0.005, s.lo[2] + 0.3), (s.hi[0] - 0.05, s.hi[1] + deep, s.lo[2] + 0.9))


meet = lambda a, b, by=0.0: bool((np.minimum(a[1], b[1]) - np.maximum(a[0], b[0]) > by).all())


def wall_pieces():
    """The walls without their openings, as boxes: beside, below and above each opening"""
    out = []
    for n, w in enumerate(P.WALLS, 1):
        lo = w.lo
        top, k, pieces = P.EAVES[w.floor] + 0.36, w.a, []
        for a, b, sill, head, what in sorted(w.openings):
            pieces += [(k, a, w.floor, top), (a, b, w.floor, w.floor + sill), (a, b, w.floor + head, top)]
            k = b
        for a, b, z0, z1 in (*pieces, (k, w.b, w.floor, top)):
            if b - a > 0.01 and z1 - z0 > 0.01:
                p, q = ((a, lo, z0), (b, lo + w.t, z1)) if w.way == "x" else ((lo, a, z0), (lo + w.t, b, z1))
                out.append((np.array(p), np.array(q), f"wall {n}"))
    return out


def placed(model):
    """The things that somebody put down: does each stand, face and give room as it is used? Returns them too"""
    comps = {c["name"]: c for c in model["components"]}
    things = [Thing(i, comps[i["comp"]]) for i in model["instances"] if i["tag"].startswith("09") and not i["name"].startswith("Car")]
    corner = lambda p: np.array([np.add(q, v) for q in p["outline"] for v in ((0, 0, 0), p["vec"])], float)
    walls = wall_pieces()
    fixed = walls + [(corner(p).min(0), corner(p).max(0), p["name"]) for p in model["parts"] if p["tag"].startswith("05")]
    doors = [Thing(i, comps[i["comp"]]) for i in model["instances"] if i["name"].startswith(("Door", "Front door"))]
    out = []
    tables = [t for t in things if t.kind == "table"]
    for t in things:
        here = t.box()
        if t.kind == "chair":
            front, back = t.before(0.45), t.behind(0.45)
            faces, turned = [q for q in tables if meet(front, q.box())], [q for q in tables if meet(back, q.box())]
            if turned and not faces:
                out.append(f"{t.name} turns its back to {turned[0].name}")
            elif not faces and "balcony" not in t.name and "dress" not in t.name:
                out.append(f"{t.name} faces no table")
        if t.kind == "sofa":
            if any(meet(t.behind(0.6), q.box()) for q in tables):
                out.append(f"{t.name} turns its back to a table")
            if not any(meet(t.before(1.3), q.box()) for q in tables) and "bed" not in t.name and "Armchair" not in t.name:
                out.append(f"{t.name} has no table before it")
        if t.kind == "bed":
            head = t.box((t.lo[0] + 0.1, t.hi[1], 0.6), (t.hi[0] - 0.1, t.hi[1] + 0.25, 0.9))
            if not any(meet(head, w) for w in walls):
                out.append(f"{t.name} has its head in the open")
            # one gets in at the lower half of the bed
            sides = [t.box((t.lo[0] - 0.5, 0.3, 0.1), (t.lo[0] - 0.01, 1.0, 1.0)), t.box((t.hi[0] + 0.01, 0.3, 0.1), (t.hi[0] + 0.5, 1.0, 1.0))]
            shut = [any(meet(q, w, 0.01) for w in walls) or any(meet(q, o.box(), 0.01) for o in things if o is not t) for q in sides]
            if all(shut) or (t.hi[0] > 1.55 and any(shut)):
                out.append(f"{t.name}: one gets in from {2 - sum(shut)} of 2 sides")
        if t.kind in FREE:
            need = t.before(FREE[t.kind])
            for o in things:
                if o is not t and o.kind not in ("chair",) and meet(need, o.box(), 0.02):
                    out.append(f"{o.name} stands before {t.name}")
            for w in walls:
                if meet(need, w, 0.02):
                    out.append(f"{t.name} faces a wall")
                    break
        for o in things:
            if o.name > t.name and meet(here, o.box(), 0.015) and {t.kind, o.kind} != {"chair", "table"}:
                out.append(f"{t.name} and {o.name} share a place")
        for lo, hi, n in fixed:
            if meet(here, (lo, hi), 0.02):
                out.append(f"{t.name} stands in {n}")
                break
        for d in doors:
            if meet(here, d.box(), 0.01):
                out.append(f"{d.name} hits {t.name}")
        floors = [
            z
            for x0, x1, y0, y1, z in P.ROOMS.values()
            if x0 - 0.1 <= (here[0][0] + here[1][0]) / 2 <= x1 + 0.1 and y0 - 0.1 <= (here[0][1] + here[1][1]) / 2 <= y1 + 0.1
        ]
        if floors and min(abs(here[0][2] - z) for z in floors) > 0.15 and "bunk" not in t.name.lower() and t.kind != "basin":  # a basin hangs on the wall
            out.append(f"{t.name} does not stand on the floor")
    return things, out


def built(model):
    """What is built into the home can be used: openings, doors, switches and sockets, ceilings"""
    solids, walls = all_solids(model), [(lo, hi) for lo, hi, _ in wall_pieces()]
    return openings_used(solids) + doors_used(model, solids) + devices_free(model, solids, walls) + ceilings_whole(model, solids)


def seen_from_inside(model):
    """What one sees from where one stands: into no roof space, and no pipe"""
    seen = eyes_and_surfaces(model)
    return roof_space_seen(model, seen) + pipes_seen(model, seen)


def questions():
    """All that the gate asks of a home, the quick ones first: the trial of planted faults stops at the first that notices"""
    return (
        lambda m: placed(m)[1],
        in_line,
        filled,
        flush_floors,
        gutters_clear,
        built,
        plumb,
        posts_under_rails,
        linings_closed,
        eaves_closed,
        nobody_looks_into_a_roof,
        seen_from_inside,
    )


def look(model):
    """(the things, everything that is to repair)"""
    return placed(model)[0], sorted({line for ask in questions() for line in ask(model)})


# ---- what one passes on one way: (the axis, along x or y, [what has its middle on it]). "a | b" is the opening between two bodies
IN_LINE = {
    "arriving": (
        P.ARRIVE,
        0,
        [
            "Wall to the street, middle | Wall to the street, right",
            "Gate leaf",
            "Pier of the gate",
            "Roof over the gate",
            "Way from the gate",
            "Front door",
        ],
    ),
    "the cars": (sum(P.CAR_GATE) / 2, 0, ["Wall to the street, left | Wall to the street, middle", "Gate for cars, slat"]),
    "across": (
        P.ACROSS,
        1,
        [
            "Resting place",
            "Bridge, board",
            "Way across the court",
            "Beam over the way across",
            "Glass roof over the way across",
        ],
    ),
    "to the sea": (
        P.TO_THE_SEA,
        0,
        ["Stone in the court", "Floor of the upper room", "Gate to the water, pool, ", "Swimming pool, step"],
    ),
    "up": (P.UP, 0, ["Stair to the upper room, tread", "Post of the stair roof"]),
}
ALMOST = 0.025, 0.40  # metres. Nearer than the first is in line; further than the second is clearly beside it. Between the two it looks like a mistake


def spans(model):
    """How far each body goes along x and along y"""
    comps = {c["name"]: c for c in model["components"]}
    corner = lambda p: np.array([np.add(q, v) for q in p["outline"] for v in ((0, 0, 0), p["vec"])], float)
    out = [(p["name"], corner(p).min(0), corner(p).max(0)) for p in model["parts"]]
    for i in model["instances"]:
        t = Thing(i, comps[i["comp"]])
        ends = np.array([t.at(x, y, 0)[:2] for x in (t.lo[0], t.hi[0]) for y in (t.lo[1], t.hi[1])])
        out.append((t.name, ends.min(0), ends.max(0)))
    return out


def in_line(model):
    """Things that belong to one way, and yet stand a little beside its axis"""
    out, every = [], spans(model)

    def reach(name, k):
        got = [(lo[k], hi[k]) for n, lo, hi in every if n.startswith(name)]
        if not got:
            raise SystemExit(f"details.py: nothing in the model is called {name!r}. Name it as house.py does.")
        return min(a for a, _ in got), max(b for _, b in got)

    for way, (axis, k, names) in IN_LINE.items():
        for name in names:
            if " | " in name:
                a, b = (reach(n, k) for n in name.split(" | "))
                middle = (a[1] + b[0]) / 2
            else:
                middle = sum(reach(name, k)) / 2
            if abs(middle - axis) > ALMOST[0]:
                out.append(f"{name}: {abs(middle - axis) * 100:.0f} cm beside the axis of {way}")
    # doors that one sees one behind the other
    ways = [
        (w, (a + b) / 2, a, b, f"{what.split(',')[0]} at {w.way}={w.at:g}, {(a + b) / 2:.2f}")
        for w in P.WALLS
        for a, b, sill, head, what in w.openings
        if sill == 0 and what.startswith(("door", "front", "slide", "gap"))
    ]
    for w, m, a, b, n in ways:
        for w2, m2, a2, b2, n2 in ways:
            if w2.way == w.way and 0.3 < w2.at - w.at < 12 and abs(w2.floor - w.floor) < 1 and ALMOST[0] < abs(m - m2) < ALMOST[1]:
                at = (m + m2) / 2
                shut = any(
                    v.way == w.way
                    and w.at + 0.01 < v.at < w2.at - 0.01
                    and abs(v.floor - w.floor) < 1
                    and v.a < at < v.b
                    and not any(p < at < q for p, q, s, *_ in v.openings if s == 0)
                    for v in P.WALLS
                )
                if not shut:
                    out.append(f"{n} and {n2}: {abs(m - m2) * 100:.0f} cm out of line")
    return out


def filled(model):
    """Does what is built into each opening of a wall really fill it? A shutter that is too low leaves a hole, and nobody sees it in a list of sizes"""
    comps = {c["name"]: c for c in model["components"]}
    leaves = [Thing(i, comps[i["comp"]]).box() for i in model["instances"] if i["tag"].startswith("04")]
    tops = {p["name"]: max(q[2] + max(0.0, p["vec"][2]) for q in p["outline"]) for p in model["parts"] if p["name"].startswith("Wall ")}
    out = []
    for n, w in enumerate(P.WALLS, 1):
        k = 0 if w.way == "x" else 1
        top = tops.get(f"Wall {n}", 9.0)
        for a, b, sill, head, what in w.openings:
            if what == "gap" or what == "slide":
                continue
            low, high = w.floor + sill, min(w.floor + head, top - 0.12)
            room = [np.zeros(3), np.zeros(3)]
            room[0][k], room[1][k], room[0][1 - k], room[1][1 - k] = a + 0.03, b - 0.03, w.lo - 0.02, w.lo + w.t + 0.02
            room[0][2], room[1][2] = low + 0.02, high - 0.02
            mine = [q for q in leaves if meet(room, q, 0.004)]
            if not mine:
                out.append(f"the {what.split(',')[0]} in wall {n} at {a:.2f} is empty")
                continue
            up = max(q[1][2] for q in mine), min(q[0][2] for q in mine)
            if what in ("louvre", "high", "vent", "storm"):  # each bay by itself: blades and sashes behind each other hide nothing
                stacks = {}  # what stands above each other in one bay, such as two banks of blades
                for q in mine:
                    stacks.setdefault((round(q[0][k], 2), round(q[1][k], 2), round(q[0][1 - k], 2)), []).append((q[0][2], q[1][2]))
                ends = []
                for spans in stacks.values():
                    foot_, head_ = sorted(spans)[0]
                    for lo_, hi_ in sorted(spans)[1:]:
                        if lo_ - head_ > 0.075:
                            break
                        head_ = max(head_, hi_)
                    ends.append((foot_, head_))
                up = min(h for _, h in ends), max(f for f, _ in ends)
            if high - up[0] > 0.075 or up[1] - low > 0.075:
                out.append(
                    f"the {what.split(',')[0]} in wall {n} at {a:.2f} is {(high - low) * 1000:.0f} high, what fills it reaches from {(up[1] - low) * 1000:.0f} to {(up[0] - low) * 1000:.0f}"
                )
            if what in ("louvre", "high", "vent", "storm"):
                wide = max(q[1][k] for q in mine) - min(q[0][k] for q in mine)
                if b - a - wide > 0.03 or sum(q[1][k] - q[0][k] for q in mine) < b - a - 0.05:
                    out.append(f"the {what} in wall {n} from {a:.2f} to {b:.2f} is filled only over {wide:.2f} m")
    return out


# ---- what one uses: openings, doors, switches, ceilings. Asked of every one that the model has
corners_of = lambda p: np.array([np.add(q, v) for q in p["outline"] for v in ((0, 0, 0), p["vec"])], float)


def all_solids(model):
    """(name, tag, lowest, highest) of every part and of every piece of every thing"""
    comps = {c["name"]: c for c in model["components"]}
    out = []
    for p in model["parts"]:
        c = corners_of(p)
        out.append((p["name"], p["tag"], c.min(0), c.max(0)))
    for i in model["instances"]:
        M = np.array(i["M"], float)
        for b in comps[i["comp"]]["body"]:
            c = corners_of(b) @ M[:3, :3].T + M[:3, 3]
            out.append((f"{i['name']}, {b['name']}", i["tag"], c.min(0), c.max(0)))
    return out


def openings_used(solids):
    """Every opening in an outer wall can be opened, and keeps the insects out"""
    out = []
    for n, w in enumerate(P.WALLS, 1):
        for a, b, sill, head, what in w.openings:
            if what == "gap" or not P.inward(w, (a + b) / 2):
                continue
            name, at = f"the {what.split(',')[0]} in wall {n} at {a:.2f}", f"wall {n} {a:.2f}"
            screen = [q for q in solids if q[0].startswith(f"Fly screen, {at}, ")]
            if not any("mesh" in q[0] or "cassette" in q[0] for q in screen):
                out.append(f"{name} has no screen against insects")
            if what in ("louvre", "high", "vent", "storm"):
                moves = any(q[0].startswith((f"Sash, {at},", f"Steel shutter, {at},")) for q in solids)
            else:
                k = 0 if w.way == "x" else 1
                moves = any(
                    q[1].startswith("04")
                    and ("handle" in q[0] or "grip" in q[0])
                    and a - 0.1 < (q[2][k] + q[3][k]) / 2 < b + 0.1 + (b - a)
                    and abs((q[2][1 - k] + q[3][1 - k]) / 2 - (w.lo + w.t / 2)) < 1.0
                    and abs(q[2][2] - w.floor - 1.0) < 0.5
                    for q in solids
                )
            if not moves:
                out.append(f"{name} cannot be opened")
    return out


def doors_of(model):
    """(name, leaf as (lowest, highest), hinge as (x, y), names of its pieces) of every hinged door leaf"""
    comps = {c["name"]: c for c in model["components"]}
    out = []
    for i in model["instances"]:
        if not (i["tag"].startswith("04") and i["comp"].startswith("Door ")):
            continue
        M = np.array(i["M"], float)
        box_ = {}
        for b in comps[i["comp"]]["body"]:
            c = corners_of(b) @ M[:3, :3].T + M[:3, 3]
            box_[b["name"]] = (c.min(0), c.max(0))
        leaf = box_["leaf"]
        hinges = [box_[k] for k in box_ if k.startswith("hinge")]
        h = np.mean([(lo + hi) / 2 for lo, hi in hinges], 0)[:2] if hinges else None
        out.append((i["name"], leaf, h, list(box_)))
    return out


HANGS = ("peg", "Hooks", "Towel rail", "Case", "Tall", "Wardrobe", "cupboard", "Cupboard")


def doors_used(model, solids):
    """Every leaf has a handle on both faces and a latch; no two open leaves meet; no leaf swings into a hook or a cupboard"""
    out, doors = [], doors_of(model)
    for name, (lo, hi), hinge, pieces in doors:
        for what in ("handle in", "handle out", "latch", "hinge"):
            if not any(p.startswith(what) for p in pieces):
                out.append(f"{name} has no {what}")
    for n, (name, (lo, hi), _h, _p) in enumerate(doors):
        for name2, (lo2, hi2), _h2, _p2 in doors[n + 1 :]:
            if meet((lo, hi), (lo2, hi2), 0.005):
                out.append(f"the open leaves of {name} and {name2} meet")
    hung = [q for q in solids if any(k in q[0] for k in HANGS) and not q[1].startswith("04")]
    for name, (lo, hi), hinge, _p in doors:
        if hinge is None:
            continue
        ends = np.array([(x, y) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])])
        u = ends[np.argmax(((ends - hinge) ** 2).sum(1))] - hinge
        along = 0 if abs(u[0]) > abs(u[1]) else 1  # the open leaf lies along this axis
        long = abs(u[along])
        # closed it lies across that axis: towards whichever side the opening is
        way, mid = ("x" if along == 1 else "y"), hinge
        side_ = 0
        for w in P.WALLS:
            k = 0 if w.way == "x" else 1
            if w.way != way or abs(mid[1 - k] - (w.lo + w.t / 2)) > 0.2:
                continue
            for a, b, sill, head, what in w.openings:
                if "door" in what and a - 0.05 < mid[k] < b + 0.05 and abs(w.floor + sill - lo[2]) < 0.1:
                    side_ = 1 if (a + b) / 2 > mid[k] else -1
        if not side_:
            continue
        a_open = np.arctan2(np.sign(u[along]) * (along == 1), np.sign(u[along]) * (along == 0))
        a_shut = np.arctan2(side_ * (along == 0), side_ * (along == 1))
        turn = (a_shut - a_open + np.pi) % (2 * np.pi) - np.pi
        sweep = Polygon(
            [
                tuple(hinge),
                *[tuple(hinge + 0.97 * long * np.array((np.cos(a_open + turn * t), np.sin(a_open + turn * t)))) for t in np.linspace(0.08, 0.92, 12)],
            ]
        )
        for n, tag, lo2, hi2 in hung:
            if min(hi2[2], hi[2]) - max(lo2[2], lo[2]) > 0.01 and sweep.intersection(box(lo2[0], lo2[1], hi2[0], hi2[1])).area > 0.0015:
                out.append(f"{name} swings into {n.split(',')[0]}")
    return out


DEVICES = ("Switch ", "Socket ", "Isolator ", "Intercom ")


def devices_free(model, solids, walls):
    """Nothing stands or hangs before a switch, a socket, an intercom or an isolator: 100 mm before its face are free"""
    names = {n.split(", ")[0] for n, *_ in solids if n.startswith(DEVICES)}
    bodies = {}
    for n, tag, lo, hi in solids:
        key = n.split(", ")[0]
        if key in names and tag[:2] in ("30", "31", "32", "33"):
            a, b = bodies.get(key, (lo, hi))
            bodies[key] = np.minimum(a, lo), np.maximum(b, hi)
    others = [q for q in solids if q[1][:2] in ("04", "05", "08", "09", "40") and not q[0].startswith("Chair")]  # a chair is moved
    out = []
    for key, (lo, hi) in bodies.items():
        size = hi - lo
        k = int(np.argmin(size[:2]))
        fronts = []
        for side_ in (-1, 1):
            a, b = lo.copy(), hi.copy()
            a[k], b[k] = (lo[k] - 0.10, lo[k] - 0.012) if side_ < 0 else (hi[k] + 0.012, hi[k] + 0.10)
            a[1 - k] += 0.01
            b[1 - k] -= 0.01
            a[2] += 0.01
            b[2] -= 0.01
            fronts.append((a, b))
        free = [f for f in fronts if not any(meet(f, w, 0.004) for w in walls)]
        if len(free) != 1:
            continue  # on a post or a joiner's part: both sides are open, and no side is its front for sure
        hit = next((n for n, _t, a, b in others if meet(free[0], (a, b), 0.004)), None)
        if hit:
            out.append(f"{hit.split(',')[0]} is before {key}")
    return out


def ceilings_whole(model, solids):
    """A flat ceiling has no slot along a wall, and nothing of the roof, of a pipe or of a cable comes through it"""
    import house

    out = []
    # structure, pipes and cables belong above a ceiling: what of them lies in the space below it is seen in the room. Devices and things belong there
    s = held.Solids(model)
    hidden = [i for i, t in enumerate(s.tags) if t[:2] in ("12", "13", "14", "20", "21", "22", "23", "24", "25", "26", "34")]
    # what runs within a boxing is not seen, whoever drew it
    cased = [i for i, n in enumerate(s.names) if n.startswith(("Boxed", "Duct in the corner"))]
    seen = lambda i: not any((s.lo[i, :2] >= s.lo[k, :2] - 0.005).all() and (s.hi[i, :2] <= s.hi[k, :2] + 0.005).all() for k in cased)
    hidden = [i for i in hidden if seen(i)]
    for name, (x0, x1, y0, y1, under) in house.FLAT.items():
        space = manifold3d.Manifold.cube((x1 - x0 - 0.24, y1 - y0 - 0.24, 0.20)).translate((x0 + 0.12, y0 + 0.12, under - 0.212))
        for i in hidden:
            if (
                s.lo[i, 2] < under - 0.012
                and s.hi[i, 2] > under - 0.212
                and (s.lo[i, :2] < (x1 - 0.12, y1 - 0.12)).all()
                and (s.hi[i, :2] > (x0 + 0.12, y0 + 0.12)).all()
            ):
                if (
                    not s.names[i].startswith(("Cooling unit", "Boxed"))
                    and manifold3d.Manifold.batch_boolean([s.manifold(i), space], manifold3d.OpType.Intersect).volume() > 2e-5
                ):
                    out.append(f"{s.names[i]} shows below the ceiling of {name}")
        # seen from below, along each wall: a wall, a joiner's part, the flat ceiling or the raked lining closes the view into the roof
        closes = [i for i, n in enumerate(s.names) if s.tags[i][:2] in ("03", "05", "40") or n.startswith(("Flat ceiling", "Ceiling "))]
        lo_, hi_ = s.lo[closes], s.hi[closes]
        for k, at, a, b, sgn in ((0, x0, y0, y1, -1), (0, x1, y0, y1, 1), (1, y0, x0, x1, -1), (1, y1, x0, x1, 1)):
            open_ = 0
            for along in np.arange(a + 0.1, b - 0.1, 0.1):
                p = [0.0, 0.0]
                p[k], p[1 - k] = at + 0.012 * sgn, along
                got = [
                    closes[j]
                    for j in np.flatnonzero((lo_[:, :2] <= p).all(1) & (hi_[:, :2] >= p).all(1) & (lo_[:, 2] < under + 0.09) & (hi_[:, 2] > under - 0.6))
                ]
                if not got:
                    open_ += 1
                    continue
                column = manifold3d.Manifold.cube((0.004, 0.004, 0.69)).translate((p[0] - 0.002, p[1] - 0.002, under - 0.6))
                open_ += not any(manifold3d.Manifold.batch_boolean([s.manifold(i), column], manifold3d.OpType.Intersect).volume() > 0 for i in got)
            if open_ > 2:
                out.append(f"the ceiling of {name} has a slot at {'xy'[k]} = {at:.2f}, {open_ / 10:.1f} m long")
    return out


def eyes_and_surfaces(model):
    """Where eyes are, 1.6 m above every place to stand, and every face of what one cannot see through: (eyes, triangles, whose each is, the solids)"""
    import os
    import tempfile

    import read_model
    import walk

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(model, f)
    Z, _H, wet, *_ = walk.columns(f.name)
    os.unlink(f.name)
    stand_ = walk.room_for(Z, _H, wet, (0.25,)) >= 0.25
    eyes = np.array(
        [(*walk.where(i, j), Z[i, j] + 1.6) for i in range(0, Z.shape[0], 6) for j in range(0, Z.shape[1], 6) if stand_[i, j] and not np.isnan(Z[i, j])]
    )
    solids = read_model.from_data(model).solids
    tri, own = [], []
    for i, q in enumerate(solids):
        if q.look["name"] not in ("Glass", "Water"):
            faces = np.asarray(q.mesh.vertices)[np.asarray(q.mesh.faces)]
            tri.append(faces)
            own += [i] * len(faces)
    tri, own = np.concatenate(tri), np.array(own)
    return eyes, tri, own, solids


def first_seen(eyes, tri, own, way):
    """What each eye sees first when it looks this way, up or down: (eye, height of the point, triangle, whether it is seen from below)"""
    import shapely
    from shapely.strtree import STRtree

    up = 1 if way[2] > 0 else -1
    lean = np.array(way[:2]) / way[2]  # all of it sheared along the way of looking: then a ray is a point in plan
    flat = tri[:, :, :2] - tri[:, :, 2:] * lean
    a, b, c = flat[:, 0], flat[:, 1], flat[:, 2]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    keep = np.flatnonzero((np.abs(det) > 1e-9) & (tri[:, :, 2].max(1) > 0))
    at = eyes[:, :2] - eyes[:, 2:] * lean
    eye, hit = STRtree(shapely.polygons(flat[keep])).query(shapely.points(at), predicate="intersects")
    k = keep[hit]
    q = at[eye] - a[k]
    u = (q[:, 0] * (c[k, 1] - a[k, 1]) - q[:, 1] * (c[k, 0] - a[k, 0])) / det[k]
    v = (q[:, 1] * (b[k, 0] - a[k, 0]) - q[:, 0] * (b[k, 1] - a[k, 1])) / det[k]
    z = tri[k, 0, 2] + u * (tri[k, 1, 2] - tri[k, 0, 2]) + v * (tri[k, 2, 2] - tri[k, 0, 2])
    below = np.cross(tri[k, 1] - tri[k, 0], tri[k, 2] - tri[k, 0])[:, 2] < 0
    ahead = (z - eyes[eye, 2]) * up > 0.02
    eye, z, k, below = eye[ahead], z[ahead], k[ahead], below[ahead]
    order = np.lexsort((z * up, eye))
    first = order[np.r_[True, eye[order][1:] != eye[order][:-1]]] if len(order) else order
    return [(eye[n], z[n], k[n], below[n]) for n in first]


def around(*elevations):
    return [(np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)) for e in np.radians(elevations) for a in np.linspace(0, 2 * np.pi, 12, endpoint=False)]


def roof_space_seen(model, seen=None):
    """From no place where people stand can one look into a roof space: what closes it is what keeps out insects, bats and driven rain as well.
    Eyes look up in 37 directions, through glass and water; none may end on the underside of a roof sheet, of its seams or of a batten.
    A single ray through a junction is no finding, 8 rays at one square metre are"""
    import shapely

    eyes, tri, own, solids = seen or eyes_and_surfaces(model)
    covered = shapely.union_all([Polygon([v[:2] for v in p["outline"]]).buffer(0.02) for p in model["parts"] if p["name"].startswith("Roof ")])
    covered = covered.buffer(-0.32)  # at the very edge one sees the eave itself
    found = {}
    for way in [*around(12, 30, 55), (0.001, 0.0, 1.0)]:
        for eye, z, k, below in first_seen(eyes, tri, own, way):
            name = solids[own[k]].name
            if below and name.startswith(("Roof ", "Batten ", "Seams ")):
                x, y = eyes[eye, :2] + np.array(way[:2]) * (z - eyes[eye, 2]) / way[2]
                if covered.contains(shapely.Point(x, y)):
                    found.setdefault((int(x), int(y)), []).append((name, z))
    return [
        f"one looks into the roof space at x {x}, y {y}, z {v[0][1]:.1f}: {len(v)} ways end on {v[0][0].split(',')[0]}"
        for (x, y), v in sorted(found.items())
        if len(v) >= 8
    ]


def pipes_seen(model, seen=None):
    """No pipe, cable or duct is seen in a room unless somebody chose that: a hood with its duct boxed, the trap under a basin, the cabinet of a
    manifold. From every place to stand in a room one looks around, up and down; what is seen first is none of the services that run"""
    import house

    eyes, tri, own, solids = seen or eyes_and_surfaces(model)
    rooms = [*house.FLAT.values(), (6.62, 10.95, 29.6, 37.9, 4.4)]  # and the upper room
    inside = [n for n, e in enumerate(eyes) if any(x0 < e[0] < x1 and y0 < e[1] < y1 and under - 1.4 < e[2] < under for x0, x1, y0, y1, under in rooms)]
    eyes = eyes[inside]
    runs = re.compile(r"^(C |H |RW |CH |HR |WS |ST |VT |DP |SW |Conduit |Data conduit |Refrigerant |Condensate |Duct of |Solar cable )")
    found = {}
    for way in around(-55, -30, -10, 10, 30):
        for eye, _z, k, _below in first_seen(eyes, tri, own, way):
            name = solids[own[k]].name
            if runs.match(name):
                found.setdefault(name.split(".")[0], []).append(eyes[eye])
    return [f"{n} is seen in the room, from x {v[0][0]:.1f}, y {v[0][1]:.1f}: {len(v)} ways" for n, v in sorted(found.items()) if len(v) >= 6]


def posts_under_rails(model):
    """No post ends at the height of the top of the rail that it carries: the rail lies on the post, or the post stands clear above it. Two faces at
    one height show as one, and water stands in the joint"""
    import held
    import manifold3d

    solids = held.Solids(model)
    lo, hi = np.array(solids.lo), np.array(solids.hi)
    rails = [n for n, name in enumerate(solids.names) if re.search(r"\brail\b", name, re.IGNORECASE) and ", post " not in name]
    out = []
    for n, name in enumerate(solids.names):
        if not re.search(r"(, post \d+$|^Post of the gate)", name.split(".")[0]) and not re.search(r", post [\d.]+ \d+$", name):
            continue
        x, y = (lo[n][:2] + hi[n][:2]) / 2
        for r in rails:
            if not (lo[r][0] - 0.02 < x < hi[r][0] + 0.02 and lo[r][1] - 0.02 < y < hi[r][1] + 0.02):
                continue
            column = manifold3d.Manifold.cube((0.006, 0.006, 8.0)).translate((x - 0.003, y - 0.003, -4.0))
            cut = solids.manifold(r) ^ column
            if not cut.is_empty() and abs(cut.bounding_box()[5] - hi[n][2]) < 0.006:
                out.append(f"{name} ends flush with the top of {solids.names[r]}")
                break
    return out


def eaves_closed(model):
    """Over an outer wall nothing leads from outside into the roof: no bird, possum or driven rain gets in. Across every outer wall, every 270 mm, the
    building is cut; in that cut the air just under the roof, over the wall, must not reach the open air outside. A gap below 8 mm is what a mesh or a
    flashing closes"""
    import shapely
    from shapely.geometry import Point

    import held
    import house

    solids = held.Solids(model)
    lo, hi = np.array(solids.lo), np.array(solids.hi)
    turned = {}

    def cut(n, k, s):
        """The section of a solid by the plane where coordinate k is s, as (across, height)"""
        if (n, k) not in turned:  # turned so that coordinate k points up, without mirroring the mesh
            turn = [[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, 0]] if k == 0 else [[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]]
            turned[n, k] = solids.manifold(n).transform(turn)
        outer, holes = [], []
        for ring in turned[n, k].slice(s).to_polygons():
            x, y = ring[:, 0], ring[:, 1]
            (outer if np.dot(x, np.roll(y, -1)) > np.dot(y, np.roll(x, -1)) else holes).append(shapely.Polygon(ring if k == 0 else ring[:, ::-1]))
        return shapely.difference(shapely.union_all(outer), shapely.union_all(holes))

    out = []
    for w_n, w in enumerate(P.WALLS, 1):
        k = 0 if w.way == "x" else 1  # the wall runs along this coordinate
        found = []
        for s in np.arange(w.a + 0.17, w.b - 0.15, 0.27):
            inner = P.inward(w, s)
            mid = w.lo + w.t / 2
            roof = P.roof_under(*((s, mid) if k == 0 else (mid, s)), w.floor)
            top = w.top if w.top is not None else house.top_of(w.floor)
            top = min(top, P.seat(w, s) or top)
            if not inner or roof is None or roof - top > 0.8:  # indoors, under the open sky, or with a storey between
                continue
            face = w.lo if inner > 0 else w.lo + w.t  # the outer one
            t0, t1 = sorted((face + inner * (w.t + 0.3), face - inner * 1.8))
            z0, z1 = roof - 1.2, roof + 0.3
            near = (lo[:, k] <= s) & (hi[:, k] >= s) & (hi[:, 1 - k] > t0) & (lo[:, 1 - k] < t1) & (hi[:, 2] > z0) & (lo[:, 2] < z1)
            stuff = shapely.union_all([cut(n, k, float(s)) for n in np.flatnonzero(near)]).buffer(0.004, join_style=2)
            # the wall and the room below its top are shut off: the doors there lead indoors
            indoors = sorted((face, face + inner * (w.t + 0.3)))
            air = shapely.box(t0, z0, t1, z1).difference(stuff).difference(shapely.box(indoors[0], z0, indoors[1], top - 0.05))
            here = next((g for g in getattr(air, "geoms", [air]) if g.covers(Point(mid, roof - 0.02))), None)
            if here is None:
                continue
            far = face - inner * 1.8
            beyond = shapely.union_all(
                [shapely.LineString([(far, z0), (far, z1)]), shapely.LineString([(face - inner * 0.02, z0), (far, z0)])]  # the far side, and below
            )
            if here.intersects(beyond):
                way_out = here.intersection(beyond).representative_point()
                found.append((s, way_out.x, way_out.y))
        if found:
            out.append(
                f"wall {w_n}: one gets from outside into the roof over it at {len(found)} places, from {w.way} {found[0][0]:.2f} to {found[-1][0]:.2f} (first way out at {found[0][1]:.2f}, {found[0][2]:.2f} high)"
            )
    return out


def nobody_looks_into_a_roof(model):
    """From below, whoever looks up under a roof sees a ceiling, a lining, a wall or a beam, and nowhere the sheet or its battens: that is a hole for
    birds, bats and driven rain, or a ceiling that somebody cut for something in another storey. Every 20 mm the first surface above the eye is asked.
    A slot under 40 mm is what a cover strip or a mesh closes"""
    from scipy import ndimage

    import read_model

    step, out = 0.02, []
    solids = [(q.name, *q.mesh.bounds, q.mesh.triangles) for q in read_model.from_data(model).solids if not re.search("[Cc]onduit|[Cc]able", q.name)]
    for roof, r in P.ROOFS.items():
        x0, x1, y0, y1 = max(r.rect[0], r.clip[0]), min(r.rect[1], r.clip[1]), max(r.rect[2], r.clip[2]), min(r.rect[3], r.clip[3])
        low = [q for n, q in P.ROOFS.items() if n == roof or roof != "upper" != n]  # whoever stands upstairs looks up at the upper roof only
        wide, deep = int((x1 - x0) / step), int((y1 - y0) / step)
        first, into = np.full((wide, deep), np.inf), np.zeros((wide, deep), bool)
        x, y = x0 + (np.arange(wide)[:, None] + 0.5) * step, y0 + (np.arange(deep)[None] + 0.5) * step
        eyes = np.full((wide, deep), r.eave)
        for q in low:  # below the lowest roof at this place, or the eye would stand in the roof of the terrace below
            eyes = np.where((x > q.rect[0]) & (x < q.rect[1]) & (y > q.rect[2]) & (y < q.rect[3]), np.minimum(eyes, q.eave), eyes)
        eyes = eyes - P.RAFTER_SEAT - P.LINING - 0.12
        eye = eyes.min()
        for name, lo, hi, triangles in solids:
            if hi[2] < eye or lo[0] > x1 or hi[0] < x0 or lo[1] > y1 or hi[1] < y0:
                continue
            hole = name.startswith((f"Roof {roof},", "Batten "))
            for t in triangles[triangles[:, :, 2].max(1) >= eye]:
                a = (t[:, :2] - (x0, y0)) / step - 0.5
                (i0, j0), (i1, j1) = np.maximum(np.ceil(a.min(0)).astype(int), 0), np.minimum(np.floor(a.max(0)).astype(int), (wide - 1, deep - 1))
                area = (a[1, 0] - a[0, 0]) * (a[2, 1] - a[0, 1]) - (a[2, 0] - a[0, 0]) * (a[1, 1] - a[0, 1])
                if i1 < i0 or j1 < j0 or abs(area) < 1e-9:
                    continue
                i, j = np.arange(i0, i1 + 1)[:, None], np.arange(j0, j1 + 1)[None]
                w = [((a[p, 0] - i) * (a[q, 1] - j) - (a[q, 0] - i) * (a[p, 1] - j)) / area for p, q in ((1, 2), (2, 0))]
                w.append(1 - w[0] - w[1])
                z = sum(w[k] * t[k, 2] for k in range(3))
                here = np.s_[i0 : i1 + 1, j0 : j1 + 1]
                seen = (w[0] >= -1e-9) & (w[1] >= -1e-9) & (w[2] >= -1e-9) & (z > eyes[here]) & (z < first[here] - 1e-6)
                first[here][seen], into[here][seen] = z[seen], hole
        sheet = r.eave + P.SLOPE * np.minimum(np.minimum(x - r.rect[0], r.rect[1] - x), np.minimum(y - r.rect[2], r.rect[3] - y))
        into &= first > sheet - P.RAFTER_SEAT + 0.01  # the battens of a lower roof under this one are seen from above
        holes, _n = ndimage.label(ndimage.binary_opening(into, np.ones((2, 2))))
        for k, (i, j) in enumerate(ndimage.find_objects(holes), 1):
            size = (holes[i, j] == k).sum() * step**2
            if size > 0.004:
                where = f"x {x0 + i.start * step:.2f} to {x0 + i.stop * step:.2f}, y {y0 + j.start * step:.2f} to {y0 + j.stop * step:.2f}"
                out.append(f"one looks from below into the roof {roof}: {size * 1e4:.0f} cm2 at {where}")
    return out


def linings_closed(model):
    """Along every edge of every roof the lined eave is closed: the space between lining and sheet does not open to the outside, whatever stands on
    the wall further in. Every 270 mm along the edge the building is cut, and the air above the lining must not come down beside it. A gap below 8 mm
    is what a mesh or a flashing closes. Where two roofs lie over each other, at their step, this does not ask"""
    import shapely

    import held

    solids = held.Solids(model)
    lo, hi = np.array(solids.lo), np.array(solids.hi)
    turned = {}

    def cut(n, k, s):
        if (n, k) not in turned:
            turn = [[0, 1, 0, 0], [0, 0, 1, 0], [1, 0, 0, 0]] if k == 0 else [[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]]
            turned[n, k] = solids.manifold(n).transform(turn)
        outer, holes = [], []
        for ring in turned[n, k].slice(s).to_polygons():
            x, y = ring[:, 0], ring[:, 1]
            (outer if np.dot(x, np.roll(y, -1)) > np.dot(y, np.roll(x, -1)) else holes).append(shapely.Polygon(ring if k == 0 else ring[:, ::-1]))
        return shapely.difference(shapely.union_all(outer), shapely.union_all(holes))

    out = []
    for roof, r in P.ROOFS.items():
        x0, x1, y0, y1 = max(r.rect[0], r.clip[0]), min(r.rect[1], r.clip[1]), max(r.rect[2], r.clip[2]), min(r.rect[3], r.clip[3])
        for side, k, edge, inward, a, b in (("left", 1, x0, 1, y0, y1), ("right", 1, x1, -1, y0, y1), ("street", 0, y0, 1, x0, x1), ("sea", 0, y1, -1, x0, x1)):
            found = []
            for s in np.arange(a + 0.2, b - 0.15, 0.27):
                p = edge + inward * 0.15
                xy = (s, p) if k == 0 else (p, s)
                if not (max(x0, r.clip[0]) <= xy[0] <= min(x1, r.clip[1]) and max(y0, r.clip[2]) <= xy[1] <= min(y1, r.clip[3])):
                    continue  # this part of the roof is cut away
                if sum(q.rect[0] <= xy[0] <= q.rect[1] and q.rect[2] <= xy[1] <= q.rect[3] for q in P.ROOFS.values()) > 1:
                    continue
                under = r.eave + P.SLOPE * min(xy[0] - r.rect[0], r.rect[1] - xy[0], xy[1] - r.rect[2], r.rect[3] - xy[1])
                t0, t1 = sorted((edge - inward * 0.4, edge + inward * 0.6))
                z0, z1 = under - 0.7, under + 0.3
                near = np.flatnonzero((lo[:, k] <= s) & (hi[:, k] >= s) & (hi[:, 1 - k] > t0) & (lo[:, 1 - k] < t1) & (hi[:, 2] > z0) & (lo[:, 2] < z1))
                cuts = {n: cut(n, k, float(s)) for n in near}
                up = shapely.LineString([(p, z0), (p, under + 0.1)])
                lining = shapely.union_all([c for n, c in cuts.items() if solids.names[n].startswith(f"Ceiling {roof},")]).intersection(up)
                if lining.is_empty:
                    continue  # an open eave: nothing boxes a space in
                stuff = shapely.union_all(list(cuts.values())).buffer(0.004, join_style=2)
                air = shapely.box(t0, z0, t1, z1).difference(stuff)
                above = up.difference(stuff).intersection(shapely.box(t0, lining.bounds[3], t1, z1))
                if above.is_empty:
                    continue
                gap = min(getattr(above, "geoms", [above]), key=lambda g: g.bounds[1])
                here = next((g for g in getattr(air, "geoms", [air]) if g.covers(gap.interpolate(0.5, normalized=True))), None)
                if here is None:
                    continue
                outside = edge - inward * 0.39
                if here.intersects(shapely.union_all([shapely.LineString([(outside, z0), (outside, under - 0.25)]), shapely.LineString([(t0, z0), (t1, z0)])])):
                    found.append(float(s))
            if found:
                out.append(f"roof {roof}, {side} edge: the lined eave is open at {len(found)} places, from {found[0]:.2f} to {found[-1]:.2f}")
    return out


def plumb(model):
    """Whatever stands upright stands plumb, whatever slope its rail follows: every bar, post, frame and leaf edge of walls, openings, fences and
    decks, within half a degree. What leans on purpose is told by its kind: a brace, a strap, a leg"""
    import held

    solids = held.Solids(model)
    out = []
    for n, name in enumerate(solids.names):
        if solids.tags[n][:2] not in ("03", "04", "05", "08", "13") or re.search(r"brace|strap|\bleg\b", name, re.IGNORECASE):
            continue
        v = np.asarray(solids.manifold(n).to_mesh().vert_properties, float)[:, :3]
        sides = np.linalg.svd(v - v.mean(0), full_matrices=False)[2]
        size = np.ptp(v @ sides.T, axis=0)
        longest, second = np.argsort(size)[::-1][:2]
        if size[longest] < 0.35 or size[second] > 0.17 or abs(sides[longest][2]) < 0.6:  # short, broad, or more lying than upright
            continue
        upper = v[:, 2] > v[:, 2].mean()
        axis = v[upper].mean(0) - v[~upper].mean(0)  # from the middle of the lower end to that of the upper: a sloping cut of an end does not tilt it
        lean = np.degrees(np.arccos(min(1.0, abs(axis[2]) / np.linalg.norm(axis))))
        if lean > 0.5:
            out.append(f"{name} leans {lean:.1f} degrees")
    return out


def boxes_of(model):
    """Every plain part with its two far corners: (name, tag, lo, hi)"""
    for p in model["parts"]:
        q = np.array([np.add(a, v) for a in p["outline"] for v in ((0, 0, 0), p["vec"])], float)
        yield p["name"], p["tag"], q.min(0), q.max(0)


def flush_floors(model):
    """Nothing of the pipes and pumps stands up out of the deck over the pond room, one of the best places to be: one walks there in the dark"""
    every = list(boxes_of(model))
    deck = [(lo, hi) for n, _, lo, hi in every if n.startswith("Terrace over the chamber")]
    lo, hi = np.min([a for a, _ in deck], 0), np.max([b for _, b in deck], 0)
    out = []
    for n, tag, a, b in every:
        mid = (a + b) / 2
        inside = (lo[:2] < mid[:2]).all() and (mid[:2] < hi[:2]).all()
        if inside and (tag[:2] == "25" or n.startswith(("Cover of the pond room", "Hatch to", "Air pipe"))) and b[2] > hi[2] + 0.005 and a[2] < hi[2] + 0.5:
            out.append(f"{n} stands {1000 * (b[2] - hi[2]):.0f} mm up out of the deck over the pond room")
    return out


def gutters_clear(model):
    """A gutter passes clear of every rail and balustrade: where they cut each other, water stands in the timber"""
    every = list(boxes_of(model))
    gutters = [(n, lo, hi) for n, _, lo, hi in every if n.startswith("Gutter ")]
    rails = [(n, lo, hi) for n, _, lo, hi in every if n.startswith("Rail of")]
    return [f"{g} is nearer than 10 mm to {r}" for g, a, b in gutters for r, c, e in rails if (a - 0.01 < e).all() and (c - 0.01 < b).all()]


def planted(model):
    """Faults put in on purpose: each has to be noticed. One planted home at a time, made when its turn comes"""
    import copy

    def moved(name, dx, dy):
        m = copy.deepcopy(model)
        for p in m["parts"]:
            if p["name"].startswith(name):
                p["outline"] = [[x + dx, y + dy, *z] for x, y, *z in p["outline"]]
        for i in m["instances"]:
            if i["name"].startswith(name):
                i["M"][0][3] += dx
                i["M"][1][3] += dy
        return m

    def lower(name, by):
        m = copy.deepcopy(model)
        for i in m["instances"]:
            if i["name"] == name:
                i["M"][2][3] -= by
        return m

    def turned(name):
        m = copy.deepcopy(model)
        for i in m["instances"]:
            if i["name"] == name:
                M = np.array(i["M"], float)
                M[:3, 0], M[:3, 1] = -M[:3, 0], -M[:3, 1]
                i["M"] = M.tolist()
        return m

    def without(start, holds=""):
        m = copy.deepcopy(model)
        m["parts"] = [p for p in m["parts"] if not (p["name"].startswith(start) and holds in p["name"])]
        return m

    def holed(start, wide, deep):
        """The model with a hole of this size in the middle of its largest part of that name"""
        m = copy.deepcopy(model)
        p = max((p for p in m["parts"] if p["name"].startswith(start)), key=lambda p: Polygon([v[:2] for v in p["outline"]]).area)
        ring = p["outline"]
        x, y = Polygon([v[:2] for v in ring]).representative_point().coords[0]
        n = np.linalg.svd(np.array(ring) - np.mean(ring, 0))[2][2]
        on = lambda u, v: [u, v, ring[0][2] - ((u - ring[0][0]) * n[0] + (v - ring[0][1]) * n[1]) / n[2]]
        p["holes"] = [*p["holes"], [on(x + a * wide / 2, y + b * deep / 2) for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))]]
        return m

    def changed(start, how):
        """The model with the first part whose name holds these words changed"""
        m = copy.deepcopy(model)
        k = next(k for k, p in enumerate(m["parts"]) if start in p["name"] and p["tag"][:2] in ("08", "13"))
        m["parts"][k] = how(m["parts"][k])
        return m

    def changed_any(start, how):
        m = copy.deepcopy(model)
        k = next(k for k, p in enumerate(m["parts"]) if p["name"].startswith(start))
        m["parts"][k] = how(m["parts"][k])
        return m

    def one_handle():
        m = copy.deepcopy(model)
        comp = next(i["comp"] for i in m["instances"] if i["tag"].startswith("04") and i["comp"].startswith("Door "))
        for c in m["components"]:
            if c["name"] == comp:
                c["body"] = [b for b in c["body"] if not b["name"].startswith("handle out")]
        return m

    def before_a_switch():
        m = copy.deepcopy(model)
        q = next(p for p in m["parts"] if p["name"].startswith("Switch ") and p["name"].endswith("Grandparents"))
        x, y, z = q["outline"][0]
        m["parts"].append(
            dict(
                q,
                name="Wardrobe set before it",
                tag="09 Joinery",
                outline=[[x - 0.3, y - 0.05, z - 0.3], [x + 0.3, y - 0.05, z - 0.3], [x + 0.3, y + 0.08, z - 0.3], [x - 0.3, y + 0.08, z - 0.3]],
                vec=[0, 0, 0.8],
            )
        )
        return m

    def unboarded(y0, y1):
        m = copy.deepcopy(model)
        m["parts"] = [p for p in m["parts"] if not (p["name"].startswith("Boards up to the roof") and all(y0 < v[1] < y1 for v in p["outline"]))]
        return m

    def ceiling(cut=0.0, pipe=False):
        m = copy.deepcopy(model)
        q = next(p for p in m["parts"] if p["name"] == "Flat ceiling, Parents")
        xs, ys, z = [v[0] for v in q["outline"]], [v[1] for v in q["outline"]], q["outline"][0][2]
        if cut:
            q["outline"] = [[v[0] + (cut if v[0] < min(xs) + 0.01 else 0), v[1], v[2]] for v in q["outline"]]
        if cut:  # where the roof comes low, its lining would close the view: the fault is a ceiling cut short with nothing under it
            m["parts"] = [p for p in m["parts"] if not p["name"].startswith("Ceiling ")]
        if pipe:
            x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            m["parts"].append(
                dict(
                    q,
                    name="Pipe that nobody boxed",
                    tag="24 Hot water",
                    holes=[],
                    outline=[[x, y, z - 0.15], [x + 0.6, y, z - 0.15], [x + 0.6, y + 0.1, z - 0.15], [x, y + 0.1, z - 0.15]],
                    vec=[0, 0, 0.1],
                )
            )
        return m

    cases = {
        "a window has no screen": lambda: without("Fly screen, wall", "mesh"),
        "a door has a handle on one face only": lambda: one_handle(),
        "a wardrobe stands before a switch": lambda: before_a_switch(),
        "a ceiling leaves a slot along a wall": lambda: ceiling(cut=0.2),
        "a pipe shows below a ceiling": lambda: ceiling(pipe=True),
        "a bar of a rail stands square to its slope, not plumb": lambda: changed(
            ", bar ", lambda p: {**p, "vec": [p["vec"][0] + 0.06 * p["vec"][2], p["vec"][1], p["vec"][2]]}
        ),
        "a post ends flush with the top of its rail": lambda: changed("Rail of the balcony, sea, post 2", lambda p: {**p, "vec": [0, 0, p["vec"][2] + 0.042]}),
        "the board behind a gutter is forgotten": lambda: without("Fascia suites, side to the stream", ""),
        "the end of a lower roof under the higher one stays open": lambda: without("Fascia grandparents, end under the higher roof"),
        "the ceiling of the bath upstairs is cut for pipes of the storey below, as it was": lambda: holed("Flat ceiling, Upper bath", 0.42, 1.38),
        "the lining at the landing is cut for a beam that runs above it, as it was": lambda: holed("Ceiling upper, side to the street", 1.9, 0.09),
        "a water pipe stands bare in a room": lambda: {
            **model,
            "parts": model["parts"]
            + [
                {
                    **next(p for p in model["parts"] if p["name"].startswith("C to ")),
                    "name": "C to nowhere.1",
                    "outline": [[9.0, 12.0, 0.2], [9.03, 12.0, 0.2], [9.03, 12.03, 0.2], [9.0, 12.03, 0.2]],
                    "vec": [0, 0, 2.6],
                    "holes": [],
                }
            ],
        },
        "the wall behind the dining place ends open into the roof": lambda: unboarded(30.0, 30.3),
        "the path lies 35 cm beside the gate, as it did": lambda: moved("Way from the gate", -0.35, 0),
        "the bridge is 10 cm off its line": lambda: moved("Bridge,", 0, 0.10),
        "a chair turns its back to the table, as ten did": lambda: turned("Dining chair 3"),
        "a bed stands in the room with its head in the open": lambda: moved("Bed of the parents", 0, 0.8),
        "a shutter is missing": lambda: moved("Shutter 32", -30.0, 0),
        "a shutter ends 300 mm too low, as many did": lambda: lower("Shutter 32", 0.30),
        "a louvre has lost its upper bank": lambda: moved("Shutter 60", -30.0, 0),
        "a lid stands proud of the deck": lambda: changed_any("Hatch to the room of the pond", lambda p: {**p, "vec": [0, 0, p["vec"][2] + 0.04]}),
        "the balustrade of the stair stands in the gutter": lambda: moved("Rail of the stair 7.3", -0.07, 0),
    }
    ask_all, whole = questions(), {}  # what the home as it is answers, per question, asked when first needed
    missed = 0
    for name, make in cases.items():
        m, new = make(), []
        for k, ask in enumerate(ask_all):
            found = set(ask(m))
            if found:
                if k not in whole:
                    whole[k] = set(ask(model))
                new = sorted(found - whole[k])
            if new:
                break
        del m
        missed += not new
        print(f"{'noticed' if new else 'MISSED '}  {name}: {'; '.join(new)[:120]}")
    return missed


if __name__ == "__main__":
    bad = 0
    if "--planted" in sys.argv:
        sys.exit(bool(planted(json.load(open(sys.argv[1], encoding="ascii")))))
    for file in sys.argv[1:]:
        things, found = look(json.load(open(file, encoding="ascii")))
        bad += len(found)
        print(f"{file.rsplit('/', 1)[-1]}: {len(things)} things, {len(found)} details to repair", *found, sep="\n  ")
    sys.exit(bool(bad))
