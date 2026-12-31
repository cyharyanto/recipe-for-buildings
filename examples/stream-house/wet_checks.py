#!/usr/bin/env python3
"""Checks of all water, measured on the finished model.   python3 wet_checks.py MODEL.json [FOLDER] [--planted]

Nothing here reads wet.py. A pipe is a solid whose name is "<system> <run>.<n>": its axis and size are measured from its outline. Pipes
that meet are connected; from there every check walks: from a roof edge to the back of the garden, from a fixture to the sewage shaft,
from the meter to a tap. Numbers that are assumed stand in ASSUMED and are printed with the results.
"""

import collections
import copy
import heapq
import json
import math
import pathlib
import re
import sys

import numpy as np
import plan as P
import through
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

ASSUMED = dict(
    rain=340.0,  # mm/h over 5 minutes, about 1 in 100 years at Cairns. Read the design rainfall of the Bureau of Meteorology for the place
    downpipe=6.5,  # L/s that a downpipe of 100 mm takes from a gutter with its own outlet
    mains=350.0,  # kPa at the meter, the least. Ask the water supplier
    residual=150.0,  # kPa left at the highest shower
    wait=15.0,  # s until the hot water arrives
    flows=dict(shower=0.117, basin=0.075, sink=0.10, other=0.10),  # L/s
    persons_litres=2000.0,  # L of waste water a day, about eleven people
    storage_hours=8.0,
    heatpump_bed=4.0,  # m between an outdoor machine and a bed
)
NOT_CALCULATED = (
    "hydraulic grade of the storm system under surcharge, pipe friction beyond the simple estimate, water hammer, thermal expansion, pump curves, "
    "pool chemistry, oxygen of the pond"
)
OPEN = "lawful point of discharge, sewer connection and level, rainfall of the Bureau of Meteorology, mains pressure, survey, soil and ground water"
# 100 m from the sea: what the drawings name. To be confirmed by each supplier against their distance rule for surf
MATERIALS = (
    "gutters and downpipes of prefinished marine-grade aluminium; brackets, clips, screws, outlet guards, grates and lid frames of stainless steel 316; "
    "buried pipes of uPVC and PE; valves of dezincification-resistant brass; heat pumps and pumps outdoors with a marine coating"
)
NAME = re.compile(r"^(SW|DP|WS|RM|VT|C|RW|H|HR|ST|AIR|PL) (.+)\.(\d+)$")
FAMILY = dict(SW="rain", DP="rain", WS="waste", RM="pumped", VT="vent", C="cold", RW="tank water", H="hot", HR="hot ring", ST="pond", AIR="air", PL="pool")
INSIDE_DIAMETER = {0.040: 0.0327, 0.032: 0.026, 0.025: 0.020, 0.020: 0.0154, 0.016: 0.012}


# ---------------------------------------------------------------- solids
class Solid:
    def __init__(self, p):
        self.p, self.name, self.tag, self.mat = p, p["name"], p["tag"], p["material"]
        o = np.array(p["outline"], float)
        self.o, self.v = o, np.array(p["vec"], float)
        both = np.vstack([o, o + self.v])
        self.lo, self.hi = both.min(0), both.max(0)
        n = sum(np.cross(o[i], o[(i + 1) % len(o)]) for i in range(len(o)))
        self.n = n / (np.linalg.norm(n) or 1)
        self.drop = int(np.argmax(np.abs(self.n)))
        keep = [k for k in range(3) if k != self.drop]
        self.keep = keep
        self._poly = None

    @property
    def poly(self):
        if self._poly is None:
            self._poly = Polygon(self.o[:, self.keep], [np.array(h, float)[:, self.keep] for h in self.p["holes"]]).buffer(0)
        return self._poly

    def has(self, q, grow=0.0):
        if np.any(q < self.lo - grow) or np.any(q > self.hi + grow):
            return False
        d = float(self.v @ self.n)
        if abs(d) < 1e-9:
            return False
        t = float((q - self.o[0]) @ self.n) / d
        if not -0.002 <= t <= 1.002:
            return False
        r = q - self.v * t
        return self.poly.buffer(0.002 + grow).contains(Point(*r[self.keep]))

    def plumb(self, x, y, grow=0.0):
        """From what height to what height a plumb line at this place runs through a plate that lies or slopes, or None"""
        if self.drop != 2 or np.any(np.abs(self.v[:2]) > 1e-6) or not self.poly.buffer(grow).contains(Point(x, y)):
            return None
        z = float(self.o[0][2] - (self.n[0] * (x - self.o[0][0]) + self.n[1] * (y - self.o[0][1])) / self.n[2])
        return min(z, z + float(self.v[2])), max(z, z + float(self.v[2]))

    @property
    def mid(self):
        return (self.lo + self.hi) / 2


class Pipe:
    def __init__(self, s):
        self.s = s
        m = NAME.match(s.name)
        self.sys, self.run = m.group(1), m.group(2)
        self.family = FAMILY[self.sys]
        self.a = s.o.mean(0)
        self.b = self.a + s.v
        self.r = float(np.linalg.norm(s.o[0] - self.a))
        self.L = float(np.linalg.norm(s.v))

    def near(self, q):
        t = float(np.clip((q - self.a) @ self.s.v / (self.L**2 or 1), 0, 1))
        return float(np.linalg.norm(self.a + self.s.v * t - q)), t

    @property
    def od(self):
        return round(2 * self.r, 3)


class Model:
    def __init__(self, data):
        self.all = [Solid(p) for p in data["parts"]]
        self.pipes = [
            Pipe(s) for s in self.all if s.tag[:2] in ("20", "21", "22", "23", "24", "25", "26") and NAME.match(s.name) and not s.name.startswith("Sleeve")
        ]
        self.other = [s for s in self.all if not NAME.match(s.name)]
        plates = []
        for s in self.all:
            if s.tag in ("01 Ground", "02 Floors") and abs(s.v[2]) > 1e-6 and math.hypot(*s.v[:2]) < 1e-6:
                if s.name.startswith(
                    ("Stair to", "Way across", "Bridge", "Stone in", "Seat", "Bird", "Step", "Kerb", "Low wall", "Floor of the upper", "Floor of the balc")
                ):
                    continue
                k = np.linalg.lstsq(np.c_[s.o[:, :2], np.ones(len(s.o))], s.o[:, 2] + max(0, s.v[2]), rcond=None)[0]
                plates.append((s, k))
        self.plates = plates
        self.cells = collections.defaultdict(list)
        for s in self.other:
            for i in range(int(math.floor(s.lo[0])), int(math.floor(s.hi[0])) + 1):
                for j in range(int(math.floor(s.lo[1])), int(math.floor(s.hi[1])) + 1):
                    self.cells[i, j].append(s)

    def named(self, *starts):
        return [s for s in self.all if s.name.startswith(starts)]

    def one(self, name):
        got = [s for s in self.all if s.name == name or s.name.startswith(name + " ")]
        if not got:
            return None
        lo = np.min([s.lo for s in got], axis=0)
        hi = np.max([s.hi for s in got], axis=0)
        return lo, hi

    def at(self, q):
        return self.cells.get((int(math.floor(q[0])), int(math.floor(q[1]))), [])

    def ground(self, x, y):
        q = Point(x, y)
        hit = [
            float(k @ (x, y, 1))
            for s, k in self.plates
            if s.lo[0] - 0.01 <= x <= s.hi[0] + 0.01 and s.lo[1] - 0.01 <= y <= s.hi[1] + 0.01 and s.poly.buffer(0.001).contains(q)
        ]
        return max(hit) if hit else P.land(y)


# ---------------------------------------------------------------- the network
class Net:
    """The pipes of some systems as a graph. Ends that meet are one node; an end on the side of a pipe cuts it there."""

    def __init__(self, model, systems, fittings=()):
        self.pipes = [p for p in model.pipes if p.sys in systems]
        pts = []

        def node(q):
            for i, o in enumerate(pts):
                if abs(o[0] - q[0]) < 0.03 and abs(o[1] - q[1]) < 0.03 and abs(o[2] - q[2]) < 0.03:
                    return i
            pts.append(q)
            return len(pts) - 1

        ends = [(node(p.a), node(p.b)) for p in self.pipes]
        cuts = collections.defaultdict(list)
        lo = np.array([np.minimum(p.a, p.b) - 0.15 for p in self.pipes]) if self.pipes else np.zeros((0, 3))
        hi = np.array([np.maximum(p.a, p.b) + 0.15 for p in self.pipes]) if self.pipes else np.zeros((0, 3))
        for i, q in enumerate(list(pts)):
            for k in np.nonzero(np.all((q >= lo) & (q <= hi), axis=1))[0]:
                p = self.pipes[k]
                if i in ends[k]:
                    continue
                d, t = p.near(q)
                if d < p.r + 0.012 and 0.0 < t < 1.0:
                    cuts[k].append((t, i))
        self.edges = []  # (node, node, pipe, length)
        for k, p in enumerate(self.pipes):
            chain = [(0.0, ends[k][0]), *sorted(cuts[k]), (1.0, ends[k][1])]
            for (t0, u), (t1, v) in zip(chain, chain[1:]):
                if u != v:
                    self.edges.append((u, v, p, (t1 - t0) * p.L))
        self.pts = pts
        # ends inside one fitting are joined by it
        for f in fittings:
            inside = [i for i, q in enumerate(pts) if np.all(q >= f[0] - 0.03) and np.all(q <= f[1] + 0.03)]
            for v in inside[1:]:
                self.edges.append((inside[0], v, None, float(np.linalg.norm(pts[v] - pts[inside[0]]))))
        self.adj = collections.defaultdict(list)
        for e, (u, v, p, length) in enumerate(self.edges):
            self.adj[u].append((v, e))
            self.adj[v].append((u, e))

    def inside(self, lo, hi, grow=0.0):
        return [i for i, q in enumerate(self.pts) if np.all(q >= lo - grow) and np.all(q <= hi + grow)]

    def paths(self, start, downhill=False):
        """From the start nodes: distance to every node and the edge by which it was reached"""
        dist = {i: 0.0 for i in start}
        by = {}
        heap = [(0.0, i) for i in start]
        heapq.heapify(heap)
        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u]:
                continue
            for v, e in self.adj[u]:
                p = self.edges[e][2]
                if downhill and p is not None and rise(self, e, u) > 0.003 and not p.run.startswith("charged"):
                    continue
                nd = d + self.edges[e][3]
                if nd < dist.get(v, 1e18):
                    dist[v], by[v] = nd, (u, e)
                    heapq.heappush(heap, (nd, v))
        return dist, by

    def way(self, by, v):
        out = []
        while v in by:
            u, e = by[v]
            out.append((u, v, self.edges[e][2], self.edges[e][3]))
            v = u
        return out[::-1]


def rise(net, e, u):
    """How much the pipe of this edge climbs when one goes along it from node u"""
    a, b, p, length = net.edges[e]
    d = p.s.v / p.L
    forward = float((net.pts[b if u == a else a] - net.pts[u]) @ d)
    return float(d[2]) * length * (1 if forward > 0 else -1)


def box_of(model, *names):
    return [(s.lo, s.hi) for s in model.named(*names)]


