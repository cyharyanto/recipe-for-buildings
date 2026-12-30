#!/usr/bin/env python3
"""Does life work in the finished model?

  python3 living_checks.py MODEL.json              every check, with what it measured and what it must be
  python3 living_checks.py MODEL.json --planted    does each check notice a fault that somebody could make?
  python3 living_checks.py MODEL.json --only privacy,carry

The model is read once into cells of 5 cm, with the reader and the maps of walk.py, and every check asks the cells. Lines, floors and rooms are
taken from plan.py only to know where to look. What is measured is what the solids show.

A finding has one of three ends: the house changes, the check looks more closely, or somebody accepts it. An accepted finding stands in ACCEPTED with
the worst measure that is accepted, the reason and who decided. It is printed every time and fails again when it gets worse, or when what its reason
rests on is no longer in the model. No limit is moved to make a finding pass.

Limits: "own" is our judgement, "memory" is a rule or handbook quoted from memory and not looked up (the standards file calls this "assumed").
Plants, curtains and whatever is not in the model do not count, neither for nor against.
"""

import concurrent.futures
import json
import math
import os
import re
import sys

import numpy as np
import plan as P
import walk
from scipy import ndimage, signal

C, NX, NY, SOUTH = walk.C, walk.NX, walk.NY, walk.SOUTH
Z0, NZ = -4.0, 200  # the cells reach from 4 m below the street to 6 m above it
CLEAR = ("Glass", "Water", "Pool water", "Falling water", "Mesh")  # a fly screen is seen through
SHUT = ("Shutter", "Sliding screen", "Side screen", "Gate", "Front door")  # things that somebody opens: gone when they stand open
LOOSE = ("Dining chair", "Chair ", "Seat on the balcony", "Low table", "Car", "Bin")  # carried aside when something large comes in
BEDROOMS = ("Parents", "Grandparents", "Suite 1", "Suite 2", "Guests", "Helper", "Upper room")
BATH_OF = {
    "Parents' bath, dressing": "Parents",
    "Grandparents' bath": "Grandparents",
    "Bath 1": "Suite 1",
    "Bath 2": "Suite 2",
    "Guests' bath": "Guests",
    "Helper's bath": "Helper",
    "Upper bath": "Upper room",
}


# ---------------------------------------------------------------- the model, once
class House:
    def __init__(s, file=None):
        if file is None:
            return
        data = json.load(open(file, encoding="ascii"))
        cell, body, z0, z1, looks = walk_solid_parts(file, (), None)
        s.cell, s.body, s.z0, s.z1, s.looks = cell, body, z0, z1, list(looks)
        comps = {c["name"]: c for c in data["components"]}
        s.things, s.parts, s.cache = [], [], {}
        for p in data["parts"]:
            q = np.array([np.add(a, v) for a in p["outline"] for v in ((0, 0, 0), p["vec"])], float)
            s.parts.append(dict(name=p["name"], tag=p["tag"], mat=p["material"], lo=q.min(0), hi=q.max(0)))
        for i in data["instances"]:
            q = np.array([np.add(a, v) for b in comps[i["comp"]]["body"] for a in b["outline"] for v in ((0, 0, 0), b["vec"])], float)
            if not len(q):
                continue
            M = np.array(i["M"], float)
            w = q @ M[:3, :3].T + M[:3, 3]
            s.things.append(dict(name=i["name"], comp=i["comp"], tag=i["tag"], M=M, a=q.min(0), b=q.max(0), lo=w.min(0), hi=w.max(0)))

    def copy(s):
        h = House()
        h.cell, h.body, h.z0, h.z1, h.looks = s.cell, s.body, s.z0, s.z1, list(s.looks)
        h.things, h.parts, h.cache = list(s.things), list(s.parts), {}
        return h

    # ---- faults: change one thing
    def without(s, *starts):
        h = s.copy()
        gone = np.array([n.startswith(starts) for n, _, _ in s.looks])
        if not gone.any():
            raise SystemExit(f"living_checks.py: the planted fault finds nothing called {starts}")
        keep = ~gone[s.body]
        h.cell, h.body, h.z0, h.z1 = s.cell[keep], s.body[keep], s.z0[keep], s.z1[keep]
        h.things = [t for t in s.things if not t["name"].startswith(starts)]
        h.parts = [t for t in s.parts if not t["name"].startswith(starts)]
        return h

    def add(s, name, x0, x1, y0, y1, z0, z1, mat="Timber", tag="09 Things", comp=None):
        h = s.copy()
        i = np.arange(max(0, int(x0 / C)), min(NX, math.ceil(x1 / C)))
        j = np.arange(max(0, int((y0 - SOUTH) / C)), min(NY, math.ceil((y1 - SOUTH) / C)))
        cells = (i[:, None] * NY + j[None, :]).ravel()
        h.looks.append((name, mat, tag))
        h.cell, h.body = np.r_[s.cell, cells], np.r_[s.body, np.full(len(cells), len(h.looks) - 1)]
        h.z0, h.z1 = np.r_[s.z0, np.full(len(cells), z0)], np.r_[s.z1, np.full(len(cells), z1)]
        o = np.lexsort((h.z0, h.cell))
        h.cell, h.body, h.z0, h.z1 = h.cell[o], h.body[o], h.z0[o], h.z1[o]
        lo, hi = np.array([x0, y0, z0]), np.array([x1, y1, z1])
        h.parts.append(dict(name=name, tag=tag, mat=mat, lo=lo, hi=hi))
        if comp:
            M = np.eye(4)
            M[:3, 3] = lo
            h.things.append(dict(name=name, comp=comp, tag=tag, M=M, a=np.zeros(3), b=hi - lo, lo=lo, hi=hi))
        return h

    # ---- the cells
    def grid(s):
        """Which body fills each cell of 5 cm (its number + 1; 0 is air). Where two fill one, the opaque one stays"""
        if "grid" not in s.cache:
            G = np.zeros(NX * NY * NZ, np.int16)
            k0 = np.clip(np.round((s.z0 - Z0) / C).astype(int), 0, NZ - 1)
            k1 = np.clip(np.maximum(np.round((s.z1 - Z0) / C).astype(int), k0 + 1), 0, NZ)
            n = np.maximum(k1 - k0, 0)
            solid = np.array([m not in CLEAR for _, m, _ in s.looks])[s.body]
            for pick in (~solid, solid):
                c, m, lo, b = s.cell[pick], n[pick], k0[pick], s.body[pick]
                at = np.repeat(c * NZ + lo - np.r_[0, np.cumsum(m)[:-1]], m) + np.arange(m.sum())
                G[at] = np.repeat(b + 1, m)
            s.cache["grid"] = G.reshape(NX, NY, NZ)
        return s.cache["grid"]

    def lut(s, clear=(), hide=()):
        """Which bodies stop a look: not the materials in `clear`, not the bodies whose names begin as in `hide`"""
        return np.r_[False, np.array([m not in clear and not (hide and n.startswith(hide)) for n, m, _ in s.looks])]

    def map(
        s, upper=False, opened=("Front door", "Gate leaf", "Gate for cars", "Gate to the water", "Sliding screen", "Door of the room", "Shower door"), tall=1.90
    ):
        """Ground and headroom of walk.py: Z, H, wet, W"""
        key = ("map", upper, opened, tall)
        if key not in s.cache:
            walk.solid_parts = lambda file, opened_=(), change=None: s.filtered(opened_)
            s.cache[key] = walk.columns(None, opened=opened, tall=tall, upper=upper)[:4]
        return s.cache[key]

    def filtered(s, opened):
        if not opened:
            return s.cell, s.body, s.z0, s.z1, s.looks
        keep = ~np.array([n.startswith(opened) for n, _, _ in s.looks])[s.body]
        return s.cell[keep], s.body[keep], s.z0[keep], s.z1[keep], s.looks


walk_solid_parts = walk.solid_parts


def cast(G, stop, a, b, step=0.035, start=0.0):
    """Rays from a to b. Returns how far each goes before a body of `stop` (inf: it arrives) and which body. Outside the cells is air"""
    a, b = np.atleast_2d(a).astype(float), np.atleast_2d(b).astype(float)
    a, b = np.broadcast_arrays(a, b)
    d = b - a
    L = np.linalg.norm(d, axis=1)
    d = d / np.maximum(L, 1e-9)[:, None]
    far, who = np.full(len(a), np.inf), np.zeros(len(a), int)
    live = np.arange(len(a))
    t0 = start
    while len(live):
        t = t0 + step * np.arange(40)
        p = a[live, None, :] + d[live, None, :] * t[None, :, None]
        i = np.floor(p[..., 0] / C).astype(int)
        j = np.floor((p[..., 1] - SOUTH) / C).astype(int)
        k = np.floor((p[..., 2] - Z0) / C).astype(int)
        inside = (i >= 0) & (i < NX) & (j >= 0) & (j < NY) & (k >= 0) & (k < NZ) & (t[None, :] < L[live, None])
        v = np.zeros(i.shape, int)
        v[inside] = G[i[inside], j[inside], k[inside]]
        hit = stop[v]
        got = hit.any(1)
        first = hit.argmax(1)
        far[live[got]] = t[first[got]]
        who[live[got]] = v[np.nonzero(got)[0], first[got]]
        t0 += step * 40
        live = live[~got & (L[live] > t0)]
    return far, who - 1


def room_of(x, y, z=None):
    for n, (x0, x1, y0, y1, f) in P.ROOMS.items():
        if x0 - 0.05 <= x <= x1 + 0.05 and y0 - 0.05 <= y <= y1 + 0.05 and (z is None or f - 0.3 <= z < f + 2.6):
            return n
    return None


def middle(t):
    return (t["lo"] + t["hi"]) / 2


def beds(h):
    """Every place where somebody sleeps: (name, the thing, room, floor, pillows)"""
    out = []
    for t in h.things:
        if not t["comp"].startswith(("Bed ", "Bunk")) and not t["name"].startswith(("Sofa bed", "Sofa bed of the apartment")):
            continue
        m = middle(t)
        room = room_of(m[0], m[1], t["lo"][2] + 0.1)
        if not room:
            continue
        floor = P.ROOMS[room][4]
        if t["comp"].startswith("Bed "):
            w = t["b"][0] - t["a"][0]
            xs = [w / 2] if w < 1.4 else [w * 0.28, w * 0.72]
            pillows = [(t["M"] @ np.array([t["a"][0] + x, t["b"][1] - 0.35, floor - t["M"][2, 3] + 0.80, 1]))[:3] for x in xs]
        else:
            pillows = [np.array([m[0], m[1], t["hi"][2] + 0.1])]
        out.append((t["name"], t, room, floor, pillows))
    return out


def of_kind(h, *starts):
    return [t for t in h.things if t["name"].startswith(starts)]


# ---------------------------------------------------------------- what a check says
class Say:
    def __init__(s):
        s.rows = []

    def __call__(s, what, value, ok, must="", got=None):
        """got: the measure as a number, where an accepted finding is bounded by it"""
        s.rows.append((what, value, bool(ok), must, None if got is None else float(got)))


CHECKS = {}


def check(key, title, must, why, source):
    def take(f):
        CHECKS[key] = dict(f=f, title=title, must=must, why=why, source=source, faults=[])
        return f

    return take


def fault(key, what):
    def take(f):
        CHECKS[key]["faults"].append((what, f))
        return f

    return take


# ---------------------------------------------------------------- moving large things
def footprint(L, W, deg):
    n = int(math.hypot(L, W) / 2 / C) + 1
    x, y = np.meshgrid(np.arange(-n, n + 1) * C, np.arange(-n, n + 1) * C, indexing="ij")
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return ((abs(x * c + y * s) <= L / 2 - 0.02) & (abs(-x * s + y * c) <= W / 2 - 0.02)).astype(np.float32)  # never larger than the thing: 5 cm cells


def blocked_for_moving(Z, wet):
    bad = np.isnan(Z) | wet
    for i, j in ((1, 0), (0, 1), (-1, 0), (0, -1)):  # an edge that is higher than a step is a wall
        with np.errstate(invalid="ignore"):
            bad |= np.abs(walk.shifted(Z, i, j, np.nan) - Z) > 0.22
    return bad


def carried(Z, wet, L, W, start, goal, turns=8):
    """Does a rectangle L x W, turned as one likes, get from `start` to anywhere with its middle in `goal` (a mask)? Also how near it comes"""
    bad = blocked_for_moving(Z, wet).astype(np.float32)
    free = np.stack([signal.fftconvolve(bad, footprint(L, W, k * 180 / turns), mode="same") < 0.5 for k in range(turns)])
    lab, n = ndimage.label(free)
    root = list(range(n + 1))

    def find(a):
        while root[a] != a:
            root[a] = root[root[a]]
            a = root[a]
        return a

    both = (lab[0] > 0) & (lab[-1] > 0)  # turning past 180 degrees is turning on
    for a, b in set(zip(lab[0][both].tolist(), lab[-1][both].tolist())):
        root[find(a)] = find(b)
    i, j = walk.cell(*start)
    home = {find(v) for v in np.unique(lab[:, i - 6 : i + 7, j - 6 : j + 7]) if v}
    reached = np.isin(lab, [v for v in range(1, n + 1) if find(v) in home])
    any_ = reached.any(0)
    if (any_ & goal).any():
        return True, 0.0
    if not any_.any():
        return False, None
    a, b = np.nonzero(any_)
    g, k = np.nonzero(goal)
    gx, gy = walk.where(g.mean(), k.mean())
    x, y = walk.where(a, b)
    best = int(np.argmin((x - gx) ** 2 + (y - gy) ** 2))
    return False, (round(float(x[best]), 1), round(float(y[best]), 1))


def mask(x0, x1, y0, y1):
    out = np.zeros((NX, NY), bool)
    i, j = walk.cell(x0, y0)
    k, m = walk.cell(x1, y1)
    out[max(i, 0) : k + 1, max(j, 0) : m + 1] = True
    return out


def room_mask(room):
    x0, x1, y0, y1, _ = P.ROOMS[room]
    return mask(x0, x1, y0, y1)


DRIVE = (sum(P.CAR_GATE) / 2, -0.6)
ABOVE = ("Upper room", "Upper hall", "Upper bath", "Balcony")


@check(
    "carry",
    "Large things get in, and out again, from the drive to their place",
    "the footprint of the thing with its carriers passes, turned as one likes; door leaves and sliding panes lifted out, loose chairs, low tables and cars aside",
    "a bed, a fridge, a machine is replaced many times in 50 years",
    "footprints: own, from shop sizes plus 0.2 m for hands or a trolley. Tilting over a rail or through a window is not tried",
)
def carry(h, say):
    out = ("Front door", "Gate", "Sliding screen", "Door", "Glass door", "Fly screen", *LOOSE)
    parts = {} if getattr(h, "whole", False) else P.IN_PARTS  # what comes in parts is tried in its parts (plan.CARRIED_IN)
    sofa, sofa_how = (2.3 / parts.get("sofa", 1) + 0.30, f"sofa of 2.3 m in {parts['sofa']} parts") if parts.get("sofa") else (2.60, "sofa of 2.3 m")
    n = parts.get("table_top", 1)
    top, top_how = 3.0 / n + 0.35, f"top of the long table, {3.0 / n:.1f} m on its edge" + (f", one of {n}" if n > 1 else "")
    fridge = (1.30, 0.65, ", doors off") if parts.get("fridge_doors_off") else (1.30, 0.75, "")
    jobs = []
    for name, t, room, _, _ in beds(h):
        if t["comp"].startswith("Bed "):
            w = t["b"][0] - t["a"][0] - 0.1
            jobs.append((f"mattress {w * 100:.0f} x 203 on its edge, two carry it, to {room}", 2.45, 0.45, room, (name,), None))
    for t in h.things:
        m = middle(t)
        if t["name"] in ("Tall cupboards", "Second kitchen row"):
            where = (m[0] + 0.3, m[0] + 1.4, t["lo"][1] - 0.3, t["hi"][1] + 0.3)
            jobs.append((f"fridge on a trolley to {t['name']}{fridge[2]}", *fridge[:2], None, (t["name"],), mask(*where)))
    jobs += [
        ("washing machine on a trolley to the laundry", 1.10, 0.70, "Laundry, technical", ("Laundry row",), None),
        (f"{sofa_how} to the living room", sofa, 0.95, "Living", ("Sofa of the family", "Sofa beside"), None),
        (f"{sofa_how} to the reception", sofa, 0.95, "Reception", ("Sofa of the guests", "Armchair"), None),
        (f"{top_how}, to the dining place", top, 0.45, "Dining, half outside", ("Dining table",), None),
        ("sofa bed of 2.0 m up the stair to the upper room", 2.30, 0.85, "Upper room", ("Sofa bed of the upper", "Bed of the upper"), None),
        ("battery module on a trolley to the room for the machines", 1.10, 0.65, None, ("Battery",), mask(2.1, 4.25, 6.6, 8.4)),
        ("hot water cylinder of 315 l to the one before the laundry", 1.20, 0.70, None, ("Heat pump for hot water, front",), mask(4.4, 6.4, 6.6, 8.4)),
        ("hot water cylinder of 315 l to the one at the side way", 1.20, 0.70, None, ("Heat pump for hot water, back",), mask(0.2, 2.0, 31.0, 33.2)),
        ("outdoor unit for the cooling to its place", 1.35, 0.55, None, ("Outdoor unit",), mask(4.4, 7.4, 5.7, 7.6)),
    ]
    for what, L, W, room, gone, goal in jobs:
        Z, _, wet, _ = h.map(upper=room in ABOVE, opened=out + gone, tall=1.90)
        goal = room_mask(room) if goal is None else goal
        ok, near = carried(Z, wet, L, W, DRIVE, goal)
        smaller = ""
        if not ok:
            for a, b in ((2.3, 0.8), (2.0, 0.8), (1.6, 0.8), (1.2, 0.6)):
                if a < L and carried(Z, wet, a, b, DRIVE, goal)[0]:
                    smaller = f"; the largest tried that gets there: {a} x {b} m"
                    break
        say(what, "gets there" if ok else f"stops at {near}{smaller}", ok, f"passes with {L:.2f} x {W:.2f} m")


