#!/usr/bin/env python3
"""Every dimension of the finished model, held against the rules of the country and against what shops sell there.

  python3 dimensions.py MODEL.json              what does not fit, and how much was looked at
  python3 dimensions.py MODEL.json --all        every single measurement
  python3 dimensions.py MODEL.json --planted    does it notice what somebody could get wrong?

The limits and the sizes stand in ../standards/australia.json, each with its source and with how it is known. A thing that is made to measure is
allowed, and says why in MADE.
"""

import collections
import json
import pathlib
import re
import sys

import numpy as np
import plan as P
import standards
from details import Thing
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

LAND = standards.load(pathlib.Path(__file__).parent.parent / "standards" / "australia.json")
SOLD = LAND.data["sold"]
EPS = 0.0015
MADE = {  # made to measure, and why
    "Gate for cars": "a wide gate is welded to order",
    "Shower of the parents": "tiled in place, without a base, so that one rolls in",
    "Shower of the grandparents": "tiled in place, without a base, so that one rolls in",
}


class Model:
    def __init__(s, data):
        s.data = data
        comps = {c["name"]: c for c in data["components"]}
        s.parts = [(p["name"], p["tag"], *s.box(p), p) for p in data["parts"]]
        s.things = [(Thing(i, comps[i["comp"]]), i["tag"]) for i in data["instances"]]

    @staticmethod
    def corners(p):
        return np.array([np.add(q, v) for q in p["outline"] for v in ((0, 0, 0), p["vec"])], float)

    def box(s, p):
        c = s.corners(p)
        return c.min(0), c.max(0)

    def named(s, start):
        return [q for q in s.parts if q[0].startswith(start)]

    def size(s, start):
        """Of the things of one name: (name, width, depth, height)"""
        return [(t.name, *(t.hi - t.lo)) for t, _ in s.things if t.name.startswith(start)]


class Lying:
    """A part that lies: its outline in plan, and how high its upper and its lower face are at a point"""

    def __init__(s, name, p):
        o, v = np.array(p["outline"], float), np.array(p["vec"], float)
        s.name, s.ok = name, abs(v[0]) + abs(v[1]) < 1e-6 and abs(v[2]) > 1e-6 and len(o) > 2
        if s.ok:
            s.shape = Polygon(o[:, :2], [np.array(h, float)[:, :2] for h in p.get("holes") or []]).buffer(0)
            s.ok = s.shape.area > 1e-4
            s.plane = np.linalg.lstsq(np.c_[o[:, :2], np.ones(len(o))], o[:, 2], rcond=None)[0]
            s.thick = v[2]

    def face(s, x, y, upper=True):
        z = s.plane @ [x, y, 1]
        return max(z, z + s.thick) if upper else min(z, z + s.thick)


class Wedge:
    """A part drawn from the side, such as a ramp: how high it is at a point follows its outline"""

    def __init__(s, name, p):
        o, v = np.array(p["outline"], float), np.array(p["vec"], float)
        s.name = name
        s.k = 0 if abs(v[0]) > 1e-6 and abs(v[1]) + abs(v[2]) < 1e-6 else 1 if abs(v[1]) > 1e-6 and abs(v[0]) + abs(v[2]) < 1e-6 else None
        s.ok = s.k is not None and len(o) > 2 and np.ptp(o[:, s.k]) < 1e-6
        if s.ok:
            s.side = Polygon(np.c_[o[:, 1 - s.k], o[:, 2]]).buffer(0)
            a, c = sorted((o[0, s.k], o[0, s.k] + v[s.k]))
            lo, _, hi, _ = s.side.bounds
            s.shape = Polygon([(a, lo), (c, lo), (c, hi), (a, hi)] if s.k == 0 else [(lo, a), (hi, a), (hi, c), (lo, c)])

    def face(s, x, y, upper=True):
        u = y if s.k == 0 else x
        cut = s.side.intersection(LineString([(u, -99), (u, 99)]))
        return cut.bounds[3 if upper else 1] if not cut.is_empty else (-99.0 if upper else 99.0)


class Ground:
    """What one stands on, at any point: read from the finished model, and from nothing else"""

    def __init__(s, m, tags=("01", "02")):
        from shapely.strtree import STRtree

        s.all = [q for n, tag, _, _, p in m.parts if tag.startswith(tags) for q in (Lying(n, p), Wedge(n, p)) if q.ok]
        s.tree = STRtree([q.shape for q in s.all])

    def at(s, x, y, below=99.0):
        got = [s.all[i].face(x, y) for i in s.tree.query(Point(x, y)) if s.all[i].shape.covers(Point(x, y))]
        return max((z for z in got if z <= below), default=None)

    def over(s, x, y, above):
        """The lowest underside over a point"""
        got = [s.all[i].face(x, y, False) for i in s.tree.query(Point(x, y)) if s.all[i].shape.covers(Point(x, y))]
        return min((z for z in got if z >= above), default=None)


class Book:
    def __init__(s):
        s.lines = []

    def rule(s, topic, what, value, ok, key, limit=""):
        s.lines.append((topic, what, value, bool(ok), limit, LAND.source(key)))

    def most(s, topic, what, value, key, factor=1):
        s.rule(topic, what, f"{value:.3f}", value <= LAND[key] * factor + EPS, key, f"at most {LAND[key] * factor:.3f}")

    def least(s, topic, what, value, key):
        s.rule(topic, what, f"{value:.3f}", value >= LAND[key] - EPS, key, f"at least {LAND[key]:.3f}")

    def sold(s, topic, name, value, key):
        """Is it one of the sizes in the shops? value: one number, or several that belong together"""
        value = np.atleast_1d(np.array(value, float))
        sizes = [np.atleast_1d(np.array(q, float)) for q in SOLD[key]["sizes"]]
        fits = any(np.abs(np.sort(value) - np.sort(q)).max() < 0.006 for q in sizes)
        why = next((w for n, w in MADE.items() if name.startswith(n)), "")
        near = min(sizes, key=lambda q: np.abs(np.sort(value) - np.sort(q)).max())
        show = lambda q: " x ".join(f"{x * 1000:.0f}" for x in q)
        s.lines.append(
            (topic, name, show(value), fits or bool(why), f"nearest sold {show(near)}" + (f"; made: {why}" if why and not fits else ""), SOLD[key]["shop"])
        )


