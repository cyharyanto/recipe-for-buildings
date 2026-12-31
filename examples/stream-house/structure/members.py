"""The structure as solids, from structure/design.py. house.py calls build() when it finds this module.

Hidden parts lie inside walls, floors, roofs and the ground. What shows is what a home shows on purpose: rafters under open roofs, the
stainless feet of the posts, two rough granite piers under the bridge.
"""

import math

import house
import plan as P
import solids
from shapely.geometry import LineString, Point, box

from structure import calc
from structure import design as S

BELOW, FRAME, ROOF = "12 Below ground", "13 Frame", "14 Roof framing"
MATERIALS = {
    "Concrete": (168, 166, 160, 1),
    "Steel": (108, 114, 120, 1),
    "Stainless": (186, 188, 190, 1),
    "LVL": (190, 154, 108, 1),
    "Rock": (120, 114, 102, 1),
}


def bx(name, tag, mat, x0, x1, y0, y1, z0, z1):
    solids.box("Structure of the home", name, tag, mat, x0, x1, y0, y1, z0, z1)


def prism(name, tag, mat, outline, vec, holes=()):
    solids.prism("Structure of the home", name, tag, mat, outline, vec, holes)


def post(name, tag, mat, x, y, r, z0, z1, n=8):
    prism(
        name, tag, mat, [(x + r * math.cos(2 * math.pi * (k + 0.5) / n), y + r * math.sin(2 * math.pi * (k + 0.5) / n), z0) for k in range(n)], (0, 0, z1 - z0)
    )


# ---------------------------------------------------------------- below the ground
def below():
    beams, piles = S.foundation()
    for k, p in enumerate(piles, 1):
        post(f"Concrete pile {k}", BELOW, "Concrete", p["x"], p["y"], S.PILE_D / 2, p["top"] - calc.pile_lengths()[k - 1], p["top"])
    for k, B in enumerate(beams, 1):
        f, way, at, a, b = B["floor"], B["way"], B["at"], B["a"], B["b"]
        top = lambda s: S.floor_z(f, *S.point(way, at, s)) - S.BED - S.SLAB_T
        h = S.BEAM_W / 2
        pt = (lambda s, z: (s, at - h, z)) if way == "x" else (lambda s, z: (at - h, s, z))
        prism(
            f"Ground beam {k}",
            BELOW,
            "Concrete",
            [pt(a, top(a) - S.BEAM_D + S.SLAB_T), pt(b, top(b) - S.BEAM_D + S.SLAB_T), pt(b, top(b)), pt(a, top(a))],
            (0, S.BEAM_W, 0) if way == "x" else (S.BEAM_W, 0, 0),
        )
    for name, shape, z in S.slabs():
        ring = [(x, y, z(x, y) - S.SLAB_T) for x, y in list(shape.exterior.coords)[:-1]]
        prism(f"Suspended slab, {name}", BELOW, "Concrete", ring, (0, 0, S.SLAB_T))
    for k, (x, y, top) in enumerate(S.wall_piers(), 1):
        post(f"Bored pier of a boundary wall {k}", BELOW, "Concrete", x, y, S.WALL_PIER_D / 2, top - S.WALL_PIER_L, top)
    for name, way, at, a, b, ground in S.boundary_beams():
        pt = (lambda s_, z: (s_, at - S.WALL_BEAM / 2, z)) if way == "x" else (lambda s_, z: (at - S.WALL_BEAM / 2, s_, z))
        marks = [a + (b - a) * k / max(1, round((b - a) / 4)) for k in range(max(1, round((b - a) / 4)) + 1)]
        top = 0.315 if way == "x" else 0.30  # along the street, under the feet of the garden walls that run up to it
        for k, (p, q) in enumerate(zip(marks, marks[1:]), 1):
            prism(
                f"Footing beam, {name}.{k}",
                BELOW,
                "Concrete",
                [pt(p, ground(p) - 0.65), pt(q, ground(q) - 0.65), pt(q, ground(q) - top), pt(p, ground(p) - top)],
                (0, S.WALL_BEAM, 0) if way == "x" else (S.WALL_BEAM, 0, 0),
            )
    for k, x in enumerate((2.0, 4.5, 7.6, 10.1, P.PORCH[1] - 0.17), 1):
        post(f"Pile of the porch post {k}", BELOW, "Concrete", x, P.PORCH[2] + 0.245, S.PILE_D / 2, -S.PORCH_PIER, 0.0)
    # the wall along the court runs on beside the rooms that lie lower: it stands on an upstand on their ground beam
    bx("Upstand under the wall along the court", BELOW, "Wall", P.W2 - 0.06, P.W2 + 0.06, 26.6, 28.0, P.D - S.BED - S.BEAM_D, P.M - 0.02)
    for name, x, y, side, depth, top in S.SMALL_PADS:
        h = side / 2
        bx(name, BELOW, "Concrete", x - h, x + h, y - (0.2 if "stair" in name else h), y + (0.2 if "stair" in name else h), top - depth, top)
    for k, (i, shape, under) in enumerate(S.stream_shell(), 1):
        for n, q in enumerate(getattr(shape, "geoms", [shape]), 1):
            q = q.simplify(0.01)
            prism(
                f"Concrete shell of pool {i + 1}" + (f" {n}" if n > 1 else ""),
                BELOW,
                "Concrete",
                [(x, y, under - 0.15) for x, y in list(q.exterior.coords)[:-1]],
                (0, 0, 0.15),
            )
    for k, (x, y, top) in enumerate(S.stream_piers(), 1):
        post(f"Pier under the stream {k}", BELOW, "Concrete", x, y, S.STREAM_PIER_D / 2, top - S.stream_pier_length(y), top)
    a, b, c, d = P.SWIM
    under = P.GARDEN - P.SWIM_DEEP - 0.3
    for k, (x, y) in enumerate(((x, y) for x in (a + 0.3, (a * 2 + b) / 3, (a + b * 2) / 3, b - 0.3) for y in (c + 0.3, d - 0.3)), 1):
        post(f"Pile of the swimming pool {k}", BELOW, "Concrete", x, y, S.PILE_D / 2, under - 5.0, under)
    x0, x1, y0, y1 = P.CHAMBER
    under = P.POOLS[-1][2] - 0.55 - 0.15
    for k, (x, y) in enumerate(((x0 + 0.3, y0 + 0.3), (x1 - 0.3, y0 + 0.3), (x0 + 0.3, y1 - 0.3), (x1 - 0.3, y1 - 0.3)), 1):
        bx(f"Base under the pond room {k}", BELOW, "Concrete", x - 0.2, x + 0.2, y - 0.2, y + 0.2, under - 0.05, under)
        post(f"Pile of the pond room {k}", BELOW, "Concrete", x, y, S.PILE_D / 2, under - 5.05, under - 0.05)
    for k, (x, y) in enumerate(S.TANK_PILES, 1):
        post(f"Tension pile of the rain tank {k}", BELOW, "Concrete", x, y, S.PILE_D / 2, S.TANK_UNDER - S.TANK_PILE_L, S.TANK_UNDER)
    for name, way, at, a, b, top, wide, deep, _, _ in S.garden_footings():
        box_ = (a, b, at - wide / 2, at + wide / 2) if way == "x" else (at - wide / 2, at + wide / 2, a, b)
        rebate = S.GLASS_REBATE if "glass fence" in name else 0.0
        bx(f"Footing beam, {name}", BELOW, "Concrete", *box_, top - deep, top - rebate)
        if rebate:  # a lip on each side of the channel of the glass
            for side, (v0, v1) in (("one side", (-wide / 2, -0.04)), ("other side", (0.04, wide / 2))):
                # where the channel of another side crosses this beam, its lips stop
                crossing = [c for c in (P.POOL_EDGE, P.TURN_X) if way == "x" and a < c < b]
                marks = [a, *(v for c in crossing for v in (c - 0.04, c + 0.04)), b]
                for k, (p, q) in enumerate(zip(marks[::2], marks[1::2]), 1):
                    lip = (p, q, at + v0, at + v1) if way == "x" else (at + v0, at + v1, p, q)
                    bx(f"Footing beam, {name}, lip on the {side} {k}", BELOW, "Concrete", *lip, top - rebate, top)
    for k, (x, y, top, length, name) in enumerate(S.garden_piles(), 1):
        post(f"Short pile, {name} {k}", BELOW, "Concrete", x, y, S.PILE_D / 2, top - length, top)
    end_cap()
    # the flight of the garden steps: from the edge beam of the terrace to a stub on the footing before the pool
    x0, x1, y0, _ = P.STEPS
    hi, lo = P.D - 0.06, P.GARDEN - 0.04
    prism(
        "Concrete flight of the garden steps",
        BELOW,
        "Concrete",
        [(x0, y0, hi - 0.18), (x0, P.STEPS_END, lo - 0.18), (x0, P.STEPS_END, lo), (x0, y0, hi)],
        (x1 - x0, 0, 0),
    )
    bx("Stub under the foot of the garden steps", BELOW, "Concrete", x0, x1, P.STEPS_END - 0.22, P.STEPS_END - 0.02, P.GARDEN - 0.50, lo - 0.18)
    # under the whole way of the sliding gate, its top under the rail. The guide posts of the gate stand in grouted pockets in it
    x0, x1 = P.CAR_GATE
    a, b = x0 - 0.5, 2 * x1 - x0 + 0.15
    name = "Ground beam of the car gate"
    bx(name, BELOW, "Concrete", a, b, 0.76, 0.98, -0.40, -0.20)
    bx(f"{name}, street side", BELOW, "Concrete", a, b, 0.76, 0.91, -0.20, -0.10)
    bx(f"{name}, house side", BELOW, "Concrete", a, b, 0.96, 0.98, -0.20, -0.10)
    pockets = (2 * x1 - x0 - 0.05,)  # the light guide where the open gate ends
    for k, (p, q) in enumerate(zip((a, *(v + 0.05 for v in pockets)), (*pockets, b)), 1):
        bx(f"{name}, between the pockets {k}", BELOW, "Concrete", p, q, 0.91, 0.96, -0.20, -0.10)
    for k, x in enumerate((P.CAR_GATE[0] - 0.22, P.CAR_GATE[1] + 0.22), 1):
        bx(f"Guide post of the car gate {k}", FRAME, "Bronze green", x - 0.0625, x + 0.0625, 0.90, 1.025, -0.4, 1.9)
    for k, (x, y) in enumerate(S.BRIDGE_PIERS, 1):
        under = next(u for i, shape, u in S.stream_shell() if P.POOLS[i][0] <= y < P.POOLS[i][1])
        post(f"Granite pier of the bridge {k}", FRAME, "Rock", x, y, 0.13, under, P.M - 0.22, 7)