@fault("carry", "a post is set in the gap of the car gate and one in the path, so that nothing wide gets in")
def _(h):
    return h.add("Planted bar", 0.0, 20.0, 9.3, 9.45, -1.0, 4.0, tag="05 Posts and beams").add("Planted bar 2", 6.62, 10.9, 14.3, 14.45, 0.0, 4.0)


@fault("carry", "the sofas and the table top come whole")
def _(h):
    h = h.copy()
    h.whole = True
    return h


@check(
    "stretcher",
    "Somebody ill at night: a stretcher reaches every bed from the drive",
    "a stretcher of 2.10 x 0.60 m comes beside the bed, door leaves lifted off, sliding glass as drawn (half open), furniture where it stands, chairs aside",
    "two people with a patient cannot lift over furniture, and the night is when it happens",
    "size of an ambulance stretcher: memory (about 2.0 x 0.6 m). Turning with bearers may need more: ask the ambulance service",
)
def stretcher(h, say):
    out = ("Front door", "Gate", "Sliding screen", "Door", "Dining chair", "Chair ", "Car", "Fly screen")
    for name, t, room, _, _ in beds(h):
        near = mask(t["lo"][0] - 0.75, t["hi"][0] + 0.75, t["lo"][1] - 0.75, t["hi"][1] + 0.75) & room_mask(room)

        def go(extra, wide=0.60, out=out, room=room, near=near):
            Z, _, wet, _ = h.map(upper=room in ABOVE, opened=out + extra, tall=1.80)
            return carried(Z, wet, 2.10, wide, DRIVE, near, turns=16)

        lifted = ("Glass door",) if name in P.LIFTED_FOR and not go(())[0] else ()
        ok, got = go(lifted)
        widest = max((w for w in (0.60, 0.70, 0.80, 0.90) if ok and go(lifted, w)[0]), default=None)
        how = "" if not lifted else " with the sliding pane of its glass door lifted out"
        more = "" if ok else "; gets there only with sliding panes lifted out" if go(("Glass door",))[0] else "; not even with the panes out"
        value = f"gets beside it{how}; a stretcher up to {widest:.2f} m wide passes" if ok else f"stops at {got}{more}"
        say(f"to {name} ({room})", value, ok and not lifted, "within 0.75 m of the bed, through the glass as it slides")


@fault("stretcher", "a cupboard narrows the way into the parents' room")
def _(h):
    return h.add("Planted cupboard", 2.0, 6.62, 34.3, 34.45, -1.3, 1.0).add("Planted cupboard 2", 6.45, 6.62, 35.0, 39.4, -1.3, 1.0)


# ---------------------------------------------------------------- the grandparents, later
def open_disc(h, room, r):
    """Is there a circle of radius r on the floor of this room that a wheelchair turns in? Where, or the widest there is"""
    Z, H, wet, _ = h.map(upper=room in ABOVE, opened=("Front door", "Gate", "Sliding screen", "Door of the room", "Dining chair", "Chair "))
    floor = P.ROOMS[room][4]
    with np.errstate(invalid="ignore"):
        ok = (abs(Z - floor) < 0.06) & ~wet & room_mask(room)
    d = ndimage.distance_transform_edt(ok) * C
    i, j = np.unravel_index(int(np.argmax(d)), d.shape)
    return 2 * float(d[i, j]), tuple(round(float(v), 2) for v in walk.where(i, j))


@check(
    "turn",
    "A wheelchair turns where the grandparents live",
    "a free circle of 1.50 m on the floor",
    "one of them walks with a frame and may sit in a chair later, and nobody rebuilds a bathroom then",
    "memory: AS 1428 and the higher levels of Livable Housing ask about 1.5 m; not asked by law for a house",
)
def turn(h, say):
    for room in ("Grandparents", "Grandparents' bath", "Entrance", "Reception", "Kitchen", "Living", "Dining, half outside"):
        d, at = open_disc(h, room, 0.75)
        say(room, f"circle of {d:.2f} m at {at}", d >= 1.5 - 0.051, "at least 1.50 m", got=d)
    # how wide the way is at its narrowest, on one level, doors as they are drawn; a wheelchair is 0.70 m wide (memory), 0.80 with the hands (own)
    Z, _, wet, _ = h.map(opened=("Dining chair", "Chair ", "Stool"))
    with np.errstate(invalid="ignore"):
        flat = (np.abs(Z - P.D) < 0.04) & ~wet & (room_mask("Kitchen") | room_mask("Living"))
    (_, a_), (_, b_) = open_disc(h, "Kitchen", 0.75), open_disc(h, "Living", 0.75)
    room_left = ndimage.distance_transform_edt(flat) * C
    wide = 0.0
    for r in np.arange(0.25, 0.76, 0.025):
        lab, _ = ndimage.label(room_left >= r - 0.001)  # the cells measure in steps: 0.40 is not less than 0.40
        if not lab[walk.cell(*a_)] or lab[walk.cell(*a_)] != lab[walk.cell(*b_)]:
            break
        wide = 2 * r
    edge = P.ROOMS["Living"][2]
    doors = [t["name"] for t in h.things if t["comp"].startswith(("Door ", "Sliding")) and abs(middle(t)[1] - edge) < 0.3 and P.W2 < middle(t)[0] < P.E0]
    value = f"no step; {'no door' if not doors else 'through ' + doors[0]}; {wide:.2f} m wide at the narrowest" if wide else "no level way"
    say("from the kitchen to where one turns in the living room", value, wide >= 0.8 - 0.001 and not doors, "a level way of 0.80 m, no door")


@fault("turn", "a chest is set in the middle of the grandparents' room")
def _(h):
    out = h
    for k, (x, y) in enumerate(((11.7, 25.5), (13.0, 25.5), (14.2, 25.5), (11.7, 27.4), (14.2, 27.4), (14.2, 26.4))):
        out = out.add(f"Planted chest {k}", x - 0.25, x + 0.25, y - 0.25, y + 0.25, P.M, P.M + 0.6)
    return out


def clear_from(h, box, axis, sign, z0, z1, hide=(), reach=4.0, off=0.03):
    """How far it is free from one face of a box, over the middle 80 % of the face, between two heights"""
    lo, hi = box
    other = 1 - axis
    span = np.arange(lo[other] + 0.1 * (hi[other] - lo[other]) + 0.01, hi[other] - 0.1 * (hi[other] - lo[other]), 0.08)
    pts = np.array([(s, z) for s in span for z in np.arange(z0, z1, 0.08)])
    a = np.zeros((len(pts), 3))
    a[:, axis] = (hi[axis] if sign > 0 else lo[axis]) + sign * off
    a[:, other], a[:, 2] = pts[:, 0], pts[:, 1]
    b = a.copy()
    b[:, axis] += sign * reach
    far, who = cast(h.grid(), h.lut(hide=hide), a, b, step=0.025)
    k = int(np.argmin(far))
    return min(float(far[k]) + off, reach), h.looks[who[k]][0] if np.isfinite(far[k]) else ""


@check(
    "beside",
    "Room beside the beds, and beside the pan of the grandparents",
    "grandparents' bed: 1.00 m on one side and 0.90 m at the foot; every double bed: 0.60 m on both sides; their WC: 0.90 m free on one side",
    "to get up with a frame, to move across from a chair, to be helped by a second person",
    "memory: Livable Housing gold level and AS 1428 transfer spaces, rounded down; 0.60 m beside a bed: own",
)
def beside(h, say):
    hide = ("Door", "Sliding screen", "Socket", "Light", "Switch", "Data", "Isolator", "Conduit", "Chair ")
    for name, t, _, floor, _ in beds(h):
        if not t["comp"].startswith("Bed "):
            continue
        M = t["M"]
        axis = int(np.argmax(np.abs(M[:2, 0])))  # across the bed
        along = 1 - axis
        head = 1 if M[along, 1] > 0 else -1
        box = [t["lo"].copy(), t["hi"].copy()]
        lower = [box[0].copy(), box[1].copy()]  # one gets in and out at the lower two thirds
        lower[0 if head > 0 else 1][along] += 0 if head > 0 else 0
        if head > 0:
            lower[1][along] = box[0][along] + 1.4
        else:
            lower[0][along] = box[1][along] - 1.4
        sides = [clear_from(h, lower, axis, s, floor + 0.15, floor + 1.0, hide) for s in (-1, 1)]
        foot = clear_from(h, box, along, -head, floor + 0.15, floor + 1.0, hide)
        double = t["b"][0] - t["a"][0] > 1.4
        text = f"sides {sides[0][0]:.2f} ({sides[0][1]}) and {sides[1][0]:.2f} ({sides[1][1]}), foot {foot[0]:.2f}"
        if "grandparents" in name:
            say(name, text, max(sides[0][0], sides[1][0]) >= 1.0 and foot[0] >= 0.9 and min(sides[0][0], sides[1][0]) >= 0.6, "1.00 one side, 0.90 foot")
        elif double:
            say(name, text, min(sides[0][0], sides[1][0]) >= 0.6, "0.60 both sides")
    # a rail that folds up is put up, with the paper under it, while somebody moves across; a rail that does not fold stays in the way
    folded = tuple(n for t in h.things if t["comp"].startswith("Fold-down rail") for n in (t["name"], "Paper holder of the grandparents"))
    for t in of_kind(h, "Toilet of the grandparents"):
        axis = int(np.argmax(np.abs(t["M"][:2, 0])))
        sides = [clear_from(h, (t["lo"], t["hi"]), axis, s, t["lo"][2] + 0.1, t["lo"][2] + 0.9, hide + folded) for s in (-1, 1)]
        say(
            "toilet of the grandparents, room to move across from a wheelchair",
            f"{sides[0][0]:.2f} m ({sides[0][1]}) and {sides[1][0]:.2f} m ({sides[1][1]})",
            max(sides[0][0], sides[1][0]) >= 0.9,
            "0.90 m on one side",
        )


@fault("beside", "a chair of drawers is put beside the bed of the parents")
def _(h):
    return h.add("Planted drawers", 4.95, 5.4, 35.3, 36.2, -1.3, -0.5)


def inner_face(t, axis, sign):
    """The face of the wall on the side where one stands. A louvre in a thick wall sits at its weather face, so its own face is not the wall's"""
    m, other = middle(t), 1 - axis
    for w in P.WALLS:
        if w.way != "yx"[axis] or abs(w.floor - t["lo"][2]) > 2.6 or not (w.a - 0.05 <= m[other] <= w.b + 0.05):
            continue
        if w.lo - 0.05 <= m[axis] <= w.lo + w.t + 0.05:
            return w.lo + w.t if sign > 0 else w.lo
    return (t["hi"] if sign > 0 else t["lo"])[axis] + sign * 0.07


def winder_of(h, t, axis, face):
    """The winder that works this louvre: on the same face of the wall, at its plate within the louvre's height, at most 2 m before the first of a row.
    Returns (height of the hand above the street, its place along the wall), or (None, None). The hand is at the pull where one hangs from it"""
    lo, hi, other = t["lo"], t["hi"], 1 - axis
    found = {}
    for p in h.parts:
        m = re.match(r"(.*, winder), (plate|cord|pull)", p["name"])
        if m:
            found.setdefault(m.group(1), {})[m.group(2)] = p
    best = None
    for parts in found.values():
        plate = parts.get("plate")
        if not plate:
            continue
        c = middle(plate)
        if abs(c[axis] - face) > 0.25 or not (lo[2] - 0.15 <= c[2] <= hi[2]) or not (lo[other] - 2.0 <= c[other] <= hi[other] + 0.05):
            continue
        d = abs(c[other] - (lo[other] + hi[other]) / 2)
        if best is None or d < best[0]:
            best = d, float(middle(parts.get("pull", plate))[2]), float(c[other])
    return (best[1], best[2]) if best else (None, None)


def body_from(h, face, axis, sign, floor, u, grid):
    """How far from the wall the middle of the body is that stands at u along it. The boxes tell it: the grid of 5 cm cells alone puts the body up to
    two cells further off than what it leans on lets it stand"""
    other, front = 1 - axis, 0.0
    for q in h.things + h.parts:
        lo, hi = q["lo"], q["hi"]
        if hi[2] <= floor + 0.2 or lo[2] >= floor + walk.TALL or hi[other] <= u - 0.2 or lo[other] >= u + 0.2:
            continue
        near, far = sorted(((lo[axis] - face) * sign, (hi[axis] - face) * sign))
        if far > 0.01 and near < grid - 0.2:  # it stands between the wall and the body
            front = max(front, far)
    return min(grid, front + 0.2) if front else grid


@check(
    "reach",
    "Windows and louvres can be reached and worked by hand",
    "grandparents' rooms: the lower edge at most 1.20 m above the floor; all others: at most 1.90 m; and one stands within 0.85 m of the wall",
    "a louvre that nobody reaches stays as it is, in a storm too",
    "memory: AS 1428.1 reach of a seated person 0.9 to 1.1 m; 1.9 m for a standing adult without a step, and 0.85 m as over a 0.6 m bench: own. A motor or a pole answers it too",
)
def reach(h, say):
    seen = set()
    for t in h.things:
        if not t["name"].startswith("Shutter"):
            continue
        lo, hi = t["lo"], t["hi"]
        axis = 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1
        for sign in (-1, 1):
            p = middle(t)
            p[axis] += sign * 0.35
            room = room_of(p[0], p[1], lo[2])
            if not room or room in ("Dining, half outside", "Balcony"):
                continue
            floor = P.ROOMS[room][4]
            sill = lo[2] - floor
            other = 1 - axis
            face = inner_face(t, axis, sign)
            hand, at = winder_of(h, t, axis, face)
            high = sill if hand is None else hand - floor  # where the hand goes: the winder, or the louvre itself
            key = (room, round(sill, 2), round(high, 2), sign, axis, round(p[axis], 1))
            if sill > 2.2 or key in seen:  # higher than that it belongs to the room above
                continue
            seen.add(key)
            Z, H, wet, _ = h.map(upper=room in ABOVE, opened=("Front door", "Gate", "Sliding screen", "Door", "Chair "))
            if ("stand", room in ABOVE) not in h.cache:
                h.cache["stand", room in ABOVE] = walk.room_for(Z, H, wet, (0.20,)) >= 0.20
            a, b = sorted((face, face + sign * 1.6))
            box = [0, 0, 0, 0]
            box[2 * axis : 2 * axis + 2] = a, b
            box[2 * other : 2 * other + 2] = (lo[other], hi[other]) if hand is None else (at - 0.25, at + 0.25)
            with np.errstate(invalid="ignore"):
                ok = h.cache["stand", room in ABOVE] & mask(*box) & (np.abs(Z - floor) < 0.06)
            i, j = np.nonzero(ok)
            nearest = {}  # for each place along the wall, the standing place nearest to it
            for q, u in zip(np.abs(walk.where(i, j)[axis] - face), walk.where(i, j)[other]):
                nearest[u] = min(q, nearest.get(u, 9.0))
            away = min((body_from(h, face, axis, sign, floor, u, q) for u, q in nearest.items() if q < 1.2), default=min(nearest.values(), default=9.0))
            away = float(away)
            limit = 1.2 if room.startswith("Grandparents") else 1.9
            text = f"lower edge {sill:.2f} m" + ("" if hand is None else f", winder at {high:.2f} m") + "; "
            text += f"one stands {away:.2f} m from the wall" if away < 9 else "one cannot stand within 1.6 m"
            what = f"{room}: {t['name']} at x {p[0]:.1f}, y {p[1]:.1f}"
            must = f"hand at most {limit:.2f} m, stand within 0.85 m"
            say(what, text, high <= limit and away <= 0.85, must, got=away if high <= limit else None)  # what is accepted bounds where one stands

    meshes = [p for p in h.parts if p["name"].startswith("Fly screen") and p["name"].endswith("mesh")]
    behind = []
    for t in h.things:
        if t["name"].startswith("Shutter"):
            c = middle(t)
            if any(np.abs(np.clip(c, p["lo"], p["hi"]) - c).max() < 0.15 for p in meshes):
                behind.append(t["name"])
    levers = sum(any(w in p["name"].lower() for w in ("winder", "crank", "lever to the shutter")) for p in h.parts)
    say(
        "fly screens before shutters",
        f"{len(behind)} shutters lie behind a mesh; {levers} winders in the model",
        not behind or levers > 0,
        "worked without taking the screen off",
    )


@fault("reach", "the pull is cut off a winder of the grandparents' bath")
def _(h):
    return h.without("Fly screen, wall 19 11.30, winder, pull")


@fault("reach", "a tall cupboard is set before the louvres of the entrance")
def _(h):
    return h.add("Planted tall cupboard", 13.6, 14.82, 11.8, 14.6, P.A, P.A + 2.2)


