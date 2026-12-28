"""Tests Rev C on the saved .skp: collisions, the earthquake gap, sleeves through tie beams, water that runs away from the
house, and that every device hangs on something and every room is served. Exceptions are listed here, nowhere else.

usage: python house_checks.py twin-house.skp        or the .json model
"""

import math, re, sys
from collections import defaultdict
import numpy as np, trimesh
import read_model as skpread, services as mep, doors
from project import PLOT
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union

S, open_edges, model, _ = skpread.load(sys.argv[1])
fails = []


def check(what, bad):
    bad = list(bad)
    print("PASS" if not bad else "FAIL", what)
    [print("       ", b) for b in bad[:46]]
    len(bad) > 46 and print("        ...", len(bad))
    fails.extend(bad)


base = lambda n: re.sub(r"( render \d+)?( \d+)?$", "", n)
tag = lambda s: s[2]
A = [s for s in S if s[0].startswith("Unit A")]
B = [s for s in S if s[0].startswith("Unit B")]
check(f"{len(S)} solids, every edge joins two faces, every solid closed", open_edges + [s[1] for s in S if not s[3].is_watertight or s[3].volume <= 0])


def folded(m):
    """Does the surface turn back on itself along an edge? Such a skin has no thickness, yet its edges all close."""
    a = m.face_adjacency
    big = (m.area_faces > 1e-6)[a].all(axis=1)
    return bool((m.face_adjacency_angles[big] > np.pi - 1e-3).any())


check("no solid has a skin without thickness", sorted({f"{s[0]} | {s[1]}" for s in S if folded(s[3])}))

