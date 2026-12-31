"""The structural layout of the stream house, derived from plan.py. One source: the model, the calculation, the bars and the sheets all read it.

The system, from the sheet down to the ground:
  roof sheet - battens - rafters or trusses - straps - wall plates, bond beams or post caps - block walls with steel in their cores,
  rods in stud walls, steel posts - ground beams - concrete piles. A suspended concrete slab spans between the beams, so that no fill
  under the home has to carry anything.
Sideways: core-filled block walls on the ground floor, plywood walls and two closed steel frames in the upper storey.

Metres, kN. x from the left neighbour, y from the street, z above the street. All sizes here are choices of this design and are checked
in calc.py; nothing is approved for building.
"""

import functools
import math

import house
import plan as P
from shapely.geometry import LineString, box

# ---- chosen sizes (metres)
BEAM_W, BEAM_D = 0.35, 0.50  # ground beams, depth including the slab
SLAB_T, BED = 0.20, 0.05  # suspended slab, and the tile bed on it up to the finished floor
PILE_D, PILE_L, PILE_S = 0.35, 6.0, 2.8  # concrete piles; the shortest length below the beam; largest spacing
# A pile is as long as it needs to be to carry its load in ground half as strong as assumed (calc.pile_lengths). To be set anew by a geotechnical report
PILE_LENGTHS = (6.0, 8.0, 10.0)
TANK_PILES = tuple((x, y) for x in (2.45, 6.75) for y in (2.05, 4.05))  # tension piles under the rain tank: it must stay down in a flood
TANK_PILE_L, TANK_UNDER = 4.0, -2.30  # their length, and the underside of the tank floor
POST_SHS = 0.089  # steel posts inside stud walls and timber posts
FRAME_COL = (0.10, 0.20)  # RHS 200 x 100 x 9 columns of the two steel frames of the upper storey: 100 across the wall, 200 along it
RAFTER_S = 0.60
RAFTER = {"exposed": (0.045, 0.19), "exposed deep": (0.045, 0.24), "truss": (0.045, 0.09)}
BATTEN_S, BATTEN = 0.90, (0.07, 0.035)
STEEL_STUD_WALL = 6.62  # the line with the glass doors along the court
CHANNEL_X, CHANNEL = STEEL_STUD_WALL, (14.95, 27.9, P.M + 2.405, P.M + 2.555)  # the steel channel over those doors: y from, to, z from, to
ROD_D = 0.012
STRONG_ENDS = (1, 24, 41, 43)  # block walls with 2 N20 at each end of each stretch instead of 2 N16
STEEL_PANELS = (6, 13, 16, 26, 27, 28)  # stud walls that brace with steel panels inside, in every solid stretch, because ply is not enough there
HEAVY_PANELS = (13,)  # the one short stretch that holds its side of the front terrace: steel end posts, 75 x 5 straps in a cross on both faces
PANEL_ROD_D = 0.020  # cast into the ground beam at both ends of every panel
PIPE_ZONES = [  # (x0, x1, y0, y1): where pipes of the water trade run under the floors. No pile in them
    (0.0, 13.9, 20.55, 21.45),
    (0.0, 12.6, 30.80, 31.50),
    (0.0, 6.6, 11.50, 12.20),
    (0.0, 9.0, 16.95, 17.55),
    (0.0, 9.0, 25.00, 25.60),
]
NO_PILE = [(13.4 - 0.05, 16.4, 39.5 - 0.05, 41.95), (0.0, 1.85, 0.0, 50.0), (16.5, 20.0, 0.0, 50.0), (2.0, 7.3, 1.5, 4.6)]  # pond room, side way, stream, tank

top_of = house.top_of
is_block = lambda w: w.mat == "Stone"
kind_of = lambda w: "block" if w.mat == "Stone" else "light" if w.mat == "Boards" else "stud"


def wall_z1(w):
    """As house.walls() sets the top of a wall"""
    if w.top is not None:  # a wall that says where it ends
        return w.top
    z1 = top_of(w.floor)
    if w.floor == P.D and (w.way == "y" and w.at in (P.W2, P.E0) or w.way == "x" and w.at in (P.KITCHEN, P.BACK) and w.a == P.W2):
        z1 = P.U - 0.28
    if P.POWDER in (w.at, w.b):
        z1 = P.D + 2.55
    return z1


def centre_line(w):
    return w.lo + w.t / 2


def top_at(w, s):
    """The top of a wall at s along it: nothing of a wall is higher than the seat of the roof that lies on it (plan.seat)"""
    seat = P.seat(w, s)
    return min(wall_z1(w), seat) if seat is not None else wall_z1(w)


def profile(w, a, b):
    """The top of a wall from a to b as [(s, z)], the fewest points that follow it within 1 mm"""
    n = max(1, round((b - a) / 0.05))
    pts = [(a + (b - a) * k / n, top_at(w, a + (b - a) * k / n)) for k in range(n + 1)]
    return list(LineString(pts).simplify(0.001).coords)


def low_top(w, a, b):
    """The lowest top of a wall between a and b"""
    return min(z for _, z in profile(w, a, b))


def stretches(w):
    """The solid stretches of a wall between its openings, as (from, to)"""
    marks = [w.a, *(v for a, b, *_ in sorted(w.openings) for v in (a, b)), w.b]
    return [(a, b) for a, b in zip(marks[::2], marks[1::2]) if b - a >= 0.55]


def panels():
    """The steel bracing panels: (wall number, count in that wall, from, to). Every solid stretch that the calculation counts on has them"""
    out = []
    for i in STEEL_PANELS:
        k = 0
        for a, b in stretches(P.WALLS[i - 1]):
            if b - a < 0.9:
                continue
            n = math.ceil((b - a) / 2.4)
            for j in range(n):
                k += 1
                out.append((i, k, a + (b - a) * j / n, a + (b - a) * (j + 1) / n))
    return out


def end_cores(a, b):
    """The two filled cores at each end of a solid stretch of block, where its end bars stand"""
    return (a + 0.09, a + 0.29, b - 0.29, b - 0.09)