# ---------------------------------------------------------------- within reach, and put away
def boxes(h, pattern):
    """The parts whose name matches, as {what the first group of the pattern holds: part}. A part of a thing is named: the thing, a space, the part"""
    return {m[1]: p for p in h.parts if (m := re.fullmatch(pattern, p["name"]))}


def centre(p):
    return (p["lo"] + p["hi"]) / 2


@check(
    "paper",
    "At every toilet the paper is at the side or before whoever sits, and the old have something beside them to stand up by",
    "the roll 0.08 to 0.75 m before the back of the seat, at most 0.70 m beside its middle, 0.40 to 1.00 m above the floor",
    "one reaches it without turning round; a stiff back cannot turn",
    "own, after memory of AS 1428.1 (paper beside and before the pan)",
)
def paper(h, say):
    rolls = boxes(h, r"(Paper holder.*) roll")
    cisterns = boxes(h, r"(Toilet.*) cistern")
    rails = [p for p in h.parts if p["name"].startswith("Rail to hold, toilet")]
    for name, seat in sorted(boxes(h, r"(Toilet.*) seat").items()):
        tank = cisterns[name]
        axis = int(np.argmax(np.abs(centre(seat) - centre(tank))[:2]))
        other, sign = 1 - axis, 1 if centre(seat)[axis] > centre(tank)[axis] else -1
        back = seat["lo" if sign > 0 else "hi"][axis]
        floor = tank["lo"][2]
        where = lambda p: (sign * (centre(p)[axis] - back), abs(centre(p)[other] - centre(seat)[other]), p["lo"][2] - floor)
        good = [1 for r in rolls.values() for a, s, z in [where(r)] if 0.08 <= a <= 0.75 and s <= 0.70 and 0.40 <= z <= 1.00]
        best = min(rolls.values(), key=lambda r: np.linalg.norm(centre(r) - centre(seat)), default=None)
        a, s, z = where(best) if best else (9, 9, 9)
        say(f"paper at {name}", f"the nearest roll {a:.2f} m before, {s:.2f} m beside, {z:.2f} m up", bool(good), "before or beside")
        if "grandparents" in name:
            beside = [
                1
                for p in rails
                for q in [sign * ((p["hi"] if sign > 0 else p["lo"])[axis] - back)]
                if q >= 0.2 and 0.2 <= where(p)[1] <= 0.55 and 0.55 <= where(p)[2] <= 0.85
            ]
            say(
                f"a rail to stand up by at {name}", "at the side" if beside else "none reaches forward beside the pan", bool(beside), "beside, reaching forward"
            )


@fault("paper", "the paper of the guests is hung on the wall behind the pan again")
def _(h):
    return h.without("Paper holder of the guests").add("Paper holder of the guests roll", 12.52, 12.63, 19.79, 19.90, P.M + 0.65, P.M + 0.76, "Paper")


@fault("paper", "the fold-down rail of the grandparents is left out")
def _(h):
    return h.without("Rail to hold, toilet of the grandparents")


@check(
    "towel",
    "At every basin a towel is within reach of wet hands",
    "a towel, a rail or hooks in the same room, at most 1.20 m from the middle of the bowl",
    "who has to cross the room drips on its floor, or dries the hands on the trousers",
    "own",
)
def towel(h, say):
    hang = [p for p in h.parts if re.match(r"(Towel|Hooks)", p["name"]) and re.search(r" (towel|bar \d+|board)$", p["name"]) and "robes" not in p["name"]]
    for p in h.parts:
        if not re.fullmatch(r"Basin.* bowl", p["name"]):
            continue
        c = centre(p)
        room = room_of(c[0], c[1], p["lo"][2])
        near = [float(np.linalg.norm(np.clip(c, q["lo"], q["hi"])[:2] - c[:2])) for q in hang if room_of(*centre(q)[:2], q["lo"][2]) == room]
        d = min(near, default=9.0)
        say(f"towel at {p['name'].removesuffix(' bowl')}", "none in the room" if d > 8 else f"{d:.2f} m away", d <= 1.20, "at most 1.20 m")


@fault("towel", "the towel is taken from beside the basin of the dining place")
def _(h):
    return h.without("Towel at the basin of the WC at the dining place")


@check(
    "bedside",
    "Every sleeper has somewhere to put things down",
    "a bedside table or table within 0.35 m of the bed, on both sides of a bed for two",
    "glasses, water, a telephone, medicine; without a place they go on the floor",
    "own",
)
def bedside(h, say):
    tables = [t for t in h.things if "able" in t["comp"] and t["lo"][2] + 0.3 <= t["hi"][2] <= t["lo"][2] + 0.95]
    for t in h.things:
        if not t["comp"].startswith(("Bed ", "Sofa bed", "Bunk")) or t["comp"].startswith("Bedside"):
            continue
        ex = t["M"][:2, 0]
        axis = int(np.argmax(np.abs(ex)))  # across the bed
        sides = set()
        for o in tables:
            gap = np.maximum(0, np.maximum(t["lo"][:2] - o["hi"][:2], o["lo"][:2] - t["hi"][:2]))
            if np.linalg.norm(gap) <= 0.35 and abs(o["lo"][2] - t["lo"][2]) < 0.2:
                sides.add(bool((o["lo"][axis] + o["hi"][axis]) > (t["lo"][axis] + t["hi"][axis])))
        need = 2 if t["b"][0] - t["a"][0] >= 1.3 else 1
        say(t["name"], f"a place on {len(sides)} side{'s' if len(sides) != 1 else ''}", len(sides) >= need, f"{need}")


@fault("bedside", "the right bedside table of the guests is carried away")
def _(h):
    return h.without("Bedside table of the guests, right")


@check(
    "eat",
    "Who has a chair at a table can eat or work at it",
    "the top of the table at a dining chair 0.70 to 0.78 m above the floor",
    "a top below the seat leaves nowhere to eat, to write or to feed a child",
    "common furniture sizes (table 0.72 to 0.76 m, seat 0.45 to 0.47 m), memory",
)
def eat(h, say):
    tables = [t for t in h.things if t["comp"].startswith(("Table ", "Desk")) or t["name"].startswith(("Table", "Desk"))]
    seen = {}
    for c in h.things:
        if c["comp"] != "Dining chair":
            continue
        gap = lambda o: float(np.linalg.norm(np.maximum(0, np.maximum(c["lo"][:2] - o["hi"][:2], o["lo"][:2] - c["hi"][:2]))))
        near = [o for o in tables if abs(o["lo"][2] - c["lo"][2]) < 0.25 and gap(o) <= 0.30]
        if near:
            o = min(near, key=gap)
            seen[o["name"]] = o["hi"][2] - c["lo"][2]
    for name, high in sorted(seen.items()):
        say(name, f"its top {high:.2f} m above the floor", 0.70 <= high <= 0.78, "0.70 to 0.78 m")


@fault("eat", "the guests' low table is set before the chair at the desk of the upper room, or the table before the chairs is a low one")
def _(h):
    c = next(t for t in h.things if t["comp"] == "Dining chair")
    out = h.copy()
    for k, t in enumerate(out.things):
        if (t["comp"].startswith("Table ") or t["name"].startswith(("Table", "Desk"))) and np.linalg.norm(
            np.maximum(0, np.maximum(c["lo"][:2] - t["hi"][:2], t["lo"][:2] - c["hi"][:2]))
        ) <= 0.30:
            hi = t["hi"].copy()
            hi[2] = t["lo"][2] + 0.38
            out.things[k] = {**t, "hi": hi}
    return out


@check(
    "stow",
    "What is stowed under the stair is carried in upright and fits",
    "a door at least 1.50 m high with 0.80 m before it where one walks upright; inside, the length of a lounger (2.0 m)",
    "a store that one reaches on the knees is not used, and the umbrella and the loungers are out when the storm comes",
    "own",
)
def stow(h, say):
    doors_ = [p for p in h.parts if p["name"].startswith("Store under the stair, door")]
    lo, hi = np.min([p["lo"] for p in doors_], 0), np.max([p["hi"] for p in doors_], 0)
    sides = [p for p in h.parts if p["name"].startswith("Store under the stair, side")]
    deep = max(p["hi"][1] for p in sides) - min(p["lo"][1] for p in sides)
    high = hi[2] - lo[2]
    say("door of the store under the stair", f"{high:.2f} m high", high >= 1.50, "at least 1.50 m")
    Z, H, wet, _ = h.map()
    sign = 1 if lo[1] > min(p["lo"][1] for p in sides) + deep / 2 else -1
    face = hi[1] if sign > 0 else lo[1]
    a, b = sorted((face + sign * 0.05, face + sign * 0.80))
    with np.errstate(invalid="ignore"):
        here = mask(lo[0] + 0.15, hi[0] - 0.15, a, b)
        free = float(np.mean((H - Z >= 1.85)[here] & ~wet[here]))
    say("before that door", f"{free:.0%} of the floor has room to stand upright", free >= 0.9, "0.80 m before it")
    say("inside", f"{deep:.2f} m deep", deep >= 2.0, "at least 2.0 m")


@fault("stow", "a beam is set low before the doors of the store")
def _(h):
    return h.add("Planted beam", 7.3, 8.3, 28.45, 29.2, 0.4, 0.6)


@check(
    "steam",
    "Clothes are not kept in the spray of a shower",
    "glass or wall stands on every straight line from the shower to the front of a wardrobe in the same room",
    "linen and leather mildew in a humid climate, whatever the fan does",
    "own",
)
def steam(h, say):
    block_ = [p for p in h.parts if p["name"].startswith(("Shower glass", "Shower door", "Wall "))]
    lo, hi = np.array([p["lo"] for p in block_]), np.array([p["hi"] for p in block_])
    for name, mixer in sorted(boxes(h, r"(Shower set.*) mixer").items()):
        c = centre(mixer)
        room = room_of(c[0], c[1], c[2] - 0.5)
        stores = [t for t in h.things if t["name"].startswith("Wardrobe") and room_of(*middle(t)[:2], t["lo"][2]) == room]
        if not stores:
            continue
        floor = P.ROOMS[room][4]
        src = [np.array((c[0] + i, c[1] + j, floor + 1.5)) for i in (-0.4, 0.0, 0.3) for j in (0.25, 0.55, 0.85)]
        lines = leaks = 0
        for t in stores:
            y = t["lo"][1] if c[1] < t["lo"][1] else t["hi"][1]
            for x in np.linspace(t["lo"][0] + 0.05, t["hi"][0] - 0.05, 9):
                for z in (floor + 0.3, floor + 1.1, floor + 1.8):
                    for a in src:
                        d = np.array((x, y, z)) - a
                        d[d == 0] = 1e-9
                        t0, t1 = (lo - a) / d, (hi - a) / d
                        lines += 1
                        leaks += not np.any(
                            (np.minimum(t0, t1).max(1) <= np.maximum(t0, t1).min(1)) & (np.maximum(t0, t1).min(1) >= 0) & (np.minimum(t0, t1).max(1) <= 1)
                        )
        say(f"{name} and the wardrobes of {room}", f"{leaks / lines:.0%} of the lines are open", leaks / lines <= 0.03, "shut off")


@fault("steam", "the door of the parents' shower is left out")
def _(h):
    return h.without("Shower door of the parents")


# ---------------------------------------------------------------- doors, cupboards, chairs
def front_of(t):
    ex, ey = t["M"][:2, 0], t["M"][:2, 1]
    axis = int(np.argmax(np.abs(ey)))
    return axis, -1 if ey[axis] > 0 else 1, ex


@check(
    "open",
    "Wardrobes and appliances open with somebody standing before them",
    "0.90 m before a wardrobe or cupboard; 1.05 m before the kitchen rows, the fridge, oven and dishwasher, and the laundry",
    "a door of 0.50 m plus a person; an open oven or dishwasher door of 0.55 m plus a person who bends; two who cook pass each other",
    "own, after common kitchen planning advice (aisle of 1.05 to 1.2 m), memory",
)
def open_(h, say):
    for t in h.things:
        if t["comp"].startswith(("Case ",)) or t["name"].startswith(("Store ", "Cupboard", "Linen cupboard")):
            need = 0.90
        elif t["comp"].startswith(("Tall ", "Row ")):
            need = 1.05
        else:
            continue
        axis, sign, _ = front_of(t)
        floor = t["lo"][2]
        d, what = clear_from(h, (t["lo"], t["hi"]), axis, sign, floor + 0.15, floor + 1.5, ("Door", t["name"]))  # its own doors and drawers are what opens
        say(t["name"], f"{d:.2f} m, then {what or 'nothing'}", d >= need - 0.026, f"{need:.2f} m")


@fault("open", "the kitchen island is moved 0.35 m nearer to the row on the wall")
def _(h):
    return h.without("Kitchen island").add("Kitchen island", 8.17, 9.97, 31.0, 31.9, P.D, P.D + 0.9)


@check(
    "doors",
    "Every room that one closes has a door that closes, and it swings free",
    "a leaf or a sliding leaf in the model at every bath and WC; no furniture within the swing of a leaf",
    "a bathroom without a door is not private; a door that stops on a wardrobe stays open",
    "own",
)
def doors(h, say):
    leaves = [t for t in h.things if t["comp"].startswith("Door ") and t["name"].startswith("Door")]
    for name, x, y, floor in (
        ("Grandparents' bath", P.BATH, 22.42, P.M),
        ("Guests' bath", P.BATH, 19.30, P.M),
        ("Helper's bath", P.HELP, 12.55, P.A),
        ("Bath 1", 2.72, 19.5, P.M),
        ("Bath 2", 4.86, 22.0, P.M),
        ("WC at the dining place", P.POWDER, 29.6, P.D),
        ("Upper bath", P.HALL, 30.92, P.U),
    ):
        # what closes it: a leaf that hangs beside this opening, or a part in the opening that is called a door
        has = any(
            min(np.linalg.norm(t["M"][:2, 3] - np.array((x, y))), np.linalg.norm(middle(t)[:2] - np.array((x, y)))) < 0.75 and abs(t["lo"][2] - floor) < 0.3
            for t in leaves
        ) or any(
            p["tag"].startswith("04")
            and "door" in p["name"].lower()
            and not p["name"].startswith("Fly screen")
            and p["lo"][0] - 0.3 < x < p["hi"][0] + 0.3
            and p["lo"][1] - 0.3 < y < p["hi"][1] + 0.3
            for p in h.parts
        )
        say(f"door of {name}", "there" if has else f"no leaf at x {x:.2f}, y {y:.2f}", has, "a door in the model")
    things = [t for t in h.things if t["tag"].startswith("09") and not t["name"].startswith(LOOSE)]
    pegs = {}  # hooks hold towels: 50 mm more than their wood, on every side
    for p in h.parts:
        if m := re.fullmatch(r"(Hooks.*?) (board|peg \d+)", p["name"]):
            o = pegs.setdefault(m[1], dict(name=m[1], lo=p["lo"] - 0.05, hi=p["hi"] + 0.05))
            o["lo"], o["hi"] = np.minimum(o["lo"], p["lo"] - 0.05), np.maximum(o["hi"], p["hi"] + 0.05)
    things += pegs.values()
    for t in leaves:
        hinge, ex = t["M"][:2, 3], t["M"][:2, 0]
        w = t["b"][0] - t["a"][0]
        best = None
        for turn_ in (1, -1):  # which quarter turn closes it: the one that ends in a wall on both sides
            d = np.array((-ex[1], ex[0])) * turn_
            a = [(*(hinge + d * s), t["lo"][2] + 1.0) for s in (w + 0.09, -0.09)]
            G = h.grid()
            score = sum(bool(G[int(p[0] / C), int((p[1] - SOUTH) / C), int((p[2] - Z0) / C)]) for p in a)
            if best is None or score > best[0]:
                best = score, d
        d = best[1]
        hit = set()
        for u in np.linspace(0, 1, 10):
            v = ex * math.cos(u * math.pi / 2) + d * math.sin(u * math.pi / 2)
            v = v / np.linalg.norm(v)
            for s in np.linspace(0.15, w, 12):
                q = hinge + v * s
                for o in things:
                    if (o["lo"][:2] - 0.0 <= q).all() and (q <= o["hi"][:2]).all() and o["lo"][2] < t["hi"][2] and o["hi"][2] > t["lo"][2] + 0.05:
                        hit.add(o["name"])
        if hit:
            say(f"swing of {t['name']} at x {hinge[0]:.2f}, y {hinge[1]:.2f}", f"strikes {', '.join(sorted(hit))}", False, "free")
    say("swings looked at", f"{len(leaves)} leaves", True, "")


@fault("doors", "the hooks of the upper bath hang where its door goes")
def _(h):
    return h.without("Hooks, upper bath").add("Hooks, upper bath board", 9.45, 10.05, 31.35, 31.45, P.U + 1.55, P.U + 1.64)


@fault("doors", "the door of bath 1 is left out")
def _(h):
    at = np.array((2.72, 19.5))
    near = [t for t in h.things if t["comp"].startswith("Door ") and min(np.linalg.norm(t["M"][:2, 3] - at), np.linalg.norm(middle(t)[:2] - at)) < 0.75]
    out = h.without(*[p["name"] for p in h.parts if "door" in p["name"].lower() and np.abs(np.clip(at, p["lo"][:2], p["hi"][:2]) - at).max() < 0.31])
    out.things = [t for t in h.things if not any(t is q for q in near)]
    return out


