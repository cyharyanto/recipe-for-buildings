"""Every bar of the stream house as a centre line, placed so that no two share space. The model of the bars, the bar list and the sheets read this.

  python3 -m structure.bars [FOLDER]    writes FOLDER/structure-bars.json (same format as the house) and FOLDER/reports/bar-list.txt

Bars are placed one after another. A bar that would run into one already there is moved a little, in a direction that keeps it in its
concrete (the `nudges` of its kind). What finds no place is reported and stops the run. Laps and hooks are in the cut length.
Cover: 65 against ground and water, 50 over void formers and under slabs, 40 under finishes, inside. Grade D500N; 316 stainless in and near water.
"""

import collections
import math
import pathlib
import sys

import numpy as np
from shapely.geometry import LineString, box
import plan as P
import solids

from structure import calc
from structure import design as S

GRID = 0.4
STOCK, LAP = 12.0, 0.65  # longest bar that is bought, and the lap of an N16


class Placer:
    """Keeps every placed segment in a grid of cells, so that a new bar is only held against its neighbours"""

    def __init__(s):
        s.cells = collections.defaultdict(list)
        s.bars = []
        s.failed = []

    def segments(s, pts, closed):
        q = pts + pts[:1] if closed else pts
        return [(np.array(a, float), np.array(b, float)) for a, b in zip(q, q[1:])]

    def keys(s, a, b, r):
        lo, hi = np.floor((np.minimum(a, b) - r) / GRID).astype(int), np.floor((np.maximum(a, b) + r) / GRID).astype(int)
        for i in range(lo[0], hi[0] + 1):
            for j in range(lo[1], hi[1] + 1):
                for k in range(lo[2], hi[2] + 1):
                    yield (i, j, k)

    def clashes(s, segs, d):
        near = {}
        for a, b in segs:
            for key in s.keys(a, b, 0.02):
                for n, seg in s.cells.get(key, ()):
                    near[id(seg)] = seg
        if not near:
            return False
        A = np.array([x[0] for x in near.values()])
        B = np.array([x[1] for x in near.values()])
        R = np.array([x[2] for x in near.values()])
        for a, b in segs:
            d1, d2, r = b - a, B - A, a - A
            aa, e, f = d1 @ d1, (d2 * d2).sum(1), (d2 * r).sum(1)
            c, bb = r @ d1, d2 @ d1
            den = aa * e - bb * bb
            t1 = np.where(den > 1e-12, np.clip((bb * f - c * e) / np.where(den > 1e-12, den, 1), 0, 1), 0)
            t2 = np.clip((bb * t1 + f) / np.where(e > 1e-12, e, 1), 0, 1)
            t1 = np.clip((bb * t2 - c) / max(aa, 1e-12), 0, 1)
            gap = np.linalg.norm(a + np.outer(t1, d1) - (A + d2 * t2[:, None]), axis=1)
            if ((d / 2000 + R) - gap > 0.0012).any():
                return True
        return False

    def add(s, kind, member, d, pts, nudges=((0, 0, 0),), closed=False, extra=0.0, steel="D500N"):
        for n in nudges:
            moved = [tuple(float(p[i]) + n[i] for i in range(3)) for p in pts]
            segs = s.segments(moved, closed)
            if not s.clashes(segs, d):
                for a, b in segs:
                    seg = (a, b, d / 2000)
                    for key in s.keys(a, b, d / 2000):
                        s.cells[key].append((len(s.bars), seg))
                length = sum(float(np.linalg.norm(b - a)) for a, b in segs)
                laps = max(0, math.ceil(length / STOCK) - 1) if not closed else 0
                s.bars.append(dict(kind=kind, member=member, d=d, pts=moved, closed=closed, cut=length + extra + laps * LAP, steel=steel, laps=laps))
                return True
        s.failed.append((kind, member, d, [tuple(round(v, 3) for v in p) for p in pts[:2]]))
        return False


def shifts(axis, steps):
    out = []
    for v in steps:
        n = [0.0, 0.0, 0.0]
        n[axis] = v
        out.append(tuple(n))
    return out


ALONG = (0, 0.012, -0.012, 0.022, -0.022, 0.033, -0.033, 0.045, -0.045, 0.06, -0.06, 0.075, -0.075)
SMALL = (0, 0.014, -0.014, 0.024, -0.024, 0.036, -0.036, 0.05, -0.05)


def plus(a, b):
    return [tuple(x + y for x, y in zip(p, q)) for p in a for q in b]


def ring(cx, cy, z, r, turn, n=12):
    """A round tie with its corners where the upright bars stand"""
    return [(cx + r * math.cos(math.radians(turn) + 2 * math.pi * k / n), cy + r * math.sin(math.radians(turn) + 2 * math.pi * k / n), z) for k in range(n)]


def piles(pl):
    """The cages of the piles under the home, the boundary walls, the porch, the pool and the pond room"""
    out = []
    beams, under = S.foundation()
    for k, (p, length) in enumerate(zip(under, calc.pile_lengths()), 1):
        out.append((f"pile {k}", p["x"], p["y"], p["top"] - length, p["top"], S.PILE_D, 0.30))
    for k, (x, y) in enumerate(S.TANK_PILES, 1):
        out.append((f"rain tank pile {k}", x, y, S.TANK_UNDER - S.TANK_PILE_L, S.TANK_UNDER, S.PILE_D, 0.15))
    gate_piers = len(S.wall_piers()) - 2  # the last two stand beside the beam, under the car gate
    for k, (x, y, top) in enumerate(S.wall_piers(), 1):
        out.append((f"wall pier {k}", x, y, top - S.WALL_PIER_L, top, S.WALL_PIER_D, 0.27 if k <= gate_piers else -0.08))
    for k, x in enumerate((2.0, 4.5, 7.6, 10.1, P.PORCH[1] - 0.17), 1):
        out.append((f"porch pile {k}", x, P.PORCH[2] + 0.245, -S.PORCH_PIER, 0.0, S.PILE_D, -0.08))
    for k, (x, y, top, length, name) in enumerate(S.garden_piles(), 1):
        out.append((f"garden pile {k}", x, y, top - length, top, S.PILE_D, 0.22))
    for k, (x, y, top) in enumerate(S.stream_piers(), 1):  # their bars tie the shell down
        out.append((f"stream pier {k}", x, y, top - S.stream_pier_length(y), top, S.STREAM_PIER_D, 0.09))
    return out