# ---- floors: name, x0, x1, y0, y1, top of the finished floor at the near and at the far end
FLOORS = [
    ("front", P.W0, P.E1, P.FRONT, P.F1, P.A, P.A),
    ("porch", P.E1, P.E2, P.FRONT, P.RAMPS[0], P.A, P.A),
    ("suites", P.W0, P.W2, P.F1, P.WEST2, P.M, P.M),
    ("stream wing", P.E0, P.E1, P.F1, P.EAST2, P.M, P.M),
    ("first ramp", P.E1, P.E2, P.RAMPS[0], P.RAMPS[1], P.A, P.M),
    ("resting place", P.E1, P.E2, P.RAMPS[1], P.RAMPS[2], P.M, P.M),
    ("second ramp", P.E1, P.E2, P.RAMPS[2], P.RAMPS[3], P.M, P.D),
    ("parents", P.W0, P.W2, P.WEST2, P.BACK, P.D, P.D),
    ("kitchen and living", P.W2, P.E0, P.KITCHEN, P.BACK, P.D, P.D),
    ("dining place", P.E0, P.E1, P.DINING, P.BACK, P.D, P.D),
    ("dining place at the water", P.E1, P.E2, P.RAMPS[3], P.BACK, P.D, P.D),
    ("small room at the dining place", P.E0, P.E1, P.EAST2, P.DINING, P.D, P.D),
    ("terrace", P.W0 - P.STONE / 2, P.CHAMBER[0], P.BACK, P.STEPS[2], P.D - P.LIP, P.D - P.LIP),
]


def floor_z(f, x, y):
    """Top of the finished floor of the floor f at (x, y)"""
    _, x0, x1, y0, y1, za, zb = f
    return za + (zb - za) * min(1, max(0, (y - y0) / (y1 - y0)))


def beam_lines():
    """Ground beams, as (floor, way, at, a, b). way "x": the beam runs along x at y = at."""
    out = []
    for f in FLOORS:
        name, x0, x1, y0, y1, *_ = f
        half = BEAM_W / 2
        ys = [y0 + half, y1 - half]
        xs = [x0 + half, x1 - half]
        if x0 <= P.W0 and x0 > 0:
            xs[0] = max(x0 + half, P.W0)
        lines = {("x", round(v, 3)): [(x0, x1)] for v in ys} | {("y", round(v, 3)): [(y0, y1)] for v in xs}
        for w in P.WALLS:
            if w.floor >= 1:
                continue
            c = centre_line(w)
            lo, hi = (x0, x1) if w.way == "x" else (y0, y1)
            across = (y0, y1) if w.way == "x" else (x0, x1)
            if not (across[0] - 0.06 <= c <= across[1] + 0.06 and w.b > lo + 0.2 and w.a < hi - 0.2):
                continue
            c = round(min(max(c, across[0] + 0.1), across[1] - 0.1), 3)
            near = [k for k in lines if k[0] == w.way and abs(k[1] - c) < 0.36]
            a, b = max(w.a, lo), min(w.b, hi)
            if near:  # one beam carries both; it moves under the wall
                old = lines.pop(near[0])
                lines.setdefault((w.way, c), []).extend([*old, (a, b)])
            else:
                lines.setdefault((w.way, c), []).append((a, b))
        # further beams, so that the slab never spans more than 3.4 m
        for way, span, other in (("y", (x0, x1), (y0, y1)), ("x", (y0, y1), (x0, x1))):
            if way == "x" and x1 - x0 <= 3.4:
                continue
            if way == "y" and (x1 - x0 <= 3.4 or y1 - y0 <= 3.4):
                continue
            have = sorted({k[1] for k, v in lines.items() if k[0] == way and sum(b - a for a, b in v) > 0.6 * (other[1] - other[0])})
            have = sorted({span[0], *have, span[1]})
            for a, b in zip(have, have[1:]):
                n = math.ceil((b - a) / 3.4 - 1e-9)
                for i in range(1, n):
                    at = a + (b - a) * i / n
                    if way == "x":  # a beam does not run where the pipes go
                        for _, x1_, y0_, y1_ in PIPE_ZONES:
                            if y0_ - 0.25 < at < y1_ + 0.25 and x0 < x1_:
                                at = y0_ - 0.25 if at - y0_ < y1_ - at else y1_ + 0.25
                    lines.setdefault((way, round(at, 3)), []).append(other)
        for (way, at), spans in lines.items():
            spans = sorted(spans)
            got = [list(spans[0])]
            for a, b in spans[1:]:
                if a <= got[-1][1] + 0.4:
                    got[-1][1] = max(got[-1][1], b)
                else:
                    got.append([a, b])
            if name not in ("porch", "first ramp", "resting place", "second ramp", "dining place at the water") or way != "y" or at > x0 + 0.4:
                out += [(f, way, at, round(a, 3), round(b, 3)) for a, b in got]  # beside the home the neighbour's beam carries the edge
    # two floors at one level that meet share one beam
    merged = []
    for f, way, at, a, b in out:
        for m in merged:
            g, way2, at2, a2, b2 = m
            same = f[5] == f[6] == g[5] == g[6]
            if way == way2 and same and abs(at - at2) < 0.45 and min(b, b2) - max(a, a2) > 0.3:
                m[3], m[4] = min(a, a2), max(b, b2)
                break
        else:
            merged.append([f, way, at, a, b])
    # and lines that nearly agree are one line, so that bars run straight through piles and joints
    for way in ("x", "y"):
        line = None
        for m in sorted((m for m in merged if m[1] == way), key=lambda m: m[2]):
            if line is not None and m[2] - line < 0.13:
                m[2] = line
            line = m[2]
    return [tuple(m) for m in merged]


def point(way, at, s):
    return (s, at) if way == "x" else (at, s)


TWIN_PILES = (("x", 39.575, 12.3), ("y", 16.225, 16.9), ("x", 28.7, 14.15))  # (way of the beam, its line, where along it)