@check(
    "chairs",
    "Chairs are pushed back and people pass behind them; twelve sit at the table",
    "at the long table 1.20 m from the table edge to the next thing; at a desk 0.75 m; 0.60 m of table for each sitter along its long side",
    "the helper serves, a grandparent passes with a frame, a child runs",
    "own, after common handbooks (Neufert: about 0.6 m a place), memory",
)
def chairs(h, say):
    for t in h.things:
        if t["comp"] != "Dining chair" or t["name"].startswith("Seat on the balcony"):
            continue
        axis, sign, _ = front_of(t)
        behind = -sign
        d, what = clear_from(h, (t["lo"], t["hi"]), axis, behind, t["lo"][2] + 0.15, t["lo"][2] + 1.0, ("Door", "Dining chair", "Chair "))
        total = d + 0.51
        need = 1.20 if t["name"].startswith("Dining chair") else 0.75
        if total < need or t["name"] in ("Dining chair", "Dining chair 2"):
            say(t["name"], f"{total:.2f} m from the table edge to {what or 'nothing'}", total >= need, f"{need:.2f} m")
    for t in of_kind(h, "Dining table"):
        size = t["hi"] - t["lo"]
        long = max(size[:2])
        seats = len([c for c in h.things if c["name"].startswith("Dining chair")])
        a_side = (seats - 2) / 2
        say("places at the long table", f"{seats} chairs", seats >= 12, "12")
        say("width of each place on a long side", f"{long / a_side:.2f} m ({long:.2f} m for {a_side:.0f})", long / a_side >= 0.6 - 0.001, "0.60 m")


@fault("chairs", "a sideboard is set behind the chairs on one side of the long table")
def _(h):
    return h.add("Planted sideboard", 12.0, 12.45, 33.4, 36.6, P.D, P.D + 0.9)


# ---------------------------------------------------------------- being seen
def closed_doors(h):
    """The model draws the doors open. Somebody who wants to be alone closes them"""
    out = h.copy()
    G = h.grid()
    names = []
    for t in h.things:
        if not (t["comp"].startswith("Door ") and t["name"].startswith("Door ")) and t["name"] != "Door":
            continue
        hinge, ex = t["M"][:2, 3], t["M"][:2, 0]
        w = t["b"][0] - t["a"][0]
        best = None
        for turn_ in (1, -1):
            d = np.array((-ex[1], ex[0])) * turn_
            a = [hinge + d * s for s in (w + 0.09, -0.09)]
            score = sum(bool(G[int(p[0] / C), int((p[1] - SOUTH) / C), int((t["lo"][2] + 1.0 - Z0) / C)]) for p in a)
            if best is None or score > best[0]:
                best = score, d
        e = hinge + best[1] * (w + 0.05)
        lo, hi = np.minimum(hinge, e) - 0.025, np.maximum(hinge, e) + 0.025
        names.append((t["name"], (lo[0], hi[0], lo[1], hi[1], t["lo"][2], t["hi"][2] + 0.05)))
    if names:
        out = out.without(*[n for n, _ in names])
    for n, b in names:
        out = out.add(f"Closed {n}", *b)
    return out


def viewpoints(h):
    out = []
    Z = h.map()[0]

    def stand(who, xs, ys):
        for x in xs:
            for y in ys:
                i, j = walk.cell(x, y)
                if not np.isnan(Z[i, j]):
                    out.append((who, x, y, Z[i, j] + 1.6))

    for x in np.arange(-14, 35, 2.0):
        out.append(("the street", x, -7.5, 1.6))
    for y in np.arange(0, 50, 1.2):
        out.append(("the neighbour on the left", -1.5, y, P.land(y) + 1.6))
        out.append(("the neighbour on the right", 21.5, y, P.land(y) + 1.6))
    for x in np.arange(-4, 25, 2.0):
        out.append(("the coast behind", x, 56.0, P.land(56) + 1.6))
    stand("the court", np.arange(7.0, 10.8, 0.8), np.arange(15.4, 29.0, 1.0))
    stand("the way along the court", [6.05], np.arange(15.4, 31.0, 0.8))
    stand("the way along the water", [15.6], np.arange(9.0, 38.0, 0.9))
    stand("the dining place and terrace", np.arange(11.6, 16.0, 1.2), np.arange(31.0, 40.6, 1.2))
    stand("the terrace and the garden", np.arange(1.5, 13.0, 1.4), [40.0, 42.3, 43.2, 48.6])
    stand("the side way", [1.0], np.arange(9.0, 40.0, 1.0))
    stand("living and reception", [8.6, 9.8], [12.0, 35.8, 37.8])
    return out


def private_points(h):
    out = []
    for name, _, room, floor, pillows in beds(h):
        out += [("bed", name, room, p + (0, 0, 0.1)) for p in pillows]
    for t in of_kind(h, "Shower", "Toilet"):
        m = middle(t)
        room = room_of(m[0], m[1], t["lo"][2] + 0.1)
        if t["name"].startswith("Shower set") and room:  # the fitting is not the point: somebody stands 0.45 m before it
            axis = 0 if t["hi"][0] - t["lo"][0] < t["hi"][1] - t["lo"][1] else 1
            x0, x1, y0, y1, floor = P.ROOMS[room]
            body = m.copy()
            body[axis] += 0.45 if ((x0 + x1) / 2, (y0 + y1) / 2)[axis] > m[axis] else -0.45
            body[2] = floor + 1.2
            out += [("shower", t["name"], room, body + (dx, dy, 0)) for dx, dy in ((0, 0), (-0.15, 0), (0.15, 0), (0, -0.15), (0, 0.15))]
            continue
        high = 1.30 if t["name"].startswith("Shower") else 0.80
        for dx, dy in ((0, 0), (-0.2, 0), (0.2, 0)):
            out.append(("shower" if t["name"].startswith("Shower") else "toilet", t["name"], room, np.array((m[0] + dx, m[1] + dy, t["lo"][2] + high))))
    return out


def cloths(h):
    """Where a curtain or a blind of cloth can be drawn: (axis across it, its place on that axis, from and to along the wall, from and to in height).
    A curtain reaches from its rail to the floor; a blind that is drawn up from below covers its window"""
    out = []
    for p in h.parts:
        rail = re.fullmatch(r"Curtain rail \d+", p["name"])
        if not (rail or "blind of linen" in p["name"]):
            continue
        lo, hi = p["lo"], p["hi"]
        ax = 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1
        z = (lo[2] - 2.52, hi[2]) if rail else (lo[2] - 0.05, lo[2] + 2.2)
        out.append((ax, (lo[ax] + hi[ax]) / 2, lo[1 - ax], hi[1 - ax], *z))
    return out


def behind_cloth(cloth, a, p):
    """For each line from a to p: does it pass where cloth can be drawn?"""
    out = np.zeros(len(a), bool)
    d = p - a
    for ax, at, u0, u1, z0, z1 in cloth:
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (at - a[:, ax]) / d[:, ax]
        q = a + d * np.nan_to_num(t, nan=-1.0, posinf=-1.0, neginf=-1.0)[:, None]
        out |= (t > 0) & (t < 1) & (q[:, 1 - ax] >= u0) & (q[:, 1 - ax] <= u1) & (q[:, 2] >= z0) & (q[:, 2] <= z1)
    return out


def lower_banks(h):
    """The louvres over which another louvre stands"""
    s = [t for t in h.things if t["name"].startswith("Shutter")]
    return [
        t
        for t in s
        if any(
            np.abs(u["lo"][:2] - t["lo"][:2]).max() < 0.1 and np.abs(u["hi"][:2] - t["hi"][:2]).max() < 0.1 and -0.05 < u["lo"][2] - t["hi"][2] < 0.4 for u in s
        )
    ]


@check(
    "privacy",
    "Nobody sees a bed, a shower or a pan from where other people are",
    "no sight line from the street, the neighbours' ground, the coast, the ways, court, garden or living places; doors closed, shutters and screens open; "
    "for a bed, cloth that can be drawn across the line counts",
    "shutters open is how one lives in the tropics, so a room has to be private and aired at once",
    "own. Fly screens count as seen through (at night with a lamp on they are). Curtains and blinds count for beds only; frosted glass and plants are not counted",
)
def privacy(h, say):
    shut = closed_doors(h)
    views, targets = viewpoints(h), private_points(h)
    V = np.array([v[1:] for v in views], float)
    G, stop = shut.grid(), shut.lut(clear=CLEAR, hide=("Shutter", "Sliding screen", "Side screen", "Gate"))
    lower = lower_banks(h)  # beside a bed the lower bank is closed and the upper one gives the air
    bedtime = shut
    for t in lower:
        bedtime = bedtime.add(f"Closed lower bank {t['name']}", t["lo"][0], t["hi"][0], t["lo"][1], t["hi"][1], t["lo"][2], t["hi"][2])
    Gbed, abed = bedtime.grid(), bedtime.lut(clear=CLEAR, hide=("Shutter", "Sliding screen", "Side screen", "Gate"))
    cloth = cloths(h)
    got = {}
    for kind, name, room, p in targets:
        mine = {room, BATH_OF.get(room), *(k for k, v in BATH_OF.items() if v == room)} - {None}
        keep = np.array([room_of(v[1], v[2], v[3] - 1.5) not in mine for v in views])
        far, _ = cast(*((Gbed, abed) if kind == "bed" else (G, stop)), V[keep], p)
        d = np.linalg.norm(V[keep] - p, axis=1)
        seen = (far >= d - 0.15) & (d < 45)
        if kind == "bed":  # somebody in bed draws the cloth and still has air
            seen &= ~behind_cloth(cloth, V[keep], p)
        entry = got.setdefault((kind, name, room), {})
        idx = np.nonzero(keep)[0][seen]
        for i in idx:
            who = views[i][0]
            if who not in entry or np.linalg.norm(V[i] - p) < entry[who][0]:
                entry[who] = (float(np.linalg.norm(V[i] - p)), [round(float(q), 1) for q in V[i][:2]])
    for (kind, name, room), who in got.items():
        text = "; ".join(f"from {w} at {at}, {d:.0f} m" for w, (d, at) in sorted(who.items(), key=lambda q: q[1][0])) or "from nowhere"
        say(f"{kind}: {name} ({room})", f"seen {text}" if who else "not seen", not who, "not seen")


@fault("privacy", "the upper louvres beside the beds are left out, so that the lower ones stand open")
def _(h):
    sound = h.copy()  # without the cloth at the windows, which would hide the difference
    sound.parts = [p for p in h.parts if "blind of linen" not in p["name"]]
    lower = lower_banks(sound)
    over = {
        u["name"]
        for t in lower
        for u in sound.things
        if u["name"].startswith("Shutter") and np.abs(u["lo"][:2] - t["lo"][:2]).max() < 0.1 and -0.05 < u["lo"][2] - t["hi"][2] < 0.4
    }
    bad = sound.copy()
    bad.things = [t for t in sound.things if t["name"] not in over]
    return sound, bad


@fault("privacy", "the curtains and blinds are taken down")
def _(h):
    out = h.copy()
    out.parts = [p for p in h.parts if not (re.fullmatch(r"Curtain rail \d+", p["name"]) or "blind of linen" in p["name"])]
    return out


@fault("privacy", "the walls of the small room at the dining place are left out")
def _(h):
    def thin_wall_there(p):
        lo, hi = p["lo"], p["hi"]
        return p["name"].startswith("Wall ") and lo[0] < P.POWDER + 0.2 and hi[0] > P.E0 + 0.5 and 28.4 < (lo[1] + hi[1]) / 2 < 30.4 and hi[2] < 2.0

    return h.without(*[p["name"] for p in h.parts if thin_wall_there(p)])


# ---------------------------------------------------------------- noise
SOURCES = (  # thing or part, level in dB(A) at 1 m: all assumed until a product is chosen
    ("Outdoor unit", 48, "cooling, night mode"),
    ("Heat pump for hot water", 47, "hot water heat pump"),
    ("Pump of the pool", 45, "pool pump"),
    ("Pumps for the waste water, lid", 40, "grinder pump under its lid, short runs"),
    ("Hatch to the room of the pond", 32, "pumps and air pump behind concrete"),
)


@check(
    "noise",
    "Machines are not heard on the pillow",
    "at most 30 dB(A) from all machines together at each pillow, windows open",
    "people sleep with louvres open, and a hum at night is what they remember",
    "memory: Queensland Environmental Protection (Noise) Policy, 30 dBA indoors for sleep. Levels of the machines: assumed; "
    "a wall in the line takes 10 dB off (own). A real figure needs the products and an acoustic calculation",
)
def noise(h, say):
    G, stop = h.grid(), h.lut(hide=("Shutter", "Sliding screen", "Glass door", "Pane behind"))
    src = []
    for start, lp, what in SOURCES:
        for t in h.parts + h.things:
            if t["name"].startswith(start):
                lo, hi = t["lo"], t["hi"]
                c = (lo + hi) / 2
                c[2] = hi[2] + 0.06
                if not any(w == what and np.linalg.norm(c[:2] - o[:2]) < 0.8 for o, _, w in src):
                    src.append((c, lp, what))
    for name, _, room, _, pillows in beds(h):
        p = pillows[0]
        total, parts = 0.0, []
        for c, lp, what in src:
            r = max(1.0, float(np.linalg.norm(p - c)))
            hidden = np.isfinite(cast(G, stop, p, c, start=0.1)[0][0]) and cast(G, stop, p, c, start=0.1)[0][0] < r - 0.6
            level = lp - 20 * math.log10(r) - (10 if hidden else 0)
            total += 10 ** (level / 10)
            parts.append((level, f"{what} {level:.0f} at {r:.1f} m{', behind a wall' if hidden else ''}"))
        level = 10 * math.log10(total) if total else 0
        top = "; ".join(q for _, q in sorted(parts, reverse=True)[:2])
        say(f"pillow of {name} ({room})", f"{level:.0f} dB(A): {top}", level <= 30.5, "30 dB(A)")


@fault("noise", "a cooling unit is put outside the window of the guests")
def _(h):
    return h.add("Outdoor unit planted", 15.3, 15.63, 15.6, 16.65, P.M, P.M + 1.3, comp="Outdoor unit")


# ---------------------------------------------------------------- hearing each other, and being called
TALK, SHOUT, CHIME = 60, 80, 70  # dB(A) at 1 m: a voice in talk (memory), a shout and the chime of the call buttons (assumed)
WALL_DB, AROUND_DB, DOOR_DB = 35, 10, 25  # taken off through a wall, around a corner or past one solid in the open, through a closed door (own)
SHUT_DB = (("Shutter", 10), ("Glass door", 25))  # what closing an opening takes off: louvres leak, glass with seals less (memory)
HEARD, WAKES = 30, 55  # dB(A) at the pillow (own). A fire alarm has to give 75 at the bedhead (memory): it must wake every sleeper
# The lead's assumption until the owner says otherwise: the parents get up. The helper's night is their own, so no chime is fixed there. When the
# parents are away, one chime that can be carried stands beside whoever has said yes to that night
RESPONDER = "Parents"
MAY_SAY_YES = ("Helper", "Suite 1", "Suite 2")


def own_openings(h, room):
    """The louvres and glass doors of a room, with the point 0.25 m outside each"""
    x0, x1, y0, y1, floor = P.ROOMS[room]
    out = []
    for name, lo, hi, axis in openings(h):
        if axis is None or not name.startswith(("Shutter", "Glass door")):
            continue
        m = (lo + hi) / 2
        for ax, at, a, b, side in ((0, x0, y0, y1, -1), (0, x1, y0, y1, 1), (1, y0, x0, x1, -1), (1, y1, x0, x1, 1)):
            if axis == ax and abs(m[ax] - at) < 0.3 and a - 0.05 < m[1 - ax] < b + 0.05 and floor - 0.3 < m[2] < floor + 2.9:
                p = m.copy()
                p[ax] = at + side * 0.3
                out.append((name, m, p))
    return out


def blocked(G, stop, a, b):
    return bool(np.isfinite(cast(G, stop, a, b, start=0.05)[0][0]))


def voice(G, stop, a, b, mine, yours, shut):
    """The level at pillow b of talk at pillow a: the loudest of the way through the walls and the ways out of one opening and in at another"""
    best = TALK - 20 * math.log10(max(1.0, np.linalg.norm(a - b))) - WALL_DB
    for n1, m1, p1 in mine:
        for n2, m2, p2 in yours:
            d = np.linalg.norm(a - m1) + np.linalg.norm(m1 - m2) + np.linalg.norm(m2 - b)
            level = TALK - 20 * math.log10(max(1.0, d)) - (AROUND_DB if blocked(G, stop, p1, p2) else 0)
            if shut:
                level -= sum(next(v for start, v in SHUT_DB if n.startswith(start)) for n in (n1, n2))
            best = max(best, level)
    return float(best)