# ---- the border and the gap
out = lambda s, lo, hi: s[3].bounds[0][0] < lo - 1e-4 or s[3].bounds[1][0] > hi + 1e-4
check("nothing of one unit crosses the border or its side line", [s[1] for s in A if out(s, 0, 6)] + [s[1] for s in B if out(s, 6, 12)])
MOVES = ("03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "14", "40")
gapfree = lambda s: tag(s)[:2] in MOVES and not s[1].startswith(("Footing", "Yard"))
check(
    "all that moves in an earthquake keeps 75 mm to both lines",
    [s[1] for s in A if gapfree(s) and out(s, 0.075, 5.925)] + [s[1] for s in B if gapfree(s) and out(s, 6.075, 11.925)],
)

# ---- the seam: covered from side to side where people are, yet free to slide. Relative movement = both units' roof movement
MOVE = 0.15
SP = {s[1]: s[3].bounds for s in S if s[0].startswith("Seam")}
bad = []
for n, b in SP.items():
    if b[0][0] > 5.925 - 0.04 or b[1][0] < 6.075 + 0.04:
        bad.append(f"{n} does not lap both sides: x {b[0][0]:.3f}..{b[1][0]:.3f}")
    for s in B:  # when the right unit moves 150 mm towards the left one, does it push the panel?
        if tag(s)[:2] in ("15", "16", "17", "18", "19", "38"):
            continue
        lo, hi = s[3].bounds
        hit = (np.minimum(hi - [MOVE, 0, 0], b[1]) - np.maximum(lo - [MOVE, 0, 0], b[0]) > 0.002).all()
        if hit and not (np.minimum(hi, b[1]) - np.maximum(lo, b[0]) > 0.002).all():
            x = trimesh.boolean.intersection([s[3].copy().apply_translation([-MOVE, 0, 0]), trimesh.creation.box(bounds=b)], engine="manifold")
            if x.volume > 1e-6:
                bad.append(f"{n}: pushed by {s[1]}")
for z, y0, y1, what in ((0.20, 5.62, 8.07, "living room floor"), (3.30, 7.18, 8.02, "upper hallway floor")):
    for y in np.linspace(y0, y1, 9):
        for x in np.linspace(5.80, 6.20, 21):
            if not any(b[0][0] <= x <= b[1][0] and b[0][1] <= y <= b[1][1] and abs(b[1][2] - z) < 0.002 for b in SP.values()) and 5.9245 < x < 6.0755:
                bad.append(f"open slot in the {what} at {x:.2f}, {y:.2f}")
check(f"{len(SP)} panels hide the seam, level with the floor, and let the units move 150 mm towards each other", bad)

# ---- collisions
PIPE = ("30", "31", "32")
pipe = lambda s: "#" in s[1]
pname = lambda s: s[1].split(" #")[0]
SYS = {p["name"]: p for p in mep.PIPES}
fam = lambda s: {"vent": "soil", "waste": "soil", "hot": "cold", "cond": "ac"}.get(SYS[pname(s)]["sys"], SYS[pname(s)]["sys"])
WALLTAG = ("04", "07")


def dist(p, a, b):
    """Distance of two segments' points sampled every 10 mm: enough to see whether one pipe starts on another."""
    a, b = np.array(a, float), np.array(b, float)
    t = np.clip(np.dot(np.array(p) - a, b - a) / max(np.dot(b - a, b - a), 1e-9), 0, 1)
    return float(np.linalg.norm(np.array(p) - a - t * (b - a)))


on = lambda p, q: min(dist(p, a, b) for a, b in zip(q["pts"], q["pts"][1:]))
# a pipe may join another where one END of it lies on the other, and both carry the same water
FLOW = {"vent": "soil", "waste": "soil", "hot": "cold"}
flow = lambda q: FLOW.get(q["sys"], q["sys"])
JOIN = {
    frozenset((p["name"], q["name"]))
    for p in mep.PIPES
    for q in mep.PIPES
    if p is not q and flow(p) == flow(q) and flow(p) not in ("duct", "ac", "air", "cond", "spout") and min(on(p["pts"][0], q), on(p["pts"][-1], q)) < 0.06
}
F2_ = mep.F2
SOIL = lambda s: tag(s)[:2] == "02"


def allowed(a, b):
    """Why two solids may share space, or None."""
    for x, y in ((a, b), (b, a)):
        if (
            pipe(x)
            and pipe(y)
            and x[0] == y[0]
            and SYS[pname(x)]["sys"] == "cond"
            and SYS[pname(y)]["sys"] == "storm"
            and on(SYS[pname(x)]["pts"][-1], SYS[pname(y)]) < 0.05
        ):
            return "into the drain"
    for x, y in ((a, b), (b, a)):
        if x[1].startswith("Car ") and y[1].startswith("Car "):
            return "car"
        if x[1].startswith("Stair handrail") and y[1].startswith("Stair handrail"):
            return "welded"
        if pipe(x) and pipe(y) and SYS[pname(x)]["sys"] == "cond" and SYS[pname(y)]["sys"] == "storm" and on(SYS[pname(x)]["pts"][-1], SYS[pname(y)]) < 0.05:
            return "into the drain"
        if pipe(x):
            if pipe(y) and x[0] == y[0]:
                if pname(x) == pname(y):
                    return "bend"
                if frozenset((pname(x), pname(y))) in JOIN:
                    return "junction"
                return None
            if SOIL(y):
                return "in the ground or floor"
            if y[1].startswith("Tie beam"):
                return "sleeve" if x[3].bounds[1][2] < 0.05 else None
            if fam(x) == "cold" and (
                base(y[1]) in ("Upper floor finish", "Back wall", "Floor slab", "Infill of the future back door")
                or y[1].startswith(("Wall, stair to bath", "Upper wall, bath to hallway"))
            ):
                return "chased in"
            if fam(x) in ("cold", "ac", "duct", "air") and tag(y)[:2] in WALLTAG and "eam" not in y[1] and "olumn" not in y[1]:
                return "chased in"
            if fam(x) == "air" and y[1].startswith(("Range hood", "EF")):
                return "connection"
            if fam(x) == "storm" and "balcony channel" in y[1]:
                return "outlet"
            if SYS[pname(x)]["sys"] == "spout" and y[1].startswith(("Water tank", "Yard paving")):
                return "connection"
            if y[1].startswith("WH") and fam(x) == "cold":
                return "connection"
            if fam(x) == "ac" and re.match(r"AC", y[1]):
                return "connection"
            if fam(x) == "duct" and y[1].startswith(("NET", "MDP", "KWH", "EV ")):
                return "connection"
            if fam(x) == "soil" and SYS[pname(x)]["sys"] in ("soil", "waste") and y[1].startswith(("Toilet", "Upper toilet", "Floor drain", "Washing machine")):
                return "connection"
            if SYS[pname(x)]["sys"] == "spout" and "balcony finish" in y[1]:
                return "spout mouth"
            if y[1].startswith(("Kitchen cabinets", "Kitchen worktop")) and "bak dapur" in x[1]:
                return "inside the cabinet"
            if y[1].startswith("Septic") and fam(x) == "soil":
                return "connection"
            if SYS[pname(x)]["sys"] in ("cond", "ac") and "balcony finish" in y[1]:
                return "sealed collar"
            if y[1].startswith(("Jet washer", "Grease trap", "Rodding cover")):
                return "connection"
            if y[1].startswith(("Water meter", "Water tank", "Booster pump", "WH")) and fam(x) == "cold":
                return "connection"
            if y[1].startswith(("Hood", "Range hood")) and fam(x) == "air":
                return "connection"
            if y[1].startswith("Gutter") and fam(x) == "storm":
                return "outlet"
            if y[1].startswith("Yard channel") and fam(x) == "storm":
                return "outlet"
        if tag(x)[:2] in ("33", "41") and SOIL(y):
            return "buried"
        if x[1].startswith("Yard wall column") and SOIL(y):
            return "buried"
    return None


L = np.array([s[3].bounds[0] for s in S])
Hh = np.array([s[3].bounds[1] for s in S])
sleeves = []
reasons = defaultdict(int)
ordinary = [s[0].startswith("Unit B") and tag(s)[:2] not in ("12", "14", "15", "16", "17", "18", "19") for s in S]


def collide(idx):
    bad = []
    I = np.array(idx)
    for a, i in enumerate(I):
        J = I[a + 1 :]
        J = J[((L[J] < Hh[i] - 6e-4) & (Hh[J] > L[i] + 6e-4)).all(1)]
        for j in J:
            if ordinary[i] and ordinary[j]:
                continue  # both only the mirror image of a pair in unit A
            x = trimesh.boolean.intersection([S[i][3], S[j][3]], engine="manifold")
            if x.volume <= 2e-7:
                continue
            why = allowed(S[i], S[j])
            reasons[why] += 1
            if why == "sleeve":
                sleeves.append((S[i], S[j], x.bounds))
            if why is None:
                bad.append(f"{S[i][0][:6]} {S[i][1]}  x  {S[j][1]}: {x.volume * 1e6:.1f} cm3 at {x.bounds.mean(0).round(2).tolist()}")
    return bad


today = [i for i, s in enumerate(S) if not tag(s)[:2] in ("18", "19")]
after = [i for i, s in enumerate(S) if not tag(s)[:2] in ("15", "16", "17", "42")]
one = collide(today)
check("no two solids share space, today", one)
check("no two solids share space, after the split", [q for q in collide(after) if q not in one])
print("        shared space with a reason:", dict((k, v) for k, v in reasons.items() if k))

# ---- the facade is a layer: the base building must be whole without it
base = [i for i in today if tag(S[i])[:2] not in ("40", "41", "42")]
skin_ = [i for i in today if tag(S[i])[:2] == "40"]


# ---- does everything hang together and reach the ground?
def loose(idx):
    I = np.array(idx)
    par = {i: i for i in idx}

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i

    for a, i in enumerate(I):
        J = I[a + 1 :]
        for j in J[((L[J] < Hh[i] + 1.2e-3) & (Hh[J] > L[i] - 1.2e-3)).all(1)]:
            par[f(i)] = f(j)
    g = defaultdict(list)
    [g[f(i)].append(S[i][1]) for i in idx]
    big = max(g, key=lambda k: len(g[k]))
    return [v[:4] for k, v in g.items() if k != big]


check("nothing floats, today", loose(today))
check(f"the base building stands complete with the facade layer hidden ({len(skin_)} facade pieces)", loose(base))
check("nothing floats, after the split", loose(after))

# ---- sleeves: middle third of the depth's reach, outside the hoop zones, never through a footing or column
bad = set()
for a, b, x in sleeves:
    p, t = (a, b) if pipe(a) else (b, a)
    c = x.mean(0)
    u = c[0] if t[0].startswith("Unit A") else 12 - c[0]
    dia = SYS[pname(p)]["d"]
    cols = [(q[3].bounds[0], q[3].bounds[1]) for q in A if q[1].startswith("Column")]
    along = 0 if t[1].split()[2][0] in "1234" else 1
    pos = u if along == 0 else c[1]
    line = c[1] if along == 0 else u
    d = min((max(lo[along] - pos, pos - hi[along]) for lo, hi in cols if lo[1 - along] - 0.1 < line < hi[1 - along] + 0.1), default=9)
    zc = x[:, 2].mean()
    if d < 1.0 - 1e-3 and dia > 0.05:
        bad.add(f"{pname(p)} through {t[1]}: {d:.2f} m from a column, 1.00 needed")
    if not -0.45 + 0.12 <= zc - dia / 2 or not zc + dia / 2 <= 0.05 - 0.07:
        bad.add(f"{pname(p)} through {t[1]}: at {zc:.2f}, too near the top or bottom bars")
    if dia > 0.5 / 3:
        bad.add(f"{pname(p)}: larger than a third of the beam")
check(
    f"{len({(pname(p if pipe(p) else q), (q if pipe(p) else p)[1]) for p, q, _ in sleeves})} sleeves through tie beams stand clear of columns and main bars",
    sorted(bad),
)

# ---- water
bad = []
for p in mep.PIPES:
    if p["sys"] in ("storm", "soil", "waste", "spout", "cond"):
        for a, b in zip(p["pts"], p["pts"][1:]):
            run = math.dist(a[:2], b[:2])
            if run > 0.12 and (a[2] - b[2]) / run < (0.0095 if p["sys"] != "waste" else 0.0095):
                bad.append(f"{p['name']}: fall {(a[2] - b[2]) / run:.2%}")
check("every drain falls at least 1 % the whole way", bad)


def top(s, y):
    m = s[3]
    h = m.ray.intersects_location([[m.bounds.mean(0)[0], y, 50]], [[0, 0, -1]])[0]
    return h[:, 2].max()


bad = []
for n, y0, y1, least in (
    ("Carport paving 1", 2.4, 0.1, 0.015),
    ("Carport paving 3", 4.9, 2.9, 0.015),
    ("Front garden", 2.4, 0.1, 0.015),
    ("Yard paving", 12.6, 14.4, 0.015),
    ("Back balcony finish 2", 12.55, 13.7, 0.01),
    ("Carport balcony finish 2", 4.95, 3.85, 0.01),
    ("Canopy sheet", 4.9, 0.2, 0.02),
    ("Rain canopy bedroom window roof", 2.45, 1.95, 0.02),
):
    for U in (A, B):
        s = next(q for q in U if q[1] == n)
        f = (top(s, y0) - top(s, y1)) / abs(y1 - y0)
        if f < least - 1e-4:
            bad.append(f"{n}: {f:.2%}")
P_AIR = [p for p in mep.PIPES if p["sys"] == "air"]
bad += [f"{p['name']} does not end in the open" for p in P_AIR if not (p["pts"][-1][2] > 7.5 or p["pts"][-1][1] > 12.55)]
check("ground, yard, balconies and canopies all fall away from the house", bad)


def low(s, x):
    m = s[3]
    h = m.ray.intersects_location([[x, m.bounds.mean(0)[1], -50]], [[0, 0, 1]])[0]
    return h[:, 2].min()


bad = []
for U, sg in ((A, 1), (B, -1)):
    for s in U:
        if s[1].startswith("Gutter") and " end " not in s[1]:
            (a, *_), (b, *_) = s[3].bounds
            a, b = (a + 0.01, b - 0.01) if sg > 0 else (b - 0.01, a + 0.01)
            f = (low(s, b) - low(s, a)) / abs(b - a)
            if f < 0.0049:
                bad.append(f"{s[0][:6]} {s[1]} falls {f:.2%}")
    for n, x0, x1 in (("a", 0.15, 4.35), ("b", 5.95, 4.60)):
        s = next(q for q in U if q[1] == f"Yard channel bed {n}")
        h = lambda x: s[3].ray.intersects_location([[x if sg > 0 else 12 - x, 14.55, 50]], [[0, 0, -1]])[0][:, 2].max()
        f = (h(x0) - h(x1)) / abs(x1 - x0)
        if f < 0.0095:
            bad.append(f"{s[0][:6]} channel bed {n} falls {f:.2%}")
for q in mep.DEV:  # AC water: from the lower half of the unit, always down, into a drain
    if q["kind"] != "ac":
        continue
    p = next((p for p in mep.PIPES if p["name"] == f"Kondensat {q['id']}"), None)
    box_ = next(s for s in A if s[1] == f"{q['id']} ac")[3].bounds
    if p is None:
        bad.append(f"{q['id']}: no pipe for its water")
        continue
    a, z_ = np.array(p["pts"][0]), [k[2] for k in p["pts"]]
    if (a < box_[0] - 0.02).any() or (a > box_[1] + 0.02).any() or a[2] > box_.mean(0)[2]:
        bad.append(f"{q['id']}: its water pipe does not start at the tray")
    if any(v >= u for u, v in zip(z_, z_[1:])):
        bad.append(f"{q['id']}: its water pipe rises")
    e = p["pts"][-1]
    drain_ = min(
        [on(e, k) for k in mep.PIPES if k["sys"] == "storm"]
        + [float(np.linalg.norm(np.maximum(np.maximum(s[3].bounds[0] - e, 0), np.array(e) - s[3].bounds[1]))) for s in A if "channel" in s[1]]
    )
    if drain_ > 0.06:
        bad.append(f"{q['id']}: its water ends {drain_:.2f} m from any drain")
check("gutters fall 0.5 % and the yard channel 1 % to their outlets, and every AC has a pipe for its water", bad)
road = next(s for s in S if s[1] == "Road")[3].bounds[1][2]
fl = next(s for s in A if s[1] == "Floor slab")[3].bounds[1][2]
lev = {
    "floor over road": (fl - road, 0.40),
    "floor over carport at the door": (fl - top(next(s for s in A if s[1] == "Carport paving 3"), 4.95), 0.15),
    "floor over yard": (fl - 0.10, 0.10),
    "yard over the outlet of its pipe": (0.06 - mep.PIPES[2]["pts"][-1][2], 0.25),
    "outlets over the bottom of the street drain": (min(p["pts"][-1][2] - p["d"] / 2 for p in mep.PIPES if p["pts"][-1][1] == -0.20) + 0.65, 0.15),
}
check("levels: " + ", ".join(f"{k} {v[0] * 1000:.0f} mm" for k, v in lev.items()), [k for k, (v, m) in lev.items() if v < m - 1e-4])
check("rain at 250 mm/h fills no gutter or pipe over 70 %", [r for r in mep.hydraulics() if r[2] / r[3] > 0.7])

bad = []
for n, b, need in mep.FIXTURES:  # a pipe that only passes by brings no water: one of its two ends must be here
    lo, hi = np.array(b[::2]), np.array(b[1::2])
    far = lambda q: float(np.linalg.norm(np.maximum(np.maximum(lo - q, 0), np.array(q) - hi)))
    for sy in need:
        d = min((far(e) for p in mep.PIPES if p["sys"] == sy for e in (p["pts"][0], p["pts"][-1])), default=9)
        if n.startswith("Pemanas") and sy == "hot":
            d = min(d, min(far(q) for p in mep.PIPES if p["sys"] == "hot" for q in p["pts"]))
        if d > 0.10:
            bad.append(f"{n}: no {sy} pipe ends there; the nearest end is {d:.2f} m away")
trap = next(s for s in A if s[1] == "Grease trap")[3].bounds
inn, out__ = next(p for p in mep.PIPES if p["name"] == "Bekas bak dapur"), next(p for p in mep.PIPES if p["name"] == "Keluar perangkap lemak")
ins = lambda q: (np.array(q) > trap[0] - 0.02).all() and (np.array(q) < trap[1] + 0.04).all()
if (
    not (ins(inn["pts"][-1]) and ins(out__["pts"][0]) and not ins(out__["pts"][-1]))
    or min(on(inn["pts"][-1], q) for q in mep.PIPES if q["sys"] in ("waste", "soil") and q is not inn) < 0.10
):
    bad.append("the sink water does not go in at one side of the grease trap and out at the other")
# from each fixture's water, back to the meter; from each drain, on to the septic unit
net = {p["name"]: p for p in mep.PIPES}


def reach(start, kinds):
    got, todo = {start}, [start]
    while todo:
        a = todo.pop()
        for b in net:
            if b not in got and net[b]["sys"] in kinds and frozenset((a, b)) in JOIN:
                got.add(b)
                todo.append(b)
    return got


w = reach("Air bersih rumah", ("cold",))
s_ = reach("Air kotor utama", ("soil", "waste", "vent"))
f_ = {"Air bersih dari meter", "Keran taman depan"}
bad += [f"{n}: not connected to the pump" for n, p in net.items() if p["sys"] == "cold" and n not in w | f_] + [
    f"{n}: does not reach the septic unit" for n, p in net.items() if p["sys"] in ("soil", "waste") and n not in s_ | {"Buangan septik", "Bekas bak dapur"}
]
check(f"all {len(mep.FIXTURES)} fixtures get their water and drain, and every pipe leads back to the pump or on to the septic unit", bad)
# ---- doors. The leaf is swept from shut to 90 degrees through everything that stands in the house, today and after the split
bad = []
STATES = (("t", "today", ("18", "19")), ("s", "after the split", ("15", "16", "17")))
for d in doors.DOORS:
    own = d["name"]
    fx, z0, z1 = doors.sweep(d), d["z"] + 0.02, d["z"] + d["lh"]
    for U, u, mir in ((A, "A", False), (B, "B", True)):
        for st, when, off in STATES:
            if u + st not in d["use"]:
                continue
            P_ = [(12 - x, y) for x, y in fx.exterior.coords[:-1]] if mir else list(fx.exterior.coords[:-1])
            wedge = trimesh.creation.extrude_polygon(Polygon(P_), z1 - z0)
            wedge.apply_translation([0, 0, z0])
            lo, hi = wedge.bounds
            for q in S:
                if (q[0] == U[0][0] and q[1].startswith(own)) or tag(q)[:2] == "38" or tag(q)[:2] in off or q[1].endswith("swing"):
                    continue
                if (q[3].bounds[0] < hi - 0.001).all() and (q[3].bounds[1] > lo + 0.001).all():
                    x = trimesh.boolean.intersection([q[3], wedge], engine="manifold")
                    if x.volume > 2e-6:
                        bad.append(f"{U[0][0][:6]} {own}, {when}: hits {q[1]} ({x.volume * 1000:.2f} l at {x.bounds.mean(0).round(2).tolist()})")
for i, a in enumerate(doors.DOORS):
    for b in doors.DOORS[i + 1 :]:
        if not a["use"] & b["use"]:
            continue
        if abs(a["z"] - b["z"]) < 0.1 and doors.sweep(a).intersection(doors.sweep(b)).area > 1e-4:
            bad.append(f"{a['name']} and {b['name']} swing into each other")
        for p, q in ((a, b), (b, a)):  # a leaf left open must not close off another doorway
            o = q["o"]
            front = (
                sbox(q["w"][0] - 0.6, o[0] + 0.05, q["w"][1] + 0.6, o[1] - 0.05)
                if q["ax"] == 0
                else sbox(o[0] + 0.05, q["w"][0] - 0.6, o[1] - 0.05, q["w"][1] + 0.6)
            )
            if abs(p["z"] - q["z"]) < 0.1 and doors.leaf_open(p).intersection(front).area > 1e-4:
                bad.append(f"{p['name']}, left open, stands in front of {q['name']}")
check(f"all {len(doors.DOORS)} hinged doors swing fully open without touching anything", bad)
bad = []
for q in mep.DEV:  # nobody should have to close a door to find the light switch
    if q["kind"] == "switch":
        for d in doors.DOORS:
            lf = doors.leaf_open(d)
            (hx, hy), s0 = doors.hinge(d)
            e = {"+x": (0.12, 0), "-x": (-0.12, 0), "+y": (0, 0.12), "-y": (0, -0.12)}[q["f"]]
            behind = (q["x"] - hx) * s0 < 0 if d["ax"] == 1 else (q["y"] - hy) * s0 < 0
            if (
                abs(q["z"] - 1.2 - d["z"]) < 0.3
                and lf.distance(sbox(q["x"] - 0.01, q["y"] - 0.01, q["x"] + 0.01, q["y"] + 0.01)) < 0.30
                and behind
                and (q["f"][1] == "xy"[d["ax"]] and (q["f"][0] == "+") == (d["way"] > 0))
            ):
                bad.append(f"{q['id']} is behind {d['name']} when that stands open")
check("no switch hides behind an open door", bad)
bad = []
for U in (A, B):  # sliding glass doors: 0.6 m clear on both sides
    for s in U:
        if not ("lass door" in s[1] and s[1].endswith("frame")):
            continue
        lo, hi = s[3].bounds
        L_, H_ = lo.copy(), hi.copy()
        L_[1] -= 0.60
        H_[1] += 0.60
        L_[0] += 0.06
        H_[0] -= 0.06
        L_[2] += 0.15
        H_[2] -= 0.1
        for q in U:
            if q[1].startswith((s[1][:-6], "Raised sill")) or tag(q)[:2] in ("18", "19", "38"):
                continue
            if (np.minimum(q[3].bounds[1], H_) - np.maximum(q[3].bounds[0], L_) > 0.01).all():
                x = trimesh.boolean.intersection([q[3], trimesh.creation.box(bounds=[L_, H_])], engine="manifold")
                if x.volume > 1e-4:
                    bad.append(f"{s[0][:6]} {s[1]}: {q[1]} stands in the way ({x.volume * 1000:.1f} l)")
check("every glass door has 0.6 m clear on both sides", bad)


def outline(s, u):
    if s[1].startswith("L sofa"):  # not a rectangle: its real plan
        xy = [sbox(*t.min(0), *t.max(0)).intersection(Polygon(t)) for t in s[3].triangles[np.abs(s[3].face_normals[:, 2]) > 0.9][:, :, :2]]
        q = unary_union([t.buffer(1e-6) for t in xy])
        from shapely.affinity import scale

        return q if u == "A" else scale(q, -1, 1, origin=(6, 0))
    b = s[3].bounds
    x = (b[0][0], b[1][0]) if u == "A" else (12 - b[1][0], 12 - b[0][0])
    return sbox(x[0], b[0][1], x[1], b[1][1])


def room(name, st, off, shut=False):
    """What a person meets in a room with its doors standing open: areas, and whether a body 0.60 m wide gets from the doorway to
    every place that matters. Returns (area, furnished, share of the free floor reached, places not reached)."""
    u, z, rs, want = doors.ROOMS[name]
    U = A if u == "A" else B
    R_ = unary_union([sbox(a, c0, b, d0) for a, b, c0, d0 in rs])
    st_ = [
        outline(s, u)
        for s in U
        if tag(s)[:2] in ("12", "13", "14", "15", "16", "03", "33", "35", "36")
        and tag(s)[:2] not in off
        and s[3].bounds[0][2] < z + 1.9
        and s[3].bounds[1][2] > z + 0.06
        and not s[1].startswith("Kitchen cabinets")
        and s[1] != "Upper slab"
    ]
    st_ += [outline(s, u) for s in U if tag(s)[:2] in ("17", "18") and tag(s)[:2] not in off and s[1].startswith(("Tall", "Kitchen worktop"))]
    left = R_.difference(unary_union(st_))
    gates = []
    leaves = []
    for d in doors.DOORS:
        if u + st not in d["use"] and d["name"] != "Front bedroom door" or abs(d["z"] - z) > 0.1:
            continue
        a0, a1 = d["o"][0] + 0.045, d["o"][1] - 0.045
        w0, w1 = d["w"]  # the doorway, with 0.7 m of floor outside it
        strip = (
            [sbox(w0 - 0.02, a0, w1 + 0.7, a1), sbox(w0 - 0.7, a0, w1 + 0.02, a1)]
            if d["ax"] == 0
            else [sbox(a0, w0 - 0.02, a1, w1 + 0.7), sbox(a0, w0 - 0.7, a1, w1 + 0.02)]
        )
        strip = [q for q in strip if q.intersection(R_).area < 0.2]
        if not strip or not strip[0].buffer(0.03).intersects(R_):
            continue
        gates.append(strip[0])
        u + st in d["use"] and not shut and leaves.append(doors.leaf_open(d))
    if name.startswith("R. TV"):
        gates.append(sbox(2.98, 9.1, 5.74, 9.95))  # no wall and no door: you walk in from the hall
    way = left.union(unary_union(gates)).buffer(0.001).difference(unary_union(leaves))
    body = way.buffer(-0.299)
    pieces = [p for p in (body.geoms if hasattr(body, "geoms") else [body]) if not p.is_empty]
    ok = [p for p in pieces if any(p.distance(g.centroid) < 0.15 for g in gates)]
    reach_ = unary_union(ok).buffer(0.299) if ok else Polygon()
    miss = [w for w in want if reach_.is_empty or reach_.distance(Point(w)) > 0.12]
    return R_.area, R_.area - left.area, reach_.intersection(left).area / max(left.area, 0.01), miss


bad = []
for st, when, off in STATES:
    for k in doors.ROOMS:
        if k == "R. TV (kanan)" and st == "s":
            continue
        a, f, share, miss = room(k, st, off)
        if st == "t":
            print(f"        {k:24} {a:5.2f} m2, furnished {f:4.2f}, {share:.0%} of the free floor reached from its door")
        if "mandi" in k:  # a bathroom: step in and turn with the door open, then shut it and use the room
            if share * (a - f) < 0.36:
                bad.append(f"{k}, {when}: no place to stand clear of the door and shut it")
                continue
            miss = room(k, st, off, shut=True)[3]
        if miss or share < 0.3 and "mandi" not in k:
            bad.append(f"{k}, {when}: a person 0.60 m wide cannot reach {miss}")
check("every room can be entered with its door open, and its bed, basin, toilet and shower reached", bad)

# ---- what a person needs and a clash test cannot see
bad = []
pillows = [s for s in S if "pillow" in s[1]]
for U, u in ((A, "A"), (B, "B")):
    for q in mep.DEV:
        if q["kind"] != "ac":
            continue
        a = next(s for s in U if s[1] == f"{q['id']} ac")[3].bounds
        ax = 0 if "x" in q["f"] else 1
        way = (1 if q["f"][0] == "+" else -1) * (-1 if u == "B" and ax == 0 else 1)
        o = 1 - ax
        for p in pillows:
            b = p[3].bounds
            if p[0] != U[0][0] or not 0 < a[0][2] - b[1][2] < 2.4:
                continue
            d = (b.mean(0)[ax] - a.mean(0)[ax]) * way
            if 1.0 < d < 4 and min(a[1][o], b[1][o]) - max(a[0][o], b[0][o]) > 0.10:
                bad.append(f"{U[0][0][:6]} {q['id']} blows at {p[1]} from {d:.1f} m")
check("no air conditioner blows at a pillow", bad)
bad = []
for U in (A, B):
    h = next(s for s in U if s[1] == "Hatch to the roof space")[3].bounds
    lo, hi = np.array([*(h[0][:2] + 0.005), h[0][2] - 2.3]), np.array([*(h[1][:2] - 0.005), h[0][2] - 0.001])
    bad += [
        f"{U[0][0][:6]} {s[1]} is in the way"
        for s in U
        if tag(s)[:2] not in ("17", "18", "19", "38", "40", "41", "42")
        and (np.minimum(s[3].bounds[1], hi) - np.maximum(s[3].bounds[0], lo) > 0.005).all()
        and trimesh.boolean.intersection([s[3], trimesh.creation.box(bounds=[lo, hi])], engine="manifold").volume > 1e-6
    ]
check("a person on a ladder gets through the hatch to the roof space", bad)
bad = []
for U in (A, B):
    for r_ in (s for s in U if s[1].endswith("balcony rail")):
        b = r_[3].bounds
        for s in U:
            c_ = s[3].bounds
            if (
                s is r_
                or tag(s)[:2] in ("03", "04", "06", "07", "08", "10", "19", "20", "30", "32", "38", "40", "42")
                or c_[0][2] > b[1][2]
                or c_[1][2] < F2_ + 0.10
                or c_[1][2] > b[1][2] + 0.6
                or c_[0][2] > F2_ + 0.9
            ):
                continue
            gap = max(max(c_[0][1] - b[1][1], b[0][1] - c_[1][1]), max(c_[0][0] - b[1][0], b[0][0] - c_[1][0]), 0)
            inside_ = c_[0][1] > b[1][1] if b[0][1] < 6 else c_[1][1] < b[0][1]
            if inside_ and gap < 0.60:
                bad.append(f"{U[0][0][:6]} {s[1]}: {gap:.2f} m from the {r_[1]}, a child can climb on it")
check("nothing to climb on stands within 0.60 m of a balcony rail", bad)
d = doors.BY["Hall balcony door"]
check(
    "the balcony door folds back to the side wall, away from the way out",
    [] if abs(doors.hinge(d)[0][0] - 3.0) < abs(doors.hinge(d)[0][0] - 5.925) and d["hinge"] == "lo" else ["hinge on the wrong side"],
)
rl = [s[3].bounds for s in A if s[1].startswith("Stair handrail") and "bracket" not in s[1]]
bad = [f"gap in the handrail at part {i + 1}" for i, (a, b) in enumerate(zip(rl, rl[1:])) if (np.maximum(a[0], b[0]) - np.minimum(a[1], b[1]) > 0.002).any()]
check(f"one unbroken handrail of {len(rl)} parts from the first step to the hall", bad if len(rl) >= 7 else ["too short"])

# ---- the reception: guests, trays and prams go round the seats. World coordinates, both halves
hall = unary_union([sbox(2.95, 5.15, 5.775, 12.35), sbox(6.225, 5.15, 9.05, 12.35), sbox(5.70, 5.61, 6.30, 8.08)])
stand = []
for s in S:
    if tag(s)[:2] in ("12", "14", "15", "03") and s[3].bounds[0][2] < 2.0 and s[3].bounds[1][2] > 0.26 and not s[1].startswith("Kitchen cabinets"):
        stand.append(outline(s, "A") if s[1].startswith("L sofa") else sbox(*s[3].bounds[0][:2], *s[3].bounds[1][:2]))
body = hall.difference(unary_union(stand)).buffer(-0.399)
pieces = [p for p in (body.geoms if hasattr(body, "geoms") else [body])]
start = min(pieces, key=lambda p: p.distance(Point(3.6, 5.6)))
goals = {
    "stair": (3.4, 6.7),
    "front room": (3.4, 5.75),
    "left bathroom": (3.4, 9.3),
    "dining and kitchen": (3.4, 10.6),
    "left glass doors": (4.4, 11.9),
    "right bedroom": (8.6, 5.75),
    "store": (8.6, 7.65),
    "right bathroom": (8.6, 9.3),
    "TV room": (7.6, 11.0),
    "right glass doors": (7.6, 11.9),
}
check(
    "an 0.80 m wide route leads from the front door to " + ", ".join(goals),
    [f"{k}: {start.buffer(0.399).distance(Point(g)):.2f} m short" for k, g in goals.items() if start.buffer(0.399).distance(Point(g)) > 0.05],
)

# ---- devices
hold = [s for s in A if tag(s)[:2] in ("03", "04", "06", "07", "09", "11", "12", "13") or s[1] == "Floor slab"]
solid_ = [s for s in A if tag(s)[:2] not in ("15", "16", "17", "18", "19", "34", "35", "36", "37")]
inside = lambda ss, p: any((s[3].bounds[0] < p).all() and (s[3].bounds[1] > p).all() and s[3].contains([p])[0] for s in ss)
N = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "down": (0, 0, -1)}
bad = []
blocked = []
for q in mep.DEV:
    n = np.array(N[q["f"]], float)
    m = next(s for s in A if s[1] == f"{q['id']} {q['kind']}")[3]
    c = m.bounds.mean(0)
    h = (m.bounds[1] - m.bounds[0]) / 2
    ax = np.flatnonzero(n)[0]
    e = [i for i in range(3) if i != ax]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = c.copy()
            p[ax] -= n[ax] * (h[ax] + 0.004)
            p[e[0]] += sx * (h[e[0]] - 0.012)
            p[e[1]] += sy * (h[e[1]] - 0.012)
            if not inside(hold, p):
                bad.append(f"{q['id']} {q['kind']} in {q['room']}: nothing behind it at {p.round(2).tolist()}")
                break
        else:
            continue
        break
    p = c + n * (h[ax] + 0.10)
    if q["kind"] in ("switch", "socket", "data") and any(
        (s[3].bounds[0] < p).all() and (s[3].bounds[1] > p).all() for s in A if tag(s)[:2] in ("04", "07", "05", "08", "12", "13", "15", "16", "33")
    ):
        blocked.append(
            f"{q['id']} {q['kind']} in {q['room']}: blocked by " + next(s[1] for s in A if (s[3].bounds[0] < p).all() and (s[3].bounds[1] > p).all())
        )
