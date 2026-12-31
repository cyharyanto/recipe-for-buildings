"""All water of the stream house: rain, waste, cold, hot, rain water in use, the stream and pond, the swimming pool.

build(use) runs after the home is built. It reads the places of fixtures, machines and roofs from the solids that are there, so that a
thing that moves takes its pipes with it. Every pipe is a closed prism along its axis, named "<system> <run>.<n>", so that wet_checks.py
can walk the finished model from a fixture to the outlet and from the meter to the tap without knowing anything of this file.

Zones: under the ground floors pipes lie in fill, in the zones told to the structural engineer (requests/wet.md). Nothing lies in a room
in sight. Levels are metres above the street; x from the left neighbour, y from the street.
"""

import heapq
import itertools
import math

import numpy as np
import plan as P
import solids
from shapely.geometry import Point, Polygon, box
from shapely.prepared import prep

GUTTERS, STORM, WASTE, COLD, HOT, STREAM, POOL = (
    "20 Gutters",
    "21 Storm water",
    "22 Waste water",
    "23 Cold water",
    "24 Hot water",
    "25 Stream and pond",
    "26 Swimming pool",
)
MATERIALS = {
    "Gutter steel": (92, 96, 100, 1),  # matte, in the colour of the roof
    "Pipe storm": (128, 130, 128, 1),
    "Pipe waste": (150, 120, 96, 1),
    "Pipe vent": (120, 100, 88, 1),
    "Pipe cold": (70, 130, 180, 1),
    "Pipe hot": (176, 84, 60, 1),
    "Pipe rain water": (140, 100, 160, 1),
    "Pipe pond": (60, 110, 130, 1),
    "Pipe air": (190, 190, 180, 1),
    "Pipe pool": (80, 160, 170, 1),
    "Concrete pit": (140, 138, 130, 1),
    "Grate": (70, 70, 72, 1),
    "Brass": (158, 128, 80, 1),
    "Cabinet": (232, 230, 224, 1),
    "Pump": (58, 62, 66, 1),
    "Stone channel": (128, 122, 110, 1),
}

# system: (material, layer). The first word of a name says the system
SYSTEMS = {
    "SW": ("Pipe storm", STORM),
    "DP": ("Gutter steel", GUTTERS),
    "WS": ("Pipe waste", WASTE),
    "RM": ("Pipe waste", WASTE),  # pumped waste
    "VT": ("Pipe vent", WASTE),
    "C": ("Pipe cold", COLD),
    "RW": ("Pipe rain water", COLD),
    "H": ("Pipe hot", HOT),
    "HR": ("Pipe hot", HOT),
    "ST": ("Pipe pond", STREAM),
    "AIR": ("Pipe air", STREAM),
    "PL": ("Pipe pool", POOL),
}
# outside diameter as sold
OD = dict(
    dp=0.100, storm=0.160, storm_small=0.110, main=0.110, wc=0.110, shower=0.065, basin=0.050, vent=0.043, rising=0.063,
    meter=0.040, branch=0.032, home=0.020, basin_run=0.016, flow=0.025, ret=0.020,
    pond=0.110, jet=0.063, air=0.020, pool=0.063, pool_suction=0.075,
)  # fmt: skip

_count = {}
TAP_LINES = {}
MACHINES = []  # (lo, hi) of every body into which a pipe leads: the pipe ends at its skin, it is not drawn through it
INTO = ("Drum filter", "Biofilter", "Pump of the pond", "Pump of the stream", "Lamp against algae", "Air pump", "Heat pump for hot water, front",
        "Heat pump for hot water, back", "Toilet ")  # fmt: skip


def bodies():
    MACHINES.clear()
    for p in solids.parts:
        n = p["name"]
        if n.startswith(INTO) and not n.endswith(", base"):
            lo, hi = extent(p)
            MACHINES.append((lo + 0.003, hi - 0.003))


def clipped(pts):
    """The same way, ending at the skin of a body in which it began or ended"""
    inside = lambda q: any(np.all(q > lo) and np.all(q < hi) for lo, hi in MACHINES)
    pts = list(pts)
    for _ in range(2):
        while len(pts) > 1 and inside(pts[0]) and inside(pts[1]):
            pts.pop(0)
        if len(pts) > 1 and inside(pts[0]):
            a, b = pts[0], pts[1]
            for _ in range(20):
                m = (a + b) / 2
                a, b = (m, b) if inside(m) else (a, m)
            pts[0] = b
        pts.reverse()
    return pts


BOXES = []  # (name, x0, x1, y0, y1, z0, z1): what wet has placed, for its own lookups
GROUND_AT = None  # the ground as built, set by build()


# ---------- reading what is there
def extent(p):
    a = np.array(p["outline"], float)
    a = np.vstack([a, a + np.array(p["vec"], float)])
    return a.min(0), a.max(0)


def find(*starts):
    return [p for p in solids.parts if p["name"].startswith(starts)]


def span(name):
    ps = [p for p in solids.parts if p["name"] == name or p["name"].startswith(name + " ")]
    if not ps:
        raise SystemExit(f"wet.py: no solid named '{name}'. A fixture or machine was renamed; change the list in wet.py.")
    lo = np.min([extent(p)[0] for p in ps], axis=0)
    hi = np.max([extent(p)[1] for p in ps], axis=0)
    return lo, hi


def centre(name):
    lo, hi = span(name)
    return (lo + hi) / 2


def surfaces(tags):
    out = []
    for p in solids.parts:
        if p["tag"] not in tags:
            continue
        o = np.array(p["outline"], float)
        v = np.array(p["vec"], float)
        if abs(v[2]) < 1e-6 or math.hypot(v[0], v[1]) > 1e-6:
            continue  # only plates and boxes that stand upright
        a = np.c_[o[:, :2], np.ones(len(o))]
        k = np.linalg.lstsq(a, o[:, 2] + max(0, v[2]), rcond=None)[0]
        poly = Polygon(o[:, :2], [np.array(h)[:, :2] for h in p["holes"]])
        out.append((poly.buffer(0.001), poly.bounds, k, p["name"]))
    return out


class Ground:
    """The top of the floor or the ground at a place, as built"""

    def __init__(self):
        skip = ("Stair to", "Way across", "Bridge", "Stone in the court", "Seat", "Bird", "Step", "Kerb", "Low wall", "Floor of the upper", "Floor of the balc")
        self.all = [s for s in surfaces(("01 Ground", "02 Floors")) if not s[3].startswith(skip)]

    def __call__(self, x, y, open_air=False):
        """open_air: what lies on the land, also below a balcony"""
        pt = Point(x, y)
        hits = [
            float(k[0] * x + k[1] * y + k[2])
            for poly, (x0, y0, x1, y1), k, name in self.all
            if x0 - 0.01 <= x <= x1 + 0.01 and y0 - 0.01 <= y <= y1 + 0.01 and poly.intersects(pt) and not (open_air and "balcony" in name)
        ]
        if hits:
            return max(hits)
        return P.land(y)


# ---------- drawing
def ring(a, b, r, n=8):
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, (0, 0, 1.0))
    if np.linalg.norm(u) < 1e-6:
        u = np.array((1.0, 0, 0))
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    return [tuple(a + r * (u * math.cos(2 * math.pi * (k + 0.5) / n) + v * math.sin(2 * math.pi * (k + 0.5) / n))) for k in range(n)]


def beside(sys, pts, od):
    """A drain or a vent goes past a beam, not down through it: above the beam it steps aside, in the slab or in the cupboard, and runs
    on beside it. One that ended on a line below the beam comes back to it there. A thin supply pipe may pass upright, between the bars"""
    r = od / 2
    if sys not in ("DP", "SW", "WS", "VT"):
        return pts
    beams = [extent(p) for p in solids.parts if p["name"].startswith(("Ground beam", "Bond beam", "Footing beam"))]

    solid = beams + [extent(p) for p in solids.parts if p["name"].startswith(("Lintel", "Concrete pile", "Short pile"))]

    def hit(x, y, z0, z1, m, among):
        return [(lo, hi) for lo, hi in among if lo[0] - m < x < hi[0] + m and lo[1] - m < y < hi[1] + m and lo[2] - 0.01 < z1 and hi[2] + 0.01 > z0]

    out = list(pts)
    k = 0
    while k < len(out) - 1:
        a, b = out[k], out[k + 1]
        if math.dist(a[:2], b[:2]) > 0.02 or abs(a[2] - b[2]) < 0.05:
            k += 1
            continue
        top, low = (a, b) if a[2] > b[2] else (b, a)
        x, y = float(top[0]), float(top[1])
        found = hit(x, y, float(low[2]), float(top[2]), r + 0.004, beams)
        if not found:
            k += 1
            continue
        aside = [
            sorted({c, *(t for lo, hi in beams for t in (float(lo[i]) - r - 0.016, float(hi[i]) + r + 0.016) if abs(t - c) < 0.6)})
            for i, c in enumerate((x, y))
        ]
        ways = [(math.dist((x, y), (qx, qy)), qx, qy) for qx in aside[0] for qy in aside[1] if not hit(qx, qy, float(low[2]), float(top[2]), r + 0.008, solid)]
        if not ways:
            k += 1
            continue
        _, nx, ny = min(ways)
        over = max(float(hi[2]) for lo, hi in found) + r + 0.006
        zj = min(float(top[2]), over)
        new_low = np.array((nx, ny, low[2]))
        if a[2] > b[2] and k + 2 < len(out) and out[k + 2][2] < low[2]:
            new_low[2] = max(low[2], min(zj - 0.02, out[k + 2][2] + math.dist((nx, ny), out[k + 2][:2]) / 55))
        chain = [top, np.array((x, y, zj)), np.array((nx, ny, zj - 0.012)), new_low]
        if a[2] > b[2]:
            back = low[2] - max(0.012, math.dist((x, y), (nx, ny)) / 50)
            piece = chain + ([np.array((x, y, back))] if k + 1 == len(out) - 1 else [])
        else:
            piece = ([np.array((x, y, low[2] - 0.012))] if k == 0 else []) + chain[::-1]
        piece = [p for i, p in enumerate(piece) if i == 0 or np.linalg.norm(p - piece[i - 1]) > 0.012]
        out[k : k + 2] = piece
        k += len(piece) - 1
    return out


def run(sys, name, pts, od):
    """A pipe along these points"""
    mat, tag = SYSTEMS[sys]
    if isinstance(od, str):
        od = OD[od]

    def apart(line):
        out = [np.array(line[0], float)]
        for p in line[1:]:
            if np.linalg.norm(np.array(p) - out[-1]) > 0.012:
                out.append(np.array(p, float))
        return out

    clean = clipped(apart(beside(sys, apart(pts), od)))
    for a, b in zip(clean, clean[1:]):
        n = _count[sys, name] = _count.get((sys, name), 0) + 1
        solids.prism("Home", f"{sys} {name}.{n}", tag, mat, ring(a, b, od / 2), tuple(float(c) for c in b - a))


def bx(name, tag, mat, x0, x1, y0, y1, z0, z1):
    BOXES.append((name, x0, x1, y0, y1, z0, z1))
    solids.box("Home", name, tag, mat, x0, x1, y0, y1, z0, z1)


def at(name, tag, mat, x, y, z, w=0.08, d=0.08, h=0.08):
    """A fitting with its middle at this point"""
    bx(name, tag, mat, x - w / 2, x + w / 2, y - d / 2, y + d / 2, z - h / 2, z + h / 2)


def paved(x, y):
    """Whether one walks on paving here, and not on soil"""
    hits = [s for s in GROUND_AT.all if s[1][0] <= x <= s[1][2] and s[1][1] <= y <= s[1][3] and s[0].intersects(Point(x, y))]
    top = max(hits, key=lambda s: s[2][0] * x + s[2][1] * y + s[2][2], default=None)
    return bool(top) and not top[3].startswith(("Court", "Front garden", "Bed", "Bank", "Lawn"))