def footing_offsets(name, way, centre):
    """Where the long bars of a footing beam of a boundary wall lie, across it: clear of the uprights of the wall"""
    wall = next(at for n, w, at, *_ in S.BOUNDARY_WALLS if name.startswith(n))
    d = (centre if way == "x" else max(0.075, wall) if wall < 1 else min(P.WIDE - 0.075, wall)) - centre
    return tuple(v - math.copysign(0.045, v) if abs(v - d) < 0.045 else v for v in (-0.150, 0.150))


def pile_bars(pl):
    """The upright bars go in first; the bars of the beams find their way past them, and the ties last"""
    cages = []
    grid_lines = [(B["way"], B["at"], B["a"], B["b"], ACROSS) for B in S.foundation()[0]] + [
        (w, at, a, b, footing_offsets(n, w, at)) for n, w, at, a, b, _ in S.boundary_beams()
    ]
    grid_lines += [(w, at, a, b, (-wide / 2 + 0.075, wide / 2 - 0.075)) for _, w, at, a, b, _, wide, *_r in S.garden_footings()]
    for name, x, y, z0, z1, D, into in piles(pl):
        r = D / 2 - 0.075 - 0.010 - 0.008  # to the middle of the upright bars
        lines = {0: [], 1: []}  # where the long bars of the beams over this pile will lie: by the axis that they are fixed in
        for way, at, a, b, offs in grid_lines:
            s_, c = (x, y) if way == "x" else (y, x)
            if abs(c - at) < 0.45 and a - 0.2 <= s_ <= b + 0.2:
                lines[1 if way == "x" else 0] += [at + v for v in offs]
        best = None
        for turn, rr in ((t, rr) for rr in (r, r - 0.008, r - 0.016, r - 0.026, r - 0.036) for t in range(0, 60, 2)):
            pts = [
                [(x + rr * math.cos(math.radians(turn + 15 + 60 * i)), y + rr * math.sin(math.radians(turn + 15 + 60 * i)), z) for z in (z0 + 0.075, z1 + into)]
                for i in range(6)
            ]
            tight = min((abs(q[0][axis] - v) for q in pts for axis in (0, 1) for v in lines[axis]), default=1.0)
            if not any(pl.clashes(pl.segments(q, False), 16) for q in pts) and (best is None or tight > best[0]):
                best = (tight, turn, rr, pts)
                if tight > 0.019:
                    break
        _, turn, r_, pts = best or (0, 0, r, pts)
        r = r_
        for q in pts:
            pl.add("pile", name, 16, q)
        cages.append((name, x, y, z0, z1, r, turn))
    return cages


def pile_ties(pl, cages):
    for name, x, y, z0, z1, r, turn in cages:
        z = z0 + 0.15
        while z < z1 - 0.03:
            if (
                not pl.add(
                    "pile tie",
                    name,
                    10,
                    ring(x, y, z, r + 0.0135, turn + 15),
                    shifts(2, (0, -0.014, -0.024, -0.036, -0.05, -0.064, -0.078)),
                    closed=True,
                    extra=0.20,
                )
                and z > z1 - 0.6
            ):
                pl.failed.pop()  # the head of this pile stands inside a deeper beam beside it, whose stirrups hold it
            z += 0.20 if z > z1 - 1.8 else 0.30


ACROSS = (-0.107, -0.040, 0.040, 0.107)


def beam_bars(pl):
    """All the long bars first, then all the stirrups, so that a stirrup steps aside for a crossing bar and not the reverse"""
    stirrups = []
    beams, _ = S.foundation()
    for k, B in enumerate(beams, 1):
        f, way, at, a, b = B["floor"], B["way"], B["at"], B["a"], B["b"]
        top = lambda s: S.floor_z(f, *S.point(way, at, s)) - S.BED
        pt = lambda s, v, z: (s, at + v, z) if way == "x" else (at + v, s, z)
        kinks = [a + 0.05, b - 0.05]
        side = 1 if way == "x" else 0
        for v in ACROSS:
            up = -0.102 if way == "y" else -0.084
            low = -S.BEAM_D + (0.086 if way == "y" else 0.068)
            for what, dz, sense in (("beam top", up, -1), ("beam bottom", low, 1)):
                across = [d for d in sorted((0.006 * j for j in range(-32, 33)), key=abs) if abs(v + d) <= 0.108]  # stays inside the stirrups
                add_long(
                    pl,
                    what,
                    f"ground beam {k}",
                    16,
                    [pt(s, v, top(s) + dz) for s in kinks],
                    plus(shifts(2, (0, sense * 0.018, sense * 0.036, sense * 0.054, sense * 0.072)), shifts(side, across)),
                )
        s = math.ceil((a + 0.08 - 0.15) / 0.2) * 0.2 + 0.15
        while s < b - 0.07:
            crossing = any(
                C["way"] != way
                and abs(C["at"] - s) < 0.19
                and C["a"] - 0.2 <= at <= C["b"] + 0.2
                and abs(S.floor_z(C["floor"], *S.point(C["way"], C["at"], at)) - S.BED - top(s)) < 0.3
                for C in beams
            )
            if not crossing:
                z1, z0 = top(s) - 0.070, top(s) - S.BEAM_D + 0.055
                stirrups.append(
                    (
                        "beam stirrup",
                        f"ground beam {k}",
                        [pt(s, -0.120, z0), pt(s, 0.120, z0), pt(s, 0.120, z1), pt(s, -0.120, z1)],
                        shifts(1 - side, ALONG),
                        0.20,
                    )
                )
            s += 0.2
    for name, way, at, a, b, ground in S.boundary_beams():
        pt = lambda s, v, z: (s, at + v, z) if way == "x" else (at + v, s, z)
        marks = [a + 0.05 + (b - a - 0.1) * k / max(1, round((b - a) / 4)) for k in range(max(1, round((b - a) / 4)) + 1)]
        for v in footing_offsets(name, way, at):  # inside the stirrups
            for dz in (-0.375, -0.575):
                up = -1 if dz > -0.45 else 1
                pl.add(
                    "footing beam", f"footing of the {name}", 16, [pt(s, v, ground(s) + dz) for s in marks], shifts(2, (0, up * 0.016, up * 0.03, up * 0.045))
                )
        s = a + 0.12
        while s < b - 0.1:
            z0, z1 = ground(s) - 0.595, ground(s) - 0.355
            stirrups.append(
                (
                    "footing stirrup",
                    f"footing of the {name}",
                    [pt(s, -0.166, z0), pt(s, 0.166, z0), pt(s, 0.166, z1), pt(s, -0.166, z1)],
                    shifts(0 if way == "x" else 1, ALONG),
                    0.15,
                )
            )
            s += 0.30
    for kind, member, pts, nudges, extra in stirrups:
        pl.add(kind, member, 10, pts, nudges, closed=True, extra=extra)


