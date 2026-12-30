#!/usr/bin/env python3
"""Walks through the finished model, as a body with a width and a height.   python3 walk.py MODEL.json [ROUTES.json]

The model is cut into columns of 5 cm. In each one stands what is solid, so the test sees furniture, open door leaves, rails, low beams and water, and
knows nothing of the plan. A body stands where its feet have ground and its whole width is free up to its height. It climbs steps of up to 0.20 m.
Doors of rooms stand open as they are drawn, sliding glass is half open. The gates and the front door are opened, except in the test of the small child.
"""

import json
import math
import sys

import numpy as np
import plan as P
import read_model
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, dijkstra

C, SOUTH, TALL, STEP = 0.05, -2.0, 1.90, 0.20
NX, NY = round(P.WIDE / C), round((P.DEEP - SOUTH) / C)
OPENED = (
    "Front door",
    "Gate leaf",
    "Gate for cars",
    "Gate to the water",  # the one of the swimming pool
    "Gate at the foot of the stair",
    "Sliding screen",
    "Shower door",
    "Door of the room for the machines",
)
CHILD = dict(opened=(), tall=0.55, plants=True)  # it crawls under rails and benches, goes through flower beds, and opens no door and no gate
AT_HOME = ("Sofa of the guests", "Family sofa", "Kitchen", "Suite 1", "Suite 2", "Bed of the parents", "Bed of the grandparents")
OUTSIDE = ("Terrace", "Trail beside the pond", "Resting place at the stream", "Side way, at the door of suite 1")
HALF = (0.60, 0.50, 0.45, 0.40, 0.35, 0.30, 0.25)  # half widths of a body
PRIVATE = (
    "Guests",
    "Guests' bath",
    "Grandparents",
    "Grandparents' bath",
    "Suite 1",
    "Bath 1",
    "Suite 2",
    "Bath 2",
    "Parents",
    "Parents' bath, dressing",
    "Helper",
    "Helper's bath",
    "WC",
)
SUITE = {
    "Guests' bath": "Guests",
    "Grandparents' bath": "Grandparents",
    "Helper's bath": "Helper",
    "Parents": "Parents' bath, dressing",
    "Bath 1": "Suite 1",
    "Bath 2": "Suite 2",
}  # to get here one may pass there
UPSTAIRS = (P.W2 + 0.02, P.E0 + 0.05, P.STAIR[2] - 0.05, P.BACK + 0.1)  # here the walk takes the upper of two floors, when it goes there

