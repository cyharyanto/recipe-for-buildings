"""Every unit is asked the same questions at its border, whatever it is. No check here knows what a tap or a bed is."""

import numpy as np
from checking import Seen, check
from levels import BACK, F1, F2, FRONT
from services import JOINTS, KINDS
from units import AFTER, TODAY

from .view import CONFIGS, LEAVES, LIFTED

MEANS = {"soil": "waste", "suction": "cold", "rain out": "rain"}  # a port may be served by a pipe of another name
TOUCH = 0.06


def pipes(home, half, kind, when):
    words = (KINDS[kind][0] + " ", *JOINTS.get(kind, ()))
    return [
        s
        for s in home.config("today" if when == TODAY else {"L": "left after the split", "R": "right after the split"}[half])
        if s.group == half and s.name.startswith(words)
    ]


def near(s, p, d=TOUCH):
    return (np.array(p) >= s.lo - d).all() and (np.array(p) <= s.hi + d).all()


def joined(solids, d=0.004):
    """Groups of pipes that touch each other"""
    lo, hi = np.array([s.lo for s in solids]) - d, np.array([s.hi for s in solids]) + d
    group = list(range(len(solids)))

    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    for i in range(len(solids)):
        for j in np.nonzero(((lo[i] <= hi) & (hi[i] >= lo)).all(1))[0]:
            group[root(int(j))] = root(i)
    return [root(i) for i in range(len(solids))]


@check("What a unit needs arrives there, and what it gives leaves", serves=["services", "each-configuration"])
def ports(home):
    asked = 0
    for name, (halves, when) in CONFIGS.items():
        for half in halves:
            groups = {}
            for unit in home.units_in(name):
                if unit["half"] != half:
                    continue
                for what, p in unit["ports"]:
                    kind = MEANS.get(what, what)
                    if kind not in KINDS:
                        yield f"{name}: {unit['name']} asks for {what}, and nobody knows what that is"
                        continue
                    asked += 1
                    if kind not in groups:
                        S = pipes(home, half, kind, when)
                        groups[kind] = (S, joined(S) if S else [])
                    S, g = groups[kind]
                    there = {g[i] for i, s in enumerate(S) if near(s, p) and s.name.startswith(KINDS[kind][0])}
                    if not there:
                        yield f"{name}, {half}: {unit['name']} has no {what} at {np.round(p, 2).tolist()}"
                        continue
                    word = home.sources.get(kind, "")
                    line = [s for i, s in enumerate(S) if g[i] in there]
                    if word:
                        ends = [s for s in home if s.group == half and s.name.startswith(word)]
                        if unit["name"].startswith(word):
                            continue
                        if not any((s.lo <= e.hi + 0.03).all() and (s.hi >= e.lo - 0.03).all() for s in line for e in ends):
                            yield f"{name}, {half}: the {what} of {unit['name']} never reaches {word}"
                    elif kind == "air":
                        if not any(s.hi[1] > BACK + 0.05 or s.lo[1] < 4.98 and s.lo[2] < 3.3 for s in line):
                            yield f"{name}, {half}: the air of {unit['name']} does not leave the house"
                    elif kind == "overflow":  # somebody has to see it: it ends low, over the garden or over the floor of a bath
                        low = min(s.lo[2] for s in line)
                        if not any(-0.05 < low - z < 0.15 for z in (0.10, F1, F2)):
                            yield f"{name}, {half}: the overflow of {unit['name']} ends {low:.2f} m high, where nobody sees it"
                    elif kind == "condensate":
                        rain = [s for s in home if s.group == half and s.name.startswith("Pipa air hujan")]
                        low = min(line, key=lambda s: s.lo[2])
                        outside = low.lo[2] < 0.3 and not (FRONT < low.middle[1] < BACK)
                        if not outside and not any((s.lo <= r.hi + 0.01).all() and (s.hi >= r.lo - 0.01).all() for s in line for r in rain):
                            yield f"{name}, {half}: what drips from {unit['name']} ends in the air at {low.lo.round(2).tolist()}"
    yield Seen(f"{asked} connections followed to their other end")


@check("The space that a unit needs is free: to use it, to move it, to look after it", serves=["real-use", "real-sizes", "maintenance", "each-configuration"])
def spaces(home):
    asked = 0
    words = tuple(w + " " for w, *_ in KINDS.values())
    for name in CONFIGS:
        solids = home.config(name)
        lo, hi = np.array([s.lo for s in solids]), np.array([s.hi for s in solids])
        service = [s for s in solids if s.name.startswith(words)]
        for unit in home.units_in(name):
            own = {id(s) for s in home.of(unit)}
            if not own:
                yield f"{name}: {unit['half']} {unit['name']} is planned and not in the model"
                continue
            own |= {id(s) for s in service for _, p in unit["ports"] if near(s, p, 0.25)}  # its own pipes may stand before it
            for what, why, box in unit["spaces"]:
                if what == "wet":
                    continue
                asked += 1
                a, b = np.array(box[::2]) + 0.008, np.array(box[1::2]) - 0.008
                for i in np.nonzero(((lo < b) & (hi > a)).all(1))[0]:
                    s = solids[i]
                    if id(s) in own or (what != "move" and s.name.endswith(LEAVES)) or (what == "care" and LIFTED(s)):
                        continue
                    litres = home.shares(s, (a[0], b[0], a[1], b[1], a[2], b[2]))
                    if litres > 0.05:
                        over = np.minimum(s.hi, b) - np.maximum(s.lo, a)
                        yield f"{name}: {unit['half']} {unit['name']}, {why}: {s.group} {s.name} takes {(over * 1000).round().astype(int).tolist()} mm of it"
    yield Seen(f"{asked} spaces around units looked into")