def add_long(pl, kind, member, d, pts, nudges, steel="D500N", depth=0):
    """A long bar that finds no straight way past what is there is cut into two lengths that lap beside each other"""
    if pl.add(kind, member, d, pts, nudges, steel=steel):
        return
    p, q = np.array(pts[0]), np.array(pts[-1])
    length = float(np.linalg.norm(q - p))
    if len(pts) != 2 or depth > 3 or length < 1.6:
        return
    pl.failed.pop()
    mid, over = (p + q) / 2, (q - p) / length * LAP / 2
    add_long(pl, kind, member, d, [tuple(p), tuple(mid + over)], nudges, steel, depth + 1)
    add_long(pl, kind, member, d, [tuple(mid - over), tuple(q)], nudges, steel, depth + 1)


def garden_bars(pl):
    for name, way, at, a, b, top, wide, deep, _, _ in S.garden_footings():
        pt = lambda s, v, z: (s, at + v, z) if way == "x" else (at + v, s, z)
        steel = "316" if "glass" in name else "D500N"
        if "glass fence" in name:  # the bars lie under the rebate for the channel
            top, deep = top - S.GLASS_REBATE, deep - S.GLASS_REBATE
        side = wide / 2 - 0.075
        for v in (-side, side):
            for z in (top - 0.085, top - deep + 0.085):
                add_long(pl, "garden footing", f"footing of the {name}", 16, [pt(a + 0.06, v, z), pt(b - 0.06, v, z)], shifts(2, (0, 0.016, -0.016)), steel)
        w, z0, z1 = side + 0.014, top - deep + 0.070, top - 0.070
        s_ = a + 0.14
        while s_ < b - 0.1:
            pl.add(
                "garden stirrup",
                f"footing of the {name}",
                10,
                [pt(s_, -w, z0), pt(s_, w, z0), pt(s_, w, z1), pt(s_, -w, z1)],
                shifts(0 if way == "x" else 1, ALONG),
                closed=True,
                extra=0.15,
                steel=steel,
            )
            s_ += 0.2
    end_cap_bars(pl)
    top = P.GARDEN - 0.50
    at = P.STEPS_END - P.SEAT_DEEP / 2
    for x0, x1 in P.SEA_BEDS:  # the seat walls
        x = x0 + 0.2
        while x < x1 - 0.1:
            pl.add("seat wall upright", "seat wall", 12, [(x, at + 0.10, top - 0.13), (x, at, top - 0.13), (x, at, P.GARDEN + P.SEAT - 0.11)], shifts(0, ALONG))
            x += 0.4
        for z in (P.GARDEN + 0.25, P.GARDEN - 0.15):
            add_long(pl, "seat wall level bar", "seat wall", 12, [(x0 + 0.06, at + 0.02, z), (x1 - 0.06, at + 0.02, z)], shifts(2, (0, 0.02, -0.02)))
    top = P.land(P.DEEP) - 0.30
    at = P.EDGE + 0.125
    x = 0.2
    while x < P.WIDE - 0.1:
        pl.add(
            "end wall upright",
            "wall at the end of the garden",
            16,
            [(x, at - 0.12, top - 0.14), (x, at, top - 0.14), (x, at, P.GARDEN - 0.15)],  # under the channels of the pool glass, which run out over this wall
            shifts(0, ALONG),
        )
        x += 0.4
    for z in (P.GARDEN - 0.17, (P.GARDEN + top) / 2):
        add_long(
            pl, "end wall level bar", "wall at the end of the garden", 12, [(0.06, at + 0.024, z), (P.WIDE - 0.06, at + 0.024, z)], shifts(2, (0, 0.02, -0.02))
        )