# ---------------------------------------------------------------- frame
def frame():
    lintels = S.lintels()
    for k, x in enumerate((P.W2 + 0.1, P.E0 - 0.1), 1):  # a stool through the floor of the balcony, on the wall below
        h = S.POST_SHS / 2
        bx(f"Steel stool of the balcony post {k}", FRAME, "Steel", x - h, x + h, 39.31 - h, 39.31 + h, P.U - 0.28, P.U - 0.05)
    for name, i, way, at, a, b, z0, z1, thick, kind in lintels:
        mat = dict(block="Concrete", LVL="LVL", steel="Steel")[kind]
        lo, hi = at - thick / 2, at + thick / 2
        if way == "x":
            bx(name, FRAME, mat, a, b, lo, hi, z0 + 0.004, z1)
        else:
            bx(name, FRAME, mat, lo, hi, a, b, z0 + 0.004, z1)
    # what a top plate stops at: the steel channel along the court, and every plate that is laid before it, so that at a corner one butts
    # against the other. As (x0, x1, y0, y1, z0, z1)
    taken = [(S.CHANNEL_X - 0.04, S.CHANNEL_X + 0.04, *S.CHANNEL)]
    taken += [(L["at"] - 0.045, L["at"] + 0.045, L["a"], L["b"], 4.31, 4.60) for L in S.supports() if L["what"].startswith(("Side beam", "Outrigger"))]
    for i, w in enumerate(P.WALLS, 1):  # the bond beam on every wall of block, and the top plates of the others
        c = S.centre_line(w)
        deep, thick = (0.19, w.t - 0.014) if S.is_block(w) else (0.09, 0.09)
        what, mat = ("Bond beam", "Concrete") if S.is_block(w) else ("Top plate", "LVL")
        over = [(a, b, z1) for _, j, _, _, a, b, _, z1, _, _ in lintels if j == i]
        over += [(a, b, min(w.floor + head, S.low_top(w, a, b) - 0.12)) for a, b, _, head, _ in w.openings]
        if w.floor == P.U and w.way == "x" and any(abs(c - y) < 0.1 for _, y in S.FRAMES_Y):  # there the beam of the steel frame ties the wall
            over.append((S.FRAME_X[0] - 0.1, S.FRAME_X[1] + 0.1, S.FRAME_TOP))
        a0, b0 = w.a + 0.01, w.b - 0.01
        if what == "Top plate":
            u, v = (0, 2) if w.way == "x" else (2, 0)
            for box_ in taken:
                lo, hi = box_[u], box_[u + 1]
                if min(box_[v + 1], c + thick / 2) - max(box_[v], c - thick / 2) > 0.002 and min(hi, b0) > max(lo, a0):
                    lo, hi = max(lo, a0), min(hi, b0)
                    n_ = max(1, math.ceil((hi - lo) / 0.05))
                    for k in range(n_):  # only where the two are at one height
                        p, q = lo + (hi - lo) * k / n_, lo + (hi - lo) * (k + 1) / n_
                        z = S.top_at(w, (p + q) / 2)
                        if box_[4] < z and box_[5] > z - deep:
                            over.append((p, q, 99.0))
        marks = sorted({a0, b0, *(min(max(v + e, a0), b0) for a, b, _ in over for v in (a, b) for e in (-0.0005, 0.0005)),
                        *(s for s, _ in S.profile(w, a0, b0))})  # fmt: skip
        runs, run = [], []
        for s0, s1 in zip(marks, marks[1:]):
            under = max([z for a, b, z in over if a < (s0 + s1) / 2 < b], default=-99)
            got = [(s, max(S.top_at(w, s) - deep, under), S.top_at(w, s) - 0.003) for s in (s0, s1)]
            if all(top - low >= 0.04 for _, low, top in got):
                run += got
            elif run:
                runs.append(run)
                run = []
        for k, run in enumerate([*runs, *([run] if run else [])], 1):
            outline = [(s, low) for s, low, _ in run] + [(s, top) for s, _, top in reversed(run)]
            outline = [p_ for n, p_ in enumerate(outline) if not n or math.dist(p_, outline[n - 1]) > 1e-4]
            pt = (lambda s, z: (s, c - thick / 2, z)) if w.way == "x" else (lambda s, z: (c - thick / 2, s, z))
            if what == "Top plate":
                along, across = (min(q[0] for q in run), max(q[0] for q in run)), (c - thick / 2, c + thick / 2)
                z = (min(q[1] for q in run), max(q[2] for q in run))
                taken.append((*along, *across, *z) if w.way == "x" else (*across, *along, *z))
            prism(f"{what}, wall {i}, {k}", FRAME, mat, [pt(*p_) for p_ in outline], (0, thick, 0) if w.way == "x" else (thick, 0, 0))
    for name, x, y, z0, z1 in S.steel_posts():
        h = S.POST_SHS / 2
        bx(name, FRAME, "Steel", x - h, x + h, y - h, y + h, z0, z1)
    # a steel channel over the glass doors along the court, on those posts
    bx(
        "Steel channel over the glass along the court",
        FRAME,
        "Steel",
        S.CHANNEL_X - 0.04,
        S.CHANNEL_X + 0.04,
        *S.CHANNEL,
    )
    for name, x, y, z0, z1 in S.tie_rods():
        h = S.ROD_D / 2
        bx(name, FRAME, "Stainless", x - h, x + h, y - h, y + h, z0, z1)
    for i, k, a, b in S.panels():
        w = P.WALLS[i - 1]
        a, b = a + 0.07, b - 0.07
        c, z0, z1 = S.centre_line(w), w.floor - S.BED, S.low_top(w, a, b) - 0.10
        pt = (lambda s, off, z: (s, c + off, z)) if w.way == "x" else (lambda s, off, z: (c + off, s, z))
        side = (lambda d: (0, d, 0)) if w.way == "x" else (lambda d: (d, 0, 0))
        heavy = i in S.HEAVY_PANELS
        post_w, thick, band = (0.089, 0.005, 0.075) if heavy else (0.065, 0.004, 0.09)
        name = f"Steel bracing panel, wall {i}, {k}"
        for n, s_ in enumerate((a, b - post_w), 1):
            prism(
                f"{name}, post {n}",
                FRAME,
                "Steel",
                [pt(s_, -0.0325, z0), pt(s_ + post_w, -0.0325, z0), pt(s_ + post_w, -0.0325, z1), pt(s_, -0.0325, z1)],
                side(0.065),
            )
            x, y = pt(s_ + post_w / 2, 0, 0)[:2]
            post(f"{name}, holding-down rod {n}", FRAME, "Stainless", x, y, S.PANEL_ROD_D / 2, z0 - S.BEAM_D + 0.08, z0)
        up, down = ((a + post_w, z0), (b - post_w, z1)), ((b - post_w, z0), (a + post_w, z1))
        straps = [(up, -0.030), (down, 0.026)]
        if heavy:  # a cross on each face
            straps = [(up, -0.0375), (down, -0.0375), (up, 0.0325), (down, 0.0325)]
        for n, ((p, q), off) in enumerate(straps, 1):
            prism(
                f"{name}, strap {n}",
                FRAME,
                "Stainless",
                [pt(p[0], off, p[1]), pt(p[0], off, p[1] + band), pt(q[0], off, q[1]), pt(q[0], off, q[1] - band)],
                side(thick),
            )
    for name, y in S.FRAMES_Y:
        for k, x in enumerate(S.FRAME_X, 1):
            t, h = S.FRAME_COL[0] / 2, S.FRAME_COL[1] / 2
            bx(f"Steel frame to the {name}, column {k}", FRAME, "Steel", x - h, x + h, y - t, y + t, P.U - 0.28, S.FRAME_TOP)
        t, d = S.FRAME_BEAM
        a, b = S.FRAME_X[0] + S.FRAME_COL[1] / 2, S.FRAME_X[1] - S.FRAME_COL[1] / 2
        bx(f"Steel frame to the {name}, beam above", FRAME, "Steel", a, b, y - t / 2, y + t / 2, S.FRAME_TOP - d, S.FRAME_TOP)
        bx(f"Steel frame to the {name}, beam below", FRAME, "Steel", a, b, y - t / 2, y + t / 2, P.U - 0.28, P.U - 0.28 + d)
    for k, (y, x0, x1) in enumerate(S.upper_joists(), 1):
        # outside the room the joists lie under the drained tray of the balcony (0.10 below the boards), twice as wide for being shallower
        top, half = (P.U - 0.04, 0.0225) if y < 37.9 else (P.U - 0.102, 0.045)
        if k == 1:
            x1 = S.TRIMMER_X
            y2 = S.upper_joists()[1][0]
            bx("Trimmer of the floor beside the shower waste", FRAME, "LVL", x1, x1 + 0.045, P.KITCHEN + 0.05, y2 - half, P.U - 0.279, top)
        bx(f"Floor joist of the upper room {k}", FRAME, "LVL", x0, x1, y - half, y + half, P.U - 0.279, top)
    for name, box_ in S.eave_beams():
        bx(name, FRAME, "LVL", *box_)
    for L in S.supports():
        if L["what"].startswith(("Side beam", "Outrigger", "Beam over the gap")):
            if L["what"].startswith("Beam over"):
                bx(L["what"], FRAME, "LVL", L["at"] - 0.045, L["at"] + 0.045, L["a"], L["b"], 2.02, 2.21)