@check(
    "hearing",
    "What is said in one bedroom is not understood on the pillow of another, as people sleep",
    f"at most {HEARD} dB(A) of talk from another bedroom, louvres and sliding glass open",
    "a couple has parents, children or guests next door, and privacy is more than sight",
    f"own, all of it: talk {TALK} dB(A) at 1 m, distance by the inverse square, -{AROUND_DB} past a solid outdoors, -{WALL_DB} through walls; closed, "
    f"louvres take {SHUT_DB[0][1]} dB and glass {SHUT_DB[1][1]} dB. Echo in the court and the way is not counted, so a hard place carries further",
)
def hearing(h, say):
    G, stop = h.grid(), h.lut(hide=("Shutter", "Sliding screen", "Side screen", "Glass door"))
    rooms = {}
    for name, _, room, _, pillows in beds(h):
        rooms.setdefault(room, pillows[0])
    holes = {r: own_openings(h, r) for r in rooms}
    names = list(rooms)
    loudest = 0.0
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            got = [voice(G, stop, rooms[x], rooms[y], holes[x], holes[y], False) for x, y in ((a, b), (b, a))]
            level = max(got)
            text = f"{level:.1f} dB(A)"
            closed = max(voice(G, stop, rooms[x], rooms[y], holes[x], holes[y], True) for x, y in ((a, b), (b, a)))
            loudest = max(loudest, closed)
            if level > HEARD + 0.5:
                text += f"; {closed:.0f} with the louvres and glass of both closed, which is {'enough' if closed <= HEARD + 0.5 else 'not enough'}"
                text += " (no louvre by a bed has a lower bank to close alone)" if not lower_banks(h) else ""
            say(f"{a} and {b}", text, level <= HEARD + 0.5, f"{HEARD} dB(A)", got=level)
    say("every pair with louvres and glass closed", f"at most {loudest:.0f} dB(A)", loudest <= HEARD + 0.5, f"{HEARD} dB(A)")
    cooled = {room_of(*middle(t)[:2], t["lo"][2] - 0.5) for t in h.things if t["comp"].startswith("Cooling unit")}
    bare = [r for r in names if r not in cooled]
    say("a cooling unit in every bedroom", f"none in {', '.join(bare)}" if bare else f"in all {len(names)}", not bare, "one each")


@fault("hearing", "the walls between two rooms that do not hear each other are taken away, and a louvre is cut into each towards the other")
def _(h):
    pillow = {}
    for _, _, room, _, pillows in beds(h):
        pillow.setdefault(room, pillows[0])
    quiet = [r for r in run(h, "hearing") if r[2] and not r[4] and all(q in pillow for q in r[0].split(" and "))]
    a, b = min((r[0].split(" and ") for r in quiet), key=lambda q: np.linalg.norm(pillow[q[0]] - pillow[q[1]]))
    bad = h.copy()
    lo, hi = np.minimum(pillow[a], pillow[b]), np.maximum(pillow[a], pillow[b])
    keep = ~((h.z1 > lo[2] - 0.5) & (h.z0 < hi[2] + 1.5))  # everything that stands between the two pillows, at the height of the voices
    i, j = h.cell // NY, h.cell % NY
    between = (i >= lo[0] / C - 20) & (i <= hi[0] / C + 20) & (j >= (lo[1] - SOUTH) / C - 20) & (j <= (hi[1] - SOUTH) / C + 20)
    pick = keep | ~between
    bad.cell, bad.body, bad.z0, bad.z1 = h.cell[pick], h.body[pick], h.z0[pick], h.z1[pick]
    for room, other in ((a, b), (b, a)):
        x0, x1, y0, y1, floor = P.ROOMS[room]
        way = pillow[other] - pillow[room]
        ax = int(np.argmax(np.abs(way[:2])))
        at = ((x0, x1), (y0, y1))[ax][int(way[ax] > 0)]
        u = pillow[room][1 - ax]
        box = [0.0] * 4
        box[2 * ax : 2 * ax + 2] = at - 0.03, at + 0.03
        box[2 * (1 - ax) : 2 * (1 - ax) + 2] = u - 0.4, u + 0.4
        bad = bad.add(f"Shutter planted {room}", *box, floor + 0.9, floor + 1.6, comp="Shutter")
    return bad


CARRIED_CHIME = r"chime.*(carr|portable)|(carr|portable).*chime"  # by its name or by what it is


@check(
    "call",
    "A grandparent who calls in the night wakes the one who should come",
    f"the chime of the call buttons gives {WAKES} dB(A) or more at the pillow of the parents; for their nights away there is a chime to carry to "
    "whoever has said yes; all of it also without the grid",
    "a button that rings where nobody sleeps is no help, and a fall is found in the morning",
    f"the lead's assumption until the owner says otherwise: who gets up. Own: chime {CHIME} dB(A) at 1 m, -{DOOR_DB} dB from another room (a wall or "
    f"a closed door), {WAKES} dB(A) wakes who hears well. Shout: for information. The carried chime has its own battery (not checked)",
)
def call(h, say):
    chimes = [middle(t) for t in h.things + h.parts if t["name"].startswith("Chime") and "call buttons" in (t.get("comp", "") + t["name"])]
    buttons = [t for t in h.things if t["comp"].startswith("Call ")]
    say("buttons of the grandparents", f"{len(buttons)} buttons and cords", bool(buttons), "one at the bed and one in the bath")
    pillow = {}
    for name, _, room, _, pillows in beds(h):
        pillow.setdefault(room, pillows[0])
    if RESPONDER in pillow:
        p = pillow[RESPONDER]
        got = [CHIME - 20 * math.log10(max(1.0, np.linalg.norm(p - c))) - (0 if room_of(c[0], c[1], p[2] - 0.3) == RESPONDER else DOOR_DB) for c in chimes]
        level = float(max(got, default=0.0))
        say(f"the chime at the pillow of {RESPONDER}", f"{level:.0f} dB(A) from the nearest of {len(chimes)} chimes", level >= WAKES - 0.5, f"{WAKES} dB(A)")
    carried_ = [t["name"] for t in h.things if re.search(CARRIED_CHIME, t["name"] + " " + t["comp"], re.I)]
    who = ", ".join(r for r in MAY_SAY_YES if r in pillow)
    value = f"{carried_[0]}: beside the pillow it wakes whoever said yes ({who})" if carried_ else f"no chime to carry in the model, for {who}"
    say("the parents away: the carried chime", value, bool(carried_), "one")
    if "Grandparents" in pillow and RESPONDER in pillow:
        d = float(np.linalg.norm(pillow[RESPONDER] - pillow["Grandparents"]))
        say(
            f"for information, a shout from the grandparents at the pillow of {RESPONDER}",
            f"{SHOUT - 20 * math.log10(d) - WALL_DB:.0f} dB(A) through walls",
            True,
            "",
        )
    breaker = [p["name"] for p in h.parts + h.things if p["name"].startswith("Breaker [") and "call buttons" in p["name"]]
    ok = bool(breaker) and all(" essential " in n for n in breaker)
    say(
        "the buttons and chimes without the grid",
        "on an essential breaker, so on the batteries" if ok else f"not on an essential breaker {breaker}",
        ok,
        "essential",
    )


@fault("call", "the chime that is carried is not there")
def _(h):
    carried = [t["name"] for t in h.things if re.search(CARRIED_CHIME, t["name"] + " " + t["comp"], re.I)]
    sound = h if carried else h.add("Chime, carried, planted", 4.0, 4.1, 36.0, 36.1, -0.6, -0.5, comp="Chime, carried")
    return sound, sound.without(*(carried or ["Chime, carried, planted"]))


@fault("call", "the chime in the parents' room is taken away")
def _(h):
    at = next(p for n, _, _, _, p in beds(h) if "parents" in n and "grand" not in n)[0]
    return h.without(*[t["name"] for t in h.things if t["name"].startswith("Chime") and np.linalg.norm(middle(t) - at) < 5])


@fault("call", "the call buttons are left off the essential breakers")
def _(h):
    out = h.copy()
    out.parts = [dict(p, name=p["name"].replace(" essential ", " ")) if "call buttons" in p["name"] else p for p in h.parts]
    out.things = [dict(t, name=t["name"].replace(" essential ", " ")) if "call buttons" in t["name"] else t for t in h.things]
    return out


# ---------------------------------------------------------------- air and light
def openings(h):
    """What one opens to let air through: (name, box, the axis across the wall)"""
    out = []
    for t in h.things:
        if t["name"].startswith(("Shutter", "Glass door", "Servery")) or (t["comp"].startswith("Door ") and t["name"].startswith("Door")):
            lo, hi = t["lo"], t["hi"]
            if t["comp"].startswith("Door "):  # drawn open: it stands at its opening, by its hinge
                lo, hi = t["M"][:3, 3] - 0.3, t["M"][:3, 3] + (0.3, 0.3, 2.0)
                out.append((t["name"], lo, hi, None))
                continue
            out.append((t["name"], lo, hi, 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1))
    return out


PASSAGES = ("Closed way", "Way of the parents", "Hall of the guests", "Hall of the grandparents")


def sides_of(h, room, through=True):
    """The sides of a room on which something opens into the open air, or into the way along the court, which has glass to the court. A high louvre to
    a passage counts when the passage itself opens to the air: then air goes through two openings"""
    x0, x1, y0, y1, floor = P.ROOMS[room]
    got = {}
    for name, lo, hi, axis in openings(h):
        if axis is None:
            continue
        m = (lo + hi) / 2
        if not (floor - 0.3 < m[2] < floor + 2.9):
            continue
        for side, ax, at, a, b, out_ in (
            ("left", 0, x0, y0, y1, -1),
            ("stream", 0, x1, y0, y1, 1),
            ("street", 1, y0, x0, x1, -1),
            ("sea", 1, y1, x0, x1, 1),
        ):
            if axis == ax and abs(m[ax] - at) < 0.3 and a - 0.05 < m[1 - ax] < b + 0.05:
                p = m.copy()
                p[ax] += out_ * 0.6
                beyond = room_of(p[0], p[1], floor + 0.5)
                way = P.W1 < p[0] < P.W2 and P.F1 < p[1] < 31.6
                if beyond in (None, "Dining, half outside", "Balcony"):
                    got[side] = "outside" if not way else "the way along the court"
                elif through and beyond in PASSAGES and name.startswith("Shutter") and lo[2] - floor >= 1.5:
                    if "outside" in sides_of(h, beyond, False).values() or "the way along the court" in sides_of(h, beyond, False).values():
                        got.setdefault(side, f"the court, through a high louvre and the {beyond.lower()}")
    return got


def rotors(h):
    """Every fan with a rotor. A wall fan is named by its circuit (Fan 014 [FN1]); the small plate of the same name under a ceiling fan is no rotor"""
    return [
        t
        for t in h.things
        if re.match(r"(Ceiling|Wall) fan", t["name"]) or (re.match(r"Fan \d+ \[FN", t["name"]) and max(t["hi"][0] - t["lo"][0], t["hi"][1] - t["lo"][1]) >= 0.3)
    ]


def room_of_fan(h, room):
    """Whether a ceiling fan turns in the room"""
    x0, x1, y0, y1, floor = P.ROOMS[room]
    at = [middle(t) for t in h.things if t["name"].startswith("Ceiling fan")]
    return any(x0 < f[0] < x1 and y0 < f[1] < y1 and floor + 1.5 < f[2] < floor + 3.5 for f in at)


@check(
    "air",
    "Air passes through every room where somebody sleeps or sits long, and a fan turns there",
    "openings on two different sides, and a ceiling fan",
    "the person asked rooms open on two sides; without it the hot wet months need the cooling all night",
    "brief (wish 'sustainable'); PLAN-4",
)
def air(h, say):
    fans = [middle(t) for t in h.things if t["name"].startswith("Ceiling fan")]
    for room in (*BEDROOMS, "Reception", "Living", "Kitchen", "Second kitchen", "Dining, half outside"):
        x0, x1, y0, y1, floor = P.ROOMS[room]
        sides = sides_of(h, room)
        if room == "Dining, half outside":
            sides = {"stream": "open", "sea": "open", **sides}
        fan = any(x0 < f[0] < x1 and y0 < f[1] < y1 and floor + 1.5 < f[2] < floor + 3.5 for f in fans)
        need_fan = room not in ("Kitchen", "Second kitchen")
        say(
            room,
            f"{len(sides)} side(s): {', '.join(f'{k} to {v}' for k, v in sides.items()) or 'none'}; {'fan' if fan else 'no fan'}",
            len(sides) >= 2 and (fan or not need_fan),
            "2 sides" + (" and a fan" if need_fan else ""),
            got=len(sides),
        )
    cooled = {room_of(*middle(t)[:2], t["lo"][2] - 0.5) for t in h.things if t["comp"].startswith("Cooling unit")}
    turning = [middle(t) for t in rotors(h)]
    x0, x1, y0, y1, floor = P.ROOMS["Second kitchen"]
    has = any(x0 < f[0] < x1 and y0 < f[1] < y1 and floor < f[2] < floor + 3.5 for f in turning)
    say("a ceiling fan in the helper's room", "there" if room_of_fan(h, "Helper") else "none", room_of_fan(h, "Helper"), "one")
    say("its own cooling unit in the helper's room", "there" if "Helper" in cooled else "none", "Helper" in cooled, "one")
    say("a fan in the second kitchen", "there" if has else "none", has, "one")


@fault("air", "the glass of the closed way to the court is walled up, so that the high louvres of the suites lead nowhere")
def _(h):
    return h.without(*[t["name"] for t in h.things if t["name"].startswith("Glass door") and abs(middle(t)[0] - P.W2) < 0.2 and P.F1 < middle(t)[1] < 26.6])


@fault("air", "the louvres of the grandparents to the stream are walled up")
def _(h):
    return h.without(*[t["name"] for t in h.things if t["name"].startswith("Shutter") and abs(middle(t)[0] - P.E1) < 0.2 and 24.2 < middle(t)[1] < 28.6])


@fault("air", "the helper's ceiling fan is taken away")
def _(h):
    x0, x1, y0, y1, _ = P.ROOMS["Helper"]
    return h.without(*[t["name"] for t in h.things if t["name"].startswith("Ceiling fan") and x0 < middle(t)[0] < x1 and y0 < middle(t)[1] < y1])


@fault("air", "the fan of the second kitchen is taken away")
def _(h):
    x0, x1, y0, y1, floor = P.ROOMS["Second kitchen"]
    there = [t["name"] for t in rotors(h) if x0 < middle(t)[0] < x1 and y0 < middle(t)[1] < y1]
    sound = h if there else h.add("Ceiling fan planted", x0 + 0.5, x0 + 1.1, y0 + 0.5, y0 + 1.1, floor + 2.3, floor + 2.4, comp="Fan")
    return sound, sound.without(*(there or ["Ceiling fan planted"]))


def hemisphere(n=160):
    k = np.arange(n) + 0.5
    r, a = np.sqrt(k / n), math.pi * (1 + 5**0.5) * k
    return np.c_[r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)]  # spread with the cosine: each ray counts alike


REFLECTS = (  # how much of the light a surface throws back, by the start of the material's name: assumed, for pale paint and oiled timber
    ("White", 0.80),
    ("Ceiling", 0.80),
    ("Wall", 0.75),
    ("Lining boards", 0.60),
    ("Linen", 0.60),
    ("Cabinet", 0.50),
    ("Timber light", 0.45),
    ("Boards", 0.45),
    ("Tile", 0.40),
    ("Stone light", 0.40),
    ("Floor", 0.30),
    ("Timber", 0.30),
    ("LVL", 0.40),
    ("Glass", 0.10),
    ("Mirror", 0.80),
)
THROUGH = 0.6  # of the light passes glass (0.8) with a fly screen (0.75)


def reflectance(h, G, room, H):
    """The average over what one sees from three places in the room, in every direction: walls, floor, ceiling and what stands there"""
    x0, x1, y0, y1, floor = P.ROOMS[room]
    values = np.r_[0.30, [next((v for start, v in REFLECTS if m.startswith(start)), 0.30) for _, m, _ in h.looks]]
    up = hemisphere(200)
    dirs = np.r_[up, up * (1, 1, -1)]
    got = []
    for f in (0.3, 0.5, 0.7):
        p = np.array((x0 + f * (x1 - x0), y0 + f * (y1 - y0), floor + H / 2))
        far, who = cast(G, h.lut(), p, p + dirs * 25, step=0.03, start=0.02)
        got += list(values[who + 1][np.isfinite(far)])
    return float(np.mean(got))


def windows(h, G, stop, room, H):
    """Where light comes through the walls of a room: cells of 0.15 m through which one looks straight out. Returns (m2, m2 times degrees of sky)"""
    x0, x1, y0, y1, floor = P.ROOMS[room]
    cell, area, sky = 0.15, 0.0, 0.0
    d = hemisphere(100)  # spread with the cosine about +z
    for ax, at, a, b, out_ in ((0, x0, y0, y1, -1), (0, x1, y0, y1, 1), (1, y0, x0, x1, -1), (1, y1, x0, x1, 1)):
        u, z = np.meshgrid(np.arange(a + cell / 2, b, cell), np.arange(floor + 0.1, floor + H, cell))
        start = np.zeros((u.size, 3))
        start[:, ax], start[:, 1 - ax], start[:, 2] = at - out_ * 0.25, u.ravel(), z.ravel()
        end = start.copy()
        end[:, ax] = at + out_ * 0.35
        far, _ = cast(G, stop, start, end, step=0.02)
        pts = end[np.isinf(far)]
        if not len(pts):
            continue
        dirs = np.zeros_like(d)
        dirs[:, ax], dirs[:, 1 - ax], dirs[:, 2] = out_ * d[:, 2], d[:, 0], d[:, 1]
        a_ = np.repeat(pts, len(dirs), 0)
        far, _ = cast(G, stop, a_, a_ + np.tile(dirs, (len(pts), 1)) * 25, step=0.045, start=0.02)
        seen = (np.isinf(far) & (np.tile(dirs[:, 2], len(pts)) > 0)).reshape(len(pts), -1).mean(1)
        area += len(pts) * cell**2
        sky += float((180 * seen).sum()) * cell**2  # a free wall sees half of its half sphere as sky: 90 degrees
    return area, sky