def end_cap_bars(pl):
    """In the capping beam of the end wall, of 316: two bars low, two high between the channels of the pool glass, and links"""
    top = P.GARDEN + 0.02
    front, rear = P.EDGE + 0.165, P.EDGE + 0.05
    low = top - S.CAP_DEEP + 0.06
    member = "capping beam of the end wall"
    for y in (rear, front):
        add_long(pl, "cap bar", member, 12, [(0.06, y, low), (P.WIDE - 0.06, y, low)], shifts(2, (0, 0.016, -0.012)), "316")
    marks = [0.06, *(v for c in (P.POOL_EDGE, P.TURN_X) for v in (c - 0.09, c + 0.09)), P.WIDE - 0.06]
    for a, b in zip(marks[::2], marks[1::2]):
        for y in (rear, front):
            add_long(pl, "cap bar", member, 12, [(a, y, top - 0.05), (b, y, top - 0.05)], shifts(2, (0, -0.012, -0.024)), "316")
    x = 0.15  # between the uprights of the wall and the anchors
    while x < P.WIDE - 0.08:
        high = top - (0.175 if min(abs(x - P.POOL_EDGE), abs(x - P.TURN_X)) < 0.10 else 0.037)
        pts = [(x, rear - 0.012, low - 0.012), (x, front + 0.012, low - 0.012), (x, front + 0.012, high), (x, rear - 0.012, high)]
        pl.add("cap link", member, 10, pts, shifts(0, ALONG), closed=True, extra=0.15, steel="316")
        x += 0.2


def gate_pier_bars(pl):
    """In the filled core of each gate pier: uprights from its footing to the head, a level bar at mid height and two at the head"""
    y0, y1 = S.GATE_PIER_Y
    foot = S.GATE_FOOT_TOP - S.GATE_FOOT_DEEP + 0.11
    for x in S.gate_piers():
        for k in range(5):
            y = y0 + 0.12 + (y1 - y0 - 0.24) * k / 4
            pl.add("gate pier upright", "gate pier", 16, [(x + 0.11, y, foot), (x, y, foot), (x, y, 2.40)], shifts(1, ALONG))
        for z in (1.20, 2.28, 2.38):
            pl.add("gate pier level bar", "gate pier", 12, [(x + 0.02, y0 + 0.06, z), (x + 0.02, y1 - 0.06, z)], shifts(2, (0, 0.016, -0.016)))


def beam_top_under(x, y, floor):
    """The top of the concrete, with its slab, of the ground beam below a place"""
    beams, _ = S.foundation()
    found = []
    for B in beams:
        s, c = (x, y) if B["way"] == "x" else (y, x)
        if abs(c - B["at"]) < 0.2 and B["a"] - 0.1 <= s <= B["b"] + 0.1 and abs(S.floor_z(B["floor"], x, y) - floor) < 0.6:
            found.append((abs(S.floor_z(B["floor"], x, y) - floor) > 0.05, abs(c - B["at"]), S.floor_z(B["floor"], x, y)))
    return (min(found)[2] if found else floor) - S.BED


def in_a_beam(x, y, floor, cover=0.04):
    """Is this place, seen from above, inside a ground beam with cover to spare?"""
    for B in S.foundation()[0]:
        s, c = (x, y) if B["way"] == "x" else (y, x)
        if abs(c - B["at"]) <= S.BEAM_W / 2 - cover and B["a"] + cover <= s <= B["b"] - cover and abs(S.floor_z(B["floor"], x, y) - floor) < 0.6:
            return True
    return False