def beam_ends(member, parts, line, low, high):
    """The stainless that holds a member of the upper roof where it meets a flush beam: a face hanger with uplift screws on each side of
    every end, and where the member runs on past the beam a tie for its tail: a strap over the top and a rod through the beam near the
    bottom, which together take the moment of the tail. line(s, k) is the place in plan at s, on its side k (-1, 0, 1). Returns the hangers"""
    boxes = S.flush_boxes()
    inside = lambda q, z0, z1: next((b for b in boxes if b[0] <= q[0] <= b[1] and b[2] <= q[1] <= b[3] and min(b[5], z1) - max(b[4], z0) > 0.02), None)
    ends, made = [], 0
    for u, v in parts:
        for end, d in ((u, -1), (v, 1)):
            for k in (-1, 1):
                found = None
                for j in range(61):
                    found = inside(line(end + d * j * 0.001, k), low(end), high(end))
                    if found:
                        t = (j - 1) * 0.001 if j else 0.0
                        break
                if not found:
                    continue
                x0, x1, y0, y1, z0, z1 = found
                p0, p1, c = line(end - d * 0.09, k), line(end + d * t, k), line(end - d * 0.09, 0)
                if found[1] - found[0] < found[3] - found[2]:  # the face of the beam looks along x
                    p1 = (min((x0, x1), key=lambda f: abs(f - p1[0])), p1[1])
                    into, along = (math.copysign(1, p1[0] - p0[0]), 0.0), (0.0, math.copysign(1, p0[1] - c[1]))
                else:
                    p1 = (p1[0], min((y0, y1), key=lambda f: abs(f - p1[1])))
                    into, along = (0.0, math.copysign(1, p1[1] - p0[1])), (math.copysign(1, p0[0] - c[0]), 0.0)
                n = math.dist(p0, c)
                out = ((p0[0] - c[0]) / n * 0.0015, (p0[1] - c[1]) / n * 0.0015)
                zb, zt = max(low(end), z0) + 0.004, min(high(end) - 0.03, z1 - 0.004)
                plate = lambda pts: prism(name, ROOF, "Stainless", [(x, y, zb) for x, y in pts], (0, 0, zt - zb))
                side = "a" if k < 0 else "b"
                name = f"Strap of {member}, face hanger {made + 1}{side}, side"
                plate([p0, p1, (p1[0] + out[0], p1[1] + out[1]), (p0[0] + out[0], p0[1] + out[1])])
                name = f"Strap of {member}, face hanger {made + 1}{side}, flange"
                q = (p1[0] + along[0] * 0.03, p1[1] + along[1] * 0.03)
                plate([p1, q, (q[0] - into[0] * 0.0015, q[1] - into[1] * 0.0015), (p1[0] - into[0] * 0.0015, p1[1] - into[1] * 0.0015)])
                if k == 1:
                    ends.append((found, end, d))
            made += 1
    for box_, end, d in ends:
        other = [e for _, e, way in ends if way == -d and 0 < (e - end) * d < 0.3]
        if d != 1 or not other:
            continue
        a, b = end, min(other)
        h = math.dist(line(a, 1), line(a, 0))

        def strip(name, s0, s1, off0, off1, z0, tall):
            c0, c1 = line(s0, 0), line(s1, 0)
            n = (line(s0, 1)[0] - c0[0], line(s0, 1)[1] - c0[1])
            at = lambda c, off: (c[0] + n[0] / h * off, c[1] + n[1] / h * off)
            pts = [(*at(c0, off0), z0(s0)), (*at(c1, off0), z0(s1)), (*at(c1, off1), z0(s1)), (*at(c0, off1), z0(s0))]
            prism(name, FRAME if "rod" in name or "angle" in name else ROOF, "Stainless", pts, (0, 0, tall))

        hip = member.startswith("hip")  # a hip pulls twice as hard: two straps and a thicker rod
        rod = 0.016 if hip else 0.012
        strip(f"Tail tie of {member}, strap over the beam", a - 0.15, b + 0.15, -0.02, 0.02, lambda s: high(s), 0.004 if hip else 0.002)
        zr = max(low(a), box_[4]) + 0.03
        hips_ = [LineString([q["p"], q["q"]]) for q in S.roof_framing()[2] if q["roof"] == "upper"]
        # the rod and its angles go on the side where no hip comes down beside the member
        room = lambda k: min((q.distance(Point(line(a - 0.1 + (b - a + 0.2) * j / 20, 1.8 * k))) for q in hips_ for j in range(21)), default=9.0)
        k_ = 1 if hip or room(1) >= min(room(-1), 0.06) else -1
        # beside a straight member the angles sit close to the beam: a hip may cross just behind it. A diagonal hip needs them further out
        near_, far_ = (0.05, 0.10) if hip else (0.012, 0.047)
        strip(f"Tail tie of {member}, rod through the beam", a - far_ + 0.01, b + far_ - 0.01, k_ * (h + 0.004), k_ * (h + 0.004 + rod), lambda s: zr, rod)
        for j, (s0, s1) in enumerate(((a - far_, a - near_), (b + near_, b + far_)), 1):
            strip(f"Tail tie of {member}, angle {j}", s0, s1, k_ * h, k_ * (h + 0.024), lambda s: zr - 0.02, 0.05)


