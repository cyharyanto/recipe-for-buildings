"""People in the home: whether they get everywhere, on foot and on wheels, and where they could fall, trip or knock their head.

The floor is looked at as a grid of small squares. What stands between ankle and head height is in the way; how far a person is from it says
whether they fit. Nothing here knows the name of a piece of furniture: it asks each unit where somebody has to stand.
"""

import collections
import functools

import numpy as np
import plan
import services
from checking import Seen, check
from levels import DEPTH, F1, F2, x_of
from matplotlib.path import Path
from project import STD
from scipy import ndimage
from trimesh.path.polygons import projected

from .view import CONFIGS, LEAVES, LIFTED

CELL = 0.025
PERSON, WHEELS, CIRCLE = 0.60, 0.80, 1.50  # how wide a way has to be, and how large a circle to turn in
SMALL = ("30", "32", "34", "35", "36", "37")  # taps, lights and switches are in nobody's way
SHAPE = (round(12.0 / CELL), round(DEPTH / CELL))


def cells(lo, hi):
    a = [max(0, int(np.floor(v / CELL + 1e-6))) for v in lo[:2]]
    b = [max(0, int(np.ceil(v / CELL - 1e-6))) for v in hi[:2]]
    return slice(a[0], b[0]), slice(a[1], b[1])


def inside(ring):
    M = np.zeros(SHAPE, bool)
    sx, sy = cells(ring.min(0), ring.max(0))
    xs, ys = (np.arange(sx.start, min(sx.stop, SHAPE[0])) + 0.5) * CELL, (np.arange(sy.start, min(sy.stop, SHAPE[1])) + 0.5) * CELL
    if len(xs) and len(ys):
        X, Y = np.meshgrid(xs, ys, indexing="ij")
        M[sx.start : sx.start + len(xs), sy.start : sy.start + len(ys)] = Path(ring).contains_points(np.c_[X.ravel(), Y.ravel()]).reshape(X.shape)
    return M


def in_the_way(home, name, floor, low=0.06, high=1.90, sitting=True, cleared=False):
    """True where something stands between ankle and head. cleared: chairs, bins and the like were pushed aside, for somebody with a ladder"""
    M = np.zeros(SHAPE, bool)
    for s in home.config(name):
        if (
            s.hi[2] < floor + low
            or s.lo[2] > floor + high
            or s.name.endswith(LEAVES)
            or (s.layer in SMALL and s.hi[2] - s.lo[2] < 0.5)
            or (cleared and LIFTED(s))
        ):
            continue
        whole = float(np.prod(s.hi - s.lo))
        if s.mesh.volume > 0.9 * whole or whole < 0.004:
            M[cells(s.lo, s.hi)] = True
            continue
        for z in np.linspace(max(s.lo[2], floor + low) + 0.005, min(s.hi[2], floor + high) - 0.005, 3):  # not a box: what it covers at three heights
            cut = s.mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
            for ring in cut.discrete if cut is not None else ():
                M |= inside(ring[:, :2])
    if sitting:
        for u in home.units_in(name):
            for _, why, b in u["spaces"]:
                if why.startswith("somebody sits here") and abs(b[4] - 0.02 - floor) < 0.1:
                    M[cells((b[0], b[2]), (b[1], b[3]))] = True
    return M


def reach(blocked, start, wide):
    """Squares where the middle of somebody who needs `wide` can be, when they come from start"""
    free = ndimage.distance_transform_edt(~np.pad(blocked, 1, constant_values=True))[1:-1, 1:-1] * CELL >= wide / 2 - CELL / 2
    label, _ = ndimage.label(free)
    at = label[int(start[0] / CELL), int(start[1] / CELL)]
    return (label == at) & (at > 0)


def touches(reached, box, wide):
    """Whether somebody on a reached square is at this space: their body overlaps it"""
    lo, hi = np.array([box[0], box[2]]) - wide / 2 + 0.05, np.array([box[1], box[3]]) + wide / 2 - 0.05
    return reached[cells(lo, hi)].any()


def starts(name):
    """Where somebody comes from: the street, and the head of the stair"""
    half = "R" if name.startswith("right") else "L"
    return {F1: (x_of(half, 2.55), 0.5), F2: (x_of(half, 2.0), 8.8)}