@functools.lru_cache(None)
def foundation():
    """(beams, piles). A beam: dict(floor, way, at, a, b, piles=[along]). A pile: dict(x, y, top) with the underside of its beam."""
    beams = [dict(floor=f, way=w, at=at, a=a, b=b) for f, w, at, a, b in beam_lines()]
    piles = []

    def allowed(x, y):
        if any(x0 - 0.1 < x < x1 + 0.1 and y0 - 0.1 < y < y1 + 0.1 for x0, x1, y0, y1 in PIPE_ZONES):
            return False
        return not any(x0 < x + 0.17 and x - 0.17 < x1 and y0 < y + 0.17 and y - 0.17 < y1 for x0, x1, y0, y1 in NO_PILE)

    def near(x, y, d):
        return any(math.hypot(x - p["x"], y - p["y"]) < d for p in piles)

    def add(B, s, gap):
        for k in range(61):  # nearby along the beam, when the wanted place is taken by a pipe
            for t in (s + k * 0.02, s - k * 0.02):
                if not B["a"] <= t <= B["b"]:
                    continue
                x, y = point(B["way"], B["at"], t)
                if allowed(x, y):
                    if not near(x, y, gap):
                        piles.append(dict(x=round(x, 3), y=round(y, 3), top=floor_z(B["floor"], x, y) - BED - BEAM_D))
                    return
                if k == 0:
                    break

    # corners and crossings first, then ends, then whatever is still too far apart
    for B in beams:
        for C in beams:
            if B["way"] == "x" and C["way"] == "y" and C["a"] - 0.2 <= B["at"] <= C["b"] + 0.2 and B["a"] - 0.2 <= C["at"] <= B["b"] + 0.2:
                s = min(max(C["at"], B["a"]), B["b"])  # where the two lines really cross, so that the bars of the pile fit between those of both
                add(B, s, 0.85)
    for B in beams:
        add(B, B["a"] + 0.175, 0.85)
        add(B, B["b"] - 0.175, 0.85)

    def on(B):
        out = []
        for i, p in enumerate(piles):
            s, c = (p["x"], p["y"]) if B["way"] == "x" else (p["y"], p["x"])
            if abs(c - B["at"]) < 0.40 and B["a"] - 0.35 <= s <= B["b"] + 0.35 and abs(p["top"] - (floor_z(B["floor"], p["x"], p["y"]) - BED - BEAM_D)) < 0.8:
                out.append((s, i))
        return sorted(out)

    for _ in range(3):
        for B in beams:
            at = [s for s, _ in on(B)]
            marks = [B["a"], *at, B["b"]]
            for k, (a, b) in enumerate(zip(marks, marks[1:])):
                end = k in (0, len(marks) - 2)
                gap = b - a
                if gap > (1.0 if end else PILE_S):
                    n = math.ceil(gap / PILE_S)
                    for i in range(1, n):
                        add(B, a + gap * i / n, 0.6)
                    if end and n == 1:
                        add(B, a + 0.175 if k == 0 else b - 0.175, 0.45)
    # a second pile beside each of the few whose failure alone would overload its beam (the second solver with that pile taken away)
    for way, at, s in TWIN_PILES:
        add(next(B for B in beams if B["way"] == way and abs(B["at"] - at) < 0.01 and B["a"] <= s <= B["b"]), s, 0.45)
    # a pile that stands a little beside a line of beams moves onto it: its bars then pass between those of the beam
    for p in piles:
        for key, way in (("x", "y"), ("y", "x")):
            lines = [B for B in beams if B["way"] == way and abs(B["at"] - p[key]) < 0.13 and B["a"] - 0.3 <= p["y" if key == "x" else "x"] <= B["b"] + 0.3]
            if lines:
                best = max(lines, key=lambda B: B["b"] - B["a"])
                p[key] = round(best["at"], 3)
    for B in beams:
        B["piles"] = on(B)
    return beams, piles


def slabs():
    """(name, shape in plan, z of the top of the concrete as a function of (x, y))"""
    out = []
    beams = foundation()[0]
    for f in FLOORS:
        name, x0, x1, y0, y1, *_ = f
        shape = box(x0, y0, x1, y1)
        for B in beams:  # an edge beam that reaches past the floor gets its top covered, so that the stirrups stay in concrete
            if B["floor"] != f:
                continue
            h = BEAM_W / 2
            strip = box(B["a"], B["at"] - h, B["b"], B["at"] + h) if B["way"] == "x" else box(B["at"] - h, B["a"], B["at"] + h, B["b"])
            if strip.intersection(shape).area > 0.02:
                shape = shape.union(strip)
        out.append((name, shape, lambda x, y, f=f: floor_z(f, x, y) - BED))
    return out


# ---- what carries the roofs
def supports():
    """Lines that can carry a rafter: dict(way, at, a, b, z1, floor, what, t)"""
    out = []
    for i, w in enumerate(P.WALLS, 1):
        out.append(dict(way=w.way, at=centre_line(w), a=w.a, b=w.b, z1=wall_z1(w), floor=w.floor, what=f"wall {i}", kind=kind_of(w), wall=i))
    e = P.E2 - 0.1
    for what, way, at, a, b, eave, fl in (
        ("Beam in front", "x", 8.5, P.W2, e, P.A, P.A),
        ("Beam at the porch", "y", e, 8.5, 14.5, P.A, P.A),
        ("Beam along the ramps", "y", e, 14.9, 28.6, P.M, P.M),
        ("Beam of the dining place, at the water", "y", e, 30.2, 39.4, P.D, P.D),
        ("Beam of the dining place, to the pool", "x", 39.3, P.E0, e, P.D, P.D),
        ("Beam of the dining place, behind", "x", 30.3, P.E0, e, P.D, P.D),
    ):
        mid = (at, (a + b) / 2) if way == "y" else ((a + b) / 2, at)
        out.append(dict(way=way, at=at, a=a, b=b, z1=P.roof_under(*mid, fl) - P.RAFTER_SEAT, floor=fl, what=what, kind="beam", wall=None))
    x0, _, y0, _, z, _ = P.PORCH
    out.append(dict(way="x", at=y0 + 0.245, a=x0, b=P.PORCH[1], z1=z + 0.006, floor=P.A, what="Beam of the porch roof", kind="beam", wall=None))
    # the roofs that lean against the upper room rest on ledgers there
    for what, way, at, a, b, fl in (
        ("Ledger on the upper wall, stream side", "y", P.E0 + 0.09, P.KITCHEN, P.BACK, P.D),
        ("Ledger on the upper wall, left side", "y", P.W2 - 0.09, P.KITCHEN, P.BACK, P.D),
        ("Ledger on the upper wall, street side", "x", P.KITCHEN - 0.09, P.W2, P.E0, P.D),
    ):
        out.append(dict(way=way, at=at, a=a, b=b, z1=None, floor=fl, what=what, kind="ledger", wall=None))
    # where the walls stop for the way across the court, a beam carries the rafters over it
    out.append(dict(way="y", at=P.E0, a=19.9, b=21.8, z1=2.21, floor=P.M, what="Beam over the gap of the way", kind="beam", wall=None))
    # beside the balcony and the landing the upper roof goes on past the side walls: beams from the walls to the posts
    for what, at, a, b in (
        ("Side beam of the balcony, left", P.W2 + 0.1, 37.85, 39.4),
        ("Side beam of the balcony, stream side", P.E0 - 0.1, 37.85, 39.4),
        ("Outrigger at the landing", P.E0 - 0.1, 28.42, 29.66),
    ):
        out.append(dict(way="y", at=at, a=a, b=b, z1=4.57, floor=P.U, what=what, kind="beam", wall=None))
    # the eave beams of the upper roof over the balcony and the landing
    for what, at in (("Eave beam to the sea", 39.3), ("Eave beam at the landing", 28.46)):
        out.append(dict(way="x", at=at, a=P.W2, b=P.E0, z1=4.57, floor=P.U, what=what, kind="beam", wall=None))
    return out