def siting(m, b):
    ground = P.land
    roofs = [q for q in m.parts if q[0].startswith(("Roof ", "Porch roof", "Glass roof")) and "gate" not in q[0]]
    worst = {}
    for n, _, _, _, p in roofs:
        for x, y, z in m.corners(p):
            high = z - ground(y)
            need = (
                LAND["siting.side_low"]
                if high <= 4.5
                else LAND["siting.side_middle"]
                if high <= 7.5
                else LAND["siting.side_middle"] + 0.5 * np.ceil((high - 7.5) / 3)
            )
            for side, far in (("left", x), ("right", P.WIDE - x), ("rear", P.DEEP - y)):
                if side not in worst or far - need < worst[side][0]:
                    worst[side] = far - need, far, need, n
            if "front" not in worst or y < worst["front"][1]:
                worst["front"] = y - LAND["siting.front"], y, LAND["siting.front"], n
    for side, (spare, far, need, n) in worst.items():
        b.rule(
            "siting",
            f"from the {side} boundary to the gutter ({n.split(',')[0]})",
            f"{far:.2f}",
            spare >= -EPS,
            "siting.front" if side == "front" else "siting.side_low",
            f"at least {need:.2f}",
        )
    flat = [Polygon([c[:2] for c in p["outline"]]).buffer(0) for _, _, _, _, p in roofs + m.named("Roof over the gate")]
    b.most("siting", "roofs with their eaves, share of the plot", unary_union(flat).area / (P.WIDE * P.DEEP), "siting.cover")
    top = max(m.corners(p)[:, 2].max() - ground(m.corners(p)[:, 1].mean()) for _, _, _, _, p in roofs)
    b.most("siting", "highest roof above the natural ground", top, "siting.height")
    gate = m.named("Roof over the gate") + m.named("Pier of the gate")
    if gate:
        lo, hi = np.min([q[2] for q in gate], 0), np.max([q[3] for q in gate], 0)
        b.most("siting", "gatehouse, area", (hi[0] - lo[0]) * (hi[1] - lo[1]), "siting.gatehouse_area")
        b.most("siting", "gatehouse, width to the street", hi[0] - lo[0], "siting.gatehouse_width")
        b.most("siting", "gatehouse, height", hi[2] - ground(lo[1]), "siting.gatehouse_height")
    for start in ("Wall to the street", "Gate for cars", "Garden wall"):
        high = max((c[2] - ground(c[1]) for q in m.named(start) for c in m.corners(q[4])), default=0)
        b.most("siting", f"{start}, above the natural ground", high, "siting.fence")
    end = m.named("Glass at the end") + m.named("Rail at the end")
    if end:
        b.most("siting", "wall and glass at the end of the garden, together", max(q[3][2] for q in end) - ground(P.EDGE), "siting.fence")
    b.least("siting", "swimming pool to the nearest boundary", min(P.SWIM[0], P.WIDE - P.SWIM[1], P.DEEP - P.SWIM[3]), "siting.side_low")


FLIGHTS = {  # its treads, from which floor to which, along x or y, and whether one sees through between the treads
    "Step inside": (P.A, P.M, 1, False),
    "Step to the court": (P.A, P.COURT + P.PAVED, 1, False),
    "Step down to the kitchen": (P.M, P.D, 1, False),
    "Step to the garden": (P.D - P.LIP, P.GARDEN, 1, False),
    "Stair to the upper room, tread": (P.COURT + P.PAVED, P.U, 1, True),
}


def stairs(m, b):
    for start, (z0, z1, k, open_) in FLIGHTS.items():
        t = sorted(m.named(start), key=lambda q: q[3][2])
        if not t:
            raise SystemExit(f"dimensions.py: no part is called {start!r}. Name it as house.py does.")
        levels = [min(z0, z1), *(q[3][2] for q in t), max(z0, z1)]
        rise = np.diff(levels)
        nose = [q[2][k] if t[-1][2][k] > t[0][2][k] else q[3][k] for q in t]
        going = np.abs(np.diff(nose)) if len(t) > 1 else np.array([t[0][3][k] - t[0][2][k]])
        name = start.split(",")[0]
        b.least("stairs", f"{name}: lowest riser", rise.min(), "stair.riser_least")
        b.most("stairs", f"{name}: highest riser", rise.max(), "stair.riser_most")
        b.least("stairs", f"{name}: going", going.min(), "stair.going_least")
        b.most("stairs", f"{name}: going", going.max(), "stair.going_most")
        b.most("stairs", f"{name}: 2 R + G", 2 * rise.max() + going.max(), "stair.slope_most")
        b.least("stairs", f"{name}: 2 R + G", 2 * rise.min() + going.min(), "stair.slope_least")
        b.most("stairs", f"{name}: difference between two risers", np.ptp(rise), "stair.uneven_next")
        b.most("stairs", f"{name}: risers", len(rise), "stair.risers_most")
        if open_:
            b.most("stairs", f"{name}: gap between the treads", max(q[2][2] - p[3][2] for p, q in zip(t, t[1:])), "stair.open_gap")
        if abs(z1 - z0) >= LAND["handrail.from_rise"]:
            rail = [q for q in m.named("Rail of the stair") if q[0].endswith("rail")]
            b.rule("stairs", f"{name}: hand rail", f"{len(rail)} sides", rail, "handrail.from_rise", "at least one side")
    a, c, d, e = P.RAMPS
    for n, slope in (("first ramp", (P.A - P.M) / (c - a)), ("second ramp", (P.M - P.D) / (e - d))):
        b.most("stairs", f"{n}, slope (1 in {1 / slope:.0f})", slope, "ramp.steepest")
    b.most("stairs", "path from the street to the front door, slope", P.A / P.FRONT, "livable.path_slope")
    b.most("stairs", "lip between the dining place and the terrace", P.LIP, "livable.threshold")