# a place, and where one stands to use it
STREET = (P.ARRIVE, -1.0)
PLACES = {
    "Front door": (P.ARRIVE, 9.3),
    "Sofa of the guests": (8.05, 12.95),
    "Resting place at the stream": (15.6, 20.85),
    "Far end of the bridge": (18.75, 20.85),
    "Seat beside the trail": (18.98, 26.85),
    "Trail beside the pond": (19.15, 39.2),
    "Court with the tree": (9.4, 22.9),
    "Dining table": (12.0, 35.0),
    "Kitchen": (8.9, 30.85),
    "Family sofa": (8.8, 35.15),
    "Terrace": (8.8, 40.1),
    "Swimming pool": (7.2, 43.4),
    "Lawn behind the pool": (6.6, 48.65),
    "Pond": (14.0, 44.4),
    "Second kitchen": (3.9, 28.0),
    "WC": (2.75, 30.7),
    "WC at the dining place": (12.3, 29.65),
    "Cooking place outside": (11.8, 31.35),
    "Room for the machines": (3.2, 7.4),
    "Lines for the washing": (6.0, 7.5),
    "Laundry": (4.0, 9.7),
    "Bed of the guests": (12.2, 16.2),
    "Bath of the guests": (12.9, 19.35),
    "Bed of the grandparents": (14.15, 26.6),
    "Bath of the grandparents": (12.9, 22.8),
    "Suite 1": (3.4, 18.0),
    "Bath 1": (2.7, 20.6),
    "Suite 2": (3.8, 23.7),
    "Bath 2": (4.85, 20.9),
    "Bed of the parents": (5.3, 37.2),
    "Bath of the parents": (4.4, 33.0),
    "Bed of the helper": (3.7, 13.6),
    "Bath of the helper": (5.4, 12.5),
    "Driver's door, car 1": (4.72, 3.2),
    "Driver's door, car 2": (7.4, 3.2),
    "Spring at the gate": (16.2, 4.75),
    "Machines for cooling": (5.9, 7.3),
    "Hatch over pump and filter": (15.6, 40.3),
    "Side way, at the door of suite 1": (1.0, 17.8),
    "Upper room": (8.6, 35.6),
    "Bath of the upper room": (9.7, 30.75),
    "Balcony": (9.7, 38.6),
}
ABOVE = ("Upper room", "Bath of the upper room", "Balcony")
FROM_TO = [
    ("Driver's door, car 1", "Second kitchen", "with the shopping"),
    ("Driver's door, car 1", "Kitchen", "with the shopping"),
    ("Driver's door, car 1", "Front door", "coming home"),
    ("Front door", "Dining table", "guests come to eat"),
    ("Kitchen", "Dining table", "carrying the food"),
    ("Second kitchen", "Dining table", "carrying the food"),
    ("Dining table", "WC at the dining place", ""),
    ("Laundry", "Lines for the washing", "to dry"),
    ("Driver's door, car 1", "Lines for the washing", ""),
    ("Swimming pool", "WC", "wet, by the side way"),
    ("Family sofa", "Swimming pool", ""),
    ("Bed of the grandparents", "Bath of the grandparents", "at night"),
    ("Bed of the grandparents", "Dining table", ""),
    ("Bed of the guests", "Bath of the guests", "at night"),
    ("Suite 1", "Bath 1", "at night"),
    ("Suite 2", "Bath 2", "at night"),
    ("Side way, at the door of suite 1", "Suite 1", "by its own door"),
    ("Suite 1", "Suite 2", "as one apartment"),
    ("Suite 2", "Dining table", "joins the family"),
    ("Bed of the parents", "Bath of the parents", "at night"),
    ("Bed of the helper", "Second kitchen", "in the morning"),
    ("Laundry", "Bed of the parents", "with clean sheets"),
    ("Machines for cooling", "Hatch over pump and filter", "who repairs"),
    ("Side way, at the door of suite 1", "Swimming pool", "who keeps the pool"),
    ("Suite 2", "Upper room", "goes to work"),
    ("Front door", "Upper room", "a visitor for work"),
    ("Upper room", "Bath of the upper room", ""),
]
cell = lambda x, y: (int((x) / C), int((y - SOUTH) / C))
where = lambda i, j: ((i + 0.5) * C, SOUTH + (j + 0.5) * C)


def solid_parts(file, opened=OPENED, change=None):
    """What is solid in each column: (column, which body, from, to), sorted from below, and what the bodies are"""
    solids, *_ = read_model.load(file)
    if change and "without" in change:
        solids = [s for s in solids if not s[1].startswith(change["without"])]
    if change and "add" in change:
        for name, look, tag, (x0, x1, y0, y1, z0, z1) in change["add"] if isinstance(change["add"], list) else [change["add"]]:
            body = trimesh.creation.box(bounds=[(x0, y0, z0), (x1, y1, z1)])
            solids = [*solids, ("Planted", name, tag, body, dict(name=look))]
    cells, who, zs, looks = [], [], [], []
    for n, (group, name, tag, mesh, look) in enumerate(solids):
        looks.append((name, look["name"], tag))
        if name.startswith(opened):
            continue
        t = mesh.triangles
        nz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2]
        (bx0, by0, _), (bx1, by1, _) = mesh.bounds
        thin = min(bx1 - bx0, by1 - by0) < 1.01 * C  # a pane may stand between two columns: ask at the pane, and not beside it
        for (a, b, c), w in zip(t[abs(nz) > 1e-9], nz[abs(nz) > 1e-9]):
            lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
            i0, i1 = max(0, math.floor(lo[0] / C - 0.5) - thin), min(NX - 1, math.ceil(hi[0] / C) + thin)
            j0, j1 = max(0, math.floor((lo[1] - SOUTH) / C - 0.5) - thin), min(NY - 1, math.ceil((hi[1] - SOUTH) / C) + thin)
            if i1 < i0 or j1 < j0:
                continue
            x, y = (np.arange(i0, i1 + 1) + 0.5031) * C, SOUTH + (np.arange(j0, j1 + 1) + 0.4973) * C
            if thin:
                touch = lambda q, a_, b_: np.where((q > a_ - C / 2) & (q < b_ + C / 2), np.clip(q, a_ + 1e-5, b_ - 1e-5), q)
                x, y = touch(x, bx0, bx1), touch(y, by0, by1)
            x, y = np.meshgrid(x, y, indexing="ij")
            u = ((b[0] - x) * (c[1] - y) - (c[0] - x) * (b[1] - y)) / w
            v = ((c[0] - x) * (a[1] - y) - (a[0] - x) * (c[1] - y)) / w
            s = 1 - u - v
            inside = (u >= 0) & (v >= 0) & (s >= 0)
            if inside.any():
                i, j = np.nonzero(inside)
                cells.append((i + i0) * NY + j + j0)
                zs.append((u * a[2] + v * b[2] + s * c[2])[inside])
                who.append(np.full(len(i), n))
    cells, who, zs = map(np.concatenate, (cells, who, zs))
    o = np.lexsort((zs, who, cells))
    cells, who, zs = cells[o], who[o], zs[o]
    # a closed body is entered and left: two and two belong together
    first = np.r_[True, (cells[1:] != cells[:-1]) | (who[1:] != who[:-1])]
    start = np.maximum.accumulate(np.where(first, np.arange(len(cells)), 0))
    enter = ((np.arange(len(cells)) - start) % 2 == 0) & np.r_[~first[1:], False]
    k = np.nonzero(enter)[0]
    cell_, body, z0, z1 = cells[k], who[k], zs[k], zs[k + 1]
    street = np.array([i * NY + j for i in range(NX) for j in range(round(-SOUTH / C))])
    cell_, body, z0, z1 = (
        np.r_[cell_, street],
        np.r_[body, np.full(len(street), len(looks))],
        np.r_[z0, np.full(len(street), -1.0)],
        np.r_[z1, np.zeros(len(street))],
    )
    looks.append(("Street", "Paving", ""))
    o = np.lexsort((z0, cell_))
    return cell_[o], body[o], z0[o], z1[o], looks