JACK = 1.2  # a rafter no longer than this may hang from the hip and the fascia
ROOF_FLOOR = dict(front=P.A, suites=P.M, grandparents=P.M, second_kitchen=P.D, parents=P.D, water=P.D, upper=P.U)


def flat_ceiling(x, y, floor):
    """Is there a flat ceiling below this place, so that a truss may stand in the roof?"""
    for name in P.COOL:
        x0, x1, y0, y1, f = P.ROOMS[name]
        if f == floor and x0 <= x <= x1 and y0 <= y <= y1 and name not in ("Kitchen", "Living"):
            return True
    return False


@functools.lru_cache(None)
def roof_framing():
    """(faces, rafters, hips). A rafter: dict(roof, face, way, at, s0, s1, supports=[(s, support index or None)], exposed, plane)"""
    lines = supports()
    faces = [(n, k, region, abc) for n, k, region, abc in house.seen_roofs(P.ROOFS) if not region.is_empty and region.area > 0.3]
    rafters = []
    for fi, (n, k, region, (a, b, c)) in enumerate(faces):
        floor = ROOF_FLOOR[n]
        way = "x" if abs(a) > 1e-9 else "y"  # rafters run down the slope
        # beside the stair the timber stops at the back of the fascia, short of the sheet edge; a rafter that runs along that edge by half its width more
        stop = P.TIMBER_TO.get(n, 99) - 0.019 - (0.023 if way == "y" else 0)
        inner = region.buffer(-0.03, join_style=2).intersection(box(-99, -99, stop, 199))
        x0, y0, x1, y1 = region.bounds
        lo, hi = (y0, y1) if way == "x" else (x0, x1)
        g = math.ceil((lo - 0.3) / RAFTER_S) * RAFTER_S + 0.3
        while g < hi:
            seg = LineString([(x0 - 1, g), (x1 + 1, g)]) if way == "x" else LineString([(g, y0 - 1), (g, y1 + 1)])
            cut = inner.intersection(seg)
            for part in getattr(cut, "geoms", [cut]):
                if part.is_empty or part.length < 0.25:
                    continue
                pts = [q[0 if way == "x" else 1] for q in part.coords]
                s0, s1 = min(pts), max(pts)
                zof = lambda s: a * (s if way == "x" else g) + b * (g if way == "x" else s) + c
                eave_low = zof(s0) <= zof(s1)
                flat = [flat_ceiling(*((s0 + (s1 - s0) * t, g) if way == "x" else (g, s0 + (s1 - s0) * t)), floor) for t in (0.15, 0.4, 0.6, 0.85)]
                truss = sum(flat) >= 2
                found = []
                for i, L in enumerate(lines):
                    if L["way"] == way or not (L["a"] - 0.05 <= g <= L["b"] + 0.05) or not (s0 - 0.12 <= L["at"] <= s1 + 0.12):
                        continue
                    z = zof(L["at"])
                    if L["kind"] == "ledger":
                        if L["floor"] != floor:
                            continue
                    elif L["kind"] == "beam":
                        if L["floor"] != floor and not (n == "upper" and L["floor"] == P.U):
                            continue
                    elif L["floor"] != floor:
                        continue
                    elif not truss and not -0.35 <= z - L["z1"] <= 0.75:
                        continue
                    found.append((round(min(max(L["at"], s0), s1), 3), i))
                found.sort()
                keep = []
                for f_ in found:
                    if not keep or f_[0] - keep[-1][0] > 0.25:
                        keep.append(f_)
                if not keep and s1 - s0 > JACK:  # its foot is under another roof: it runs on to the next wall there
                    near = sorted(
                        (abs(L["at"] - (s0 if eave_low else s1)), L["at"], i)
                        for i, L in enumerate(lines)
                        if L["way"] != way
                        and L["wall"] is not None
                        and L["floor"] == floor
                        and L["a"] - 0.05 <= g <= L["b"] + 0.05
                        and s0 - 2.2 <= L["at"] <= s1 + 2.2
                    )
                    if near:
                        _, at_, i = near[0]
                        s0, s1 = min(s0, at_ - 0.05), max(s1, at_ + 0.05)
                        keep = [(round(at_, 3), i)]
                    else:  # no wall anywhere below: it lands on a valley board laid across the rafters of the roof beside it
                        foot = s0 + 0.05 if eave_low else s1 - 0.05
                        lines.append(
                            dict(
                                way="y" if way == "x" else "x",
                                at=round(foot, 3),
                                a=g - 0.3,
                                b=g + 0.3,
                                z1=None,
                                floor=floor,
                                what="Valley board",
                                kind="ledger",
                                wall=None,
                            )
                        )
                        keep = [(round(foot, 3), len(lines) - 1)]
                # the upper end rests on the ridge, a hip or a ledger
                top = s1 if eave_low else s0
                if not any(abs(s - top) < 0.45 for s, _ in keep):
                    keep = sorted([*keep, (round(top, 3), None)])
                if len(keep) == 1:  # a short jack rafter at a corner: it hangs between hip and the nearer end
                    other = s0 if eave_low else s1
                    keep = sorted([*keep, (round(other, 3), None)])
                marks = [s for s, _ in keep]
                span = max((q - p for p, q in zip(marks, marks[1:])), default=0)
                size = "truss" if truss else "exposed deep" if span > 4.0 else "exposed"
                rafters.append(
                    dict(
                        roof=n,
                        face=fi,
                        way=way,
                        at=round(g, 3),
                        s0=round(s0, 3),
                        s1=round(s1, 3),
                        supports=keep,
                        size=size,
                        plane=(a, b, c),
                        span=span,
                        eave="low" if eave_low else "high",
                    )
                )
            g += RAFTER_S
    hips = []
    for i, (n, k, region, abc) in enumerate(faces):
        for m, k2, other, abc2 in faces[i + 1 :]:
            if m != n:
                continue
            seam = region.boundary.intersection(other.buffer(0.015, join_style=2))
            for part in getattr(seam, "geoms", [seam]):
                if part.geom_type != "LineString" or part.length < 0.4:
                    continue
                p, q = part.coords[0], part.coords[-1]
                stop = P.TIMBER_TO.get(n, 99) - 0.019 - 0.023
                if max(p[0], q[0]) > stop:  # the hip ends behind the fascia too
                    if min(p[0], q[0]) >= stop:
                        continue
                    (p, q) = sorted((p, q))
                    q = (stop, p[1] + (q[1] - p[1]) * (stop - p[0]) / (q[0] - p[0]))
                if math.dist(p, q) < 0.4 or abs((abc[0] * p[0] + abc[1] * p[1] + abc[2]) - (abc2[0] * p[0] + abc2[1] * p[1] + abc2[2])) > 0.02:
                    continue
                hips.append(dict(roof=n, p=p, q=q, plane=abc))
    return faces, rafters, hips, lines