def rails(m, b):
    ground = Ground(m)
    groups = collections.defaultdict(list)
    for n, _, lo, hi, p in m.parts:
        if ", bar " in n:
            groups[n.split(", bar ")[0]].append((lo, hi, p))
    posts = collections.defaultdict(list)  # the posts of a run stand in its line: they are uprights as well
    for n, _, lo, hi, p in m.parts:
        if ", post " in n and not n.endswith("base plate") and n.split(", post ")[0] in groups:
            posts[n.split(", post ")[0]].append((lo, hi, p))

    def stands_over(x, y, across, z):
        """From the higher of the two sides, 15 cm away: a child starts from where it is easier"""
        got = [ground.at(x + s * across[0] * 0.15, y + s * across[1] * 0.15, z + 0.12) for s in (-1, 1)]
        return max((g for g in got if g is not None), default=None)

    for name, bars in groups.items():
        water = "water" in name or "pool" in name
        mid = np.array([(lo + hi) / 2 for lo, hi, _ in bars])
        size = bars[0][1][:2] - bars[0][0][:2]
        k = int(np.argmax(np.abs(np.ptp(mid[:, :2], axis=0))))  # it runs along x or along y
        upright = sorted((lo[k], hi[k]) for lo, hi, _ in bars + posts[name])
        between = [b0 - a1 for (_, a1), (b0, _) in zip(upright, upright[1:])]
        b.most("rails", f"{name}: gap between the bars", max(between, default=0), "pool.gap" if water else "rail.gap")
        rods = "Bronze" in (bars[0][2].get("material") or bars[0][2].get("mat") or "")
        b.sold("rails", f"{name}: bar", size, "rod" if rods else "baluster")
        top = [q for q in m.named(name + ", ") if q[0].endswith(", rail")]
        foot = [q for q in m.named(name + ", ") if q[0].endswith(", foot")]
        if not top:
            continue
        thick = top[0][4]["outline"][2][2] - top[0][4]["outline"][1][2]
        across = (1, 0) if k == 1 else (0, 1)
        high, gap = [], []
        for lo, hi, _ in bars:
            g = stands_over((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, across, lo[2])
            if g is not None:
                high.append(hi[2] + thick - g)
                gap.append((foot[0][4]["outline"][0][2] if len(foot) and np.ptp(mid[:, 2]) < 0.01 else lo[2] - 0.01) - g)
        if not high:
            b.rule("rails", f"{name}: stands on its floor", "in the air", False, "rail.floor", "a floor beside every bar")
            continue
        slopes = "stair" in name or "steps" in name
        b.least("rails", f"{name}: height over the ground beside it", min(high), "pool.fence" if water else "rail.stair" if slopes else "rail.floor")
        under = max(gap)
        if slopes:  # between two noses, the rail and the step leave a triangle: how large a ball goes through it?
            go = P.STAIR[4] if "stair" in name else P.STEPS_GO
            under = under + go - np.hypot(under, go)
        b.most("rails", f"{name}: gap under it", under, "pool.under" if water else "rail.gap")
        if water:
            b.least("rails", f"{name}: between its two rails", min(hi[2] - lo[2] for lo, hi, _ in bars) - 0.02 if foot else 9, "pool.rails_apart")
    fence_posts(m, b, ground, groups)
    water_gates(m, b, ground)
    child_catches(m, b)
    for name, what, wet in GLASS_GATES:
        glass_gate(m, b, name, what, wet)
    lines = []
    for n, _, lo, hi, _ in m.named("Glass fence to") + m.named("Glass at the end"):
        k = int(hi[1] - lo[1] > hi[0] - lo[0])
        across = (1, 0) if k == 1 else (0, 1)
        g = stands_over((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, across, lo[2])
        b.sold("rails", n, hi[k] - lo[k], "pool_glass.width")
        b.least("rails", f"{n}: top over the ground beside it", hi[2] - g, "pool.fence")
        b.most("rails", f"{n}: gap under it", lo[2] - g, "pool.under")
        if n.startswith("Glass fence to the pool"):
            lines.append((lo, hi))
    for n, _, lo, hi, _ in m.named("Gate to the water, pool"):
        if n in [name for name, _, _ in GLASS_GATES]:
            b.sold("rails", n, max(hi[0] - lo[0], hi[1] - lo[1]), "pool_glass.gate")
            lines.append((lo, hi))
    # nothing to climb on within 900 mm outside the glass around the swimming pool
    x0, y0, x1 = P.POOL_EDGE, P.GLASS_Y, P.TURN_X
    near = []
    solid = [(n, lo, hi) for n, tag, lo, hi, _ in m.parts if tag.startswith(("02", "03", "05", "08", "09", "11"))] + [
        (t.name, *t.box()) for t, tag in m.things if not tag.startswith("04")
    ]
    for n, lo, hi in solid:
        if (
            "lass fence" in n
            or "Gate to the water, pool" in n
            or "Foot of the glass" in n
            or "Strip below" in n
            or n.startswith(("Garden wall", "Glass at", "Foot of the glass"))
        ):
            continue
        outside = hi[0] <= x0 + 0.01 or lo[0] >= x1 - 0.01 or hi[1] <= y0 + 0.01
        far = max(x0 - hi[0], lo[0] - x1, y0 - hi[1], 0) if outside else 0
        along = hi[0] > x0 - 0.9 and lo[0] < x1 + 0.9 and hi[1] > y0 - 0.9 and lo[1] < P.EDGE
        if outside and along and far < LAND["pool.rails_apart"] - EPS and P.GARDEN + 0.10 < hi[2] < P.GARDEN + 1.1 and "bar" not in n and "Fence" not in n:
            near.append(f"{n} ({far:.2f} m)")
    b.rule("rails", "things to climb on within 900 mm outside the pool fence", near[0] if near else "none", not near, "pool.rails_apart", "none")
    end = m.named("Glass at the end")
    wall = m.named("Low wall at the end of the garden")[0]
    ledge = wall[3][1] - max(q[3][1] for q in end)
    b.rule("rails", "ledge outside the glass at the end of the garden", f"{ledge * 1000:.0f} mm", ledge <= 0.0105, "pool.fence", "at most 10 mm")


# the gates of glass of the swimming pool: name, how it is called on the page, on which side of its line the water is
GLASS_GATES = (("Gate to the water, pool", "the pool gate", 1), ("Gate to the water, pool by the pond", "the pool gate by the pond", -1))


def glass_gate(m, b, name, what, wet):
    """The latch of a glass gate: on the side of the water, 150 mm below the top or lower, and glass around it that no hand gets around"""
    latch = m.named(f"{name}, latch")[0]
    gate = next(q for q in m.named(name) if q[0] == name)
    across = int(np.argmin(np.array(gate[3][:2]) - np.array(gate[2][:2])))  # the line of the gate runs along the other axis
    k = 1 - across
    side = wet * ((latch[2][across] + latch[3][across]) / 2 - (gate[2][across] + gate[3][across]) / 2)
    deep = gate[3][2] - latch[3][2]
    b.rule(
        "rails",
        f"latch of {what}: behind the glass, below its top",
        f"{deep * 1000:.0f} mm",
        side > 0 and deep >= 0.150 - EPS,
        "pool.latch",
        "on the side of the water, at least 150 mm below the top",
    )
    line = (gate[2][across] + gate[3][across]) / 2
    panes_ = [q for q in m.named("Glass fence to the pool") if abs((q[2][across] + q[3][across]) / 2 - line) < 0.05]
    glass = sorted((q[2][k], q[3][k]) for q in panes_ + [gate])
    mid = (latch[2][k] + latch[3][k]) / 2
    slits = [b0 - a1 for (_, a1), (b0, _) in zip(glass, glass[1:]) if a1 < mid + 0.45 and b0 > mid - 0.45]
    b.rule(
        "rails",
        f"widest slit within 450 mm of the latch of {what}",
        f"{max(slits, default=9) * 1000:.0f} mm",
        max(slits, default=9) <= 0.010 + EPS,
        "pool.shield",
        "10 mm at most",
    )


def fence_posts(m, b, ground, groups):
    """Every fence stands on the ground by posts: one at each end and none further than 1.5 m from the next, each on a floor"""
    supports = [(n, lo, hi) for n, _, lo, hi, _ in m.parts if ("post" in n.lower()) and "base plate" not in n]
    plates = {n.removesuffix(", base plate"): lo for n, _, lo, _, _ in m.parts if n.endswith(", base plate")}
    plates |= {n[6].upper() + n[7:]: lo for n, _, lo, _, _ in m.parts if n.startswith("Shoe, ")}  # a timber post stands on its shoe
    for name, bars in groups.items():
        lo = np.min([q[0] for q in bars], 0)
        hi = np.max([q[1] for q in bars], 0)
        k = int(np.argmax(hi[:2] - lo[:2]))
        line = (lo[1 - k] + hi[1 - k]) / 2
        held = []
        for n, a, c in supports:
            x, y = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
            at = (x, y)[k]
            if abs((x, y)[1 - k] - line) > 0.09 or not lo[k] - 0.2 < at < hi[k] + 0.2:
                continue
            foot = min(a[2], plates[n][2]) if n in plates else a[2]
            floor = ground.at(x, y, foot + 0.05)
            near_bars = [q for q in bars if abs((q[0][k] + q[1][k]) / 2 - at) < 0.3]
            reaches = min((q[0][2] for q in near_bars or bars), default=foot)
            if floor is not None and foot - floor < 0.006 and c[2] > reaches + 0.3:
                held.append(at)
        held = sorted(held)
        spans = np.diff(held) if len(held) > 1 else []
        ok = bool(held) and held[0] - lo[k] < 0.17 and hi[k] - held[-1] < 0.17 and max(spans, default=0) <= 1.55
        b.rule(
            "rails",
            f"{name}: stands on the ground by posts",
            f"{len(held)} posts, ends {held[0] - lo[k]:.2f} and {hi[k] - held[-1]:.2f}" if held else "none",
            ok,
            "pool.fence",
            "a post on a floor at both ends, and every 1.5 m",
        )


def water_gates(m, b, ground):
    """Every gate to water closes by itself from any position and catches, and no small child can open it: asked of every gate that the model has"""
    names = sorted({", ".join(n.split(", ")[:2]) for n, *_ in m.parts if n.startswith("Gate to the water")})
    for name in names:
        own = [(n, lo, hi) for n, _, lo, hi, _ in m.parts if n == name or n.startswith(name + ", ")]
        for what, least in (("hinge", 2), ("closer", 1), ("latch", 1)):
            got = sum(what in n[len(name) :] for n, _, _ in own)
            b.rule("gates", f"{name}: {what}", str(got), got >= least, "pool.latch", f"at least {least}")
        if name in [n for n, _, _ in GLASS_GATES]:
            continue  # its latch lies behind the glass, on the side of the water: asked in glass_gate()
        release = [(lo, hi) for n, lo, hi in own if n.endswith("latch, release")]
        if not release:
            b.rule("gates", f"{name}: where one opens the latch", "nowhere", False, "pool.latch", "1.50 above any floor near it")
            continue
        lo, hi = release[0]
        x, y = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        floors = [ground.at(x + r * np.cos(t), y + r * np.sin(t), lo[2] - 0.05) for r in (0.0, 0.3, 0.6, 0.9) for t in np.linspace(0, 6.28, 25)]
        b.least("gates", f"{name}: latch over every floor within 0.9 m of it", lo[2] - max(f for f in floors if f is not None), "pool.latch")


def child_catches(m, b):
    """The home holds a small child: every outer door and low window, and the street gate, has a catch at 1.50 m above its floor"""
    for n, w in enumerate(P.WALLS, 1):
        for x0, x1, sill, head, what in w.openings:
            mid = (x0 + x1) / 2
            if not (what == "front door" or what.startswith(("door", "slide", "glass"))) or sill >= 1.0 or head < 1.6 or not P.inward(w, mid):
                continue
            got = [lo for q, _, lo, _, _ in m.parts if q == f"Catch a child cannot open, wall {n} at {mid:.2f}"]
            ok = bool(got) and got[0][2] - w.floor >= 1.5 - EPS
            b.rule("gates", f"wall {n} at {mid:.2f}: a catch out of a child's reach", "1.50" if ok else "none", ok, "pool.latch", "at 1.50 above the floor")
    got = [lo for q, _, lo, _, _ in m.parts if q == "Gate leaf right, catch a child cannot open"]
    b.rule("gates", "street gate: a catch out of a child's reach", f"{len(got)}", bool(got) and got[0][2] >= 1.5 - EPS, "pool.latch", "at 1.50")


def openings(m, b):
    for n, w in enumerate(P.WALLS, 1):
        for x0, x1, sill, head, what in w.openings:
            name, wide, high = f"wall {n}, {what} at {(x0 + x1) / 2:.2f}", x1 - x0, head - sill
            if what.startswith(("door", "slide")):
                leaf = P.LEAF.get(round(wide, 3))
                b.lines.append(
                    (
                        "doors",
                        name,
                        f"{wide * 1000:.0f} x {high * 1000:.0f}",
                        leaf is not None and abs(high - P.DOOR_HEAD) < EPS,
                        "an opening for a leaf of the shops",
                        "Hume, Corinthian at Bunnings",
                    )
                )
                clear = (leaf or wide - 0.05) - (0.05 if what.startswith("door") else 0.02)
                b.least("doors", f"{name}: clear way", clear, "livable.door")
            elif what == "front door":
                b.sold("doors", name, wide - P.JAMB, "door.front_width")
            elif what == "servery":
                b.sold("glass", f"{name}: width", wide, "window.width")
                b.sold("glass", f"{name}: height", high, "window.height")
            elif what == "gap":
                b.least("doors", name, wide, "livable.door")
            elif what == "glass":
                b.sold("glass", f"{name}: width", wide, "glass_door.width")
                b.sold("glass", f"{name}: height", high, "glass_door.height")
            elif what in ("louvre", "high", "vent", "storm"):
                b.sold("glass", f"{name}: height", high, "louvre.height")
                bays = max(1, round(wide / 0.8))
                b.lines.append(
                    (
                        "glass",
                        f"{name}: {bays} bays",
                        f"{wide / bays * 1000:.0f}",
                        wide / bays <= SOLD["louvre.bay_most"]["sizes"][0],
                        "a bay of at most 1127",
                        SOLD["louvre.bay_most"]["shop"],
                    )
                )
        if w.mat == "Boards":
            b.lines.append(
                ("walls", f"wall {n}, studs, board, batten and cladding", f"{w.t * 1000:.0f}", abs(w.t - 0.14) < EPS, "90 + 10 + 20 + 20", "timber yard")
            )
        if w.mat in ("Stone",):
            b.sold("walls", f"wall {n}, block without its render", round(w.t - P.RENDER, 3), "block")
        elif w.mat == "Wall":
            b.sold("walls", f"wall {n}, studs and board", w.t, "stud_wall")


def leaves(m, b):
    """The doors that hang in the model, and not those of the plan"""
    bodies = {c["name"]: c["body"] for c in m.data["components"]}
    low, high = LAND["glass.mark_band"]
    for t, _ in m.things:  # glass down to the floor is mistaken for a way through: a band marks it
        if t.comp.startswith("Sliding glass ") and float(t.comp.split()[-1]) > 1800:
            bands = [[q[2] + v[2] for q in body["outline"] for v in ([0, 0, 0], body["vec"])] for body in bodies[t.comp] if body["name"].startswith("etched")]
            ok = any(min(z) >= low - EPS and max(z) <= high + EPS and max(z) - min(z) >= LAND["glass.mark_high"] - EPS for z in bands)
            b.rule("glass", f"{t.name}: a band marks the glass", f"{len(bands)} bands", ok, "glass.mark_band", f"20 mm high between {low} and {high} m")
    for t, _ in m.things:
        if t.comp.startswith("Door "):
            w, h = (float(q) / 1000 for q in re.search(r"Door (\d+) x (\d+)", t.comp).groups())
            front = t.name.startswith("Front door")
            b.sold("doors", f"{t.name}: leaf", w, "door.front_width" if front else "door.leaf_width")
            b.sold("doors", f"{t.name}: height of the leaf", h, "door.leaf_height")
            b.least("doors", f"{t.name}: clear when it stands open", w - 0.05, "livable.door")


LIVED = ("Helper", "Reception", "Guests", "Grandparents", "Suite 1", "Suite 2", "Parents", "Living", "Upper room")


def rooms(m, b):
    over = Ground(m, ("02", "05", "06"))
    for name, (x0, x1, y0, y1, z) in P.ROOMS.items():
        got = [over.over(x, y, z + 1.6) for x in np.linspace(x0 + 0.35, x1 - 0.35, 7) for y in np.linspace(y0 + 0.35, y1 - 0.35, 7)]
        got = [g - z for g in got if g is not None]
        if not got:
            b.rule("rooms", f"{name}: height", "no ceiling", False, "room.height_other", "something over the head")
            continue
        b.least("rooms", f"{name}: height, lowest of 49 points", min(got), "room.height" if name in LIVED else "room.height_other")
    area = lambda names: sum((r[1] - r[0]) * (r[3] - r[2]) for r in (P.ROOMS[n] for n in names))
    for names in [(n,) for n in LIVED if n not in ("Reception", "Living")] + [("Reception", "Entrance"), ("Kitchen", "Living")]:
        light = air = 0
        for w in P.WALLS:
            for a, c, sill, head, what in w.openings:
                if what not in ("glass", "louvre", "high", "vent", "storm", "pane"):
                    continue
                for n in names:
                    x0, x1, y0, y1, z = P.ROOMS[n]
                    along, across, lines = ((x0, x1), (y0, y1), w.at) if w.way == "x" else ((y0, y1), (x0, x1), w.at)
                    if w.floor == z and along[0] - 0.05 <= (a + c) / 2 <= along[1] + 0.05 and min(abs(lines - across[0]), abs(lines - across[1])) < 0.16:
                        size = (c - a) * (head - sill)
                        light += size * 0.85  # the frame takes the rest
                        air += size * (0.45 if what == "glass" else 0.8)
                        break
        b.least("rooms", f"{' and '.join(names)}: glass, share of the floor", light / area(names), "room.glass")
        b.least("rooms", f"{' and '.join(names)}: opens to the air, share of the floor", air / area(names), "room.air")
    b.least("rooms", "way along the suites, between its walls", P.W2 - P.W1 - 0.5 * (P.T + P.T), "livable.corridor")
    b.least("rooms", "way beside the stream, between wall and rail", P.WATER_X - 0.03 - P.E1 - P.STONE / 2, "livable.corridor")


def bought(m, b):
    for t, _ in m.things:
        w, d, h = t.hi - t.lo
        if t.comp.startswith("Bed "):
            wide = float(re.search(r"Bed (\d+) x (\d+)", t.comp).group(1)) / 100
            b.sold("furniture", t.name, (wide, float(re.search(r"x (\d+)", t.comp).group(1)) / 100), "bed.mattress")
        elif t.comp.startswith("Case "):
            step = SOLD["wardrobe.width_step"]["sizes"][0]
            b.lines.append(
                (
                    "furniture",
                    t.name,
                    f"{w * 1000:.0f} wide",
                    w >= 0.5 - EPS and abs(w / step - round(w / step)) < 0.02,
                    "frames of 500, 750 and 1000",
                    SOLD["wardrobe.width_step"]["shop"],
                )
            )
            b.sold("furniture", f"{t.name}: height", h, "wardrobe.height")
        elif t.comp.startswith(("Row ", "Tall ", "Island ")):
            step = 0.15
            b.lines.append(
                ("kitchen", t.name, f"{w * 1000:.0f} wide", abs(w / step - round(w / step)) < 0.02, "cabinets of 150 to 900", SOLD["cabinet.width"]["shop"])
            )
            b.sold("kitchen", f"{t.name}: height", h, "cabinet.tall" if t.comp.startswith("Tall") else "cabinet.height")
        elif t.comp.startswith("Basin "):
            b.sold("bath", f"{t.name}: width", w, "vanity.width")
            b.sold("bath", f"{t.name}: depth", d, "vanity.depth")
        elif t.comp.startswith("Shower "):
            b.sold("bath", t.name, (w, d), "shower")
        elif t.comp.startswith("Toilet "):
            b.sold("bath", t.name, (w, d), "toilet")
        elif t.comp.startswith("Cooling unit"):
            body = next(c for c in m.data["components"] if c["name"] == t.comp)["body"][0]
            lo, hi = m.box(body)
            b.sold("machines", t.name, hi - lo, "cooler.inside")
        elif t.comp.startswith("Outdoor unit"):
            body = next(c for c in m.data["components"] if c["name"] == t.comp)["body"][0]
            lo, hi = m.box(body)
            b.sold("machines", t.name, hi - lo, "cooler.outside")
        elif re.match(r"Car,? \d", t.comp):
            b.sold("cars", t.name, (1.855, d), "car")
    for n, _, lo, hi, p in m.parts:
        w, d, h = hi - lo
        if re.match(r"Post (\d+|of the balcony|of the landing)", n):
            b.sold("structure", n, min(w, d), "post")
        elif n.startswith(("Beam along", "Beam at", "Beam in", "Beam of", "Beam over the way", "Bridge, beam")):
            b.sold("structure", f"{n}: width", min(w, d), "glulam.width")
            if not n.startswith("Bridge"):
                b.sold("structure", f"{n}: depth", h, "glulam.depth")
    for n, _, lo, hi, _ in m.named("Stone in the court"):
        b.sold("structure", n, (hi - lo)[:2], "paver")
    first = {p["name"]: Model.corners(p) for p in m.data["parts"] if p["name"].startswith("Solar panel")}
    for n, c in list(first.items())[:1]:
        _a, _u, _v = c[0], c[2] - c[0], c[4] - c[0]
        sides = sorted(np.linalg.norm(np.diff(c[::2][:4], axis=0), axis=1)[:2])
        b.sold("machines", "solar panels", sides, "solar")
    slide = P.CAR_GATE[1] - P.CAR_GATE[0]
    b.rule(
        "cars",
        "room for the gate to slide open, beside its opening",
        f"{P.about(P.ARRIVE, 2.0)[0] - P.CAR_GATE[1]:.2f}",
        P.about(P.ARRIVE, 2.0)[0] - P.CAR_GATE[1] >= slide - EPS,
        "siting.fence",
        f"at least the opening itself, {slide:.2f}",
    )


def baths(m, b):
    """A pan that somebody can be helped from, and doors that somebody can be helped through"""
    solid = [(lo, hi) for _, tag, lo, hi, _ in m.parts if tag.startswith(("03", "08"))]
    for t, tag in m.things:
        if tag.startswith("09"):
            solid.append((*t.box(), t.name))
    best = None
    for t, _ in m.things:
        if not t.comp.startswith("Toilet"):
            continue
        middle = (t.lo[0] + t.hi[0]) / 2
        lo, hi = t.box()
        room = next(
            (n for n, (x0, x1, y0, y1, z) in P.ROOMS.items() if x0 < (lo[0] + hi[0]) / 2 < x1 and y0 < (lo[1] + hi[1]) / 2 < y1 and abs(z - lo[2]) < 0.2)
        )
        x0, x1, y0, y1, z = P.ROOMS[room]
        for w in P.WALLS:
            for a, c, sill, _, what in w.openings:
                line = w.lo + w.t / 2
                on = (w.way == "x" and x0 - 0.05 < (a + c) / 2 < x1 + 0.05 and min(abs(line - y0), abs(line - y1)) < 0.12) or (
                    w.way == "y" and y0 - 0.05 < (a + c) / 2 < y1 + 0.05 and min(abs(line - x0), abs(line - x1)) < 0.12
                )
                if w.floor == z and on and what.startswith(("door", "slide")):
                    along, across = (0, 1) if w.way == "x" else (1, 0)
                    far = np.hypot(max(a - hi[along], lo[along] - c, 0), max(lo[across] - line - w.t / 2, line - w.t / 2 - hi[across], 0))
                    opens = (1 if w.way == "x" else -1) * (-1 if "back" in what else 1)  # to the sea or to the left, unless it says back
                    inside = np.sign(((y0 + y1) if w.way == "x" else (x0 + x1)) / 2 - line)
                    free = "slides" if what == "slide" else "opens outwards" if opens != inside else ""
                    fine = free or far >= LAND["wc.door_free"] - 0.005
                    b.rule(
                        "bath",
                        f"{t.name}: from the pan to the door",
                        free or f"{far:.2f}",
                        fine,
                        "wc.door_free",
                        "at least 1.20, or it opens out of the room or slides",
                    )
        half, deep = LAND["livable.wc_width"] / 2, LAND["livable.wc_front"]
        q = t.box((middle - half, t.lo[1] - deep, 0.05), (middle + half, t.lo[1] - 0.01, 1.0))
        beside = t.box((middle - half, t.lo[1], 0.05), (middle + half, t.hi[1] - 0.02, 1.0))
        shut = [s for s in solid if (len(s) < 3 or s[2] != t.name) for r in (q, beside) if (np.minimum(s[1], r[1]) - np.maximum(s[0], r[0]) > 0.01).all()]
        if not shut and z < 1:
            best = f"{best}, {room}" if best else room
    b.rule(
        "bath",
        "a pan with 900 x 1200 free before it and 450 on both sides of its middle",
        best or "none",
        best,
        "livable.wc_front",
        "at least one, reached without a step",
    )
    lip = min(
        t.at(0, 0, t.hi[2])[2]
        - next(
            z
            for x0, x1, y0, y1, z in P.ROOMS.values()
            if x0 < t.at((t.lo[0] + t.hi[0]) / 2, (t.lo[1] + t.hi[1]) / 2, 0)[0] < x1
            and y0 < t.at((t.lo[0] + t.hi[0]) / 2, (t.lo[1] + t.hi[1]) / 2, 0)[1] < y1
            and abs(z - t.at(0, 0, 0)[2]) < 0.3
        )
        for t, _ in m.things
        if t.comp.startswith("Shower")
    )
    b.most("bath", "lowest lip of a shower", lip, "livable.shower_lip")


def look(data):
    m, b = Model(data), Book()
    for f in (siting, stairs, rails, openings, leaves, rooms, baths, bought):
        f(m, b)
    return b.lines


def planted(data):
    """Faults put in on purpose: each has to be noticed, and each by the line that belongs to it"""
    import copy

    def placed(start, to):
        """The first thing of this name stands with its lowest corner exactly there, wherever the plan has it today"""
        m = copy.deepcopy(data)
        i = next((q for q in m["instances"] if q["name"].startswith(start)), None)
        if i is None:
            raise SystemExit(f"dimensions.py: the planted fault finds nothing called {start!r}.")
        body = next(c for c in m["components"] if c["name"] == i["comp"])["body"]
        M = np.array(i["M"], float)
        pts = np.array([np.add(q, v) for b_ in body for q in b_["outline"] for v in ((0, 0, 0), b_["vec"])], float) @ M[:3, :3].T + M[:3, 3]
        by = np.array(to, float) - pts.min(0)
        for r in range(3):
            i["M"][r][3] = float(M[r, 3] + by[r])
        for q in m["parts"]:
            if q["name"].startswith(i["name"] + " ") and q["tag"] == i["tag"]:
                q["outline"] = [list(np.add(c, by)) for c in q["outline"]]
        return m

    def moved(name, d=(0, 0, 0), longer=0.0):
        m, n = copy.deepcopy(data), 0
        for p in m["parts"]:
            if p["name"].startswith(name):
                n += 1
                p["outline"] = [[a + b for a, b in zip(q, d)] for q in p["outline"]]
                if longer:
                    k = int(np.argmax(np.abs(p["vec"])))
                    p["vec"][k] += longer
        for i in m["instances"]:
            if i["name"].startswith(name):
                n += 1
                for k in range(3):
                    i["M"][k][3] += d[k]
        if not n:
            raise SystemExit(f"dimensions.py: nothing is called {name!r}, so this fault was not planted")
        return m

    def other(old, new):
        """Another component of the same kind takes its place"""
        m = copy.deepcopy(data)
        c = copy.deepcopy(next(c for c in m["components"] if c["name"].startswith(old)))
        c["name"] = new
        for i in m["instances"]:
            if i["comp"].startswith(old):
                i["comp"] = new
        m["components"].append(c)
        return m

    def without(which):
        parts = [p for p in data["parts"] if not which(p["name"])]
        if len(parts) == len(data["parts"]):
            raise SystemExit("dimensions.py: a planted fault finds nothing to take away, so it was not planted.")
        return {**data, "parts": parts}

    cases = {
        "the roof of the suites reaches 0.3 m nearer to the neighbour": (moved("Roof suites", (-0.3, 0, 0)), "left boundary"),
        "the garden wall is 0.3 m higher": (moved("Garden wall, left 5", (0, 0, 0.3)), "Garden wall"),
        "one tread of the stair lies 20 mm too high": (moved("Stair to the upper room, tread 6", (0, 0, 0.02)), "difference between two risers"),
        "the rail of the balcony is 0.2 m too low": (moved("Rail of the balcony, sea, bar", (0, 0, 0), -0.2), "balcony, sea: height"),
        "a bar of the rail of the balcony is missing": (without(lambda n: n == "Rail of the balcony, sea, bar 12"), "gap between"),
        "the parents get a bed of 1.80 x 2.00": (other("Bed 183 x 203", "Bed 180 x 200"), "Bed of the parents"),
        "the posts are 50 mm thicker than shops sell": (moved("Post 3", (0, 0, 0)), None),
        "a basin stands before the pan of the WC, and one before the grandparents'": (None, "900 x 1200"),
        "the pool lies 1 m nearer to the boundary": (None, "swimming pool"),
    }
    thick = copy.deepcopy(data)
    for p in thick["parts"]:
        if p["name"].startswith("Post 3"):
            c = np.array(p["outline"], float)
            mid = (c.min(0) + c.max(0)) / 2
            p["outline"] = [[mid[0] + (x - mid[0]) * 1.36, mid[1] + (y - mid[1]) * 1.36, z] for x, y, z in p["outline"]]
    cases["the posts are 50 mm thicker than shops sell"] = thick, "Post 3"
    both = moved("Basin of the WC", (-0.9, -0.3, 0))
    for i in both["instances"]:
        if i["name"] == "Basin at the dining place":
            i["M"][0][3] -= 0.7
            i["M"][1][3] += 0.5
        if i["name"].startswith(("Basin of the grandparents",)):
            i["M"][0][3] += 0.9
            i["M"][1][3] += 0.5
        if i["name"].startswith(("Basin of the parents", "Basin 1", "Basin 2", "Basin of the guests", "Basin of the helper")):
            near = next(q for q in both["instances"] if q["name"] == i["name"].replace("Basin", "Toilet"))
            for k in range(2):
                i["M"][k][3] = near["M"][k][3] - near["M"][k][1] * 0.6
    cases["a basin stands before the pan of the WC, and one before the grandparents'"] = both, "900 x 1200"
    unmarked = copy.deepcopy(data)
    for c in unmarked["components"]:
        if c["name"].startswith("Sliding glass "):
            c["body"] = [q for q in c["body"] if not q["name"].startswith("etched")]
    cases["the glass doors carry no band"] = unmarked, "a band marks the glass"
    cases |= {
        "an outer door has lost its catch": (without(lambda n: n.startswith("Catch a child cannot open")), "out of a child's reach"),
        "the pool gate has no closer": (without(lambda n: n == "Gate to the water, pool, closer"), "pool: closer"),
        "the glass beside the pool gate stands 30 mm further away": (
            moved("Glass fence to the pool, street, right 1", (0.03, 0, 0)),
            "widest slit within 450 mm",
        ),
        "the latch of the pool gate sits on the side of the house": (moved("Gate to the water, pool, latch", (0, -0.05, 0)), "latch of the pool gate"),
        "a bench stands beside the pool fence": (placed("Seat on the balcony", (6.0, P.GLASS_Y - 0.75, P.GARDEN)), "things to climb on"),
        "the pool gate by the pond has no closer": (without(lambda n: n == "Gate to the water, pool by the pond, closer"), "pool by the pond: closer"),
        "the glass at the end stands back on its wall": (moved("Glass at the end", (0, -0.1, 0)), "ledge outside"),
        "the showers get a tray of 40 mm": (moved("Shower", (0, 0, 0.04)), "lip of a shower"),
    }
    missed, whole = 0, {q[1] for q in look(data) if not q[3]}
    for name, (m, line) in cases.items():
        if m is None:
            keep, P.SWIM = P.SWIM, (P.SWIM[0] - 1, *P.SWIM[1:])
            found = [q[1] for q in look(data) if not q[3]]
            P.SWIM = keep
        else:
            found = [q[1] for q in look(m) if not q[3]]
        new = [q for q in found if q not in whole and line in q]
        missed += not new
        print(f"{'noticed' if new else 'MISSED '}  {name}: {'; '.join(new)[:110]}")
    return missed


if __name__ == "__main__":
    data = json.load(open(sys.argv[1], encoding="ascii"))
    if "--planted" in sys.argv:
        sys.exit(bool(planted(data)))
    lines = look(data)
    bad = [q for q in lines if not q[3]]
    for t, w, v, ok, limit, source in lines if "--all" in sys.argv else bad:
        print(f"{'fits ' if ok else 'NOT  '} {t:9} {w[:74]:74} {v:>12}   {limit}   [{source}]")
    print(f"{len(lines)} measured, {len(bad)} do not fit")
    print(*(f"  {t}: {sum(q[0] == t for q in lines)} measured, {sum(q[0] == t for q in bad)} do not fit" for t in dict.fromkeys(q[0] for q in lines)), sep="\n")
    sys.exit(bool(bad))