@check("People get to everything that they use, while others sit at the table", serves=["real-use", "each-configuration"])
def everywhere(home):
    asked = 0
    for name in CONFIGS:
        for floor, start in starts(name).items():
            R = reach(in_the_way(home, name, floor), start, PERSON)
            calm = reach(in_the_way(home, name, floor, sitting=False, cleared=True), start, PERSON)
            if not R.any():
                yield f"{name}: nobody gets in at {start}"
                continue
            for u in home.units_in(name):
                cared = {}  # to look after a thing, one place to stand is enough
                for what, why, b in u["spaces"]:
                    if (
                        what == "wet"
                        or why.startswith(("somebody sits here", "air ", "warm air", "hoses", "its blades", "the wash hangs"))
                        or not floor - 0.4 < b[4] < floor + 2.4
                    ):
                        continue
                    if u["room"] == "outside" and floor == F1 and b[2] < 5.0:
                        continue  # in front of the house everything is open
                    if floor == F1 and b[4] > F2 - 0.5:
                        continue
                    asked += 1
                    good = touches(calm if what == "care" else R, b, PERSON)
                    if what == "care":
                        cared[why] = good
                    elif not good:
                        yield f"{name}: nobody gets to {u['half']} {u['name']} {why}"
                if cared and not any(cared.values()):
                    yield f"{name}: nobody gets to {u['half']} {u['name']} {', '.join(cared)}"
    yield Seen(f"{asked} places to stand, reached on a way of {PERSON * 1000:.0f} mm from the street and from the stair, with every chair taken")


@check("With wheels: from the street and the car to bed, bath, kitchen, living room and terrace", serves=["reduced-mobility", "each-configuration"])
def on_wheels(home):
    asked = 0
    for name, (halves, _) in CONFIGS.items():
        half = halves[0]
        M = in_the_way(home, name, F1, low=0.03, sitting=False)
        R = reach(M, starts(name)[F1], WHEELS)
        goals = {
            "front door": (2.05, 4.2),
            "living room": (1.9, 6.2),
            "kitchen": (1.4, 10.9),
            "bath": (4.9, 6.35),
            "door of the bedroom": (3.25, 9.95),
            "terrace": (1.0, 13.3),
        }
        for what, (u, y) in goals.items():
            asked += 1
            x = x_of(half, u)
            if not R[cells((x - 0.25, y - 0.25), (x + 0.25, y + 0.25))].any():
                yield f"{name}: with wheels nobody gets to the {what} at {x:.1f}, {y:.1f}"
        for u in home.units_in(name):
            if u["half"] == half and u["room"] == "bedroom" and u["comp"].startswith("Bed "):
                wide = [b for _, _, b in u["spaces"] if min(b[1] - b[0], b[3] - b[2]) >= WHEELS]
                asked += 1
                if not any(touches(R, b, 0.1) for b in wide):
                    yield f"{name}: with wheels nobody gets beside {u['name']}"
        low = in_the_way(home, name, F1, low=0.03, high=0.42, sitting=False)  # feet and knees go under a basin
        for what, grid, (u0, u1, y0, y1) in (
            ("bath", low, (3.3, 5.77, 5.13, 7.10)),
            ("living room", M, (0.23, 3.2, 4.63, 9.4)),
            ("kitchen", M, (0.23, 2.05, 9.4, 12.4)),
        ):
            xs = sorted((x_of(half, u0), x_of(half, u1)))
            box = cells((xs[0], y0), (xs[1], y1))
            part = np.ones(SHAPE, bool)
            part[box] = grid[box]
            r = ndimage.distance_transform_edt(~part).max() * CELL
            asked += 1
            if 2 * r < CIRCLE - CELL:
                yield f"{name}: in the {what} the largest circle to turn in is {2 * r:.2f} m, and it needs {CIRCLE}"
    yield Seen(f"{asked} places and circles, on ways of {WHEELS * 1000:.0f} mm")


@check("Doors on the ground floor let a chair with wheels through", serves=["reduced-mobility"])
def doors(home):
    import furnish

    least = STD["access.door_clear_width"]
    ground = {o.name: o for w in plan.WALLS for o in w.openings if w.z[0] < 1 and o.kind in ("entrance", "sliding", "garden")}
    for name in ground:
        if furnish.CLEAR[name] < least:
            yield f"{name} leaves {furnish.CLEAR[name] * 1000:.0f} mm, and the guide asks for {least * 1000:.0f}"
    for h in "LR":  # and what the file really leaves between the two sides
        for name, o in ground.items():
            along = 0 if name in ("P1", "P4", "P9") else 1
            sides = sorted(
                (s for s in home if s.group == h and s.name in (f"{name} jamb 1", f"{name} jamb 2", f"{name} lining 1", f"{name} lining 2")),
                key=lambda s: s.lo[along],
            )
            if len(sides) != 2:
                yield f"{h} {name}: its two sides are not in the model"
                continue
            gap = sides[1].lo[along] - sides[0].hi[along]
            if gap < furnish.CLEAR[name] - 0.002:
                yield f"{h} {name}: {gap * 1000:.0f} mm between its sides, where {furnish.CLEAR[name] * 1000:.0f} were planned"
    yield Seen(
        ", ".join(f"{n} {furnish.CLEAR[n] * 1000:.0f} mm" for n in ground)
        + f"; the front door with both leaves {furnish.CLEAR['P1 with both leaves'] * 1000:.0f}"
    )