# ---- posts and frames
def steel_posts():
    """Steel posts, as (name, x, y, z0, z1)"""
    out = []
    x = STEEL_STUD_WALL
    for y in (17.28, 20.11, 21.65, 24.55):  # in the piers between the glass doors along the court
        out.append((f"Steel post in the wall along the court {y}", x, y, P.M - BED, P.EAVES[P.M] + 0.2))
    for x_ in (6.80, 10.77):  # both ends of the wide glass between reception and court
        out.append((f"Steel post beside the glass to the court {x_}", x_, P.F1, P.A - BED, P.EAVES[P.A] + 0.2))
    for y in (30.3, 33.6, 36.4, 39.3):  # cores of the posts of the dining place
        out.append((f"Steel core of the dining place post {y}", P.E2 - 0.1, y, P.D - BED, P.EAVES[P.D] + 0.09))
    return [(name, x, y, z0, min([z1, *(top_at(w, s) - 0.09 for w, s in walls_at(x, y))])) for name, x, y, z0, z1 in out]


def walls_at(x, y):
    """The walls that this place lies in, each with how far along it"""
    for w in P.WALLS:
        s, c = (x, y) if w.way == "x" else (y, x)
        if w.a <= s <= w.b and w.lo - 0.01 <= c <= w.lo + w.t + 0.01:
            yield w, s


FRAME_X = (6.73, 10.84)  # columns of the two steel frames of the upper storey
FRAMES_Y = (("street", P.KITCHEN), ("sea", 37.9))
FRAME_BEAM = (0.10, 0.20)  # RHS 200 x 100 x 9, upright
FRAME_TOP = 4.40


def eave_beams():
    """The beams under the eaves of the upper roof, (name, (x0, x1, y0, y1, z0, z1)). They lie flush in the depth of the rafters: rafters,
    hips and trusses end at their faces in hangers. The side beams run over the balcony posts and carry the beam to the sea in hangers; the
    outrigger carries the end of the beam at the landing and is bolted to the column of the steel frame"""
    at = {L["what"]: L for L in supports() if L["what"].startswith(("Side beam", "Outrigger"))}
    out = []
    for name, L in at.items():
        side = name.startswith("Side beam")
        b = L["b"] if side else 29.55  # the face of the column
        out.append((name, (L["at"] - 0.045, L["at"] + 0.045, L["a"], b, 4.45 if side else 4.31, 4.60 if side else 4.50)))
    left, right = (at[f"Side beam of the balcony, {w}"]["at"] for w in ("left", "stream side"))
    out.append(("Eave beam to the sea", (left + 0.045, right - 0.045, 39.255, 39.345, 4.45, 4.62)))
    out.append(("Eave beam at the landing", (P.W2 + 0.07, at["Outrigger at the landing"]["at"] - 0.045, 28.415, 28.505, 4.40, 4.49)))
    return out


def flush_boxes():
    """What a member of the upper roof ends against: the beams, and the heads of the two balcony posts"""
    posts = [(x - 0.07, x + 0.07, 39.24, 39.38, 1.8, 4.45) for x in (6.72, 10.85)]
    return [box_ for _, box_ in eave_beams()] + posts


def parts_past_beams(parts, low, high, at):
    """The pieces of a sloping member that are left where it meets a flush beam: (from, to), each from face to face. Over the outrigger,
    which lies lower than the roof, a member that needs no more than a notch of 45 stays whole and bears on it"""
    out = []
    low_beam = dict(eave_beams())["Outrigger at the landing"]
    boxes = [(*b, 0.045 if b == low_beam else 0.002) for b in flush_boxes()]
    for u, v in parts:
        n = max(2, int((v - u) / 0.002) + 2)
        run = []
        for k in range(n + 1):
            s = u + (v - u) * k / (n - 1)
            if k < n and not any(
                x0 < x < x1 and y0 < y < y1 and min(z1, high(s)) - max(z0, low(s)) > notch
                for x, y in (at(s, j) for j in (-1, 0, 1))
                for x0, x1, y0, y1, z0, z1, notch in boxes
            ):
                run.append(s)
                continue
            if run and run[-1] - run[0] > 0.05:
                out.append((run[0], run[-1]))
            run = []
    return out