def wall_bars(pl):
    for i, w in enumerate(P.WALLS, 1):
        if not S.is_block(w) or w.floor >= 1:
            continue
        c = S.centre_line(w)
        lid = 99.0  # a wall that reaches up to a floor has its bond beam under that slab, not in it
        if w.top is not None and w.top < P.M:
            lid = P.M - S.BED - S.SLAB_T
        z1 = min(S.low_top(w, w.a, w.b), lid)
        high = lambda s: min(S.top_at(w, s), lid)
        axis = 0 if w.way == "x" else 1
        pt = lambda s, v, z: (s, c + v, z) if w.way == "x" else (c + v, s, z)
        inside = lambda s, z: any(
            a - 0.05 < s < b + 0.05 and w.floor + sill - 0.05 < z < min(w.floor + head, z1 - 0.12) + 0.05 for a, b, sill, head, _ in w.openings
        )
        places = [k * 0.4 + 0.2 for k in range(int(w.a / 0.4) - 1, int(w.b / 0.4) + 2) if w.a + 0.09 <= k * 0.4 + 0.2 <= w.b - 0.09]
        places += [v for a, b, *_ in w.openings for v in (a - 0.09, b + 0.09) if w.a + 0.05 <= v <= w.b - 0.05 and all(abs(v - q) > 0.12 for q in places)]
        places += [v for v in (w.a + 0.1, w.b - 0.1) if all(abs(v - q) > 0.15 for q in places)]
        strong = i in S.STRONG_ENDS
        ends_ = [v for a, b in S.stretches(w) for v in S.end_cores(a, b)]  # the bars that brace: two at each end of every solid stretch
        places = [v for v in places if all(abs(v - q) > 0.11 for q in ends_)] + ends_
        for s in sorted(places):
            dia = 20 if strong and s in ends_ else 16
            if inside(s, w.floor + 0.3):
                continue
            x, y = pt(s, 0, 0)[:2]
            # a bar near the end of a wall gives way little outwards: there may be no concrete left
            near_end = min(s - w.a, w.b - s) < 0.35
            along = [v for v in ALONG if not near_end or v * ((w.a + w.b) / 2 - s) >= -0.023 * abs((w.a + w.b) / 2 - s)]
            top = beam_top_under(x, y, w.floor)
            reach = min([w.floor + 0.65, *(w.floor + sill - 0.06 for a, b, sill, head, _ in w.openings if a - 0.02 < s < b + 0.02)])
            v0 = next((v for v in (0.0, -0.045, 0.045) if in_a_beam(*pt(s, v, 0)[:2], w.floor)), 0.0)  # the beam may sit to one side of the wall
            foot = top - S.BEAM_D + 0.13
            side = next((v for v in (0.11, -0.11) if in_a_beam(*pt(s, v0 + v, 0)[:2], w.floor)), None)
            # the foot turns across the beam; where that leaves no room, along it: towards the middle of the wall, or away from it
            inward = 0.2 if s < (w.a + w.b) / 2 else -0.2
            cogs = [pt(s, v0 + side, foot)] if side and min(s - w.a, w.b - s) >= 0.1 else []
            cogs += [pt(s + inward, v0, foot), *([pt(s - inward, v0, foot)] if w.a + 0.05 < s - inward < w.b - 0.05 else [])]
            # or across to the other side, where the beam goes on well past the foot; or a shorter foot
            if in_a_beam(*pt(s, v0 - (side or 0.11) * 1.4, 0)[:2], w.floor):
                cogs.append(pt(s, v0 - (side or 0.11), foot))
            cogs.append(pt(s + inward * 0.6, v0, foot))
            for n, cog in enumerate(cogs, 1):
                if pl.add(
                    "starter",
                    f"wall {i}",
                    dia,
                    [cog, pt(s, v0, foot), pt(s, v0, reach)],
                    plus(shifts(axis, along), shifts(1 - axis, (0, 0.016, -0.016, 0.03, -0.03))),
                ):
                    break
                if n < len(cogs):
                    pl.failed.pop()
            over = [w.floor + sill for a, b, sill, head, _ in w.openings if a - 0.07 < s + 0.018 < b + 0.07]
            z = min([high(s) - 0.06, *(v - 0.06 for v in over)])
            off = 0.018 if s < (w.a + w.b) / 2 else -0.018  # beside its starter, on the side of the middle
            if z > w.floor + 0.3:
                pl.add(
                    "wall upright",
                    f"wall {i}",
                    dia,
                    [pt(s + off, 0.0, w.floor + 0.01), pt(s + off, 0.0, z)],
                    plus(shifts(axis, along), shifts(1 - axis, (0, 0.016, -0.016))),
                )
        ends = [(w.a + 0.05, w.b - 0.05)]
        for v in (-0.045, 0.045):
            for down in (0.055, 0.155):
                pl.add(
                    "bond beam",
                    f"wall {i}",
                    16,
                    [pt(s, v, min(z, lid, S.low_top(w, max(w.a, s - 0.06), min(w.b, s + 0.06))) - down) for s, z in S.profile(w, *ends[0])],
                    plus(shifts(2, (0, -0.018, 0.018, -0.036)), shifts(1 - axis, (0, 0.012, -0.012))),
                )
        cuts = sorted((a - 0.06, b + 0.06) for a, b, sill, head, _ in w.openings if w.floor + sill < w.floor + 1.2 < w.floor + head)
        marks = [w.a + 0.05, *(v for o in cuts for v in o), w.b - 0.05]
        for a, b in zip(marks[::2], marks[1::2]):
            if b - a > 0.3 and w.floor + 1.2 < min(S.low_top(w, a, b), lid) - 0.2:
                pl.add("wall level bar", f"wall {i}", 12, [pt(a, 0.032, w.floor + 1.2), pt(b, 0.032, w.floor + 1.2)], shifts(2, ALONG))
    for name, i, way, at, a, b, z0, z1, thick, kind in S.lintels():
        if kind != "block" or P.WALLS[i - 1].floor >= 1:
            continue
        pt = lambda s, v, z: (s, at + v, z) if way == "x" else (at + v, s, z)
        for v in (-0.045, 0.045):
            for z in (z0 + 0.06, max(z1 - 0.06, z0 + 0.09)):
                pl.add(
                    "lintel",
                    name.lower(),
                    16,
                    [pt(a + 0.04, v, z), pt(b - 0.04, v, z)],
                    plus(shifts(2, (0, 0.018, -0.018, 0.036, -0.036, 0.054)), shifts(1 if way == "x" else 0, (0, 0.012, -0.012, 0.022, -0.022))),
                )
    for name, way, at, a, b, t, high, ground in S.BOUNDARY_WALLS:
        c = at if way == "x" else max(0.075, at) if at < 1 else min(P.WIDE - 0.075, at)
        pt = lambda s, v, z: (s, c + v, z) if way == "x" else (c + v, s, z)
        niches = S.NICHES if way == "x" else ()
        gates = [P.CAR_GATE, P.about(P.ARRIVE, P.GATE_WIDE)] if way == "x" else []
        ends_ = [0.75, *range(4, 48, 4), P.DEEP]
        # the garden walls go down the land in steps of 4 m: (from, to, the top of the wall there)
        steps = [(a, b, high - 0.04)] if way == "x" else [(p, q, P.land(q) + high) for p, q in zip(ends_, ends_[1:])]
        top_at = lambda s: next((t for p, q, t in steps if p <= s <= q), steps[-1][2])
        places = [a + 0.2 + 0.4 * k for k in range(int((b - a - 0.3) / 0.4) + 1)]
        places = [v for v in places if not any(x - 0.04 < v < x + wide + 0.04 for x, wide, *_ in niches)]
        places += [v for x, wide, *_ in niches for v in (x - 0.06, x + wide + 0.06)]  # trimmer bars beside each box
        for s in sorted(places):
            if way == "y" and abs(s - (P.EDGE + 0.25)) < 0.05:
                s -= 0.08  # off the face where the wall is notched over the end wall
            if way != "x" or not (P.CAR_GATE[0] - 0.15 < s < P.CAR_GATE[1] + 0.15 or P.ARRIVE - P.GATE_WIDE / 2 - 0.25 < s < P.ARRIVE + P.GATE_WIDE / 2 + 0.25):
                g = ground(s)
                pl.add(
                    "boundary wall upright",
                    name,
                    16,
                    [pt(s, -0.09 if way == "y" and at > P.WIDE / 2 else 0.09, g - 0.54), pt(s, 0.0, g - 0.54), pt(s, 0.0, top_at(s) - 0.11)],
                    plus(shifts(0 if way == "x" else 1, ALONG), shifts(2, (0, -0.014, 0.018, 0.034))),
                )
        for p0, q0, top in steps:
            p0, q0 = max(p0, a), min(q0, b)
            for z in (top - 0.14, (ground((p0 + q0) / 2) + top) / 2):
                stops = [(x - 0.05, x + wide + 0.05) for x, wide, z_, h in niches if z_ - 0.05 < z < z_ + h + 0.05]
                stops = sorted(stops + [(x0 - 0.03, x1 + 0.03) for x0, x1 in gates])
                ends = [p0 + 0.06, *(v for o in stops if p0 < o[0] and o[1] < q0 for v in o), q0 - 0.06]
                for u, v in zip(ends[::2], ends[1::2]):
                    n = max(1, math.ceil((v - u) / 5))
                    for k in range(n):
                        u_, v_ = u + (v - u) * k / n, u + (v - u) * (k + 1) / n - 0.02
                        if v_ - u_ > 0.2:
                            pl.add(
                                "boundary wall level bar",
                                name,
                                12,
                                [pt(u_, 0.024, z), pt(v_, 0.024, z)],
                                plus(shifts(2, (0, -0.02, 0.02, -0.04)), shifts(1 if way == "x" else 0, (0, -0.012, 0.012))),
                            )