check(f"all {len(mep.DEV)} devices sit on a wall or ceiling", bad)
check("switches, sockets and data points can be reached", blocked)
R = defaultdict(lambda: defaultdict(int))
[R[q["room"]].__setitem__(q["kind"], R[q["room"]][q["kind"]] + 1) for q in mep.DEV]
bad = (
    [
        f"{r}: no {k}"
        for r in R
        if r.startswith(("K. tidur", "R. depan"))
        for k, m in (("downlight", 3), ("switch", 2), ("socket", 3), ("data", 1), ("ac", 1), ("smoke", 1))
        if R[r][k] < m
    ]
    + [f"{r}: no {k}" for r in ("K. mandi 1", "K. mandi 2") for k in ("downlight", "switch", "socket", "fan") if not R[r][k]]
    + [f"{r}: no heater" for r in ("K. mandi 1", "K. mandi 2") if not any(k.startswith("heater") for k in R[r])]
    + [f"circuit {k[0]} has no earth-leakage switch" for k in mep.CIRCUITS if k[0] not in mep.RCD]
)
sw = {q["id"] for q in mep.DEV if q["kind"] == "switch"}
use = set()
for q in mep.DEV:
    if q["kind"] in ("downlight", "ceiling", "outdoor", "wall light"):
        for k in [] if q["note"].startswith("sensor") else q["note"].split("/"):
            use.add(k.rstrip("abcd"))
            k.rstrip("abcd") in sw or bad.append(f"{q['id']}: switch {k} does not exist")