def columns(file, opened=OPENED, change=None, tall=TALL, plants=False, upper=False):
    """For each column the lowest ground with room for a body above it: its height, the height above it that is free, what it is made of"""
    cell_, body, z0, z1, looks = solid_parts(file, opened, change)
    high = np.maximum.accumulate(z1 + 100.0 * cell_)
    top = np.maximum.accumulate(np.where(z1 + 100.0 * cell_ >= high - 1e-9, np.arange(len(cell_)), 0))
    last = np.r_[cell_[1:] != cell_[:-1], True]
    above = np.where(last, 99.0, np.r_[z0[1:], 0])
    ground = high - 100.0 * cell_
    where_x, where_y = (cell_ // NY + 0.5) * C, SOUTH + (cell_ % NY + 0.5) * C
    zone = upper & (where_x > UPSTAIRS[0]) & (where_x < UPSTAIRS[1]) & (where_y > UPSTAIRS[2]) & (where_y < UPSTAIRS[3])
    good = (above - ground >= tall) & (ground < np.where(zone, 2.2, 1.3))
    good &= ~np.array([tag[:2] == "06" for _, _, tag in looks])[body[top]]  # nobody walks on a roof
    floor_above = (np.bincount(cell_, (abs(z1 - P.U) < 0.03) & np.array([tag[:2] == "02" for _, _, tag in looks])[body], NX * NY) > 0)[cell_]
    good &= ~(zone & floor_above & (ground < P.U - 0.3))  # under a table upstairs one does not see the kitchen; beyond the edge one looks down
    Z, H, W = np.full(NX * NY, np.nan), np.full(NX * NY, np.nan), np.full(NX * NY, -1)
    k = np.nonzero(good)[0]
    k = np.r_[k[~zone[k]][::-1], k[zone[k]]]  # the lowest floor is written last, and upstairs the highest
    Z[cell_[k]], H[cell_[k]], W[cell_[k]] = ground[k], above[k], body[top[k]]
    Z, H, W = (a.reshape(NX, NY) for a in (Z, H, W))
    for i, j in ((1, 0), (0, 1)):  # a foot stands over a slit as narrow as one column, such as that between two boards
        a, b = shifted(Z, i, j, np.nan), shifted(Z, -i, -j, np.nan)
        with np.errstate(invalid="ignore"):
            slit = (abs(a - b) < 0.03) & ~(Z > a - 0.05)
        at = np.where(slit, a, np.nan).ravel()[cell_]  # a pane or a rail is as thin as a slit: nothing may stand in it
        with np.errstate(invalid="ignore"):
            stands = np.bincount(cell_, (z1 > at + 0.05) & (z0 < at + tall), NX * NY).reshape(NX, NY) > 0
        slit &= ~stands
        Z, H, W = np.where(slit, a, Z), np.where(slit, shifted(H, i, j, np.nan), H), np.where(slit, shifted(W, i, j, -1), W)
    wet = np.array(
        [
            (m in ("Water", "Pool water", "Falling water") and not name.startswith("Bird bath"))
            or (not plants and m == "Soil" and not name.startswith("Court"))
            for name, m, _ in looks
        ]
        + [False]
    )[W]  # nobody walks on water, or through the plants
    return Z, H, wet & (W >= 0), W, looks


def shifted(a, i, j, fill):
    out = np.full_like(a, fill)
    out[max(0, -i) : NX - max(0, i), max(0, -j) : NY - max(0, j)] = a[max(0, i) : NX - max(0, -i), max(0, j) : NY - max(0, -j)]
    return out


def room_for(Z, H, wet, radii, tall=TALL):
    """The widest body that can stand on each column, as half its width; 0 where nobody can"""
    out = np.zeros(Z.shape)
    alive = ~np.isnan(Z) & ~wet
    n = math.ceil(max(radii) / C)
    ring = sorted(((math.hypot(i, j) * C, i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)))
    k = 0
    for r in sorted(radii):
        while k < len(ring) and ring[k][0] <= r + 1e-9:
            d, i, j = ring[k]
            z, h = shifted(Z, i, j, np.nan), shifted(H, i, j, np.nan)
            with np.errstate(invalid="ignore"):
                alive &= (z <= Z + 0.18 + 0.60 * d) & (h >= Z + tall)  # beside a stair the next step is higher; nothing else may be
            k += 1
        out[alive] = r
    return out


def graph(Z, ok, step):
    index = np.arange(NX * NY).reshape(NX, NY)
    rows, cols, cost = [], [], []
    for i, j in ((1, 0), (0, 1), (1, 1), (1, -1)):
        a = (slice(0, NX - i), slice(max(0, -j), NY - max(0, j)))
        b = (slice(i, NX), slice(max(0, j), NY - max(0, -j)))
        with np.errstate(invalid="ignore"):
            good = ok[a] & ok[b] & (abs(Z[a] - Z[b]) <= step * (1 if i * j == 0 else 1.0))
        rows.append(index[a][good])
        cols.append(index[b][good])
        cost.append(np.full(good.sum(), math.hypot(i, j) * C) + 0.4 * (abs(Z[a] - Z[b])[good] > 0.08))
    r, c, w = map(np.concatenate, (rows, cols, cost))
    return coo_matrix((np.r_[w, w], (np.r_[r, c], np.r_[c, r])), shape=(NX * NY,) * 2).tocsr()


def falls_and_climbs(Z, H, ok, up, down, start):
    """Everywhere that somebody gets to who climbs up to `up` and also drops down as far as `down`. One does not always get back."""
    index = np.arange(NX * NY).reshape(NX, NY)
    rows, cols = [], []
    for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        there, z = shifted(index, i, j, -1), shifted(Z, i, j, np.nan)
        with np.errstate(invalid="ignore"):
            good = ok & shifted(ok, i, j, False) & (z - Z <= up) & (Z - z <= down)
        rows.append(index[good])
        cols.append(there[good])
        # right beside an edge nobody can stand: who falls lands a little further out, through open air
        open_ = np.ones(Z.shape, bool)
        for k in range(1, 5):
            zk, hk = shifted(Z, i * k, j * k, np.nan), shifted(H, i * k, j * k, np.nan)
            with np.errstate(invalid="ignore"):
                open_ &= (zk < Z - 0.15) & (hk > Z + 0.5)
                good = ok & shifted(ok, i * k, j * k, False) & open_ & (Z - zk <= down)
            rows.append(index[good])
            cols.append(shifted(index, i * k, j * k, -1)[good])
    r, c = map(np.concatenate, (rows, cols))
    n = NX * NY  # one more place, from which every start is one step away
    g = coo_matrix((np.ones(len(r) + len(start)), (np.r_[r, np.full(len(start), n)], np.r_[c, start])), shape=(n + 1,) * 2).tocsr()
    order = breadth_first_order(g, n, directed=True, return_predecessors=False)
    out = np.zeros(n + 1, bool)
    out[order] = True
    return out[:n].reshape(NX, NY)


def nearest(ok, at, within=0.45):
    """The column where one stands for this place"""
    i, j = cell(*at)
    n = round(within / C)
    best = min(
        ((math.hypot(a, b), i + a, j + b) for a in range(-n, n + 1) for b in range(-n, n + 1) if 0 <= i + a < NX and 0 <= j + b < NY and ok[i + a, j + b]),
        default=None,
    )
    return best and best[1] * NY + best[2]


def closed_rooms(*open_):
    shut = np.zeros((NX, NY), bool)
    keep = {r for o in open_ for r in (o, SUITE.get(o))}
    for name in PRIVATE:
        if name not in keep:
            x0, x1, y0, y1, _ = P.ROOMS[name]
            shut[cell(x0 + 0.1, 0)[0] : cell(x1 - 0.1, 0)[0], cell(0, y0 + 0.1)[1] : cell(0, y1 - 0.1)[1]] = True
    return shut


def room_at(at):
    return next((n for n, (x0, x1, y0, y1, _) in P.ROOMS.items() if x0 <= at[0] <= x1 and y0 <= at[1] <= y1), None)


def walk(Z, room, a, b, half=0.30, step=STEP):
    """The shortest way: metres, steps, narrowest width, the way itself. None when there is none."""
    shut = closed_rooms(*(r for r in (room_at(a), room_at(b)) if r))
    ok = (room >= half - 1e-9) & ~shut
    s, t = nearest(ok, a), nearest(ok, b)
    if s is None or t is None:
        return None
    d, pre = dijkstra(graph(Z, ok, step), directed=False, indices=s, return_predecessors=True)
    if not np.isfinite(d[t]):
        return None
    way = [t]
    while way[-1] != s:
        way.append(pre[way[-1]])
    way = np.array(way[::-1])
    i, j = way // NY, way % NY
    z = Z[i, j]
    jumps = np.diff(z)
    metres = float(np.hypot(np.diff(i), np.diff(j)).sum() * C)
    widest = half
    for r in sorted(HALF):  # the widest body that still finds a way
        if r > half:
            ok2 = (room >= r - 1e-9) & ~shut
            s2, t2 = nearest(ok2, a, 0.6), nearest(ok2, b, 0.6)
            if s2 is None or t2 is None:
                break
            _, label = connected_components(graph(Z, ok2, step), directed=False)
            if label[s2] != label[t2]:
                break
            widest = r
    on = sorted({LOOKS[1][LOOKS[0][int(p) // NY, int(p) % NY]][0] for p, d_ in zip(way[1:], jumps) if abs(d_) > 0.08})
    return dict(
        on=on,
        metres=metres,
        up=int((jumps > 0.08).sum()),
        down=int((jumps < -0.08).sum()),
        rise=float(jumps[jumps > 0].sum()),
        width=2 * widest,
        straight=math.dist(a, b),
        way=[where(int(p) // NY, int(p) % NY) for p in way[::6]],
    )


def one(job):
    name, a, b, why, up = job
    global LOOKS
    data, LOOKS = DATA[up], NAMES[up]
    got = walk(*data, a, b)
    free = walk(*data, a, b, 0.35, 0.03)  # a wheelchair of 0.70 m; no step above 3 cm
    return name, got, free is not None, free and free["metres"], why


def seen_from_street(file, change=None):
    """Which share of the upper storey somebody sees who walks along the far side of the street, with every gate closed. Trees and neighbours do not count as cover."""
    cell_, body, z0, z1, looks = solid_parts(file, (), change)
    top = np.full(NX * NY, -9.0)
    np.maximum.at(top, cell_, z1)
    top = top.reshape(NX, NY)
    x0, x1, y0, y1 = P.ROOFS["upper"].rect
    goals = [(x, y) for x in np.arange(x0 + 0.1, x1, 0.4) for y in np.arange(y0 + 0.1, y1, 0.4)]
    out = {}
    for ex in np.arange(-20, 41, 2.0):
        n = 0
        for x, y in goals:
            z = top[cell(x, y)]
            s = np.linspace(0, 1, 500)
            px, py, pz = ex + (x - ex) * s, -7.5 + (y + 7.5) * s, 1.6 + (z + 0.02 - 1.6) * s
            inside = (px > 0) & (px < P.WIDE) & (py > SOUTH) & (np.hypot(px - x, py - y) > 0.3)
            n += not (top[(px[inside] / C).astype(int), ((py[inside] - SOUTH) / C).astype(int)] > pz[inside]).any()
        out[float(ex)] = round(n / len(goals), 2)
    return out


def drops(Z, H, room, wet, W, looks):
    """Where somebody can walk up to a fall of 1.0 m or more with no rail"""
    ok, found = room >= 0.25, {}
    ground = np.array([t[:2] in ("01", "02") for _, _, t in looks] + [False])[W]
    with np.errstate(invalid="ignore"):
        for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            near = [(shifted(Z, i * k, j * k, np.nan), shifted(H, i * k, j * k, np.nan)) for k in range(1, 9)]
            falls = np.zeros(Z.shape, bool)
            free = np.ones(Z.shape, bool)
            for z, h in near:
                free &= ~np.isnan(z) & (z < Z + 0.25) & (h > Z + 1.0)  # one falls through open air, and not through a rail
                falls |= free & (Z - z > 0.995)  # where the building code asks for a barrier
            for a, b in zip(*np.nonzero(ok & falls & ground)):
                found.setdefault(looks[W[a, b]][0], []).append(where(a, b))
    return {k: (len(v), np.round(np.mean(v, 0), 1).tolist()) for k, v in found.items() if len(v) > 8}


def closed_doors():
    """A leaf in every outer door opening, shut: the model draws some of them open, and the child finds them closed (their catches are asked in
    dimensions.py). An opening that has no door stays open, and the child goes through it"""
    leaves = []
    for n, w in enumerate(P.WALLS, 1):
        for a, b, sill, head, what in w.openings:
            if not (what == "front door" or what.startswith(("door", "slide", "glass"))) or sill >= 1.0 or not P.inward(w, (a + b) / 2):
                continue
            across, along = (w.lo, w.lo + w.t), (a, b)
            x, y = (along, across) if w.way == "x" else (across, along)
            leaves.append((f"Shut door, wall {n}", "Timber", "04 Doors and shutters", (*x, *y, w.floor + sill, w.floor + head)))
    return leaves


def child(file, change=None):
    """Where a small child gets to water by itself: from inside the home, doors closed, to any water; and from anywhere outside to the swimming pool,
    whose gate is closed: {which water: how many places}"""
    if not (change and change.get("open")):
        add = (change or {}).get("add", [])
        change = {**(change or {}), "add": [*closed_doors(), *(add if isinstance(add, list) else [add])]}
    Z, H, wet, W, looks = columns(file, change=change, **CHILD)
    ok = room_for(Z, H, wet, (0.05,), CHILD["tall"]) >= 0.05
    found = {}
    for names, only in ((AT_HOME, ""), (OUTSIDE, "Swimming pool")):
        starts = [k for n in names if (k := nearest(ok, PLACES[n])) is not None]
        reach = falls_and_climbs(Z, H, ok, 0.50, 1.5, starts)  # as high as onto a chair, and from there further
        for a, b in zip(*np.nonzero(wet)):
            n = looks[W[a, b]][0]
            if n.startswith(only) and reach[max(0, a - 7) : a + 8, max(0, b - 7) : b + 8].any():
                found[n] = found.get(n, 0) + 1
    return found


# where the path along the pond arrives at the swimming pool it goes on, and does not end at the glass: from, to, the longest way between them
ROUNDS = {"the path along the pond ends at the glass of the pool: one has to turn back": ((14.2, 46.85), (12.0, 46.9), 4.0)}
# a main way keeps a clear width past the furniture that stands in it: from, to, half that width
MAIN_WAYS = {"less than 1.0 m is left free in the way across the court, past the resting place": ((10.0, 20.9), (15.0, 20.9), 0.50)}


def narrowed_or_cut(file, change=None):
    """A round that is open, and main ways that keep their width: the names of those that do not"""
    Z, H, wet, *_ = columns(file, change=change)
    room, out = room_for(Z, H, wet, (0.50, 0.25)), []
    for what, (a, b, longest) in ROUNDS.items():
        ok = room >= 0.25
        i, j = nearest(ok, a), nearest(ok, b)
        if i is None or j is None or not dijkstra(graph(Z, ok, STEP), indices=i)[j] <= longest:
            out.append(what)
    for what, (a, b, half) in MAIN_WAYS.items():
        ok = room >= half
        i, j = nearest(ok, a), nearest(ok, b)
        _, label = connected_components(graph(Z, ok, STEP), directed=False)
        if i is None or j is None or label[i] != label[j]:
            out.append(what)
    return out


def nobody_turns_back(file, change=None):
    """No way ends in nothing: the far end of the bridge is reached from the street without the bridge, round by the pond"""
    without = ("Bridge,", *((change["without"],) if change and "without" in change else ()))
    Z, H, wet, *_ = columns(file, change={**(change or {}), "without": without})
    ok = room_for(Z, H, wet, (0.30,)) >= 0.30
    _, label = connected_components(graph(Z, ok, STEP), directed=False)
    start, far = label[nearest(ok, STREET)], nearest(ok, (19.2, 21.0))  # where the bridge lands
    return [] if far is not None and label[far] == start else ["the bridge ends in nothing: one has to turn back on it"]


def things_out_of_reach(file, maps):
    """Everything in the house that nobody can stand before: {thing: where one would stand}. maps: ground floor and upper floor, as (Z, H, wet, room)"""
    import details

    out, labels = {}, []
    for Z, _, _, room in maps:
        ok = room >= 0.25
        _, label = connected_components(graph(Z, ok, STEP), directed=False)
        labels.append((ok, label, label[nearest(ok, STREET)]))
    for t in details.look(json.load(open(file, encoding="ascii")))[0]:
        x = (t.lo[0] + t.hi[0]) / 2
        if t.kind in ("table", "chair", "other"):
            continue  # one comes to a table by its chairs, and to a chair by its table
        if t.kind == "bed":  # from both sides, when two sleep in it
            spots = [t.at(t.lo[0] - 0.30, 0.65, 0), t.at(t.hi[0] + 0.30, 0.65, 0)]
            need = 2 if t.hi[0] > 1.55 else 1
        elif t.kind == "shower":
            spots, need = [t.at(x + a, (t.lo[1] + t.hi[1]) / 2 + b, 0) for a in (-0.15, 0, 0.15) for b in (-0.15, 0, 0.15)], 1
        else:
            spots, need = [t.at(x, t.lo[1] - 0.32, 0)], 1
        ok, label, home = labels[int(t.at(0, 0, 0)[2] > 1)]
        there = sum((k := nearest(ok, p[:2], 0.25)) is not None and label[k] == home for p in spots)
        if there < need:
            out[t.name] = [round(float(v), 1) for v in spots[0][:2]]
    return out


def verdict(file, change=None):
    """What a short walk finds: places that one no longer reaches, or no longer without a step, open edges, and water that a small child gets to"""
    lost, edges, maps = [], [], []
    for up in (False, True):
        Z, H, wet, W, looks = columns(file, change=change, upper=up)
        room = room_for(Z, H, wet, (0.35, 0.30, 0.25))
        maps.append((Z, H, wet, room))
        for half, step, how in ((0.30, STEP, ""), (0.35, 0.03, ", without a step")):
            ok = room >= half
            _, label = connected_components(graph(Z, ok, step), directed=False)
            start = label[nearest(ok, STREET)]
            lost += [n + how for n, at in PLACES.items() if (n in ABOVE) == up and ((k := nearest(ok, at)) is None or label[k] != start)]
        edges += list(drops(Z, H, room, wet, W, looks))
    lost += [f"{n}, to stand before it" for n in things_out_of_reach(file, maps)]
    lost += nobody_turns_back(file, change) + narrowed_or_cut(file, change)
    return lost, sorted(set(edges)), child(file, change)


PLANTED = {  # what somebody could get wrong, and which of the three answers has to notice it
    "a wardrobe stands in the way across": (0, dict(add=("Wardrobe", "Timber", "09 Things", (11.2, 11.9, 20.0, 21.7, P.M, P.M + 2.0)))),
    "a door is too low": (0, dict(add=("Beam", "Timber", "05 Posts and beams", (13.7, 14.9, 21.6, 21.8, P.M + 1.7, P.M + 1.9)))),
    "somebody leaves a cupboard on the landing": (0, dict(add=("Cupboard", "Timber", "09 Things", (6.7, 8.8, 28.5, 29.5, P.U, P.U + 1.0)))),
    "the balcony has no rail to the sea": (1, dict(without="Rail of the balcony, sea")),
    "the bridge is left without its trail": (0, dict(without="Trail,")),
    "the outer doors stand open": (2, dict(open=True, without="Glass door")),
    "the bed between the dining place and the pond is gone": (1, dict(without="Bed between the dining place")),
    "one pane of the glass fence is missing": (2, dict(without="Glass fence to the pool, street, right 2")),
    "the gate of the swimming pool stands open": (2, dict(without="Gate to the water, pool")),
    "the gate where the path arrives is a fixed pane": (
        0,
        dict(add=("Pane", "Glass", "08 Fences and gates", (13.39, 13.41, 46.35, 47.40, P.GARDEN, P.GARDEN + 1.2))),
    ),
    "the bench of the resting place stands across the mouth of the way": (
        0,
        dict(add=("Bench", "Timber", "09 Things", (11.05, 11.45, 20.11, 20.86, P.M, P.M + 0.45))),
    ),
}
DATA = NAMES = LOOKS = None
if __name__ == "__main__":
    import concurrent.futures

    file = sys.argv[1]
    if "--planted" in sys.argv:
        with concurrent.futures.ProcessPoolExecutor(8) as pool:
            whole, *broken = pool.map(verdict, [file] * (len(PLANTED) + 1), [None, *(c for _, c in PLANTED.values())])
        print("as designed:", whole)
        missed = 0
        for (n, (k, _)), got in zip(PLANTED.items(), broken):
            new = sorted(set(got[k]) - set(whole[k]))
            missed += not new
            print(f"{'noticed' if new else 'MISSED '}  {n}: {', '.join(new)[:150]}")
        sys.exit(bool(missed))
    maps = [columns(file, upper=up) for up in (False, True)]
    DATA = [(Z, room_for(Z, H, wet, HALF)) for Z, H, wet, *_ in maps]
    NAMES = [(W, looks) for *_, W, looks in maps]
    jobs = [(f"street to: {n}", STREET, at, "", n in ABOVE) for n, at in PLACES.items()] + [
        (f"{a} to: {b}", PLACES[a], PLACES[b], why, a in ABOVE or b in ABOVE) for a, b, why in FROM_TO
    ]
    with concurrent.futures.ProcessPoolExecutor(8) as pool:  # each worker is a copy of this process, with the maps in it
        got = list(pool.map(one, jobs))
    bad, hard = [], []
    print(f"{'way':58} {'metres':>6} {'straight':>8} {'steps':>6} {'width':>6}  in a wheelchair of 0.70 m")
    for name, g, free, long_, why in got:
        if g is None:
            bad.append(name)
            print(f"{name:58} NO WAY")
            continue
        steps = g["up"] + g["down"]
        print(f"{name:58} {g['metres']:6.1f} {g['straight']:8.1f} {steps:6d} {g['width']:6.2f}  {'yes, %.0f m' % long_ if free else 'no'}  {why}")
        if g["width"] < 0.70 or (g["metres"] > 2.0 * g["straight"] + 4 and g["metres"] > 8):
            hard.append(f"{name}: {g['metres']:.0f} m for {g['straight']:.0f} m, {g['width']:.2f} m wide")
    print("\nNO WAY TO:", *(bad or ["nothing"]), sep="\n  ")
    ends = nobody_turns_back(file) + narrowed_or_cut(file)
    print("WAYS that end in nothing:", *(ends or ["none"]), sep="\n  ")
    print("DIFFICULT:", *(hard or ["nothing"]), sep="\n  ")
    far = things_out_of_reach(file, [(Z, H, wet, room) for (Z, H, wet, *_), (_, room) in zip(maps, DATA)])
    print("THINGS that nobody can stand before:", *([f"{k}: {v}" for k, v in far.items()] or ["none"]), sep="\n  ")
    heads = {}
    for (Z, H, wet, W, looks), (_, room) in zip(maps, DATA):  # over every step that somebody climbs
        for n, (name, *_) in enumerate(looks):
            if name.startswith(("Step", "Stair to the upper room, tread")):
                here = (W == n) & (room >= 0.25)
                if here.any() and (H - Z)[here].min() < 2.0 - 0.005:
                    heads[name] = round(float((H - Z)[here].min()), 2)
    print("STEPS with less than 2.0 m above them:", *([f"{k}: {v}" for k, v in heads.items()] or ["none"]), sep="\n  ")
    edges = {}
    for (Z, H, wet, W, looks), (_, room) in zip(maps, DATA):
        edges |= drops(Z, H, room, wet, W, looks)
    print("EDGES with a fall of 1.0 m or more and no rail (columns, middle):", *([f"{k}: {v}" for k, v in edges.items()] or ["none"]), sep="\n  ")
    water = child(file)
    print(
        "WATER that a small child gets to: any from inside the home with its doors closed, and the swimming pool from anywhere:",
        *([f"{k}: {v}" for k, v in water.items()] or ["none"]),
        sep="\n  ",
    )
    seen = seen_from_street(file)
    print(
        "SHARE of the upper storey that one sees from the far side of the street, walking from 20 m before the plot to 20 m behind it:",
        {k: v for k, v in seen.items() if v} or "none",
    )
    if len(sys.argv) > 2:
        json.dump(
            [(n, g and g["way"], g and [g["metres"], g["up"] + g["down"], g["width"], long_ if free else None]) for n, g, free, long_, _ in got],
            open(sys.argv[2], "w"),
        )
    wrong = [*bad, *ends, *far, *heads, *edges, *water]  # a hard way is for somebody to judge, these are faults
    print(f"=> {len(got)} ways walked, {len(hard)} hard; {len(wrong)} faults")
    sys.exit(bool(wrong))