def beam_saddles():
    """Beams that end on other beams under the upper eaves hang in welded stainless saddles bolted through"""
    beams = dict(S.eave_beams())
    for name in ("Eave beam to the sea", "Eave beam at the landing"):
        x0, x1, y0, y1, z0, z1 = beams[name]
        for e, (x, d) in enumerate(((x0, 1), (x1, -1)), 1):
            zb, zt = z0 + 0.004, z1 - 0.004
            for side, (ya, yb) in zip("ab", ((y0 - 0.004, y0), (y1, y1 + 0.004))):
                bx(f"Saddle of the {name.lower()}, end {e}{side}", FRAME, "Stainless", *sorted((x, x + 0.12 * d)), ya, yb, zb, zt)
            bx(f"Saddle of the {name.lower()}, end {e}, seat", FRAME, "Stainless", *sorted((x, x + 0.10 * d)), y0, y1, z0 - 0.004, z0)


def shutter_post_fixings():
    """The two posts of the beam over the shutters of the parents: each stands on a base plate bolted into the slab of the terrace, with a
    stirrup up its sides, and its head is strapped to the beam past the track"""
    for n, x in enumerate((2.0, 6.52), 1):
        top, base = P.D + 2.30, P.D - P.LIP - S.BED  # the top of the slab of the terrace
        bx(f"Base of the shutter post {n}, base plate", FRAME, "Stainless", x - 0.006, x + 0.106, 40.245, 40.36, base, base + 0.008)
        for side, (a, b) in zip("ab", ((x - 0.006, x), (x + 0.10, x + 0.106))):
            bx(f"Base of the shutter post {n}, cheek {side}", FRAME, "Stainless", a, b, 40.275, 40.33, base + 0.008, P.D + 0.18)
            bx(f"Head of the shutter post {n}, strap {side}", FRAME, "Stainless", a, b, 40.28, 40.325, top - 0.18, top + 0.17)


