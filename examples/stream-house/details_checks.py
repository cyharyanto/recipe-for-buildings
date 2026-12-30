"""What must hold for every detail, asked of what is drawn and not of its words alone.

    python details_checks.py        asks all details, then plants each fault and shows what was noticed

A detail records its solids, its thin layers, its numbers and where its water goes (sheets_details.Joint). Asked here:
- every part is carried: it touches a part that is carried, down to what the detail stands on, or says where it is held out of the cut.
  A lining (soffit, ceiling, fascia) is carried and carries nothing: a rafter does not hang on its soffit;
- what is said to lie on a bed lies on it over its whole bearing, with no void;
- every layer that water runs on is a line that was drawn, and it falls all the way to an outlet that no part closes;
- a fall that the words state is the fall that is drawn;
- every layer of the list has one number on the drawing, and each number points at something drawn;
- what a detail claims besides (a level, a joint over a joint, a face left bare, two parts apart) holds of the drawing.

All lengths are millimetres of the real thing. Touching means nearer than TOUCH.
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock

from shapely import affinity
from shapely.geometry import LineString, Point, box

TOUCH = 0.8


def carried(j):
    solids = [q for q in j.solids if q["kind"] != "water"]
    held = {i for i, q in enumerate(solids) if q["base"] or q["held"]}
    grown = True
    while grown:
        grown = False
        for i, q in enumerate(solids):
            if i not in held and any(q["shape"].distance(solids[k]["shape"]) <= TOUCH for k in held if not solids[k]["lining"]):
                held.add(i)
                grown = True
    for i, q in enumerate(solids):
        if i not in held:
            near = min((q["shape"].distance(solids[k]["shape"]) for k in held), default=float("inf"))
            yield f"{q['name']} floats: {near:.0f} mm from anything that is carried"


def bedded(j):
    for q in j.solids:
        if not q["bedded"]:
            continue
        u0, u1 = q["bedded"]
        others = [o["shape"] for o in j.solids if o is not q and o["kind"] != "water"]
        u = u0 + 1.0
        while u < u1:
            cut = q["shape"].intersection(LineString([(u, -10000), (u, 10000)]))
            if not cut.is_empty:
                under = Point(u, cut.bounds[1])
                if min(o.distance(under) for o in others) > TOUCH:
                    yield f"{q['name']} has a void under it at u = {u:.0f}"
                    break
            u += 4.0


def drawn(j):
    """Every line that a layer can be: the thin layers and the edges of the solids"""
    return [q["shape"] for q in j.lines] + [q["shape"].exterior for q in j.solids]


def water(j):
    lines = drawn(j)
    closed = [q["shape"] for q in j.solids if q["kind"] != "water" and not q["drain"]]
    for w in j.waters:
        pts, name = w["pts"], w["name"]
        for a, b in zip(pts, pts[1:]):
            mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if min(q.distance(mid) for q in lines) > 1.0:
                yield f"{name}: no layer is drawn where the water is said to run, at {mid.x:.0f}, {mid.y:.0f}"
            if b[1] > a[1] + 0.05:
                yield f"{name}: rises on its way to the outlet, at {a[0]:.0f}, {a[1]:.0f}"
        end = Point(pts[-1])
        if any(q.contains(end) and q.exterior.distance(end) > TOUCH for q in closed):
            yield f"{name}: ends inside a part and not at an outlet"
        if w["fall"]:
            run = [(a, b) for a, b in zip(pts, pts[1:]) if abs(b[0] - a[0]) > 3 * abs(b[1] - a[1])]
            along = sum(abs(b[0] - a[0]) for a, b in run)
            down = sum(a[1] - b[1] for a, b in run)
            got = along / down if down > 0 else float("inf")
            if not 0.6 * w["fall"] <= got <= 1.25 * w["fall"]:
                yield f"{name}: the words say 1:{w['fall']}, the drawing falls 1:{got:.0f}"
            if f"1:{w['fall']}" not in j.said:
                yield f"{name}: the fall 1:{w['fall']} stands nowhere in the words"


def numbered(j):
    things = [q["shape"] for q in j.lines] + [q["shape"] for q in j.solids]
    got = sorted(n for n, _ in j.keys)
    if got != list(range(1, j.layers + 1)):
        yield f"the drawing numbers {got}, the list has {j.layers} layers"
    for n, at in j.keys:
        if min(q.distance(Point(at)) for q in things) > 4.0:
            yield f"number {n} points at nothing that is drawn"


def claimed(j):
    for name, holds in j.claims:
        if not holds(j):
            yield name


RULES = (carried, bedded, water, numbered, claimed)


def problems(j):
    return [p for rule in RULES for p in rule(j)]


# ---- what a claim may ask
def part(j, name):
    return next(q for q in j.solids if q["name"] == name)


def bare(u, v0, v1, outward=-1):
    """The face at u between v0 and v1 is left to be seen: no part and no thin layer in front of it"""

    def holds(j):
        near, far = u + outward * 0.5, u + outward * 6  # a layer cut off flush at the face covers nothing
        front = box(min(near, far), v0 + 2, max(near, far), v1 - 2)
        solid = any(q["shape"].intersection(front).area > 4 for q in j.solids if q["kind"] != "soil")
        return not solid and not any(q["shape"].intersects(front) for q in j.lines)

    return holds


def apart(a, b):
    return lambda j: part(j, a)["shape"].distance(part(j, b)["shape"]) > 5


def below(a, b):
    """The floor of a lies below the top of b"""
    return lambda j: part(j, a)["shape"].bounds[1] < part(j, b)["shape"].bounds[1] - 20


def over_the_gap(joint, a, b):
    """The joint lies right over the gap between two parts that move apart"""

    def holds(j):
        left, right = sorted((part(j, a), part(j, b)), key=lambda q: q["shape"].bounds[0])
        gap = (left["shape"].bounds[2] + right["shape"].bounds[0]) / 2
        x0, _, x1, _ = part(j, joint)["shape"].bounds
        return abs((x0 + x1) / 2 - gap) <= 4

    return holds


def laps(water_name, face, top, by):
    """The layer goes down over an upstand on its wet side: its end lies outside the face and reaches by below the top"""

    def holds(j):
        u, v = next(w for w in j.waters if w["name"] == water_name)["pts"][-1]
        return u < face and top - v >= by

    return holds


def higher(name, level, by):
    return lambda j: part(j, name)["shape"].bounds[3] >= level + by


# ---- the faults that are planted, each in one detail: the check must notice it
def move(j, name, du=0, dv=0):
    q = part(j, name)
    q["shape"] = affinity.translate(q["shape"], du, dv)


def lip(j):
    w = next(q for q in j.waters if q["name"].startswith("membrane"))
    u, v = w["pts"][-1]
    w["pts"] = [*w["pts"][:-1], (u + 20, v + 45), (u, v)]  # up over a lip, then down to the outlet
    j.lines.append(dict(shape=LineString(w["pts"])))


def behind(j):
    w = next(q for q in j.waters if q["name"].startswith("cladding"))
    w["pts"] = [(298, 330), (298, w["pts"][-1][1])]  # the wrap goes down between upstand and wall
    j.lines.append(dict(shape=LineString(w["pts"])))


def down_the_band(j):
    j.lines.append(dict(shape=LineString([(-3, -160), (-3, -20)])))


FAULTS = [
    ("wet_ground", "the bottom plate hangs 25 mm over the slab", lambda j: move(j, "bottom plate", dv=25)),
    ("threshold", "the membrane rises to a lip before its outlet", lip),
    ("wet_upper", "the floor tiles stand 12 mm off their bed", lambda j: move(j, "floor tiles", dv=12)),
    ("balcony", "the overflow spout is set above the door sill", lambda j: move(j, "spout", dv=180)),
    ("eave", "the rafter hangs 30 mm over its plate", lambda j: (move(j, "truss top chord", dv=30), move(j, "truss bottom chord", dv=30))),
    ("coping", "the movement joint moved 120 mm onto the coping", lambda j: move(j, "movement joint", du=120)),
    ("stream", "the bank soil lies lower than the water", lambda j: move(j, "bank soil", dv=-160)),
    ("base", "the membrane is turned down over the band that shall be seen", down_the_band),
    ("base", "the pipe goes through the ground beam", lambda j: move(j, "pipe", du=-120)),
    ("apron", "the wall wrap is tucked behind the upstand of the apron", behind),
]


def recorded(draw_, layers, said):
    """A detail drawn on no paper, for its record alone"""
    import sheets_details as D

    j = D.Joint(MagicMock(), 0, 0, 1, 0, 0)
    draw_(j)
    j.layers, j.said = layers, said
    return j


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/design-buildings/scripts"))
    import sheets_details as D

    by_name = {d.__name__: (d, len(t[2]), " ".join([*t[2], *t[3:]])) for d, _, _, _, t in D.JOINTS}
    found = [f"{name}: {p}" for name, spec in by_name.items() for p in problems(recorded(*spec))]
    print(f"=> {len(by_name)} details, {len(found)} problems", *found, sep="\n  ")
    missed = 0
    for name, what, plant in FAULTS:
        j = recorded(*by_name[name])
        plant(j)
        noticed = problems(j)
        missed += not noticed
        print(f"planted in {name}: {what}", *(noticed[:3] or ["NOT NOTICED"]), sep="\n  ")
    sys.exit(bool(found) or bool(missed))
