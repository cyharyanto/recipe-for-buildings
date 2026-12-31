"""Two lines that have nothing to do with each other share no place.

The trades draw their runs along common trunks. Water comes first, for its falls, then ducts and condensate. Each line of the cooling then moves clear of
those and of the other system, and the cables move clear of all of them: a run keeps the way it was drawn wherever that way is free, and where it is not,
takes the nearest way beside, below or above it that stays in the wall, the floor or the ceiling it was in.

The ways are found once and kept in lanes.json; a build looks them up. After the drawn runs or what stands around them have changed, delete the
table and build the three uses with LANES_SEARCH=1 (some minutes each), then run through.py on each.

Invariants: a run keeps its name, its thickness and what it joins; its ends stay joined; where no free way exists the build stops and says where.
"""

import heapq
import itertools
import json
import math
import os
import re
from pathlib import Path

import plan as P
import solids

STEP = 0.35  # how far beside its drawn way a run is looked for
ROOM_AIR = 6.0  # a metre of run through the open air of a room costs this much more than one that is covered
TURN = 0.03  # an elbow costs as much as this much run
TRIES = 200_000  # places looked at before a way counts as not found


def extent(p):
    pts = [[q[i] + p["vec"][i] * t for i in range(3)] for q in p["outline"] for t in (0, 1)]
    return tuple(min(q[i] for q in pts) for i in range(3)), tuple(max(q[i] for q in pts) for i in range(3))


def clipped(pts, i, c, sign):
    """The part of a polygon on one side of the plane where axis i is c"""
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        da, db = sign * (a[i] - c), sign * (b[i] - c)
        if da >= 0:
            out.append(a)
        if da * db < 0:
            out.append([a[k] + (b[k] - a[k]) * da / (da - db) for k in range(3)])
    return out


def pieces_of(outline, axes):
    """A sloped outline cut into narrow strips, so that the box of each hugs it"""
    if not axes:
        return [outline]
    i, rest = axes[0], axes[1:]
    lo, hi = min(q[i] for q in outline), max(q[i] for q in outline)
    n = max(1, math.ceil((hi - lo) / 0.1))
    out = []
    for k in range(n):
        strip = clipped(clipped(outline, i, lo + (hi - lo) * k / n, 1), i, lo + (hi - lo) * (k + 1) / n, -1)
        if strip:
            out += pieces_of(strip, rest)
    return out


def boxes_of(p):
    """The boxes that a part fills: a sloped length is cut short enough that its boxes hug it"""
    v = p["vec"]
    long = [abs(c) for c in v]
    if sum(c > 0.02 for c in long) < 2:
        lo, hi = extent(p)
        sizes = [hi[i] - lo[i] for i in range(3)]
        # a slope shows as an outline whose corners lie off the faces of its box
        if all(min(abs(q[i] - lo[i]), abs(q[i] - hi[i])) < 0.02 for q in p["outline"] for i in range(3)):
            return [(lo, hi)]
        axes = [i for i in range(3) if long[i] < 1e-6 and sizes[i] > 0.15]
        return [extent(dict(p, outline=strip)) for strip in pieces_of(p["outline"], axes[:2])]
    n = math.ceil(math.hypot(*v) / 0.08)
    return [extent(dict(p, outline=[[q[i] + v[i] * k / n for i in range(3)] for q in p["outline"]], vec=[c / n for c in v])) for k in range(n)]