def end_cap():
    """The capping beam of the wall at the end of the garden: the channel of the glass sits in a rebate of its outer edge, anchored sideways into
    it, with 200 of concrete behind. Where the channels of the pool glass run out over it, its top is let down"""
    top, face = P.GARDEN + 0.02, P.EDGE + 0.25
    wide, deep = S.CAP_REBATE
    back = face - wide
    bx("Capping beam of the end wall", BELOW, "Concrete", 0.0, P.WIDE, P.EDGE, back, top - S.CAP_DEEP, top - 0.16)
    bx("Capping beam of the end wall, outer edge", BELOW, "Concrete", 0.0, P.WIDE, back, face, top - S.CAP_DEEP, top - deep)
    marks = [0.0, *(v for c in (P.POOL_EDGE, P.TURN_X) for v in (c - 0.04, c + 0.04)), P.WIDE]
    for k, (a, b) in enumerate(zip(marks[::2], marks[1::2]), 1):
        bx(f"Capping beam of the end wall, head {k}", BELOW, "Concrete", a, b, P.EDGE, back, top - 0.16, top)
    A = S.CAP_ANCHOR
    z, r = top - A["down"], A["d"] / 2
    for k in range(int((P.WIDE - 0.4) / A["apart"]) + 1):
        x = 0.2 + A["apart"] * k
        for a_, b_ in zip(marks[1:-1:2], marks[2:-1:2]):  # no anchor into a gap of the head, where the water of the pool runs through
            if a_ - 0.05 < x < b_ + 0.05:
                x = a_ - 0.05 if x < (a_ + b_) / 2 else b_ + 0.05
        bx(f"Anchor of the end glass channel {k + 1}", BELOW, "Stainless", x - r, x + r, back - A["long"], back, z - r, z + r)


# ---------------------------------------------------------------- roof framing
def ceiling_under(x, y):
    """The top of the flat ceiling below this place, if there is one: nothing of the roof comes below it"""
    return max((u + 0.08 for x0, x1, y0, y1, u in house.FLAT.values() if x0 <= x <= x1 and y0 <= y <= y1), default=None)


def seat_under(x, y, floor, low, high):
    """The top of a wall that a member of this roof is let down over, if one is here: a birdsmouth, never deeper than 80 mm"""
    for w in P.WALLS:
        s, c = (x, y) if w.way == "x" else (y, x)
        if w.floor == floor and w.a <= s <= w.b and w.lo - 0.002 <= c <= w.lo + w.t + 0.002:
            top = S.top_at(w, s)
            if 0 < top - low <= 0.08 and top < high - 0.02:
                return top
    return None


def walls_at(x, y):
    for w in P.WALLS:
        s, c = (x, y) if w.way == "x" else (y, x)
        if w.a - 0.002 <= s <= w.b + 0.002 and w.lo - 0.002 <= c <= w.lo + w.t + 0.002:
            yield w, s


def stands_above(x, y, z, floor):
    """A wall here that goes up well past z: a member ends at its face instead of running into it"""
    return any(S.top_at(w, s) > z + (0.08 if w.floor == floor else 0.006) for w, s in walls_at(x, y))  # its own walls take a birdsmouth


def parts_past_walls(s0, s1, low, at, floor):
    """The pieces of a sloping member from s0 to s1 that are left where walls go up past it: (from, to), each from face to face"""
    n = max(2, round((s1 - s0) / 0.005) + 1)
    out, run = [], []
    for k in range(n + 1):
        s = s0 + (s1 - s0) * k / (n - 1)
        if k < n and not any(stands_above(*at(s, j), low(s), floor) for j in (-1, 0, 1)):
            run.append(s)
            continue
        if run and run[-1] - run[0] > 0.12:
            out.append((run[0], run[-1]))
        run = []
    return out