def falls(home, name):
    """Water poured on every floor: it runs over edges, and stops where a guard stands whose gaps a small body does not pass"""
    c, limit, step = 0.05, 0.50, 0.25
    n, m = round(12.0 / c), round(DEPTH / c)
    if name:
        tops, stops, odd, masks = collections.defaultdict(list), [], [], {}
        for s in home.config(name):
            if s.layer in ("07", "09", *SMALL) or s.name.endswith(LEAVES):
                continue
            box = s.mesh.volume > 0.9 * float(np.prod(s.hi - s.lo))
            (stops if box else odd).append(s if not box else (s.lo, s.hi))
            if s.layer in ("10", "20", "31", "38") or min(s.hi[:2] - s.lo[:2]) < 0.06 or s.hi[2] > 5.0:
                continue
            slope = s.name.startswith(("Jalan masuk", "Tempat mobil", "Tanam depan"))
            shape = None if box or slope else s
            mask = None
            if shape is not None:
                mask = np.zeros(SHAPE, bool)
                shape = projected(s.mesh, (0, 0, 1))
                for q in shape.geoms if hasattr(shape, "geoms") else [shape]:
                    for ring in (q.exterior, *q.interiors):
                        mask ^= inside(np.array(ring.coords))
            for i in range(max(0, round(s.lo[0] / c)), min(n, round(s.hi[0] / c))):
                for j in range(max(0, round(s.lo[1] / c)), min(m, round(s.hi[1] / c))):
                    if mask is None or mask[int((i + 0.5) * c / CELL), int((j + 0.5) * c / CELL)]:
                        tops[i, j].append(services.ground((j + 0.5) * c) if slope else s.hi[2])
        seen, queue, bad = set(), collections.deque(), {}

        def guards(z):
            """Walls with openings, railings that slope and the like: what they cover at this height, and 50 mm around it"""
            z = round(z, 1)
            if z not in masks:
                M = np.zeros(SHAPE, bool)
                for lo, hi in stops:
                    if lo[2] < z + 0.05 and hi[2] > z - 0.05:
                        M[cells(lo, hi)] = True
                for s in odd:
                    if s.lo[2] < z < s.hi[2] and not s.name.startswith(("Jalan", "Tempat mobil", "Tanam")):
                        cut = s.mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
                        rings = [r[:, :2] for r in cut.discrete] if cut is not None else []
                        own = np.zeros(SHAPE, bool)
                        for r in rings:
                            own ^= inside(r)
                        M |= own
                masks[z] = ndimage.binary_dilation(M, iterations=2)
            return masks[z]

        for floor, (x, y) in starts(name).items():
            k = (int(x / c), int(y / c))
            z = max((t for t in tops[k] if t < floor + 0.3), default=None)
            if z is None:
                yield f"{name}: nothing to stand on at {x:.1f}, {y:.1f}"
                continue
            seen.add((k, round(z, 2)))
            queue.append((k, z))
        while queue:
            (i, j), z = queue.popleft()
            for k in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if not (0 <= k[0] < n and 7 <= k[1] < m):
                    continue
                t = max((v for v in tops.get(k, ()) if v <= z + step), default=-9.0)
                level = max(t, z)
                p = ((k[0] + 0.5) * c, (k[1] + 0.5) * c)
                if guards(level + 0.5)[int(p[0] / CELL), int(p[1] / CELL)]:
                    continue  # a wall, a guard, or a piece of furniture
                if z - t > limit:
                    q = (min(max(2 * k[0] - i, 0), n - 1), min(max(2 * k[1] - j, 0), m - 1))  # a gap narrower than two squares lets nobody through
                    if (
                        max((v for v in tops.get(q, ()) if v <= z + step), default=-9.0) > z - limit
                        or guards(level + 0.5)[int((q[0] + 0.5) * c / CELL), int((q[1] + 0.5) * c / CELL)]
                    ):
                        continue
                    bad.setdefault((round(p[0]), round(p[1]), round(z, 1)), (p, z, t))
                elif (k, round(t, 2)) not in seen:
                    seen.add((k, round(t, 2)))
                    queue.append((k, t))
        for p, z, t in list(bad.values())[:12]:
            yield f"{name}: from {z:.2f} m at x {p[0]:.2f}, y {p[1]:.2f} one falls {'out of the building' if t < -5 else f'{z - t:.2f} m'}"
        for floor in (F1, F2):
            yield Seen(f"{name}, floor at {floor}: {sum(abs(z - floor) < 0.3 for _, z in seen) * c * c:.0f} m2 walked")