bad += [f"{s} works no light" for s in sw - use] + [
    f"{q['id']}: circuit {q['circuit']} does not exist"
    for q in mep.DEV
    if q["circuit"] and q["circuit"] not in {c[0] for c in mep.CIRCUITS} | {"Cat6", "baterai", "cadangan"}
]
rows, va = mep.power()
bad += [f"{r[0]}: {r[6]:.0%} of its breaker, drop {r[7]:.1%}" for r in rows if r[6] > 0.8 or r[7] > 0.04]
for q in mep.DEV:  # sockets at least 0.6 m from the shower
    for z, (x0, x1, y0, y1) in ((3, (0.64, 1.72, 8.30, 9.10)), (6.2, (3.95, 4.75, 5.15, 5.95))):
        if (
            q["kind"] == "socket"
            and z - 3.2 <= q["z"] < z
            and math.hypot(max(x0 - q["x"], 0, q["x"] - x1), max(y0 - q["y"], 0, q["y"] - y1)) < 0.6
            and q["room"].startswith("K. mandi")
        ):
            bad.append(f"{q['id']} too near the shower")
check("every room is lit, switched, served and cabled; circuits and breakers fit", bad)

# ---- stair
fl_ = [s for s in A if s[1].startswith(("Stair flight", "Stair winder"))]
world = trimesh.util.concatenate([S[i][3] for i in today if S[i][0].startswith("Unit A") and "handrail" not in S[i][1]])
low, where = 9, None
for s in fl_:
    b = s[3].bounds
    for x in np.arange(b[0][0] + 0.05, b[1][0] - 0.04, 0.08):
        for y in np.arange(b[0][1] + 0.0537, b[1][1] - 0.04, 0.08):
            t = s[3].ray.intersects_location([[x, y, 20]], [[0, 0, -1]])[0]
            if not len(t):
                continue  # beside a winder, which does not fill its box
            t = t[:, 2].max()
            up = world.ray.intersects_location([[x, y, t + 1e-3]], [[0, 0, 1]])[0]
            if len(up) and up[:, 2].min() - t < low:
                low, where = up[:, 2].min() - t, (round(float(x), 2), round(float(y), 2), round(float(t), 2))