def eave_joints():
    """What meets the flush beams under the upper eaves, from the framing: the tails of rafters and hips that run out past a beam (length
    from the face of the beam), the clear spans of the members that end on it, and the beams that end on other beams (length)"""
    _, rafters, hips, _ = roof_framing()
    boxes = dict(eave_beams())
    tails, hip_tails, spans = [], [], []
    for r in rafters:
        if r["roof"] != "upper":
            continue
        for x0, x1, y0, y1, _, _ in boxes.values():
            along, across = ((x0, x1), (y0, y1)) if r["way"] == "x" else ((y0, y1), (x0, x1))
            if across[0] < r["at"] < across[1] and r["s0"] < along[0] and r["s1"] > along[1]:
                short, long_ = sorted((along[0] - r["s0"], r["s1"] - along[1]))
                tails.append(short)
                spans.append(long_)
    for h in hips:
        if h["roof"] != "upper":
            continue
        line = LineString([h["p"], h["q"]])
        for x0, x1, y0, y1, _, _ in boxes.values():
            cut = line.difference(box(x0, y0, x1, y1))
            if cut.geom_type == "MultiLineString":
                hip_tails.append(min(g.length for g in cut.geoms))
    ends = {name: max(b[1] - b[0], b[3] - b[2]) for name, b in boxes.items() if name.startswith("Eave beam")}
    return dict(tails=tails, hip_tails=hip_tails, spans=spans, beams=ends)


def tie_rods():
    """Threaded rods that tie a top plate down, as (name, x, y, z0, z1). Ends of openings, and no further apart than 1.8 m (1.2 in the upper storey)"""
    out = []
    for i, w in enumerate(P.WALLS, 1):
        if is_block(w) or w.floor < 1 and w.b - w.a < 1.0:
            continue
        step = 1.2 if w.floor == P.U else 1.8
        c = centre_line(w)
        z0 = w.floor - (0.20 if w.floor == P.U else BED)
        ends = [w.a + 0.09, w.b - 0.09] + [v for a, b, *_ in w.openings for v in (a - 0.07, b + 0.07)]
        solid = lambda s: w.a + 0.05 <= s <= w.b - 0.05 and not any(a - 0.04 < s < b + 0.04 for a, b, *_ in w.openings)
        marks = sorted({round(s, 3) for s in ends if solid(s)})
        for a, b in zip(marks, marks[1:]):
            n = math.ceil((b - a) / step)
            marks += [round(a + (b - a) * k / n, 3) for k in range(1, n) if solid(a + (b - a) * k / n)]
        got = []
        for s in sorted(marks):
            if not got or s - got[-1] > 0.3:
                got.append(s)
        for s in got:
            s = beside_steel(i, w, s)
            x, y = point(w.way, c, s)
            out.append((f"Tie-down rod, wall {i}, at {s:.2f}", x, y, z0, top_at(w, s) - 0.045))
    return out


# cabinets of manifolds that stand in a wall a tie-down rod runs in, by wall number: the stretch along the wall that stays theirs.
# From wet.py (M3, 0.52 wide at y 21.0); the check of shared places reports it if either moves
CABINETS = {26: [(20.74, 21.26)]}


def beside_steel(i, w, s):
    """Where a tie-down rod meant for s can stand: a rod moves just clear of the post of a steel panel, the column of a frame, and the
    fly screen that runs on the face of a crossing wall"""
    taken = screen_bands(w) + CABINETS.get(i, [])
    for j, _, a, b in panels():
        if j == i:
            post = 0.089 if i in HEAVY_PANELS else 0.065
            taken += [(a + 0.07, a + 0.07 + post), (b - 0.07 - post, b - 0.07)]
    if w.way == "x" and any(abs(centre_line(w) - y) < 0.1 for _, y in FRAMES_Y):
        taken += [(x - FRAME_COL[1] / 2, x + FRAME_COL[1] / 2) for x in FRAME_X]
    for lo, hi in taken:
        if lo - 0.012 < s < hi + 0.012:
            return round(min((v for v in (lo - 0.02, hi + 0.02) if w.a + 0.05 <= v <= w.b - 0.05), key=lambda v: abs(v - s)), 3)
    return s


def screen_bands(w):
    """Stretches of a wall, along it, where the fly screen of a crossing wall passes through its end: its cassette and tracks are 45 proud"""
    c, out = centre_line(w), []
    for v in P.WALLS:
        if v.way == w.way or abs(v.floor - w.floor) >= 1.0:
            continue
        for a, b, _, _, what in v.openings:
            way_in = P.inward(v, (a + b) / 2)
            if not way_in or not ("door" in what or what in ("glass", "servery", "slide")) or not a - 0.045 < c < b + 0.045:
                continue
            side = -way_in if what == "front door" else (-1 if v.way == "x" else 1) * (-1 if "back" in what else 1) if "door" in what else way_in
            out.append((v.lo + v.t, v.lo + v.t + 0.045) if side > 0 else (v.lo - 0.045, v.lo))
    return out


def lintels():
    """Over every opening of a wall: (name, wall index, way, at, a, b, z0, z1, thick, kind)"""
    out = []
    for i, w in enumerate(P.WALLS, 1):
        for k, (a, b, sill, head, what) in enumerate(w.openings, 1):
            span = b - a
            bear = 0.2 if is_block(w) else 0.09
            z1 = low_top(w, max(w.a, a - bear), min(w.b, b + bear))
            top = min(w.floor + head, z1 - 0.12)
            if is_block(w):
                depth, thick, kind = min(0.39, z1 - top), w.t - 0.012, "block"
            else:
                depth = min(z1 - top - 0.04, 0.12 if span < 1.0 else 0.19 if span < 1.9 else 0.24 if span < 2.5 else 0.30)
                thick, kind = 0.09, "LVL" if span < 2.5 else "steel"
            if depth < 0.075:
                continue
            a_, b_ = max(w.a, a - bear), min(w.b, b + bear)
            others = [(q, r) for q, r, *_ in w.openings if (q, r) != (a, b)]
            a_ = max([a_, *((r + a) / 2 for q, r in others if r <= a)])
            b_ = min([b_, *((q + b) / 2 for q, r in others if q >= b)])
            if carried_by_steel(w, a, b, top, top + depth):
                continue
            out.append(
                (f"Lintel, wall {i}, opening {k}", i, w.way, centre_line(w), round(a_, 3), round(b_, 3), round(top, 3), round(top + depth, 3), thick, kind)
            )
    return out