def lines_across(shape, axis, at):
    """The stretches of a line that lie inside a shape in plan: along x at y = at (axis 0), or along y at x = at"""
    x0, y0, x1, y1 = shape.bounds
    cut = shape.intersection(LineString([(x0 - 1, at), (x1 + 1, at)] if axis == 0 else [(at, y0 - 1), (at, y1 + 1)]))
    return [(g.bounds[axis], g.bounds[axis + 2]) for g in getattr(cut, "geoms", [cut]) if g.geom_type == "LineString" and g.length > 0.3]


def slab_bars(pl):
    for name, shape, z in S.slabs():
        x0, y0, x1, y1 = shape.bounds
        inner = shape.buffer(-0.044, join_style=2)
        for dz, level in ((-0.149, "bottom"), (-0.046, "top")):
            for axis, extra in ((0, 0.0), (1, 0.012 if level == "bottom" else -0.012)):
                lo, hi = (y0, y1) if axis == 0 else (x0, x1)
                g = math.ceil((lo + 0.04 - 0.05) / 0.2) * 0.2 + 0.05
                while g <= hi - 0.04:
                    for a, b in lines_across(inner, axis, g):
                        pt = (lambda s: (s, g, z(s, g) + dz + extra)) if axis == 0 else (lambda s: (g, s, z(g, s) + dz + extra))
                        side = (0, 0.016, -0.016, 0.03, -0.03, 0.044, -0.044, 0.06, -0.06, 0.075, -0.075)
                        # the bar beside an edge gives way inwards only: outwards there is no concrete
                        lo_edge, hi_edge = g - lo < 0.12, hi - g < 0.12
                        side = [v for v in side if not (lo_edge and v < 0 or hi_edge and v > 0.008)]
                        pl.add(
                            f"slab {level}",
                            f"slab, {name}",
                            12,
                            [pt(a), pt(b)],
                            plus(
                                shifts(1 - axis, side),
                                shifts(2, (0, 0.006, -0.006, 0.014, -0.014, -0.022 if level == "top" else 0.022)),
                            ),
                        )
                    g += 0.2


def plate_bars(pl, kind, member, d, x0, x1, y0, y1, z, steel="D500N", s=0.2):
    """Two directions in one plane, one on the other"""
    for axis in (0, 1):
        lo, hi = (y0, y1) if axis == 0 else (x0, x1)
        g = lo + 0.05
        while g <= hi - 0.04:
            pts = [(x0 + 0.05, g, z), (x1 - 0.05, g, z)] if axis == 0 else [(g, y0 + 0.05, z + d / 1000), (g, y1 - 0.05, z + d / 1000)]
            pl.add(kind, member, d, pts, plus(shifts(1 - axis, (0, 0.016, -0.016, 0.03)), shifts(2, (0, 0.012, -0.012))), steel=steel)
            g += s


def tank_bars(pl, member, x0, x1, y0, y1, z0, z1, off, d=12, steel="D500N"):
    """Uprights and level bars in the four walls of a box, `off` from the outer face"""
    for axis, at, sense in ((0, y0, 1), (0, y1, -1), (1, x0, 1), (1, x1, -1)):
        a, b = (x0, x1) if axis == 0 else (y0, y1)
        pt = lambda s, z, v: (s, at + sense * v, z) if axis == 0 else (at + sense * v, s, z)
        s = a + 0.17
        while s < b - 0.15:
            pl.add("water wall upright", member, d, [pt(s, z0 + 0.06, off), pt(s, z1 - 0.06, off)], shifts(axis, ALONG), steel=steel)
            s += 0.2
        z = z0 + 0.12
        while z < z1 - 0.06:
            pl.add("water wall level bar", member, d, [pt(a + off + 0.02, z, off + 0.012), pt(b - off - 0.02, z, off + 0.012)], shifts(2, ALONG), steel=steel)
            z += 0.2


