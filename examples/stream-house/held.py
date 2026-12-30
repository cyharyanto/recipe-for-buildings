"""Is every single solid held, all the way down to the ground? No list of names decides what is looked at: whatever is in the model is asked.

    held.py MODEL.json ...        what hangs in the air, and what would tip over
    held.py MODEL.json --planted  does it notice a sofa without legs, a picture off its wall, a pipe that ends in nothing ...?

Two things must hold, because a home in which something floats was never thought through, and an engineer stops believing the rest:
1. From every solid one gets to the ground by going from one to the next that it touches (TOUCH). To touch means a face on a face, and not
   a corner that meets a corner. What lies in the earth is held by the earth, except inside a room, a tank or a pool below the ground.
2. Whatever is only put down, such as a sofa or a stool, stands on something: its weight lies over the feet that touch.
"""

import collections
import copy
import json
import sys

import manifold3d
import numpy as np
import plan as P
import read_model
import shapely
from shapely.geometry import MultiPoint, Point, box
from shapely.strtree import STRtree

TOUCH = 0.003  # metres: a joint that a builder closes
FACE = 0.004  # so much of a face has to meet, or half of the thinner thing
FALL = 0.030  # paving outside falls, and what stands level on it touches at one side: up to this much between the wheels of a car
CARRIES_NOTHING = (
    "Conduit",
    "Data line",
    "Copper",
    "Drain line",
)  # a cable is held by what it runs along, and holds nothing itself: a lamp that hangs from its own cable floats
PUT_DOWN = "09"  # the layer of things that people put down
LOOSE = ("Stool", "Rug", "Bedside table", "Fridge", "Store for suitcases")  # the same, but drawn by the joiner
HUNG = ("Basin", "Arm of the lines", "Umbrella at the pool", "Store under the stair")  # these stand in the layer of things, but hang on a wall
HOLLOW = (
    "Room of the pond, walls",
    "Rainwater tank under the cars, walls",
    "Pumps for the waste water, shaft",
    "Swimming pool, shell",
    "Room for the machines",
)