def carried_by_steel(w, a, b, z0, z1):
    """Whether a beam of the two frames of the upper storey, or the channel over the glass along the court, lies where this lintel would"""
    c = centre_line(w)
    for _, y in FRAMES_Y:
        beam = FRAME_TOP - FRAME_BEAM[1], FRAME_TOP
        if w.way == "x" and abs(c - y) < 0.1 and FRAME_X[0] <= a + 0.1 and b - 0.1 <= FRAME_X[1] and min(z1, beam[1]) - max(z0, beam[0]) > 0.006:
            return True
    channel = CHANNEL[2:]
    return w.way == "y" and abs(c - CHANNEL_X) < 0.1 and CHANNEL[0] <= a and b <= CHANNEL[1] and min(z1, channel[1]) - max(z0, channel[0]) > 0.006


def upper_joists():
    """The floor of the upper room and balcony: joists along x at 450 ctrs, as (y, x0, x1)"""
    out, y = [], P.KITCHEN + 0.20
    while y < P.BACK - 0.25:
        if abs(y - 37.9) > 0.10:
            at = y - 0.07 if abs(y - P.KITCHEN - 0.65) < 0.01 else y  # the second one stands clear of the duct of the hood
            out.append((round(at, 3), P.W2 - 0.02, P.E0 + 0.02))
        y += 0.45
    return out


TRIMMER_X = 10.30  # beside the waste of the shower above: the first joist stops here, on a trimmer from the frame at the street to the second joist


# ---- footings of the garden side: (name, way, at, a, b, top of the footing beam, width, depth, pile spacing, pile length)
# the head of the end wall: a capping beam with a rebate in its outer edge, where the channel of the glass is bolted to its side, flush with the face
CAP_DEEP = 0.30
CAP_REBATE = (0.040, 0.20)  # wide, deep
CAP_ANCHOR = dict(d=0.012, long=0.11, down=0.085, apart=0.20)
GLASS_REBATE = 0.085  # the channel of the pool glass is let into the top of its footing beam, which has a rebate this deep, 80 wide
GLASS_PILE_L, END_PILE_L = 2.8, 3.5  # short piles under the pool glass and under the end wall


# The two stone piers of the pedestrian gate carry its roof: a filled core with bars from a footing beam, two cross beams under the
# path between the footings, and short piles. Where the piers stand is read from the plan, as house.py reads it
GATE_PIER_Y, GATE_PIER_W = (0.75, 2.45), 0.20
GATE_FOOT_TOP, GATE_FOOT_DEEP, GATE_PILE_L = -0.20, 0.35, 3.0


def gate_piers():
    """Where the middle of each pier stands, along x"""
    g0, g1 = P.about(P.ARRIVE, P.GATE_WIDE)
    return (g0 - GATE_PIER_W / 2, g1 + GATE_PIER_W / 2)


def gate_footings():
    """As garden_footings(). A cross beam has no piles of its own"""
    left, right = gate_piers()
    out = [(f"gate pier {side}", "y", x, 0.65, 2.45, GATE_FOOT_TOP, 0.45, GATE_FOOT_DEEP, 1.8, GATE_PILE_L) for side, x in (("left", left), ("right", right))]
    return out + [
        (f"cross beam of the gate {k}", "x", y, left + 0.2, right - 0.2, GATE_FOOT_TOP, 0.30, GATE_FOOT_DEEP, 9.0, 0.0) for k, y in enumerate((0.95, 2.15), 1)
    ]


def garden_footings():
    """The pool glass, the seat walls before the beds with the foot of the garden steps, and the low retaining wall at the end of the garden"""
    L_, C, end = P.POOL_EDGE, P.TURN_X, P.EDGE + 0.12
    return [
        ("glass fence, terrace side", "x", P.GLASS_Y, L_ - 0.15, C + 0.15, P.GARDEN - 0.04, 0.30, 0.45, 2.4, GLASS_PILE_L),
        ("glass fence, left", "y", L_, P.GLASS_Y + 0.15, end - 0.25, P.GARDEN - 0.04, 0.30, 0.45, 2.4, GLASS_PILE_L),
        ("glass fence, pond side", "y", C, P.GLASS_Y + 0.15, end - 0.25, P.GARDEN - 0.04, 0.30, 0.45, 2.4, GLASS_PILE_L),
        ("seat wall and foot of the steps", "x", P.STEPS_END - P.SEAT_DEEP / 2, P.SEA_BEDS[0][0], P.SEA_BEDS[1][1], P.GARDEN - 0.50, 0.35, 0.30, 2.4, 2.0),
        ("wall at the end of the garden", "x", P.EDGE + 0.125, 0.0, P.WIDE, P.land(P.DEEP) - 0.30, 0.45, 0.35, 1.8, END_PILE_L),
    ] + gate_footings()


def garden_piles():
    """(x, y, top, length, name of the footing)"""
    out = []
    for name, way, at, a, b, top, _, deep, spacing, length in garden_footings():
        if not length:
            continue
        n = max(1, math.ceil((b - a - 0.4) / spacing))
        for k in range(n + 1):
            s_ = a + 0.2 + (b - a - 0.4) * k / n
            x, y = point(way, at, s_)
            out.append((round(x, 3), round(y, 3), round(top - deep, 3), length, name))
    return out