def worktop(h, G, stop, at, z, R, sky, surfaces):
    """Daylight factor on a worktop of 0.6 x 0.3 m: the sky seen straight from it, plus the light from the windows that the room throws back
    (split flux, as in the average: flux in = 0.6 x window x degrees of sky / 180)"""
    pts = np.array([(at[0] + dx, at[1] + dy, z) for dx in (-0.25, 0.0, 0.25) for dy in (-0.1, 0.1)])
    d = hemisphere(600)
    a = np.repeat(pts, len(d), 0)
    far, _ = cast(G, stop, a, a + np.tile(d, (len(pts), 1)) * 25, step=0.045, start=0.02)
    return 100 * THROUGH * (float(np.isinf(far).mean()) + sky / 180 * R / (surfaces * (1 - R)))


@check(
    "daylight",
    "Every room where one lives has daylight from the sky",
    "average daylight factor with the light that the room's own surfaces throw back: 2 % kitchen; 1.5 % living, reception and upper room; 1 % bedrooms",
    "lamps at noon are a fault one feels every day",
    "BS 8206-2 (memory), with the average daylight factor of Crisp and Littlefair (memory): 0.6 x window x degrees of sky / (all surfaces x (1 - R2)); "
    "R from the materials seen in the room (assumed). Each room by itself: light from the next room of an open plan is not counted. Shutters and screens open",
)
def daylight(h, say):
    G, stop = h.grid(), h.lut(clear=CLEAR, hide=("Shutter", "Sliding screen", "Side screen"))
    for room in (*BEDROOMS, "Reception", "Living", "Kitchen"):
        x0, x1, y0, y1, floor = P.ROOMS[room]
        pts = np.array([(x, y, floor + 1.0) for x in np.arange(x0 + 0.5, x1 - 0.3, 0.7) for y in np.arange(y0 + 0.5, y1 - 0.3, 0.7)])
        far, _ = cast(G, h.lut(), pts, pts + (0, 0, 5.0), step=0.03)
        H = float(np.median(np.where(np.isfinite(far), far, 5.0))) + 1.0
        R = reflectance(h, G, room, H)
        area, sky = windows(h, G, stop, room, H)
        surfaces = 2 * (x1 - x0) * (y1 - y0) + 2 * (x1 - x0 + y1 - y0) * H
        factor = THROUGH * sky / (surfaces * (1 - R**2))
        need = 2.0 if room == "Kitchen" else 1.5 if room in ("Reception", "Living", "Upper room") else 1.0
        if room == "Kitchen":
            at_sink = worktop(h, G, stop, P.SPOTS["Sink of the kitchen"], floor + 0.95, R, sky, surfaces)
            say("the worktop at the sink", f"{at_sink:.2f} % at the point, with the room's reflected light", at_sink >= 2.0, "2 %", got=at_sink)
        text = f"{factor:.2f} %: {area:.1f} m2 of opening that sees {sky / area if area else 0:.0f} degrees of sky, R {R:.2f}, {surfaces:.0f} m2 of surfaces"
        say(room, text, factor >= need - 0.05, f"{need} %", got=factor)


@fault("daylight", "the louvres of the helper's room are boarded up")
def _(h):
    return h.add("Planted boards", 2.1, 2.16, 11.0, 14.9, P.A, P.A + 2.7)


@check(
    "views",
    "From the pillow and from the seats one sees out, and what the plan promises",
    "from each pillow something further than 8 m or the sky; grandparents and guests see the water; from the sofa of the family the sea horizon",
    "somebody who is ill or old lies and looks; the stream is the one thing the owner wants",
    "brief and PLAN-4 ('beds turn so that one sees out'); 2 % of the directions as 'sees out': own. Shutters and screens open; plants left out",
)
def views(h, say):
    G, stop = h.grid(), h.lut(clear=("Glass", "Mesh"), hide=("Shutter", "Sliding screen", "Side screen"))
    water = np.r_[False, np.array([m in ("Water", "Falling water", "Pool water") and not n.startswith("Bird") for n, m, _ in h.looks])]
    az, el = np.meshgrid(np.radians(np.arange(0, 360, 2.0)), np.radians(np.arange(-25, 31, 3.0)))
    dirs = np.c_[(np.cos(el) * np.cos(az)).ravel(), (np.cos(el) * np.sin(az)).ravel(), np.sin(el).ravel()]

    def look(p):
        far, who = cast(G, stop, p, p + dirs * 30, step=0.045, start=0.25)
        wet = water[who + 1] & np.isfinite(far)
        return float(((far > 8) & ~wet).mean() + wet.mean()), float(wet.mean())

    for name, _, room, _, pillows in beds(h):
        got = [look(p) for p in pillows]
        out_, wet = max(g[0] for g in got), max(g[1] for g in got)
        need_water = room in ("Grandparents", "Guests")
        say(
            f"pillow of {name} ({room})",
            f"sees out in {out_ * 100:.1f} % of directions, water in {wet * 100:.2f} %",
            out_ >= 0.02 and (wet > 0.002 or not need_water),
            "2 %" + (" and water" if need_water else ""),
            got=out_ * 100,
        )
    for room in ("Grandparents", "Guests"):  # a seated eye 0.6 m inside the glass to the stream
        x0, x1, y0, y1, floor = P.ROOMS[room]
        wet = max(look(np.array((x1 - 0.6, y, floor + 1.15)))[1] for y in np.arange(y0 + 0.6, y1 - 0.5, 0.5))
        say(f"the water from a chair at the window, {room}", f"water in {wet * 100:.2f} % of directions", wet > 0.002, "0.2 %")
    seats = [(t["name"], middle(t)[0], middle(t)[1], t["lo"][2] + 1.1) for t in of_kind(h, "Sofa of the family", "Dining chair")]
    seats += [("standing at the kitchen island", 9.0, 31.0, P.D + 1.55), ("lying in bed of the parents", 3.77, 36.8, P.D + 0.85)]
    goals = np.array([(x, 150.0, -5.4) for x in np.arange(-60, 81, 2.0)])
    some = {}
    for name, x, y, z in seats:
        far, _ = cast(G, stop, np.array((x, y, z)), goals, step=0.04, start=0.3)
        key = "seats at the long table" if name.startswith("Dining chair") else name
        some.setdefault(key, []).append(float(np.isinf(far).mean()))
    for name, got in some.items():
        share = sum(q > 0.01 for q in got) / len(got)
        need = 0.25 if "table" in name else 0.5
        say(
            f"sea from: {name}",
            f"{share * 100:.0f} % of {len(got)} see the horizon; the widest sees {max(got) * 100:.0f} % of its width",
            share >= need or "parents" in name and share > 0,
            f"{need * 100:.0f} %",
        )


@fault("views", "a solid wall is built between the living room and the sea")
def _(h):
    return h.add("Planted wall", 0.0, 20.0, 41.0, 41.2, -2.5, 2.0, mat="Wall")


# ---------------------------------------------------------------- the sun, 17 degrees south
LAT = math.radians(-16.9)
DAYS = (("21 Dec", -23.44), ("21 Mar", 0.0), ("21 Jun", 23.44))


def sun(decl, hour):
    """Towards the sun, in the axes of the plot: the sea is east (+y), so that north is to the left (-x)"""
    d, w = math.radians(decl), math.radians(15 * (hour - 12))
    up = math.sin(LAT) * math.sin(d) + math.cos(LAT) * math.cos(d) * math.cos(w)
    east = -math.cos(d) * math.sin(w)
    north = math.sin(d) * math.cos(LAT) - math.cos(d) * math.cos(w) * math.sin(LAT)
    return np.array((-north, east, up))


def sunlit(h, pts, decl, hours, hide=()):
    G, stop = h.grid(), h.lut(clear=CLEAR, hide=hide)
    out = []
    for t in hours:
        s = sun(decl, t)
        if s[2] < 0.1:
            out.append(np.zeros(len(pts), bool))
            continue
        far, _ = cast(G, stop, pts, pts + s * 30, step=0.045, start=0.08)
        out.append(np.isinf(far))
    return np.array(out)


@check(
    "shade",
    "Shade where one eats, sleeps and watches the children",
    "no seat at the long table in the sun for more than one hour between 9 and 17; no sun on a pillow from 7 on; "
    "4 m2 of shade by the swimming pool at noon in December",
    "at 17 degrees south the sun burns in ten minutes, and whoever watches children in the water stays where it is",
    "own; shutters open, blinds rolled up, trees not counted",
)
def shade(h, say):
    seats = np.array([(*middle(t)[:2], t["lo"][2] + 1.0) for t in of_kind(h, "Dining chair")])
    hours = np.arange(9, 17.1, 1.0)
    for day, decl in DAYS:
        lit = sunlit(h, seats, decl, hours).sum(0)
        worst = int(lit.max())
        when = [int(t) for t, q in zip(hours, sunlit(h, seats, decl, hours)) if q.any()]
        say(f"long table, {day}", f"{int((lit > 1).sum())} of {len(seats)} seats more than one hour; worst {worst} h; sun at {when}", worst <= 1, "1 h")
    for name, _, room, _, pillows in beds(h):
        pts = np.array(pillows)
        bad, worst, june = [], 0.0, []
        for day, decl in DAYS:
            hrs = np.arange(7, 18.1, 0.25)
            each = sunlit(h, pts, decl, hrs, hide=("Shutter",))
            lit = each.any(1)
            if lit.any():
                bad.append(f"{day} {hrs[lit][0]:.2f} to {hrs[lit][-1]:.2f} h")
                worst = max(worst, float(lit.sum()) * 0.25 if day == "21 Jun" else 99.0)
                if day == "21 Jun":
                    june = [(p, sun(decl, t)) for t, row in zip(hrs, each) for p, q in zip(pts, row) if q]
        what = f"pillow of {name} ({room})"
        say(what, ("; ".join(bad) + f" ({worst:.2f} h)" if worst < 99 else "; ".join(bad)) if bad else "never", not bad, "no direct sun from 7", got=worst)
        if june:
            blinds = [p for p in h.parts if "blind" in p["name"].lower() or p["name"].startswith("Curtain rail")]
            x0, x1, y0, y1, _ = P.ROOMS[room]
            bare = 0
            for p, way in june:  # where the ray leaves the room, a blind must be within reach of it
                out_ = [((x1 if way[0] > 0 else x0) - p[0]) / way[0] if way[0] else 99, ((y1 if way[1] > 0 else y0) - p[1]) / way[1] if way[1] else 99]
                q = p + way * min(out_)
                bare += not any(np.linalg.norm(np.clip(q, b_["lo"], b_["hi"])[:2] - q[:2]) < 0.9 for b_ in blinds)
            say(
                f"blind where the June sun comes in, {what}",
                f"{len(june) - bare} of {len(june)} sunny samples come through where a blind or a curtain is",
                not bare,
                "a blind or a curtain",
            )
    a, b, c, d = P.SWIM
    Z = h.map()[0]
    pts = []
    for x in np.arange(1.0, P.TURN_X - 0.1, 0.25):
        for y in np.arange(P.GLASS_Y + 0.15, 48.1, 0.25):
            i, j = walk.cell(x, y)
            if not (a - 0.1 < x < b + 0.1 and c - 0.1 < y < d + 0.1) and not np.isnan(Z[i, j]):
                pts.append((x, y, Z[i, j] + 1.0))
    lit = sunlit(h, np.array(pts), -23.44, [12.0])[0]
    area = float((~lit).sum()) * 0.0625
    say("shade inside the pool fence, noon on 21 Dec", f"{area:.1f} m2 of {len(pts) * 0.0625:.0f} m2 of deck", area >= 4.0, "4 m2")


@fault("shade", "the roof over the dining place is taken off")
def _(h):
    return h.without(*[p["name"] for p in h.parts if p["name"].startswith(("Roof water", "Ceiling water", "Seams water"))])


@check(
    "sunglass",
    "Sun does not heat the glass",
    "direct sun on a glass door or pane for at most 2 h between 8 and 16 on 21 December and 21 March (average over its area)",
    "sun through glass is the largest part of the heat in a cooled room",
    "own. Outside blinds would answer it and are not in the model",
)
def sunglass(h, say):
    G, stop = h.grid(), h.lut(clear=CLEAR)
    seen = {}
    for t in h.things:
        if not t["name"].startswith("Glass door"):
            continue
        lo, hi = t["lo"], t["hi"]
        axis = 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1
        other = 1 - axis
        m = middle(t)
        # the outer side is the one from which more sky is seen
        sky = []
        for s in (-1, 1):
            p = m.copy()
            p[axis] += s * 0.2
            d = hemisphere(60)
            sky.append(
                float(np.isinf(cast(G, stop, p, p + d * 25, step=0.05, start=0.1)[0]).mean())
                + (
                    0.5
                    if room_of(*(m[:2] + (s * 0.4 if axis == 0 else 0, s * 0.4 if axis == 1 else 0)), m[2]) in (None, "Dining, half outside", "Balcony")
                    else 0
                )
            )
        s = -1 if sky[0] >= sky[1] else 1
        key = (axis, round(float(m[axis]), 0), round(float(lo[2]), 1))
        for u in np.linspace(lo[other] + 0.1, hi[other] - 0.1, 5):
            for z in np.linspace(lo[2] + 0.15, hi[2] - 0.15, 6):
                p = np.zeros(3)
                p[axis], p[other], p[2] = (lo if s < 0 else hi)[axis] + s * 0.06, u, z
                seen.setdefault((key, s), []).append(p)
    for (key, s), pts in seen.items():
        pts = np.unique(np.round(np.array(pts), 2), axis=0)
        axis = key[0]
        facing = {(0, -1): "north", (0, 1): "south", (1, -1): "west", (1, 1): "east"}[axis, s]
        out = {}
        for day, decl in DAYS[:2]:
            out[day] = float(sunlit(h, pts, decl, np.arange(8, 16.1, 1.0)).mean(1).sum())
        c = pts.mean(0)
        say(
            f"glass facing {facing} at x {c[0]:.1f}, y {c[1]:.1f}",
            ", ".join(f"{v:.1f} h on {k}" for k, v in out.items()),
            max(out.values()) <= 2.0,
            "2 h",
            got=max(out.values()),
        )


@fault("sunglass", "the roof of the front terrace is taken off")
def _(h):
    return h.without(*[p["name"] for p in h.parts if p["name"].startswith(("Roof front", "Ceiling front", "Seams front", "Porch roof"))])


# ---------------------------------------------------------------- rain, washing, rubbish, shopping
def covered(h, Z):
    """For each column: does something lie above what one stands on, from 2 m up? Straight down, as rain falls in still air"""
    solid = h.lut()[h.grid()]
    k = np.where(np.isnan(Z), 0, (np.nan_to_num(Z) + 1.95 - Z0) / C).astype(int)
    return (solid & (np.arange(NZ)[None, None, :] >= k[..., None])).any(2)


def driest(h, a, b):
    """The way with the least rain, as a body of 0.6 m: (metres, metres under the open sky, where those are)"""
    Z, H, wet, _ = h.map(opened=("Front door", "Gate leaf", "Gate for cars", "Gate to the water", "Sliding screen", "Door of the room", "Shower door"))
    if "dry" not in h.cache:
        h.cache["dry"] = walk.room_for(Z, H, wet, (0.30,)), ndimage.binary_erosion(covered(h, Z), iterations=4).ravel()  # the whole body is under it
    room, roof = h.cache["dry"]
    ok = (room >= 0.30 - 1e-9) & ~walk.closed_rooms(*(r for r in (walk.room_at(a), walk.room_at(b)) if r))
    s, t = walk.nearest(ok, a), walk.nearest(ok, b)
    if s is None or t is None:
        return None
    g = walk.graph(Z, ok, walk.STEP).tocoo()
    cost = g.data * np.where(roof[g.col], 1.0, 8.0)  # a metre in the rain counts as eight under a roof
    g = walk.coo_matrix((cost, (g.row, g.col)), shape=g.shape).tocsr()
    d, pre = walk.dijkstra(g, directed=True, indices=s, return_predecessors=True)
    if not np.isfinite(d[t]):
        return None
    way = [t]
    while way[-1] != s:
        way.append(pre[way[-1]])
    way = np.array(way[::-1])
    i, j = way // NY, way % NY
    step = np.r_[0, np.hypot(np.diff(i), np.diff(j)) * C]
    rain = ~roof[way]
    x, y = walk.where(i[rain], j[rain])
    return float(step.sum()), float(step[rain].sum()), [(round(float(p), 1), round(float(q), 1)) for p, q in zip(x, y)]