for _name in CONFIGS:
    check(f"No child falls more than half a metre from any place where one can walk: {_name}", serves=["safety", "mistakes"])(
        functools.partial(falls, name=_name)
    )


@check("Steps are equal and not steep, with a landing, and no head meets anything", serves=["safety", "reduced-mobility"])
def steps(home):
    for name in CONFIGS:
        S = home.config(name)
        treads = sorted((s for s in S if s.name.startswith("Tangga tread") or s.name == "Tangga landing"), key=lambda s: s.hi[2])
        if not treads:
            yield f"{name}: there is no stair"
            continue
        rises = np.diff([F1, *(s.hi[2] for s in treads), F2])
        if np.ptp(rises) > 0.004:
            yield f"{name}: steps differ by {np.ptp(rises) * 1000:.0f} mm"
        if rises.max() > STD["access.stair_riser_most"] + 1e-4:
            yield f"{name}: a step is {rises.max() * 1000:.0f} mm high, and {STD['access.stair_riser_most'] * 1000:.0f} is the most"
        goes = [s.hi[0] - s.lo[0] - 0.02 for s in treads if s.name != "Tangga landing"]
        if min(goes) < STD["access.stair_tread_least"] - 1e-4:
            yield f"{name}: a step is {min(goes) * 1000:.0f} mm deep, and {STD['access.stair_tread_least'] * 1000:.0f} is the least"
        at = [s.name for s in treads].index("Tangga landing") + 1
        if max(at, len(rises) - at) > STD["access.stair_steps_to_a_landing"]:
            yield f"{name}: {max(at, len(rises) - at)} steps in one flight"
        near = np.array([[t.lo[0], t.lo[1], t.hi[0], t.hi[1]] for t in treads])
        a, b = near[:, :2].min(0), near[:, 2:].max(0)
        others = [s for s in S if s.layer not in ("36", "37") and not s.name.startswith("Tangga riser") and (s.lo[:2] < b).all() and (s.hi[:2] > a).all()]
        least, what = 9.0, ""
        for t in treads:
            for x in np.linspace(t.lo[0] + 0.05, t.hi[0] - 0.05, 3):
                for y in np.linspace(t.lo[1] + 0.12, t.hi[1] - 0.12, 4 if t.name != "Tangga landing" else 9):
                    for s in others:
                        free = home.above(s, x, y, t.hi[2]) if s is not t else None
                        if free is not None and free < least:
                            least, what = free, f"{s.name} over {t.name}"
        if least < 2.0:
            yield f"{name}: only {least:.2f} m: {what}"
        wide = min(s.hi[1] - s.lo[1] for s in treads if s.name != "Tangga landing")
        yield Seen(f"{name}: {len(rises)} steps of {rises.mean() * 1000:.0f} mm, {min(goes) * 1000:.0f} deep, {wide * 1000:.0f} wide, {least:.2f} m above them")


@check("The way in is gentle, and no step on it is higher than 20 mm", serves=["reduced-mobility", "safety"])
def level_ways(home):
    run = 2.7 / services.ground(2.7)
    if run < STD["access.ramp_run_outside"]:
        yield f"the way in rises 1:{run:.1f}, and 1:{STD['access.ramp_run_outside']} is the steepest"
    levels = {
        f"{s.group} {s.name}": float(s.hi[2])
        for s in home
        if s.name.startswith(("Teras depan", "Teras belakang", "Lantai bawah")) and "celah" not in s.name and " KM " not in s.name
    }
    spread = max(levels.values()) - min(levels.values())
    if spread > 0.0201:
        yield f"levels on the way differ by {spread * 1000:.0f} mm: {levels}"
    # every edge that a wheel meets on the slope: the sill of the gate, the grate, and the lids
    edge = 0.0
    slope = lambda y: services.ground(y)
    for s in home:
        if s.group in "LR" and s.name in ("Ambang pagar", "Kisi saluran depan", "Tutup bak meter air", "Bak kontrol depan lid"):
            v = np.asarray(s.mesh.vertices)
            for y in (s.lo[1], s.hi[1]):
                top = max(q[2] for q in v if abs(q[1] - y) < 0.004)
                step = abs(top - (0.0 if s.name == "Ambang pagar" and y < 0.01 else slope(y)))
                edge = max(edge, step)
                if step > 0.0151:
                    yield f"{s.group} {s.name} makes an edge of {step * 1000:.0f} mm at y {y:.2f}"
    yield Seen(
        f"1:{run:.1f} from the street, with edges of at most {edge * 1000:.0f} mm at the gate, the grate and the lids; then steps of at most {spread * 1000:.0f} mm between {len(levels)} floors"
    )