def water_bars(pl):
    a, b, c, d = P.SWIM
    z = P.GARDEN
    under = z - P.SWIM_DEEP - 0.3
    for off in (0.071, 0.129 - 0.012):
        tank_bars(pl, "swimming pool", a - 0.215, b + 0.215, c - 0.215, d + 0.215, under + 0.1, z, off, steel="316")
    for zz in (under + 0.07, z - P.SWIM_DEEP - 0.09):
        plate_bars(pl, "pool floor", "swimming pool", 12, a - 0.19, b + 0.19, c - 0.19, d + 0.19, zz, steel="316")
    tank_bars(pl, "rain tank", 2.30, 6.90, 1.90, 4.20, -2.20, -0.80, 0.069)
    plate_bars(pl, "tank floor and lid", "rain tank", 12, 2.09, 7.11, 1.69, 4.41, -2.21)
    # the lid has a hatch: its bars stop before it, and the two next to each side of it trim the opening
    hx0, hx1, hy0, hy1 = P.TANK_HATCH
    lid = box(2.09, 1.69, 7.11, 4.41).difference(box(hx0, hy0, hx1, hy1).buffer(0.04, join_style=2)).buffer(-0.05, join_style=2)
    for axis, lo, hi, trim in ((0, 1.69, 4.41, (hy0 - 0.07, hy1 + 0.07)), (1, 2.09, 7.11, (hx0 - 0.07, hx1 + 0.07))):
        z = -0.81 + (0.012 if axis else 0.0)
        places = [lo + 0.05 + 0.2 * k for k in range(int((hi - lo - 0.09) / 0.2) + 1)]
        for g in sorted([v for v in places if all(abs(v - t) > 0.05 for t in trim)] + list(trim)):
            for u, v in lines_across(lid, axis, g):
                pts = [(u, g, z), (v, g, z)] if axis == 0 else [(g, u, z), (g, v, z)]
                pl.add("tank floor and lid", "rain tank", 12, pts, plus(shifts(1 - axis, (0, 0.016, -0.016, 0.03)), shifts(2, (0, 0.012, -0.012))))
    x0, x1, y0, y1 = P.CHAMBER
    # the pond room is cut off at one corner by the pond: its bars follow the middle of its walls
    room = box(x0, y0, x1, y1 - 0.036).difference(P.stream(*P.POOLS[-1][:2]).buffer(0.2))  # the front wall is 90 behind a stone facing
    low, high = P.POOLS[-1][2] - 0.55, P.D - 0.08
    mid, inner = (room.buffer(-d, join_style=2).exterior for d in (0.069, 0.082))  # uprights, and the level bars tied inside them
    for k in range(int(mid.length / 0.2)):
        q = mid.interpolate(0.1 + 0.2 * k)
        pl.add("water wall upright", "pond room", 12, [(q.x, q.y, low + 0.04), (q.x, q.y, high - 0.06)], [(0, 0, 0)])
    z_ = low + 0.12
    while z_ < high - 0.06:
        for p, q in zip(inner.coords, inner.coords[1:]):
            p, q = np.array(p), np.array(q)
            long_ = np.linalg.norm(q - p)
            if long_ > 0.3:
                u = (q - p) / long_
                pl.add("water wall level bar", "pond room", 12, [(*(p + u * 0.05), z_), (*(q - u * 0.05), z_)], shifts(2, ALONG))
        z_ += 0.2
    w = S.bed_wall()
    for way, at, a, b, holes in w["legs"]:
        pt = lambda s, off, z: (s, at + off, z) if way == "x" else (at + off, s, z)
        s_ = a + 0.05
        while s_ < b - 0.04:
            if all(abs(s_ - h) > 0.17 for h in holes):  # none through a weep hole
                pl.add("water wall upright", "bed wall", 10, [pt(s_, -0.006, w["foot"] + 0.04), pt(s_, -0.006, w["top"] - 0.04)], [(0, 0, 0)], steel="316")
            s_ += 0.25
        z_ = w["foot"] + 0.06
        while z_ < w["top"] - 0.04:
            if not w["hole"] - 0.04 < z_ < w["hole"] + 0.09:
                pl.add("water wall level bar", "bed wall", 10, [pt(a + 0.04, 0.006, z_), pt(b - 0.04, 0.006, z_)], shifts(2, ALONG), steel="316")
            z_ += 0.25
    for k, shape, under in S.stream_shell():
        for n, q in enumerate(getattr(shape, "geoms", [shape]), 1):
            q = q.buffer(-0.05)
            bx0, by0, bx1, by1 = q.bounds
            for axis in (0, 1):
                lo, hi = (by0, by1) if axis == 0 else (bx0, bx1)
                g = lo + 0.06
                while g < hi - 0.04:
                    cut = q.intersection(LineString([(bx0 - 1, g), (bx1 + 1, g)] if axis == 0 else [(g, by0 - 1), (g, by1 + 1)]))
                    for part in getattr(cut, "geoms", [cut]):
                        if part.geom_type == "LineString" and part.length > 0.3:
                            pz = under - 0.075 + (0 if axis == 0 else 0.012)
                            pl.add(
                                "stream shell",
                                f"shell of pool {k + 1}",
                                12,
                                [(u, v, pz) for u, v in part.coords],
                                shifts(2, (0, 0.012, -0.012, 0.024)),
                                steel="316",
                            )
                    g += 0.2


def build():
    pl = Placer()
    cages = pile_bars(pl)
    beam_bars(pl)
    pile_ties(pl, cages)
    garden_bars(pl)
    gate_pier_bars(pl)
    wall_bars(pl)
    slab_bars(pl)
    water_bars(pl)
    return pl


def marks(bars):
    """The bar list: one mark for each kind, size and length (to the nearest 50 mm)"""
    got = collections.Counter((b["kind"], b["d"], b["steel"], math.ceil(b["cut"] * 20 - 1e-6) / 20) for b in bars)
    order = list(dict.fromkeys(b["kind"] for b in bars))
    rows, n = [], 0
    for (kind, d, steel, length), count in sorted(got.items(), key=lambda kv: (order.index(kv[0][0]), kv[0][1], -kv[0][3])):
        n += 1
        rows.append(dict(mark=f"B{n:03d}", kind=kind, d=d, steel=steel, length=length, count=count, kg=count * length * d * d / 162.0))
    return rows