check(f"stair headroom at least 2.0 m: {low:.2f} m at {where}", [where] if low < 2 else [])
out_ = [
    f"{U[0][0][:6]} {s[1]}: {m:.0f} mm"
    for U, sg in ((A, 1), (B, -1))
    for s in U
    if s[1].startswith("Stair") and s[3].bounds[0][2] < 2.6
    for m in [(s[3].bounds[1][0] - 2.95) * 1000 if sg == 1 else (9.05 - s[3].bounds[0][0]) * 1000]
    if m > 1
]
near = [
    f"{s[1]} is {d:.2f} m from the foot of the stair"
    for s in S
    if tag(s)[:2] in ("15", "33") and s[3].bounds[0][2] < 1 and s[3].bounds[1][0] > 2.95 and 5.15 < s[3].bounds[1][1] < 12.35
    for d in [outline(s, "A").distance(sbox(2.92, 6.31, 2.95, 7.155))]
    if d < 1.2 and not s[0].startswith("Unit B")
]
check("no step or rail stands out into the living room, and 1.2 m is free at the foot of the stair", out_ + near)
flr = next(s for s in A if s[1] == "Floor slab")[3]
cov = (sum(s[3].volume for s in A if s[1].startswith("Floor slab")) / 0.15 + 11 * 0.09) / 90
check(f"coverage {cov:.1%} of the plot, limit {PLOT['coverage_limit']:.0%}", [cov] if cov > PLOT["coverage_limit"] else [])
check(
    "no wall stands in the 2.5 m setback",
    [s[1] for s in A + B if tag(s)[:2] in ("04", "05", "07", "08") and not s[1].startswith("Yard") and s[3].bounds[0][1] < 2.5 - 0.11],
)
print("\n" + ("ALL PASS" if not fails else f"{len(fails)} findings"))
sys.exit(bool(fails))