def cover(name, tag, x0, x1, y0, y1, thick=0.03):
    """A grate or cover that lies flush: its top is the paving or the soil at its four corners, however that slopes"""
    mat = "Grate"
    if paved((x0 + x1) / 2, (y0 + y1) / 2):  # the paving lies in it, and only a joint of 8 mm shows; through that joint the water goes in
        mat, x0, x1, y0, y1 = "Paving", x0 + 0.008, x1 - 0.008, y0 + 0.008, y1 - 0.008
    top = [(x, y, GROUND_AT(x, y) - thick) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    solids.prism("Home", name, tag, mat, top, (0.0, 0.0, thick))


def pit(name, x, y, rim, invert, side=0.40, tag=STORM, through=None):
    """A pit: four walls, a floor and a grate that one lifts. through = (x, z, r): a line along y runs in at one wall and out at the other"""
    a, t = side / 2, 0.05
    floor = invert - 0.12
    bx(f"{name}, floor", tag, "Concrete pit", x - a, x + a, y - a, y + a, floor - t, floor)
    for k, (x0, x1, y0, y1) in enumerate(
        (
            (x - a, x - a + t, y - a, y + a),
            (x + a - t, x + a, y - a, y + a),
            (x - a + t, x + a - t, y - a, y - a + t),
            (x - a + t, x + a - t, y + a - t, y + a),
        ),
        1,
    ):
        head = min(GROUND_AT(x + i * a, y + j * a) for i in (-1, 1) for j in (-1, 1)) - 0.03
        if through and k > 2:  # the wall has its opening for the line
            px, pz, r = through[0], through[1], through[2] + 0.002
            square = lambda x0_, x1_, z0_, z1_: [(px_, y0, pz_) for px_, pz_ in ((x0_, z0_), (x1_, z0_), (x1_, z1_), (x0_, z1_))]
            hole = square(px - r, px + r, pz - r, pz + r)
            solids.prism("Home", f"{name}, wall {k}", tag, "Concrete pit", square(x0, x1, floor, head), (0.0, y1 - y0, 0.0), [hole])
        else:
            bx(f"{name}, wall {k}", tag, "Concrete pit", x0, x1, y0, y1, floor, head)
    cover(f"{name}, grate", tag, x - a, x + a, y - a, y + a)


def along(line, t, axis):
    """The height of a line of pipe (points x, y, invert) where its axis is t"""
    pts = sorted(line, key=lambda p: p[axis])
    return float(np.interp(t, [p[axis] for p in pts], [p[2] for p in pts]))


# ====================================================================== rain
EAVE_OF = dict(
    front=P.EAVES[P.A],
    suites=P.EAVES[P.M],
    grandparents=P.EAVES[P.M],
    second_kitchen=P.EAVES[P.D],
    parents=P.EAVES[P.D],
    water=P.EAVES[P.D],
    upper=P.EAVES[P.U],
)
GUT_W, GUT_D, GUT_T, GUT_FALL = 0.150, 0.110, 0.003, 1 / 500
RAIN = 340.0  # mm/h, five minutes, about 1 in 100 years at Cairns. ASSUMED; to be read from the Bureau of Meteorology for the place


def eaves():
    """The edges of the roofs that lie level at their lowest: (roof, a, b, outward, z)"""
    out = []
    for p in solids.parts:
        if p["tag"] != "06 Roof" or not p["name"].startswith(("Roof ", "Porch roof")):
            continue
        o = np.array(p["outline"], float)
        roof = p["name"].split()[1].strip(",")
        if p["name"].startswith("Porch"):
            e = float(o[:, 2].min())
        elif roof in P.TIMBER_TO:  # its sheet ends short of the plane's eave: the lowest of the sheet itself is its edge
            e = float(o[:, 2].min())
        elif roof in EAVE_OF:
            e = EAVE_OF[roof]  # the plane of the roof; the sheet lies a batten above it
            if 0 <= float(o[:, 2].min()) - e < 0.08:
                e = float(o[:, 2].min())

        else:
            continue  # the small roof over the gate drips onto the path, two metres from any wall
        poly = Polygon(o[:, :2])
        for a, b in zip(o, np.roll(o, -1, axis=0)):
            d = b[:2] - a[:2]
            L = float(np.linalg.norm(d))
            if L < 0.12 or abs(a[2] - e) > 0.012 or abs(b[2] - e) > 0.012:
                continue
            n = np.array((d[1], -d[0])) / L
            if poly.contains(Point(*((a[:2] + b[:2]) / 2 + 0.03 * n))):
                n = -n
            out.append((roof, a[:2], b[:2], n, e))
    return out


def grid(a, b, step, least=2):
    """Places from a to b, a step or a little more apart. The steps are counted after rounding: the last digit of a length, which another
    processor may end differently, must not add one or take one away"""
    return np.linspace(a, b, max(least, int(round(float(b - a) / step, 6)) + 1))


def to_mm(v):
    """Rounded twice, so that a value halfway between two millimetres goes the same way on every computer"""
    return round(round(float(v), 9), 3)


def gutter(a, b, n, za, zb, name):
    """A gutter of folded steel, 150 wide and 110 deep, hung outside the edge of the roof. za, zb: the height of its lip at both ends"""
    n3 = np.array((n[0], n[1], 0.0))
    u = lambda o, z: tuple(np.array((a[0], a[1], za)) + n3 * o + np.array((0, 0, z)))
    w, d, t = GUT_W, GUT_D, GUT_T
    section = [u(0, 0), u(0, -d), u(w, -d), u(w, -0.012), u(w - t, -0.012), u(w - t, -d + t), u(t, -d + t), u(t, 0)]
    solids.prism("Home", name, GUTTERS, "Gutter steel", section, (float(b[0] - a[0]), float(b[1] - a[1]), float(zb - za)))


def stop_ends():
    """A gutter is open only where the next one goes on or takes its water. At every other end a plate closes it, or the water runs out there"""
    all_ = []
    for p in solids.parts:
        if p["tag"] == GUTTERS and p["name"].startswith("Gutter "):
            o, v = np.array(p["outline"], float), np.array(p["vec"], float)
            all_.append((p["name"], o, v, Polygon([o[1][:2], o[2][:2], (o[2] + v)[:2], (o[1] + v)[:2]])))
    for name, o, v, _ in all_:
        for k, (at_, along) in enumerate(((o, v), (o + v, -v)), 1):  # its section at this end, and the way into the gutter from here
            d = along / np.linalg.norm(along)
            beyond = Point(*((at_[1] + at_[2]) / 2 - 0.008 * d)[:2])  # the joints of the gutters are a few millimetres wide
            if any(q.contains(beyond) and abs(float(o2[1][2] - at_[1][2])) < 0.06 for other, o2, _, q in all_ if other != name):
                continue
            plate = [tuple(float(c) for c in q) for q in (at_[5], at_[6], at_[6] + (0, 0, GUT_D - GUT_T - 0.012), at_[4])]
            name_ = f"Stop end of {name[0].lower() + name[1:]}, {k}"
            solids.prism("Home", name_, GUTTERS, "Gutter steel", plate, tuple(float(c) for c in d * GUT_T))


# downpipes: name, roof, the eave it hangs from (a place near its outlet), where it comes down (x, y)
DOWNPIPES = [
    # name, roof, outlet on the eave line, foot
    ("D01", "front", (1.52, 8.70), (1.835, 8.70)),
    ("D24", "front", (1.52, 12.30), (1.835, 12.30)),  # on the wall beside the shutters, not before one
    ("D25", "front", (16.95, 14.00), (16.43, 14.00)),
    ("D26", "second_kitchen", (P.STAIR_EAVE, 28.00), (6.74, 28.00)),
    ("D02", "front", (16.95, 8.60), (16.43, 8.60)),
    ("D03", "porch", (1.875, 6.00), (1.875, 6.25)),
    ("D04", "porch", (12.705, 6.00), (12.705, 6.25)),
    ("D05", "front", (6.50, 15.80), (6.25, 14.795)),  # against the court wall, boxed; north of it, so no lower roof is pierced
    ("D06", "front", (10.95, 15.80), (10.82, 14.795)),
    ("D07", "grandparents", (16.95, 17.00), (16.43, 17.00)),
    ("D08", "grandparents", (16.95, 25.00), (16.43, 25.00)),
    ("D09", "grandparents", (16.95, 28.50), (16.43, 28.50)),
    ("D10", "grandparents", (10.35, 22.10), (10.785, 22.10)),
    ("D11", "grandparents", (10.35, 28.35), (10.785, 28.35)),
    ("D12", "suites", (1.52, 18.55), (1.835, 18.55)),
    ("D13", "suites", (1.52, 26.30), (1.835, 26.30)),
    ("D14", "suites", (P.STAIR_EAVE, 24.22), (6.74, 24.55)),  # on the pier between the two doors: nothing before an opening half
    ("D15", "suites", (P.STAIR_EAVE, 26.00), (6.74, 26.00)),
    ("D16", "parents", (1.52, 35.20), (1.835, 35.20)),
    ("D17", "parents", (1.52, 39.15), (1.835, 39.15)),
    ("D18", "water", (16.95, 30.30), (16.43, 30.30)),
    ("D19", "water", (16.95, 36.40), (16.43, 36.40)),
    ("D21", "upper", (11.62, 39.45), (10.85, 39.46)),
    ("D22", "upper", (5.95, 39.45), (6.72, 39.46)),
]


def set_back(roof, a, b, n):
    """The eaves beside the stair end short, so that the gutter stays clear of the frame of the stair roof: it hangs on the board before the
    rafters, and the sheet reaches into it. How far it stands back from the edge of the sheet"""
    if not (roof in P.TIMBER_TO and abs(a[0] - P.STAIR_EAVE) < 0.02 and abs(b[0] - P.STAIR_EAVE) < 0.02):
        return 0.0
    return round(P.STAIR_EAVE - P.TIMBER_TO[roof], 3)


def small_roofs(feet):
    """The glass roof over the way across and the roof of the stair: each a gutter at its low edge and a downpipe at one end"""
    for name, starts, dz, n in (("D27", "Glass roof over the way across", -0.01, (0.0, 1.0)), ("D28", "Roof over the stair", -0.01, (0.0, -1.0))):
        o = next(np.array(p["outline"], float) for p in solids.parts if p["name"].startswith(starts))
        low_ = float(o[:, 2].min())
        edge = sorted((q for q in o if q[2] < low_ + 0.012), key=lambda q: q[0])
        a, b = np.array(edge[0][:2]), np.array(edge[-1][:2])
        gutter(a, b, n, low_ + dz, low_ + dz - 0.006, f"Gutter of {starts[0].lower() + starts[1:]}")
        for j, x_ in enumerate(np.linspace(a[0] + 0.05, b[0] - 0.05, len(grid(a[0], b[0], 1.0, 1)) + 1), 1):
            at(
                f"Bracket of the gutter of {starts[0].lower() + starts[1:]}, {j}",
                GUTTERS,
                "Grate",
                float(x_),
                float(a[1] + n[1] * 0.015),  # clear of the lining under the roof of the stair
                low_ + dz / 2 - 0.004,
                0.028,
                0.028,
                -dz + 0.016,
            )
        x, y = float(a[0] + 0.07), float(a[1] + n[1] * GUT_W / 2)
        top = low_ + dz - GUT_D
        at(f"Outlet of a small roof, leaf guard {name}", GUTTERS, "Brass", x, y, top + 0.015, 0.11, 0.11, 0.03)
        feet[name] = (x, y, x, y, top + 0.004, top - 0.05, top - 0.10)


def in_the_eaves():
    """What a gutter can run into, collected once: the boxes of walls and closure boards, and each sheet of a roof with its roof, its outline
    and its plane. A gutter asks every few centimetres, and the whole model is too large to be searched each time"""
    walls = np.array([extent(p) for p in solids.parts if p["name"].startswith(("Wall ", "Boards up to"))])
    sheets = []
    for q in solids.parts:
        if q["tag"] != "06 Roof" or not q["name"].startswith("Roof "):
            continue
        o = np.array(q["outline"], float)
        poly = Polygon(o[:, :2]).buffer(0.02)
        k = np.linalg.lstsq(np.c_[o[:, :2], np.ones(len(o))], o[:, 2], rcond=None)[0]
        sheets.append((q["name"].split()[1].strip(","), poly.bounds, prep(poly), k))
    return walls, sheets


def lower_roof(sheets, pt, own, z):
    """Whether the sheet of another roof lies at this place about as high as z"""
    for roof, (x0, y0, x1, y1), poly, k in sheets:
        if roof == own or not (x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1):
            continue
        if z - 0.12 < float(k @ (pt[0], pt[1], 1)) + 0.07 < z + 0.20 and poly.contains(Point(*pt)):
            return True
    return False


def taken(eaves_, at_, n, roof, z):
    """Whether the room of a gutter at this place of an eave holds another roof or a wall: n points out from the eave, z is its lip"""
    walls, sheets = eaves_
    lo_, hi_ = np.minimum(at_, at_ + n * GUT_W) - 0.004, np.maximum(at_, at_ + n * GUT_W) + 0.004  # the width of the gutter here
    lo, hi = walls[:, 0], walls[:, 1]
    if np.any(np.all(lo[:, :2] < hi_, 1) & np.all(hi[:, :2] > lo_, 1) & (lo[:, 2] < z - 0.02) & (hi[:, 2] > z - GUT_D)):
        return True
    return any(lower_roof(sheets, at_ + n * out_, roof, z) for out_ in (0.01, GUT_W / 2, GUT_W - 0.01))


def along_the_eaves(es, eaves_, outlets):
    """How the eaves run into each other. Returns for each eave: where its gutter may start and end (s0, s1),
    and the way along the gutters from each of its two ends to the nearest outlet. Two eaves join where their ends meet at one height"""
    sheets = eaves_[1]
    runs = []
    for roof, a, b, n, e in es:
        L = float(np.linalg.norm(b - a))
        d = (b - a) / L
        back = set_back(roof, a, b, n)

        def is_free(m, a=a, d=d, n=n, back=back, roof=roof, e=e):
            return not taken(eaves_, a + d * m - n * back, n, roof, e - 0.015)  # about the height of the lip

        free = [float(m) for m in grid(0, L, 0.02) if is_free(float(m))]
        s0, s1 = (free[0], free[-1]) if free else (L, 0.0)
        for m0, m1 in ((0.0, s0), (s1, L)):  # the pieces at an end where no gutter has room
            if m1 - m0 > 0.05:
                pts = [a + d * m - n * back for m in grid(m0, m1, 0.02)]
                if not any(lower_roof(sheets, p + n * o, roof, e + 0.005) for p in pts for o in (0.01, GUT_W / 2, GUT_W - 0.01)):
                    raise SystemExit(
                        f"wet.py: along {m1 - m0:.2f} m of the eave of roof {roof} near x {pts[0][0]:.2f} y {pts[0][1]:.2f} a wall leaves no room for a gutter,"
                        " and no roof takes the water. Move the wall or the eave, or lead the rain past it with a saddle (plan.SADDLES)."
                    )
        runs.append(dict(roof=roof, a=a, b=b, n=n, e=e, eg=e, L=L, d=d, back=back, s0=s0, s1=s1, ext=[0.0, 0.0], free=is_free))
    joined = {(i, k): [] for i in range(len(runs)) for k in (0, 1)}
    ends = lambda r: ((r["a"], r["s0"] < 0.05), (r["b"], r["s1"] > r["L"] - 0.05))
    for i, j in itertools.permutations(range(len(runs)), 2):
        r, q = runs[i], runs[j]
        # two sides of one roof round a corner, one a little higher than the other: the gutter of the higher one hangs as low as the other,
        # runs past the corner and takes its water
        if r["roof"] != q["roof"] or abs(r["n"][0]) < 0.5 or abs(q["n"][0]) > 0.5 or not 0.002 < r["e"] - q["e"] < 0.08:
            continue
        for (k, p), (h, p2) in itertools.product(enumerate((r["a"], r["b"])), enumerate((q["a"], q["b"]))):
            away = -r["d"] if k == 0 else r["d"]
            if np.linalg.norm(p - p2) <= 0.15 and np.dot(p2 - p, away) > 0:
                r["eg"] = q["e"]
                r["ext"][k] = to_mm(np.dot(p2 - p, away) + GUT_W)
                q["ext"][h] = -r["back"]  # it ends against the side of that gutter
                joined[i, k].append(((j, h), 0.0))
                joined[j, h].append(((i, k), 0.0))
    for i, r in enumerate(runs):
        joined[i, 0].append(((i, 1), r["L"]))
        joined[i, 1].append(((i, 0), r["L"]))
        for k, (p, whole) in enumerate(ends(r)):
            away = -r["d"] if k == 0 else r["d"]  # the way the eave would run on beyond this end
            for j, q in enumerate(runs):
                if i == j or abs(q["eg"] - r["eg"]) > 0.002:
                    continue
                for h, (p2, whole2) in enumerate(ends(q)):
                    if np.linalg.norm(p - p2) > 0.02:
                        continue
                    if whole and whole2:
                        joined[i, k].append(((j, h), 0.0))
                    into = q["d"] if h == 0 else -q["d"]
                    if np.dot(into, r["n"]) < -0.9 and abs(r["n"][0]) > 0.5:  # an outer corner: the gutter along y covers it
                        m = 0.0
                        for step in np.arange(0.002, GUT_W + 0.001, 0.002):
                            if not r["free"](float((r["L"] if k else 0.0) + (step if k else -step))):
                                break
                            m = float(step)
                        r["ext"][k] = max(r["ext"][k], m if np.dot(away, q["n"]) > 0.9 else 0.0)
    for roof, xa, _, gap in P.SADDLES:  # the gutter round the corner takes the water of the whole saddle, up to the wall
        for r in runs:
            for k, (p, whole) in enumerate(ends(r)):
                if r["roof"] == roof and abs(r["n"][0]) > 0.5 and whole and abs(p[0] - xa) < 0.02 and p[1] > min(r["a"][1], r["b"][1]) + 0.01:
                    r["ext"][k] = max(r["ext"][k], to_mm(gap - 0.004))
    dist, heap = {}, []
    for i, s, name, foot in outlets:
        for k, d_ in ((0, s), (1, runs[i]["L"] - s)):
            heap.append((max(0.0, d_), (i, k)))
    heapq.heapify(heap)
    while heap:
        d_, u = heapq.heappop(heap)
        if u in dist:
            continue
        dist[u] = d_
        for v, w in joined[u]:
            if v not in dist:
                heapq.heappush(heap, (d_ + w, v))
    for i, r in enumerate(runs):
        r["way"] = (dist.get((i, 0), 1e3), dist.get((i, 1), 1e3))
    return runs


def rain_above(g):
    """Gutters on every eave and the downpipes. Returns the foot of each downpipe: name -> (x, y)"""
    es, eaves_ = eaves(), in_the_eaves()
    outlets = []  # (eave index, distance along, name)
    for name, roof, out, foot in DOWNPIPES:
        best = None
        for i, (r, a, b, n, e) in enumerate(es):
            if not (r == roof or (roof == "porch" and r == "roof")):
                continue
            d = b - a
            L = np.linalg.norm(d)
            t = float(np.clip(np.dot(np.array(out) - a, d) / L**2, 0, 1))
            dist = float(np.linalg.norm(a + d * t - np.array(out)))
            if best is None or dist < best[0]:
                best = (dist, i, t * L)
        if best is None or best[0] > 0.5:
            raise SystemExit(f"wet.py: downpipe {name} finds no eave of roof {roof} at {out}. The roof moved; set the outlet again.")
        outlets.append((best[1], best[2], name, foot))
    feet = {}
    for i, r in enumerate(along_the_eaves(es, eaves_, outlets), 1):
        roof, a, b, n, e, L, d, back = (r[k] for k in ("roof", "a", "b", "n", "e", "L", "d", "back"))
        here = sorted((s, name, foot) for j, s, name, foot in outlets if j == i - 1)

        def way(s):  # along the gutters to the nearest outlet
            return min([abs(s - q) for q, *_ in here] + [r["way"][0] + s, r["way"][1] + L - s])

        lip = lambda s: r["eg"] + 0.005 - GUT_FALL * max(0.0, 12.0 - way(s))  # it falls all the way to that outlet
        # a piece ends at each outlet and at each highest point between two ways down
        m_ = grid(0, L, 0.01, 3)
        high = [float(m) for p, m, q in zip(m_, m_[1:], m_[2:]) if way(m) > way(p) + 1e-9 and way(m) >= way(q) - 1e-9]
        marks = sorted(set(to_mm(m) for m in [0.0, L, *high, *[s for s, *_ in here if s < L]]))
        on = [any(np.linalg.norm(p - q) < 0.02 for j, o in enumerate(es, 1) if j != i for q in o[1:3]) for p in (a, b)]  # a gutter runs on
        for k, (s0, s1) in enumerate(zip(marks, marks[1:]), 1):
            is_free = lambda m: not taken(eaves_, a + d * m - n * back, n, roof, lip(m))
            free = [float(m) for m in grid(s0, s1, 0.02) if is_free(float(m))]
            if not free:
                continue
            for end, step, stop in ((0, -0.001, s0), (-1, 0.001, s1)):  # up to what stands there, to the millimetre
                m = to_mm(free[end])
                while abs(m - stop) > 0.0015 and abs(m - free[end]) < 0.03 and is_free(m + 1.5 * step):  # asked between two millimetres
                    m = to_mm(m + step)
                free[end] = m if abs(m - free[end]) > 0.0015 else free[end]
            # it stops short of the roof or the wall that runs into its eave; a few centimetres where the next gutter goes on are no such thing
            s0 = s0 if s0 < 0.02 and on[0] and free[0] < 0.05 else free[0]
            s1 = s1 if s1 > L - 0.02 and on[1] and free[-1] > L - 0.05 else free[-1]
            if s1 - s0 < 0.02:
                continue
            m0 = s0 - (r["ext"][0] if s0 < 0.02 else 0.0)
            m1 = s1 + (r["ext"][1] if s1 > L - 0.02 else 0.0)
            gutter(a + d * m0 - n * back, a + d * m1 - n * back, n, lip(m0), lip(m1), f"Gutter {i}.{k}")
            # it hangs: a bracket each metre from the edge of the sheet, and the fall is taken up in the brackets
            for j, m in enumerate(np.linspace(s0 + 0.04, s1 - 0.04, len(grid(s0, s1, 1.0))), 1):
                c, z = a + d * m - n * back + n * 0.014, lip(float(m))  # against the edge of the sheet, or the board behind the gutter, not in it
                if lower_roof(eaves_[1], c + n * 0.008, roof, z):  # it passes close over a lower roof: the gutter spans to the next bracket
                    continue
                at(f"Bracket of gutter {i}.{k}, {j}", GUTTERS, "Grate", float(c[0]), float(c[1]), (z - 0.012 + e + 0.004) / 2, 0.028, 0.028, e - z + 0.016)

        for s, name, foot in here:
            p = a + d * s + n * (GUT_W / 2 - back)
            top = lip(s) - GUT_D + 0.004
            at(f"Outlet of gutter, leaf guard {name}", GUTTERS, "Brass", *p, top + 0.015, 0.11, 0.11, 0.03)
            drop = (
                min(top - 0.07, EAVE_OF[roof] - 0.29) if roof in EAVE_OF else top - 0.07
            )  # the neck turns back under the lining, which lies 0.2 under the plane

            fx, fy = foot
            reach = math.hypot(p[0] - fx, p[1] - fy)
            elbow = drop - (0.02 if name in ("D05", "D06") else max(0.10, 0.35 * reach))
            feet[name] = (fx, fy, p[0], p[1], top, drop, elbow)
    small_roofs(feet)
    stop_ends()
    return feet, es


def boxed(name, pts, half):
    """A box of hoop pine around a pipe on a facade: seen is a post, not a pipe. Its pieces end at each other in a mitre. The whole way
    of such a pipe lies in one upright plane, so each piece is its side view, drawn through the width of the box"""
    pts = [np.array(q, float) for q in pts]
    far = max(pts, key=lambda q: math.dist(q[:2], pts[-1][:2]))
    h = far[:2] - pts[-1][:2]
    h = h / np.linalg.norm(h) if np.linalg.norm(h) > 1e-6 else np.array((1.0, 0.0))
    n = np.array((-h[1], h[0], 0.0))
    across = []  # of each piece, in the plane: the way square to it
    for a, b in zip(pts, pts[1:]):
        d = (b - a) / np.linalg.norm(b - a)
        across.append(np.cross(n, d))
    cut = [across[0], *[(p + q) / (1.0 + float(p @ q)) for p, q in zip(across, across[1:])], across[-1]]
    for k, (a, b) in enumerate(zip(pts, pts[1:]), 1):
        side = [a + cut[k - 1] * half, b + cut[k] * half, b - cut[k] * half, a - cut[k - 1] * half]
        if k == 1:  # the head of a box ends under the soffit that it meets, never in it
            foot = max(side[1][2], side[2][2]) + 0.01  # what lies lower is not over this head
            under = lining_under(*[q[:2] + w * n[:2] * half for q in (side[0], side[3]) for w in (-1, 1)], above=foot)
            for i in (0, 3):
                if under < side[i][2]:
                    side[i] = np.array((*side[i][:2], under - 0.012))  # the soffit slopes across the box
        square = [tuple(float(c) for c in q - n * half) for q in side]
        solids.prism("Home", f"Box of hoop pine around downpipe {name}, {k}", GUTTERS, "Timber", square, tuple(float(c) for c in n * 2 * half))


def down(feet, name, z_foot, then=()):
    """The downpipe itself, from the gutter to its foot and on to where it ends: then = further points"""
    fx, fy, px, py, top, drop, elbow = feet[name]
    over = {"D05": (6.50, 14.795), "D06": (10.93, 14.795)}.get(name)  # first straight over the court wall, then along it
    neck = [(px, py, top), (px, py, drop), *([(*over, elbow + 0.005)] if over else [])]
    run("DP", name, [*neck, (fx, fy, elbow), (fx, fy, z_foot)], "dp")
    for z in np.arange(elbow - 0.3, z_foot + 0.3, -1.2):
        if z < GROUND_AT(fx, fy, open_air=True) + 0.15:  # below the paving the pipe needs no clip
            continue
        at(f"Clip of downpipe {name} {z:.1f}", GUTTERS, "Grate", fx, fy, float(z), 0.115, 0.115, 0.025)
    if then:
        run("SW", f"from {name}", [(fx, fy, z_foot), *then], "storm_small")
    seen_from_rooms = ("D05", "D06", "D14", "D15", "D17")  # through their glass: one sees a timber post, not a pipe
    if name in ("D03", "D04", "D21", "D22", "D27", "D28", *seen_from_rooms):
        boxed(
            name,
            [*([neck[2]] if over else [(neck[-2][0], py, neck[-2][2] - 0.004), neck[-1]]), (fx, fy, elbow), (fx, fy, max(z_foot, GROUND_AT(fx, fy)))],
            0.07 if name == "D22" else 0.058,
        )


def channel(name, x0, x1, y0, y1, top, to_z):
    """A slot drain with a grate, set into the paving"""
    bx(f"Channel drain {name}, body", STORM, "Concrete pit", x0, x1, y0, y1, top - 0.10, top - 0.022)
    i, j = (0.008, 0.0) if x1 - x0 < y1 - y0 else (0.0, 0.008)  # a slot at each side of a strip of paving: no grey plate
    bx(f"Channel drain {name}, grate", STORM, "Paving", x0 + i, x1 - i, y0 + j, y1 - j, top - 0.022, top - 0.002)


def storm(g):
    feet, es = rain_above(g)
    # ---- the front collector: clean roof water into the tank, all by gravity
    ff = (7.35, 3.30)
    main = [(1.835, 5.60, -0.52), (7.35, 5.60, -0.66), (ff[0], ff[1], -0.70)]
    run("SW", "front collector", main, "storm")
    zc = lambda x: along(main[:2], x, 0)
    down(feet, "D01", -0.48, [(1.835, 5.60, -0.52)])
    down(feet, "D03", 0.08, [(1.78, 6.25, 0.06), (1.78, 6.25, -0.46), (1.78, 5.60, zc(1.78))])
    east = [(12.58, 5.60, -0.52), (7.35, 5.60, -0.66)]
    run("SW", "front collector east", east, "storm")
    down(feet, "D04", 0.08, [(12.80, 6.25, 0.06), (12.80, 6.25, -0.46), (12.80, 5.85, -0.49), (12.58, 5.60, -0.52)])
    down(feet, "D02", -0.42, [(15.95, 8.80, -0.44), (12.90, 6.10, -0.49), (12.58, 5.60, -0.52)])
    # the other eaves of the front roof reach the same collector in charged pipes, below the floors and every beam
    deep_ = -1.00
    down(feet, "D24", deep_)
    run("SW", "charged from D24", [(*feet["D24"][:2], deep_), (1.835, 9.20, deep_), (1.835, 8.70, -0.48)], "storm_small")
    down(feet, "D25", deep_)
    run("SW", "charged from D25", [(*feet["D25"][:2], deep_), (16.43, 9.00, deep_), (16.43, 8.60, -0.42)], "storm_small")
    for name in ("D05", "D06"):
        fx, fy = feet[name][:2]
        down(feet, name, deep_)
        run(
            "SW", f"charged from {name}", [(fx, fy, deep_), (fx, 14.45, deep_), (1.835, 14.45, deep_), (1.835, 12.30, deep_)], "storm_small"
        )  # north of the piles, to the foot of D24
    at("Flushing point of the charged lines with its cap", STORM, "Dark metal", 1.835, 9.20, deep_ - 0.02, 0.14, 0.14, 0.10)
    cover("Lid of the flushing point of the charged lines", STORM, 1.735, 1.935, 9.10, 9.30)
    bx("Riser to the flushing point of the charged lines", STORM, "Dark metal", 1.81, 1.86, 9.175, 9.225, deep_, GROUND_AT(1.835, 9.20) - 0.03)
    # first flush, then the tank
    pit("First flush pit", ff[0], ff[1], g(*ff), -0.95, 0.50)
    tlo, thi = span("Rainwater tank under the cars, walls")
    inlet = (thi[0] - 0.05, ff[1], -0.98)
    run(
        "SW",
        "into the tank",
        [(ff[0], ff[1], -0.70), (thi[0] + 0.12, ff[1], -0.76), (thi[0] + 0.12, ff[1], -0.98), inlet, (4.86, ff[1], -0.995), (4.86, 2.80, -1.0)],
        "storm",
    )
    bx("Screen at the inlet of the tank, under the hatch, lifts out", STORM, "Grate", 4.78, 4.94, 2.72, 2.88, -1.25, -0.99)
    # ---- the storm main down the side way, from the overflow of the tank to the back of the garden
    west = [
        (0.95, 4.20, -1.15),
        (0.95, 8.4, -1.30),
        (0.95, 15.0, -1.55),
        (0.95, 21.25, -1.75),
        (0.95, 29.8, -2.166),
        (0.62, 30.5, -2.196),  # past the shaft of the waste pumps, on the side of the boundary
        (0.62, 32.7, -2.29),
        (0.95, 33.4, -2.32),
        (0.95, 39.55, -2.58),
        (0.95, 42.0, -2.62),
        (0.60, 42.6, -2.63),
        (0.60, 48.45, -2.70),
        (1.45, 48.45, -2.73),
        (2.00, 48.80, -2.84),
    ]
    over = [(tlo[0] + 0.05, 4.00, -1.07), (tlo[0] - 0.20, 4.00, -1.09), (0.95, 4.20, -1.15)]
    run("SW", "overflow of the tank", over, "storm")
    at("Flap on the overflow of the tank", STORM, "Grate", tlo[0] - 0.2, 4.0, -1.09, 0.06, 0.2, 0.2)
    way_ = list(west[:11])
    zw = lambda y: along(way_, y, 1)
    pits = (12.6, 19.0, 27.6, 29.6, 40.4)  # beside the mains of the supply, the conduits and the branches that cross the side way
    run("SW", "main of the side way", sorted([*way_, *[(0.95, y, zw(y)) for y in pits]], key=lambda p: p[1]) + west[11:], "storm")
    for name in ("D12", "D13", "D16", "D17"):
        y = feet[name][1]
        down(feet, name, zw(y) + 0.10, [(0.95, y, zw(y))])
    for k, y in enumerate(pits, 1):  # the main runs through it from end to end, and its own floor is the channel
        rim = g(0.95, y)
        pit(f"Pit of the side way {k}", 0.94, y, rim, zw(y) - OD["storm"] / 2, 0.30, through=(0.95, zw(y), OD["storm"] / 2))
    # ---- the line of the stream side, under the floors, inside the posts
    ex = 15.95
    eline = [(ex, 9.75, -0.80), (ex, 17.20, -1.50), (ex, 25.20, -1.96), (ex, 28.70, -2.10), (ex, 30.60, -2.15), (ex, 36.70, -2.26), (ex, 38.90, -2.30)]
    cross = [(ex, 38.90, -2.305), (13.0, 38.90, -2.33), (2.0, 38.90, -2.41), (0.95, 39.55, -2.58)]  # before the piles and the room of the pond
    run("SW", "line of the stream side", eline, "storm")
    run("SW", "across below the terrace", [(ex, 38.90, -2.30), *cross], "storm")
    ze = lambda y: along(eline, y, 1)
    zx = lambda x: along(cross[:3], x, 0)
    for name in ("D07", "D08", "D09", "D18", "D19"):
        fx, fy = feet[name][:2]
        past = [(fx, fy + 0.17, ze(fy) + 0.06), (ex, fy + 0.17, ze(fy + 0.17))] if name == "D07" else [(ex, fy, ze(fy))]  # D07: round a pile
        down(feet, name, ze(fy) + 0.12, past)
    for name in ("D21", "D22"):
        fx, fy = feet[name][:2]
        run_x = 11.15 if name == "D21" else fx  # past the pile under the corner
        down(feet, name, zx(fx) + 0.14, [(run_x, fy, zx(fx) + 0.07), (run_x, 38.90, zx(run_x))])
    # ---- the court: two pits, each on its own line, and two culverts under the way across
    court_lines = []
    for k, (x, y, z0, z1) in enumerate(((9.90, 17.25, -1.235, -1.42), (9.90, 25.30, -1.75, -1.89)), 1):
        line = [(x, y, z0), (1.45, y, z1), (0.95, y, zw(y))]
        court_lines.append(line)
        run("SW", f"line of court pit {k}", line, "storm")
        pit(f"Court pit {k}", x, y, P.COURT, z0, 0.40)
        bx(f"Leaf basket of court pit {k}", STORM, "Grate", x - 0.12, x + 0.12, y - 0.12, y + 0.12, P.COURT - 0.20, P.COURT - 0.05)
    zc1 = lambda k, x: along(court_lines[k][:2], x, 0)
    for name, k, x in (
        ("D14", 1, 6.74),
        ("D10", 1, 9.3),
        ("D15", 1, 6.74),
        ("D11", 1, 9.3),
        ("D26", 1, 6.79),
    ):
        fx, fy = feet[name][:2]
        line = court_lines[k]
        y = line[0][1]
        clear = [(7.20, fy, zc1(k, 7.2) + 0.12)] if name == "D26" else []  # past the pads of the landing posts
        down(feet, name, zc1(k, x) + 0.22, [*clear, (x, y, zc1(k, x) + 0.02), (x - 0.25, y, zc1(k, x - 0.25))])
    y0, y1 = P.CROSS
    for k, x in enumerate((7.6, 9.7), 1):
        run("SW", f"culvert under the way across {k}", [(x, y0 - 0.02, P.COURT - 0.07), (x, y1 + 0.02, P.COURT - 0.07)], "storm")
        for y in (y0 + 0.07, y1 - 0.07):
            at(f"Grate of culvert {k} {y:.1f}", STORM, "Grate", x, y, P.COURT + 0.02, 0.22, 0.02, 0.20)
    for name in ("D27", "D28"):  # the two small roofs, into the court pit beside them
        fx, fy = feet[name][:2]
        line = court_lines[1]
        down(feet, name, -1.00, [(fx, line[0][1], zc1(1, fx) + 0.02), (fx - 0.25, line[0][1], zc1(1, fx - 0.25))])
    # ---- the balcony: boards on a membrane tray that falls 1 in 80 to its outlet in the corner, into the downpipe there
    bx0, bx1 = P.W2 + 0.02, P.E0 - 0.02
    z_ = P.U - 0.07
    fall_ = (P.BACK - 37.96) / 80
    tray = [(bx0, 37.96, z_ - 0.003), (bx1, 37.96, z_ - 0.003), (bx1, P.BACK - 0.02, z_ - fall_ - 0.003), (bx0, P.BACK - 0.02, z_ - fall_ - 0.003)]
    solids.prism("Home", "Tray of the balcony, membrane under open boards, fall 1 in 80", GUTTERS, "Dark metal", tray, (0.0, 0.0, 0.003))
    at("Outlet of the balcony tray", GUTTERS, "Brass", bx0 + 0.25, P.BACK - 0.09, z_ - fall_, 0.10, 0.10, 0.02)
    at("Overflow spout of the balcony tray, below the door sill", GUTTERS, "Brass", bx1 - 0.10, P.BACK + 0.01, z_ - fall_ + 0.01, 0.08, 0.10, 0.02)
    fx, fy = feet["D22"][:2]
    run(
        "DP",
        "from the balcony",
        [(bx0 + 0.25, P.BACK - 0.09, z_ - fall_ - 0.01), (bx0 + 0.25, P.BACK - 0.09, z_ - 0.14), (bx0 + 0.25, fy, z_ - 0.18), (fx, fy, z_ - 0.26)],
        "basin",
    )
    # ---- every cooling unit drips into a drain, taken over inside the wall: clean water, so into the storm line where one passes
    # below, and else into the waste: then its trap sits at the unit (dry.TRAPS), where somebody reaches it
    for who, y, z in (("the helper and suite 1", 14.91, 0.03), ("suite 2", 26.6, -0.68)):
        zm = zw(y)
        run(
            "SW",
            f"drain of the condensate of {who}",
            [(1.97, y - 0.04, z), (1.97, y + 0.30, z - 0.01), (1.97, y + 0.30, zm + 0.12), (0.95, y + 0.30, zw(y + 0.30))],
            "home",
        )
    run("SW", "drain of the condensate of the grandparents", [(10.95, 24.2, -0.56), (10.95, 24.58, -0.58), (10.95, 24.58, -1.42), (10.93, 25.3, -1.54)], "home")
    for who, pts in (
        ("the reception", [(6.625, 11.95, 0.65), (6.625, 11.95, -0.55), (6.15, 11.85, -0.665)]),
        ("the guests", [(12.75, 18.25, -0.09), (12.75, 18.25, -0.99), (13.103, 18.466, -0.992)]),
        ("the closed way", [(5.45, 21.45, -0.56), (5.45, 21.45, -1.10), (5.6, 20.9, -1.26)]),
        ("the parents and the upper room", [(6.625, 34.53, -1.19), (6.625, 34.53, -1.70), (6.74, 34.3, -1.705), (6.74, 32.0, -1.76), (6.78, 31.15, -2.05)]),
        ("the parents", [(6.62, 34.3, -1.31), (6.62, 34.3, -1.70), (6.74, 34.3, -1.705)]),
        ("the parents' bath", [(5.42, 32.4, -1.31), (5.42, 32.4, -1.741), (6.74, 32.4, -1.743)]),
        ("the kitchen", [(6.665, 32.0, -1.31), (6.665, 32.0, -1.70), (6.74, 31.95, -1.77)]),
        ("the living room", [(6.665, 39.0, 1.07), (6.665, 39.0, -1.70), (6.25, 39.0, -1.715), (6.25, 38.6, -2.20), (6.40, 38.90, -2.38)]),
    ):
        into_ = "SW" if who == "the living room" else "WS"
        run(into_, f"drain of the condensate of {who}", pts, "home" if into_ == "SW" else 0.025)
    # ---- the doors of the two halls open onto the court: a channel before each, into the court pit on its side
    for k, (who, y0_, y1_, line) in enumerate((("guests", 18.84, 19.76, court_lines[0]), ("grandparents", 21.96, 22.88, court_lines[1]))):
        channel(f"before the hall door of the {who}", 13.50, 13.60, y0_, y1_, P.M - 0.02, -0.9)
        x, y, z = line[0]
        start = y0_ + 0.05 if k == 0 else y1_ - 0.05
        run(
            "SW",
            f"from the channel of the hall of the {who}",
            [
                (13.53, start, P.M - 0.11),
                (13.53, start, -0.739),  # the beam lies under the channel: down to its top, 80 and more below the top of the slab
                (13.33, start, -0.742),  # across it, level for 0.2
                (13.33, start, -1.182),
                *([(13.22, 17.65, -1.195), (12.2, 17.65, -1.208)] if k == 0 else [(13.22, y, -1.21)]),
                (x, y, z),
            ],
            "storm_small",
        )
    # ---- the paving before the doors

    channel("before the front door and reception", 6.75, 14.80, 9.66, 9.76, P.A - P.LIP, -0.6)
    run("SW", "from the channel at the front", [(14.75, 9.71, P.A - 0.11), (14.75, 9.71, -0.72), (ex, 9.75, -0.80)], "storm_small")
    channel("before the sea doors", 2.10, 10.80, 39.52, 39.62, P.D - P.LIP, -2.2)
    for x in (3.0, 9.0):
        run("SW", f"from the channel at the sea {x:.0f}", [(x, 39.57, P.D - 0.11), (x, 39.57, zx(x) + 0.05), (x, 38.90, zx(x))], "storm_small")
    channel("before the doors to the dining place", 11.08, 11.18, 33.70, 39.30, P.D - P.LIP, -2.2)
    run("SW", "from the channel of the dining place", [(11.13, 39.2, P.D - 0.11), (11.13, 39.2, zx(11.13) + 0.05), (11.13, 38.90, zx(11.13))], "storm_small")
    # ---- the garden: nothing of the lawn or the deck runs into the pond
    for name, x, y0_, y1_ in (("along the pool deck", 13.14, 43.0, 48.2), ("along the bank of the pond", 13.56, 43.2, 48.2)):
        top = g(x, (y0_ + y1_) / 2)
        channel(name, x, x + 0.10, y0_, y1_, top, -2.6)
    run("SW", "from the channel of the deck", [(13.19, 48.15, -2.35), (13.19, 48.15, -2.60), (13.19, 48.80, -2.62), (12.0, 48.80, -2.84)], "storm_small")
    run(
        "SW",
        "from the channel of the pond bank",
        [(13.61, 48.15, -2.35), (13.61, 48.15, -2.79), (13.15, 48.15, -2.80), (13.15, 48.80, -2.81), (12.0, 48.80, -2.84)],
        "storm_small",
    )
    # the level spreader: the end of everything that rain brings. A bed of gravel along the low wall, which lets it out as a sheet through
    # weep pipes. Lawful point of discharge: OPEN, for council and engineer
    bx("Spreader at the end of the garden, gravel", STORM, "Stone channel", 1.6, 12.4, 48.55, 49.10, -2.95, -2.70)
    run("SW", "in the spreader", [(2.0, 48.80, -2.84), (12.0, 48.80, -2.84)], "storm")
    for k in range(8):
        x = 2.6 + 1.25 * k
        run("SW", f"weep through the low wall {k + 1}", [(x, 48.80, -2.84), (x, 49.42, -2.87)], "storm_small")


# ====================================================================== waste
def behind(name):
    """The wall behind a hanging vanity: the point in it where its pipes come out, the way into the room, and the middle of the bowl. Read
    from the joinery: the drawer fronts look into the room"""
    lo, hi = span(name)
    front = centre(f"{name} drawer 1")
    mid = (lo + hi) / 2
    k = 0 if abs(front[0] - mid[0]) > abs(front[1] - mid[1]) else 1
    n = np.zeros(2)
    n[k] = 1.0 if front[k] > mid[k] else -1.0
    wall = np.array((mid[0], mid[1]))
    wall[k] = (lo[k] if n[k] > 0 else hi[k]) - 0.045 * n[k]
    bowl = (float(mid[0]), float(mid[1]))
    # within the width of the vanity, the pipes come out where the wall behind it is free: not on a pile, not behind a manifold
    wall[1 - k] += {"Basin of the WC": -0.12, "Basin of the parents": -0.19, "Basin of the helper": 0.035}.get(name, 0.0)
    return wall, n, bowl


SHOWER_FROM_SEA = ("Shower of the grandparents", "Shower 1")  # their wall with the head is on the sea side
BATH_GRATES = []


def fixtures(g):
    """Every fixture of the model: name, centre of its drain, floor, diameter of its waste"""
    out = {}

    def add(key, name, x, y, od, h):
        floor = P.U if name.endswith("above") else g(x, y)
        out[key] = dict(x=x, y=y, floor=floor, od=od, h=h, solid=name)

    for name in ("Shower of the parents", "Shower of the grandparents", "Shower of the guests", "Shower 1", "Shower 2", "Shower of the helper", "Shower above"):
        # the floor falls to a line of grate at the wall, and the waste lies under it
        lo_, hi_ = span(name)
        c = centre(name)
        y = float(hi_[1]) - 0.07 if name in SHOWER_FROM_SEA else float(lo_[1]) + (0.13 if name == "Shower above" else 0.07)
        add(name, name, c[0], y, "shower", -0.07)
        w_ = float(hi_[0] - lo_[0]) / 2 - 0.05
        BATH_GRATES.append((name, c[0] - w_, c[0] + w_, y - 0.035, y + 0.035, float(lo_[2])))
    for name in (
        "Toilet of the parents",
        "Toilet of the grandparents",
        "Toilet of the guests",
        "Toilet 1",
        "Toilet 2",
        "Toilet of the helper",
        "Toilet of the WC",
        "Toilet at the dining place",
        "Toilet above",
    ):
        c = centre(name)
        add(name, name, c[0], c[1], "wc", 0.08)
    for name in (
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
        wall, n, mid = behind(name)
        # the vanity of the grandparents is shallow, with knee space below: its waste leaves higher, inside it
        add(name, name, wall[0], wall[1], "basin", 0.70 if name == "Basin of the grandparents" else 0.55)
        out[name].update(bowl=mid, into=n)
        if name == "Basin at the dining place":
            out[name]["drop"] = (float(wall[0] + n[0] * 0.275), float(wall[1] + n[1] * 0.275))
    # the kitchens, the laundry and the cooking place: each thing has one place in plan.py, and every trade reads it there
    for name, od, h in (
        ("Sink of the kitchen", "basin", 0.55),
        ("Dishwasher of the kitchen", "basin", 0.40),
        ("Sink of the second kitchen", "basin", 0.55),
        ("Dishwasher of the second kitchen", "basin", 0.40),
        ("Laundry tub", "basin", 0.55),
        ("Washing machine", "basin", 0.45),
        ("Sink of the cooking place outside", "basin", 0.55),
    ):
        x, y = P.SPOTS[name]
        if name == "Washing machine":
            y -= 0.25  # its standpipe is behind it, at the wall
        out[name] = dict(x=x, y=y, floor=g(x, y), od=od, h=h, solid=name)
    x, y = P.SPOTS["Washing machine"]
    out["Floor waste of the laundry"] = dict(x=x - 0.30, y=y + 1.10, floor=P.A, od="shower", h=-0.07, solid=None)
    if find("Small kitchen of the apartment"):
        add("Sink of the small kitchen", "Small kitchen of the apartment", 4.05, 19.13, "basin", 0.55)
    out["Outdoor shower"] = dict(x=0.45, y=38.40, floor=g(0.45, 38.40), od="shower", h=-0.07, solid=None)
    return out


def vent(name, x, y, z0, roofs, out=None, aside=None):
    """Up through the roof. out: where it comes out, when a solar panel lies above its wall: it steps aside under the rafters.
    aside = (level, x, y): under the top plate of its wall it leaves the stud bay and goes up beside the plate, which has no room for
    a hole of its size"""
    pts = [(x, y, z0)]
    if aside:
        pts += [(x, y, aside[0]), (aside[1], aside[2], aside[0])]
        x, y = aside[1], aside[2]
    if out:
        under = min(roof_over(x, y, roofs), roof_over(*out, roofs)) - 0.40
        pts += [(x, y, under), (*out, under)]
        x, y = out
    top = roof_over(x, y, roofs)
    top = (top + 0.45) if top else z0 + 3.0
    run("VT", name, [*pts, (x, y, top)], "vent")
    at(f"Flashing and cowl of vent {name}", WASTE, "Gutter steel", x, y, top + 0.03, 0.14, 0.14, 0.06)


def roof_planes():
    out = []
    for p in solids.parts:
        if p["tag"] == "06 Roof" and p["name"].startswith("Roof"):
            o = np.array(p["outline"], float)
            k = np.linalg.lstsq(np.c_[o[:, :2], np.ones(len(o))], o[:, 2] + p["vec"][2], rcond=None)[0]
            out.append((Polygon(o[:, :2]), k))
    return out


def lining_under(*places, above=-float("inf")):
    """The lowest ceiling or roof over any of these places, or no limit where there is none: a box ends there"""
    levels = [float("inf")]
    for p in solids.parts:
        if p["tag"] == "06 Roof" and p["name"].startswith(("Ceiling ", "Flat ceiling", "Roof")):
            o = np.array(p["outline"], float)
            plan = Polygon(o[:, :2]).buffer(0.04)
            for x, y in places:
                if plan.contains(Point(x, y)):
                    k = np.linalg.lstsq(np.c_[o[:, :2], np.ones(len(o))], o[:, 2], rcond=None)[0]
                    levels.append(float(k @ (x, y, 1)))
    return min(z for z in levels if z > above)


def roof_over(x, y, roofs):
    hits = [float(k @ (x, y, 1)) for poly, k in roofs if poly.buffer(0.01).contains(Point(x, y))]
    return max(hits) if hits else None


second_vent = []  # where the vent of the second kitchen leaves the ground


def overlaps_in_plan(ends, x0, x1, y0, y1):
    lo_, hi_ = ends
    return lo_[0] < x1 and hi_[0] > x0 and lo_[1] < y1 and hi_[1] > y0


def grates(fx):
    """A line of grate over each shower waste, a grate in the floor of the laundry, and under the upper bath the tray that makes it a wet room"""
    for name, x0, x1, y0, y1, z in BATH_GRATES:
        bx(f"Grate of the {name[0].lower() + name[1:]}, a line at the wall", WASTE, "Grate", x0, x1, y0, y1, z - 0.012, z + 0.005)
    f = fx["Floor waste of the laundry"]
    bx(
        "Grate of the floor waste of the laundry",
        WASTE,
        "Grate",
        f["x"] - 0.06,
        f["x"] + 0.06,
        f["y"] - 0.06,
        f["y"] + 0.06,
        f["floor"] - 0.012,
        f["floor"] + 0.002,
    )
    x0, x1, y0, y1, z = P.ROOMS["Upper bath"]
    bx("Tray and membrane of the upper bath, under its tiles", WASTE, "Dark metal", x0 + 0.01, x1 - 0.01, y0 + 0.01, y1 - 0.01, z - 0.012, z - 0.008)
    for k, (a, b, c, d) in enumerate(
        ((x0, x0 + 0.01, y0, y1), (x1 - 0.01, x1, y0, y1), (x0 + 0.01, x1 - 0.01, y0, y0 + 0.01), (x0 + 0.01, x1 - 0.01, y1 - 0.01, y1)), 1
    ):
        way = 0 if b - a > d - c else 1
        pieces = [((a, b) if way == 0 else (c, d))]
        # in a doorway the stop ends level with the finished floor, under the threshold: one passes barefoot, and the water still stays in
        # (level termination at doorways as AS 3740 asks it for wet areas, from memory)
        frames = [
            extent(q) for q in solids.parts if q["name"].startswith("Door frame, ") and overlaps_in_plan(extent(q), a, b, c, d) and extent(q)[0][2] < z + 0.10
        ]
        door = (min(float(lo_[way]) for lo_, _ in frames), max(float(hi_[way]) for _, hi_ in frames)) if frames else None
        if door:
            pieces = [r for s0, s1 in pieces for r in ((s0, min(s1, door[0])), (max(s0, door[1]), s1)) if r[1] - r[0] > 0.03]
            at_ = (*door, c, d) if way == 0 else (a, b, *door)
            bx("Water stop in the doorway of the upper bath, level with the floor", WASTE, "Dark metal", *at_, z - 0.012, z - 0.001)
        for q in solids.parts:
            if q["tag"][:2] not in ("04", "13"):
                continue
            lo_, hi_ = extent(q)
            if lo_[0] < b and hi_[0] > a and lo_[1] < d and hi_[1] > c and lo_[2] < z + 0.10 and hi_[2] > z - 0.012:
                cut = (float(lo_[way]) - 0.004, float(hi_[way]) + 0.004)
                pieces = [r for s0, s1 in pieces for r in ((s0, min(s1, cut[0])), (max(s0, cut[1]), s1)) if r[1] - r[0] > 0.03]
        for j, (s0, s1) in enumerate(pieces):
            at_ = (s0, s1, c, d) if way == 0 else (a, b, s0, s1)
            bx(f"Upstand of the membrane of the upper bath {k}.{j}", WASTE, "Dark metal", *at_, z - 0.012, z + 0.10)


def waste(g, fx):
    shaft = centre("Pumps for the waste water, shaft")
    sx, sy = float(shaft[0]), float(shaft[1])
    mx = 1.45
    mainline = [(mx, 11.85, -0.75), (mx, 17.3, -0.98), (mx, 20.9, -1.42), (mx, 31.15, -2.17), (mx, sy, -2.17 - 0.02 * (sy - 31.15) - 0.05)]
    run("WS", "main of the side way", [*mainline, (sx, sy, mainline[-1][2] - 0.03)], "main")
    zm = lambda y: along(mainline, y, 1)

    def falling(end_z, pts, slope=1 / 50):
        """Inverts along a branch whose last point lies at end_z"""
        z, out = end_z, [(*pts[-1], end_z)]
        for a, b in zip(reversed(pts[:-1]), reversed(pts[1:])):
            z += math.dist(a, b) * slope
            out.append((*a, z))
        return out[::-1]

    def branch(key, pts, end_z, slope=1 / 50):
        """From the trap of a fixture down, and along these points into what receives it"""
        f = fx[key]
        dx, dy = f.get("drop", (f["x"], f["y"]))
        line = falling(end_z, [(dx, dy), *pts], slope)
        od = OD[f["od"]]
        trap = f["floor"] + f["h"]
        head = [(dx, dy, trap)]
        where_ = (f["x"], f["y"])
        if "bowl" in f:  # the trap hangs tidily in the vanity, and its arm goes into the wall
            where_ = f["bowl"]
            t_ = np.array((-f["into"][1], f["into"][0]))
            side_ = np.array(where_) + t_ * float(np.dot(np.array((dx, dy)) - where_, t_))  # first along the wall, then into it
            head = [(*where_, trap + 0.02), (float(side_[0]), float(side_[1]), trap + 0.01), (dx, dy, trap)]
        run("WS", key, [*head, *[(x, y, z) for x, y, z in line]], od)
        at(f"Trap of {key}", WASTE, "Pipe waste", *where_, trap - 0.02, od + 0.03, od + 0.03, 0.07)

    def trunk(name, y, x_far, x_join, z_join):
        line = [(x_far, y, z_join + (x_far - x_join) / 55), (x_join, y, z_join)]
        run("WS", name, line, "main")
        return lambda x: z_join + (x - x_join) / 55

    def join(key, t, y, via=(), slope=1 / 50):
        f = fx[key]
        pts = [*via]
        x = pts[-1][0] if pts else f["x"]
        branch(key, [*pts, (x, y)], t(x), slope)

    def cleanout(x, y, z, floor):
        run("WS", f"cleanout {x:.1f} {y:.1f}", [(x, y, z), (x, y, floor - 0.01)], "main")
        at(f"Cleanout cover {x:.1f} {y:.1f}", WASTE, "Brass", x, y, floor - 0.004, 0.13, 0.13, 0.008)

    # ---- across the court and under the suites: the baths beside the stream and the two baths of the suites
    a = trunk("trunk across the court", 20.90, 13.30, mx, zm(20.9))
    # under the way across no soil covers it: there it lies in concrete
    bx("Concrete casing of the trunk under the way across", WASTE, "Concrete pit", 6.60, 10.97, 20.80, 21.00, a(6.6) - 0.10, a(10.97) + 0.09)

    for key in (
        "Shower of the guests",
        "Basin of the guests",
        "Toilet of the guests",
        "Toilet of the grandparents",
        "Shower of the grandparents",
        "Basin of the grandparents",
        "Basin 1",
        "Shower 1",
        "Toilet 1",
        "Shower 2",
        "Toilet 2",
        "Basin 2",
    ):
        join(key, a, 20.90, via={"Basin of the guests": [(12.5, 19.0)], "Toilet of the grandparents": [(12.4, 23.4)]}.get(key, ()))

    if "Sink of the small kitchen" in fx:
        join("Sink of the small kitchen", a, 20.90)
    cleanout(13.30, 20.90, a(13.30), P.M)
    # ---- under the kitchen
    b = trunk("trunk under the kitchen", 31.15, 13.30, mx, zm(31.15))
    join("Toilet at the dining place", b, 31.15)
    f = fx["Basin at the dining place"]
    join("Basin at the dining place", b, 31.15, via=[(f["x"], 29.20), (12.55, 29.55)])
    join("Sink of the cooking place outside", b, 31.15)
    join("Sink of the kitchen", b, 31.15)
    join("Dishwasher of the kitchen", b, 31.15)
    for key in ("Toilet of the WC", "Basin of the WC", "Shower of the parents", "Toilet of the parents", "Basin of the parents"):
        join(key, b, 31.15)
    cleanout(13.30, 31.15, b(13.30), P.D - P.LIP)
    f, d = fx["Sink of the second kitchen"], fx["Dishwasher of the second kitchen"]
    branch("Sink of the second kitchen", [(mx, f["y"])], zm(f["y"]))
    run("WS", "Dishwasher of the second kitchen", [(d["x"], d["y"], d["floor"] + 0.60), (f["x"], f["y"], f["floor"] + 0.50)], 0.025)
    dx_, w_ = P.SPOTS["Dryer"][0], fx["Washing machine"]  # it condenses its water: into the standpipe of the washing machine
    run("WS", "Dryer", [(dx_, w_["y"], w_["floor"] + 0.50), (w_["x"], w_["y"], w_["floor"] + 0.30)], 0.025)
    llo, lhi = span("Pumps for the waste water, lid")
    lx_, ly_ = float(llo[0] + lhi[0]) / 2, float(llo[1]) + 0.16
    at(
        "Lock of the lid of the waste shaft, turned with a key; the lid lies sealed on a rubber ring",
        WASTE,
        "Brass",
        lx_,
        ly_,
        g(lx_, ly_) - 0.004,
        0.05,
        0.05,
        0.012,
    )
    # the second kitchen breathes on its own, up in the wall behind its sink
    f = fx["Sink of the second kitchen"]
    z_ = f["floor"] + 0.62  # up in the cupboard of the sink, into the wall below the window and along it above the ground beam
    run("VT", "second kitchen, up in the wall", [(f["x"], f["y"], f["floor"] + 0.45), (2.05, f["y"], z_), (2.05, 26.90, z_ + 0.06)], "vent")
    second_vent.append(z_ + 0.06)
    # ---- the upper bath: in the floor of the upper room, then down one duct in the corner of the kitchen
    sx_, sy_ = 10.585, 29.965  # in the corner, past both ground beams
    zd = b(sx_)
    run("WS", "stack of the upper bath", [(sx_, sy_, 1.56), (sx_, sy_, zd + 0.05), (sx_, 31.15, zd)], "main")
    f = fx["Toilet above"]
    run("WS", "Toilet above", [(f["x"], f["y"], P.U + f["h"]), (f["x"], f["y"], 1.43), (sx_, f["y"], 1.425), (sx_, sy_, 1.40)], OD["wc"])
    at("Trap of Toilet above", WASTE, "Pipe waste", f["x"], f["y"], P.U + 0.05, 0.12, 0.12, 0.05)
    bx("Boxed corner of hoop pine under the upper bath", WASTE, "Cabinet", 10.42, 10.84, 29.72, f["y"] + 0.09, 1.33, 1.52)
    for key in ("Shower above", "Basin above"):
        f = fx[key]
        od = OD[f["od"]]
        if key == "Basin above":  # along its wall, above the steel beam that lies in it, and down in the duct
            z1 = P.U + f["h"] - 0.10  # below the wall connections of its taps
            z2 = z1 - (sx_ - f["x"]) / 50
            yw = f["y"] - 0.034  # behind the shower's pipes in the same wall
            xd = 10.45  # down beside the tie-down rod at the corner
            path = [
                (*f["bowl"], z1 + 0.02),
                (f["x"], yw, z1),
                (xd, yw, z2),
                (xd, yw, 1.775),
                (xd, sy_, 1.74),
                (sx_, sy_, 1.56),
            ]  # under the tiles, then to the duct
            run("WS", key, path, od)
            at(f"Trap of {key}", WASTE, "Pipe waste", *f["bowl"], z1 - 0.02, od + 0.01, od + 0.01, 0.05)
            continue
        if "bowl" in f:
            run("WS", key, [(*f["bowl"], P.U + f["h"] + 0.02), (f["x"], f["y"], P.U + f["h"])], od)
        d = math.dist((f["x"], f["y"]), (sx_, sy_))
        z1 = 1.56 + d / 60
        trap = max(P.U + f["h"], z1 + 0.02)
        run(
            "WS",
            key,
            [(f["x"], f["y"], trap), (f["x"], f["y"], z1), *([(f["x"], 29.93, z1 - 0.012)] if "bowl" in f else []), (sx_, sy_, 1.545 if "bowl" in f else 1.56)],
            od,
        )
        at(f"Trap of {key}", WASTE, "Pipe waste", f["x"], f["y"], trap - 0.02, od + 0.01, od + 0.01, 0.05)
    # ---- under the laundry and the helper
    c = trunk("trunk of the front", 11.85, 6.22, mx, zm(11.85))
    f = fx["Shower of the helper"]
    for key in ("Shower of the helper", "Basin of the helper", "Toilet of the helper", "Laundry tub", "Washing machine", "Floor waste of the laundry"):
        join(key, c, 11.85)
    cleanout(6.22, 11.85, c(6.22), P.A)
    # ---- the outdoor shower, and what the pond and the pool wash out, go to the shaft
    branch("Outdoor shower", [(0.60, 37.5), (sx, sy)], mainline[-1][2] - 0.08, 1 / 30)
    plo, phi = span("Room of the pond, floor")
    run(
        "RM",
        "sludge of the pond to the sewer",
        [
            (13.75, 40.9, plo[2] + 0.45),
            (13.75, 40.9, -1.70),
            (13.25, 40.15, -1.705),
            (2.0, 40.15, -2.25),
            (1.45, 40.15, -2.66),
            (1.45, sy + 0.6, -2.66),
            (sx + 0.15, sy + 0.2, -2.40),
        ],
        "rising",
    )
    at("Air gap of the sludge line at the shaft", WASTE, "Brass", sx + 0.15, sy + 0.2, -2.35, 0.12, 0.12, 0.12)
    # the cartridge is hosed over a gully of its own, on the sewer: its lid stays on until then, so that no rain gets in
    gx, gy = 0.78, 40.10
    cover("Lid of the gully where the pool filter is washed", WASTE, gx - 0.10, gx + 0.10, gy - 0.10, gy + 0.10)
    wash = [(gx, gy, g(gx, gy) - 0.03), (gx, gy, -2.50), (0.55, 39.70, -2.52), (0.55, 37.8, -2.56), (sx, sy, -2.62)]
    run("WS", "wash-down of the pool filter", wash, "shower")
    # ---- the pumping station, and its rising main along the side way to the street
    for k, dx in enumerate((-0.22, 0.22), 1):
        at(f"Grinder pump {k}", WASTE, "Pump", sx + dx, sy, -3.68, 0.26, 0.26, 0.42)
        run("RM", f"from grinder pump {k}", [(sx + dx, sy, -3.47), (sx + dx, sy, -2.60), (sx, sy - 0.12, -2.55)], "rising")
        at(f"Check and isolating valve of pump {k}", WASTE, "Brass", sx + dx, sy, -2.75, 0.12, 0.12, 0.16)
    way = [(sx, sy - 0.12, -2.55), (1.62, sy - 0.12, -2.45), (1.62, 31.40, g(1.62, 31.4) - 0.22)]
    way += [(1.62, y, g(1.62, y) - 0.22) for y in (28.4, 19.5, 17.4, 8.4, 6.0)]
    way += [(1.62, 1.3, -0.50), (1.62, 0.9, -0.50)]  # below the beam of the car gate
    run("RM", "rising main to the street", way, "rising")
    at("Boundary shaft of the sewer connection", WASTE, "Concrete pit", 1.70, 0.35, g(1.7, 0.35) - 0.45, 0.45, 0.45, 0.9)
    for y in (30.85, 19.5, 8.4):  # the first stands on the main just before it turns into the pumping shaft, clear of the shaft's lid
        at(f"Flushing point of the rising main {y:.0f}", WASTE, "Brass", 1.62, y, min(g(1.62, y - 0.11), g(1.62, y + 0.11)) - 0.20, 0.10, 0.20, 0.10)
        cover(f"Cover of the flushing point {y:.0f}", WASTE, 1.54, 1.70, y - 0.11, y + 0.11)
    at("High level float and alarm of the shaft", WASTE, "Cabinet", sx + 0.3, sy + 0.2, -2.45, 0.08, 0.08, 0.14)
    # the overflow relief gully: 150 below the lowest floor, outside
    orgy = sy - 1.0
    rim = min(g(1.45, orgy), P.D - 0.15)
    run("WS", "overflow relief gully", [(mx, orgy, zm(orgy)), (mx, orgy, rim - 0.02)], "main")
    at("Grate of the overflow relief gully", WASTE, "Grate", mx, orgy, rim - 0.01, 0.20, 0.20, 0.02)
    for y in (11.85, 17.3, 20.9, 27.4):
        rim_ = g(mx, y)
        run("WS", f"inspection opening {y:.1f}", [(mx, y, zm(y)), (mx, y, rim_ - 0.01)], "main")
        cover(f"Cover of inspection opening {y:.1f}", WASTE, mx - 0.08, mx + 0.08, y - 0.08, y + 0.08, 0.012)
    # ---- vents: at the head of every branch, up inside a wall and through the roof
    roofs = roof_planes()
    vent("front", 4.85, 11.85, c(4.85), roofs, aside=(3.02, 4.75, 11.85))
    vent("suites", P.BATHS, 20.90, a(P.BATHS), roofs, out=(4.03, 20.90), aside=(2.30, P.BATHS + 0.105, 20.90))
    run("VT", "stream side, to the wall", [(13.0, 20.90, a(13.0)), (13.25, 22.30, a(13.0) + 0.008), (12.15, 24.20, a(13.0) + 0.02)], "vent")
    vent("stream side", 12.15, 24.20, a(13.0) + 0.02, roofs, aside=(2.30, 12.18, 24.105))
    run("VT", "dining place, to the corner", [(12.55, 29.55, b(12.55) + 0.01), (11.16, 28.95, b(12.55) + 0.04)], "vent")
    # the free corner of that WC, behind the pan's side; above its ceiling east, clear of the upper eave, and out of the lower roof
    vent("dining place", 11.16, 28.95, b(12.55) + 0.04, roofs, aside=(1.55, 12.0, 28.95))
    bx("Boxed vent of hoop pine in the corner of the WC at the dining place", WASTE, "Cabinet", 11.05, 11.21, 28.70, 29.02, P.D, 1.15)
    run("VT", "kitchen, up the duct", [(sx_, sy_, 1.56), (10.95, 29.76, 1.75)], "vent")
    vent("upper bath and kitchen", 10.95, 29.76, 1.75, roofs, aside=(4.15, 11.045, 29.76))  # out under the eave
    run("VT", "parents, up in the wall", [(5.0, 31.15, b(5.0)), (4.11, 31.60, b(5.0) + 0.1)], "vent")
    vent("parents", 4.11, 31.60, b(5.0) + 0.1, roofs, out=(4.17, 29.74), aside=(1.55, 4.17, 31.505))
    vent("second kitchen", 2.05, 26.90, second_vent[-1], roofs, aside=(second_vent[-1], 1.865, 26.90))  # up outside, past the bond beam
    under_ = lining_under((1.825, 26.90)) - 0.004  # its low side
    bx("Box of hoop pine around the vent of the second kitchen", WASTE, "Timber", 1.825, 1.90, 26.86, 26.94, second_vent.pop() - 0.05, under_)
    grates(fx)
    # the shaft breathes above the roof of the parents, not at their louvres
    run("VT", "of the shaft", [(sx, sy, -2.30), (sx, sy, -1.695), (sx, 31.75, -1.70), (1.80, 31.60, -1.70)], "vent")
    # the pit breathes through the vent of the parents: up in the wall between them, then along it under its top plate
    run(
        "VT",
        "of the shaft, in the wall",
        [
            (1.80, 31.60, -1.70),
            (1.80, 31.60, -1.47),
            (2.0, 31.60, -1.48),
            (2.0, 31.60, 1.05),
            (3.70, 31.60, 1.09),
            (3.73, 31.637, 1.09),
            (3.86, 31.637, 1.095),
            (3.89, 31.60, 1.095),
            (4.11, 31.60, 1.11),
        ],
        "vent",
    )


# ====================================================================== cold, hot, rain water
HOME_RUNS = []  # (fixture key, manifold, systems)


def supplies(g, fx):
    """Under the floors, in PE-X pipe in a sleeve pipe and in one length from a manifold to its tap: no joint is hidden, and a pipe can
    be drawn out and a new one pushed in. In the ground the cold water stays cool, which a roof space of the tropics does not give."""
    deep = {"C": 0.43, "H": 0.30, "HR": 0.36, "RW": 0.47}
    # from the middle of a ground beam, where one is crossed: each water has its own height, so that the sleeves of two that cross or run
    # side by side stay apart. The two branches of 32 mm lie outermost
    in_beam = {"C": -0.050, "HR": -0.016, "H": 0.018, "RW": 0.050}
    side = {"C": 0.0, "H": 0.06, "HR": 0.12, "RW": -0.06}

    under = [extent(p) for p in solids.parts if p["name"].startswith("Ground beam") and "car gate" not in p["name"]]

    def level(sys, x, y):
        z = g(x, y) - deep[sys]
        for lo, hi in under:  # near a ground beam the ground outside may lie lower than the floor that the beam carries
            mid = float(lo[2] + hi[2]) / 2
            # at the beam itself the pipe takes its height from farther below, so that its step is done before the face
            m, d_ = (0.25, 0.32) if abs(z - mid) >= 0.16 else (0.6, 0.16)
            if lo[0] - m < x < hi[0] + m and lo[1] - m < y < hi[1] + m and abs(z - mid) < d_:
                return mid + in_beam[sys]
        return z

    def lay(sys, pts, step=0.5):
        """Plan points to points under the floor"""
        out = []
        for a, b in zip(pts, pts[1:]):
            n = max(1, math.ceil(math.dist(a, b) / min(step, 0.25)))
            d = np.array(b) - np.array(a)
            nrm = np.array((-d[1], d[0])) / (np.linalg.norm(d) or 1)
            for k in range(n + 1):
                p = np.array(a) + d * k / n
                z = level(sys, *p)
                out.append((p[0], p[1], z, nrm))
        for i in range(len(out) - 1, 0, -1):
            a, b = out[i - 1], out[i]
            if abs(a[2] - b[2]) > 0.2 and math.dist(a[:2], b[:2]) > 0.02:
                p = a if a[2] > b[2] else b
                out.insert(i, (p[0], p[1], min(a[2], b[2]), p[3]))
        flat = []
        for x, y, z, nrm in out:
            if flat and abs(flat[-1][0] - x) < 1e-6 and abs(flat[-1][1] - y) < 1e-6 and abs(flat[-1][2] - z) < 0.2:
                flat[-1] = (x, y, min(flat[-1][2], z))
                continue
            flat.append((x, y, z))
        # where the floor steps, the pipe goes down before the step and up behind it
        keep = [flat[0]]
        for i in range(1, len(flat) - 1):
            a, b, c = np.array(keep[-1]), np.array(flat[i]), np.array(flat[i + 1])
            u, v = b - a, c - b
            if np.linalg.norm(np.cross(u, v)) > 1e-5 * max(1.0, np.linalg.norm(u)):
                keep.append(flat[i])
        keep.append(flat[-1])
        return keep

    def pipe(sys, name, pts, od, up0=None, up1=None):
        shift = side[sys]
        q = [(x + shift, y + shift) for x, y in pts]
        line = lay(sys, q)
        if up0 is not None:
            line = [(line[0][0], line[0][1], up0), *line]
        if up1 is not None:
            line = [*line, (line[-1][0], line[-1][1], up1)]
        run(sys, name, line, od)
        return line

    # ---- manifolds: in a wall, behind a door, with a valve on every pipe
    MAN = {
        "M1": dict(at=(4.52, 11.0), along="x", floor=P.A, what="laundry and helper, door in the helper's room", face=0.01),
        "M2": dict(at=(12.40, 20.0), along="x", floor=P.M, what="guests and grandparents, door to the way across"),
        "M3": dict(at=(5.45, 21.00), along="y", floor=P.M, what="suites, door from the closed way"),
        "M4": dict(at=(5.00, 31.6), along="x", floor=P.D, what="kitchens, WC and parents, door from the WC"),
        "M5": dict(at=(8.82, 29.99), along="y", floor=P.U, what="upper bath, door from the upper hall"),
        "M6": dict(at=(11.60, 30.2), along="x", floor=P.D, what="dining place and cooking outside"),
    }
    mz = {k: m["floor"] + 0.42 for k, m in MAN.items()}
    for k, m in MAN.items():
        x, y = m["at"]
        y += m.get("face", 0.0)  # flush with the face its door is in
        w, d = (0.52, 0.09) if m["along"] == "x" else (0.09, 0.52)
        at(f"Manifold {k}, cabinet ({m['what']})", COLD, "Cabinet", x, y, m["floor"] + 0.55, w, d, 0.50)
        for i, sys in enumerate(("C", "H", "RW")):
            off = -0.14 + 0.14 * i
            px, py = (x + off, y) if m["along"] == "x" else (x, y + off)
            at(f"Manifold {k}, valve {sys}", HOT if sys == "H" else COLD, "Brass", px, py, mz[k], 0.07, 0.07, 0.09)

    def mpoint(k, sys):
        m = MAN[k]
        x, y = m["at"]
        off = {"C": -0.14, "H": 0.0, "HR": 0.07, "RW": 0.14}[sys]
        return (x + off, y) if m["along"] == "x" else (x, y + off)

    def to(sys, name, way, k, od):
        """A main to a manifold: under the floor along way, and up into the cabinet"""
        sh = side[sys]
        mx_, my = mpoint(k, sys)
        pts = [*way, (mx_ - sh, my - sh)]
        pipe(sys, name, pts, od, up1=mz[k])

    # ---- cold: meter at the street, then one main up the side way
    zm = 0.17  # inside the box that the wall at the street keeps for it

    at("Water meter", COLD, "Brass", 0.27, 0.65, zm, 0.14, 0.09, 0.09)
    at("Stop valve, dual check and pressure limiting valve 500 kPa", COLD, "Brass", 0.46, 0.65, zm, 0.16, 0.08, 0.10)
    # it closes the main by itself when water runs longer than anybody would let it: a burst while the house is empty
    at("Leak shut-off valve of the house, on a battery", COLD, "Brass", 0.56, 0.65, zm - 0.14, 0.09, 0.09, 0.09)
    X = 0.62
    run(
        "C",
        "from the meter",
        [(0.50, 0.65, zm), (0.56, 0.65, zm), (0.56, 0.65, -0.30), (0.56, 0.93, -0.305), (0.56, 0.93, -0.52), (X, 1.0, -0.52), (X, 1.35, level("C", X, 1.35))],
        "meter",
    )
    pipe("C", "main up the side way", [(X, 1.35), (X, 8.0), (X, 10.6), (X, 16.0), (X, 21.3), (X, 26.0), (X, 30.55), (X, 32.9)], "meter")
    to("C", "to M1", [(X, 10.45), (4.45, 10.45)], "M1", "branch")
    to("C", "to M2", [(4.45, 10.6), (4.45, 12.95), (12.55, 12.95), (12.55, 19.6)], "M2", "branch")
    to("C", "to M3", [(X, 21.3), (5.0, 21.3)], "M3", "branch")
    to("C", "to M4", [(X, 30.30), (5.15, 30.30)], "M4", "branch")
    # ---- rain water: a quiet pump in the tank, a filter and an ultraviolet lamp on the way out, and the mains only through an air gap
    tlo, thi = span("Rainwater tank under the cars, walls")
    hx, hy = (P.TANK_HATCH[0] + P.TANK_HATCH[1]) / 2, (P.TANK_HATCH[2] + P.TANK_HATCH[3]) / 2
    px, py = hx, hy
    wy = 6.82  # the cabinet in the yard, on the wall of the room for the machines
    at("Submersible pressure pump of the rain water, on a floating suction", COLD, "Pump", px, py, -1.90, 0.20, 0.20, 0.42)
    run(
        "RW",
        "from the pump",
        [(px, py, -1.70), (px, py, -0.97), (4.20, py, -0.97), (4.20, 6.50, -0.97), (4.35, wy - 0.16, -0.97), (4.35, wy - 0.16, 1.25), (4.50, wy - 0.16, 1.25)],
        "meter",
    )
    bx("Sediment filter and ultraviolet lamp of the rain water, cabinet in the yard", COLD, "Cabinet", 4.45, 4.63, wy - 0.20, wy + 0.20, 1.15, 1.75)
    out_ = g(X, wy + 0.16) - 0.47
    run(
        "RW",
        "behind the filter",
        [(4.50, wy + 0.16, 1.25), (4.35, wy + 0.16, 1.25), (4.35, wy + 0.16, -0.75), (1.40, wy + 0.16, -0.75), (X - 0.06, wy + 0.10, out_)],
        "meter",
    )
    pipe("RW", "main up the side way", [(X, wy + 0.16), (X, 8.0), (X, 10.75), (X, 16.0), (X, 21.45), (X, 26.0), (X, 30.70), (X, 33.0)], "meter")
    to("RW", "to M1", [(X, 10.75), (4.4, 10.75)], "M1", "branch")
    to("RW", "to M2", [(4.2, 10.75), (4.2, 13.81), (12.70, 13.81), (12.70, 19.75)], "M2", "branch")
    to("RW", "to M3", [(X, 21.45), (5.15, 21.45)], "M3", "branch")
    to("RW", "to M4", [(X, 30.40), (5.30, 30.40)], "M4", "branch")
    top_z = -0.93
    run("C", "top-up of the tank", [(X, 2.6, g(X, 2.6) - 0.43), (X, 2.6, top_z), (hx - 0.20, 2.44, top_z)], "home")
    at("Float valve of the top-up, 100 mm above the overflow: the air gap", COLD, "Brass", hx - 0.20, 2.44, top_z - 0.02, 0.08, 0.08, 0.05)

    # ---- hot water: two stores, each with a short ring past its manifolds, pumped when somebody asks
    hf = centre("Heat pump for hot water, front")
    hb = centre("Heat pump for hot water, back")
    lo_back = span("Heat pump for hot water, back")[0][2]

    rings = (("front", hf, ("M1", "M2")), ("back", hb, ("M4", "M3")))  # and from M4 on to M6 and up to M5
    for name, hp, ms in rings:
        lo, hi = span(f"Heat pump for hot water, {name}")
        x, y = float(hp[0]), float(hp[1])
        z_hp = lo[2] + 0.35
        hlo, hhi = span(f"Heat pump for hot water, {name}")
        if name == "front":  # both hang on the store: at its sides here, at its ends at the back, where a wall is near
            pv, pp = (float(hhi[0]) + 0.049, y), (float(hlo[0]) - 0.059, y)
        else:
            pv, pp = (x, float(hhi[1]) + 0.049), (x, float(hlo[1]) - 0.059)
        at(f"Tempering valve 50 C and isolating valves of the hot water, {name}", HOT, "Brass", *pv, z_hp, 0.10, 0.10, 0.14)
        at(f"Ring pump with timer and button, {name}", HOT, "Pump", *pp, z_hp, 0.12, 0.12, 0.14)

        if name == "front":
            pipe("C", "to the hot water, front", [(X, y), (x, y)], "branch", up1=z_hp)
            first = [(x + 0.06, y), (x + 0.06, 9.4), (4.9, 10.4)]
            second = [(4.35, 11.3), (4.35, 13.64), (11.7, 13.64), (11.7, 19.45)]
        else:
            pipe("C", "to the hot water, back", [(X, y), (x, y)], "branch", up1=z_hp)
            first = [(x + 0.1, y), (0.50, y - 0.6), (0.50, 34.38), (2.5, 34.38), (2.5, 33.4), (5.13, 33.4), (5.13, 31.3)]
            second = [(4.85, 30.3), (4.85, 22.0), (5.05, 21.15)]
        m0, m1 = ms
        for sys, od, label in (("H", "flow", "flow"), ("HR", "ret", "return")):
            sh = side[sys]
            a_ = mpoint(m0, sys)
            b_ = mpoint(m1, sys)
            line = [(p[0] - 0.06, p[1] - 0.06) for p in first]  # the two pipes of a ring lie side by side
            pipe(sys, f"{label} of the {name} ring to {m0}", [*line, (a_[0] - sh, a_[1] - sh)], od, up0=z_hp, up1=mz[m0])
            pipe(
                sys,
                f"{label} of the {name} ring to {m1}",
                [(a_[0] - sh, a_[1] - sh), *[(p[0] - 0.06, p[1] - 0.06) for p in second], (b_[0] - sh, b_[1] - sh)],
                od,
                up0=mz[m0],
                up1=mz[m1],
            )
        for k in (*ms, "M6", "M5") if name == "back" else ms:
            a_, b_ = mpoint(k, "H"), mpoint(k, "HR")
            run("HR", f"turn of the ring at {k}", [(*a_, mz[k]), (*b_, mz[k])], "ret")

    for sys, od, label in (("H", "flow", "flow"), ("HR", "ret", "return")):
        sh = side[sys]
        a_, b_ = mpoint("M4", sys), mpoint("M6", sys)
        pipe(
            sys,
            f"{label} of the back ring to M6",
            [(a_[0] - sh, a_[1] - sh), (5.25, 30.48), (11.2, 30.48), (b_[0] - sh, b_[1] - sh)],
            od,
            up0=mz["M4"],
            up1=mz["M6"],
        )

    def aloft(sys, name, od):
        """From M6 up the duct of the upper bath to M5"""
        a_, b_ = mpoint("M6", sys), mpoint("M5", sys)
        # inside the duct in the corner of the kitchen. A run that passes the riser of another lies below it
        dx = {"C": -0.127, "H": -0.088, "HR": -0.127, "RW": -0.088}[sys]
        low_ = -1.70 + in_beam[sys]  # in the middle of the ground beams
        high_ = {"C": 1.564, "H": 1.593, "HR": 1.620, "RW": 1.642}[sys]  # in the middle of the joists
        zl = {"C": 1.44, "H": 1.458, "HR": 1.48, "RW": 1.505}[sys]  # under the joists and past the trimmer of the floor
        xr = {"C": 10.13, "H": 10.17, "HR": 10.21, "RW": 10.25}[sys]  # the highest rises first, so that none crosses another
        out_ = {"RW": 30.78, "C": 30.84, "H": 30.90, "HR": 31.09}[sys]
        xi, yi = 10.68 + dx, {"HR": 29.875, "RW": 29.875, "H": 29.84, "C": 29.84}[sys]  # in the duct, two by two in front of the stack
        pts = [(a_[0], a_[1], mz["M6"]), (a_[0], a_[1], low_), (a_[0], out_, low_), (10.655, out_, low_), (10.655, yi, low_), (xi, yi, low_)]
        pts += [(xi, yi, zl), (xr, yi, zl), (xr, yi, high_)]
        xt = b_[0] + {"C": -0.035, "RW": -0.01, "HR": 0.012, "H": 0.034}[sys]  # one behind the other into the cabinet
        pts += [(xt, yi, high_), (xt, b_[1], high_), (xt, b_[1], mz["M5"]), (*b_, mz["M5"])]

        run(sys, name, pts, od)

    for sys, od, label in (("H", "flow", "flow"), ("HR", "ret", "return"), ("C", "home", "cold"), ("RW", "home", "tank water")):
        aloft(sys, f"{label} of the back ring to M5" if sys in ("H", "HR") else "up to M5", od)

    to("C", "to M6", [mpoint("M4", "C"), (5.0, 30.75), (11.4, 30.75)], "M6", "home")
    to("RW", "to M6", [(mpoint("M4", "RW")[0] + 0.06, mpoint("M4", "RW")[1] + 0.06), (5.35, 30.73), (11.45, 30.73)], "M6", "home")

    # ---- from each manifold one pipe to each tap. Where a tap stands: riser = where the pipe comes up; h = height of the outlet
    def tap(key, k, via, riser, h, systems, od="home"):
        floor = P.U if key.endswith("above") else (fx[key]["floor"] if key in fx else g(*riser))

        m_ = MAN[k]["at"]
        reach = {"M4": 0.75, "M6": 0.45}.get(k, 0.24)
        side_ = 1 if (riser[1] > m_[1] if MAN[k]["along"] == "x" else riser[0] > m_[0]) else -1
        if k in ("M4", "M6"):
            side_ = -1 if k == "M4" else 1  # beside the ground beam below their wall
        if k == "M1":
            side_ = 1 if riser[1] > 10.9 else -1  # past the risers of the others
        dx_, dy_ = (0, reach * side_) if MAN[k]["along"] == "x" else (reach * side_, 0)
        for sys in systems:
            sh = side[sys]
            a_ = mpoint(k, sys)
            rx = riser[0] + {"C": -0.04, "H": 0.04, "RW": 0.0}[sys]
            start = [(a_[0] - sh, a_[1] - sh), (a_[0] + dx_ - sh, a_[1] + dy_ - sh)]
            ry = riser[1] + {"C": -0.032, "H": 0.032, "RW": 0.0}[sys]
            into = fx.get(key, {}).get("into")
            if into is not None:
                t = np.array((-into[1], into[0])) * {"C": -0.07, "H": 0.07, "RW": 0.0}[sys]
                rx, ry = fx[key]["x"] + t[0], fx[key]["y"] + t[1]
            pts = [*start, *[(p[0], p[1]) for p in via], (rx - sh, ry - sh)]
            if k == "M5":  # in the floor of the upper room
                z = {"C": 1.62, "H": 1.667, "RW": 1.643}[sys]
                line = [(a_[0], a_[1], mz[k]), (a_[0] + dx_, a_[1] + dy_, mz[k]), (a_[0] + dx_, a_[1] + dy_, z)]
                off = {"C": -0.035, "H": 0.015, "RW": -0.01}[sys]
                ry = riser[1] + (off if abs(riser[1] - 29.73) < 0.05 else 0)
                line += [(p[0], p[1] + off, z) for p in via] + [(rx, ry, z), (rx, ry, P.U + h)]
                if key == "Shower above":  # past the steel beam in the floor, then into the wall above it
                    wx = rx + off * 2
                    zc_ = {"C": 2.00, "H": 1.86, "RW": 1.93}[sys]

                    line = [*line[:-2], (9.1 + off, 29.642, zc_), (wx, 29.642, zc_), (wx, 29.642, P.U + h)]
                if key == "Basin above":  # the manifold stands in the same floor: straight from it, in the wall, above the steel beam
                    zc_ = {"C": 2.18, "H": 2.10, "RW": 2.14}[sys]
                    yw_ = {"C": 29.645, "H": 29.668, "RW": 29.655}[sys]
                    line = [line[0], (8.97, a_[1], mz[k]), (8.97, yw_, zc_), (rx, yw_, zc_), (rx, yw_, P.U + h)]
                run(sys, f"to {key}", line, od)
            elif k is None:  # straight from the store
                pipe(sys, f"to {key}", [*via, (rx - sh, riser[1] - sh)], od, up0=floor + 0.0, up1=floor + h)
            else:
                pipe(sys, f"to {key}", pts, od, up0=mz[k], up1=floor + h)
            if into is not None:  # the wall connection: from here the tap is drawn with the joinery
                run(sys, f"to {key}", [(rx, ry, floor + h), (rx + into[0] * 0.07, ry + into[1] * 0.07, floor + h)], od)
        HOME_RUNS.append((key, k, systems))

    B = "basin_run"
    # M1
    tap("Shower of the helper", "M1", [(4.9, 11.4), (6.1, 11.4)], (6.27, 11.0), 1.10, "CH")
    tap("Basin of the helper", "M1", [(5.46, 11.5)], (5.48, 11.12), 0.55, "CH", B)
    tap("Toilet of the helper", "M1", [(5.7, 11.4), (5.7, 12.1), (6.2, 12.1), (6.2, 12.84)], (6.62, fx["Toilet of the helper"]["y"] - 0.22), 0.20, ("RW",), B)
    tap("Laundry tub", "M1", [(5.3, 9.6), (3.65, 9.6), (3.65, 8.82)], (P.SPOTS["Laundry tub"][0] + 0.04, 8.56), 0.55, "CH")
    tap("Washing machine", "M1", [(5.3, 9.75), (4.45, 9.75), (4.45, 8.82)], (P.SPOTS["Washing machine"][0] + 0.30, 8.56), 0.70, ("C", "RW"))
    # M2
    tap("Shower of the guests", "M2", [(11.9, 19.9), (11.9, 18.5)], (11.55, 18.25), 1.10, "CH")
    tap("Basin of the guests", "M2", [(12.6, 19.2), (12.6, 17.95), (12.9, 17.95)], (12.90, 18.27), 0.55, "CH", B)
    tap("Toilet of the guests", "M2", [], (12.35, 20.0), 0.20, ("RW",), B)
    tap("Shower of the grandparents", "M2", [(11.45, 21.0), (11.45, 23.9)], (11.55, 24.2), 1.10, "CH")
    tap("Basin of the grandparents", "M2", [], (11.75, 21.72), 0.55, "CH", B)
    tap("Toilet of the grandparents", "M2", [(13.2, 21.2), (13.2, 23.9)], (12.46, 24.2), 0.20, ("RW",), B)
    # M3
    tap("Shower 1", "M3", [(4.6, 21.35), (2.40, 21.35)], (2.45, 22.0), 1.10, "CH")
    tap("Basin 1", "M3", [(2.95, 20.86), (2.95, 19.89)], (3.77, 19.80), 0.55, "CH", B)
    tap("Toilet 1", "M3", [(4.1, 20.88)], (3.77, fx["Toilet 1"]["y"] + 0.36), 0.20, ("RW",), B)
    tap("Shower 2", "M3", [], (5.12, 19.5), 1.10, "CH")
    tap("Basin 2", "M3", [(4.2, 21.3)], (3.77, 21.60), 0.55, "CH", B)
    tap("Toilet 2", "M3", [(4.7, 20.70), (4.25, 20.70)], (3.77, 20.62), 0.20, ("RW",), B)
    if "Sink of the small kitchen" in fx:
        tap("Sink of the small kitchen", "M3", [(4.4, 20.2)], (4.20, 19.20), 0.55, "CH")  # inside the cupboard of the sink, clear of its side
    # M4
    tap("Shower of the parents", "M4", [(2.7, 30.85)], (2.70, 31.6), 1.10, "CH")
    tap("Basin of the parents", "M4", [(5.3, 30.85)], (5.3, 31.6), 0.55, "CH", B)
    tap("Toilet of the parents", "M4", [(3.93, 30.85)], (3.93, 31.6), 0.20, ("RW",), B)
    tap("Toilet of the WC", "M4", [(3.4, 30.85)], (3.40, 31.6), 0.20, ("RW",), B)
    tap("Basin of the WC", "M4", [(4.65, 30.85)], (4.65, 31.6), 0.55, "CH", B)
    tap("Sink of the second kitchen", "M4", [(4.6, 30.0), (3.4, 28.4)], (2.32, P.SPOTS["Sink of the second kitchen"][1] + 0.18), 0.55, "CH")
    tap(
        "Dishwasher of the second kitchen",
        "M4",
        [(4.7, 29.9), (4.7, 28.6), (3.0, 28.45)],
        (2.32, P.SPOTS["Dishwasher of the second kitchen"][1] + 0.14),
        0.45,
        ("C",),
    )
    tap("Sink of the kitchen", "M4", [(5.4, 30.4), (9.05, 30.35), (9.05, 29.76)], (P.SPOTS["Sink of the kitchen"][0] + 0.04, 29.76), 0.55, "CH")
    tap("Dishwasher of the kitchen", "M4", [(5.4, 30.55), (9.7, 30.5)], (P.SPOTS["Dishwasher of the kitchen"][0] + 0.04, 29.76), 0.45, ("C",))
    lo, hi = span("Tall cupboards")
    f3 = (P.SPOTS["Fridge of the kitchen"][0] - 0.25, P.SPOTS["Fridge of the kitchen"][1])
    tap("Fridge of the kitchen", "M4", [(5.4, 30.9), (6.85, 30.95), (6.85, 31.6)], f3, 0.30, ("C",), B)
    tap("Sink of the cooking place outside", "M6", [(11.8, 30.65)], (P.SPOTS["Sink of the cooking place outside"][0], 30.36), 0.55, "CH")
    tap("Basin at the dining place", "M6", [(12.45, 30.95), (12.45, 29.9), (13.25, 29.9)], (13.25, 28.80), 0.635, "CH", B)
    tap("Toilet at the dining place", "M6", [(11.65, 30.65), (11.56, 29.40), (11.05, 29.40)], (10.99, 29.52), 0.20, ("RW",), B)  # in the wall behind the pan
    # the upper bath
    tap("Shower above", "M5", [(9.1, 29.73)], (10.05, 29.73), 1.10, "CH")
    tap("Basin above", "M5", [(9.1, 29.62)], (9.45, 29.62), 0.55, "CH", B)
    tap("Toilet above", "M5", [(9.1, 30.6), (10.6, 30.7)], (10.93, 30.90), 0.20, ("RW",), B)
    # outside: the hot water of the outdoor shower comes straight from the store beside it
    hb_ = (float(hb[0]), float(hb[1]))
    run(
        "H",
        "to Outdoor shower",
        [
            (hb_[0] + 0.12, hb_[1], lo_back + 0.35),
            (hb_[0] + 0.12, hb_[1], g(*hb_) - 0.26),
            (0.24, hb_[1], g(0.24, hb_[1]) - 0.26),
            (0.24, hb_[1] - 0.45, g(0.24, hb_[1] - 0.45) - 0.26),
            (0.24, 39.0, g(0.24, 39.0) - 0.26),
            (0.24, 38.42, g(0.24, 38.4) - 0.26),
            (0.24, 38.42, g(0.2, 38.4) + 1.10),
        ],
        0.016,  # a small pipe to one shower: less stands in it, so the warm water comes sooner
    )
    tap("Outdoor shower", "M4", [(5.6, 30.85), (5.18, 31.25), (5.18, 32.65), (4.6, 32.9), (3.0, 37.9), (1.1, 39.05), (0.22, 39.05)], (0.22, 38.42), 1.10, "C")
    bx("Post of the outdoor shower, spotted gum", COLD, "Cabinet", 0.155, 0.245, 38.36, 38.48, g(0.2, 38.4), g(0.2, 38.4) + 2.30)
    at("Head of the outdoor shower, brass", COLD, "Brass", 0.33, 38.42, g(0.2, 38.4) + 2.22, 0.17, 0.17, 0.03)
    at("Grate of the outdoor shower", WASTE, "Grate", 0.45, 38.40, g(0.45, 38.40) - 0.008, 0.12, 0.12, 0.012)  # over its trap, in the paving that falls to it
    wx, wy = fx["Basin at the dining place"]["x"], fx["Basin at the dining place"]["y"]
    bx("Boxed pipes of hoop pine under the basin at the dining place", COLD, "Cabinet", wx - 0.16, wx + 0.16, wy - 0.05, wy + 0.32, P.D, -0.55)
    # drinking water: a carbon block under each sink at which one fills a glass
    for key in ("Sink of the kitchen", "Sink of the second kitchen", "Sink of the small kitchen"):
        if key in fx:  # hung on the side of the sink's cupboard, inside it
            f = fx[key]
            stem = "Small kitchen of the apartment sink" if key == "Sink of the small kitchen" else "sink"
            side_ = min(
                (p for p in solids.parts if stem in p["name"] and p["name"].endswith(", side l") and p["tag"] == "09 Things"),
                key=lambda p: math.dist(extent(p)[0][:2], (f["x"], f["y"])),
                default=None,
            )
            x1 = float(extent(side_)[0][0]) if side_ else f["x"] + 0.28
            if side_ and key == "Sink of the small kitchen":  # that one is seen from its other side
                x1 = float(extent(side_)[1][0]) + 0.13
            x0, y0 = x1 - 0.13, f["y"] - 0.07
            if side_:
                slo, shi = extent(side_)
                if shi[1] - slo[1] < shi[0] - slo[0]:  # this cupboard faces along x: the panel is at its end, and x1 would be in the wall
                    x0, y0 = float(slo[0]) + 0.06, float(shi[1]) if f["y"] > shi[1] else float(slo[1]) - 0.14
            bx(f"Drinking water filter under {key}", COLD, "Cabinet", x0, x0 + 0.13, y0, y0 + 0.14, f["floor"] + 0.15, f["floor"] + 0.45)
    # hose taps, all on rain water
    for name, way, riser in (
        ("front", [(X, 7.0), (1.6, 7.0)], (1.60, 8.25)),
        ("garden", [(X, 33.0), (0.4, 36.0), (0.3, 41.0), (0.3, 41.4), (0.3, 41.5)], (0.20, 41.65)),
    ):
        line = pipe("RW", f"to the hose tap, {name}", [*way, riser], "home", up1=g(*riser) + 0.55)
        TAP_LINES[name] = line
        at(f"Hose tap, {name} (rain water, not for drinking)", COLD, "Brass", line[-1][0], line[-1][1], line[-1][2] + 0.02, 0.07, 0.07, 0.07)
    return mz


# ====================================================================== the stream and the pond
def pond_floor(x, y):
    """The level of the pond's floor at a place of the plan"""
    shape, deep = P.stream(*P.POOLS[-1][:2]), 0.0
    for inset, down in P.depths(len(P.POOLS) - 1):
        if (shape.buffer(-inset) if inset else shape).contains(Point(x, y)):
            deep = down
    return P.POOLS[-1][2] - deep


def lowest_places():
    """One place in each half of the pond (split across its length) where its floor is lowest: there the dirt collects"""
    shape = P.stream(*P.POOLS[-1][:2])
    x0, y0, x1, y1 = shape.bounds
    out = []
    for half in (box(x0, y0, x1, (y0 + y1) / 2), box(x0, (y0 + y1) / 2, x1, y1)):
        for inset, down in reversed(P.depths(len(P.POOLS) - 1)):
            patch = (shape.buffer(-inset) if inset else shape).intersection(half)
            if patch.area > 0.15:  # room for the dome and a hand around it
                patch = max(getattr(patch.buffer(-0.08), "geoms", [patch.buffer(-0.08)]), key=lambda q: q.area)
                q = patch.representative_point()
                out.append((round(q.x, 2), round(q.y, 2), P.POOLS[-1][2] - down))
                break
    return out


def pond(g):
    low = P.POOLS[-1][2]  # the water of the pond
    clo, chi = span("Room of the pond, floor")
    floor = float(chi[2])
    part = {n: span(n) for n in ("Drum filter", "Biofilter", "Pump of the stream", "Pump of the pond", "Lamp against algae", "Air pump, on a battery")}
    c = {n: (lo + hi) / 2 for n, (lo, hi) in part.items()}
    drums = c["Drum filter"]
    # two bottom drains, each at the lowest place of its half, laid before the liner, each with its own pipe and valve
    for k, (x, y, bed) in enumerate(lowest_places(), 1):
        at(f"Bottom drain of the pond {k}, with a dome", STREAM, "Grate", x, y, bed + 0.03, 0.30, 0.30, 0.08)
        deep_ = P.POOLS[-1][2] - P.DEEP_POND - 0.34  # both runs at one level, under the lowest floor
        way = [
            (x, y, bed - 0.02),
            (x, y, deep_),
            (16.55, y if k == 1 else y - 0.6, deep_),
            (16.35, 40.35 + 0.25 * k, deep_),
            (14.0 + 0.2 * k, 40.35 + 0.25 * k, floor + 0.18),
            (drums[0], drums[1], low - 0.30),
        ]
        run("ST", f"bottom drain {k} to the drum filter", way, "pond")
        vx = P.SPINDLES[k - 1][0]  # beside the plinth and above the floor: it can be reached, turned and taken out
        at(
            f"Valve of bottom drain {k}",
            STREAM,
            "Brass",
            vx,
            40.35 + 0.25 * k,
            float(np.interp(vx, [14.0 + 0.2 * k, 16.35], [floor + 0.18, deep_])),
            0.18,
            0.18,
            0.2,
        )
    for k, (x, y) in enumerate(P.SPINDLES, 1):  # a spindle up to a small lid in the deck
        top_ = P.D - P.LIP
        z_ = float(np.interp(x, [14.0 + 0.2 * k, 16.35], [floor + 0.18, low - P.DEEP_POND - 0.34])) + 0.09
        bx(f"Spindle of the valve of bottom drain {k}, turned from above", STREAM, "Brass", x - 0.015, x + 0.015, y - 0.015, y + 0.015, z_, top_ - 0.03)
        bx(f"Lid over the spindle of bottom drain {k}", STREAM, "Timber", x - 0.08, x + 0.08, y - 0.08, y + 0.08, top_ - 0.03, top_)
    sx, sy = P.SKIMMER
    # in the bank and not in the water: a mouth under the stone of the bank takes the surface water, the basket stands behind it in a shaft in
    # the planted bed, and whoever empties it kneels on the deck and lifts the lid
    edge, lid_ = 17.002, P.BANK_BED  # the water's edge; the top of the soil of the bed
    x0, x1, y0, y1, zb, top = sx - 0.13, sx + 0.155, sy - 0.14, sy + 0.14, low - 0.26, lid_ - 0.03
    ring_ = lambda t, z: [(x0 + t, y0 + t, z), (x1 - t, y0 + t, z), (x1 - t, y1 - t, z), (x0 + t, y1 - t, z)]
    solids.prism(
        "Home",
        "Skimmer of the pond, with a basket",
        STREAM,
        "Dark metal",
        ring_(0.0, zb + 0.008),
        (0.0, 0.0, top - zb - 0.008),
        [ring_(0.008, zb + 0.008)],
    )
    bx("Skimmer of the pond, floor of the shaft", STREAM, "Dark metal", x0, x1, y0, y1, zb, zb + 0.008)
    bx("Skimmer of the pond, mouth under the bank stone", STREAM, "Dark metal", x1, edge, y0, y1, low - 0.06, low + 0.028)
    # the basket hangs below the mouth; its rod ends in a grip just under the lid, so that nobody reaches farther down than an arm
    bx("Skimmer of the pond, basket", STREAM, "Grate", x0 + 0.03, x1 - 0.03, sy - 0.09, sy + 0.09, zb + 0.008, low - 0.07)
    grip = top - 0.055
    tee = [(sx - 0.006, low - 0.07), (sx + 0.006, low - 0.07), (sx + 0.006, grip), (sx + 0.06, grip)]
    tee += [(sx + 0.06, grip + 0.014), (sx - 0.06, grip + 0.014), (sx - 0.06, grip), (sx - 0.006, grip)]
    solids.prism("Home", "Skimmer of the pond, rod and grip of the basket", STREAM, "Stainless", [(x, sy - 0.006, z) for x, z in tee], (0.0, 0.012, 0.0))
    bx("Skimmer of the pond, lid in the bed", STREAM, "Stone channel", sx - 0.14, sx + 0.155, sy - 0.15, sy + 0.15, lid_ - 0.03, lid_ + 0.004)
    zd = float(part["Drum filter"][0][2]) + 0.14
    zb = float(part["Biofilter"][0][2]) + 0.14
    run(
        "ST",
        "skimmer to the drum filter",
        [(sx - 0.13, sy, low - 0.20), (16.3, 41.2, low - 0.30), (drums[0], drums[1] + 0.2, low - 0.30), (drums[0], drums[1], zd)],
        "pond",
    )
    # drum filter, moving bed, two pumps that stand dry
    bio = c["Biofilter"]
    between = (float(span("Drum filter")[1][0] + span("Biofilter")[0][0]) / 2, drums[1], (zd + zb) / 2)  # the short bend that one sees between the two
    run("ST", "drum filter to the biofilter", [(drums[0], drums[1], zd), between, (bio[0], bio[1], zb)], "pond")
    s, q = c["Pump of the stream"], c["Pump of the pond"]
    run("ST", "biofilter to the two pumps", [(bio[0], bio[1], zb), (bio[0], 40.55, zb), (q[0], 40.55, zb)], "pond")
    for name, m in (("stream", s), ("pond", q)):
        run("ST", f"suction of the pump of the {name}", [(m[0], 40.55, zb), (m[0], m[1], m[2])], "pond")
        at(f"Valve before the pump of the {name}", STREAM, "Brass", m[0], 40.45, float(np.interp(40.45, [m[1], 40.55], [m[2], zb])), 0.14, 0.10, 0.16)
        at(f"Check valve and union behind the pump of the {name}", STREAM, "Brass", m[0], m[1], float(m[2]) + 0.25, 0.14, 0.14, 0.12)
    uv = c["Lamp against algae"]
    top = float(uv[2])
    run("ST", "pumps to the lamp", [(s[0], s[1], s[2]), (s[0], s[1], top), (uv[0], uv[1], top)], "pond")
    run("ST", "pump of the pond to the lamp", [(q[0], q[1], q[2]), (q[0], q[1], top), (uv[0], uv[1], top)], "pond")
    run(
        "ST",
        "way round the lamp",
        [(uv[0] - 0.5, uv[1], top), (uv[0] - 0.5, uv[1] + 0.22, top), (uv[0] + 0.45, uv[1] + 0.22, top), (uv[0] + 0.45, uv[1], top)],
        "jet",
    )
    run("ST", "behind the lamp", [(uv[0] - 0.5, uv[1], top), (uv[0] + 0.45, uv[1], top)], "pond")
    # the way up to the spring: beside the stream, falling with nothing, emptied into the pond when the pump stops is prevented by the check valve
    deep = lambda x, y: min(-0.62, g(x, y) - 0.50) if y < 33.0 else low - 0.56  # under the stones of the stream
    path = [(16.75, 40.2), (16.75, 34.0), (19.43, 33.6), (19.43, 28.0), (19.43, 24.1), (19.43, 17.3), (19.43, 13.3), (19.43, 7.5), (19.43, 3.0), (17.9, 2.55)]
    pts = [(float(uv[0] + 0.45), float(uv[1]), top), (16.16, float(uv[1]), -1.75), (16.16, float(uv[1]), -2.62), (16.75, 40.2, low - 0.56)]
    for a, b in zip(path, path[1:]):
        n = max(1, math.ceil(math.dist(a, b) / 1.0))
        for k in range(1, n + 1):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            pts.append((x, y, deep(x, y)))
    pts.append((17.9, 2.55, P.POOLS[0][2] + 0.08))
    pts.append((centre_x(3.2), 2.95, P.POOLS[0][2] + 0.08))
    run("ST", "up to the spring", pts, "pond")
    at(
        "Mouth of the spring between the stones, above its water so that nothing runs back",
        STREAM,
        "Stone channel",
        centre_x(3.2),
        3.05,
        P.POOLS[0][2] + 0.05,
        0.30,
        0.20,
        0.06,
    )
    # a second return keeps the pond turning, and the falls go on if one pump stops
    # inside the room it stays beside the air line, and in the bank it passes beside the shaft of the skimmer. Its valve stands at the division
    jet = [(float(uv[0] + 0.45), float(uv[1]), top), (16.06, 40.75, low - 0.10), (16.30, 41.0, low - 0.10), (16.42, 41.48, low - 0.10)]
    run("ST", "jet into the pond", [*jet, (17.0, 41.48, low - 0.20), (17.6, 41.6, low - 0.20)], "jet")
    at("Valve between stream and jet", STREAM, "Brass", float(uv[0]) + 0.495, float(uv[1]), top - 0.05, 0.14, 0.14, 0.16)
    # air, on the battery
    a = c["Air pump, on a battery"]
    under_ = low - P.DEEP_POND - 0.02  # the hoses run under the floor
    for k, (x, y) in enumerate(((17.9, 39.3), (17.2, 44.2)), 1):
        z = pond_floor(x, y) + 0.02
        run(
            "AIR",
            f"to diffuser {k}",
            [
                (a[0], a[1], a[2]),
                (a[0], a[1], -1.55),
                (16.1, 40.8 + 0.1 * k, -1.55),
                (16.1, 40.8 + 0.1 * k, -2.55),
                (16.6, 40.8 + 0.1 * k, under_),
                (x, y, under_),
                (x, y, z),
            ],
            "air",
        )
        at(f"Air diffuser of the pond {k}", STREAM, "Grate", x, y, z + 0.03, 0.24, 0.24, 0.05)
    run(
        "AIR",
        "to the refuge of the small fish",
        [
            (a[0], a[1], a[2]),
            (a[0], a[1], -1.50),
            (16.12, a[1], -1.50),
            (16.12, 40.6, -2.75),
            (16.70, 39.7, -2.66),
            (16.70, 34.0, -2.75),  # in the trench of the way up to the spring, past the posts of the trail
            (19.37, 33.6, min(-0.75, g(19.37, 33.6) - 0.50)),
            *[(19.37, y, min(-0.75, g(19.37, y) - 0.50)) for y in np.arange(33.0, 7.9, -1.0)],
            (18.7, 6.0, P.POOLS[0][2] - 0.45),
        ],
        "air",
    )
    at("Air diffuser of the refuge in the upper pool", STREAM, "Grate", 18.7, 6.0, P.POOLS[0][2] - 0.42, 0.16, 0.16, 0.04)
    bx(
        "Screen of stones before the refuge: small fish pass, the large ones do not",
        STREAM,
        "Stone channel",
        18.35,
        19.05,
        6.55,
        6.65,
        P.POOLS[0][2] - 0.45,
        P.POOLS[0][2] - 0.05,
    )
    # top-up through an air gap, from the rain water and behind it the mains
    z_gap = low + 0.20
    run(
        "RW",
        "top-up of the pond",
        [(0.62 - 0.06, 33.0, g(0.62, 33.0) - 0.47), (0.62, 39.95, -2.1), (13.3, 39.95, -2.1), (13.62, 41.2, -2.1), (13.62, 41.2, z_gap)],
        "home",
    )
    at("Float valve of the top-up of the pond: air gap above the water", STREAM, "Brass", 13.62, 41.2, z_gap - 0.025, 0.08, 0.08, 0.05)
    at("Cup of the top-up, falls into the chamber of the drum filter", STREAM, "Grate", 13.62, 41.2, low - 0.02, 0.14, 0.14, 0.08)
    run("ST", "from the cup of the top-up", [(13.62, 41.2, low - 0.02), (drums[0], drums[1], zd)], "jet")
    # sump of the room, its pump into the sludge line
    at("Sump pump of the room of the pond", STREAM, "Pump", 13.75, 40.9, floor + 0.2, 0.22, 0.22, 0.34)
    at("Alarm float of the room of the pond", STREAM, "Cabinet", 13.62, 40.76, floor + 0.3, 0.07, 0.07, 0.12)
    run("VT", "air of the room of the pond", [(13.6, 39.66, -1.9), (13.6, 39.66, -1.55), (13.25, 39.66, -1.55), (13.25, 39.66, P.D - 0.015)], "main")
    at("Grille of the air pipe of the pond room, in the terrace", STREAM, "Grate", 13.25, 39.66, P.D - 0.01, 0.16, 0.16, 0.012)
    # The pond spills over a stone lip under four flat stones into a box, and from there in two pipes under the lawn and through
    # the low wall: nobody walks in water, the lawn does not wash into the pond, and either pipe alone takes the burst.
    # What one sees is flat stones flush with the lawn, slotted 10 mm; the comb of wires that keeps fish, feet, paws and balls out
    # stands under them. The comb is long enough and the lip low enough for the burst with a third of its gaps blocked by leaves.
    lip = low + 0.02
    y0, y1 = 46.05, 46.60
    deep_ = lip - 0.40
    top = round((GROUND_AT(15.0, y1) + GROUND_AT(16.2, y1)) / 2, 3)
    under = top - 0.04
    bx("Spillway of the pond, lip", STREAM, "Stone channel", 15.0, 16.2, y0, y0 + 0.10, lip - 0.08, lip)
    bx("Spillway of the pond, floor of its box", STREAM, "Stone channel", 15.0, 16.2, y0, y1, deep_ - 0.10, deep_)
    bx("Spillway of the pond, under the lip", STREAM, "Stone channel", 15.0, 16.2, y0, y0 + 0.10, deep_, lip - 0.08)
    for k, x in enumerate((15.0, 16.12), 1):
        bx(f"Spillway of the pond, side {k}", STREAM, "Stone channel", x, x + 0.08, y0 + 0.10, y1, deep_, under)
    for k, x in enumerate((15.0, 16.188), 1):
        bx(f"Spillway of the pond, cheek {k} beside the comb", STREAM, "Stone channel", x, x + 0.012, y0, y0 + 0.10, lip, under)
    bx("Spillway of the pond, back", STREAM, "Stone channel", 15.08, 16.12, y1 - 0.08, y1, deep_, under)
    wire, inner = 0.003, 1.2 - 2 * 0.012
    n = math.ceil((inner - 0.01) / (wire + 0.01))
    gap = (inner - n * wire) / (n + 1)
    for k in range(n):
        x = 15.012 + gap + (wire + gap) * k
        bx(f"Comb of the spillway, wire {k + 1}", STREAM, "Steel", x, x + wire, y0 + 0.04, y0 + 0.043, lip, under - 0.008)
    bx("Comb of the spillway, top rail", STREAM, "Steel", 15.012, 16.188, y0 + 0.028, y0 + 0.058, under - 0.008, under)
    wide = (1.2 - 3 * 0.01) / 4  # four stones with a joint of 10 mm, each about 19 kg: one person lifts one
    slat = (wide - 3 * 0.01) / 4
    for k in range(4):
        x = 15.0 + k * (wide + 0.01)
        ring_ = lambda a, b, c, d: [(a, c, under), (b, c, under), (b, d, under), (a, d, under)]
        solids.prism(
            "Home",
            f"Grate over the overflow of the pond, stone {k + 1}",
            STREAM,
            "Rock",
            ring_(x, x + wide, y0 - 0.04, y1),
            (0.0, 0.0, top - under),
            [ring_(x + slat * j + 0.01 * (j - 1), x + slat * j + 0.01 * j, y0 + 0.08, y1 - 0.10) for j in (1, 2, 3)],
        )
    for k, x in enumerate((15.35, 15.85), 1):
        run("SW", f"overflow of the pond {k}", [(x, y1 - 0.20, deep_ + 0.085), (x, 49.45, deep_ - 0.02)], "storm")


def centre_x(y):
    return P.centre(y)


# ====================================================================== the swimming pool
def pool(g):
    a, b, c, d = P.SWIM
    w = P.SWIM_LEVEL
    bottom = P.GARDEN - P.SWIM_DEEP
    blo, bhi = span("Machines of the swimming pool, in a box")
    mx, my = (blo[0] + bhi[0]) / 2, (blo[1] + bhi[1]) / 2
    z = bottom - 0.28
    pz = blo[2] + 0.25
    # the box stands along the garden wall on the stream side: the machines in a row along it, the doors to the lawn
    if bhi[1] - blo[1] < bhi[0] - blo[0]:
        raise SystemExit("wet.py: the box of the pool machines no longer lies along the wall; draw its pipes anew")
    spot = lambda s, side=0.0: (mx - side, my + s)
    (px, py), (fx_, fy_), (cx_, cy_) = spot(-0.55), spot(0.15), spot(0.62)
    at("Pump of the pool, variable speed, self-priming, on rubber feet", POOL, "Pump", px, py, blo[2] + 0.22, 0.28, 0.50, 0.32)
    at("Cartridge filter of the pool, 10 m2", POOL, "Cabinet", fx_, fy_, blo[2] + 0.45, 0.46, 0.46, 0.78)
    at("Chlorinator of the pool and its cell", POOL, "Cabinet", cx_, cy_, blo[2] + 0.55, 0.30, 0.30, 0.40)
    # the neighbour sleeps behind the wall: the lining is on that side
    bx(
        "Lining of the box of the pool machines against noise",
        POOL,
        "Cabinet",
        bhi[0] - 0.04,
        bhi[0] - 0.01,
        blo[1] + 0.02,
        bhi[1] - 0.02,
        blo[2] + 0.05,
        bhi[2] - 0.05,
    )
    # two main drains, far apart, joined at one tee: no body can close both, and no one of them pulls alone
    drains = ((3.2, 45.65), (5.0, 45.65))
    for k, (x, y) in enumerate(drains, 1):
        at(f"Main drain of the pool {k}, cover against entrapment", POOL, "Grate", x, y, bottom + 0.012, 0.40, 0.40, 0.024)
        run("PL", f"main drain {k}", [(x, y, bottom - 0.01), (x, y, z), (4.1, y, z)], "pool_suction")
    # to the box: under the footing of the glass fence, between its piles, past the end of the pond and below its overflow
    deep_, cross = -3.05, 46.40
    suction = [
        (4.1, 45.65, z),
        (4.1, 46.10, z),
        (12.6, 46.10, z),
        (12.6, cross, deep_),
        (13.9, cross, deep_),
        (13.9, 46.75, deep_),
        (19.15, 46.75, deep_),
        (19.15, 47.0, deep_),
        (19.15, 47.0, pz - 0.05),
        (px, py, pz - 0.05),
    ]
    run("PL", "main drains to the box", suction, "pool_suction")
    at("Valve of the main drains, in the box", POOL, "Brass", 19.15, 47.0, pz - 0.05, 0.14, 0.14, 0.14)
    for k, x in enumerate((3.4, 10.0), 1):
        bx(f"Skimmer of the pool {k}", POOL, "Concrete pit", x - 0.17, x + 0.17, c - 0.22, c, w - 0.23, w + 0.035)
        lid_ = span("Coping of the swimming pool")[1][2]  # flush with the coping, in its stone: only a joint shows
        bx(f"Lid of skimmer {k}, in the stone of the coping", POOL, "Granite", x - 0.14, x + 0.14, c - 0.20, c - 0.02, lid_ - 0.035, lid_ + 0.002)
        run("PL", f"skimmer {k}", [(x, c - 0.15, w - 0.23), (x, c - 0.46, w - 0.30), (x, c - 0.46, z + 0.14)], "pool")
    lane = -3.25  # one step below the line of the main drains
    skim = [
        (3.4, c - 0.46, z + 0.14),
        (10.0, c - 0.46, z + 0.14),
        (12.6, c - 0.46, z + 0.14),
        (12.6, 46.20, lane),
        (13.9, 46.20, lane),
        (13.9, 46.95, lane),
        (19.35, 46.95, lane),
        (19.35, 47.0, lane),
        (19.35, 47.0, pz + 0.08),
        (px, py, pz + 0.08),
    ]
    run("PL", "skimmers to the box", skim, "pool_suction")
    at("Valve of the skimmers, in the box", POOL, "Brass", *skim[-2][:2], float(blo[2] + 0.12), 0.12, 0.12, 0.12)  # its own, on the rise to the pump
    run("PL", "pump to filter", [(px, py, pz), (fx_, fy_, pz + 0.45)], "pool")
    run("PL", "filter to chlorinator", [(fx_, fy_, pz + 0.10), (cx_, cy_, pz + 0.30)], "pool")
    zr = w - 0.45
    zv = float(blo[2] + 0.22)
    out_ = spot(0.80)
    ret = [
        (cx_, cy_, pz + 0.30),
        (*out_, zv),
        (*out_, deep_),
        (out_[0], d + 0.45, deep_),
        (12.1, d + 0.45, deep_),
        (12.1, d + 0.45, zr),
        (9.8, d + 0.45, zr),
        (3.0, d + 0.45, zr),
    ]
    run("PL", "back to the pool", ret, "pool")
    for k, x in enumerate((3.0, 6.4, 9.8), 1):
        run("PL", f"return {k}", [(x, d + 0.45, zr), (x, d + 0.02, zr)], "pool")
        at(f"Return inlet of the pool {k}", POOL, "Brass", x, d - 0.01, zr, 0.10, 0.04, 0.10)
    at("Valve on the pressure side, in the box", POOL, "Brass", *out_, zv, 0.12, 0.12, 0.12)
    at("Relief valve against ground water, in the floor of the pool", POOL, "Grate", 7.0, 45.65, bottom + 0.006, 0.16, 0.16, 0.012)
    # rain that lifts the water leaves by the skimmer to the back of the garden, never to the pond
    run(
        "PL",
        "overflow of the pool to the storm outlet",
        [
            (3.4, c - 0.22, w + 0.02 - 0.06),
            (3.4, c - 0.31, w - 0.045),
            (1.2, c - 0.31, -2.49),
            (0.70, 44.05, -2.53),
            (0.60, 44.2, -2.66),
        ],  # the middle of the footing beam
        "shower",
    )
    # filling: mains through an air gap, in the box
    tx, ty = spot(-0.20, 0.22)  # between the pump and the filter
    fill = [
        (0.62, 32.9, g(0.62, 32.9) - 0.40),  # from the main of the side way, beside the store, not through it
        (1.08, 33.4, -2.0),
        (1.08, 38.7, -2.32),
        (1.27, 42.4, -2.47),  # through the middle of the footing beam, beside the one that runs along
        (1.27, c - 0.6, -2.48),
        (1.4, c - 0.6, -2.90),
        (12.35, c - 0.6, -2.90),
        (12.35, 47.65, -3.15),
        (tx, 47.65, -3.15),
        (tx, ty, -3.15),
        (tx, ty, blo[2] + 0.75),
    ]
    gap = blo[2] + 0.70
    away = [(tx + 0.12, ty, blo[2] + 0.66), (tx + 0.12, ty, lane), (tx + 0.12, 46.95, lane)]
    run("C", "fill of the pool", fill, "home")
    at("Tundish of the pool fill: air gap", POOL, "Brass", tx, ty, gap, 0.10, 0.10, 0.04)
    run("PL", "from the tundish to the skimmer line", away, "shower")


# ====================================================================== the beds at the sea side
def beds(g):
    """Every bed by the pool drains to the spreader through a slotted pipe at its bottom, and is watered by drip lines of rain water. All of
    it lies behind the seat wall and under the paving: nothing comes up where a person sits"""
    end = (2.0, 48.80, -2.84)
    (lx0, lx1), (rx0, rx1) = P.SEA_BEDS
    wall = P.STEPS_END - P.SEAT_DEEP
    y = wall - 0.25
    run("SW", "drain of the bed below the terrace, left", [(lx1 - 0.1, y, -2.58), (lx0, y, -2.64), (1.0, 42.3, -2.66), (0.40, 43.0, -2.68)], "storm_small")
    run("SW", "drain of the bed along the neighbour", [(0.40, 43.0, -2.68), (0.40, 48.2, -2.735), end], "storm_small")
    run(
        "SW",
        "drain of the bed below the terrace, right",
        [(rx0 + 0.1, y, -2.58), (12.85, y, -2.62), (12.85, 42.6, -2.77), (12.85, 48.2, -2.829), (12.0, 48.80, -2.84)],  # below the footing beam
        "storm_small",
    )
    # drip lines 40 mm under the top of the soil, from the line of the garden tap through one valve with a timer
    tee = tuple(min(TAP_LINES["garden"], key=lambda p: math.dist(p[:2], (0.27, 41.37))))  # a point of that line
    low, high = P.GARDEN - 0.07, P.GARDEN + P.BED_SOIL - 0.05
    valve = (0.35, 41.55, -2.50)
    run("RW", "to the valve of the beds", [tee, valve], 0.025)
    at("Irrigation valve of the beds, with its timer, in a box", COLD, "Brass", *valve, 0.14, 0.14, 0.10)
    cover("Cover of the irrigation valve", COLD, 0.24, 0.46, 41.44, 41.66, 0.012)
    run(
        "RW",
        "drip along the neighbour",
        [valve, (0.92, 41.55, low), (0.92, 42.715, low), (0.70, 42.715, low), (0.70, 43.20, low), (0.30, 43.20, low), (0.30, 48.45, low)],
        0.02,
    )
    run(
        "RW",
        "drip at the end of the garden",
        [(0.30, 48.45, low), (0.60, 48.45, -2.48), (1.30, 48.45, -2.48), (1.50, 48.45, low), (P.TURN_X - 0.3, 48.45, low)],
        0.02,
    )
    run(
        "RW",
        "drip below the terrace, left",
        [valve, (0.45, 41.55, -2.45), (lx0 + 0.15, 41.45, -2.45), (lx0 + 0.15, 41.45, high), (lx1 - 0.15, 41.45, high)],
        0.02,
    )
    under = P.GARDEN - 0.25
    run(
        "RW",
        "drip below the terrace, right",
        [(lx1 - 0.15, 41.45, high), (lx1 - 0.15, 41.45, under), (rx0 + 0.15, 41.45, under), (rx0 + 0.15, 41.45, high), (rx1 - 0.15, 41.45, high)],
        0.02,
    )


# ====================================================================== sleeves
TOUCH, ON = 0.002, 1e-6  # m: a pipe this near a member gets a sleeve; a place this near a face lies on it


def sleeves():
    """A sleeve one size up wherever a pipe passes a slab, a beam, the shell of a pool, a plate, a joist or a wall of stone: it takes the
    movement, and it tells the builder to leave the opening before the concrete is poured. A thin supply pipe lies in its own sleeve pipe,
    which is that opening: 8 mm wider than the pipe"""
    members = []
    for p in solids.parts:
        n = p["name"]
        stone = p["tag"] == "03 Walls" and p["material"] == "Stone"
        if stone or n.startswith(
            (
                "Low wall",
                "Ground beam",
                "Suspended slab",
                "Concrete shell",
                "Base under",
                "Bond beam",
                "Top plate",
                "Floor joist",
                "Swimming pool, shell",
                "Footing beam",
            )
        ):
            lo, hi = extent(p)
            o = np.array(p["outline"], float)
            v = np.array(p["vec"], float)
            nrm = sum(np.cross(o[i], o[(i + 1) % len(o)]) for i in range(len(o)))
            nrm = nrm / (np.linalg.norm(nrm) or 1)
            drop = int(np.argmax(np.abs(nrm)))
            keep = [k for k in range(3) if k != drop]
            poly = Polygon(o[:, keep], [np.array(h, float)[:, keep] for h in p["holes"]])
            members.append((lo, hi, o[0], v, nrm, keep, {slack: poly.buffer(slack) for slack in (TOUCH, ON)}, n))

    def inside(m, q, slack):
        """Whether the point lies in the member, or no farther from it than the slack"""
        lo, hi, o0, v, nrm, keep, polys_, _ = m
        d = float(v @ nrm)
        if abs(d) < 1e-9:
            return False
        t = float((q - o0) @ nrm) / d
        return -slack / abs(d) <= t <= 1 + slack / abs(d) and polys_[slack].contains(Point(*(q - v * t)[keep]))

    def face(out, in_, here):
        """Between a place outside and one inside, the face itself, found by halving"""
        for _ in range(40):
            mid = (out + in_) / 2
            out, in_ = (out, mid) if here(mid) else (mid, in_)
        return in_

    n = 0
    pipes = [p for p in solids.parts if p["name"].split()[0] in SYSTEMS and p["tag"].startswith("2")]
    for q in pipes:
        o = np.array(q["outline"], float)
        a, v = o.mean(0), np.array(q["vec"], float)
        r = float(np.linalg.norm(o[0] - a))
        L = float(np.linalg.norm(v))
        for m in members:
            lo, hi = m[0], m[1]
            if np.any(np.maximum(a, a + v) < lo - TOUCH - ON) or np.any(np.minimum(a, a + v) > hi + TOUCH + ON):
                continue
            if m[7].startswith(("Top plate", "Floor joist")) and round(2 * r, 6) > 0.066:
                continue
            # the steps only find the crossing: their number comes from a rounded length, so that the last digit of a length cannot move them.
            # Each end is then narrowed to the face; only a pipe that merely touches is measured with the slack that makes it count
            steps = np.linspace(0, 1, max(2, int(round(L / 0.01, 6)) + 1))
            for slack in (ON, TOUCH):

                def here(t):
                    return inside(m, a + v * t, slack)

                got = [k for k, t in enumerate(steps) if here(t)]
                if got:
                    break
            if not got:
                continue
            first, last = got[0], got[-1]
            t0 = face(steps[first - 1], steps[first], here) if first else 0.0
            t1 = face(steps[last + 1], steps[last], here) if last + 1 < len(steps) else 1.0
            if round(float(t1 - t0) * L, 6) > 0.75:
                continue  # it runs inside the wall or the beam: no sleeve helps, the check says so
            d = v / L
            out_ = 0.0 if abs(d[2]) > 0.9 else 0.03  # an upright one ends flush: nothing stands proud of a floor
            start, end = a + v * t0 - d * out_, a + v * t1 + d * out_
            if round(float(np.linalg.norm(end - start)), 6) < 0.012:
                continue  # it only touches the face
            n += 1
            solids.prism(
                "Home",
                f"Sleeve {n} for {q['name']} through {m[7]}",
                q["tag"],
                "Pipe vent",
                ring(start, end, r + (0.004 if q["name"].split()[0] in ("C", "H", "HR", "RW") and r < 0.017 else 0.014)),
                tuple(float(x) for x in end - start),
                [ring(start, end, r + 0.002)],
            )


def build(use="adults"):
    _count.clear()
    bodies()
    BOXES.clear()
    HOME_RUNS.clear()
    global GROUND_AT
    g = GROUND_AT = Ground()
    fx = fixtures(g)
    storm(g)
    waste(g, fx)
    supplies(g, fx)
    pond(g)
    pool(g)
    beds(g)
    sleeves()