def beside_walls(way, g, h, s0, s1, low):
    """Where a member that was meant at g across can lie, so that it does not run along the inside of a wall that goes up past it"""
    for w in P.WALLS:
        a, b = max(s0, w.a), min(s1, w.b)
        if w.way != way or b - a < 0.15 or not w.lo - h + 0.004 < g < w.lo + w.t + h - 0.004:
            continue
        mid = (a + b) / 2
        if S.top_at(w, mid) > low(mid) + 0.08:
            return w.lo - h if g < w.lo + w.t / 2 else w.lo + w.t + h
    return g


def notched(s0, s1, low, high, at, floor, across=None):
    """The outline of a sloping member in its own plane, as (s, z): cut back underneath where a flat ceiling lies below. low and high are
    its underside and top at s, at(s) is the place in plan. At least 60 mm of timber stays; checks.ceilings_whole reports what still hangs through"""
    n = max(2, int((s1 - s0) / 0.005) + 1)
    under = []
    for k in range(n):
        s = s0 + (s1 - s0) * k / (n - 1)
        c = ceiling_under(*at(s))
        z = low(s) if c is None else min(max(low(s), c), high(s) - 0.06)
        seat = max((q for q in (seat_under(*(across(s, k) if across else at(s)), floor, z, high(s)) for k in (-1, 0, 1)) if q is not None), default=None)
        under.append((s, z if seat is None else seat))
    keep = [under[0]]
    for a, b in zip(under[1:], under[2:]):
        p = keep[-1]
        if abs((b[1] - p[1]) * (a[0] - p[0]) - (a[1] - p[1]) * (b[0] - p[0])) > 1e-6:
            keep.append(a)
    keep.append(under[-1])
    return [*keep, (s1, high(s1)), (s0, high(s0))]


def side_at_(s, g, way):
    return (s, g) if way == "x" else (g, s)