@check("Every unit stands where its border was drawn", serves=["files", "real-use"])
def in_place(home):
    """What a unit needs is asked at the place of the design. So its body in the file has to be there too."""
    from solids import COMP, INST, flatten

    n = 0
    for u in home.units:
        i = INST[f"{u['half']}|{u['name']}"]
        pts = np.array([p for _, _, _, ring, vec, _ in flatten(i["comp"], np.array(i["M"])) for q in ring for p in (q, tuple(a + b for a, b in zip(q, vec)))])
        own = home.of(u)
        if not own:
            yield f"{u['half']} {u['name']} is not in the file"
            continue
        n += 1
        lo, hi = np.min([s.lo for s in own], 0), np.max([s.hi for s in own], 0)
        off = max(abs(lo - pts.min(0)).max(), abs(hi - pts.max(0)).max())
        if off > 0.002:
            yield f"{u['half']} {u['name']} lies {off * 1000:.0f} mm from where it was drawn, or has another size"
    yield Seen(f"{n} units compared with the file; {len(COMP)} components")


@check("Something real holds every unit", serves=["services", "safety"])
def held(home):
    asked = 0
    for name in CONFIGS:
        solids = home.config(name)
        lo, hi = np.array([s.lo for s in solids]), np.array([s.hi for s in solids])

        def inside(p, d=0.0, skip=()):
            return [solids[i] for i in np.nonzero(((lo - d <= p) & (hi + d >= p)).all(1))[0] if id(solids[i]) not in skip]

        for unit in home.units_in(name):
            own = home.of(unit)
            if not own:
                continue
            asked += 1
            skip = {id(s) for s in own}
            a, b = np.min([s.lo for s in own], 0), np.max([s.hi for s in own], 0)
            if unit["held"] == "ground" and a[2] < 0:
                continue  # it lies in the earth
            if unit["held"] in ("floor", "ground"):
                feet = [s for s in own if s.lo[2] < a[2] + 0.03]
                points = [(x, y) for s in feet for x in (s.lo[0] + 0.004, s.hi[0] - 0.004) for y in (s.lo[1] + 0.004, s.hi[1] - 0.004)]
                loose = [p for p in points if not any(-0.03 <= a[2] - s.hi[2] <= 0.03 or s.lo[2] < a[2] < s.hi[2] for s in inside((*p, a[2]), 0.03, skip))]
                if len(loose) > (0 if unit["held"] == "floor" else len(points) // 3):
                    yield f"{name}: {unit['half']} {unit['name']} stands on nothing at {np.round(loose[0], 2).tolist()}, {a[2]:.2f} m high"
            else:
                probe = {"wall": 0.012, "ceiling": 0.012, "rafters": 0.012}[unit["held"]]
                touching = [s for i, s in enumerate(solids) if id(s) not in skip and (lo[i] <= b + probe).all() and (hi[i] >= a - probe).all()]
                if unit["held"] == "rafters":  # the rafters above the ceiling carry it, and a check of its own looks at each hook
                    touching = [s for s in solids if s.name.startswith("Kasau") and s.group == unit["half"]]
                elif unit["held"] == "ceiling":
                    touching = [s for s in touching if s.lo[2] >= b[2] - 0.03 or s.hi[2] > b[2] + 0.02]
                else:
                    touching = [s for s in touching if s.hi[2] - s.lo[2] > 0.25 and not s.name.startswith("Pipa")]
                if unit["held"] == "wall":  # a wall with an opening just there holds nothing
                    touching = [s for s in touching if home.shares(s, (a[0] - probe, b[0] + probe, a[1] - probe, b[1] + probe, a[2], b[2])) > 0.001]
                if not touching:
                    yield f"{name}: {unit['half']} {unit['name']} hangs on nothing"
    yield Seen(f"{asked} units, each with what is under or behind it")


@check("Water, gas and electricity keep apart", serves=["safety"])
def apart(home):
    asked = 0
    for name in CONFIGS:
        units = home.units_in(name)
        wet = [(u, box) for u in units for what, _, box in u["spaces"] if what == "wet"]
        for u in units:
            if u["apart"] and any(k == "wet" for k, _ in u["apart"]):
                asked += 1
                at = np.array(u["ports"][0][1])
                for v, box in wet:
                    if v["half"] == u["half"] and v["room"] == u["room"] and (at > np.array(box[::2])).all() and (at < np.array(box[1::2])).all():
                        yield f"{name}: {u['half']} {u['name']} is within reach of the water of {v['name']}"
            for what, least in u["apart"]:
                if what == "wet":
                    continue
                here = np.mean([p for _, p in u["ports"]], 0)
                for v in units:
                    if v is u or v["half"] != u["half"]:
                        continue
                    for k, p in v["ports"]:
                        if k == what and np.linalg.norm(here - np.array(p)) < least:
                            yield f"{name}: {u['half']} {u['name']} is {np.linalg.norm(here - np.array(p)):.2f} m from the {what} of {v['name']}, and needs {least}"
    yield Seen(f"{asked} switches, sockets and boxes held against every place where water splashes")


@check("Every circuit carries what hangs on it", serves=["services", "mistakes"])
def circuits(home):
    for name, (half, ampere, watts) in home.circuits.items():
        if watts > 0.8 * 230 * ampere:
            yield f"{name}: {watts:.0f} W on {ampere} A, where {0.8 * 230 * ampere:.0f} W is 80 %"
    lonely = [f"{u['half']} {u['name']}" for u in home.units if u["watts"] and not u["circuit"]]
    yield from (f"{n} uses power and hangs on no circuit" for n in lonely)
    yield Seen(f"{len(home.circuits)} circuits in both halves; the fullest {max(w / (230 * a) for _, a, w in home.circuits.values()):.0%} of its breaker")


assert F1 < F2 and AFTER