class Solids:
    def __init__(s, data):
        s.all = read_model.from_data(data).solids
        s.names = [q.name for q in s.all]
        s.tags = [q.tag for q in s.all]
        s.weak = np.array([q.look["name"] in CARRIES_NOTHING for q in s.all])
        s.lo = np.array([q.mesh.vertices.min(0) for q in s.all])
        s.hi = np.array([q.mesh.vertices.max(0) for q in s.all])
        near = lambda v, lo, hi: (np.minimum(np.abs(v - lo), np.abs(v - hi)) < 1e-6).all()
        s.is_box = np.array([len(q.mesh.vertices) == 8 and near(q.mesh.vertices, a, b) for q, a, b in zip(s.all, s.lo, s.hi)])
        s.body = {}
        # what belongs to one thing says so itself: a frame called "Door frame" is no part of the thing "Door"
        parts = data["parts"]
        if [q["name"] for q in parts] != s.names:
            raise SystemExit("held.py: the solids do not come in the order of the model. Let read_model keep it.")
        s.piece = [q["inst"].split("|", 1)[-1] if q.get("inst") else q["name"] for q in parts]

    def manifold(s, i):
        if i not in s.body:
            m = s.all[i].mesh
            s.body[i] = manifold3d.Manifold(manifold3d.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
        return s.body[i]

    def volume(s, i):
        return float(np.prod(s.hi[i] - s.lo[i])) if s.is_box[i] else s.manifold(i).volume()

    def gap(s, i, j, reach):
        if s.is_box[i] and s.is_box[j]:
            d = np.maximum(0, np.maximum(s.lo[i] - s.hi[j], s.lo[j] - s.hi[i]))
            return float(np.linalg.norm(d))
        return s.manifold(i).min_gap(s.manifold(j), reach)

    def near(s, by):
        """Pairs whose surroundings meet"""
        boxes = shapely.box(s.lo[:, 0] - by, s.lo[:, 1] - by, s.hi[:, 0], s.hi[:, 1])
        a, b = STRtree(boxes).query(boxes, predicate="intersects")
        keep = (a < b) & (s.lo[a, 2] - by <= s.hi[b, 2]) & (s.lo[b, 2] - by <= s.hi[a, 2])
        return a[keep], b[keep]


def in_earth(s):
    """What the earth itself holds: it reaches below the ground as nature left it, or lies in the fill below a floor"""
    middle = (s.lo + s.hi) / 2
    deep = s.lo[:, 2] < np.array([P.land(y) for y in middle[:, 1]]) - 0.10
    ground = [i for i, t in enumerate(s.tags) if t[:2] in ("01", "02") and s.hi[i, 2] - s.lo[i, 2] > 0.3]
    tree = STRtree([box(*s.lo[i, :2], *s.hi[i, :2]) for i in ground])
    a, b = tree.query([Point(x, y) for x, y in middle[:, :2]], predicate="within")
    for i, g in zip(a, b):
        if s.hi[i, 2] <= s.lo[ground[g], 2] + 0.02:
            deep[i] = True
    for i, n in enumerate(s.names):  # inside a room below the ground nothing is held by the earth
        if n.startswith(HOLLOW):
            inside = (s.lo > s.lo[i] + 0.02).all(1) & (s.hi[:, :2] < s.hi[i, :2] - 0.02).all(1) & (s.lo[:, 2] < s.hi[i, 2])
            deep[inside] = False
    return deep


def chains(s):
    """Which solids hang together, and which of those groups reach the ground"""
    up = list(range(len(s.names)))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    a, b = s.near(TOUCH)
    meet = np.minimum(s.hi[a], s.hi[b]) - np.maximum(s.lo[a], s.lo[b])
    thin = np.minimum(s.hi[a] - s.lo[a], s.hi[b] - s.lo[b])
    faces = (meet >= np.minimum(FACE, thin / 2)).sum(1) >= 2
    a, b = a[faces], b[faces]
    both, firm = s.is_box[a] & s.is_box[b], ~(s.weak[a] | s.weak[b])
    for i, j in zip(a[both & firm], b[both & firm]):
        up[top(i)] = top(j)
    earth = np.flatnonzero(in_earth(s))
    root = earth[0]
    for i in earth:
        up[top(i)] = top(root)
    for i, j in zip(a[~both & firm], b[~both & firm]):  # only where it still matters: exact distance between the bodies
        if top(i) != top(j) and s.gap(i, j, TOUCH * 1.01) <= TOUCH:
            up[top(i)] = top(j)
    held = np.array([top(i) == top(root) for i in range(len(up))])
    beside = collections.defaultdict(list)  # cables: held by whatever is held, one after the other
    for i, j in zip(a[~firm], b[~firm]):
        beside[i].append(j)
        beside[j].append(i)
    new = [i for i in beside if held[i]]
    while new:
        i = new.pop()
        for j in beside[i]:
            if s.weak[j] and not held[j] and s.gap(i, j, TOUCH * 1.01) <= TOUCH:
                held[j] = True
                new.append(j)
    groups = collections.defaultdict(list)
    for i in np.flatnonzero(~held):
        groups[top(i)].append(int(i))
    return list(groups.values())


def tips(s):
    """Things put down that nothing carries from below, or whose weight lies beside their feet"""
    out, pieces = [], collections.defaultdict(list)
    for i, (t, p) in enumerate(zip(s.tags, s.piece)):
        if (t.startswith(PUT_DOWN) and not p.startswith(HUNG)) or p.startswith(LOOSE):
            pieces[p].append(i)
    tree = STRtree(shapely.box(s.lo[:, 0], s.lo[:, 1], s.hi[:, 0], s.hi[:, 1]))
    for name, own in pieces.items():
        mine, floor = set(own), s.lo[own, 2].min()
        feet = [i for i in own if s.lo[i, 2] <= floor + TOUCH]
        stand = []
        for i in feet:
            for j in tree.query(box(*s.lo[i, :2], *s.hi[i, :2])):
                below = s.lo[j, 2] < floor - 1e-4 and s.hi[j, 2] >= floor - FALL
                if j not in mine and below and s.gap(i, j, 0.05) <= (TOUCH if s.is_box[j] else FALL):
                    x0, y0, x1, y1 = *np.maximum(s.lo[i, :2], s.lo[j, :2]), *np.minimum(s.hi[i, :2], s.hi[j, :2])
                    if x1 > x0 and y1 > y0:
                        stand += [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        v = np.array([abs(s.all[i].mesh.volume) for i in own])
        mid = (np.array([s.all[i].mesh.center_mass for i in own]) * v[:, None]).sum(0) / v.sum()
        if not stand:
            out.append((name, "nothing carries it from below"))
        elif not MultiPoint(stand).convex_hull.buffer(0.002).contains(Point(*mid[:2])):
            out.append((name, "its weight lies beside its feet, it tips over"))
    return out, len(pieces)


def at_one_end(s):
    """A long level piece, 0.8 m and more, that everything which holds it meets near one end: contact there carries no such length"""
    a, b = s.near(TOUCH)
    beside = collections.defaultdict(list)
    for i, j in zip(a.tolist(), b.tolist()):
        beside[i].append(j)
        beside[j].append(i)
    out = []
    size = s.hi - s.lo
    for i in range(len(s.names)):
        k = int(np.argmax(size[i, :2]))
        long = size[i, k]
        if long < 0.8 or size[i, 2] > 0.35 * long or size[i, 1 - k] > 0.35 or s.weak[i]:
            continue
        spans = [(max(s.lo[i, k], s.lo[j, k]), min(s.hi[i, k], s.hi[j, k])) for j in beside[i] if not s.weak[j] and s.gap(i, j, TOUCH * 1.3) <= TOUCH]
        if spans and (max(q for _, q in spans) < s.lo[i, k] + 0.3 * long or min(p for p, _ in spans) > s.hi[i, k] - 0.3 * long):
            where = ", ".join(f"{q:.2f}" for q in (s.lo[i] + s.hi[i]) / 2)
            out.append(f"{s.names[i]} ({s.tags[i]}) at {where}: held only at one end of its {long:.2f} m")
    return out


def report(data, every=False):
    s = Solids(data)
    lines = []
    for g in sorted(chains(s), key=lambda g: s.names[g[0]]):
        i = min(g, key=lambda k: s.lo[k, 2])
        best = (9.0, "")
        mine = set(g)
        for k in g[:12]:  # how far from what: so that one knows what to repair
            for j in np.flatnonzero(((s.lo - 0.4 < s.hi[k]) & (s.hi + 0.4 > s.lo[k])).all(1)):
                if j not in mine:
                    d = s.gap(k, j, 0.4)
                    if d < best[0]:
                        best = (d, s.names[j])
        where = ", ".join(f"{q:.2f}" for q in (s.lo[i] + s.hi[i]) / 2)
        lines.append(
            f"{s.names[i]} ({s.tags[i]}{f', with {len(g) - 1} more' if len(g) > 1 else ''}) at {where}: "
            + (f"{best[0] * 1000:.0f} mm from {best[1]}" if best[1] else "nothing within 0.4 m")
        )
    lines += at_one_end(s)
    bad, many = tips(s)
    lines += [f"{n}: {why}" for n, why in bad]
    return lines, len(s.names), many


def moved(data, start, by, only_one=True):
    d = copy.deepcopy(data)
    hit = 0
    for p in d["parts"]:
        if p["name"].startswith(start):
            p["outline"] = [list(np.add(q, by)) for q in p["outline"]]
            p["holes"] = [[list(np.add(q, by)) for q in h] for h in p["holes"]]
            hit += 1
    if not hit:
        raise SystemExit(f"held.py: the planted fault finds no part called {start!r}. Name one that is in the model.")
    return d


FAULTS = {
    "a sofa hangs 60 mm above the floor": (("Sofa of the family ", (0, 0, 0.06)), "Sofa of the family"),
    "a picture hangs 30 mm before its wall": (("Picture in the living room ", (0.03, 0, 0)), "Picture in the living room"),
    "a stool hangs 40 mm above the floor": (("Stool at the island ", (0, 0, 0.04)), "Stool at the island"),
    "a chair stands half beside the terrace of the table": (("Dining chair 3 ", (0, 0, 0.02)), "Dining chair 3"),
    "a smoke alarm hangs 50 mm below its ceiling": (("Smoke ", (0, 0, -0.05)), "Smoke"),
    "a fan hangs beside its hook": (("Ceiling fan, parents ", (0, 0, -0.08)), "Ceiling fan, parents"),
    "a gutter hangs 60 mm off the roof": (("Gutter 1", (0, -0.4, -0.06)), "Gutter 1"),
    "a stone of the bank floats": (("Stone 128 ", (0, 0, 1.2)), "Stone 128"),
}


def added(data, **parts):
    """The model with boxes put into the air: name=(tag, material, x0, x1, y0, y1, z0, z1)"""
    d = copy.deepcopy(data)
    for name, (tag, mat, x0, x1, y0, y1, z0, z1) in parts.items():
        d["parts"].append(
            dict(
                d["parts"][0],
                name=name,
                tag=tag,
                material=mat,
                outline=[[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]],
                vec=[0, 0, z1 - z0],
                holes=[],
                inst=None,
            )
        )
    return d


# faults that need something of their own: from the face of the wall of the parents out into their room
x_, y_, z_ = P.W0 + 0.10, 38.2, P.D + 2.0  # a solid part of that wall, away from the corner
MADE = {
    "a lamp hangs from nothing but its cable": (
        {
            "Cable into the air": ("30 Lights", "Conduit", x_, x_ + 1.2, y_, y_ + 0.02, z_, z_ + 0.02),
            "Lamp at its end": ("31 Lights", "Lamp warm", x_ + 1.2, x_ + 1.3, y_ - 0.04, y_ + 0.06, z_ - 0.05, z_ + 0.05),
        },
        "Lamp at its end",
    ),
    "a shelf is held only where it touches the wall": (
        {"Shelf from the wall": ("40 Joinery", "Timber", x_, x_ + 1.4, y_, y_ + 0.2, z_, z_ + 0.03)},
        "held only at one end",
    ),
}


def main():
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    bad = 0
    for f in files:
        data = json.load(open(f))
        lines, n, things = report(data)
        if "--planted" in sys.argv:
            for what, ((start, by), hit) in FAULTS.items():
                got = [q for q in report(moved(data, start, by))[0] if q not in lines]
                ok = any(hit in q for q in got)
                bad += not ok
                print("noticed" if ok else "MISSED ", what)
            for what, (boxes, hit) in MADE.items():
                got = [q for q in report(added(data, **boxes))[0] if q not in lines]
                ok = any(hit in q for q in got)
                bad += not ok
                print("noticed" if ok else "MISSED ", what)
            continue
        print(*(lines if "--all" in sys.argv else lines[:60]), sep="\n")
        print(f"=> {f.rsplit('/', 1)[-1]}: {n} solids asked, {things} things that people put down; {len(lines)} not held")
        bad += len(lines)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