def roof():
    faces, rafters, hips, lines = S.roof_framing()
    shutter_brackets(rafters)
    shutter_post_fixings()
    beam_saddles()
    chords, ledgers = 0, []
    for n, r in enumerate(rafters, 1):
        a, b, c = r["plane"]
        way, g = r["way"], r["at"]
        wide, deep = S.RAFTER[r["size"]]
        h = wide / 2
        g = beside_walls(way, g, h, r["s0"], r["s1"], lambda s: ((a * s + b * r["at"] + c) if way == "x" else (a * r["at"] + b * s + c)) - deep)
        z = lambda s: (a * s + b * g + c) if way == "x" else (a * g + b * s + c)
        pt = (lambda s, zz: (s, g - h, zz)) if way == "x" else (lambda s, zz: (g - h, s, zz))
        across = (0, wide, 0) if way == "x" else (wide, 0, 0)
        s0, s1 = r["s0"], r["s1"]
        name = "Truss top chord" if r["size"] == "truss" else "Rafter"
        plan_at = (lambda s_: (s_, g)) if way == "x" else (lambda s_: (g, s_))
        side_at = lambda s_, k: (s_, g + k * h) if way == "x" else (g + k * h, s_)
        for ridge in hips:  # a rafter that hangs on a ridge reaches its face
            (px, py), (qx, qy) = ridge["p"], ridge["q"]
            at_, lo_, hi_ = (px, *sorted((py, qy))) if way == "x" else (py, *sorted((px, qx)))
            if abs((px - qx) if way == "x" else (py - qy)) < 1e-6 and lo_ - 0.01 < g < hi_ + 0.01:
                s0 = at_ + 0.0225 if 0 < s0 - at_ - 0.0225 < 0.02 else s0
                s1 = at_ - 0.0225 if 0 < at_ - 0.0225 - s1 < 0.02 else s1
        parts = parts_past_walls(s0, s1, lambda s_: z(s_) - deep, side_at, S.ROOF_FLOOR[r["roof"]])
        if r["roof"] == "upper":
            parts = S.parts_past_beams(parts, lambda s_: z(s_) - deep, z, side_at)
            line = lambda s_, k, g=g, h=h, way=way: side_at_(s_, g + k * h, way)
            beam_ends(f"{name.lower()} {n}", parts, line, lambda s_: z(s_) - deep, lambda s_: z(s_) - 0.002)
        if not parts:
            continue
        longest = max(parts, key=lambda q: q[1] - q[0])
        for k, (u, v) in enumerate([longest, *(q for q in parts if q != longest)]):  # the piece past a wall hangs on a hanger at its face
            outline = notched(u, v, lambda s_: z(s_) - deep, lambda s_: z(s_) - 0.002, plan_at, S.ROOF_FLOOR[r["roof"]], side_at)
            prism(f"{name} {n}" + (f", past the wall {k}" if k else ""), ROOF, "LVL", [pt(*q_) for q_ in outline], across)
            for e, (end, inwards) in enumerate(((u, 0.03), (v, -0.03)), 1):
                if abs(end - (s0 if inwards > 0 else s1)) > 0.01:  # cut at a wall
                    q = lambda ss, zz: (ss, g + h, zz) if way == "x" else (g + h, ss, zz)
                    ss = end + inwards
                    base = max(z(ss) - deep, ceiling_under(*plan_at(ss)) or -99.0)
                    prism(
                        f"Hanger of {name.lower()} {n}, at the wall {k}.{e}",
                        ROOF,
                        "Stainless",
                        [q(ss - 0.02, base), q(ss + 0.02, base), q(ss + 0.02, z(ss) - 0.03), q(ss - 0.02, z(ss) - 0.03)],
                        (0, 0.0015, 0) if way == "x" else (0.0015, 0, 0),
                    )
        s0, s1 = longest
        under = lambda s_, want: max(want, ceiling_under(*plan_at(s_)) or want)  # a strap or a hanger starts above the ceiling too
        floor = S.ROOF_FLOOR[r["roof"]]
        for j, (s, i) in enumerate(r["supports"]):
            if not any(u - 0.12 <= s <= v + 0.12 for u, v in parts):
                continue  # this end of the rafter went with the wall
            if i is None:  # hung on the hip or ridge
                q = lambda ss, zz: (ss, g + h, zz) if way == "x" else (g + h, ss, zz)
                ss = min(max(s, s0 + 0.03), s1 - 0.03)
                prism(
                    f"Hanger of {name.lower()} {n}, {j + 1}",
                    ROOF,
                    "Stainless",
                    [q(ss - 0.02, under(ss, z(ss) - deep)), q(ss + 0.02, under(ss, z(ss) - deep)), q(ss + 0.02, z(ss) - 0.03), q(ss - 0.02, z(ss) - 0.03)],
                    (0, 0.0015, 0) if way == "x" else (0.0015, 0, 0),
                )
                continue
            if r["roof"] == "upper" and lines[i]["what"] in dict(S.eave_beams()) and not any(u <= s <= v for u, v in parts):
                continue  # cut at the flush beam: its face hangers hold it
            wall = P.WALLS[lines[i]["wall"] - 1] if lines[i]["wall"] is not None else None
            z1 = S.top_at(wall, g) if wall is not None else lines[i]["z1"] or 0
            high = z(s) - deep - z1
            if r["size"] == "truss" and wall is not None and high > 0.25:  # far above the plate: a post of the truss brings it down
                prism(
                    f"Truss post of truss top chord {n}, {j + 1}",
                    ROOF,
                    "LVL",
                    [
                        pt(s - 0.0225, z1),
                        pt(s + 0.0225, z1),
                        pt(s + 0.0225, z(s - 0.0225) - deep),
                        pt(s - 0.0225, z(s - 0.0225) - deep),
                    ],
                    across,
                )
                continue
            side = (0, 0.0015, 0) if way == "x" else (0.0015, 0, 0)
            q = lambda ss, zz: (ss, g + h, zz) if way == "x" else (g + h, ss, zz)
            prism(
                f"Strap of {name.lower()} {n}, {j + 1}",
                ROOF,
                "Stainless",
                [q(s - 0.02, under(s, z(s) - deep - 0.09)), q(s + 0.02, under(s, z(s) - deep - 0.09)), q(s + 0.02, z(s) - 0.03), q(s - 0.02, z(s) - 0.03)],
                side,
            )
            if lines[i]["kind"] == "ledger":
                ledgers.append((lines[i]["way"], lines[i]["at"], g, z(s) - deep))
        if r["size"] == "truss":  # the bottom chord: on the plates, over the flat ceiling, with struts up to the top chord
            walls_ = [(s_, P.WALLS[lines[i]["wall"] - 1]) for s_, i in r["supports"] if i is not None and lines[i]["wall"] is not None]
            zc = max([S.top_of(floor) - 0.018, *(S.top_at(w, g) for _, w in walls_ if S.top_at(w, g) < S.top_of(floor) + 0.02)])
            under = lambda s_: z(s_) - deep
            inner = [s0 + 0.05 + 0.02 * k for k in range(int((s1 - s0 - 0.1) / 0.02) + 1)]
            over = [s_ for s_ in inner if under(s_) > zc + 0.02 and S.flat_ceiling(*((s_, g) if way == "x" else (g, s_)), floor)]
            if len(over) > 20:
                c0, c1 = over[0], over[-1]
                reach = [s_ for s_, _ in walls_ if c0 - 0.9 < s_ < c0 or c1 < s_ < c1 + 0.9]
                c0, c1 = min([c0, *(v for v in reach if under(v) > zc + 0.02)]), max([c1, *(v for v in reach if under(v) > zc + 0.02)])
                top = [(s_, min(zc + 0.09, under(s_))) for s_ in [c0 + (c1 - c0) * k / 40 for k in range(41)]]
                prism(f"Truss bottom chord {n}", ROOF, "LVL", [pt(c0, zc), pt(c1, zc), *(pt(*q_) for q_ in reversed(top))], across)
                chords += 1
                k = math.ceil((c1 - c0) / 1.8)
                posts = [c0 + (c1 - c0) * j / k for j in range(1, k)]
                # an end that no wall carries hangs from the top chord
                posts += [e + d for e, d in ((c0, 0.03), (c1, -0.03)) if not any(abs(v - e) < 0.15 for v, _ in walls_)]
                for j, s_ in enumerate(posts, 1):
                    head = under(s_) - abs(a + b) * 0.0225
                    if head - zc - 0.09 > 0.08:
                        prism(
                            f"Truss strut {n}.{j}",
                            ROOF,
                            "LVL",
                            [pt(s_ - 0.0225, zc + 0.09), pt(s_ + 0.0225, zc + 0.09), pt(s_ + 0.0225, head), pt(s_ - 0.0225, head)],
                            across,
                        )
    for k, (way, at, g, zz) in enumerate(ledgers, 1):  # a ledger bolted to the wall of the upper room, stepping up with the roof
        lo, hi = at - 0.0225, at + 0.0225
        box_ = (g - 0.3, g + 0.3, lo, hi) if way == "x" else (lo, hi, g - 0.3, g + 0.3)
        bx(f"Ledger {k}", ROOF, "LVL", *box_, zz - 0.19, zz)
    for k, hip in enumerate(hips, 1):
        a, b, c = hip["plane"]
        p, q = hip["p"], hip["q"]
        L = math.dist(p, q)
        roof_ = P.ROOFS[hip["roof"]]  # an eave is also where a roof is cut off beside the court
        rim = box(*(roof_.rect[i] for i in (0, 2, 1, 3))).intersection(box(*(roof_.clip[i] for i in (0, 2, 1, 3)))).exterior
        short = lambda e, o: tuple(e[i] + (o[i] - e[i]) * 0.15 / L for i in range(2)) if rim.distance(Point(e)) < 0.03 else e
        p, q = short(p, q), short(q, p)  # an eave end stops behind the fascia boards
        L = math.dist(p, q)
        ux, uy = -(q[1] - p[1]) / L * 0.0225, (q[0] - p[0]) / L * 0.0225
        zp, zq = a * p[0] + b * p[1] + c - 0.012, a * q[0] + b * q[1] + c - 0.012
        at = lambda t: (p[0] + (q[0] - p[0]) * t / L, p[1] + (q[1] - p[1]) * t / L)
        zt = lambda t: zp + (zq - zp) * t / L
        side = lambda t, k: (at(t)[0] + k * ux, at(t)[1] + k * uy)
        parts = parts_past_walls(0.0, L, lambda t: zt(t) - 0.24, side, S.ROOF_FLOOR[hip["roof"]])
        if hip["roof"] == "upper":
            parts = S.parts_past_beams(parts, lambda t: zt(t) - 0.24, zt, side)
            line = lambda t, k, at=at, ux=ux, uy=uy: (at(t)[0] + k * ux, at(t)[1] + k * uy)
            beam_ends(f"hip {k}", parts, line, lambda t: zt(t) - 0.24, zt)
        for j, (t0, t1) in enumerate(parts):
            outline = notched(t0, t1, lambda t: zt(t) - 0.24, zt, at, S.ROOF_FLOOR[hip["roof"]], side)
            pts = [(at(t)[0] - ux, at(t)[1] - uy, zz) for t, zz in outline]
            prism(f"Hip or ridge {k}" + (f", past the wall {j}" if j else ""), ROOF, "LVL", pts, (2 * ux, 2 * uy, 0))
    bw, bd = S.BATTEN
    n = 0
    for f, (roof_, k, region, (a, b, c)) in enumerate(faces):
        inner = region.buffer(-0.03, join_style=2)
        x0, y0, x1, y1 = region.bounds
        along_x = abs(a) < 1e-9  # battens lie across the rafters
        lo, hi = (y0, y1) if along_x else (x0, x1)
        step = S.BATTEN_S / math.hypot(1, P.SLOPE)
        g = lo + 0.12
        while g < hi - 0.05:
            seg = LineString([(x0 - 1, g), (x1 + 1, g)]) if along_x else LineString([(g, y0 - 1), (g, y1 + 1)])
            cut = inner.intersection(seg)
            for part in getattr(cut, "geoms", [cut]):
                if part.is_empty or part.length < 0.2 or part.geom_type != "LineString":
                    continue
                pts = [q[0 if along_x else 1] for q in part.coords]
                s0, s1 = min(pts), max(pts)
                at = lambda s_, k: (s_, g + k * bw / 2) if along_x else (g + k * bw / 2, s_)
                for s0, s1 in parts_past_walls(s0, s1, lambda s_: (b * g + c) if along_x else (a * g + c), at, S.ROOF_FLOOR[roof_]):
                    n += 1
                    z = lambda gg: (b * gg + c) if along_x else (a * gg + c)
                    face = [(g - bw / 2, z(g - bw / 2)), (g + bw / 2, z(g + bw / 2)), (g + bw / 2, z(g + bw / 2) + bd), (g - bw / 2, z(g - bw / 2) + bd)]
                    pt = (lambda gg, zz: (s0, gg, zz)) if along_x else (lambda gg, zz: (gg, s0, zz))
                    prism(f"Batten {n}", ROOF, "LVL", [pt(gg, zz) for gg, zz in face], (s1 - s0, 0, 0) if along_x else (0, s1 - s0, 0))
            g += step