# ---------------------------------------------------------------- fixtures, read from the model
def fixtures(model):
    """name -> (footprint lo, hi, floor, {system: how many ends}, waste ends)"""
    out = {}

    def add(name, box, floor, needs, waste):
        out[name] = dict(lo=box[0], hi=box[1], floor=floor, needs=needs, waste=waste)

    floor_of = lambda b, name: P.U if name.endswith("above") else model.ground((b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2)
    seen = set()
    for s in model.all:
        if s.tag != "09 Things" or not s.name.startswith(("Shower", "Toilet", "Basin")):
            continue
        m = re.match(r"((?:Shower|Toilet|Basin)(?: of the (?:parents|grandparents|guests|helper|WC)| \d| above| at the dining place))\b", s.name)
        if not m:
            continue
        name = m.group(1)
        if name in seen:
            continue
        seen.add(name)
        b = model.one(name)
        if name.startswith("Toilet"):
            add(name, b, floor_of(b, name), {"RW": 1}, 1)
        else:
            add(name, b, floor_of(b, name), {"C": 1, "H": 1}, 1)
    # the things of the kitchens and the laundry stand where plan.py says, for every trade
    needs = {
        "Sink": ({"C": 1, "H": 1}, 1),
        "Dishwasher": ({"C": 1}, 1),
        "Washing machine": ({"C": 1, "RW": 1}, 1),
        "Laundry tub": ({"C": 1, "H": 1}, 1),
        "Fridge of the kitchen": ({"C": 1}, 0),
    }
    for name, (x, y) in P.SPOTS.items():
        kind = next((k for k in needs if name.startswith(k)), None)
        if kind:
            floor = model.ground(x, y)
            box = (np.array((x - 0.28, y - 0.30, floor)), np.array((x + 0.28, y + 0.30, floor + 0.9)))
            add(name, box, floor, *needs[kind])
    b = model.one("Small kitchen of the apartment")
    if b:
        add("Small kitchen of the apartment", b, floor_of(b, "Small kitchen of the apartment"), {"C": 1, "H": 1}, 1)
    b = model.one("Head of the outdoor shower, brass")
    if b:
        lo, hi = b[0].copy(), b[1].copy()
        lo[0], hi[0] = 0.1, 0.6
        add("Outdoor shower", (lo, hi), model.ground(0.45, 38.4), {"C": 1, "H": 1}, 1)
    return out


def ends_in(net, f, above=1.7, below=0.45):
    lo = np.array((f["lo"][0] - 0.14, f["lo"][1] - 0.14, f["floor"] - below))
    hi = np.array((f["hi"][0] + 0.14, f["hi"][1] + 0.14, f["floor"] + above))
    deg = {i: len(net.adj[i]) for i in net.inside(lo, hi)}
    return [i for i, n in deg.items() if n == 1]


# ---------------------------------------------------------------- checks. Each returns (faults, lines that tell what was measured)
def eaves(model):
    out = []
    for s in model.all:
        if s.tag != "06 Roof" or not s.name.startswith(("Roof ", "Porch roof")) or "gate" in s.name:
            continue
        e = float(s.o[:, 2].min())
        poly = Polygon(s.o[:, :2])
        edges = []
        for a, b in zip(s.o, np.roll(s.o, -1, axis=0)):
            d = b[:2] - a[:2]
            length = float(np.linalg.norm(d))
            if length < 0.12 or abs(a[2] - e) > 0.012 or abs(b[2] - e) > 0.012:
                continue
            # a face of a roof that was cut short has its lowest edge higher up; only the true eaves of the terraces count
            cut = s.name.split()[1].strip(",") in P.TIMBER_TO  # its sheet ends short of the eave of its plane
            if not cut and not any(-0.025 <= e - z <= 0.06 for z in [*P.EAVES.values(), P.PORCH[4]]):  # the sheet lies a batten above the plane
                continue
            n = np.array((d[1], -d[0])) / length
            if poly.contains(Point(*((a[:2] + b[:2]) / 2 + 0.03 * n))):
                n = -n
            edges.append((a, b, n, length))
        if edges:
            out.append((s.name, poly.area, e, edges))
    return out


OF_A_GUTTER = ("Gutter ", "Stop end of", "Bracket of", "Outlet of", "DP ")  # what belongs in the room of a gutter


def in_the_channel(model, gutters_):
    """(gutter, thing) for everything that stands inside a gutter and is no part of it. A gutter is a thin shell: what passes down its middle
    touches almost none of its metal, so the room inside is asked, not the steel"""
    out = []
    for g in gutters_:
        if len(g.o) != 8:
            continue
        inside = [g.o[k] for k in (7, 6, 5, 4)]
        mid = np.mean(inside, axis=0)
        inside = [[float(c + 0.001 * np.sign(m - c)) for c, m in zip(q, mid)] for q in inside]  # a hair off the steel
        room = dict(g.p, name="channel", outline=inside, holes=[])
        lo, hi = np.min(inside, axis=0) + np.minimum(g.v, 0), np.max(inside, axis=0) + np.maximum(g.v, 0)
        near = [s for s in model.all if not s.name.startswith(OF_A_GUTTER) and np.all(s.lo < hi) and np.all(s.hi > lo)]
        if not near:
            continue
        parts = [room, *[s.p for s in near]]
        solids = through.Solids({"parts": parts, "materials": {q["material"]: [0, 0, 0, 1] for q in parts}})  # only the shapes are asked
        channel = solids.manifold(0)
        for k in range(1, len(solids.all)):
            if (channel ^ solids.manifold(k)).volume() > 2e-6:
                out.append((g.name, solids.names[k]))
    return out


def buried(model, own, at_, e):
    """Whether another roof runs into the eave here: then no gutter can hang, and the water runs on over that roof. A wall is no such thing:
    water that falls between a wall and a sheet has to be led away by a gutter like any other"""
    face = own.split(",")[0].split()[-1]  # the roof of which the eave is one side
    others = [s for s in model.named("Roof ") if s.tag == "06 Roof" and s.name.split()[1].strip(",") != face]
    near = [s for s in others if np.all(s.lo[:2] - 0.15 < at_[:2]) and np.all(s.hi[:2] + 0.15 > at_[:2])]
    around = [np.array((at_[0] + i, at_[1] + j)) for i in (-0.06, 0, 0.07) for j in (-0.06, 0, 0.07)]  # anywhere in the gutter's width
    met = [s.plumb(*q, 0.03) for s in near for q in around]
    return any(z and z[0] < e + 0.19 and z[1] > e - 0.11 for z in met)


class Run:
    """One gutter as it is drawn: the ground it covers, and its lip, which falls straight from one end to the other"""

    def __init__(self, s):
        o, v = s.o, s.v
        self.name = s.name
        self.foot = Polygon([o[1][:2], o[2][:2], o[2][:2] + v[:2], o[1][:2] + v[:2]])
        self.a = (o[1][:2] + o[2][:2]) / 2
        self.along = v[:2]
        self.z, self.fall = float(o[0][2]), float(v[2])

    def lip(self, p):
        t = float(np.clip(np.dot(np.array(p[:2]) - self.a, self.along) / np.dot(self.along, self.along), 0, 1))
        return self.z + self.fall * t

    def low(self):
        return self.z + min(0.0, self.fall)


def joins(runs):
    """What the water can do as the gutters are drawn: falls[i] = the gutters that gutter i empties into (they meet at its low end, over more
    than a corner point, and the other lies no higher), meets[i] = every gutter it touches, where water that is backed up finds its way"""
    falls, meets = [[] for _ in runs], [[] for _ in runs]
    for i, g in enumerate(runs):
        wide = g.foot.buffer(0.004)
        for j, h in enumerate(runs):
            if i == j or not wide.intersects(h.foot):
                continue
            seam = wide.intersection(h.foot)
            if seam.area < 4e-5:  # a corner point or less: nothing runs through it
                continue
            p = np.array(seam.centroid.coords[0])
            here, there = g.lip(p), h.lip(p)
            if abs(here - there) > 0.08:
                continue
            meets[i].append(j)
            if here <= g.low() + 0.002 and there <= here + 0.0015:
                falls[i].append(j)
    return falls, meets


def loose_downpipes(model):
    """A downpipe is held wherever it is in the open air: by a clip, by its box, or by the ground or the floor that it goes into. Between two of
    these a storm finds no more than 1.4 m of pipe. Assumed, as the clips are drawn: ask who makes the pipe"""
    faults = []
    held = {}
    for s in model.named("Clip of downpipe ", "Box of hoop pine around downpipe "):
        held.setdefault(s.name.split(" downpipe ")[1].split()[0].strip(","), []).append(s)
    floors = [s for s in model.all if s.tag[:2] in ("01", "02", "07")]
    for s in model.named("DP D"):
        key = s.name.split()[1].split(".")[0]
        if abs(s.v[2]) < 0.9 * np.linalg.norm(s.v) and s.hi[2] - s.lo[2] < 1.0:  # a neck or an elbow hangs between two pipes
            continue
        spans = [(s.lo[2], s.lo[2]), (s.hi[2], s.hi[2])]
        spans += [(q.lo[2], q.hi[2]) for q in held.get(key, [])]
        spans += filter(None, (q.plumb(*s.mid[:2], 0.05) for q in floors))
        top = None
        for a, b in sorted(spans):
            if top is not None and a - top > 1.4:
                faults.append(f"gutters: nothing holds '{s.name}' over {a - top:.1f} m, from {top:.2f} to {a:.2f}")
            top = b if top is None else max(top, b)
    return faults


def gutters(model):
    faults, lines = [], []
    gut = [s for s in model.all if s.tag == "20 Gutters" and s.name.startswith("Gutter ")]
    faults += [f"gutters: '{what}' stands in the channel of '{name}'" for name, what in sorted(set(in_the_channel(model, gut)))]
    rails = [s for s in model.named("Rail of", "Post of the stair roof", "Steel of the stair roof") if "base plate" not in s.name]
    # where gutter and balustrade cut each other, water stands in timber. The gutter of the stair roof itself hangs on that frame
    for g in model.named("Gutter ", "Bracket of gutter", "Outlet of gutter"):
        if "roof over the stair" in g.name:
            continue
        near = next((r for r in rails if np.all(g.lo - 0.01 < r.hi) and np.all(r.lo - 0.01 < g.hi)), None)
        if near:
            faults.append(f"gutters: '{g.name}' is nearer than 10 mm to '{near.name}'")
    runs = [Run(s) for s in gut if len(s.o) == 8 and not s.name.startswith("Gutter of")]  # the two small roofs have their own, below
    falls, meets = joins(runs)
    outlets = {s.name.split()[-1]: s.mid for s in model.named("Outlet of gutter, leaf guard")}
    where = {}  # outlet -> the gutters it empties
    for k, p in outlets.items():
        where[k] = [
            i for i, g in enumerate(runs) if g.foot.buffer(0.01).contains(Point(*p[:2])) and 0.04 < g.lip(p) - p[2] < 0.14 and g.lip(p) <= g.low() + 0.002
        ]
        if not where[k]:
            faults.append(f"gutters: outlet {k} is not at the low end of a gutter")

    def way(i, blocked, graph):
        """The outlet that the water in gutter i comes to, by the fewest gutters"""
        seen, front = {i}, [i]
        while front:
            for j in front:
                k = next((k for k, at_ in where.items() if j in at_ and k != blocked), None)
                if k:
                    return k
            front = [v for j in front for v in graph[j] if v not in seen and not seen.add(v)]
        return None

    for i, g in enumerate(runs):
        if way(i, None, falls) is None:
            faults.append(f"gutters: the water in '{g.name}' has no way down that falls all the way to a downpipe")

    # an end of a gutter is closed, or another gutter goes on there
    ends = [s.mid for s in model.named("Stop end of gutter")]
    for s in gut:
        for at_, along in ((s.o, s.v), (s.o + s.v, -s.v)):
            d = along / np.linalg.norm(along)
            low_ = (at_[1] + at_[2]) / 2
            on = any(
                o is not s and np.all(o.lo - 0.001 < low_ - 0.008 * d + (0, 0, 0.05)) and np.all(o.hi + 0.001 > low_ - 0.008 * d + (0, 0, 0.05)) for o in gut
            )
            if not on and not any(np.linalg.norm(q - low_) < 0.09 for q in ends):
                faults.append(f"gutters: '{s.name}' is open at its end near x {low_[0]:.2f} y {low_[1]:.2f}: the water runs out there")
    faults += loose_downpipes(model)
    for s in model.named("Roof saddle"):  # what runs down a saddle falls into the gutter at its low end, over its whole width
        if s.name.endswith((", end", "up the wall")):
            continue
        low_ = s.o[s.o[:, 2] < s.o[:, 2].min() + 0.002]
        a, b = low_[np.argmin(low_[:, 1])], low_[np.argmax(low_[:, 1])]
        into = [
            g
            for g in gut
            if all(g.lo[0] < q[0] < g.hi[0] and g.lo[1] - 0.001 < q[1] + e < g.hi[1] + 0.001 and 0 < q[2] - g.hi[2] < 0.15 for q, e in ((a, 0.01), (b, -0.01)))
        ]
        if not into:
            faults.append(f"gutters: what runs down '{s.name}' falls beside the gutter at x {a[0]:.2f} y {a[1]:.2f} to {b[1]:.2f}")

    samples, total = [], 0.0  # (gutter, inflow L/s, point)
    for name, area, e, edges in eaves(model):
        length = sum(k[3] for k in edges)
        q = area * ASSUMED["rain"] / 3600 / length
        total += area
        for a, b, n, L in edges:
            m = max(1, int(round(L / 0.1)))
            missing = 0
            for i in range(m):
                p = a + (b - a) * (i + 0.5) / m
                q_ = Point(*(p[:2] + 0.07 * n))
                got = next((j for j, g in enumerate(runs) if g.foot.buffer(0.01).contains(q_) and -0.09 < g.lip(p) - e < 0.05), None)
                missing += got is None and not buried(model, name, np.array((p[0] + 0.07 * n[0], p[1] + 0.07 * n[1], e - 0.09)), e)
                if got is not None:
                    samples.append((got, q * L / m, p))
            if missing > 1:
                faults.append(f"gutters: {missing * L / m:.1f} m of the eave of '{name}' has no gutter, near x {p[0]:.1f} y {p[1]:.1f}")
    # capacity of the gutter from its own section (Manning, fall 1 in 500, 30 mm below the lip stays free)
    inner, deep = 0.150 - 2 * 0.003, 0.110 - 0.030
    A, Pw = inner * deep, inner + 2 * deep
    cap = A / 0.012 * (A / Pw) ** (2 / 3) * math.sqrt(1 / 500) * 1000
    worst, worst_blocked, side = 0.0, 0.0, 0.0
    for blocked in [None, *where]:
        load, spill = collections.Counter(), 0.0
        for i, q, p in samples:
            k = way(i, blocked, falls) or way(i, blocked, meets)  # with its own way shut, the water rises and runs over
            if k is None:
                spill += q
            else:
                load[k] += q
        if blocked and spill > 1.0:
            faults.append(f"gutters: with outlet {blocked} blocked, {spill:.1f} L/s has no other way and overflows its gutter")
        for k, q in load.items():
            if blocked is None:
                worst = max(worst, q)
                side = max(side, q / 2)
            else:
                worst_blocked = max(worst_blocked, q)
            if q > ASSUMED["downpipe"] + 1e-6:
                faults.append(f"gutters: outlet {k} takes {q:.1f} L/s{' with ' + blocked + ' blocked' if blocked else ''}, more than {ASSUMED['downpipe']}")
            if q / 2 > cap:
                faults.append(f"gutters: at outlet {k} the gutter carries {q / 2:.1f} L/s from one side, its section takes {cap:.1f}")
    lines.append(f"roof area in plan {total:.0f} m2; at {ASSUMED['rain']:.0f} mm/h {total * ASSUMED['rain'] / 3600:.1f} L/s; {len(where)} outlets")
    lines.append(
        f"busiest outlet {worst:.1f} L/s, {worst_blocked:.1f} L/s with its neighbour blocked (downpipe {ASSUMED['downpipe']}); gutter section takes {cap:.1f} L/s each way, needs {side:.1f}"
    )
    return sorted(set(faults)), lines


def gravity(path, least, what, faults):
    """Falls along a path, in the direction of flow, measured on the axes of the pipes. Returns the flattest fall met"""
    flattest = 9.0
    for u, v, p, L in path:
        if p is None or p.L < 0.25 or p.run.startswith("charged"):  # a charged line stays full and is driven by the head
            continue
        flat = math.hypot(*p.s.v[:2])
        if flat < 2 * abs(p.s.v[2]):  # it goes down more than along
            continue
        s = abs(float(p.s.v[2])) / max(flat, 1e-6)
        flattest = min(flattest, s)
        if s < least(p) - 0.0004:
            faults.append(f"{what}: '{p.sys} {p.run}' falls 1 in {1 / s if s > 0 else float('inf'):.0f} over {flat:.2f} m, needs 1 in {1 / least(p):.0f}")
    return flattest


def rooted(net):
    return net


def storm(model):
    faults, lines = [], []
    fittings = box_of(model, "First flush pit", "Spreader at the end")
    net = rooted(Net(model, ("SW", "DP"), fittings))
    tank = model.one("Rainwater tank under the cars, walls")
    spread = model.one("Spreader at the end of the garden, gravel")
    ends = set(net.inside(spread[0], spread[1], 0.05))
    into_tank = set(net.inside(tank[0] + (0, 0, 0), tank[1] + (0, 0, 0.0)))
    flattest, longest = 9.0, 0.0
    starts = [
        (f"downpipe under outlet {s.name.split()[-1]}", s.lo - (0.05, 0.05, 0.15), s.hi + (0.05, 0.05, 0.05))
        for s in model.named("Outlet of gutter, leaf guard", "Outlet of the balcony tray", "Outlet of a small roof")
    ]
    starts += [
        (s.name.replace(", grate", ""), s.lo - (0, 0, 1.3), s.hi)
        for s in model.all
        if s.name.endswith(", grate") and s.name.startswith(("Court pit", "Pit of the side"))
    ]
    starts += [
        (s.name.replace(", grate", ""), s.lo - (0.05, 0.05, 0.6), s.hi + (0.05, 0.05, 0))
        for s in model.all
        if s.name.startswith("Channel drain") and s.name.endswith("grate")
    ]
    n_tank = 0
    for what, lo, hi in starts:
        first = net.inside(lo, hi)
        if what.startswith("downpipe"):
            first = [i for i in first if any(net.edges[e][2] is not None and net.edges[e][2].sys == "DP" for _, e in net.adj[i]) and len(net.adj[i]) == 1]
        dist, by = net.paths(first, downhill=True)
        goal = [i for i in (into_tank | ends) if i in dist]
        if not goal:
            faults.append(f"storm: no way downhill from {what} to the tank or the back of the garden")
            continue
        to = min(goal, key=dist.get)
        n_tank += to in into_tank
        longest = max(longest, dist[to])
        flattest = min(flattest, gravity(net.way(by, to), lambda p: 1 / 200 if p.od >= 0.15 else 1 / 100, "storm", faults))
    for floor in model.named("Pit of the side way", "Court pit"):
        if not floor.name.endswith(", floor"):
            continue
        pit = floor.name.removesuffix(", floor")
        lid = model.one(f"{pit}, grate")
        lo, hi = floor.lo, np.array((floor.hi[0], floor.hi[1], lid[1][2]))
        for p in model.pipes:
            if p.sys not in ("SW", "DP") and any(np.all(q > lo) and np.all(q < hi) for q in (p.a + p.s.v * t for t in np.linspace(0, 1, int(p.L / 0.02) + 2))):
                faults.append(f"storm: '{p.sys} {p.run}' passes through '{pit}', which is for the rain alone")
    charged = [p for p in model.pipes if p.run.startswith("charged")]
    point = model.one("Flushing point of the charged lines")
    if charged and (point is None or point[0][2] > min(min(p.a[2], p.b[2]) for p in charged) + 0.05):
        faults.append("storm: the charged lines have no flushing point at their lowest, so the water stands in them and they silt up")
    low = max((net.pts[i][2] for i in ends), default=9)
    if low < P.land(P.DEEP) - 0.05:
        faults.append("storm: the outlet lies below the ground beyond the plot")
    lines.append(
        f"{len(starts)} inlets walked to their end, {n_tank} of them into the tank; flattest fall 1 in {1 / flattest:.0f}; longest way {longest:.0f} m"
    )
    # the court: each half has a pit, and culverts join the halves
    way = model.one("Way across the court")
    cul = [
        p
        for p in model.pipes
        if p.run.startswith("culvert")
        and min(p.a[1], p.b[1]) < way[0][1] + 0.02
        and max(p.a[1], p.b[1]) > way[1][1] - 0.02
        and max(p.a[2], p.b[2]) + p.r < way[1][2] - 0.02
    ]
    pits = [s for s in model.all if s.name.startswith("Court pit") and s.name.endswith("grate")]
    halves = {s.mid[1] > way[1][1] for s in pits}
    if len(halves) < 2 or len(cul) < 2:
        faults.append(f"storm: with one court pit blocked a half of the court has no way out ({len(pits)} pits, {len(cul)} culverts)")
    for s in pits:
        if s.hi[2] > P.COURT + 0.005:
            faults.append(f"storm: the grate of {s.name} stands above the soil of the court")
    lines.append(
        f"court: {len(pits)} pits on separate lines, {len(cul)} culverts under the way across; floors lie {1000 * (P.M - P.COURT):.0f} mm above its soil"
    )
    return sorted(set(faults)), lines


def waste(model):
    faults, lines = [], []
    net = rooted(Net(model, ("WS",)))
    shaft = model.one("Pumps for the waste water, shaft")
    goal = set(net.inside(shaft[0] - 0.02, shaft[1] + 0.02))
    air = Net(model, ("WS", "VT"), [shaft])
    vent_nodes = {i for u, v, p, L in air.edges if p is not None and p.sys == "VT" and p.s.v[2] > 0.5 for i in (u, v)}

    n, flattest, longest, worst_vent = 0, 9.0, 0.0, 0.0
    for name, f in fixtures(model).items():
        if not f["waste"]:
            continue
        first = ends_in(net, f, above=0.9)
        if len(first) < f["waste"]:
            faults.append(f"waste: '{name}' has {len(first)} waste pipes, needs {f['waste']}")
        for i in first:
            n += 1
            dist, by = net.paths([i], downhill=True)
            got = [g for g in goal if g in dist]
            if not got:
                faults.append(f"waste: no way downhill from '{name}' to the sewage shaft")
                continue
            to = min(got, key=dist.get)
            longest = max(longest, dist[to])
            flattest = min(flattest, gravity(net.way(by, to), lambda p: 1 / 60, "waste", faults))
            anyway, _ = air.paths(air.inside(net.pts[i] - 0.03, net.pts[i] + 0.03))
            near = min((d for k, d in anyway.items() if k in vent_nodes), default=1e9)
            worst_vent = max(worst_vent, near)
            if near > 10.0:
                faults.append(f"waste: the trap of '{name}' is {near:.1f} m from the next vent")
    lines.append(
        f"{n} waste pipes of fixtures walked to the shaft; flattest fall 1 in {1 / flattest:.0f}; longest {longest:.0f} m; farthest trap from a vent {worst_vent:.1f} m"
    )
    # vents out above the roof
    roofs = [
        (s, np.linalg.lstsq(np.c_[s.o[:, :2], np.ones(len(s.o))], s.o[:, 2] + s.v[2], rcond=None)[0])
        for s in model.all
        if s.tag == "06 Roof" and s.name.startswith("Roof")
    ]
    tops = []
    vn = Net(model, ("VT",))
    done = set()
    for start in range(len(vn.pts)):
        if start in done:
            continue
        group, _ = vn.paths([start])
        done |= set(group)
        top = max((vn.pts[i] for i in group), key=lambda q: q[2])
        names = {p.run for u, v, p, L in vn.edges if u in group and p is not None}
        if any("pond" in n for n in names):
            continue
        over = [float(k @ (top[0], top[1], 1)) for s, k in roofs if s.poly.buffer(0.01).contains(Point(*top[:2]))]
        if not over:
            faults.append(f"waste: the vent '{sorted(names)[0]}' comes out of no roof")
            continue
        tops.append(top[2] - max(over))
        if top[2] < max(over) + 0.15:
            faults.append(f"waste: the vent '{sorted(names)[0]}' ends {1000 * (top[2] - max(over)):.0f} mm above the roof, needs 150")
    if len(tops) < 6:
        faults.append(f"waste: only {len(tops)} vents come out of a roof")
    # the shaft keeps the waste of a power cut
    inlet = [net.pts[i][2] for i in goal if any(net.edges[e][2].sys == "WS" for _, e in net.adj[i] if net.edges[e][2] is not None)]
    z_in = min(inlet) if inlet else shaft[0][2]
    radius = (shaft[1][0] - shaft[0][0]) / 2
    litres = math.pi * radius**2 * max(0.0, z_in - shaft[0][2] - 0.45) * 1000
    hours = 24 * litres / ASSUMED["persons_litres"]
    if hours < ASSUMED["storage_hours"]:
        faults.append(f"waste: the shaft holds {litres:.0f} L below its inlet, {hours:.1f} h of a day; needs {ASSUMED['storage_hours']:.0f} h")
    lines.append(f"{len(tops)} vents, lowest {1000 * min(tops):.0f} mm above its roof; shaft keeps {litres:.0f} L above its pumps, {hours:.0f} h without power")
    # gully below the lowest floor
    org = model.one("Grate of the overflow relief gully")
    if org is None or org[1][2] > P.D - 0.149:
        faults.append("waste: the overflow relief gully is not 150 mm below the lowest floor")
    # inspection openings and cleanouts
    openings = model.named("Cover of inspection opening", "Cleanout cover")
    lines.append(f"{len(openings)} openings for a rod")
    main = [p for p in model.pipes if p.sys == "WS" and p.run == "main of the side way"]
    if len(openings) < 5 and main:
        faults.append("waste: fewer than five openings for a rod")
    return sorted(set(faults)), lines


SUPPLY = {"C": ("Water meter",), "RW": ("Submersible pressure pump",), "H": ("Heat pump for hot water",)}


def supply(model):
    faults, lines = [], []
    fx = fixtures(model)
    cabinets = [(s.lo, s.hi) for s in model.named("Manifold M") if "cabinet" in s.name]
    stores = [(s.lo - 0.3, s.hi + 0.3) for s in model.named("Heat pump for hot water")]
    joint = dict(C=cabinets, RW=cabinets + [(s.lo, s.hi) for s in model.named("Sediment filter")], H=cabinets + stores)
    nets = {k: rooted(Net(model, (k,), joint[k])) for k in SUPPLY}
    worst_p, worst_at, longest = 1e9, "", 0.0
    for sy_, net in nets.items():
        src = []
        for s in model.named(*SUPPLY[sy_]):
            src += net.inside(s.lo - 0.2, s.hi + 0.2)
        if sy_ == "C":
            src += net.inside(np.array((0.4, 0.55, -0.3)), np.array((1.0, 0.75, 0.6)))
        dist, by = net.paths(src)
        for name, f in fx.items():
            need = f["needs"].get(sy_, 0)
            if not need:
                continue
            got = [i for i in ends_in(net, f) if i in dist]
            if len(got) < need:
                faults.append(f"supply: '{name}' gets {len(got)} of {need} pipes of {FAMILY[sy_]} water from the source")
                continue
            for i in got:
                longest = max(longest, dist[i])
                if sy_ == "C":
                    loss = 0.0
                    for u, v, p, L in net.way(by, i):
                        if p is None:
                            continue
                        d = INSIDE_DIAMETER.get(p.od, p.od * 0.8)
                        q = {0.040: 0.9, 0.032: 0.5, 0.025: 0.4, 0.020: 0.2, 0.016: 0.12}.get(p.od, 0.3) / 1000
                        loss += 1.3 * 10.67 * L * q**1.852 / (140**1.852 * d**4.87) * 9.81
                    left = ASSUMED["mains"] - loss - 9.81 * (net.pts[i][2] - net.pts[dist and min(dist, key=dist.get)][2])
                    if left < worst_p:
                        worst_p, worst_at = left, name
    if worst_p < ASSUMED["residual"]:
        faults.append(f"supply: at '{worst_at}' {worst_p:.0f} kPa is left, needs {ASSUMED['residual']:.0f}")
    hoses = model.named("Hose tap")
    net = nets["RW"]
    src = []
    for s in model.named(*SUPPLY["RW"]):
        src += net.inside(s.lo - 0.2, s.hi + 0.2)
    dist, _ = net.paths(src)
    for s in hoses:
        if not any(i in dist for i in net.inside(s.lo - 0.08, s.hi + 0.08)):
            faults.append(f"supply: '{s.name}' has no water")
    lines.append(f"{len(fx)} places with water and {len(hoses)} hose taps walked from the meter, the tank and the stores; longest way {longest:.0f} m")
    lines.append(f"pressure left at the worst place ('{worst_at}') {worst_p:.0f} kPa of {ASSUMED['mains']:.0f} assumed at the meter")
    # hot water within seconds: the water that stands between the ring and the tap
    hot = nets["H"]
    ring = rooted(Net(model, ("HR",)))
    places = cabinets + stores
    on_ring = [
        i
        for i, q in enumerate(hot.pts)
        if any(np.linalg.norm(q - r) < 0.45 for r in ring.pts) and any(np.all(q >= lo - 0.05) and np.all(q <= hi + 0.05) for lo, hi in places)
    ]
    dist, by = hot.paths(on_ring)
    worst_w, worst_at = 0.0, ""
    for name, f in fx.items():
        if not f["needs"].get("H"):
            continue
        for i in ends_in(hot, f):
            if i not in dist:
                faults.append(f"hot water: '{name}' is on no ring")
                continue
            litres = sum(math.pi / 4 * INSIDE_DIAMETER.get(p.od, p.od * 0.8) ** 2 * L * 1000 for u, v, p, L in hot.way(by, i) if p is not None)
            kind = "shower" if "hower" in name else "basin" if name.startswith("Basin") else "sink"
            wait = litres / ASSUMED["flows"][kind]
            if wait > worst_w:
                worst_w, worst_at = wait, name
            if wait > ASSUMED["wait"]:
                faults.append(f"hot water: at '{name}' it comes after {wait:.0f} s ({litres:.1f} L stand in the pipe)")
    for k in ("front", "back"):
        s = model.one(f"Heat pump for hot water, {k}")
        a = ring.inside(s[0] - 0.3, s[1] + 0.3) if s else []
        if not a:
            faults.append(f"hot water: the ring of the {k} store does not come back to it")
    lines.append(f"hot water at the worst tap ('{worst_at}') after {worst_w:.0f} s, at {ASSUMED['flows']['shower'] * 60:.0f} L a minute for a shower")
    # valves
    for k in ("M1", "M2", "M3", "M4", "M5", "M6"):
        for s_ in ("C", "H", "RW"):
            if not model.named(f"Manifold {k}, valve {s_}"):
                faults.append(f"valves: manifold {k} has no valve for {FAMILY[s_]} water")
    for need in ("Stop valve, dual check", "Tempering valve", "Float valve of the top-up,", "Float valve of the top-up of the pond"):
        if not model.named(need):
            faults.append(f"valves: missing: {need}")
    # the air gap of the tank top-up
    gap = model.one("Float valve of the top-up, 100 mm above the overflow: the air gap")
    over = [p for p in model.pipes if p.run == "overflow of the tank"]
    if gap and over:
        level = max(p.a[2] for p in over) + over[0].r * 0
        if gap[0][2] - level < 0.04:
            faults.append(f"backflow: the air gap of the tank top-up is {1000 * (gap[0][2] - level):.0f} mm")
        lines.append(f"air gap of the tank top-up {1000 * (gap[0][2] - level):.0f} mm above the overflow")
    tank = model.one("Rainwater tank under the cars, walls")
    floor = model.one("Rainwater tank under the cars, floor")
    if tank and over and floor:
        level = max(p.a[2] for p in over)
        t = 0.15
        cubic = (tank[1][0] - tank[0][0] - 2 * t) * (tank[1][1] - tank[0][1] - 2 * t) * (level - floor[1][2])
        lines.append(f"tank holds {cubic:.1f} m3 below its overflow")
    return sorted(set(faults)), lines


def hidden(model):
    """No pipe in sight: every point of every pipe lies in the ground, in a wall, a cupboard, a ceiling or a roof space, or under water"""
    faults, lines = [], []
    pond = P.stream(*P.POOLS[-1][:2])
    upper = P.stream(*P.POOLS[0][:2])
    enclosures = [
        model.one(n)
        for n in (
            "Room of the pond, walls",
            "Machines of the swimming pool, in a box",
            "Pumps for the waste water, shaft",
            "Rainwater tank under the cars, walls",
        )
    ]
    ceil = [
        (s, np.linalg.lstsq(np.c_[s.o[:, :2], np.ones(len(s.o))], s.o[:, 2], rcond=None)[0])
        for s in model.all
        if s.name.startswith(("Ceiling ", "Flat ceiling")) and s.tag == "06 Roof"
    ]
    count, seen, spot = 0, collections.Counter(), {}
    cupboards = []
    for n in (
        "Kitchen row",
        "Second kitchen row",
        "Second kitchen row, sink",
        "Laundry row",
        "Cooking place outside",
        "Tall cupboards",
        "Small kitchen of the apartment",
    ):
        parts = [s for s in model.all if s.name.startswith(n + " ") and s.tag == "09 Things"]
        if parts:  # from the floor, behind its kick, to its top
            lo, hi = np.min([s.lo for s in parts], axis=0), np.max([s.hi for s in parts], axis=0)
            cupboards.append((lo - (0, 0, 0.11), hi))
    for n in (
        "Basin of the parents",
        "Basin of the grandparents",
        "Basin of the guests",
        "Basin 1",
        "Basin 2",
        "Basin of the helper",
        "Basin of the WC",
        "Basin at the dining place",
        "Basin above",
    ):
        if model.one(n):
            cupboards.append(model.one(n))  # a hanging vanity: inside it, and no lower
    for p in model.pipes:
        if (
            p.sys == "DP" or p.run.startswith(("culvert", "in the spreader", "weep", "to the hose tap")) or "Outdoor shower" in p.run
        ):  # taps and showers are meant to be seen
            continue
        m = max(2, int(p.L / 0.08) + 1)
        for t in np.linspace(0.02, 0.98, m):
            q = p.a + p.s.v * t
            count += 1
            x, y, z = q
            if z <= model.ground(x, y) + 0.012:
                continue
            if any(np.all(q >= e[0] - 0.02) and np.all(q <= e[1] + 0.02) for e in cupboards):  # inside a cupboard with its doors shut
                continue
            if any(e and np.all(q >= e[0] - 0.02) and np.all(q <= e[1] + 0.02) for e in enclosures):
                continue
            if any(s.has(q, 0.005) for s in model.at(q) if s.mat not in ("Water", "Pool water", "Falling water")):
                continue
            above = [float(k @ (x, y, 1)) for s, k in ceil if s.poly.buffer(0.1).contains(Point(x, y))]
            if above and z > min(above) - 0.01:
                continue  # a roof space, or above the roof where a vent comes out
            if p.sys == "VT":
                if above or y > 0:
                    over = [s for s in model.all if s.name.startswith("Roof") and s.tag == "06 Roof" and s.poly.contains(Point(x, y))]
                    if over and z > max(s.lo[2] for s in over):
                        continue
            if (pond.buffer(0.3).contains(Point(x, y)) and z <= P.POOLS[-1][2] + 0.01) or (
                upper.buffer(0.3).contains(Point(x, y)) and z <= P.POOLS[0][2] + 0.1
            ):
                continue
            if p.sys == "PL" and P.SWIM[0] - 0.4 <= x <= P.SWIM[1] + 0.4 and P.SWIM[2] - 0.4 <= y <= P.SWIM[3] + 0.4:
                continue
            seen[f"{p.sys} {p.run}"] += 1
            spot.setdefault(f"{p.sys} {p.run}", q.round(2).tolist())
    for run, n in seen.most_common():
        if n >= 2:
            faults.append(f"in sight: '{run}' for about {0.08 * n:.1f} m, from {spot[run]}")
    lines.append(f"{count} points along the pipes looked at")
    return faults, lines


def manifolds(model):
    """Each manifold is reached at one face of its wall without moving furniture"""
    faults = []
    furniture = [s for s in model.all if s.tag[:2] in ("09", "40")]
    for s in model.named("Manifold "):
        if "cabinet" not in s.name:
            continue
        axis = 0 if s.hi[0] - s.lo[0] < s.hi[1] - s.lo[1] else 1
        free = 0
        for way in (-1, 1):
            lo, hi = s.lo.copy(), s.hi.copy()
            if way < 0:
                lo[axis], hi[axis] = s.lo[axis] - 0.45, s.lo[axis] - 0.03
            else:
                lo[axis], hi[axis] = s.hi[axis] + 0.03, s.hi[axis] + 0.45
            lo[2] += 0.20  # one reaches over a low seat or a pan
            free += not any(np.all(f.lo < hi - 0.01) and np.all(f.hi > lo + 0.01) for f in furniture)
        if not free:
            faults.append(f"reach: '{s.name.split(' (')[0]}' has furniture before both of its faces")
    return faults, ["every manifold is reached at one face of its wall, past no furniture"]


def seg_dist(p, q):
    d1, d2, r = p.s.v, q.s.v, p.a - q.a
    a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    if a < 1e-9 or e < 1e-9:
        return 9.0
    b, c = d1 @ d2, d1 @ r
    den = a * e - b * b
    s = np.clip((b * f - c * e) / den, 0, 1) if den > 1e-9 else 0.0
    t = (b * s + f) / e
    if t < 0:
        t, s = 0.0, np.clip(-c / a, 0, 1)
    elif t > 1:
        t, s = 1.0, np.clip((b - c) / a, 0, 1)
    point = p.a + d1 * s
    return float(np.linalg.norm(point - q.a - d2 * t)), point


def may_pass(s, p):
    """What a pipe may pass in a sleeve: cast-in openings of slabs, beams and shells, and small holes in plates and joists. Never a pile,
    a post, a rod, a steel member, a truss or a lintel"""
    if s.name.startswith(("Low wall", "Ground beam", "Suspended slab", "Concrete shell", "Base under", "Bond beam", "Swimming pool, shell", "Footing beam")):
        return True
    return s.name.startswith(("Top plate", "Floor joist")) and p.od <= 0.066


def clashes(model):
    faults, lines = [], []
    frame = [s for s in model.other if s.tag[:2] in ("05", "13", "14") and not s.name.startswith("Sleeve")]
    doors = [s for s in model.other if s.tag.startswith("04")]
    below = [s for s in model.other if s.tag.startswith("12 ")]
    sleeves = model.named("Sleeve ")
    hits = collections.Counter()
    for p in model.pipes:
        lo, hi = np.minimum(p.a, p.b) - p.r, np.maximum(p.a, p.b) + p.r
        for group, what in ((frame, "goes through"), (doors, "stands in"), (below, "goes through")):
            for s in group:
                if np.any(hi < s.lo) or np.any(lo > s.hi):
                    continue
                for t in np.linspace(0, 1, max(3, int(p.L / 0.04))):
                    q = p.a + p.s.v * t
                    if s.has(q) and not (may_pass(s, p) and any(np.all(q >= z.lo - 0.02) and np.all(q <= z.hi + 0.02) for z in sleeves)):
                        hits[f"clash: '{p.sys} {p.run}' {what} '{s.name}'"] += 1
                        break
    faults += sorted(hits)
    # pipes of different families in one place
    boxes = [
        (s.lo - 0.05, s.hi + 0.05)
        for s in model.named(
            "Manifold M",
            "Room of the pond, walls",
            "Machines of the swimming pool, in a box",
            "Pumps for the waste water, shaft",
            "Heat pump for hot water",
            "Trap of",
            "Court pit",
            "Pit of the side",
            "First flush",
            "Water meter",
            "Rainwater tank",
            "Spreader",
        )
    ]
    pipes = model.pipes
    lo = np.array([np.minimum(p.a, p.b) - p.r for p in pipes])
    hi = np.array([np.maximum(p.a, p.b) + p.r for p in pipes])
    one = {"waste": "drain", "vent": "drain", "pumped": "pumped", "rain": "rain"}
    pairs = collections.Counter()
    where = {}
    for i, p in enumerate(pipes):
        over = np.nonzero(np.all((lo[i + 1 :] <= hi[i]) & (hi[i + 1 :] >= lo[i]), axis=1))[0] + i + 1
        for j in over:
            q = pipes[j]
            if one.get(p.family, p.family) == one.get(q.family, q.family):
                continue
            if {p.family, q.family} in ({"pool", "rain"}, {"pumped", "drain"}) and min(q.near(p.a)[0], q.near(p.b)[0], p.near(q.a)[0], p.near(q.b)[0]) < 0.02:
                continue  # a joint where one is meant to run into the other

            got = seg_dist(p, q)
            if isinstance(got, float):
                continue
            d, point = got
            if d < p.r + q.r - 0.006 and not any(np.all(point >= a) and np.all(point <= b) for a, b in boxes):
                key = tuple(sorted((f"{p.sys} {p.run}", f"{q.sys} {q.run}")))
                pairs[key] += 1
                where[key] = point
    for (a, b), n in sorted(pairs.items()):
        x, y, z = where[a, b]
        faults.append(f"clash: '{a}' and '{b}' share a place at x {x:.2f} y {y:.2f} z {z:.2f}")
    lines.append(
        f"{len(pipes)} lengths of pipe against {len(frame)} members, {len(doors)} parts of doors and windows, {len(below)} parts below ground, and each other; {len(sleeves)} sleeves"
    )
    # a sleeve wherever a pipe passes a wall of stone
    stone = [s for s in model.other if s.tag == "03 Walls" and s.mat == "Stone"]
    missing = 0
    for p in pipes:
        for s in stone:
            if np.any(np.maximum(p.a, p.b) < s.lo) or np.any(np.minimum(p.a, p.b) > s.hi):
                continue
            ts = [t for t in np.linspace(0, 1, max(3, int(p.L / 0.02) + 1)) if s.has(p.a + p.s.v * t, -0.006)]
            if ts and 0.05 < (ts[-1] - ts[0]) * p.L <= 0.45:
                q = p.a + p.s.v * (ts[0] + ts[-1]) / 2
                if not any(np.all(q >= z.lo - 0.02) and np.all(q <= z.hi + 0.02) for z in sleeves):
                    missing += 1
                    faults.append(f"sleeves: '{p.sys} {p.run}' passes '{s.name}' without one")
    return faults, lines


def seg_gap(a, b, s):
    """How far a pipe passes from a thin solid: the least distance from points along it to the box of the solid"""
    return min(float(np.linalg.norm(np.maximum(0, np.maximum(s.lo - q, q - s.hi)))) for q in (a + (b - a) * t for t in np.linspace(0, 1, 60)))


# the owner's wish, a line of the brief ("stream"): the pond is not deep. Sources for the depth: the state of Queensland, building a frog pond, 0.60 to
# 0.70 m (https://www.qld.gov.au/environment/plants-animals/animals/living-with/frogs/build-frog-pond); ANGFA, outdoor ponds for rainbowfish,
# 0.45 to 0.60 m (https://rainbowfish.angfa.org.au/keeping_and_caring/outdoor_ponds.html)
DEEPEST = dict(pond=0.72, stream=0.45)
SHELF = dict(deep=0.15, wide=0.25)  # along every bank: who steps or falls in stands, and gets out again
RUN = 0.5  # over any such run from the bank inwards the floor drops no more than it runs: 45 degrees, stepped floors averaged
DRY_DAY_MM = 5.0  # evaporation and splash of open water on a dry day in the tropics, a guess
FLOWS = dict(pond=10.0, stream=8.0)  # m3/h of the two pumps, chosen for this volume


def banks(floor_, level, k):
    """From the bank inwards, on the floor as built: a shelf first, and nowhere steeper than 45 degrees"""
    parts = [(q.poly.buffer(0.002), level - q.hi[2]) for q in floor_]
    basin = unary_union([p for p, _ in parts])
    basin = max(getattr(basin, "geoms", [basin]), key=lambda g: g.area)
    ring = basin.exterior
    deep_shelf, steep = [], []
    for i in range(int(ring.length / 0.3)):
        a, b = ring.interpolate(i * 0.3), ring.interpolate(i * 0.3 + 0.05)
        dx, dy = b.x - a.x, b.y - a.y
        n = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / n, dx / n
        if not basin.contains(Point(a.x + 0.03 * nx, a.y + 0.03 * ny)):
            nx, ny = -nx, -ny
        down = []  # the depth every 50 mm from the bank inwards
        for t in np.arange(0.02, 1.3, 0.05):
            q = Point(a.x + t * nx, a.y + t * ny)
            here = [d for p, d in parts if p.contains(q)]
            if not here:
                if not basin.contains(q):
                    break  # the other bank
                down.append(None)  # a pier stands here
                continue
            down.append(min(here))
        if any(d is not None and d > SHELF["deep"] + 0.005 for d in down[: int(SHELF["wide"] / 0.05)]):
            deep_shelf.append((a.x, a.y))
        step = int(RUN / 0.05)
        if any(p is not None and q is not None and q - p > RUN + 0.005 for p, q in zip([0.0, *down], [0.0, *down][step:])):
            steep.append((a.x, a.y))
    faults = []
    for got, what in (
        (deep_shelf, f"the shelf is deeper than {SHELF['deep']:.2f} m within {SHELF['wide']:.2f} m of the bank"),
        (steep, "the floor goes down steeper than 45 degrees"),
    ):
        if len(got) > 2:
            faults.append(f"pond: pool {k}: {what}, at {len(got)} places, first x {got[0][0]:.1f} y {got[0][1]:.1f}")
    return faults


def pond_shape_of_the_water(model, level):
    """Depth, volume, the two bottom drains and the skimmer, measured on the floor plates and the water"""
    faults, volume, area = [], 0.0, 0.0
    for k in range(1, len(P.POOLS) + 1):
        water = model.named(f"Water of pool {k}")
        top = max(q.hi[2] for q in water)
        area += sum(q.poly.area for q in water)
        floor_ = [q for q in model.named(f"Bed of pool {k}", f"Shelf of pool {k}") if q.poly.area > 0.15]
        every = model.named(f"Bed of pool {k}", f"Shelf of pool {k}")
        deepest = top - min(q.hi[2] for q in every)
        most = DEEPEST["pond" if k == len(P.POOLS) else "stream"]
        if deepest > most + 0.005:
            faults.append(
                f"pond: pool {k} is {deepest:.2f} m deep, more than {most:.2f} (Queensland, frog pond: 0.60-0.70 m; ANGFA, outdoor ponds: 0.45-0.60 m)"
            )
        faults += banks(every, top, k)
        volume += sum(q.poly.area * max(0.0, top - q.hi[2]) for q in floor_)
    floor_ = [q for q in model.named(f"Bed of pool {len(P.POOLS)}", f"Shelf of pool {len(P.POOLS)}")]
    y_mid = (min(q.lo[1] for q in floor_) + max(q.hi[1] for q in floor_)) / 2
    drains = model.named("Bottom drain of the pond")
    for name, lo_, hi_ in (("near", -1e3, y_mid), ("far", y_mid, 1e3)):
        half = box(0, lo_, 100, hi_)
        low_ = min(q.hi[2] for q in floor_ if q.poly.intersection(half).area > 0.15)
        here = [s for s in drains if lo_ <= (s.lo + s.hi)[1] / 2 < hi_]
        lowest = [q for q in floor_ if q.hi[2] < low_ + 0.005]
        if not any(s.lo[2] < low_ + 0.005 and any(q.poly.buffer(0.03).contains(Point(*(s.lo + s.hi)[:2] / 2)) for q in lowest) for s in here):
            faults.append(f"pond: no bottom drain lies at the lowest floor of the {name} half ({low_:.2f})")
    water = model.named(f"Water of pool {len(P.POOLS)}")
    skimmers = model.named("Skimmer of the pond")
    if not any(q.poly.intersects(box(*k.lo[:2], *k.hi[:2])) for k in skimmers for q in water):
        faults.append("pond: the skimmer does not reach the water")
    turn = volume / FLOWS["pond"]
    if turn > 2.0:
        faults.append(f"pond: its pump turns the water over in {turn:.1f} h, more than 2")
    lines = [
        f"pond and stream: {volume:.0f} m3 on {area:.0f} m2; pond pump {FLOWS['pond']:.0f} m3/h turns it in {turn:.1f} h, stream pump {FLOWS['stream']:.0f} m3/h; "
        f"a dry day takes about {area * DRY_DAY_MM:.0f} L (guess), topped up from the rain tank",
        "pond fish for the table: about 10 kg of grown fish, say 20 of half a kilo (a guess, held down by a night without power, not by the filter)",
    ]
    return faults, lines


HOLDS = 0.05  # round every pool something solid stands this much above the water: a ripple, a gust or a fish does not carry water into the bank


def rim_of_the_water(model):
    """Just outside each water's edge, something of the finished model reaches above the water; open only at the falls and at the overflow"""
    faults = []
    for k, (y0, y1, _) in enumerate(P.POOLS, 1):
        water = model.named(f"Water of pool {k}")
        level = max(q.hi[2] for q in water)
        ring = max(water, key=lambda q: q.poly.area).poly.buffer(0.05).exterior
        open_ = []
        for i in range(int(ring.length / 0.2)):
            x, y = ring.interpolate(i * 0.2).coords[0]
            at_a_fall = (k > 1 and y < y0 + 0.5) or (k < len(P.POOLS) and y > y1 - 0.35)
            at_the_overflow = k == len(P.POOLS) and 14.9 < x < 16.3 and y > 45.8
            if at_a_fall or at_the_overflow or any(q.poly.contains(Point(x, y)) for q in water):
                continue
            q = np.array((x, y, level + HOLDS - 0.006))
            if not any(s.has(q) for s in model.at(q) if not s.name.startswith("Water")):
                open_.append((x, y))
        if len(open_) > 2:
            faults.append(
                f"pond: round pool {k} nothing stands {1000 * HOLDS:.0f} mm above the water on {0.2 * len(open_):.1f} m of its edge, "
                f"first at x {open_[0][0]:.1f} y {open_[0][1]:.1f}"
            )
    return faults


def water_bodies(model):
    faults, lines = [], []
    pond_w = model.one(f"Water of pool {len(P.POOLS)}")
    level = pond_w[1][2]
    lip = model.one("Spillway of the pond, lip")
    bank = model.one("Bank of the pond")
    if lip is None:
        faults.append("pond: no spillway")
    else:
        if not level + 0.015 <= lip[1][2] <= bank[1][2] - 0.04:
            faults.append(f"pond: the lip of the spillway ({lip[1][2]:.2f}) is not between the water ({level:.2f}) and the bank ({bank[1][2]:.2f})")
        # what stands at the lip: cheeks and wires; a third of the gaps between them may be full of leaves
        stands = sorted((q.lo[0], q.hi[0]) for q in model.named("Comb of the spillway, wire", "Spillway of the pond, cheek"))
        gaps = [b[0] - a[1] for a, b in zip(stands, stands[1:])]
        width = sum(gaps) * 2 / 3
        if not stands or max(gaps) > 0.0101 or stands[0][0] > lip[0][0] + 0.001 or stands[-1][1] < lip[1][0] - 0.001:
            faults.append(f"pond: a foot or a ball gets through the comb of the spillway (widest gap {1000 * max(gaps, default=9):.0f} mm)")
        stones = model.named("Grate over the overflow of the pond")
        wires = model.named("Comb of the spillway")
        if len(stones) != 4:
            faults.append(f"pond: {len(stones)} of 4 stones cover the overflow")
        else:
            top = max(q.hi[2] for q in stones)
            back = max(q.hi[1] for q in stones)
            step = max(abs(top - model.ground(x, back + 0.005)) for x in (lip[0][0], lip[1][0]))
            if step > 0.015:
                faults.append(f"pond: the stones over the overflow stand {1000 * step:.0f} mm off the lawn")
            if max(q.hi[2] for q in wires) > min(q.lo[2] for q in stones) + 0.001 or min(q.lo[1] for q in wires) < min(q.lo[1] for q in stones) + 0.05:
                faults.append("pond: the comb of the spillway is seen from the pond")
        head = bank[1][2] - lip[1][2]
        takes = 1.6 * width * max(head, 0.0) ** 1.5 * 1000
        comes = 220 * ASSUMED["rain"] / 3600
        if takes < comes:
            faults.append(f"pond: the spillway takes {takes:.0f} L/s before the bank is wet, the rain brings {comes:.0f}")
        lines.append(
            f"pond: water {level:.2f}, lip {lip[1][2]:.2f}, bank {bank[1][2]:.2f}; spillway takes {takes:.0f} L/s with a third of its comb blocked, about {comes:.0f} L/s come"
        )
    # the overflow gets out of the plot: from its box, falling, through the low wall
    beyond = max((s.hi[1] for s in model.named("Low wall at the end")), default=49.35)
    out_ = [p for p in model.pipes if p.run.startswith("overflow of the pond")]
    ways = [p for p in out_ if max(p.a[1], p.b[1]) > beyond and (p.a[2] - p.b[2]) * (p.b[1] - p.a[1]) > 0]
    if len(ways) < 2:
        faults.append(f"pond: {len(ways)} of 2 overflow pipes lead falling out of the plot; in a monsoon the pond runs over the lawn")
    drains = [p for p in model.pipes if p.run.startswith("drain of the condensate")]
    units = collections.defaultdict(list)
    for s in model.named("Condensate, "):
        units[s.name.rsplit(" ", 1)[0]].append(s)
    for k, lines_ in units.items():
        if not any(seg_gap(p.a, p.b, q) < 0.04 for p in drains for q in lines_):
            faults.append(f"condensate: '{k}' ends at no drain, near x {lines_[0].lo[0]:.1f} y {lines_[0].lo[1]:.1f}")
    into_waste = [p for p in drains if p.sys == "WS"]
    for k, lines_ in units.items():
        if not any(seg_gap(p.a, p.b, q) < 0.04 for p in into_waste for q in lines_):
            continue
        room = k.removeprefix("Condensate, ")
        trap, cover = model.one(f"Trap of the condensate, {room}"), model.one(f"Cover of the condensate trap, {room}, painted as the wall")
        if trap is None or not any(np.all(q.lo < trap[1]) and np.all(q.hi > trap[0]) for q in lines_):
            faults.append(f"condensate: the drain of the {room} runs into the waste without a trap; the smell of the sewer comes out of the cooling unit")
        elif cover is None or np.linalg.norm((cover[0] + cover[1] - trap[0] - trap[1]) / 2) > 0.16:
            faults.append(f"condensate: nobody reaches the trap of the {room}: no cover before it")
    # a trap is cleared now and then: it lies in the open, behind a cover, or under a grate, and never in a closed floor
    grates = [s for s in model.all if s.name.startswith(("Grate", "Cover")) or s.name.endswith(", grate")]
    slabs = [s for s in model.all if s.tag[:2] in ("01", "02")]
    for s in model.named("Trap of "):
        if any(q.has(s.mid) for q in slabs):
            above = lambda g: np.all(g.lo[:2] - 0.08 < s.mid[:2]) and np.all(g.hi[:2] + 0.08 > s.mid[:2]) and -0.05 < g.mid[2] - s.mid[2] < 0.35
            if not any(above(g) for g in grates):
                faults.append(f"condensate: '{s.name}' lies in a floor with no grate or cover over it: nobody clears it")
    gap = model.one("Float valve of the top-up of the pond: air gap above the water")
    if gap is None or gap[0][2] - level < 0.05:
        faults.append("pond: the top-up has no air gap above the water")
    st = Net(
        model,
        ("ST",),
        box_of(model, "Drum filter", "Biofilter", "Pump of the stream", "Pump of the pond", "Lamp against algae", "Valve before", "Check valve and union"),
    )
    drum = model.one("Drum filter")
    dd = st.paths(st.inside(drum[0] - 0.05, drum[1] + 0.05))[0]
    for n, need in (
        ("Bottom drain of the pond", 2),
        ("Skimmer of the pond", 1),
        ("Mouth of the spring", 1),
        ("Pump of the stream", 1),
        ("Pump of the pond", 1),
    ):
        got = [s for s in model.named(n) if any(i in dd for i in st.inside(s.lo - 0.12, s.hi + 0.12))]
        if len(got) < need:
            faults.append(f"pond: {len(got)} of {need} '{n}' connected to the drum filter")
    f_, l_ = pond_shape_of_the_water(model, level)
    faults += f_ + rim_of_the_water(model)
    lines += l_
    air = Net(model, ("AIR",))
    pump = model.one("Air pump, on a battery")
    da = air.paths(air.inside(pump[0] - 0.1, pump[1] + 0.1))[0]
    diff = [s for s in model.named("Air diffuser") if any(i in da for i in air.inside(s.lo - 0.1, s.hi + 0.1))]
    if len(diff) < 3:
        faults.append(f"pond: {len(diff)} of 3 air diffusers have a hose from the air pump")
    if pump[0][2] < level + 0.3:
        faults.append("pond: the air pump stands below the water, which would run into it when it stops")
    for s in model.named("Sump pump of the room"):
        pass
    if not model.named("Sump pump of the room") or not model.named("Alarm float of the room"):
        faults.append("pond: the room has no sump pump or no alarm")
    falls = []
    for k in range(1, len(P.POOLS)):
        a, b = model.one(f"Water of pool {k}"), model.one(f"Water of pool {k + 1}")
        falls.append(a[1][2] - b[1][2])
    lines.append("falls, from the spring down: " + ", ".join(f"{f:.2f}" for f in falls) + " m")
    # the pool
    pl = Net(model, ("PL",), box_of(model, "Pump of the pool", "Cartridge filter", "Chlorinator", "Valve of the main drains", "Valve on the pressure"))
    pmp = model.one("Pump of the pool, variable speed, self-priming, on rubber feet")
    dp = pl.paths(pl.inside(pmp[0] - 0.12, pmp[1] + 0.12))[0]
    count = {}
    for n, need in (("Main drain of the pool", 2), ("Skimmer of the pool", 2), ("Return inlet of the pool", 3)):
        got = [s for s in model.named(n) if any(i in dp for i in pl.inside(s.lo - 0.08, s.hi + 0.08))]
        count[n] = len(got)
        if len(got) < need:
            faults.append(f"pool: {len(got)} of {need} '{n}' connected")
    mains = model.named("Main drain of the pool")
    if len(mains) >= 2:
        apart = float(np.linalg.norm(mains[0].mid - mains[1].mid))
        if apart < 0.8:
            faults.append(f"pool: the two main drains are {apart:.2f} m apart, a body could cover both")
        lines.append(
            f"pool: two main drains {apart:.1f} m apart, {count.get('Skimmer of the pool', 0)} skimmers, {count.get('Return inlet of the pool', 0)} returns"
        )
    pond_shape = P.stream(*P.POOLS[-1][:2])
    for p in model.pipes:
        if p.sys == "PL" and any(pond_shape.contains(Point(*q[:2])) for q in (p.a, p.b, (p.a + p.b) / 2)):
            faults.append(f"pool: '{p.run}' reaches into the pond")
    st_pts = [q for p in model.pipes if p.sys == "ST" for q in (p.a, p.b)]
    if any(np.linalg.norm(q - r) < 0.08 for p in model.pipes if p.sys == "PL" for q in (p.a, p.b) for r in st_pts):
        faults.append("pool: a pool pipe is joined to a pond pipe")
    a, b, c, d = P.SWIM
    pw = model.one("Swimming pool, water")
    depth = pw[1][2] - model.one("Swimming pool, floor")[1][2]
    volume = (b - a) * (d - c) * depth
    lines.append(
        f"pool {volume:.0f} m3: turned over in 6 h by {volume / 6:.1f} m3/h; through 63 mm pipe {volume / 6 / 3600 / (math.pi / 4 * 0.056**2):.1f} m/s"
    )
    return sorted(set(faults)), lines


def quiet(model):
    faults, lines = [], []
    beds = [
        (n, model.one(n))
        for n in sorted(
            {
                re.sub(r" (frame|mattress|head|throw|pillow \d)$", "", s.name)
                for s in model.all
                if s.tag == "09 Things" and s.name.startswith(("Bed of", "Bunk"))
            }
        )
    ]
    for label, names, need in (
        ("hot water heat pump, back", "Heat pump for hot water, back", ASSUMED["heatpump_bed"]),
        ("hot water heat pump, front", "Heat pump for hot water, front", ASSUMED["heatpump_bed"]),
        ("box of the pool machines (lined)", "Machines of the swimming pool, in a box", 2.0),
        ("sewage shaft (pumps under water)", "Pumps for the waste water, shaft", 2.0),
    ):
        m = model.one(names)
        gap = lambda b: float(np.linalg.norm(np.maximum(0, np.maximum(m[0][:2] - b[1][:2], b[0][:2] - m[1][:2]))))
        d, who = min((gap(b), n) for n, b in beds)
        lines.append(f"{label}: {d:.1f} m from the nearest bed ('{who}')")
        if d < need - 1e-6:
            faults.append(f"noise: {label} is {d:.1f} m from '{who}', needs {need:.0f} (request to house.py)")
    return faults, lines


def outside(model):
    """What a person walks on, and the beds by the pool"""
    faults, lines = [], []
    lids = [
        s
        for s in model.all
        if s.tag[:1] == "2"
        and (s.name.endswith(", grate") and not s.name.startswith("Channel") or s.name.startswith(("Cover of", "Lid of skimmer")) and "Coping" not in s.name)
    ]
    worst = 0.0
    for s in lids:
        if s.name.startswith("Lid of skimmer"):
            off_ = s.hi[2] - model.one("Coping of the swimming pool")[1][2]
            if abs(off_) > 0.006:
                faults.append(f"outside: '{s.name}' is not flush with the coping: {1000 * off_:+.0f} mm")
            continue
        top = s.o + (s.v if s.v[2] > 0 else 0)
        off = [float(q[2]) - model.ground(float(q[0]), float(q[1])) for q in top]
        worst = max(worst, max(map(abs, off)))
        if max(off) > 0.006 or min(off) < -0.015:
            faults.append(f"outside: '{s.name}' is not flush with what lies around it: {1000 * max(off, key=abs):+.0f} mm")
    posts = [s for s in model.all if s.name.startswith("Post ") and s.lo[0] > 15.5]
    hidden_ = [p for p in model.pipes if p.sys == "DP" and p.a[0] > 16.0 and p.s.v[2] != 0 and abs(p.s.v[0]) < 0.01 and abs(p.s.v[1]) < 0.01]
    for p in hidden_:
        if not any(abs(p.a[1] - s.mid[1]) < 0.04 and p.a[0] > s.hi[0] for s in posts):
            faults.append(f"outside: '{p.sys} {p.run}' stands in the view of the way along the stream, not behind a post")
    openings = [s for s in model.all if s.tag[:2] in ("04", "41")]  # doors, windows, shutters and fly screens
    for p in model.pipes:
        if p.sys != "DP" or math.hypot(*p.s.v[:2]) > 0.02 or p.L < 0.3:
            continue
        low, high = sorted((float(p.a[2]), float(p.a[2] + p.s.v[2])))
        for s in openings:
            if (
                all(s.lo[k] - 0.08 < p.a[k] < s.hi[k] + 0.08 for k in (0, 1)) and min(high, s.hi[2]) - max(low, s.lo[2]) > 0.02
            ):  # the track at the head of a door is thin
                faults.append(f"outside: '{p.sys} {p.run}' stands before '{s.name.split('/')[-1]}'")
                break
    boxes = [s for s in model.all if s.name.startswith("Box of hoop pine around downpipe")]
    for p in model.pipes:
        if p.sys == "DP" and p.run.split()[-1] in ("D03", "D04", "D21", "D22") and p.L > 0.2:
            for t in np.linspace(0.05, 0.95, 12):
                q = p.a + p.s.v * t
                if q[2] > model.ground(q[0], q[1]) + 0.05 and not any(s.has(q) for s in boxes):
                    faults.append(f"outside: '{p.sys} {p.run}' shows on the facade at {q.round(2).tolist()}")
                    break
    lines.append(f"{len(hidden_)} downpipes behind posts along the stream, 4 boxed on the street and the upper storey")
    lines.append(f"{len(lids)} grates and covers flush with their paving or soil, worst {1000 * worst:.0f} mm")
    (lx0, lx1), (rx0, rx1) = P.SEA_BEDS
    spread = model.one("Spreader at the end of the garden, gravel")
    drains = Net(model, ("SW",), box_of(model, "Spreader at the end"))
    water = Net(model, ("RW",), box_of(model, "Irrigation valve", "Sediment filter"))
    pumped = water.inside(*model.one("Submersible pressure pump"), 0.1)
    wet_reach, _ = water.paths(pumped)
    ends = set(drains.inside(spread[0], spread[1], 0.05))
    beds = [s for s in model.all if s.name.startswith(("Bed below the terrace", "Bed along the neighbour", "Bed at the end"))]
    for s in beds:
        lo, hi = s.lo, s.hi
        inside = lambda p: all(lo[k] - 0.02 <= p[k] <= hi[k] + 0.02 for k in (0, 1))
        if not s.name.startswith("Bed at the end"):  # the bed at the end lies on the spreader itself
            first = [
                i
                for i, q in enumerate(drains.pts)
                if inside(q) and any(drains.edges[e][2] is not None and drains.edges[e][2].run.startswith("drain of the bed") for _, e in drains.adj[i])
            ]
            dist, by = drains.paths(first, downhill=True)
            goal = [i for i in ends if i in dist]
            if not goal:
                faults.append(f"outside: '{s.name}' has no drain that falls to the back of the garden")
            else:
                gravity(drains.way(by, min(goal, key=dist.get)), lambda p: 1 / 100, f"outside, {s.name}", faults)
        if not any(inside(water.pts[i]) and water.pts[i][2] <= hi[2] and water.pts[i][2] >= hi[2] - 0.20 for i in wet_reach):
            faults.append(f"outside: '{s.name}' has no drip line of rain water")
    if len(beds) < 4:
        faults.append(f"outside: {len(beds)} beds found where 4 were planned")
    seats = [s for s in model.all if s.name.startswith("Seat wall before the pool")]
    for p in model.pipes:
        for s in seats:
            if any(
                s.lo[0] < q[0] < s.hi[0] and s.lo[1] - 0.02 < q[1] < s.hi[1] + 0.02 and q[2] > P.GARDEN
                for q in (p.a + p.s.v * t for t in np.linspace(0, 1, int(p.L / 0.05) + 2))
            ):
                faults.append(f"outside: '{p.sys} {p.run}' comes through '{s.name}'")
    lines.append(f"{len(beds)} beds drain and are watered; nothing comes through the seat walls")
    return sorted(set(faults)), lines


# what a pipe may take from what carries (structure, request B28): the hole, its sleeve included, and what is left of the member above and below
CLEAR = {"Ground beam": 0.080, "Bond beam": 0.050, "Footing beam": 0.060, "Floor joist": 0.060}  # a level hole, to the top and the bottom face
UPRIGHT = 0.060  # the widest hole straight down through a beam: a bar is set aside for it
KEPT = 2 / 3  # of its width a top plate keeps where a pipe goes up through it
DRAINS = ("DP", "SW", "WS", "VT")  # these never go down through a beam, thin as they may be


def sleeve_faults(model):
    """(what is wrong, sleeve, member) for every sleeve that takes away what carries"""
    out = []
    for q in model.named("Sleeve "):
        member = q.name.split(" through ")[-1]
        kind = next((k for k in (*CLEAR, "Top plate") if member.startswith(k)), None)
        if kind is None:
            continue
        got = [m for m in model.named(member) if m.name == member and np.all(m.lo < q.hi + 0.02) and np.all(m.hi > q.lo - 0.02)]
        if not got:
            out.append(("its member is not found", q, member))
            continue
        ring_ = q.o
        wide = 2 * float(np.linalg.norm(ring_[0] - ring_.mean(0)))
        length = float(np.linalg.norm(q.v))
        a = ring_.mean(0)
        b = a + q.v
        lo, hi = min(m.lo[2] for m in got), max(m.hi[2] for m in got)
        if abs(q.v[2]) > 0.9 * length:
            if kind == "Top plate":
                width = min(float(min(m.hi[:2] - m.lo[:2])) for m in got)
                if width - wide < KEPT * width - 0.002:
                    out.append((f"a hole of {1000 * wide:.0f} mm goes up through a plate {1000 * width:.0f} mm wide", q, member))
            elif q.name.split(" for ")[-1].split()[0] in DRAINS:
                out.append(("a drain or a vent goes down through a beam, it passes beside it", q, member))
            elif wide > UPRIGHT + 0.001:
                out.append((f"a hole of {1000 * wide:.0f} mm goes down through a beam", q, member))
            continue
        if kind == "Top plate":
            out.append(("a pipe runs level through a top plate", q, member))
            continue
        clear = min(hi - max(a[2], b[2]) - wide / 2, min(a[2], b[2]) - wide / 2 - lo)
        if clear < CLEAR[kind] - 0.004:
            out.append((f"a level hole leaves {1000 * clear:.0f} mm to a face, {1000 * CLEAR[kind]:.0f} are kept", q, member))
        elif wide > (hi - lo) / 3 + 0.002:
            out.append((f"a level hole of {1000 * wide:.0f} mm takes more than a third of {1000 * (hi - lo):.0f} mm", q, member))
    return out


def frame(model):
    faults = [f"frame: {what}: {q.name}" for what, q, _ in sleeve_faults(model)]
    return faults, [f"{len(model.named('Sleeve '))} sleeves in slabs, beams, plates, joists and walls of stone; {len(faults)} take away what carries"]


def plan(s):
    """What a solid covers seen from above, as the box round it: the outline of a solid need not lie level"""
    return box(*s.lo[:2], *s.hi[:2])


def underfoot(model):
    """What one walks over barefoot or in the dark: no water stop stands above the floor in the doorway of a wet room, yet one reaches that
    floor across the whole opening; and no pipe or machine of the water stands up out of the deck over the room of the pond"""
    faults = []
    trays = model.named("Tray and membrane")
    for tray in trays:
        floor = max(q.hi[2] for q in model.named("Floor of the upper bath, tiles"))
        around = plan(tray).buffer(0.08)
        frames = [s for s in model.named("Door frame,") if around.intersects(plan(s)) and abs(s.lo[2] - floor) < 0.1 and not s.name.endswith("head")]
        if len(frames) != 2:
            faults.append(f"threshold: the wet room has {len(frames)} door posts where two are expected")
            continue
        way = int(np.argmax(np.abs((frames[1].lo + frames[1].hi) - (frames[0].lo + frames[0].hi))[:2]))
        left, right = sorted(frames, key=lambda s: s.lo[way])
        lo_, hi_ = np.minimum(left.lo, right.lo)[:2], np.maximum(left.hi, right.hi)[:2]
        lo_[way], hi_[way] = left.hi[way] + 0.002, right.lo[way] - 0.002
        door = box(*lo_, *hi_)
        wet = [s for s in model.all if s.tag[:2] in ("20", "21", "22", "23", "24") and plan(s).intersects(door) and s.lo[2] < floor + 0.3]
        for s in wet:
            if s.hi[2] > floor + 0.002:
                faults.append(f"threshold: '{s.name}' stands {1000 * (s.hi[2] - floor):.0f} mm above the floor in the doorway of the wet room")
        ends = [(s.lo[way], s.hi[way]) for s in wet if s.name.startswith(("Water stop", "Upstand")) and s.hi[2] > floor - 0.003]
        reached = lo_[way]
        for a, b in sorted(ends):
            if a <= reached + 0.005:
                reached = max(reached, b)
        if reached < hi_[way] - 0.005:
            faults.append("threshold: no water stop reaches the floor across the doorway of the wet room")
    for deck in model.named("Terrace over the chamber"):
        inside = plan(deck).buffer(-0.01)
        for s in model.all:
            if s.tag[:2] in ("11", "20", "21", "22", "23", "24", "25", "26") and plan(s).intersects(inside):
                if s.hi[2] > deck.hi[2] + 0.002 and s.lo[2] < deck.hi[2] + 0.5:
                    faults.append(f"deck: '{s.name}' stands {1000 * (s.hi[2] - deck.hi[2]):.0f} mm up out of the floor over the pond room")
    return faults, []


ARM = 0.60  # m that one kneeling reaches down: an assumption about an adult's arm


def skimmer_hidden(model):
    """One sees water, stone and plants: of the skimmer only its mouth meets the water, under the stone of the bank, and its lid lies over dry
    ground beside the deck"""
    faults = []
    water = model.named(f"Water of pool {len(P.POOLS)}")
    level = max(q.hi[2] for q in water)
    pool = unary_union([q.poly for q in water])  # the water and the deck are plates: their poly lies in plan
    parts = model.named("Skimmer of the pond")
    out = max((plan(s).intersection(pool).area for s in parts), default=0.0)
    if out > 0.01:
        faults.append(f"pond: the skimmer stands in open water, {out:.2f} m2 of it in plain sight")
    if not any(s.lo[2] < level - 0.02 < s.hi[2] and plan(s).distance(pool) < 0.02 for s in parts):
        faults.append("pond: no mouth of the skimmer meets the surface of the water")
    lid = model.one("Skimmer of the pond, lid in the bed")
    deck = model.named("Terrace over the chamber")
    if lid is None or lid[0][2] < level + 0.2 or min(box(*lid[0][:2], *lid[1][:2]).distance(plan(d)) for d in deck) > 0.4:
        faults.append("pond: the skimmer is not emptied from above, within reach of one kneeling on the deck")
    grip = model.one("Skimmer of the pond, rod and grip of the basket")
    basket = model.one("Skimmer of the pond, basket")
    if grip is None or basket is None or grip[0][2] > basket[1][2] + 0.005:
        faults.append("pond: the basket of the skimmer hangs on no rod by which it is lifted")
    else:
        reach = max(d.hi[2] for d in deck) - grip[1][2]
        if reach > ARM:
            faults.append(f"pond: the grip of the skimmer basket lies {reach:.2f} m below the deck, farther than an arm reaches ({ARM:.2f} m)")
    return faults, []


CHECKS = dict(
    underfoot=underfoot,
    skimmer=skimmer_hidden,
    outside=outside,
    gutters=gutters,
    storm=storm,
    waste=waste,
    supply=supply,
    hidden=hidden,
    clashes=clashes,
    ponds=water_bodies,
    frame=frame,
    quiet=quiet,
    reach=manifolds,
)


# ---------------------------------------------------------------- planted faults
def planted(data):
    """Each fault is put into a copy of the model; the check named beside it has to say something that it did not say before"""

    def without(*starts, contains=""):
        return lambda d: d.update(parts=[p for p in d["parts"] if not (p["name"].startswith(starts) and contains in p["name"])])

    def move(start, by, k=None):
        def f(d):
            got = [p for p in d["parts"] if p["name"].startswith(start)]
            for p in got[: k or len(got)]:
                p["outline"] = [[a + b for a, b in zip(q, by)] for q in p["outline"]]

        return f

    def poke(member, wide=0.128):
        """A pipe put straight down through the first member of that name"""

        def f(d):
            m = next(p for p in d["parts"] if p["name"].startswith(member))
            o = m["outline"]
            x, y = sum(q[0] for q in o) / len(o), sum(q[1] for q in o) / len(o)
            z = min(q[2] for q in o) - 0.05
            ring_ = [[x + wide / 2 * math.cos(a), y + wide / 2 * math.sin(a), z] for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
            d["parts"].append(dict(m, name=f"Sleeve 9999 for DP planted.1 through {m['name']}", tag="20 Gutters", outline=ring_, holes=[], vec=[0, 0, 0.6]))

        return f

    def tilt(start):
        def f(d):
            p = max((p for p in d["parts"] if p["name"].startswith(start)), key=lambda p: math.hypot(*p["vec"][:2]))
            p["vec"] = [p["vec"][0], p["vec"][1], -p["vec"][2] + 0.0]
            p["vec"][2] = abs(p["vec"][2]) + 0.08

        return f

    def add(name, tag, mat, a, b, r):
        def f(d):
            from wet import ring  # only to draw the fault

            d["parts"].append(
                dict(
                    group="Home", name=name, tag=tag, material=mat, outline=[list(q) for q in ring(a, b, r)], holes=[], vec=[float(y - x) for x, y in zip(a, b)]
                )
            )

        return f

    def fatten(start, times):
        def f(d):
            for p in (p for p in d["parts"] if p["name"].startswith(start)):
                o = np.array(p["outline"])
                p["outline"] = (o.mean(0) + (o - o.mean(0)) * times).tolist()

        return f

    def across(start):
        """A waste pipe right through the middle of the longest length of this pipe"""

        def f(d):
            p = max((p for p in d["parts"] if p["name"].startswith(start)), key=lambda p: math.hypot(*p["vec"]))
            m = np.array(p["outline"]).mean(0) + np.array(p["vec"]) * 0.8  # clear of the pits, where pipes meet
            add("WS planted.1", "22 Waste water", "Pipe waste", tuple(m - (0.3, 0, 0)), tuple(m + (0.3, 0, 0)), 0.055)(d)

        return f

    cases = [
        ("a length of gutter is missing", "gutters", without("Gutter 1.")),
        ("the post of the stair roof stands down the middle of a gutter", "gutters", move("Post of the stair roof 7.24 28.1", (-0.05, 0, 0))),
        (
            "a cable lies down the middle of a gutter and touches none of its metal",
            "gutters",
            add("Conduit planted in a gutter", "30 Power", "Pipe", (7.144, 18.0, 2.14), (7.144, 20.0, 2.14), 0.01),
        ),
        (
            "an outlet of a gutter is missing",
            "gutters",
            without("Outlet of gutter, leaf guard D07", "Outlet of gutter, leaf guard D08", "Outlet of gutter, leaf guard D09"),
        ),
        ("a downpipe stops short", "storm", without("DP D12.")),
        ("the charged lines cannot be flushed", "storm", without("Flushing point of the charged lines")),
        ("a storm pipe climbs", "storm", tilt("SW main of the side way.")),
        ("a culvert under the way is missing", "storm", without("SW culvert under the way across 1")),
        ("a waste pipe falls the wrong way", "waste", tilt("WS trunk across the court.")),
        ("a toilet has no waste pipe", "waste", without("WS Toilet 2.")),
        ("a vent is missing", "waste", without("VT front", "VT parents")),
        ("the shaft is shallow", "waste", move("Pumps for the waste water, shaft", (0, 0, 1.3))),
        ("the gully is too high", "waste", move("Grate of the overflow relief gully", (0, 0, 0.3))),
        ("a basin has no cold water", "supply", without("C to Basin 1.")),
        ("the hot water ring stops at the store", "supply", without("H flow of the front ring to M2")),
        ("a tap waits long for warm water", "supply", fatten("H to Basin 1.", 4)),
        ("a manifold has no valve", "supply", without("Manifold M3, valve H")),
        ("the air gap of the tank is lost", "supply", move("Float valve of the top-up, 100 mm", (0, 0, -0.15))),
        (
            "a cupboard stands before a manifold on both sides",
            "reach",
            lambda d: d["parts"].extend(
                [
                    dict(x, name=f"Planted cupboard {i}", tag="40 Joinery", outline=[[a + 0.0, b + dy, z] for a, b, z in x["outline"]])
                    for i, dy in enumerate((-0.2, 0.2))
                    for x in d["parts"]
                    if x["name"].startswith("Manifold M2, cabinet")
                ]
            ),
        ),
        ("a pipe runs through a bedroom", "hidden", add("C planted.1", "23 Cold water", "Pipe cold", (2.5, 36.0, P.D + 1.0), (5.0, 36.0, P.D + 1.0), 0.012)),
        ("a pipe goes through a post", "clashes", add("C planted.1", "23 Cold water", "Pipe cold", (16.0, 17.0, 0.5), (16.6, 17.0, 0.5), 0.012)),
        ("a waste pipe cuts a water pipe", "clashes", across("C main up the side way.")),
        ("the sleeves are left out", "clashes", without("Sleeve ")),
        ("the overflow of the pond ends at the low wall", "ponds", without("SW overflow of the pond 2")),
        ("a cooling unit drips into the wall", "ponds", without("SW drain of the condensate of the grandparents")),
        ("a cooling unit has no trap before the waste", "ponds", without("Trap of the condensate, guests")),
        ("the trap of a cooling unit is built into the wall", "ponds", without("Cover of the condensate trap, kitchen")),
        ("the trap of a shower lies under a closed floor", "ponds", without("Grate of the shower of the guests")),
        ("a gutter stops short of the one that empties into it", "gutters", move("Gutter 12.1", (0, -0.2, 0))),
        ("no saddle where the wall of the upper room stands close behind an eave", "gutters", without("Roof saddle")),
        ("the gutter below the saddle stops short of the wall", "gutters", move("Gutter 14.4", (0, -0.03, 0))),
        ("a gutter is open at its end", "gutters", without("Stop end of gutter 17.1")),
        ("a downpipe has lost its clips below the balcony", "gutters", without("Clip of downpipe D21")),
        ("the drum filter has no pipe to the biofilter", "ponds", without("ST drum filter to the biofilter")),
        ("a water main runs through a storm pit", "storm", add("C planted.1", "23 Cold water", "Pipe cold", (0.94, 12.0, -1.40), (0.94, 13.2, -1.40), 0.012)),
        ("the pond has no air gap", "ponds", move("Float valve of the top-up of the pond", (0, 0, -0.4))),
        ("the lip of the pond stands above the bank", "ponds", move("Spillway of the pond, lip", (0, 0, 0.2))),
        ("a wire is missing in the comb of the overflow", "ponds", without("Comb of the spillway, wire 40")),
        ("a stone of the overflow stands proud of the lawn", "ponds", move("Grate over the overflow of the pond, stone 2", (0, 0, 0.05))),
        ("a bottom drain is not connected", "ponds", without("ST bottom drain 2")),
        ("a bottom drain stands above the floor", "ponds", move("Bottom drain of the pond 1", (0, 0, 0.2))),
        ("the pond is 1.30 m deep again", "ponds", move("Bed of pool 7", (0, 0, -0.6))),
        ("the shelf along the bank of the pond is gone", "ponds", move("Shelf of pool 7, 1", (0, 0, -0.5))),
        ("a gutter runs into the balustrade of the stair", "gutters", move("Gutter 8.2", (0.06, 0, 0))),
        ("the skimmer stands on dry land", "ponds", move("Skimmer of the pond", (-1.2, 0, 0))),
        ("the grip of the skimmer basket lies out of reach", "skimmer", move("Skimmer of the pond, rod and grip", (0, 0, -0.3))),
        ("the skimmer basket has no rod", "skimmer", without("Skimmer of the pond, rod and grip")),
        ("the skimmer stands in the open water again", "skimmer", move("Skimmer of the pond", (0.45, 0, 0))),
        ("the water stop stands up in the doorway again", "underfoot", move("Water stop in the doorway", (0, 0, 0.1))),
        ("the doorway of the wet room has no water stop", "underfoot", without("Water stop in the doorway")),
        (
            "an air pipe stands up out of the deck",
            "underfoot",
            add("Air pipe planted", "25 Stream and pond", "Steel", (15.2, 40.6, P.D - 0.1), (15.2, 40.6, P.D + 0.3), 0.05),
        ),
        ("the rim of the pond sinks", "ponds", move("Rim of pool 7", (0, 0, -0.2))),
        ("the pipes meet the ground beams near their faces", "frame", move("Ground beam", (0, 0, 0.15))),
        ("a downpipe goes down through a ground beam", "frame", poke("Ground beam")),
        ("a vent goes up through a narrow top plate", "frame", poke("Top plate", 0.071)),
        ("one main drain of the pool is left", "ponds", without("PL main drain 2")),
        ("the main drains lie side by side", "ponds", move("Main drain of the pool 2", (-1.4, 0, 0))),
        ("a grate stands proud of the side way", "outside", move("Pit of the side way 2, grate", (0, 0, 0.04))),
        ("a downpipe stands before a door", "outside", move("DP D12.", (0, -0.6, 0))),
        ("a downpipe leaves its post", "outside", move("DP D07.3", (0, 0.4, 0))),
        ("the box of an upper downpipe is gone", "outside", without("Box of hoop pine around downpipe D22")),
        ("a bed loses its drain", "outside", without("SW drain of the bed below the terrace, right")),
        ("a bed loses its water", "outside", without("RW drip along the neighbour")),
        ("a heat pump stands at a bedroom", "quiet", move("Heat pump for hot water, front", (0, 6.5, 0))),
    ]
    out, noticed = [], 0
    before = {}
    for text, check, fault in cases:
        if check not in before:
            before[check] = set(CHECKS[check](Model(data))[0])
        d = dict(data, parts=copy.deepcopy(data["parts"]))
        fault(d)
        new = set(CHECKS[check](Model(d))[0]) - before[check]
        noticed += bool(new)
        out.append(f"{'noticed' if new else 'MISSED '}  {check:8} {text}" + (f": {sorted(new)[0][:110]}" if new else ""))
    out.append(f"=> {noticed} of {len(cases)} planted faults noticed")
    return out


def run(data):
    model = Model(data)
    return {name: check(model) for name, check in CHECKS.items()}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    data = json.loads(pathlib.Path(args[0]).read_text())
    if "--planted" in sys.argv:
        out = planted(data)
    else:
        results = run(data)
        out = []
        for name, (faults, lines) in results.items():
            out.append(f"{name.upper()}: {len(faults)} faults")
            out += [f"   {line}" for line in lines]
            out += [f"   FAULT {f}" for f in faults]
        out.append("assumed: " + json.dumps(ASSUMED))
        out.append("NOT calculated: " + NOT_CALCULATED)
        out.append("open: " + OPEN)
        out.append("materials by the sea: " + MATERIALS)
        out.append("Nothing here is approved for building.")
        out.append(f"=> {sum(len(f) for f, _ in results.values())} faults in {len(results)} groups of checks")
    print("\n".join(out))
    if len(args) > 1:
        where = pathlib.Path(args[1]) / "reports"
        where.mkdir(parents=True, exist_ok=True)
        (where / ("wet-checks-planted.txt" if "--planted" in sys.argv else "wet-checks.txt")).write_text("\n".join(out) + "\n")
    # who runs this after us learns it from the status as well: a fault stands, or a planted fault went unnoticed
    words = out[-1].split()
    sys.exit(int(words[1] != words[3]) if "--planted" in sys.argv else int(words[1] != "0"))