TAGS = {
    "pile": "S1 Bars of piles",
    "pile tie": "S1 Bars of piles",
    "beam top": "S2 Bars of ground beams",
    "beam bottom": "S2 Bars of ground beams",
    "beam stirrup": "S2 Bars of ground beams",
    "footing beam": "S3 Bars of boundary walls",
    "footing stirrup": "S3 Bars of boundary walls",
    "boundary wall upright": "S3 Bars of boundary walls",
    "boundary wall level bar": "S3 Bars of boundary walls",
    "starter": "S4 Bars of block walls",
    "wall upright": "S4 Bars of block walls",
    "bond beam": "S4 Bars of block walls",
    "wall level bar": "S4 Bars of block walls",
    "lintel": "S4 Bars of block walls",
    "slab top": "S5 Bars of slabs",
    "slab bottom": "S5 Bars of slabs",
    "water wall upright": "S6 Bars of pool, tank, pond",
    "water wall level bar": "S6 Bars of pool, tank, pond",
    "pool floor": "S6 Bars of pool, tank, pond",
    "garden footing": "S7 Bars of the garden side",
    "garden stirrup": "S7 Bars of the garden side",
    "seat wall upright": "S7 Bars of the garden side",
    "seat wall level bar": "S7 Bars of the garden side",
    "cap bar": "S7 Bars of the garden side",
    "cap link": "S7 Bars of the garden side",
    "end wall upright": "S7 Bars of the garden side",
    "end wall level bar": "S7 Bars of the garden side",
    "gate pier upright": "S4 Bars of block walls",
    "gate pier level bar": "S4 Bars of block walls",
    "tank floor and lid": "S6 Bars of pool, tank, pond",
    "stream shell": "S6 Bars of pool, tank, pond",
}
COLOURS = {"Bar": (182, 66, 44, 1), "Stirrup": (46, 128, 74, 1), "Stainless bar": (60, 110, 180, 1), "Concrete": (190, 188, 182, 0.2)}


def rod(p, q, d, n):
    p, q = np.array(p), np.array(q)
    a = (q - p) / np.linalg.norm(q - p)
    u = np.cross(a, [0, 0, 1] if abs(a[2]) < 0.9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(a, u)
    return [(p + d / 2 * (u * math.cos((k + 0.5) * 2 * math.pi / n) + w * math.sin((k + 0.5) * 2 * math.pi / n))).round(5).tolist() for k in range(n)], (
        q - p
    ).round(5).tolist()


def solids_of(bars):
    out = []
    for k, b in enumerate(bars, 1):
        mat = "Stainless bar" if b["steel"] == "316" else "Stirrup" if b["closed"] else "Bar"
        pts = b["pts"] + (b["pts"][:1] if b["closed"] else [])
        for j, (p, q) in enumerate(zip(pts, pts[1:]), 1):
            if math.dist(p, q) < 1e-4:
                continue
            outline, vec = rod(p, q, b["d"] / 1000, 4 if b["d"] <= 12 else 6)
            out.append(dict(group="Bars", name=f"{b['kind']} N{b['d']} {k}.{j}", tag=TAGS[b["kind"]], material=mat, outline=outline, holes=[], vec=vec))
    return out


def main(folder):
    folder = pathlib.Path(folder)
    pl = build()
    concrete = []
    keep = len(solids.parts)
    from structure import members

    members.below()
    members.frame()
    concrete = [dict(p, tag="S0 Concrete (seen through)", material="Concrete") for p in solids.parts[keep:] if p["material"] == "Concrete"]
    del solids.parts[keep:]
    parts = concrete + solids_of(pl.bars)
    tags = ["S0 Concrete (seen through)", *dict.fromkeys(TAGS.values())]
    view = dict(eye=(-14, -16, 26), target=(10, 24, -2), ortho=0)
    model = dict(
        note="Reinforcement of the stream house. NOT CHECKED BY AN ENGINEER. NOT FOR CONSTRUCTION.",
        parts=parts,
        components=[],
        instances=[],
        tags=tags,
        materials=COLOURS,
        scenes=[dict(name="Concrete and bars", tags=tags, **view), dict(name="Bars alone", tags=tags[1:], **view)],
    )
    (folder / "reports").mkdir(parents=True, exist_ok=True)
    solids.write(folder / "structure-bars.json", model)
    rows = marks(pl.bars)
    total = sum(r["kg"] for r in rows)
    t = ["BAR LIST OF THE STREAM HOUSE. NOT CHECKED BY AN ENGINEER. Cut lengths include hooks, legs and laps of 650 in bars over 12 m.", ""]
    t.append(f"{'mark':6} {'where':26} {'size':5} {'steel':6} {'cut m':>7} {'count':>6} {'kg':>8}")
    t += [f"{r['mark']:6} {r['kind']:26} N{r['d']:<4} {r['steel']:6} {r['length']:7.2f} {r['count']:6d} {r['kg']:8.0f}" for r in rows]
    by = collections.Counter()
    for r in rows:
        by[r["d"], r["steel"]] += r["kg"]
    t.append("")
    t += [f"N{d} {s}: {kg:,.0f} kg" for (d, s), kg in sorted(by.items())]
    t.append(f"\n=> {len(pl.bars)} bars in {len(rows)} marks, {total / 1000:.1f} t; {len(pl.failed)} without a place")
    t += [f"   no place: {f}" for f in pl.failed[:40]]
    (folder / "reports" / "bar-list.txt").write_text("\n".join(t) + "\n")
    print(t[-1 - min(len(pl.failed), 40)])
    for f in pl.failed[:12]:
        print("  no place:", f)
    return pl


if __name__ == "__main__":
    raise SystemExit(bool(main(sys.argv[1] if len(sys.argv) > 1 else ".").failed))