def shutter_brackets(rafters):
    """The beam over the shutters of the parents is held sideways by every rafter above it: a stainless angle at each"""
    for k, r in enumerate((r for r in rafters if r["roof"] == "parents" and r["way"] == "y" and 2.05 < r["at"] < 6.55 and r["s1"] > 40.2), 1):
        a, b, c = r["plane"]
        wide, deep = S.RAFTER[r["size"]]
        under = a * r["at"] + b * 40.26 + c - deep
        x = r["at"] + wide / 2
        bx(f"Bracket of the shutter beam {k}", FRAME, "Stainless", x, x + 0.004, 40.232, 40.268, under - 0.07, under + 0.06)


def gate_roof():
    """The frame of the small hipped roof over the pedestrian gate: a ledger bolted to each pier, pairs of rafters with a tie, straps"""
    x0, x1, y0, y1 = P.GATE
    over = lambda x, y: 2.42 + P.SLOPE * max(0.0, min(x - x0, x1 - x, y - y0, y1 - y))  # the underside of the sheet
    left, right = S.gate_piers()
    g0, g1 = left + S.GATE_PIER_W / 2, right - S.GATE_PIER_W / 2  # the inner faces of the piers
    under = min(over(g0, 1.6), over(g1, 1.6)) - 0.09  # the underside of a rafter where it bears
    for side, a, x in (("left", g0, left), ("right", g1 - 0.045, right)):
        bx(f"Ledger of the gate roof, {side}", FRAME, "LVL", a, a + 0.045, 0.90, 2.30, under - 0.09, under)
        for k, y in enumerate((1.05, 1.60, 2.15), 1):
            bx(f"Anchor of the gate roof, {side} {k}", FRAME, "Stainless", min(a, x), max(a + 0.045, x), y - 0.006, y + 0.006, under - 0.05, under - 0.038)
    for k, y in enumerate((1.05, 1.60, 2.15), 1):
        half = min(y - y0, y1 - y)  # beyond this from the sides the roof runs level along x
        marks = sorted({g0, g1, (x0 + x1) / 2, *(m for m in (x0 + half, x1 - half) if g0 < m < g1)})
        for n, (a, b) in enumerate(zip(marks, marks[1:]), 1):
            prism(
                f"Gate roof rafter {k}.{n}",
                FRAME,
                "LVL",
                [(a, y - 0.0225, over(a, y) - 0.09), (b, y - 0.0225, over(b, y) - 0.09), (b, y - 0.0225, over(b, y)), (a, y - 0.0225, over(a, y))],
                (0, 0.045, 0),
            )
        bx(f"Gate roof tie {k}", FRAME, "LVL", g0 + 0.045, g1 - 0.045, y - 0.0225, y + 0.0225, under - 0.09, under)
        mid = (x0 + x1) / 2
        bx(f"Gate roof king post {k}", FRAME, "LVL", mid - 0.022, mid + 0.022, y - 0.0225, y + 0.0225, under, over(mid, y) - 0.09)
        for side, a in (("left", g0), ("right", g1 - 0.045)):
            bx(f"Gate roof strap {k}, {side}", FRAME, "Stainless", a, a + 0.045, y + 0.0225, y + 0.0245, under - 0.08, over(a, y) - 0.02)


def build(use="adults"):
    below()
    frame()
    gate_roof()
    roof()