class Space:
    """Boxes, found by where they are"""

    CELL = 0.5

    def __init__(self):
        self.cells, self.flat, self.beside = {}, set(), set()
        self.shut = lambda q, r: False  # places that no box describes

    def add(self, box, flat=False, beside=False):
        """flat: a ceiling or a lid, which a run goes down through and never lies in.
        beside: a pipe with its distance, which a run may cross and never lies alongside"""
        if beside:
            self.beside.add(box)
        if flat:
            self.flat.add(box)
        lo, hi = box
        for key in itertools.product(*(range(int(lo[i] // self.CELL), int(hi[i] // self.CELL) + 1) for i in range(3))):
            self.cells.setdefault(key, []).append(box)

    def near(self, lo, hi):
        seen = {}
        for key in itertools.product(*(range(int(lo[i] // self.CELL), int(hi[i] // self.CELL) + 1) for i in range(3))):
            for box in self.cells.get(key, ()):
                if all(box[0][i] <= hi[i] and box[1][i] >= lo[i] for i in range(3)):
                    seen[box] = None
        return list(seen)


def meets(a, b, box, r):
    """Does a square run of half width r from a to b share a place with the box?"""
    t0, t1 = 0.0, 1.0
    for i in range(3):
        lo, hi = box[0][i] - r + 1e-4, box[1][i] + r - 1e-4
        d = b[i] - a[i]
        if abs(d) < 1e-9:
            if not lo < a[i] < hi:
                return False
            continue
        u, v = sorted(((lo - a[i]) / d, (hi - a[i]) / d))
        t0, t1 = max(t0, u), min(t1, v)
        if t0 >= t1:
            return False
    return True


def free(space, a, b, r, level=None):
    """Does a run from a to b meet nothing?"""
    lo, hi = [min(a[i], b[i]) - r for i in range(3)], [max(a[i], b[i]) + r for i in range(3)]
    if level is None:  # does it run level, or go up or down?
        level = abs(b[2] - a[2]) < 0.5 * math.dist(a, b)
    steps = max(1, math.ceil(math.dist(a, b) / 0.03))
    if any(space.shut(tuple(a[i] + (b[i] - a[i]) * k / steps for i in range(3)), r) for k in range(steps + 1)):
        return False
    along = abs(b[1] - a[1]) > 0.5 * math.dist(a, b)  # the pipes of the trench run along the side way, which is y
    return not any(meets(a, b, box, r) for box in space.near(lo, hi) if (level or box not in space.flat) and (along or box not in space.beside))


def in_air(q, ceiling):
    """Is q in the open air of a room, where a run would be seen?"""
    for name, (x0, x1, y0, y1, floor) in P.ROOMS.items():
        if x0 + 0.005 < q[0] < x1 - 0.005 and y0 + 0.005 < q[1] < y1 - 0.005 and floor + 0.005 < q[2] < floor + 3.2:
            if q[2] < ceiling(name, q[1]) - 0.005:
                return True
    return False


def offsets():
    steps = sorted({k * s for k in (0.022, 0.04, 0.056, 0.064, 0.08, 0.1, 0.13, 0.17, 0.22, 0.28, STEP) for s in (-1, 1)} | {0.0})
    out = [o for o in itertools.product(steps, repeat=3) if sum(c != 0 for c in o) in (1, 2) and math.hypot(*o) <= STEP + 1e-9]
    return sorted(out, key=lambda o: (math.hypot(*o), sum(c != 0 for c in o), o))


OFFSETS = offsets()


def clear_node(space, q, r, ceiling, level):
    """The nearest free place for a joint: covered before open"""
    if free(space, q, q, r, level):
        return q
    open_air = None
    for o in OFFSETS:
        n = tuple(round(q[i] + o[i], 3) for i in range(3))
        if free(space, n, n, r, level):
            if not in_air(n, ceiling) or in_air(q, ceiling):
                return n
            open_air = open_air or n
    return open_air


def path(space, a, b, r, ceiling, reach):
    """A way from a to b along the three axes that meets nothing: on the grid of the faces of what stands around"""
    lo, hi = [min(a[i], b[i]) - reach for i in range(3)], [max(a[i], b[i]) + reach for i in range(3)]
    near = space.near(lo, hi)
    lines = []
    for i in range(3):
        must = {a[i], b[i]}
        may = {round(v, 3) for box in near for v in (box[0][i] - r - 0.001, box[1][i] + r + 0.001) if lo[i] <= v <= hi[i]}
        may |= {round(v + s, 3) for v in (a[i], b[i]) for s in (-0.1, -0.05, 0.05, 0.1) if lo[i] <= v + s <= hi[i]}
        got = sorted(must)
        for v in sorted(may, key=lambda v: min(abs(v - a[i]), abs(v - b[i]))):
            if len(got) >= (36 if reach <= STEP else 56):
                break
            if all(abs(v - g) > 0.004 for g in got):
                got.append(v)
        lines.append(sorted(got))
    start = tuple(lines[i].index(a[i]) for i in range(3))
    goal = tuple(lines[i].index(b[i]) for i in range(3))
    at = lambda n: tuple(lines[i][n[i]] for i in range(3))
    d = [b[i] - a[i] for i in range(3)]
    L2 = sum(c * c for c in d) or 1.0

    def off(q):
        t = max(0.0, min(1.0, sum((q[i] - a[i]) * d[i] for i in range(3)) / L2))
        return math.dist(q, [a[i] + t * d[i] for i in range(3)])

    best, back = {(start, -1): 0.0}, {}
    queue = [(0.0, 0.0, start, -1)]
    for _ in range(TRIES):
        if not queue:
            break
        _, cost, n, axis = heapq.heappop(queue)
        if cost > best[n, axis]:
            continue
        if n == goal:
            out = [at(n)]
            key = (n, axis)
            while key in back:
                key = back[key]
                out.append(at(key[0]))
            return out[::-1]
        p = at(n)
        for i in range(3):
            for s in (-1, 1):
                k = n[i] + s
                if not 0 <= k < len(lines[i]):
                    continue
                m = (*n[:i], k, *n[i + 1 :])
                q = at(m)
                if not free(space, p, q, r):
                    continue
                length = math.dist(p, q)
                mid = tuple((p[j] + q[j]) / 2 for j in range(3))
                c = cost + length * (1 + 2 * off(mid) + (ROOM_AIR if in_air(mid, ceiling) else 0)) + (TURN if i != axis and axis >= 0 else 0)
                if c < best.get((m, i), 1e18):
                    best[m, i] = c
                    back[m, i] = (n, axis)
                    heapq.heappush(queue, (c + math.dist(q, b), c, m, i))
    return None


def straighten(pts):
    out = [pts[0]]
    for p, q in zip(pts[1:], pts[2:]):
        u, v = [p[i] - out[-1][i] for i in range(3)], [q[i] - out[-1][i] for i in range(3)]
        cross = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if math.hypot(*cross) > 1e-6 * max(math.hypot(*v), 1e-9):
            out.append(p)
    out.append(pts[-1])
    return list(zip(out, out[1:]))


def ends(p):
    """The two ends of the axis of a square run, and its half width"""
    a = tuple(round(sum(q[i] for q in p["outline"]) / len(p["outline"]), 3) for i in range(3))
    b = tuple(round(a[i] + p["vec"][i], 3) for i in range(3))
    return a, b, math.dist(p["outline"][0], p["outline"][1]) / 2


TABLE = Path(__file__).with_name("lanes.json")  # the ways that were found, one run a line: [kind, from, to, half width, corners]
SEARCH = os.environ.get("LANES_SEARCH")  # set it, to look for ways for runs that the table does not hold
NEAR = 0.002  # a drawn run is the one in the table if no coordinate differs by more than this
ROWS = {}


def rows():
    if not ROWS:
        for kind, a, b, r, pts in json.loads(TABLE.read_text()) if TABLE.exists() else []:
            ROWS.setdefault(kind, []).append((a, b, r, pts))
        ROWS.setdefault("", [])
    return ROWS


def keep():
    out = sorted([kind, list(a), list(b), r, [list(q) for q in pts]] for kind, got in ROWS.items() for a, b, r, pts in got)
    tmp = TABLE.with_suffix(".tmp")
    tmp.write_text("[\n" + ",\n".join(json.dumps(row, separators=(",", ":")) for row in out) + "\n]\n")
    os.replace(tmp, TABLE)


def kind_of(name):
    return name.split(".")[0] if name.startswith("Refrigerant") else name.split(" ")[0]


def known(kind, a, b, r):
    for u, v, s, pts in rows().get(kind, ()):
        if abs(s - r) < NEAR and all(abs(u[i] - a[i]) < NEAR and abs(v[i] - b[i]) < NEAR for i in range(3)):
            return pts
    return None


def search(group, space, ceiling):
    """[(part, a, b, r, corners of the way that meets nothing)] for every run of the group that the table lacks and that has to move"""
    runs = [(p, *ends(p)) for p in group]
    radius, level = {}, {}
    for _, a, b, r in runs:
        flat = abs(b[2] - a[2]) < 0.5 * math.dist(a, b)
        for q in (a, b):
            level[q] = level.get(q, False) or flat
            radius[q] = max(r, radius.get(q, 0))
    moved, stuck, out = {}, [], []
    for p, a, b, r in runs:
        if known(kind_of(p["name"]), a, b, r) is not None:
            continue
        for q in (a, b):
            if q not in moved:
                n = clear_node(space, q, radius[q], ceiling, level[q])
                if n is None:
                    stuck.append(f"a joint at {q} has no free place within {STEP} m")
                moved[q] = n or q
        u, v = moved[a], moved[b]
        if u == v:
            out.append((p, a, b, r, []))
        elif free(space, u, v, r) and (u, v) == (a, b):
            continue
        elif free(space, u, v, r) and sum(abs(u[i] - v[i]) > 1e-3 for i in range(3)) <= 1:
            out.append((p, a, b, r, [u, v]))
        else:
            way = next((w for reach in (0.2, STEP, 0.8) if (w := path(space, u, v, r, ceiling, reach))), None)
            if way is None:
                stuck.append(f"{p['name'].split(' {')[0]} from {a} to {b} finds no free way")
            else:
                pieces = straighten(way)
                out.append((p, a, b, r, [pieces[0][0]] + [t for _, t in pieces]))
    return out, stuck


def clear(group, space, ceiling, draw, gone):
    """Lay the runs of this group on their ways. The build only looks them up in the table, so it takes no time and gives the same house every time.
    gone(name, a, b) is told of each drawn run that gives way, and draw(part, k, a, b, r) draws each length that replaces it. With LANES_SEARCH set, a run that the table lacks is searched for first (space() gives what it must miss) and written into the table. A run
    that the table lacks stays as drawn, and through.py names whatever it meets"""
    stuck = []
    if SEARCH and group:
        found, stuck = search(group, space(), ceiling)
        for p, a, b, r, pts in found:
            rows().setdefault(kind_of(p["name"]), []).append((a, b, r, [[round(float(c), 3) for c in q] for q in pts]))
        keep()
    for p in group:
        a, b, r = ends(p)
        pts = known(kind_of(p["name"]), a, b, r)
        if pts is None:
            continue
        solids.parts.remove(p)
        gone(p["name"], a, b)
        if pts:  # an end that did not move stays the very same number, so that what joined it still does
            start = [sum(q[i] for q in p["outline"]) / len(p["outline"]) for i in range(3)]
            own = (start, [start[i] + p["vec"][i] for i in range(3)])
            pts = [next((q for q in own if all(abs(q[i] - s[i]) < NEAR for i in range(3))), s) for s in pts]
        for k, (u, v) in enumerate(zip(pts, pts[1:])):
            draw(p, k, tuple(u), tuple(v), r)
    return stuck


def obstacles(test, extra=(), flat=r"Flat ceiling"):
    space = Space()
    for p in solids.parts:
        ceiling_or_lid = re.match(flat, p["name"]) is not None
        if ceiling_or_lid or test(p["name"]):
            for box in boxes_of(p):
                space.add(box, ceiling_or_lid)
    for lo, hi in extra:
        space.add((tuple(lo), tuple(hi)))
    return space


EDGE = 0.025  # wood that stays above and below a hole in a rafter or joist. Assumed: AS 1684 was not read
LYING = re.compile(r"(Rafter |Hip or ridge |Floor joist )")


class Timbers:
    """The rafters, hips and joists, asked where a line may be drilled through: across them, in the middle of their height. A truss that comes
    from a factory is not drilled at all; its parts stand in the way like any other obstacle"""

    def __init__(self):
        self.space, self.of = Space(), {}
        for p in solids.parts:
            if LYING.match(p["name"]):
                box = extent(p)
                self.space.add(box)
                self.of.setdefault(box, []).append(self.section(p, box))

    @staticmethod
    def section(p, box):
        """(a corner, the way across, how thick, the way along, its side view as [(along, height)])"""
        v, o = p["vec"], p["outline"]
        if abs(v[2]) > 0.9 * math.hypot(*v):  # drawn as a plan that is pulled up: a box
            lo, hi = box
            i = 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1
            across, along = ((1.0, 0.0), (0.0, 1.0)) if i == 0 else ((0.0, 1.0), (1.0, 0.0))
            w = hi[1 - i] - lo[1 - i]
            return (lo[0], lo[1]), across, hi[i] - lo[i], along, [(0.0, lo[2]), (w, lo[2]), (w, hi[2]), (0.0, hi[2])]
        thick = math.hypot(v[0], v[1])
        across = (v[0] / thick, v[1] / thick)
        along = (-across[1], across[0])
        at = (o[0][0], o[0][1])
        return at, across, thick, along, [((q[0] - at[0]) * along[0] + (q[1] - at[1]) * along[1], q[2]) for q in o]

    def shut(self, q, r):
        """Would a line of this half width at q cut the edge of a rafter, or take it from above to below?"""
        lo, hi = [c - r for c in q], [c + r for c in q]
        for box in self.space.near(lo, hi):
            for at, across, thick, along, side in self.of[box]:
                d = (q[0] - at[0]) * across[0] + (q[1] - at[1]) * across[1]
                if not -r < d < thick + r:
                    continue
                u = (q[0] - at[0]) * along[0] + (q[1] - at[1]) * along[1]
                first, last = min(s[0] for s in side), max(s[0] for s in side)
                if not first - r < u < last + r:
                    continue
                low, high = heights(side, max(first + 1e-6, min(last - 1e-6, u)))
                if low - 1e-3 < q[2] + r and q[2] - r < high + 1e-3 and not (q[2] - r >= low + EDGE and q[2] + r <= high - EDGE):
                    return True
        return False


def heights(side, u):
    """The lowest and the highest place of a side view at this place along it"""
    zs = [
        a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0]) for a, b in zip(side, side[1:] + side[:1]) if min(a[0], b[0]) <= u <= max(a[0], b[0]) and a[0] != b[0]
    ]
    return min(zs), max(zs)


PIPE = re.compile(r"(DP|SW|WS|RW|RM|VT|C|H|HR|PL|ST)\b.*\.\d+$")


def water_and_air(name):
    return bool(PIPE.match(name)) or re.match(r"Sleeve \d+ for |Duct of |Condensate, ", name) is not None