@check(
    "dry",
    "One walks dry in the wet season: beds, kitchen, table, cars",
    "on the driest way there is, at most 2.0 m lie under the open sky",
    "it rains for days; with a frame or a tray one has no hand for an umbrella",
    "PLAN-4 ('boot of the cars to the door is dry'); 2 m: own. Straight down only: driven rain is not counted",
)
def dry(h, say):
    at = {**walk.PLACES, "Boot of car 1": (3.3, 5.9), "Boot of car 2": (6.1, 5.9)}
    for car in (1, 2):
        got = driest(h, at[f"Driver's door, car {car}"], at["Front door"])
        if got:
            say(f"for information, driver's door of car {car} to the front door", f"{got[1]:.1f} m in the rain (cars stand open, as decided)", True, "")
    pairs = [
        ("Boot of car 1", "Front door"),
        ("Boot of car 2", "Front door"),
        ("Boot of car 1", "Kitchen"),
        ("Bed of the parents", "Kitchen"),
        ("Bed of the grandparents", "Dining table"),
        ("Bed of the guests", "Dining table"),
        ("Suite 1", "Dining table"),
        ("Suite 2", "Dining table"),
        ("Bed of the helper", "Kitchen"),
        ("Kitchen", "Dining table"),
        ("Laundry", "Lines for the washing"),
        ("Second kitchen", "Lines for the washing"),
    ]
    for a, b in pairs:
        got = driest(h, at[a], at[b])
        if not got:
            say(f"{a} to {b}", "no way", False, "a way")
            continue
        length, rain, where = got
        text = f"{rain:.1f} m of {length:.0f} m in the rain" + (f", the rain falls on it between {where[0]} and {where[-1]}" if where else "")
        say(f"{a} to {b}", text, rain <= 2.0, "2.0 m", got=rain)


@fault("dry", "the roof over the suites and the way along the court is left off")
def _(h):
    over = [p["name"] for p in h.parts if p["lo"][2] > 1.9 and p["lo"][0] < 6.6 and p["hi"][1] > 11.0 and p["lo"][1] < 27.0]
    return h.without(*over)


@check(
    "washing",
    "A wet week's washing dries",
    "24 m of line under a roof, at most 2.0 m above the floor, with 1.0 m free below",
    "eight or nine people, sheets and towels of guests; a heat pump dryer alone takes power that a cyclone week does not have",
    "own (about 12 to 15 m a load of 8 kg, two loads a day; 2.0 m is a hand's reach)",
)
def washing(h, say):
    G, stop = h.grid(), h.lut(hide=("Line for the washing", "Arm of the lines"))
    good = total = 0.0
    why, high = set(), []
    for p in h.parts:
        if not p["name"].startswith("Line for the washing"):
            continue
        lo, hi = p["lo"], p["hi"]
        xs = np.arange(lo[0] + 0.05, hi[0], 0.1)
        pts = np.array([(x, (lo[1] + hi[1]) / 2, lo[2] - 0.03) for x in xs])
        far, who = cast(G, stop, pts, pts - (0, 0, 3.0), step=0.02)
        roof = np.isfinite(cast(G, stop, pts + (0, 0, 0.1), pts + (0, 0, 6.0))[0])
        below = np.where(np.isfinite(far), far, 3.0)
        total += 0.1 * len(pts)
        good += 0.1 * float(((below >= 1.0) & roof).sum())
        why |= {h.looks[w][0] for w, d in zip(who, below) if d < 1.0}
        floor = [float(lo[2] - d) for d in below]
        high.append(lo[2] - min(floor))
    top = max(high) if high else 0
    say(
        "line under a roof with room for a sheet", f"{good:.1f} m of {total:.1f} m; cloth would lie on {sorted(why) or 'nothing'}", good >= 24, "24 m", got=good
    )
    dryer = [t["name"] for t in h.things + h.parts if t["name"].startswith("Laundry row dryer")]
    say("a dryer for a wet week", dryer[0] if dryer else "none in the model", bool(dryer), "one")
    say("height of the lines", f"{top:.2f} m above what lies below", top <= 2.0, "2.0 m")


@fault("washing", "the lines are hung 0.3 m higher")
def _(h):
    out = h.without("Line for the washing")
    for k in range(10):
        out = out.add(f"Line for the washing {k + 1}", 4.6, 7.5, 6.6 + 0.14 * k, 6.62 + 0.14 * k, 2.30, 2.32)
    return out


@check(
    "rubbish",
    "Bins stand out of the way of noses and get to the kerb",
    "every bin 3 m or more from a louvre or glass of a bedroom or kitchen; a wheeled bin with somebody behind it reaches the street",
    "organic rubbish in 30 degrees smells in a day",
    "own; footprint of a 240 l bin with a person 1.3 x 0.8 m",
)
def rubbish(h, say):
    bins = of_kind(h, "Bin")
    wins = [
        t
        for t in h.things
        if t["name"].startswith(("Shutter", "Glass door"))
        and any(
            room_of(middle(t)[0] + dx, middle(t)[1] + dy, t["lo"][2]) in (*BEDROOMS, "Kitchen", "Second kitchen", "Living")
            for dx, dy in ((0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3))
        )
    ]
    Z, _, wet, _ = h.map(opened=("Front door", "Gate", "Sliding screen", "Door of the room", "Bin", "Car"), tall=1.2)
    for b in bins:
        d, w = min((float(np.linalg.norm(middle(b)[:2] - middle(t)[:2])), t["name"]) for t in wins)
        m = middle(b)
        ok, near = carried(Z, wet, 1.30, 0.75, (m[0], m[1]), mask(0, 20, -1.8, -0.2))
        say(
            b["name"],
            f"{d:.1f} m from {w}; " + ("rolls to the street" if ok else f"does not get to the street, stops at {near}"),
            d >= 3.0 and ok,
            "3 m, and a way out",
        )


@fault("rubbish", "a bin is set under the louvres of the guests")
def _(h):
    return h.add("Bin planted", 15.1, 15.7, 16.0, 16.7, P.M - 0.1, P.M + 1.0, comp="Bin")


# ---------------------------------------------------------------- storage
STORES = (  # what is kept, the name its parts begin with, m2 of floor. A store is named here and then measured: it has a floor of that size and a door
    ("garden, pool and fishing things", "Store under the stair", 2.0),
    ("walking frames and seasonal things", "Store for suitcases and walking frames", 0.6),
)


SUITCASE = 0.75, 0.50, 0.30  # a large case, lying: own