# ---- walls and small things that need their own footing
BOUNDARY_WALLS = [  # (name, way, at, a, b, thickness, height above ground, ground)
    ("Wall to the street", "x", 0.65, 0.0, P.WIDE, 0.20, 1.99, lambda s: -0.04),
    ("Garden wall, left", "y", 0.075, 0.75, P.DEEP, 0.15, 2.0, lambda s: P.land(s)),
    ("Garden wall, right", "y", P.WIDE - 0.075, 0.75, P.DEEP, 0.15, 2.0, lambda s: P.land(s)),
]
NICHES = ((0.70, 0.60, 0.70, 0.80), (0.15, 0.45, 0.02, 0.33))  # the meter boxes in the street wall: x, width, z, height
WALL_PIER_D, WALL_PIER_L, WALL_PIER_S = 0.45, 4.0, 2.4
PORCH_PIER = 2.4  # a short pile under each porch post: the roof wants to fly


WALL_BEAM = 0.45  # as wide as the piers, so that their bars come up inside it with cover


def boundary_beams():
    """A beam on the piers under each boundary wall: (name, way, at, a, b, ground). It stays inside the plot. 0.45 wide, 0.35 deep"""
    out = []
    for name, way, at, a, b, t, high, ground in BOUNDARY_WALLS:
        c = at if way == "x" else max(WALL_PIER_D / 2 + 0.01, at) if at < 1 else min(P.WIDE - WALL_PIER_D / 2 - 0.01, at)
        gaps = [(P.ARRIVE - P.GATE_WIDE / 2 - 0.05, P.ARRIVE + P.GATE_WIDE / 2 + 0.05), (P.CAR_GATE[0] - 0.15, P.CAR_GATE[1] + 0.15)] if way == "x" else []
        marks = [a, *(v for g in sorted(gaps) for v in g), b]
        for k, (lo, hi) in enumerate(zip(marks[::2], marks[1::2]), 1):
            out.append((f"{name} {k}", way, c, round(lo, 3), round(hi, 3), ground))
    return out


def wall_piers():
    """Bored piers under the boundary walls, inside the plot: (x, y, top)"""
    out = []
    for name, way, at, a, b, t, high, ground in BOUNDARY_WALLS:
        c = at if way == "x" else max(WALL_PIER_D / 2 + 0.01, at) if at < 1 else min(P.WIDE - WALL_PIER_D / 2 - 0.01, at)
        n = math.ceil((b - a - 0.7) / WALL_PIER_S)
        for k in range(n + 1):
            s = a + 0.35 + (b - a - 0.7) * k / n
            x, y = point(way, c, s)
            if way == "x" and P.about(P.ARRIVE, P.GATE_WIDE)[0] - 0.3 < s < P.about(P.ARRIVE, P.GATE_WIDE)[1] + 0.3:
                continue  # the gate
            if way == "x" and P.CAR_GATE[0] - 0.2 < s < P.CAR_GATE[1] + 0.2:
                continue  # the car gate runs on a ground beam there
            out.append((round(x, 3), round(y, 3), round(ground(s) - 0.65, 3)))
    for x in (P.CAR_GATE[0] - 0.3, P.CAR_GATE[1] + 0.3):  # the piers of the pedestrian gate have footings of their own
        out.append((round(x, 3), 0.75, -0.69))
    return out


BRIDGE_BEAM = (0.085, 0.17)  # each of the two beams of the bridge, wide and the least depth anywhere along it: calculated so
BRIDGE_PIERS = [(18.80, 20.18), (18.80, 21.52)]
SMALL_PADS = (  # (name, x, y, side, depth, top): a concrete pad under a post that stands outside the slab
    [(f"Pad of the landing post {x}", x, 28.46, 0.50, 0.50, P.COURT - 0.02) for x in (P.W2 + 0.14, P.UP + 0.95)]
    + [("Plinth of the stair", P.UP, P.STAIR[2] + 0.15, 1.05, 0.40, P.COURT + P.PAVED + 0.05)]
    + [(f"Pad of the stair roof post {k}", x, 28.075, 0.30, 0.55, P.COURT + P.PAVED) for k, x in enumerate((P.STAIR[0] - 0.035, P.STAIR[1] + 0.035), 1)]
)


def bed_wall():
    """The low concrete wall that holds the bed between the dining place and the pond: its two legs (way, place of its middle, from, to),
    its foot and head, the level of its weep holes and where they are along each leg. As house.py builds it from the same plan"""
    x, y = P.E2 + P.BANK_WIDE, P.CHAMBER[3] + P.BANK_WIDE  # the outer faces of the bed
    foot, top, hole = P.POOLS[-1][2] - 0.6, P.BANK_BED - 0.03, P.GARDEN + 0.02
    along = [34.8 + 1.4 * k for k in range(int((y - 34.8) / 1.4) + 1)]
    return dict(legs=[("y", x + 0.05, 34.2, y + 0.10, along), ("x", y + 0.05, 15.3, x + 0.10, [15.9])], t=0.10, foot=foot, top=top, hole=hole)


def stream_shell():
    """Under the rock bed of each pool a concrete shell, on short piers: (k, shape, underside of the rock bed)"""
    out = []
    for k, (y0, y1, level) in enumerate(P.POOLS):
        deep = P.depths(k)[-1][1]
        out.append((k, P.stream(y0, y1).buffer(0.10), level - deep - 0.12))
    return out


STREAM_PIER_D, STREAM_PIER_L, POND_PIER_L = 0.30, 2.5, 4.0  # the piers under the pond are longer: they hold its shell down when it is emptied


def stream_pier_length(y):
    return POND_PIER_L if y >= P.POOLS[-1][0] else STREAM_PIER_L


def stream_piers():
    out = []
    for k, shape, under in stream_shell():
        x0, y0, x1, y1 = shape.bounds
        y = y0 + 0.4
        while y < y1 - 0.2:
            cut = shape.intersection(LineString([(0, y), (30, y)]))
            if not cut.is_empty:
                bx0, _, bx1, _ = cut.bounds
                wide = bx1 - bx0
                for x in ((bx0 + bx1) / 2,) if wide < 2.2 else (bx0 + wide * 0.25, bx1 - wide * 0.25):
                    if not (P.CHAMBER[0] - 0.2 < x < P.CHAMBER[1] + 0.2 and P.CHAMBER[2] - 0.2 < y < P.CHAMBER[3] + 0.2):
                        out.append((round(x, 3), round(y, 3), round(under - 0.15, 3)))
            y += 2.4
    return out