def suitcase_places(h):
    """How many large cases lie flat on the closed top shelves of the wardrobes, and on which: the highest shelf of a bay that has doors, 1.6 m or more
    above the floor of the bay, with the height of a case free above it"""
    bays, got = {}, {}
    for p in h.parts:
        m = re.match(r"(Wardrobes? of .+), (shelf \d+|floor)$", p["name"])
        if m:
            bays.setdefault(m.group(1), {})[m.group(2)] = p
    long, deep, high = SUITCASE
    for bay, parts in bays.items():
        shelves = [p for k, p in parts.items() if k != "floor"]
        if "floor" not in parts or not shelves or not any(q["name"].startswith(f"{bay}, door") for q in h.parts):
            continue
        top = max(shelves, key=lambda p: p["hi"][2])
        if top["hi"][2] - parts["floor"]["lo"][2] < 1.6:
            continue
        above = [
            q["lo"][2]
            for q in h.parts
            if q["lo"][2] >= top["hi"][2] - 0.005 and np.all(q["lo"][:2] < top["hi"][:2] - 0.02) and np.all(q["hi"][:2] > top["lo"][:2] + 0.02)
        ]
        if above and min(above) - top["hi"][2] < high:
            continue
        a, b = top["hi"][:2] - top["lo"][:2] + 0.001
        n = int(max((a // long) * (b // deep), (b // long) * (a // deep)))
        if n:
            got[bay] = n
    return got


@check(
    "storage",
    "There is a place for what such a family owns",
    "wardrobe run: 2.4 m for a couple, 1.5 m in a suite, 1.2 m for the helper, 0.9 m for a guest room; 1.2 m of pantry shelf; "
    "a closed store for garden, pool and fishing things (2 m2) and one for walking frames and seasonal things (0.6 m2); on closed top shelves one large "
    "suitcase (75 x 50 x 30 cm) for each person who lives there",
    "what has no place lies on the verandah, and the person asked for a place for each thing",
    "own; BAR point 9",
)
def storage(h, say):
    run = {}
    for t in h.things:
        if t["comp"].startswith("Case "):
            m = middle(t)
            room = room_of(m[0], m[1], t["lo"][2] + 0.1)
            room = BATH_OF.get(room, room)
            run[room] = run.get(room, 0) + float(max(t["b"][0] - t["a"][0], 0))
    sleeping = {r for _, _, r, _, _ in beds(h)}
    for room, need in (("Parents", 2.4), ("Grandparents", 2.4), ("Suite 1", 1.5), ("Suite 2", 1.5), ("Helper", 1.2), ("Guests", 0.9), ("Upper room", 0.9)):
        if room in sleeping:
            say(f"wardrobe of {room}", f"{run.get(room, 0):.2f} m", run.get(room, 0) >= need - 0.01, f"{need} m", got=run.get(room, 0))
    tall = sum(float(t["b"][0] - t["a"][0]) for t in h.things if t["name"].startswith("Tall cupboards"))
    taken = 0.9 + 0.6 if tall else 0  # a fridge and an oven stand in them: the sockets say so
    pantry = tall - taken + sum(float(t["b"][0] - t["a"][0]) for t in h.things if t["name"].startswith("Pantry"))
    say("pantry", f"{pantry:.2f} m beside the fridge and the oven in {tall:.2f} m of tall cupboards", pantry >= 1.2, "1.2 m")
    lives = sum(len(pillows) for _, t, room, _, pillows in beds(h) if room != "Guests" and not t["name"].startswith("Sofa bed"))
    cases = suitcase_places(h)
    on = ", ".join(f"{k.replace('Wardrobes of ', '').replace('Wardrobe of ', '')} {v}" for k, v in sorted(cases.items()))
    say(
        "suitcases on closed top shelves",
        f"{sum(cases.values())} cases for {lives} who live there ({on})",
        sum(cases.values()) >= lives,
        "one for each",
        got=sum(cases.values()),
    )
    for what, name, need in STORES:
        mine = [p for p in h.parts if p["name"].startswith(name)]
        doors = [p for p in mine if re.search(r"\bdoor\b", p["name"])]
        area = 0.0
        if mine:
            lo, hi = np.min([p["lo"] for p in mine], 0), np.max([p["hi"] for p in mine], 0)
            area = float((hi[0] - lo[0]) * (hi[1] - lo[1]))
        value = f"{name}: {area:.1f} m2 of floor, {'closed by ' + str(len(doors)) + ' doors' if doors else 'no door'}" if mine else f"no {name} in the model"
        say(f"store for {what}", value, bool(doors) and area >= need - 0.01, f"{need} m2, closed", got=area if doors else 0)


@fault("storage", "the doors are taken off a store that is large enough")
def _(h):
    name = "Store for suitcases and walking frames"
    sound = h.add(f"{name}, floor planted", 2.12, 4.12, 30.0, 31.54, P.D, P.D + 0.02)
    return sound, sound.without(f"{name} linen 0, door", f"{name} linen 60, door")


@fault("storage", "the top shelves of the wardrobes are gone")
def _(h):
    tops = [p["name"] for p in h.parts if re.match(r"Wardrobes? of .+, shelf 2$", p["name"])]
    sound = h.copy()  # one person lives there, so that the shelves as they are hold enough
    sound.things = [t for t in h.things if not (t["comp"].startswith(("Bed ", "Bunk")) and "parents" not in t["name"])]
    return sound, sound.without(*tops)


@fault("storage", "the wardrobe of the grandparents is 0.75 m shorter than what is accepted")
def _(h):
    t = of_kind(h, "Wardrobe of the grandparents")[0]
    out = h.without("Wardrobe of the grandparents")
    return out.add("Wardrobe of the grandparents", t["lo"][0], t["lo"][0] + 0.6, t["lo"][1], t["lo"][1] + 1.5, t["lo"][2], t["hi"][2], comp="Case 150 x 60")


@fault("storage", "the wardrobe of the grandparents is left out")
def _(h):
    return h.without("Wardrobe of the grandparents")


# ---------------------------------------------------------------- machines and repair
@check(
    "service",
    "Every machine can be reached, worked on and carried out",
    "free floor of 0.6 x 0.6 m before it, or a lid or hatch straight above it that nothing covers; in the pond room a floor to stand on, 1.4 m of height",
    "each pump and filter fails in ten years or less",
    "own; a room below ground with one hatch is a confined space and needs a second person (memory: AS 2865)",
)
def service(h, say):
    G, stop = h.grid(), h.lut()
    Z, H, wet, _ = h.map()
    stand = walk.room_for(Z, H, wet, (0.30,)) >= 0.30
    lids = [
        p
        for p in h.parts
        if re.search(r"\b(lid|cover|hatch|grate)\b", p["name"], re.I)
        and min((p["hi"] - p["lo"])[:2]) >= 0.15  # a lock or a hinge of a lid is not a lid
        and not p["name"].startswith(("Rainwater tank under the cars, lid", "Room for the machines, lid"))
    ]
    machines = [
        t
        for t in h.parts + [q for q in h.things]
        if re.match(
            r"(Submersible pressure pump|Sediment filter|Grinder pump \d|Heat pump for hot water|Outdoor unit \d$|Drum filter|Biofilter|Pump of the|Lamp against algae|"
            r"Air pump|Board MSB$|Inverter$|Battery \d$|Machines of the swimming pool)",
            t["name"],
        )
    ]
    done = set()
    for t in machines:
        if t["name"] in done:
            continue
        done.add(t["name"])
        c = (t["lo"] + t["hi"]) / 2
        over = [
            p["name"]
            for p in lids
            if p["lo"][0] - 0.3 <= c[0] <= p["hi"][0] + 0.3 and p["lo"][1] - 0.3 <= c[1] <= p["hi"][1] + 0.3 and p["lo"][2] > t["hi"][2] - 0.2
        ]
        near = stand & mask(t["lo"][0] - 0.75, t["hi"][0] + 0.75, t["lo"][1] - 0.75, t["hi"][1] + 0.75)
        with np.errstate(invalid="ignore"):
            near &= (Z < t["hi"][2]) & (Z > t["lo"][2] - 1.6)
        in_pond = P.CHAMBER[0] < c[0] < P.CHAMBER[1] and P.CHAMBER[2] < c[1] < P.CHAMBER[3] and c[2] < P.D
        if in_pond:
            continue  # the room of the pond is measured below, as a room
        how = (
            f"lid above: {over[0]}"
            if over
            else "one can stand beside it"
            if near.any()
            else f"no lid and no place to stand, at x {c[0]:.1f}, y {c[1]:.1f}, z {c[2]:.1f}"
        )
        say(t["name"], how, bool(over) or bool(near.any()), "a place or a lid")
    valves = [
        p for p in h.parts if re.match(r"(Manifold M\d, valve|Stop valve|Tempering valve|Valve |Check valve|Check and isolating valve|Float valve)", p["name"])
    ]
    lost = 0
    for t in valves:
        c = (t["lo"] + t["hi"]) / 2
        if P.CHAMBER[0] < c[0] < P.CHAMBER[1] and P.CHAMBER[2] < c[1] < P.CHAMBER[3] and c[2] < P.D:
            continue
        over = any(
            p["lo"][0] - 0.3 <= c[0] <= p["hi"][0] + 0.3 and p["lo"][1] - 0.3 <= c[1] <= p["hi"][1] + 0.3 and p["lo"][2] > t["hi"][2] - 0.2 for p in lids
        )
        floors, room_to_stand = Z, stand
        if c[2] > P.U - 0.1:  # reached from the upper floor
            floors, high, water_, _ = h.map(upper=True)
            room_to_stand = walk.room_for(floors, high, water_, (0.30,)) >= 0.30
        with np.errstate(invalid="ignore"):
            near = room_to_stand & mask(c[0] - 0.75, c[0] + 0.75, c[1] - 0.75, c[1] + 0.75) & (floors < c[2] + 0.1) & (floors > c[2] - 2.0)
        if not (over or near.any()):
            lost += 1
            say(t["name"], f"no lid and no place to stand, at x {c[0]:.1f}, y {c[1]:.1f}, z {c[2]:.1f}", False, "a place or a lid")
    say("valves looked at", f"{len(valves)}, {lost} out of reach", True, "")
    floor = [p for p in h.parts if p["name"].startswith("Room of the pond, floor")]
    hatch = [p for p in h.parts if p["name"].startswith("Hatch to the room of the pond")]
    if floor and hatch:
        lo, hi = hatch[0]["lo"], hatch[0]["hi"]
        z = max(p["hi"][2] for p in floor)
        pts = np.array([(x, y, z + 0.04) for x in np.arange(lo[0] + 0.1, hi[0], 0.1) for y in np.arange(lo[1] + 0.1, hi[1], 0.1)])
        far, _ = cast(G, stop, pts, pts + (0, 0, 4.0), step=0.02)
        height = np.where(np.isfinite(far), far, 4.0)
        under = float(np.median(height))
        size = (hi - lo)[:2]
        say(
            "pond room under the hatch",
            f"{under:.2f} m from its floor to what is above; hatch {size[0]:.2f} x {size[1]:.2f} m",
            under >= 1.4 and min(size) >= 0.6,
            "1.4 m, hatch 0.6 m",
        )
        for name in ("Drum filter", "Biofilter"):
            for p in h.parts:
                if p["name"] == name:
                    d = sorted(p["hi"] - p["lo"])
                    say(f"{name} out through the hatch", f"{d[0]:.2f} x {d[1]:.2f} x {d[2]:.2f} m", d[0] <= min(size) and d[1] <= max(size), "passes")
    tank = [p for p in h.parts if p["name"].startswith("Rainwater tank under the cars, lid")]
    if tank:
        lo, hi = tank[0]["lo"], tank[0]["hi"]
        into = [
            p["name"]
            for p in lids
            if lo[0] < (p["lo"][0] + p["hi"][0]) / 2 < hi[0]
            and lo[1] < (p["lo"][1] + p["hi"][1]) / 2 < hi[1]
            and min(p["hi"][:2] - p["lo"][:2]) >= 0.45
            and p["hi"][2] > lo[2]
        ]
        say(
            "way into the rain tank under the cars, to lift its pump and clean it",
            into[0] if into else "no cover in the model over the tank",
            bool(into),
            "a cover of 0.45 m or more",
        )


@fault("service", "a slab is poured over the shaft of the waste water pumps")
def _(h):
    lid = next(p for p in h.parts if p["name"] == "Pumps for the waste water, lid")
    lo, hi = lid["lo"], lid["hi"]
    out = h.without("Pumps for the waste water, lid")
    return out.add("Planted slab", lo[0] - 0.3, hi[0] + 0.3, lo[1] - 0.3, hi[1] + 0.3, lo[2], hi[2] + 0.05, mat="Concrete", tag="02 Floors")


# ---------------------------------------------------------------- storm and power
ESSENTIAL_KW = {  # mean power while the grid is away, by what the essential breakers carry: assumed, as reports of the dry trade
    "F01": 0.07, "F02": 0.07, "PD1": 0.25, "PD3": 0.10, "PD2": 0.25, "SW1": 0.05, "IT1": 0.10, "GT1": 0.02, "SM1": 0.0,
    "N01": 0.02, "N11": 0.01, "N21": 0.01, "L22": 0.06, "FN1": 0.11, "FN2": 0.06, "FN3": 0.03, "EX1": 0.02, "AC1": 0.20, "P04": 0.05,
}  # fmt: skip


@check(
    "storm",
    "Three days without the grid, under a cyclone sky",
    "what is on the essential breakers runs 72 h from battery and panels, or a generator with its fuel stands there; "
    "the battery alone carries one night of 14 h; there is an inlet for a generator",
    "after a cyclone the grid is down for days, the fish need air, the sewage needs its pumps and the old need to stay cool",
    "BAR point 10 and the task; loads by circuit assumed; a cyclone sky gives 15 % of an average day (dry trade, assumed)",
)
def storm(h, say):
    batteries = [t for t in h.things if re.match(r"Battery \d$", t["name"])]
    kwh = sum(float(m.group(1)) for t in batteries if (m := re.search(r"(\d+) kWh", t["comp"])))
    ess = []
    for p in h.parts + h.things:
        if m := re.match(r"Breaker \[(\w+)\].* essential ", p["name"]):
            ess.append(m.group(1))
    load = sum(ESSENTIAL_KW.get(c, 0.05) for c in ess)
    panels = len({p["name"] for p in h.parts if p["name"].startswith("Solar panel")})
    day_sun = panels * 0.44 * 4.1 * 0.15
    usable = 0.9 * kwh
    night = usable / load if load else 0
    say("battery alone", f"{kwh:.0f} kWh for {load:.2f} kW on {len(ess)} essential breakers: {night:.0f} h", night >= 14, "14 h")
    lasts = usable / max(load - day_sun / 24, 0.01)
    gen = [t["name"] for t in h.things + h.parts if re.match(r"(Generator(?! inlet)|Fuel)", t["name"])]
    say(
        "three days under a cyclone sky",
        f"{lasts:.0f} h ({day_sun:.0f} kWh of sun a day, if the panels stay on); generator: {gen[0] if gen else 'none in the model'}",
        lasts >= 72 or bool(gen),
        "72 h",
    )
    inlet = [t["name"] for t in h.things if t["name"].startswith("Generator inlet")]
    say("inlet for a generator", inlet[0] if inlet else "none", bool(inlet), "one")


@fault("storm", "one of the two batteries is left out")
def _(h):
    return h.without("Battery 1")


@check(
    "refuge",
    "A place to sit out the worst of a cyclone",
    "a room of 7.5 m2 or more without any window, louvre or glass; at the very least one of 3 m2",
    "nine or ten people for some hours, away from glass that breaks",
    "memory: about 0.75 m2 a person in guidance on shelter rooms; own. Its walls, roof and door are for the engineer",
)
def refuge(h, say):
    best = []
    for room, (x0, x1, y0, y1, floor) in P.ROOMS.items():
        if room in ("Dining, half outside", "Balcony"):
            continue
        glass = [
            n
            for n, lo, hi, axis in openings(h)
            if axis is not None
            and hi[0] > x0 - 0.15
            and lo[0] < x1 + 0.15
            and hi[1] > y0 - 0.15
            and lo[1] < y1 + 0.15
            and floor - 0.3 < (lo[2] + hi[2]) / 2 < floor + 2.9
        ]
        if not glass:
            best.append(((x1 - x0) * (y1 - y0), room))
    best.sort(reverse=True)
    largest = f"{best[0][1]}, {best[0][0]:.1f} m2" if best else "none"
    say("room without glass for everybody", largest, bool(best) and best[0][0] >= 7.5, "7.5 m2", got=round(best[0][0], 1) if best else 0)
    say("room without glass for the children and the frail at least", largest, bool(best) and best[0][0] >= 3.0, "3.0 m2")


@fault("refuge", "a window is cut into the largest room without glass")
def _(h):
    out = h
    for room, (x0, x1, y0, y1, floor) in P.ROOMS.items():
        if room not in ("Dining, half outside", "Balcony"):
            out = out.add(f"Shutter planted {room}", x0 - 0.03, x0 + 0.03, (y0 + y1) / 2 - 0.3, (y0 + y1) / 2 + 0.3, floor + 1.5, floor + 2.0, comp="Shutter")
    return out


# ---------------------------------------------------------------- small grandchildren, above the ground
def upstairs(t):
    return t["name"].startswith("Shutter") and t["lo"][2] > P.U - 0.1 and middle(t)[1] > P.KITCHEN - 0.3


@check(
    "falls",
    "A small child does not fall out of a window or over a rail, and does not get up the stair alone",
    "upstairs windows: lower edge 0.86 m or more, or they open less than 125 mm; nothing to climb on within 0.9 m of a rail upstairs; "
    "a gate at the stair; the upper bunk has a rail",
    "grandchildren come and go, and one adult does not see them for a minute",
    "memory: NCC 2022 Housing Provisions 11.3 (window openings and barriers over 2 m or 4 m); gate, chair and bunk: own and AS/NZS 4220 (memory)",
)
def falls(h, say):
    for t in h.things:
        if not upstairs(t):
            continue
        m = middle(t)
        sill = t["lo"][2] - P.U
        axis = 0 if t["hi"][0] - t["lo"][0] < t["hi"][1] - t["lo"][1] else 1
        drop = 0.0
        for s in (-1, 1):  # what lies below, outside
            p = m.copy()
            p[axis] += s * 0.4
            p[2] = t["lo"][2]
            if room_of(p[0], p[1], P.U + 0.5) is None:
                far = cast(h.grid(), h.lut(), p, p - (0, 0, 6.0), step=0.03)[0][0]
                drop = max(drop, float(min(far, 6.0)) + sill)
        if sill < 1.0:
            text = f"lower edge {sill:.2f} m, {drop:.1f} m down outside, louvre blades"
            say(f"window upstairs at x {m[0]:.1f}, y {m[1]:.1f}", text, sill >= 0.86 or drop < 2.0, "0.86 m where one falls 2 m or more")
    say("windows upstairs looked at", str(sum(upstairs(t) for t in h.things)), True, "")
    rails = [p for p in h.parts if p["name"].startswith("Rail of the balcony")]
    if rails:
        y = min(p["lo"][1] for p in rails)
        near = [
            (float(y - t["hi"][1]), t["name"])
            for t in h.things
            if t["lo"][2] > P.U - 0.2 and 0.25 < t["hi"][2] - P.U < 1.0 and t["tag"].startswith("09") and t["hi"][1] > y - 3 and t["hi"][1] > 37.9
        ]
        d, n = min(near, default=(9.0, "nothing"))
        say("thing to climb on beside the rail of the balcony", f"{n}, {d:.2f} m from it", d >= 0.9, "0.9 m")
    x0, x1, y0, n, going = P.STAIR
    gate = [p["name"] for p in h.parts + h.things if re.search(r"gate.*stair|stair.*gate", p["name"], re.I)]
    say("gate at the stair", gate[0] if gate else f"none, at the foot x {x0:.1f} to {x1:.1f}, y {y0:.1f}", bool(gate), "one that closes itself")
    upper = [t for t in h.things if t["name"].startswith("Upper bunk")]
    if upper:
        rail = [p["name"] for p in h.parts + h.things if re.search(r"bunk.*rail|rail.*bunk|ladder", p["name"], re.I)]
        say("rail and ladder of the upper bunk", rail[0] if rail else "none", bool(rail), "a rail and a ladder")


@fault("falls", "a low window is put upstairs")
def _(h):
    return h.add("Shutter planted", 10.92, 10.98, 33.0, 33.8, P.U + 0.3, P.U + 1.2, comp="Shutter")


# ---------------------------------------------------------------- what is accepted
ACCEPTED = (  # (check, the finding, "most" or "least", the bound, who decided, the reason, rows of the same check that the reason rests on).
    # The first entry that matches a row decides it
    (
        "turn",
        r"Kitchen",
        "least",
        1.36,
        "lead",
        "0.14 m short of one turn; one turns in the living room beside it, a few steps away, with no step and no door between",
        (r"from the kitchen to where one turns in the living room",),
    ),
    (
        "daylight",
        r"Kitchen",
        "least",
        0.9,
        "lead",
        "0.9 % is the lead's bound, the method is not good to a tenth, and the handbook asks 2 % for the room; whoever cooks stands at the long window "
        "or at the lamps under the cupboards, and the room is open to the living room",
        (),
    ),
    ("daylight", r"the worktop at the sink", "least", 1.9, "lead", "1.9 % is the lead's bound; the method is not good to a tenth", ()),
    (
        "hearing",
        r".+ and .+",
        "most",
        40,
        "lead",
        "whoever wants to be alone closes the louvres and the glass, which is enough for every pair, and the cooling unit gives the air",
        (r"every pair with louvres and glass closed", r"a cooling unit in every bedroom"),
    ),
    (
        "dry",
        r"Boot of car 1 to (Front door|Kitchen)",
        "most",
        2.6,
        "lead",
        "in the rain between the boot and the porch: the roof over the cars stays small, because it is 6 m from the street",
        (),
    ),
    (
        "shade",
        r"pillow of Sofa bed of the apartment \(Suite 1\)",
        "most",
        6.5,
        "lead",
        "hours of June sun, for this bed only: by day it is a sofa, June is the cool month, and the window has a blind",
        (r"blind where the June sun comes in, \g<0>",),
    ),
    (
        "shade",
        r"pillow of Bed of the helper \(Helper\)",
        "most",
        2.0,
        "lead",
        "hours around noon in June, when nobody lies there as a rule, and the blades close by hand",
        (r"blind where the June sun comes in, \g<0>",),
    ),
    (
        "shade",
        r"pillow of .*",
        "most",
        1.5,
        "lead",
        "hours of sun on a pillow in June, when it is cool, through a window that has a blind or a curtain; never in March or December",
        (r"blind where the June sun comes in, \g<0>",),
    ),
    ("sunglass", r"glass facing east at x 5\.\d, y 39\.\d", "most", 2.3, "lead", "the glass to the east by the terrace takes the morning sun", ()),
    (
        "washing",
        r"line under a roof with room for a sheet",
        "least",
        15.0,
        "lead",
        "24 m would hang wet sheets in the view of the court; a heat pump dryer on the power of the panels takes the rest",
        (r"a dryer for a wet week",),
    ),
    ("refuge", r"room without glass for everybody", "least", 5.9, "lead", "for the children and the frail: nine do not fit", ()),
    ("storage", r"wardrobe of Grandparents", "least", 2.25, "lead", "0.15 m less than a couple's run", ()),
    (
        "views",
        r"pillow of Bed of the (grandparents|guests) \((Grandparents|Guests)\)",
        "least",
        6.5,
        "lead",
        "the pillow sees the green of the bank and not the water (P3); from a chair at the window one sees it",
        (r"the water from a chair at the window, \2",),
    ),
)
ACCEPTED += (
    (
        "views",
        r"pillow of Bed of the helper \(Helper\)",
        "least",
        1.3,
        "lead",
        "the sill is above the eye of whoever passes on the side way; one sees out standing",
        (),
    ),
    (
        "storage",
        r"wardrobe of Suite 1",
        "least",
        1.0,
        "lead",
        "the small kitchen and the door of the bath leave no more; suite 2 has 1.5 m beside it",
        (r"wardrobe of Suite 2",),
    ),
    ("reach", r"Suite 1: Shutter \d+ at x 2\.3, y 15\.4", "most", 0.87, "lead", "2 cm beyond the bound", ()),
    (
        "air",
        r"Helper",
        "least",
        1,
        "lead",
        "one side of air, with a ceiling fan and its own cooling unit",
        (r"a ceiling fan in the helper's room", r"its own cooling unit in the helper's room"),
    ),
    ("air", r"Second kitchen", "least", 1, "lead", "one side of air, with a fan", (r"a fan in the second kitchen",)),
)
IN_SOME_USES = {
    r"pillow of Sofa bed of the apartment \(Suite 1\)": "Sofa bed of the apartment",
    r"wardrobe of Suite 1": "Wardrobe of suite 1",  # an office has shelves there
}  # no row is no fault where the model has no such thing


def judge(key, rows, h):
    """Puts each failing row of a check beside what is accepted. Returns rows (what, value, ok, must, note): note says who accepted it and why"""
    state = {r[0]: r[2] for r in rows}
    used, out = set(), []
    for what, value, ok, must, got in rows:
        note = ""
        for n, (check_, finding, sense, bound, who, why, needs) in enumerate(ACCEPTED):
            m = re.fullmatch(finding, what)
            if check_ != key or not m or note:
                continue
            used.add(n)
            if ok:
                continue
            missing = [q for q in (m.expand(x) if "\\" in x else x for x in needs) if not state.get(q)]
            # read as written: sound in whole decibels, as one reads a meter (the lead), 40.1 is 40; what one sees out in tenths of a per cent
            slack = {"hearing": 0.5, "views": 0.05}.get(check_, 0.005)
            worse = got is None or (got > bound + slack if sense == "most" else got < bound - slack)
            limit = f"at {sense} {bound:g}"
            if worse:
                must = f"{must}; accepted {limit}, and this is worse"
            elif missing:
                must = f"{must}; accepted only with: {', '.join(missing)}"
            else:
                ok, note = True, f"accepted by the {who}, {limit}: {why}"
            break
        out.append((what, value, ok, must, note))
    for n, (check_, finding, *_) in enumerate(ACCEPTED):
        absent = finding in IN_SOME_USES and not of_kind(h, IN_SOME_USES[finding])
        if check_ == key and n not in used and not absent:
            out.append((f"accepted finding '{finding}'", "no row answers to it: renamed, gone or never measured", False, "a row, or take it off the list", ""))
    return out


# ---------------------------------------------------------------- run
def run(h, key):
    say = Say()
    CHECKS[key]["f"](h, say)
    return judge(key, say.rows, h)


BASE = None


def one(key):
    return key, run(BASE, key)


def try_(key):
    """A fault returns the faulted model, or (the model made sound where the fault needs that, the faulted one)"""
    base = {r[0] for r in run(BASE, key) if not r[2]}
    out = []
    for what, make in CHECKS[key]["faults"]:
        got = make(BASE)
        sound, bad = got if isinstance(got, tuple) else (None, got)
        before = base if sound is None else {r[0] for r in run(sound, key) if not r[2]}
        out.append((what, [r for r in run(bad, key) if not r[2] and r[0] not in before]))
    return key, out


def main():
    global BASE
    file = sys.argv[1]
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else list(CHECKS)
    BASE = House(file)
    BASE.grid()
    BASE.map()
    BASE.map(upper=True)
    with concurrent.futures.ProcessPoolExecutor(int(os.environ.get("AT_ONCE", 2))) as pool:  # each a copy of this process with the model
        if "--planted" in sys.argv:
            missed = planted = 0
            for key, got in pool.map(try_, only):
                for what, new in got:
                    planted, missed = planted + 1, missed + (not new)
                    print(f"{'noticed' if new else 'MISSED '}  {key}: {what} -> {new[0][0] + ': ' + new[0][1] if new else ''}"[:230])
            print(f"=> {planted - missed} of {planted} planted faults noticed")
            sys.exit(bool(missed))
        got = dict(pool.map(one, only))
    bad = items = wrong = accepted = 0
    for key in only:
        c, rows = CHECKS[key], got[key]
        n = sum(not r[2] for r in rows)
        bad += bool(n)
        items += len(rows)
        wrong += n
        a = sum(bool(r[4]) for r in rows)
        accepted += a
        size = f" ({n} of {len(rows)})" if n else f" ({len(rows)} measured)"
        print(f"\n{'NOT' if n else 'ok '} [{key}] {c['title']}{size}" + (f", {a} accepted" if a else ""))
        print(f"      must: {c['must']}\n      why:  {c['why']}\n      from: {c['source']}")
        for what, value, ok, must, note in sorted(rows, key=lambda r: (r[2], not r[4])):
            print(f"      {'x ' if not ok else '~ ' if note else '  '}{what}: {value}" + (f"  [must: {must}]" if (not ok or note) and must else ""))
            if note:
                print(f"          {note}")
    print(f"\n=> {len(only) - bad} of {len(only)} checks hold, {bad} do not; {items} things measured, {wrong} of them fail, {accepted} accepted")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
