#!/usr/bin/env python3
"""Checks of power, light, data, alarms, cooling and air on the finished model.   python3 dry_checks.py MODEL.json [--planted] [--report FOLDER]

Everything is read from the model: where each point is, what it is (from its name and its component's name), which conduits reach it, what stands
around it. plan.py is used only for the rectangle of each room. Every check comes with a fault that is planted into a copy of the model, and
--planted shows that the check notices it. The numbers that a rule names are "assumed" (from memory of the named standard) unless said otherwise.
"""

import copy
import heapq
import itertools
import json
import math
import pathlib
import re
import sys

import climate
import dry
import plan as P
from shapely.geometry import Point, Polygon, box

STANDARD = json.loads((pathlib.Path(__file__).parent.parent / "standards" / "australia.json").read_text())["values"]
PIN = {k[5:]: v["value"] for k, v in STANDARD.items() if k.startswith("plug.")}
WET = {k[4:]: v["value"] for k, v in STANDARD.items() if k.startswith("wet.")}
NAME = re.compile(r"^(Socket|Switch|Data|Light|Smoke|Heat|Isolator|Point|Camera|Call|Chime|Intercom|Sensor|Fan|Exhaust|Charger|Motor) (\d+) \[(\w+)\] (.+)$")
SERVICE = ("30 ", "31 ", "32 ", "33 ", "34 ")
ROOM = dict(P.ROOMS)
ROOM["Closed way"] = (P.W1, P.W2, P.F1, P.WEST2 + 5, P.M)
LIMITS = dict(
    # lux, mean on the working plane of the room with every light of the room on at full; a dimmer brings it down. After AS/NZS 1680, assumed
    room={
        "Reception": 80,
        "Entrance": 80,
        "Helper": 70,
        "Guests": 70,
        "Grandparents": 90,
        "Suite 1": 70,
        "Suite 2": 70,
        "Parents": 70,
        "Upper room": 80,
        "Living": 80,
        "Kitchen": 150,
        "Second kitchen": 150,
        "Laundry, technical": 150,
        "Helper's bath": 100,
        "Guests' bath": 100,
        "Grandparents' bath": 150,
        "Bath 1": 100,
        "Bath 2": 100,
        "Parents' bath, dressing": 100,
        "WC": 80,
        "WC at the dining place": 80,
        "Upper bath": 100,
        "Upper hall": 50,
        "Closed way": 40,
        "Dining, half outside": 40,
    },
    bench=300,  # lux on the benches of the kitchens
    table=100,  # lux on the long table
    way_mean=20,  # lux on paths, ramps and steps outside when lit: chosen for old eyes, twice the usual of a home
    way_least=5,
    night=(0.3, 15),  # lux from night lights alone on the way from bed to bath: enough to see the floor, not enough to wake
    glare=1.0,  # lux on a vertical face at the side boundaries from all outdoor lights (AS/NZS 4282, dark residential area, assumed)
    demand=80,  # A on each of three phases
    drop=5.0,  # % of 230 V from the switchboard to the farthest point (AS/NZS 3000 clause 3.6, assumed)
)
# current a cable of copper carries, two loaded cores in conduit in a warm roof space, A (AS/NZS 3008, conservative, assumed)
CARRIES = {1.5: 13, 2.5: 20, 4.0: 27, 6.0: 34, 10.0: 46, 16.0: 62}
MV = {1.5: 29.0, 2.5: 17.5, 4.0: 10.9, 6.0: 7.3, 10.0: 4.3, 16.0: 2.7}  # mV per A and m, single phase
SUBMAIN = {"DB-S": (10.0, 63), "DB-D": (16.0, 63), "DB-P": (10.0, 40)}
DIVERSITY = dict(lights=1.0, sockets=0.3, fixed=1.0)


def corners(p):
    v = p["vec"]
    return [tuple(q[i] + v[i] * t for i in range(3)) for q in p["outline"] for t in (0, 1)]


def bbox(parts):
    pts = [c for p in parts for c in corners(p)]
    return [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]


def inside(pt, p):
    o, v = p["outline"], p["vec"]
    a, b, c = o[0], o[1], o[2]
    for k in range(2, len(o)):
        c = o[k]
        n = (
            (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]),
            (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]),
            (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]),
        )
        if sum(abs(x) for x in n) > 1e-9:
            break
    den = sum(v[i] * n[i] for i in range(3))
    if abs(den) < 1e-12:
        return False
    t = sum((pt[i] - a[i]) * n[i] for i in range(3)) / den
    if not -1e-6 <= t <= 1 + 1e-6:
        return False
    q = [pt[i] - t * v[i] for i in range(3)]
    d = max(range(3), key=lambda i: abs(n[i]))
    two = lambda r: tuple(r[i] for i in range(3) if i != d)
    poly = Polygon([two(r) for r in o], [[two(r) for r in h] for h in p.get("holes", [])])
    return poly.buffer(1e-4).contains(Point(two(q)))


class Model:
    def __init__(s, data):
        s.data = data
        s.parts = data["parts"]
        s.comp = {c["name"]: c for c in data["components"]}
        s.inst = {f"{i['group']}|{i['name']}": i for i in data["instances"]}
        s.of = {}
        for p in s.parts:
            p["_box"] = bbox([p])
            if "inst" in p:
                s.of.setdefault(p["inst"], []).append(p)
        s.points = []
        for key, i in s.inst.items():
            m = NAME.match(i["name"])
            if m and key in s.of:
                kind, pid, cir, room = m.groups()
                s.points.append(
                    dict(
                        kind=kind,
                        id=pid,
                        circuit=cir,
                        room=room,
                        comp=i["comp"],
                        key=key,
                        parts=s.of[key],
                        box=bbox(s.of[key]),
                        M=i["M"],
                        name=i["name"],
                        tag=i["tag"],
                    )
                )
        s.breakers = {}
        for p in s.parts:
            m = re.match(r"^Breaker \[(\w+)\] (\d+)A ([\d.]+)mm2 ph(\d+) (.+?) (essential )?on ([\w-]+), (.+)$", p["name"])
            if m:
                n, amps, mm2, ph, rcd, ess, board, what = m.groups()
                s.breakers[n] = dict(amps=int(amps), mm2=float(mm2), phase=int(ph), rcd=rcd, essential=bool(ess), board=board, what=what)
        s.boards = {p["name"].split()[1]: p for p in s.parts if re.match(r"^Board [\w-]+$", p["name"])}

    def named(s, pattern):
        r = re.compile(pattern)
        return [p for p in s.parts if r.search(p["name"])]

    def things(s, pattern):
        """The parts of each thing whose name fits, one group for each thing"""
        r, out = re.compile(pattern), {}
        for p in s.parts:
            m = r.search(p["name"])
            if m:
                out.setdefault(m.group(1), []).append(p)
        return {k: bbox(v) for k, v in out.items()}

    def near(s, pt, tags=None, r=0.0):
        for p in s.parts:
            lo, hi = p["_box"]
            if all(lo[i] - r - 1e-6 <= pt[i] <= hi[i] + r + 1e-6 for i in range(3)) and (tags is None or p["tag"][:2] in tags):
                yield p

    def segments(s, pattern):
        """Conduits and pipes: (name, one end, other end)"""
        out = []
        r = re.compile(pattern)
        for p in s.parts:
            m = r.match(p["name"])
            if m:
                o, v = p["outline"], p["vec"]
                a = tuple(sum(q[i] for q in o) / len(o) for i in range(3))
                out.append((m, a, tuple(a[i] + v[i] for i in range(3)), p))
        return out

    def lamps(s):
        out = []
        for p in s.points:
            m = re.match(r"^Light (\w+) (\d+)lm (\d+)W (\d+)K n(\d+)(?: L([\d.]+))?", p["comp"])
            if p["kind"] != "Light" or not m:
                continue
            code, lm, watt, k, n, length = m.groups()
            M = p["M"]
            origin = (M[0][3], M[1][3], M[2][3])
            out_y = (M[0][1], M[1][1], M[2][1])
            along = (M[0][0], M[1][0], M[2][0])
            if code in ("STEP", "NIGHT", "MIR", "POOL"):
                axis = [out_y[0] * 0.6, out_y[1] * 0.6, -1.0]
            elif code == "COVE":
                axis = [0, 0, 1]
            else:
                axis = [0, 0, -1]
            L = math.hypot(*axis)
            at = list(origin)
            if code == "RD":
                at = [origin[i] + 0.12 * out_y[i] for i in range(3)]
            if code in ("WALL", "STEP", "NIGHT", "MIR", "POOL"):
                at = [origin[i] + 0.05 * out_y[i] for i in range(3)]
            if code == "PD":
                at = [origin[0], origin[1], origin[2] - 0.2]
            out.append(
                dict(p, code=code, lm=int(lm), watt=int(watt), k=int(k), n=int(n), length=float(length or 0), at=at, along=along, axis=[a / L for a in axis])
            )
        return out


# ---------------------------------------------------------------- light
def direct(lamps, pt, normal=(0, 0, 1)):
    E = 0.0
    for q in lamps:
        if q["code"] == "COVE":
            continue
        k = 8 if q["length"] > 0.3 else 1
        for i in range(k):
            at = [q["at"][j] + (q["along"][j] * q["length"] * ((i + 0.5) / k - 0.5) if k > 1 else 0) for j in range(3)]
            d = [pt[j] - at[j] for j in range(3)]
            r2 = sum(c * c for c in d)
            if r2 < 0.04:
                r2 = 0.04
            r = math.sqrt(r2)
            cos = sum(d[j] * q["axis"][j] for j in range(3)) / r
            if d[2] > 0 and q["code"] in ("STEP", "NIGHT", "WALL", "RAIL", "PDT"):
                continue  # shielded: nothing above the horizontal
            inc = -sum(d[j] * normal[j] for j in range(3)) / r
            if cos <= 0 or inc <= 0:
                continue
            E += (q["n"] + 1) * q["lm"] / k / (2 * math.pi) * cos ** q["n"] * inc / r2
    return E


OPEN_ROOMS = ("Dining, half outside",)


def room_light(m, room, lamps):
    x0, x1, y0, y1, floor = ROOM[room]
    here = [q for q in lamps if q["room"] == room and q["code"] != "NIGHT"]
    plane = floor + 0.75
    pts = [(x0 + 0.25 + (x1 - x0 - 0.5) * i / 7, y0 + 0.25 + (y1 - y0 - 0.5) * j / 9, plane) for i in range(8) for j in range(10)]
    E = [direct(here, q) for q in pts]
    w, l, h = x1 - x0, y1 - y0, 2.8
    area = 2 * w * l + 2 * h * (w + l)
    rho = 0.15 if room in OPEN_ROOMS else 0.5
    flux = sum(q["lm"] * (0.8 if q["code"] == "COVE" else 1) for q in here)
    return sum(E) / len(E) + flux * rho / (area * (1 - rho))


BENCH = {  # where one cuts: points on the bench
    "Kitchen": [(x, 29.95, P.D + 0.91) for x in (7.0, 7.6, 8.2, 8.8, 9.4, 10.0, 10.6)],
    "Second kitchen": [(2.45, y, P.D + 0.91) for y in (27.0, 27.6, 28.2)],
}


def ways():
    out = {}
    line = lambda pts, z: [(x, y, z(y)) for x, y in pts]
    out["path from the gate"] = line([(x, 1.2 + 0.4 * k) for k in range(18) for x in (13.2, 13.9)], lambda y: min(0.2, 0.195 * y / 6))
    out["ramps and way along the water"] = [(x, 8.9 + 0.5 * k, P.gallery(8.9 + 0.5 * k)) for k in range(61) for x in (15.4, 15.9)]
    z = [(P.FRONT, 0.19), (17.4, P.M - 0.05), (19.5, P.M - 0.05), (28.4, P.D - 0.05), (31.2, P.D - 0.05), (P.STEPS_END, P.GARDEN)]

    def side(y):
        for (a, za), (b, zb) in zip(z, z[1:]):
            if y <= b:
                return za + (zb - za) * (y - a) / (b - a)
        return P.GARDEN

    out["side way"] = [(x, 9.5 + 0.5 * k, side(9.5 + 0.5 * k)) for k in range(59) for x in (0.9, 1.4)]
    out["way across the court"] = [(x, y, P.M) for x in (6.9, 7.8, 8.7, 9.6, 10.6) for y in (20.4, 20.85, 21.3)]
    return out


NIGHT_WAYS = {
    "grandparents to their bath": (P.M, [(13.2, 25.8), (13.9, 25.0), (14.3, 23.9), (14.1, 22.5), (13.5, 22.4), (12.6, 22.6)]),
    "parents to their bath": (P.D, [(5.4, 36.8), (5.9, 36.0), (6.0, 35.3), (6.0, 34.5), (5.3, 33.6), (4.3, 33.0)]),
    "upper room to its bath": (P.U, [(8.2, 33.0), (7.9, 31.7), (7.9, 30.6), (8.6, 30.9), (9.6, 30.7)]),
    "helper to her bath": (P.A, [(3.5, 14.0), (4.3, 13.0), (4.6, 12.5), (5.3, 12.4)]),
    # from beside the bed, or where it stands in another way of living, to the bath and to the door
    "suite 1 to its bath": (P.M, [(5.05, 16.6), (4.4, 17.6), (3.4, 18.4), (2.75, 19.3)]),
    "suite 1 to its door": (P.M, [(5.05, 16.6), (5.0, 17.4), (5.2, 17.8)]),
    "suite 2 to its bath": (P.M, [(4.9, 25.3), (4.9, 23.9), (4.9, 22.9), (4.86, 22.3)]),
    "suite 2 to its door": (P.M, [(4.9, 25.3), (4.9, 23.9), (5.2, 23.05)]),
}


# ---------------------------------------------------------------- the checks
def check_circuits(m):
    out = []
    for p in m.points:
        b = m.breakers.get(p["circuit"])
        if not b:
            out.append(f"{p['name']}: no breaker for circuit {p['circuit']}")
        elif b["board"] not in m.boards:
            out.append(f"{p['name']}: no board {b['board']}")
    if len(m.points) < 250:
        out.append(f"only {len(m.points)} points in the model")
    return out


def joints():
    """One name for one place: the ends of two lengths are the same joint when they lie within 4 mm, however their numbers round"""
    seen = {}

    def joint(c):
        cell = tuple(math.floor(v / 0.01) for v in c)
        for d in itertools.product((-1, 0, 1), repeat=3):
            for q in seen.get(tuple(cell[i] + d[i] for i in range(3)), ()):
                if math.dist(q, c) < 0.004:
                    return q
        q = tuple(float(v) for v in c)
        seen.setdefault(cell, []).append(q)
        return q

    return joint


def check_reach(m):
    """A conduit that lists the circuit runs from the board to each point"""
    out = []
    power = m.segments(r"^Conduit (\d+) \{(.*)\}$")
    data = m.segments(r"^Data conduit (\d+) \{(.*)\}$")
    rack = bbox(m.named(r"^Communications cupboard"))
    for is_data, segs in ((False, power), (True, data)):
        near, joint = {}, joints()
        for mm, a, b, _ in segs:
            what = set(mm.group(2).split(","))
            ka, kb = joint(a), joint(b)
            for w in what:
                near.setdefault(w, {}).setdefault(ka, []).append(kb)
                near.setdefault(w, {}).setdefault(kb, []).append(ka)
        for p in m.points:
            wired = p["kind"] not in ()
            data_point = p["tag"].startswith("33") and p["kind"] not in ("Smoke", "Heat")
            if not wired or data_point != is_data or p["kind"] == "Meter":
                continue
            key = f"D{p['id']}{p['kind'][:2]}" if is_data else p["circuit"]
            g = near.get(key, {})
            lo, hi = p["box"]
            o = tuple(p["M"][i][3] for i in range(3))
            if p["comp"].startswith("Light PD"):  # fed at the top of its cord
                o = next((o[0], o[1], q["_box"][1][2]) for q in m.named(r"^Cord of") if math.dist(o[:2], q["_box"][0][:2]) < 0.05)
            flex = [
                q["_box"]
                for q in m.named(r"^Flex of")
                if p["kind"] == "Light" and math.dist(o, (q["_box"][1][0], (q["_box"][0][1] + q["_box"][1][1]) / 2, q["_box"][1][2])) < 0.02
            ]
            if flex:  # fed by a flex from the wall below
                o = (flex[0][0][0], o[1], flex[0][0][2])
            start = [n for n in g if math.dist(n, o) < 0.06]
            if not start and p["comp"].split()[1:2] in (["RAIL"], ["COVE"], ["STRIP"]):  # a long fitting is fed anywhere along it
                start = [n for n in g if all(lo[i] - 0.13 <= n[i] <= hi[i] + 0.13 for i in range(3))]
            if not start and p["kind"] in ("Light", "Fan", "Smoke", "Heat", "Exhaust", "Point", "Call"):
                # a fitting under a ceiling is wired through its cut hole: the conduit ends on the far side of that ceiling
                start = [n for n in g if math.dist(n[:2], o[:2]) < 0.06 and 0 < n[2] - o[2] <= 0.13]
            if not start:
                out.append(f"{p['name']}: no conduit of {key} ends at it")
                continue
            if is_data:
                goal = rack
            else:
                b = m.breakers.get(p["circuit"])
                if not b or b["board"] not in m.boards:
                    continue
                goal = bbox([m.boards[b["board"]]])
            seen, stack, ok = set(start), list(start), False
            while stack:
                n = stack.pop()
                if all(goal[0][i] - 0.15 <= n[i] <= goal[1][i] + 0.15 for i in range(3)):
                    ok = True
                    break
                for k in g.get(n, []):
                    if k not in seen:
                        seen.add(k)
                        stack.append(k)
            if not ok:
                out.append(f"{p['name']}: the conduit does not reach its {'rack' if is_data else 'board'}")
    return passed_on(m, out)


def passed_on(m, out):
    """Strips that stand end to end pass their feed on in their channel: one of them that a conduit reaches feeds the next"""
    strips = [p for p in m.points if p["comp"].split()[1:2] == ["RAIL"]]
    dry_ = {p["name"] for p in strips if any(line.startswith(p["name"] + ": no conduit") for line in out)}
    while True:
        fed = [q for q in strips if q["name"] not in dry_]
        near = lambda p, q: (
            p["circuit"] == q["circuit"] and all(p["box"][0][i] - 0.25 <= q["box"][1][i] and q["box"][0][i] - 0.25 <= p["box"][1][i] for i in range(3))
        )
        new_ = {p["name"] for p in strips if p["name"] in dry_ and any(near(p, q) for q in fed)}
        if not new_:
            return [line for line in out if not any(line.startswith(n + ": no conduit") for n in {p["name"] for p in strips} - dry_)]
        dry_ -= new_


WALL_KINDS = ("Socket", "Switch", "Data", "Isolator", "Call", "Chime", "Intercom", "Sensor", "Charger")


def on_a_wall(p):
    M = p["M"]
    return abs(M[2][1]) < 0.5 and not (abs(M[0][0] - 1) < 1e-6 and abs(M[1][1] - 1) < 1e-6 and p["comp"].startswith("Call pull"))


def check_backed(m):
    """A thing on a wall has something solid behind it, and a thing on a ceiling something above it"""
    out = []
    ok = ("02", "03", "05", "06", "08", "09", "11", "13", "14", "33", "40", "41")
    for p in m.points:
        M = p["M"]
        o = [M[i][3] for i in range(3)]
        ny = [M[i][1] for i in range(3)]
        flat = (
            p["kind"] in ("Smoke", "Heat", "Fan", "Exhaust")
            or re.match(r"Light (DL|DLW|DLK) ", p["comp"]) is not None
            or re.search("access point, ceiling|pull cord", p["comp"]) is not None
        )
        if p["kind"] == "Light" and p["comp"].split()[1] in ("RAIL", "PD", "PDT", "NIGHT", "STEP", "POOL"):
            continue  # under a rail, on a cord, or set into the floor's edge: checked by eye on the sheets
        probes = []
        if flat:
            probes = [(o[0], o[1], o[2] + d) for d in (0.01, 0.03, 0.06)]
        elif p["kind"] in WALL_KINDS or (p["kind"] == "Light" and p["comp"].split()[1] in ("WALL", "MIR", "RD", "STRIP")):
            probes = [(o[0] - ny[0] * d, o[1] - ny[1] * d, o[2]) for d in (0.015, 0.04, 0.09, 0.13)]
        else:
            continue
        if not any(inside(q, s) for q in probes for s in m.near(q, ok) if s.get("inst") != p["key"]):
            out.append(f"{p['name']}: nothing solid {'above' if flat else 'behind'} it at {o[0]:.2f}, {o[1]:.2f}, {o[2]:.2f}")
    return out


def check_free(m):
    """Nothing stands before a socket or switch: no door, no cupboard, no furniture, and it is not buried in a wall"""
    out = []
    for p in m.points:
        if p["kind"] not in ("Socket", "Switch", "Data", "Isolator", "Call", "Intercom", "Chime"):
            continue
        if re.search("in the cupboard|in the tall|over the hood|Call pull", p["comp"]):
            continue
        M = p["M"]
        o = [M[i][3] for i in range(3)]
        ny, nx = [M[i][1] for i in range(3)], [M[i][0] for i in range(3)]
        for d in (0.04, 0.10):
            for side in (-0.03, 0.03):
                q = [o[i] + ny[i] * d + nx[i] * side for i in range(3)]
                hits = [
                    s["name"]
                    for s in m.near(q)
                    if (s["tag"][:2] in ("03", "04", "08", "09", "11", "40") or s["name"].startswith(("Curtain", "Photograph", "Picture", "Hook")))
                    and s.get("inst") != p["key"]
                    and inside(q, s)
                ]
                if hits:
                    out.append(f"{p['name']}: covered by {hits[0]}")
                    break
            else:
                continue
            break
    return out


def check_behind_door(m):
    """No switch hides behind the leaf of the door beside it"""
    out = []
    switches = [p for p in m.points if p["kind"] == "Switch"]
    for key, i in m.inst.items():
        if not i["comp"].startswith("Door ") or key not in m.of:
            continue
        w = float(i["comp"].split()[1]) / 1000
        M = i["M"]
        hinge = [M[0][3], M[1][3], M[2][3]]
        leaf = (M[0][0], M[1][0])
        for c in ((-leaf[1], leaf[0]), (leaf[1], -leaf[0])):  # where the door closes to
            probe = (hinge[0] + c[0] * w / 2, hinge[1] + c[1] * w / 2, hinge[2] + 1.0)
            if not any(inside(probe, s) for s in m.near(probe, ("03",))):
                closed = c
                break
        else:
            continue
        for p in switches:
            o = [p["M"][j][3] for j in range(3)]
            d = (o[0] - hinge[0], o[1] - hinge[1])
            along = -(d[0] * closed[0] + d[1] * closed[1])  # from the hinge away from the opening
            out_ = d[0] * leaf[0] + d[1] * leaf[1]  # to the side the door swings to
            # from just before the plate to just before the hinge, both clear of the face of the wall that they stand on
            start = (o[0] + 0.03 * p["M"][0][1], o[1] + 0.03 * p["M"][1][1])
            end = (hinge[0] + 0.06 * leaf[0], hinge[1] + 0.06 * leaf[1])
            between = [(start[0] + (end[0] - start[0]) * k / 12, start[1] + (end[1] - start[1]) * k / 12, o[2]) for k in range(13)]
            if any(inside(q, s) for q in between for s in m.near(q, ("03",))):
                continue  # a wall lies between: the switch is in another room
            if 0 < along < w and 0 < out_ < 0.25 and abs(o[2] - hinge[2] - 1.0) < 0.6:
                out.append(f"{p['name']}: behind the leaf of {i['name']}")
    return out


def floor_under(m, pt):
    best = None
    for p in m.parts:
        if p["tag"][:2] not in ("01", "02"):
            continue
        lo, hi = p["_box"]
        if lo[0] - 0.12 <= pt[0] <= hi[0] + 0.12 and lo[1] - 0.12 <= pt[1] <= hi[1] + 0.12 and hi[2] <= pt[2] + 0.02 and (best is None or hi[2] > best):
            best = hi[2]
    return best


def check_height(m):
    """Switches between 0.9 and 1.35 m (a hand at the door or in a wheelchair), sockets that one uses between 0.3 and 1.3 m"""
    out = []
    for p in m.points:
        if p["kind"] not in ("Switch", "Socket", "Isolator", "Intercom", "Call"):
            continue
        o = [p["M"][j][3] for j in range(3)]
        if p["room"] in ROOM:
            floor = ROOM[p["room"]][4] if p["room"] != "Closed way" else (P.M if o[1] < 26.6 else P.D if o[1] > 27.8 else P.M - 0.75 * (o[1] - 26.6) / 1.2)
        else:
            floor = floor_under(m, (o[0], o[1], o[2]))
        if floor is None:
            continue
        h = o[2] - floor
        comp = p["comp"]
        if p["kind"] == "Switch" and not 0.88 <= h <= 1.35:
            out.append(f"{p['name']}: {h:.2f} m above its floor")
        if p["kind"] == "Isolator" and not 0.6 <= h <= 1.85:
            out.append(f"{p['name']}: {h:.2f} m above its floor")
        if p["kind"] == "Intercom" and not 0.9 <= h <= 1.7:
            out.append(f"{p['name']}: {h:.2f} m above its floor")
        if (
            p["kind"] == "Socket"
            and not re.search("fridge|hood|in the cupboard|in the tall|Floor box", comp)
            and p["room"] != "Room of the pond"
            and not 0.3 <= h <= 1.35
        ):
            out.append(f"{p['name']}: {h:.2f} m above its floor")
        if p["kind"] == "Socket" and re.search("fridge|in the cupboard|in the tall", comp):
            alone = sum(q["circuit"] == p["circuit"] for q in m.points) == 1  # a circuit of its own: its breaker takes it off the supply
            if not alone and not any(q["kind"] == "Isolator" and q["circuit"] == p["circuit"] and q["room"] == p["room"] for q in m.points):
                out.append(f"{p['name']}: out of reach and no isolator for it")
    return out


def dist_box(o, b):
    return math.hypot(max(b[0][0] - o[0], 0, o[0] - b[1][0]), max(b[0][1] - o[1], 0, o[1] - b[1][1]))


def flat(o, b):
    """Distance in plan from a point to the footprint of a box"""
    return math.hypot(max(b[0][0] - o[0], 0, o[0] - b[1][0]), max(b[0][1] - o[1], 0, o[1] - b[1][1]))


def check_shape(m):
    """Every power point shows what it is: two slots as a V upside down and an upright earth slot below, for each outlet (AS/NZS 3112, quoted)"""
    out = []
    by = {p["name"]: p for p in m.parts}
    for p in m.points:
        if p["kind"] != "Socket":
            continue
        if "shut flush" in p["comp"]:
            continue  # its outlets are under the lid: check_floor_outlets asks about it
        o, ex, ez = ([p["M"][j][c] for j in range(3)] for c in (3, 0, 2))
        for k in range(1, 3 if "ouble" in p["comp"] else 2):
            got = {}
            for n in ("left", "right", "earth"):
                part = by.get(f"{p['name']} slot {k}, {n}")
                if part:
                    q = [(sum((v[j] - o[j]) * ex[j] for j in range(3)), sum((v[j] - o[j]) * ez[j] for j in range(3))) for v in part["outline"]]
                    a, b = max(zip(q, q[1:] + q[:1]), key=lambda e: math.dist(*e))  # its long side
                    lean = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 180  # from the upright of the plate
                    got[n] = (sum(v[0] for v in q) / len(q), sum(v[1] for v in q) / len(q), lean - 180 if lean > 90 else lean, math.dist(a, b))
            if len(got) < 3:
                out.append(f"{p['name']}: outlet {k} has no three slots")
                continue
            low, high = sorted((got["left"], got["right"]))  # by their place across the plate
            # a V upside down: the slot on the low side of x leans to the high side at its top, and the other way round
            right_shape = abs(low[2] - PIN["angle"]) < 3 and abs(high[2] + PIN["angle"]) < 3 and abs(got["earth"][2]) < 3
            if not right_shape or got["earth"][1] > min(low[1], high[1]) - 0.008 or any(abs(s[3] - PIN["blade"][0] / 1000) > 0.0006 for s in got.values()):
                out.append(f"{p['name']}: outlet {k} is not the shape of the country's plug, upright")
    return out


def walled(m, o, b):
    """Is there a wall between a point and the nearest spot of a thing"""
    q = [max(b[0][i], min(o[i], b[1][i])) for i in range(2)] + [o[2]]
    for k in range(1, 20):
        p = [o[i] + (q[i] - o[i]) * k / 20 for i in range(3)]
        if any(inside(p, s) for s in m.near(p, ("03",))):
            return True
    return False


def check_wet(m):
    """No socket near a shower, a bowl or the pool (AS/NZS 3000 zones, taken on the safe side, assumed)"""
    out = []
    showers = {p["name"]: p["_box"] for p in m.named(r"^Shower( [\w' ]+)?( \d+)?$") if p["tag"].startswith("09")}
    basins = {p["name"]: p["_box"] for p in m.named(r"^Basin( [\w' ]+)?( \d+)?$") if p["tag"].startswith("09")}
    pool = box(P.SWIM[0], P.SWIM[2], P.SWIM[1], P.SWIM[3])
    sinks = [(p["name"], p["_box"]) for p in m.named(r".* sink \d+, bowl\b.*|^Tap of .* mouth$")]
    for p in m.points:
        if p["kind"] not in ("Socket", "Switch"):
            continue
        o = [p["M"][j][3] for j in range(3)]
        for n, b in showers.items():
            if -0.1 < o[2] - b[0][2] < 2.4 and dist_box(o, b) < (0.6 if p["kind"] == "Switch" else 1.2) - 1e-3 and not walled(m, o, b):
                out.append(f"{p['name']}: {dist_box(o, b):.2f} m from {n}")
        near = [
            (flat(o, b), n) for n, b in sinks if -0.02 < o[2] - b[1][2] < 0.8 and flat(o, b) < WET["sink_side"] and not walled(m, o, b)
        ]  # beside or behind a kitchen sink or its tap
        if near and min(near)[0] < WET["sink_side"] - 1e-3:
            out.append(f"{p['name']}: {min(near)[0]:.2f} m from {min(near)[1]}")
        for n, b in basins.items():
            if -0.8 < o[2] - b[1][2] < WET["basin_above"] and flat(o, b) < WET["basin_side"] - 1e-3 and not walled(m, o, b):
                out.append(f"{p['name']}: {flat(o, b):.2f} m beside the bowl of {n}")
        if p["kind"] == "Socket":
            if Point(o[0], o[1]).distance(pool) < 2.5:
                out.append(f"{p['name']}: {Point(o[0], o[1]).distance(pool):.2f} m from the pool")
    if not showers or not basins:
        out.append("no shower or basin found in the model, so nothing was measured")
    return out


def paths(m):
    """Length of conduit from each board to the farthest point of each circuit, and from the main board to each sub-board"""
    near = {}
    for mm, a, b, _ in m.segments(r"^Conduit (\d+) \{(.*)\}$"):
        ka, kb = tuple(round(c, 2) for c in a), tuple(round(c, 2) for c in b)
        near.setdefault(ka, []).append((kb, math.dist(a, b), set(mm.group(2).split(","))))
        near.setdefault(kb, []).append((ka, math.dist(a, b), set(mm.group(2).split(","))))

    def lengths(board, key):
        goal = bbox([m.boards[board]])
        start = [n for n in near if all(goal[0][i] - 0.15 <= n[i] <= goal[1][i] + 0.15 for i in range(3))]
        dist = {n: 0.0 for n in start}
        q = [(0.0, n) for n in start]
        heapq.heapify(q)
        while q:
            d, n = heapq.heappop(q)
            if d > dist[n]:
                continue
            for k, L, what in near[n]:
                if key in what and d + L < dist.get(k, 1e9):
                    dist[k] = d + L
                    heapq.heappush(q, (d + L, k))
        return dist

    far = {}
    for n, b in m.breakers.items():
        if b["board"] not in m.boards:
            continue
        pts = [p for p in m.points if p["circuit"] == n and not (p["tag"].startswith("33") and p["kind"] not in ("Smoke", "Heat"))]
        if not pts:
            continue
        d = lengths(b["board"], n)
        got = []
        for p in pts:
            o = tuple(p["M"][i][3] for i in range(3))
            got += [v for k, v in d.items() if math.dist(k, o) < 0.06] or [0.0]
        far[n] = max(got)
    sub = {}
    for s in SUBMAIN:
        d = lengths("MSB", f"SUB-{s}")
        goal = bbox([m.boards[s]])
        got = [v for k, v in d.items() if all(goal[0][i] - 0.2 <= k[i] <= goal[1][i] + 0.2 for i in range(3))]
        sub[s] = max(got) if got else None
    return far, sub


def watts(p):
    if p["kind"] == "Light":
        mm = re.match(r"^Light \w+ \d+lm (\d+)W", p["comp"])
        return int(mm.group(1)) if mm else 0
    for word, w in (
        ("washing machine", 2200),
        ("dryer", 900),
        ("dishwasher", 2200),
        ("cooktop, second", 5500),
        ("cooktop", 7400),
        ("oven, in", 3600),
        ("fridge, in", 200),
        ("towel rail", 80),
        ("bidet", 800),
        ("Car charger", 7000),
        ("Gate motor", 200),
        ("Fan canopy", 35),
        ("Smoke", 1),
        ("Heat alarm", 1),
        ("outdoor unit", 4800),
        ("heat pump", 1100),
        ("pool pump", 1250),
        ("sewage", 3000),
        ("hood", 150),
        ("Exhaust fan", 30),
        ("access point", 12),
        ("Camera", 8),
        ("Intercom", 5),
        ("Bell", 6),
        ("Chime", 2),
        ("Call", 1),
    ):
        if word in p["comp"] and p["kind"] != "Isolator" or (p["kind"] == "Isolator" and word in p["comp"]):
            return w
    if p["comp"].startswith("Outlet for a fixed appliance, fridge"):
        return 150
    if p["comp"] == "Motion sensor":
        return 1
    if p["circuit"].startswith("PD"):
        return {"PD1": 550, "PD2": 700, "PD3": 640}[p["circuit"]]
    if p["kind"] == "Socket":
        return 2400 if "Double" in p["comp"] else 20
    return 0


def design_current(m, name):
    """What the circuit carries when the home is in use, in A. Sockets: the largest thing likely on the circuit (2.4 kW) and a little more"""
    pts = [p for p in m.points if p["circuit"] == name and p["kind"] != "Isolator"]
    iso = [p for p in m.points if p["circuit"] == name and p["kind"] == "Isolator"]
    sockets = [p for p in pts if p["kind"] == "Socket" and "Double" in p["comp"]]
    fixed = sum(watts(p) for p in pts if p not in sockets)
    if not pts:
        fixed = sum(watts(p) for p in iso)
    if name.startswith(("CK",)):
        fixed *= 0.7  # a cooktop is never all on: its diversity
    total = fixed + (2400 + 100 * len(sockets) if sockets else 0)
    b = m.breakers[name]
    if b["phase"] == 123:
        return total / (400 * math.sqrt(3) * 0.95)
    return total / 230


def check_cables(m):
    """Each breaker protects its cable, each circuit carries what is on it, and the voltage at the farthest point holds"""
    out = []
    far, sub = paths(m)
    for n, b in m.breakers.items():
        if b["amps"] > CARRIES[b["mm2"]]:
            out.append(f"{n}: breaker {b['amps']} A over a cable of {b['mm2']} mm2 that carries {CARRIES[b['mm2']]} A")
        I = design_current(m, n)
        if I > b["amps"]:
            out.append(f"{n}: {I:.1f} A on a breaker of {b['amps']} A")
        L = far.get(n)
        if L is None:
            continue
        drop = MV[b["mm2"]] * I * L / 1000 / 230 * 100 * (0.5 if b["phase"] == 123 else 1.0)
        s = b["board"]
        if s in SUBMAIN:
            if sub[s] is None:
                out.append(f"{n}: no conduit from the main board to {s}")
                continue
            mm2, amps = SUBMAIN[s]
            drop += MV[mm2] * 0.866 * amps * 0.6 * sub[s] / 1000 / 400 * 100
        if drop > LIMITS["drop"]:
            out.append(f"{n}: voltage drop {drop:.1f} % over {L:.0f} m of {b['mm2']} mm2")
    for n, b in m.breakers.items():
        sockets = [p for p in m.points if p["circuit"] == n and p["kind"] == "Socket"]
        if len(sockets) > 12:
            out.append(f"{n}: {len(sockets)} socket plates on one circuit")
        if "30 mA" not in b["rcd"]:
            out.append(f"{n}: no 30 mA residual current device")
    return out


DEMAND = {
    "N": 1,
    "L": 0.6,
    "P": 0.12,
    "W": 0.4,
    "F": 0.5,
    "CK": 0.35,
    "OV": 0.4,
    "HW": 0.6,
    "AC": 0.8,
    "EV": 0.6,
    "IT": 0.8,
    "GT": 0.2,
    "SM": 1,
    "FN": 0.7,
    "EX": 0.5,
    "SW": 0.2,
    "PD": 0.8,
    "RW": 0.3,
    "SP": 0.8,
    "PL": 0.5,
    "DW": 0.4,
}


def demand(m):
    ph = {1: 0.0, 2: 0.0, 3: 0.0}
    for n, b in m.breakers.items():
        f = next(v for k, v in sorted(DEMAND.items(), key=lambda kv: -len(kv[0])) if n.startswith(k))
        I = design_current(m, n) * f
        for k in ph:
            if b["phase"] in (k, 123):
                ph[k] += I
    return ph


def check_demand(m):
    ph = demand(m)
    out = [f"phase {k}: {v:.0f} A, over {LIMITS['demand']} A" for k, v in ph.items() if v > LIMITS["demand"]]
    if max(ph.values()) > 1.35 * min(ph.values()) + 5:
        out.append("the phases are not balanced: " + ", ".join(f"{v:.0f} A" for v in ph.values()))
    return out


def fans_of(m):
    out = []
    hubs = m.things(r"^(Ceiling fan, [\w ,]+?) hub$")
    for n, b in hubs.items():
        out.append(((b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, b[0][2], n))
    return out


def check_alarms(m):
    """Queensland: photoelectric, interconnected, in every bedroom, in the ways that join them to the rest, on each storey"""
    out = []
    smoke = [p for p in m.points if p["kind"] == "Smoke"]
    beds = m.things(r"^((?:Bed|Upper bunk|Bunk bed|Sofa bed) of [\w ]+?)(?: [\w]+)?$")
    need = {"Upper room", "Upper hall", "Closed way", "Entrance"}
    for n, b in beds.items():
        x, y, z = [(b[0][i] + b[1][i]) / 2 for i in range(3)]
        need |= {r for r, (x0, x1, y0, y1, f) in ROOM.items() if x0 < x < x1 and y0 < y < y1 and abs(b[0][2] - f) < 0.6 and r != "Closed way"}
    for r in sorted(need):
        if not any(p["room"] == r for p in smoke):
            out.append(f"{r}: no smoke alarm")
    if len([p for p in smoke if p["room"] == "Closed way"]) < 2:
        out.append("Closed way: one alarm is not enough for 16 m")
    for p in m.points:
        if p["kind"] not in ("Smoke", "Heat"):
            continue
        o = [p["M"][i][3] for i in range(3)]
        for x, y, z, n in fans_of(m):
            if math.hypot(o[0] - x, o[1] - y) < 0.65 + 0.4 and abs(z - o[2]) < 1.0:
                out.append(f"{p['name']}: {math.hypot(o[0] - x, o[1] - y):.2f} m from the middle of {n}, within 0.4 m of its blades")
        x0, x1, y0, y1, _ = ROOM[p["room"]]
        if min(o[0] - x0, x1 - o[0], o[1] - y0, y1 - o[1]) < 0.3:
            out.append(f"{p['name']}: closer than 0.3 m to a wall")
    return out


def check_light(m):
    out = []
    lamps = m.lamps()
    for room, least in LIMITS["room"].items():
        E = room_light(m, room, lamps)
        if E < least:
            out.append(f"{room}: {E:.0f} lux, needs {least}")
    for room, pts in BENCH.items():
        here = [q for q in lamps if q["room"] == room]
        E = sum(direct(here, q) for q in pts) / len(pts) + 0.3 * room_light(m, room, lamps)
        if E < LIMITS["bench"]:
            out.append(f"bench of {room}: {E:.0f} lux, needs {LIMITS['bench']}")
    table = [(P.TABLE[0], y, P.D + 0.75) for y in (34.0, 34.5, 35.0, 35.5, 36.0)]
    E = sum(direct(lamps, q) for q in table) / 5
    if E < LIMITS["table"]:
        out.append(f"long table: {E:.0f} lux, needs {LIMITS['table']}")
    return out


def way_light(m):
    lamps = [q for q in m.lamps() if q["code"] not in ("RD", "PD", "COVE", "POOL")]
    got = {}
    for name, pts in ways().items():
        E = [direct([q for q in lamps if math.dist(q["at"], p) < 7], p) for p in pts]
        got[name] = (sum(E) / len(E), min(E))
    return got


def check_ways(m):
    out = []
    for name, (mean, least) in way_light(m).items():
        if mean < LIMITS["way_mean"] or least < LIMITS["way_least"]:
            out.append(f"{name}: {mean:.0f} lux mean, {least:.1f} at the darkest; needs {LIMITS['way_mean']} and {LIMITS['way_least']}")
    return out


def night_light(m):
    lamps = [q for q in m.lamps() if q["code"] == "NIGHT"]
    got = {}
    for name, (floor, line) in NIGHT_WAYS.items():
        pts = [(a[0] + (b[0] - a[0]) * t / 3, a[1] + (b[1] - a[1]) * t / 3, floor) for a, b in zip(line, line[1:]) for t in range(3)]
        E = [direct([q for q in lamps if math.dist(q["at"], p) < 3.5], p) for p in pts]
        got[name] = (min(E), max(E))
    return got


def check_night(m):
    a, b = LIMITS["night"]
    return [f"{n}: from {lo:.2f} to {hi:.1f} lux, should stay between {a} and {b}" for n, (lo, hi) in night_light(m).items() if lo < a or hi > b]


def outdoor(q):
    return q["room"] not in ROOM or q["room"] in OPEN_ROOMS


def hidden(boxes, a, b):
    for lo, hi in boxes:
        x = (lo[0] + hi[0]) / 2
        if (a[0] - x) * (b[0] - x) < 0:
            t = (x - a[0]) / (b[0] - a[0])
            y, z = a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t
            if lo[1] <= y <= hi[1] and z <= hi[2]:
                return True
    return False


def check_sky(m):
    """For the neighbours, the sea and the turtles: no light outside shines upward; toward the sea only amber and shielded; nothing from below on water or palm"""
    out = []
    lamps = [q for q in m.lamps() if outdoor(q)]
    for q in lamps:
        if q["axis"][2] > 0.05:
            out.append(f"{q['name']}: shines upward")
        if q["at"][1] > 39.45 and q["k"] > 2200 and q["code"] != "POOL":
            out.append(f"{q['name']}: {q['k']} K toward the beach")
        if q["axis"][1] > 0.3 and q["at"][1] > 39.45:
            out.append(f"{q['name']}: aimed at the sea")
        if P.BANKS[0] < q["at"][0] < P.BANKS[1] and q["at"][2] < P.gallery(q["at"][1]):
            out.append(f"{q['name']}: lights the water from below")
    for x, n in ((0.0, (1, 0, 0)), (P.WIDE, (-1, 0, 0))):
        walls = [p["_box"] for p in m.parts if p["name"].startswith("Garden wall")]
        out_x = x - n[0] * 1.0
        worst = max(
            (direct([q for q in lamps if not hidden(walls, q["at"], (out_x, y, z))], (out_x, y, z), n), y)
            for y in [1 + 1.0 * k for k in range(48)]
            for z in (-0.5, 1.0, 2.0, 3.5)
        )
        if worst[0] > LIMITS["glare"]:
            out.append(f"{worst[0]:.1f} lux on the boundary x = {x:.0f} at y = {worst[1]:.0f}")
    return out


def check_bedside(m):
    """Each side of each bed: a reading light and a socket within reach"""
    out = []
    beds = {}
    for p in m.named(r"pillow \d+$"):
        if p["name"].startswith("Bed of"):
            beds.setdefault(p["name"].split(" pillow")[0], []).append(p)
    for n, pillows in beds.items():
        b = bbox(pillows)
        c = [(b[0][i] + b[1][i]) / 2 for i in range(3)]
        double = max(b[1][0] - b[0][0], b[1][1] - b[0][1]) > 1.0
        for what, kind, need, r in (("reading light", "Light", 2 if double else 1, 1.6), ("socket", "Socket", 2 if double else 1, 1.6)):
            got = [
                p
                for p in m.points
                if p["kind"] == kind
                and (kind != "Light" or p["comp"].startswith("Light RD"))
                and math.hypot(p["M"][0][3] - c[0], p["M"][1][3] - c[1]) < r
                and abs(p["M"][2][3] - c[2]) < 0.9
            ]
            if len(got) < need:
                out.append(f"{n}: {len(got)} of {need} {what}")
    if len(beds) < 5:
        out.append("fewer than five beds found")
    return out + apartment(m)


def apartment(m):
    """Where suite 1 is furnished as an apartment: a socket and a reading light at each end of its sofa bed, and a socket beside its table"""
    things = m.things(r"^(Sofa bed of the apartment|Table of the apartment)\b")
    out = []
    at = [(p["kind"], p["comp"], [p["M"][r][3] for r in range(3)]) for p in m.points if p["room"] == "Suite 1"]
    bed = things.get("Sofa bed of the apartment")
    if bed:
        along = 0 if bed[1][0] - bed[0][0] > bed[1][1] - bed[0][1] else 1
        for end in (bed[0][along], bed[1][along]):
            for what, near in (("socket", "Socket"), ("reading light", "Light")):
                if not any(k == near and (k != "Light" or c.startswith("Light RD")) and abs(o[along] - end) < 0.5 and off(o, bed) < 0.3 for k, c, o in at):
                    out.append(f"Sofa bed of the apartment: no {what} at the end at {end:.2f}")
    table = things.get("Table of the apartment")
    if table and not any(k == "Socket" and off(o, table) < 0.3 for k, c, o in at):
        out.append("Table of the apartment: no socket beside it, a lead would cross the way")
    return out


def off(o, box):
    """How far a point stands from a thing, seen from above"""
    return math.hypot(*(max(box[0][i] - o[i], 0, o[i] - box[1][i]) for i in (0, 1)))


NEEDS = {  # what a hand wants where: (words of the point, room, how many)
    "Kitchen": [("Double socket", 4), ("fridge", 1), ("oven", 1), ("dishwasher", 1), ("cooktop", 1), ("hood", 1)],
    "Second kitchen": [("Double socket", 2), ("fridge", 1), ("dishwasher", 1), ("cooktop", 1), ("hood", 1)],
    "Laundry, technical": [("washing machine", 1), ("dryer", 1), ("Double socket", 1)],
    "Closed way": [("Double socket", 1)],
    "Entrance": [("Double socket", 1)],
    "Upper hall": [("Double socket", 1)],
    "Cars": [("Car charger", 2)],
    "Dining, half outside": [("Double socket", 2)],
    "Grandparents": [("Double socket", 3), ("Call button", 1)],
    "Grandparents' bath": [("Call", 2), ("Double socket", 1), ("bidet", 1)],
}


def check_needs(m):
    out = []
    for room, needs in NEEDS.items():
        here = [p for p in m.points if p["room"] == room]
        for word, n in needs:
            got = sum(word in p["comp"] for p in here)
            if got < n:
                out.append(f"{room}: {got} of {n} '{word}'")
    for room in ROOM:
        if room in ("Balcony", "Room of the pond", "WC at the dining place"):
            continue
        if not any(p["room"] == room and p["kind"] in ("Switch", "Sensor") for p in m.points) and room not in ("Bath 1 ",):
            out.append(f"{room}: no switch")
    return out


def check_switching(m):
    """Every lamp and fan is worked by a rocker, or by the sensor and dusk cell of the night lights"""
    pts = [dict(p, at=[p["M"][r][3] for r in range(3)]) for p in m.points]
    _, by, loose = dry.switching(pts)
    out = [f"no rocker is left for {g}" for g in loose]
    return out + [f"{p['name']}: nothing switches it" for p in pts if p["kind"] in ("Light", "Fan") and p["kind"][0] + p["id"] not in by]


def check_cooking_air(m):
    """Where the strong cooking is done air comes from one side only. A fan stands across the room from the hob and blows towards the wall of the
    hood: from the side it would carry the smoke past the hood"""
    hx, hy = P.SPOTS["Hob of the second kitchen"]
    fans = [(p["M"][0][3], p["M"][1][3]) for p in m.points if p["kind"] == "Fan" and p["room"] == "Second kitchen"]
    if not fans:
        return ["Second kitchen: no fan where one cooks strongly"]
    return [
        f"Second kitchen: the fan at {x:.2f}, {y:.2f} blows across the hob, or stands within 2 m of it"
        for x, y in fans
        if y - hy < 2.0 or abs(x - hx) > (y - hy) * math.tan(math.radians(30))  # the hood is on the wall to the street, y below the room
    ]


def check_floor_outlets(m):
    """An outlet in the floor lies flush and shut, and not where the feet of who sits there go or a chair stands"""
    out = []
    chairs = m.things(r"^(Chair [\w ]+?(?: \d+)?) seat$")
    tables = m.things(r"^([\w ]+?) top$")
    for p in m.points:
        if "Floor box" not in p["comp"]:
            continue
        o = [p["M"][j][3] for j in range(3)]
        mine = [q for q in m.parts if q.get("inst") == p["key"]]
        proud = max(c[2] for q in mine for c in corners(q)) - o[2]
        if proud > 0.004:
            out.append(f"{p['name']}: stands {proud * 1000:.0f} mm out of the floor")
        for n, seat in chairs.items():
            if abs(seat[0][2] - o[2] - 0.45) > 0.25:
                continue
            mid = [(seat[0][i] + seat[1][i]) / 2 for i in range(2)]
            # towards the table this chair is drawn up to; the feet go 0.6 m beyond the front of the seat
            near = min(tables.values(), key=lambda t: math.dist(mid, [(t[0][i] + t[1][i]) / 2 for i in range(2)]), default=None)
            if not near:
                continue
            gap = [(near[0][i] + near[1][i]) / 2 - mid[i] for i in range(2)]
            i = max(range(2), key=lambda k: abs(gap[k]) - (near[1][k] - near[0][k]) / 2)
            front = seat[1][i] if gap[i] > 0 else seat[0][i]
            ahead = (o[i] - front) * (1 if gap[i] > 0 else -1)
            if -0.45 < ahead < 0.6 and seat[0][1 - i] - 0.05 < o[1 - i] < seat[1][1 - i] + 0.05:
                out.append(f"{p['name']}: where the feet of {n} go")
    return out


def check_plug_room(m):
    """Every plate is whole, and a plug goes in with its cord: no lamp, shelf or joinery comes into the plate or the room below and before it"""
    out = []
    near = [q for q in m.parts if q["tag"][:2] in ("09", "11", "40") or q["name"].startswith("Light ")]
    for p in m.points:
        if p["kind"] != "Socket" or re.search("in the cupboard|in the tall|over the hood|over the window|Floor box|fixed appliance", p["comp"]):
            continue
        M = p["M"]
        o, ex, ey = ([M[j][c] for j in range(3)] for c in (3, 0, 1))
        half = 0.058
        pts = [[o[i] + ex[i] * a + ey[i] * b for i in range(2)] for a in (-half - 0.01, half + 0.01) for b in (0.002, 0.04)]
        lo = [min(q[0] for q in pts), min(q[1] for q in pts), o[2] - 0.07]
        hi = [max(q[0] for q in pts), max(q[1] for q in pts), o[2] + 0.038]
        hit = next(
            (
                q["name"]
                for q in near
                if q.get("inst") != p["key"] and all(q["_box"][0][i] < hi[i] - 0.002 and q["_box"][1][i] > lo[i] + 0.002 for i in range(3))
            ),
            None,
        )
        if hit:
            out.append(f"{p['name']}: no room for plate and plug, {hit}")
    return out


def check_hand_reaches(m):
    """A person can stand before every plate, or reach it from where one stands, with a plug in the hand: none sits in a slot beside a cupboard"""
    out = []
    solid = ("03", "04", "08", "09", "11", "40")

    things = [s for s in m.parts if s["tag"][:2] in solid]

    def free(pts, key):
        """Nothing comes into the box around these points (by the boxes of the parts: a cupboard is hollow, its sides are thin)"""
        lo, hi = ([f(q[i] for q in pts) for i in range(3)] for f in (min, max))
        return not any(s.get("inst") != key and all(s["_box"][0][i] < hi[i] + 1e-4 and s["_box"][1][i] > lo[i] - 1e-4 for i in range(3)) for s in things)

    for p in m.points:
        if p["kind"] not in ("Socket", "Switch", "Data", "Isolator"):
            continue
        if re.search("in the cupboard|in the tall|over the hood|over the window|fixed appliance|Floor box", p["comp"]):
            continue
        M = p["M"]
        o, t, n = ([M[j][c] for j in range(3)] for c in (3, 0, 1))
        if abs(n[2]) > 0.5:
            continue

        def at(d, a, z):
            return [o[0] + n[0] * d + t[0] * a, o[1] + n[1] * d + t[1] * a, z]

        # the hand with the plug needs 30 cm straight before the plate
        hand = free([at(d, a, o[2] + h) for d in (0.015, 0.30) for a in (-0.05, 0.05) for h in (-0.04, 0.03)], p["key"])
        floor = ROOM[p["room"]][4] if p["room"] in ROOM else None
        stands = floor is None
        if hand and not stands:  # and a body 30 cm across has a place to stand or kneel within an arm of it
            z = min(max(o[2], floor + 0.5), floor + 1.3)
            for d, a in (
                (d, a) for d in (0.3, 0.45, 0.6, 0.75, 0.9) for a in (0.0, -0.2, 0.2, -0.4, 0.4, -0.6, 0.6) if math.hypot(d, a) <= 1.1
            ):  # over a bench
                body = [at(d + i, a + j, floor + h) for i in (-0.14, 0.14) for j in (-0.14, 0.14) for h in (0.5, 1.3)]
                arm = [[at(d, a, z)[i] + (at(0.06, 0, o[2])[i] - at(d, a, z)[i]) * k / 24 for i in range(3)] for k in range(1, 25)]
                if free(body, p["key"]) and all(free([q], p["key"]) for q in arm):
                    stands = True
                    break
        if not (hand and stands):
            out.append(f"{p['name']}: {'nowhere to stand within an arm of it' if hand else 'no room before it for a hand with a plug'}")
    return out


def check_call_at_toilet(m):
    """Where help can be called in the grandparents' bath: from the seat, without reaching behind, and by somebody who lies on the floor there"""
    seat = m.things(r"^(Toilet of the grandparents) seat$")
    cistern = m.things(r"^(Toilet of the grandparents) cistern$")
    if not seat or not cistern:
        return ["no toilet of the grandparents found, so nothing was measured"]
    s, c = next(iter(seat.values())), next(iter(cistern.values()))
    mid = [(s[0][i] + s[1][i]) / 2 for i in range(2)]
    ahead = [mid[i] - (c[0][i] + c[1][i]) / 2 for i in range(2)]
    length = math.hypot(*ahead)
    for p in m.points:
        if p["kind"] != "Call":
            continue
        o = [p["M"][j][3] for j in range(3)]
        mine = [q for q in m.parts if q.get("inst") == p["key"]]
        lowest = min(c_[2] for q in mine for c_ in corners(q)) - P.M
        forward = sum((o[i] - mid[i]) * ahead[i] / length for i in range(2))
        if math.dist(o[:2], mid) <= 0.75 and forward >= 0 and lowest <= 0.30:
            return []
    return ["Grandparents' bath: no call within reach of who sits, beside or before them, that also reaches down to who lies there"]


def check_crossing(m):
    """No conduit, pipe or duct runs through a window, a glass door, a shutter or the leaf of a door"""
    out = []
    segs = m.segments(r"^(Conduit|Data conduit|Refrigerant|Condensate,|Duct of|Solar cable,).*$")
    openings = [
        p for p in m.parts if p["tag"].startswith("04") and re.match(r"^(Pane behind|Glass door|Shutter|Fixed glass|Servery|Door|Front door)", p["name"])
    ]
    for mm, a, b, p in segs:
        L = math.dist(a, b)
        for k in range(int(L / 0.1) + 2):
            t = min(1, k * 0.1 / max(L, 1e-9))
            q = tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
            hit = next((o for o in openings if all(o["_box"][0][i] - 1e-3 <= q[i] <= o["_box"][1][i] + 1e-3 for i in range(3)) and inside(q, o)), None)
            if hit:
                out.append(f"{p['name'][:60]}: through {hit['name']} at {q[0]:.2f}, {q[1]:.2f}, {q[2]:.2f}")
                break
    return out


def check_trench(m):
    """A cable that lies alongside drains and water pipes in the trench beside the house stays 100 mm from them; where it crosses, no source was read"""
    out = []
    pipes = []
    for _, a, b, p in m.segments(r"^(DP|SW|WS|RW|RM|VT|C|H|HR|PL|ST)\b.*\.\d+$"):
        if p["_box"][1][2] < -1.5 and p["_box"][0][0] < P.W0:
            centre = a
            r = math.dist(p["outline"][0], centre)
            if abs(b[1] - a[1]) >= 0.5 * math.dist(a, b):
                pipes.append((a, b, r, p, 0.10))
    for _, a, b, p in m.segments(r"^(Data c|C)onduit .*$"):
        if p["_box"][1][2] > -1.5 or p["_box"][0][0] > P.W0 or abs(b[1] - a[1]) < 0.5 * math.dist(a, b):
            continue
        own = math.dist(p["outline"][0], p["outline"][1]) / 2
        L = math.dist(a, b)
        points = [tuple(a[i] + (b[i] - a[i]) * k / max(1, int(L / 0.02)) for i in range(3)) for k in range(max(1, int(L / 0.02)) + 1)]
        for u, v, r, pipe, gap in pipes:
            d = [v[i] - u[i] for i in range(3)]
            along = sum(x * x for x in d) or 1.0
            near = min(math.dist(q, [u[i] + max(0.0, min(1.0, sum((q[j] - u[j]) * d[j] for j in range(3)) / along)) * d[i] for i in range(3)]) for q in points)
            if near - r - own < gap - 0.012:  # the corner of a square conduit, and of a box round a slope
                out.append(f"{p['name'].split(' {')[0]} is {1000 * (near - r - own):.0f} mm from {pipe['name']}, {1000 * gap:.0f} asked")
                break
    return out


def beside_a_pipe(d):
    """A planted fault: the first buried conduit is laid along the first buried pipe"""
    low = lambda p, z: max(q[2] + p["vec"][2] * t for q in p["outline"] for t in (0, 1)) < z and p["outline"][0][0] < P.W0
    pipe = next(p for p in d["parts"] if re.match(r"(SW|WS)\b.*\.\d+$", p["name"]) and low(p, -1.5))
    cable = next(p for p in d["parts"] if p["name"].startswith("Conduit ") and low(p, -1.5))
    centre = lambda p: [sum(q[i] for q in p["outline"]) / len(p["outline"]) for i in range(3)]
    a, b = centre(pipe), centre(cable)
    cable["outline"] = [[q[i] + a[i] - b[i] + (0.09 if i == 2 else 0) for i in range(3)] for q in cable["outline"]]


def check_clash(m):
    """Ducts, refrigerant and drains stay out of the plumber's pipes. That they share no place with a timber, a roof or a cupboard is asked
    of every solid by through.py, which leaves service against service to the trades"""
    out = []
    # the plumber's drains laid for the condensate, and their sleeves, are where the condensate goes
    others = [p for p in m.parts if p["tag"][:2] in ("20", "21", "22", "23", "24", "25", "26") and "drain of the condensate" not in p["name"]]
    for _, a, b, p in m.segments(r"^(Refrigerant|Duct of|Condensate,).*$"):
        L = math.dist(a, b)
        for k in range(1, int(L / 0.05)):
            q = tuple(a[i] + (b[i] - a[i]) * k * 0.05 / L for i in range(3))
            hit = next((o for o in others if all(o["_box"][0][i] <= q[i] <= o["_box"][1][i] for i in range(3)) and inside(q, o)), None)
            if hit:
                out.append(f"{p['name'][:50]}: in {hit['name'][:50]} at {q[0]:.2f}, {q[1]:.2f}, {q[2]:.2f}")
                break
    return out


def check_condensate(m):
    """Condensate runs down on its own, with at least 1 in 100 where it lies flat"""
    out = []
    runs = {}
    for mm, a, b, p in m.segments(r"^Condensate, (.+) (\d+)$"):
        runs.setdefault(mm.group(1), []).append((int(mm.group(2)), a, b))
    units = m.things(r"^Cooling unit, ([\w' ]+?)(?: slot)?$")
    for n in units:
        if n not in runs:
            out.append(f"cooling unit {n}: no condensate pipe")
    for n, segs in runs.items():
        segs.sort()
        if n in units:
            u = units[n]
            a = segs[0][1]
            if not all(u[0][i] - 0.1 <= a[i] <= u[1][i] + 0.1 for i in range(3)):
                out.append(f"condensate {n}: does not begin at its unit")
        for k, a, b in segs:
            flat, fall = math.hypot(b[0] - a[0], b[1] - a[1]), a[2] - b[2]
            if fall < -1e-4 or (flat > 0.05 and fall < 0.0099 * flat):
                out.append(f"condensate {n}, part {k}: falls {fall * 1000:.0f} mm over {flat:.2f} m")
        for (_, _, b), (_, a, _) in zip(segs, segs[1:]):
            if math.dist(a, b) > 0.02:
                out.append(f"condensate {n}: broken")
    return out


def refrigerant_lengths(m):
    got = {}
    for k in (1, 2):
        segs = m.segments(rf"^Refrigerant {k}\.\d+ \{{(.*)\}}$")
        total = sum(math.dist(a, b) for _, a, b, _ in segs)
        per = {}
        for mm, a, b, _ in segs:
            for room in mm.group(1).split(";"):
                per[room] = per.get(room, 0) + math.dist(a, b)
        got[k] = (total, per)
    return got


def check_refrigerant(m):
    """Within what a small three-phase mini VRF allows: 120 m of pipe in all, 70 m to the farthest unit, 30 m of height (assumed, a maker's sheet)"""
    out = []
    got = refrigerant_lengths(m)
    units = m.things(r"^Cooling unit, ([\w' ]+?)(?: slot)?$")
    served = {r for _, per in got.values() for r in per}
    for n, u in units.items():
        if n not in served:
            out.append(f"cooling unit {n}: no refrigerant pipe")
            continue
        ends = [q for _, a, b, _ in m.segments(r"^Refrigerant \d\.\d+ \{(.*)\}$") for q in (a, b)]
        if not any(all(u[0][i] - 0.1 <= q[i] <= u[1][i] + 0.1 for i in range(3)) for q in ends):
            out.append(f"cooling unit {n}: the pipe does not reach it")
    for k, (total, per) in got.items():
        if total > 300:
            out.append(f"system {k}: {total:.0f} m of pipe")
        for r, L in per.items():
            if L > 70:
                out.append(f"system {k}: {L:.0f} m to {r}")
    return out


def check_exhaust(m):
    """Every bath, WC and laundry, and every kitchen, sends its air out above the roof"""
    out = []
    cowls = [p["_box"] for p in m.named(r", cowl$")]
    ducts = m.segments(r"^Duct of (.+?), (\d+) l/s.*$")
    for room in ROOM:
        if not re.search("bath|Bath|WC|Laundry|kitchen|Kitchen", room):
            continue
        if room == "Kitchen":
            name, least = "the kitchen hood", 40
        elif room == "Second kitchen":
            name, least = "the second hood", 40
        else:
            name, least = room, 25
        segs = [(mm, a, b) for mm, a, b, _ in ducts if mm.group(1) == name]
        if not segs:
            out.append(f"{room}: no duct")
            continue
        if min(int(mm.group(2)) for mm, _, _ in segs) < least:
            out.append(f"{room}: less than {least} l/s")
        if not any(all(c[0][i] - 0.15 <= b[i] <= c[1][i] + 0.15 for i in range(3)) for _, a, b in segs for c in cowls):
            out.append(f"{room}: the duct ends in no cowl")
    return out


def check_outdoor_units(m):
    """Air must reach the cooling units outside: 0.3 m free behind and 0.5 m before"""
    out = []
    for n, b in m.things(r"^(Outdoor unit \d)(?: grille)?$").items():
        for dy in (b[0][1] - 0.45, b[0][1] - 0.2, b[1][1] + 0.12, b[1][1] + 0.27):
            for x in (b[0][0] + 0.1, b[0][0] + 0.5, b[1][0] - 0.1):
                q = (x, dy, b[0][2] + 0.6)
                hit = [
                    s["name"]
                    for s in m.near(q)
                    if inside(q, s) and s["tag"][:2] not in ("30", "31", "32", "33", "34", "01", "02") and not s["name"].startswith(n)
                ]
                if hit:
                    out.append(f"{n}: {hit[0]} stands in its air")
                    return out
    return out


def check_reachable(m):
    """Boards, inverter, battery and rack: a person can stand before them"""
    out = []
    for name, depth in (("Board MSB", 0.6), ("Inverter", 0.6), ("Board DB-S", 0.6), ("Board DB-D", 0.6), ("Board DB-P", 0.6)):
        p = next((p for p in m.parts if p["name"] == name or p["name"] == name + " body"), None)
        if not p or "inst" not in p:
            out.append(f"{name}: not in the model")
            continue
        M = m.inst[p["inst"]]["M"]
        o, ny = [M[i][3] for i in range(3)], [M[i][1] for i in range(3)]
        for d in (0.4, depth):
            q = tuple(o[i] + ny[i] * d for i in range(3))
            hit = [s["name"] for s in m.near(q, ("03", "08", "09", "11", "40")) if s.get("inst") != p["inst"] and inside(q, s)]
            if hit:
                out.append(f"{name}: {hit[0]} stands {d} m before it")
                break
    return out


def check_battery(m):
    """The battery: in the machine room, on a wall that no living room shares, nothing that gives heat or sparks within 0.6 m of it but the boards' own room rules"""
    out = []
    bats = m.things(r"^(Battery \d)(?: mark)?$")
    if len(bats) < 2:
        out.append("no battery in the model")
    for n, b in bats.items():
        for k, c in m.things(r"^(Heat pump for hot water.*?)( body)?$").items():
            d = math.hypot(max(b[0][0] - c[1][0], c[0][0] - b[1][0], 0), max(b[0][1] - c[1][1], c[0][1] - b[1][1], 0))
            if d < 0.6:
                out.append(f"{n}: {d:.2f} m from {k}")
        for room, (x0, x1, y0, y1, f) in ROOM.items():
            if b[0][0] < x1 and b[1][0] > x0 and b[0][1] < y1 + 0.3 and b[1][1] > y0 - 0.3:
                out.append(f"{n}: backs on {room}")
    return out


def check_day(m):
    """Where one cooks and reads by day with little sky, hidden lamps light the ceiling: an estimate, half of their light reaches the floor"""
    out = []
    for room, least in (("Kitchen", 200), ("Upper room", 180), ("Reception", 200)):
        x0, x1, y0, y1, _ = ROOM[room]
        flux = sum(q["lm"] for q in m.lamps() if q["room"] == room and q["code"] == "COVE")
        E = 0.5 * flux / ((x1 - x0) * (y1 - y0))
        if E < least:
            out.append(f"{room}: {E:.0f} lux from the ledges, needs {least}")
    return out


def check_days_without_grid(m):
    """Three days under a cyclone sky (15 % of an average day of sun): the batteries in the model and the panels carry what stays on"""
    towers = {}
    for p in m.parts:
        hit = re.match(r"^(Battery \d)( |$)", p["name"])
        if hit:
            towers[hit.group(1)] = 20
    have = 0.9 * sum(towers.values()) + 3 * 9.0
    need = 72 * sum(climate.ESSENTIAL.values())
    return [] if have >= need else [f"{have:.0f} kWh for three days that take {need:.0f} kWh"]


def check_refuge(m):
    """The laundry is the refuge in a cyclone: light, a socket, the network and a fan, each on a circuit that stays on"""
    on = {re.match(r"^Breaker \[(\w+)\]", p["name"]).group(1) for p in m.parts if re.match(r"^Breaker .* essential on ", p["name"])}
    out = []
    for kind in ("Light", "Socket", "Data", "Fan"):
        if not any(re.match(rf"^{kind} \d+ \[({'|'.join(on)})\] Laundry", p["name"]) for p in m.points):
            out.append(f"refuge: no {kind.lower()} that stays on")
    return out


def check_fans_reached(m):
    """A fan above a flat ceiling is serviced from below: the grille that comes off is larger than the motor behind it, so no ceiling is cut"""
    out = []
    for p in m.points:
        if p["kind"] != "Exhaust":
            continue
        own = [q for q in m.parts if q.get("inst", "").endswith("|" + p["name"])]
        size = {}
        for q in own:
            xs = [v[0] for v in q["outline"]]
            size["grille" if q["name"].endswith("grille") else "body"] = max(xs) - min(xs)
        if size.get("grille", 0) < size.get("body", 9) + 0.04:
            out.append(f"{p['name']}: no opening in the ceiling large enough to take the motor out")
    return out


def check_sea_class(m):
    """What stands out in salt air says in its name what lasts there, 100 m from the sea"""
    out = []
    for p in m.points:
        if re.search(r"Camera|outdoor|IP6[67]|amber|pool light", p["comp"]) and not re.search(r"316|marine|UV-stable", p["comp"]):
            out.append(f"{p['name']}: {p['comp'][:50]}")
    return out


def check_hidden(m):
    """Nothing electrical or refrigerant is seen that does not have to be: every conduit and pipe runs in a wall, slab or ground, above a ceiling,
    in the groove of a beam or post, under the lining of a roof, or in a room for plant. Up to 0.35 m shows where it enters a fitting"""
    out = []
    solid = ("01", "02", "03", "05", "06", "08", "11", "12", "13", "14")
    over = [p["_box"] for p in m.parts if re.match(r"^(Flat ceiling|Room for the machines, lid)", p["name"])]
    floors = [p["_box"] for p in m.parts if p["tag"][:2] in ("01", "02")]
    groove = [p["_box"] for p in m.parts if p["tag"][:2] in ("05", "08", "13") or p["name"].startswith(("Casing", "Post of the step light"))]
    roofs = [p for p in m.parts if p["name"].startswith(("Ceiling ", "Roof ", "Porch roof", "Hip ", "Ridge ")) and not p["name"].startswith("Ceiling fan")]
    plant = [
        ((2.1, 6.6, -0.1), (4.25, 8.39, 2.33)),  # the room for the machines, up to its lid
        ((P.CHAMBER[0], P.CHAMBER[2], -3.2), (P.CHAMBER[1], P.CHAMBER[3], P.D)),
    ]
    boards = [bbox([p]) for p in m.parts if re.match(r"^(Board|Inverter|Battery|Communications)", p["name"])]
    within = lambda q, b, r=0.0: all(b[0][i] - r <= q[i] <= b[1][i] + r for i in range(3))
    xy = lambda q, b: b[0][0] - 0.05 <= q[0] <= b[1][0] + 0.05 and b[0][1] - 0.05 <= q[1] <= b[1][1] + 0.05

    def hidden_at(q):
        # the void above a flat ceiling, the walls between two ceilings included
        if any(b[0][0] - 0.3 <= q[0] <= b[1][0] + 0.3 and b[0][1] - 0.3 <= q[1] <= b[1][1] + 0.3 and q[2] >= b[0][2] - 0.01 for b in over):
            return True
        # the void between a sloped lining and the roof over it
        under = [s for s in roofs if xy(q, s["_box"]) and s["_box"][0][2] < q[2]]
        below = any(inside((q[0], q[1], q[2] - 0.008 * k), s) for s in under for k in range(1, 260))  # the lining is 12 mm
        if below and any(s["_box"][1][2] > q[2] and xy(q, s["_box"]) for s in roofs):
            return True
        if q[2] <= P.GARDEN - 0.35:  # buried
            return True
        if any(xy(q, b) and q[2] <= b[1][2] + 0.01 for b in floors):
            return True
        if any(within(q, b, 0.07) for b in groove) or any(within(q, b) for b in plant) or any(within(q, b, 0.07) for b in boards):
            return True
        return any(inside(q, s) for s in m.near(q, solid)) or any(inside(q, s) for s in roofs)

    for mm, a, b, p in m.segments(r"^(Conduit|Data conduit|Refrigerant|Condensate,|Solar cable,).*$"):
        L = math.dist(a, b)
        n = max(2, int(L / 0.05))
        seen = sum(not hidden_at(tuple(a[i] + (b[i] - a[i]) * (k + 0.5) / n for i in range(3))) for k in range(n)) * L / n
        if seen > 0.35:
            mid = [(a[i] + b[i]) / 2 for i in range(3)]
            out.append(f"{p['name'][:40]}: {seen:.2f} m in the open at {mid[0]:.2f}, {mid[1]:.2f}, {mid[2]:.2f}")
    return out


def check_pendants(m):
    """The lamps over the long table hang 0.6 to 0.8 m above its top"""
    out = []
    top = bbox(m.named(r"^Dining table top"))[1][2]
    for p in m.points:
        if p["comp"].startswith("Light PD") and p["room"] == "Dining, half outside":
            h = p["box"][0][2] - top
            if not 0.6 <= h <= 0.8:
                out.append(f"{p['name']}: {h:.2f} m over the table")
    return out


def check_beside_doors(m):
    """Switches by a door all stand the same way: 0.16 m from the edge of its opening where there is room, never nearer than 0.04 or further than 0.22, or one plate further beside another switch"""
    out = []
    sw = [(p, tuple(p["M"][i][3] for i in range(3))) for p in m.points if p["kind"] == "Switch"]
    for p, (x, y, z) in sw:
        near = []
        for w in P.WALLS:
            across, along = (y, x) if w.way == "x" else (x, y)
            if not (w.lo - 0.08 <= across <= w.lo + w.t + 0.08 and w.a <= along <= w.b and -0.2 < z - w.floor < 1.9):
                continue
            near += [max(lo - along, along - hi) for lo, hi, _, _, what in w.openings if what.startswith(("door", "slide", "glass", "gap", "front"))]
        if not near or min(near) >= 0.42 or 0.04 <= min(near) <= 0.22:
            continue
        if any(q is not p and math.dist((x, y, z), o) < 0.25 for q, o in sw):
            continue
        out.append(f"{p['name']}: {min(near):.2f} m from the door opening")
    return out


CHECKS = [
    ("fans above ceilings are serviced without cutting", check_fans_reached),
    ("outside things last in salt air", check_sea_class),
    ("even light by day from hidden lamps", check_day),
    ("three days without the grid", check_days_without_grid),
    ("the refuge is served on the backup", check_refuge),
    ("switches beside their doors all alike", check_beside_doors),
    ("nothing electrical is seen that need not be", check_hidden),
    ("the lamps over the table hang well", check_pendants),
    ("every point has a breaker on a board", check_circuits),
    ("conduits reach from board or rack to every point", check_reach),
    ("every plate and fitting has a wall or ceiling to hold it", check_backed),
    ("no socket or switch is covered", check_free),
    ("every plate is whole and takes a plug with its cord", check_plug_room),
    ("a floor outlet lies flush, shut, and clear of feet", check_floor_outlets),
    ("a hand and a plug reach every plate", check_hand_reaches),
    ("help is called from the toilet seat and from the floor", check_call_at_toilet),
    ("no switch behind a door", check_behind_door),
    ("heights of switches and sockets", check_height),
    ("no socket near shower, bowl or pool", check_wet),
    ("every power point has the country's shape", check_shape),
    ("breakers, cables, load, voltage drop, 30 mA", check_cables),
    ("demand on the three phases", check_demand),
    ("smoke and heat alarms", check_alarms),
    ("light in the rooms, on benches and table", check_light),
    ("light on paths, ramps and steps", check_ways),
    ("night lights from bed to bath", check_night),
    ("no glare: sky, sea, turtles, neighbours", check_sky),
    ("reading light and socket at every bed", check_bedside),
    ("the things each room needs", check_needs),
    ("every lamp and fan has its switch or sensor", check_switching),
    ("the fan where one cooks strongly does not take the smoke past the hood", check_cooking_air),
    ("no run through a window or door", check_crossing),
    ("ducts and refrigerant clear of the plumber's pipes", check_clash),
    ("cables keep their distance from pipes in the trench", check_trench),
    ("condensate runs by gravity", check_condensate),
    ("refrigerant pipes within limits and connected", check_refrigerant),
    ("exhaust from every wet room and kitchen", check_exhaust),
    ("air for the outdoor units", check_outdoor_units),
    ("boards and inverter can be reached", check_reachable),
    ("battery placed safely", check_battery),
]


# ---------------------------------------------------------------- planted faults
def move(data, pattern, d):
    r = re.compile(pattern)
    hit = next((i for i in data["instances"] if r.search(i["name"])), None)
    assert hit, pattern
    key = f"{hit['group']}|{hit['name']}"
    for i in range(3):
        hit["M"][i][3] += d[i]
    for p in data["parts"]:
        if p.get("inst") == key:
            p["outline"] = [[q[i] + d[i] for i in range(3)] for q in p["outline"]]
            p["holes"] = [[[q[i] + d[i] for i in range(3)] for q in h] for h in p["holes"]]


def drop(data, pattern, every=False):
    r = re.compile(pattern)
    hits = [p for p in data["parts"] if r.search(p["name"])]
    assert hits, pattern
    gone = hits if every else hits[:1]
    keys = {p.get("inst") for p in gone if p.get("inst")}
    data["parts"] = [p for p in data["parts"] if p not in gone and p.get("inst") not in keys]
    data["instances"] = [i for i in data["instances"] if f"{i['group']}|{i['name']}" not in keys]


def rename(data, pattern, old, new):
    r = re.compile(pattern)
    p = next(p for p in data["parts"] if r.search(p["name"]))
    p["name"] = p["name"].replace(old, new, 1)


def shift_part(data, pattern, d, end=False):
    r = re.compile(pattern)
    p = next(p for p in data["parts"] if r.search(p["name"]))
    if end:
        p["vec"] = [p["vec"][i] + d[i] for i in range(3)]
    else:
        p["outline"] = [[q[i] + d[i] for i in range(3)] for q in p["outline"]]


def relamp(data, room_pattern, code_from, code_to):
    r = re.compile(room_pattern)
    for i in data["instances"]:
        if r.search(i["name"]) and i["comp"].startswith(f"Light {code_from} "):
            i["comp"] = code_to
    return data


def all_to(data, pattern, comp):
    r = re.compile(pattern)
    for i in data["instances"]:
        if r.search(i["name"]):
            i["comp"] = comp


def add_comp(data, name):
    data["components"].append(dict(name=name, about="", body=[], children=[]))


def stretch(data, pattern, d):
    r = re.compile(pattern)
    segs = [p for p in data["parts"] if r.search(p["name"])]
    assert segs, pattern
    p = segs[0]
    p["vec"] = [p["vec"][i] + d[i] for i in range(3)]


def drop_grille(data):
    """One fan loses the grille through which its motor comes out"""
    gone = next(p for p in data["parts"] if p["name"].startswith("Exhaust ") and p["name"].endswith("grille"))
    data["parts"] = [p for p in data["parts"] if p is not gone]


def strip_class(data):
    """One camera is bought without its salt-proof housing"""
    i = next(i for i in data["instances"] if i["name"].startswith("Camera "))
    plain = re.sub("316|UV-stable|marine", "plain", i["comp"])
    data["components"] += [{**c, "name": plain} for c in data["components"] if c["name"] == i["comp"]]
    i["comp"] = plain


def shift_door_switch(data):
    """The first switch that stands alone beside a door is set 0.30 m further along its wall"""
    for i in data["instances"]:
        if i["name"].startswith("Switch "):
            for d in ((0, 0.3, 0), (0, -0.3, 0), (0.3, 0, 0), (-0.3, 0, 0)):
                trial = copy.deepcopy(data)
                move(trial, "^" + re.escape(i["name"]) + "$", d)
                if len(check_beside_doors(Model(copy.deepcopy(trial)))):
                    data.update(trial)
                    return


def on_slots(data, change):
    """Changes the slots of one double socket of a kitchen"""
    name = next(i["name"] for i in data["instances"] if re.match(r"Socket \d+ \[P23\] Kitchen", i["name"]))
    at = next(i for i in data["instances"] if i["name"] == name)["M"]
    got = [p for p in data["parts"] if p["name"].startswith(f"{name} slot ")]
    assert got, "no slots to break"
    change(data, got, at[2][3] - 0.008)  # the middle of its outlets


def foreign(data, slots, z):
    """Two upright slots and no earth: the pattern of another country"""
    for p in slots:
        if p["name"].endswith("earth"):
            data["parts"].remove(p)


def upside_down(data, slots, z):
    for p in slots:
        p["outline"] = [[q[0], q[1], 2 * z - q[2]] for q in p["outline"]]


def behind_the_tap(data):
    tap = next(p for p in data["parts"] if p["name"] == "Tap of the kitchen mouth")
    hit = next(i for i in data["instances"] if re.match(r"Socket \d+ \[P23\] Kitchen", i["name"]))
    move(data, "^" + re.escape(hit["name"]) + "$", (tap["outline"][0][0] - hit["M"][0][3], 0, 0))


def beside_basin(data):
    bowl = next(p for p in data["parts"] if p["name"] == "Basin at the dining place bowl")
    hit = next(i for i in data["instances"] if re.match(r"Switch \d+ \[L23\] WC at the dining place", i["name"]))
    y = max(q[1] for q in bowl["outline"])
    move(
        data,
        "^" + re.escape(hit["name"]) + "$",
        (13.40 - hit["M"][0][3], y - 0.05 - hit["M"][1][3], max(q[2] + bowl["vec"][2] for q in bowl["outline"]) + 0.2 - hit["M"][2][3]),
    )


def box_back(d):
    """The floor box stands 30 mm out of the floor, before the chair"""
    move(d, r"^Socket \d+ \[P27\] Upper room$", (0.05, -0.5, 0.0))
    for q in d["parts"]:
        if re.search(r"Socket \d+ \[P27\] Upper room lid$", q["name"]):
            q["vec"] = [0, 0, 0.035]


FAULTS = {  # what is broken on purpose, one for each check
    "every plate is whole and takes a plug with its cord": lambda d: move(d, r"^Socket 042 \[P23\] Kitchen$", (-0.11, 0, 0)),
    "a floor outlet lies flush, shut, and clear of feet": box_back,
    # the plate that was found: on the wall of the sliding door, in the 16 cm between it and the side of the wardrobes
    "a hand and a plug reach every plate": lambda d: move(d, r"^Switch \d+ \[L21\] Parents' bath", (0, 0.43, 0)),
    "help is called from the toilet seat and from the floor": lambda d: move(d, r"^Call 003 \[IT1\]", (-0.05, 0.69, -1.45)),
    "switches beside their doors all alike": lambda d: shift_door_switch(d),
    "nothing electrical is seen that need not be": lambda d: add_box_run(d, (9.0, 12.0, 1.6), (0, 2.0, 0)),
    "the lamps over the table hang well": lambda d: move(d, r"^Light \d+ \[L23\] Dining", (0, 0, 0.5)),
    "the fan where one cooks strongly does not take the smoke past the hood": lambda d: [
        i["M"][0].__setitem__(3, 2.2) or i["M"][1].__setitem__(3, 27.2) for i in d["instances"] if re.match(r"^Fan \d+ \[FN1\] Second kitchen$", i["name"])
    ],
    "every lamp and fan has its switch or sensor": lambda d: d.update(
        instances=[i for i in d["instances"] if not re.match(r"Switch \d+ \[L01\] Reception$", i["name"])]
    ),
    "every point has a breaker on a board": lambda d: drop(d, r"^Breaker \[P25\]"),
    "conduits reach from board or rack to every point": lambda d: drop(d, r"^Conduit \d+ \{P25\}$", every=True),
    "every plate and fitting has a wall or ceiling to hold it": lambda d: move(d, r"^Switch \d+ \[L02\] Grandparents$", (0, -0.6, 0)),
    "no socket or switch is covered": lambda d: move(d, r"^Socket \d+ \[P21\] Parents$", (0.9, 0, -0.2)),
    "no switch behind a door": lambda d: move(d, r"^Switch \d+ \[L11\] Suite 2", (0, 1.45, 0)),
    "heights of switches and sockets": lambda d: move(d, r"^Switch \d+ \[L11\] Suite 1", (0, 0, 0.8)),
    "no socket near shower, bowl or pool": lambda d: move(d, r"^Socket \d+ \[P04\] Grandparents' bath", (-0.9, 0, 0)),
    "every power point has the country's shape": lambda d: on_slots(d, lambda d, slots, z: [d["parts"].remove(p) for p in slots]),
    "breakers, cables, load, voltage drop, 30 mA": lambda d: rename(d, r"^Breaker \[P11\]", "2.5mm2", "1.5mm2"),
    "demand on the three phases": lambda d: [
        rename(d, rf"^Breaker \[{n}\]", f"ph{a}", "ph2")
        for n, a in (("EV2", 3), ("P22", 3), ("P25", 3), ("W01", 3), ("P12", 3), ("SP1", 3), ("P26", 2), ("CK2", 1))
    ],
    "smoke and heat alarms": lambda d: drop(d, r"^Smoke \d+ \[SM1\] Grandparents"),
    "light in the rooms, on benches and table": lambda d: [drop(d, r"^Light \d+ \[L22\] Kitchen") for _ in range(6)],
    "light on paths, ramps and steps": lambda d: drop(d, r"^Light \d+ \[\w+\] Way along the water", every=True),
    "night lights from bed to bath": lambda d: [drop(d, r"^Light \d+ \[N21\] Parents") for _ in range(5)],
    "no glare: sky, sea, turtles, neighbours": lambda d: move(d, r"^Light \d+ \[N11\] Side way", (-1.8, 0, 1.2)),
    "reading light and socket at every bed": lambda d: drop_comp(d, "Light RD ", "Grandparents"),
    "the things each room needs": lambda d: drop(d, r"^Charger \d+ \[EV2\]"),
    "no run through a window or door": lambda d: through_glass(d),
    "ducts and refrigerant clear of the plumber's pipes": lambda d: through(d, "23"),
    "cables keep their distance from pipes in the trench": beside_a_pipe,
    "condensate runs by gravity": lambda d: stretch(d, r"^Condensate, helper 1$", (0, 0, 0.3)),
    "refrigerant pipes within limits and connected": lambda d: drop(d, r"^Refrigerant 2\.\d+ \{upper room\}", every=True),
    "exhaust from every wet room and kitchen": lambda d: drop(d, r"^Duct of Bath 2,", every=True),
    "air for the outdoor units": lambda d: add_box(
        d, "A box left there", "09 Things", (P.COOLERS[0][0], P.COOLERS[0][1] + 0.40, 0.3), (P.COOLERS[0][0] + 1.0, P.COOLERS[0][1] + 0.70, 1.2)
    ),
    "boards and inverter can be reached": lambda d: add_box(d, "Cupboard put there later", "09 Things", (2.3, 6.8, 0.2), (2.9, 7.4, 2.0)),
    "even light by day from hidden lamps": lambda d: drop(d, r"^Light \d+ \[L22\] Kitchen", every=True),
    "three days without the grid": lambda d: drop(d, r"^Battery [23]$", every=True),
    "the refuge is served on the backup": lambda d: drop(d, r"^Fan \d+ \[FN2\] Laundry", every=True),
    "fans above ceilings are serviced without cutting": lambda d: drop_grille(d),
    "outside things last in salt air": lambda d: strip_class(d),
    "battery placed safely": lambda d: add_box(d, "Heat pump for hot water, moved in", "11 Pipes and machines", (2.3, 7.0, 0.14), (2.9, 7.6, 2.0)),
}


def add_box_run(d, a, v):
    ring = [[a[0] - 0.01, a[1], a[2] - 0.01], [a[0] + 0.01, a[1], a[2] - 0.01], [a[0] + 0.01, a[1], a[2] + 0.01], [a[0] - 0.01, a[1], a[2] + 0.01]]
    d["parts"].append(dict(group="Dry", name="Conduit 9998 {P25}", tag="30 Power", material="Conduit", outline=ring, holes=[], vec=list(v)))


def add_box(d, name, tag, a, b):
    d["parts"].append(
        dict(
            group="Home",
            name=name,
            tag=tag,
            material="White",
            outline=[[a[0], a[1], a[2]], [b[0], a[1], a[2]], [b[0], b[1], a[2]], [a[0], b[1], a[2]]],
            holes=[],
            vec=[0, 0, b[2] - a[2]],
        )
    )


def drop_comp(d, start, room):
    keys = {f"{i['group']}|{i['name']}" for i in d["instances"] if i["comp"].startswith(start) and i["name"].endswith(room)}
    assert keys
    d["parts"] = [p for p in d["parts"] if p.get("inst") not in keys]
    d["instances"] = [i for i in d["instances"] if f"{i['group']}|{i['name']}" not in keys]


def through_glass(d):
    pane = next(p for p in d["parts"] if p["name"].startswith("Pane behind") or p["name"].startswith("Glass door"))
    lo, hi = bbox([pane])
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    d["parts"].append(
        dict(
            group="Dry",
            name="Conduit 9999 {P25}",
            tag="30 Power",
            material="Conduit",
            outline=[
                [c[0] - 0.01, c[1] - 0.01, c[2] - 0.5],
                [c[0] + 0.01, c[1] - 0.01, c[2] - 0.5],
                [c[0] + 0.01, c[1] + 0.01, c[2] - 0.5],
                [c[0] - 0.01, c[1] + 0.01, c[2] - 0.5],
            ],
            holes=[],
            vec=[0, 0, 1.0],
        )
    )


def through(d, tag):
    frame = next(p for p in d["parts"] if p["tag"].startswith(tag) and max(bbox([p])[1][i] - bbox([p])[0][i] for i in range(3)) > 1)
    lo, hi = bbox([frame])
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    k = max(range(3), key=lambda i: hi[i] - lo[i])
    j = (k + 1) % 3
    a = list(c)
    a[j] -= 0.3
    ring = [list(a) for _ in range(4)]
    o = [i for i in range(3) if i != j]
    for q, (s, t) in zip(ring, ((-1, -1), (1, -1), (1, 1), (-1, 1))):
        q[o[0]] += 0.02 * s
        q[o[1]] += 0.02 * t
    vec = [0, 0, 0]
    vec[j] = 0.6
    d["parts"].append(dict(group="Dry", name="Refrigerant 1.999 {guests}", tag="34 Cooling and air", material="Copper", outline=ring, holes=[], vec=vec))


def table_without_socket(d):
    """A table of the apartment in the middle of suite 1, away from every socket"""
    ring = [[3.35, 17.25, -0.2], [4.05, 17.25, -0.2], [4.05, 17.95, -0.2], [3.35, 17.95, -0.2]]
    d["parts"].append(
        dict(group="Dry", name="Table of the apartment top", tag="11 Furniture", material="Timber light", outline=ring, holes=[], vec=[0, 0, 0.05])
    )


MORE_FAULTS = [  # a second and a third way to break what one check holds
    ("reading light and socket at every bed", table_without_socket),
    ("every power point has the country's shape", lambda d: on_slots(d, foreign)),
    ("every power point has the country's shape", lambda d: on_slots(d, upside_down)),
    ("no socket near shower, bowl or pool", behind_the_tap),
    ("no socket near shower, bowl or pool", beside_basin),
    ("night lights from bed to bath", lambda d: drop(d, r"^Light \d+ \[N11\] Suite 1", every=True)),
]


def main():
    data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="ascii"))
    clean = lambda: {**data, "parts": [{k: v for k, v in p.items() if k != "_box"} for p in data["parts"]]}
    m = Model(data)
    if "--planted" in sys.argv:
        noticed = 0
        checks = dict(CHECKS)
        for title, fault in [(t, FAULTS[t]) for t, _ in CHECKS] + MORE_FAULTS:
            check = checks[title]
            d = copy.deepcopy(clean())
            before = check(m)
            fault(d)
            after = check(Model(d))
            new = [x for x in after if x not in before]
            noticed += bool(new)
            print(("noticed " if new else "MISSED  ") + title + (f": {new[0][:110]}" if new else ""))
        print(f"=> {noticed} of {len(CHECKS) + len(MORE_FAULTS)} planted faults noticed")
        sys.exit(0 if noticed == len(CHECKS) + len(MORE_FAULTS) else 1)
    bad = 0
    lines = []
    for title, check in CHECKS:
        got = check(m)
        bad += bool(got)
        lines.append(f"{'NOT ' if got else 'ok  '}{title}" + (f" ({len(got)})" if got else ""))
        lines += [f"      {x}" for x in got[: None if "--all" in sys.argv else 12]]
    lines.append(f"=> {len(CHECKS) - bad} of {len(CHECKS)} checks hold, {bad} do not; {len(m.points)} points, {len(m.breakers)} circuits")
    print("\n".join(lines))
    if "--report" in sys.argv:
        out = pathlib.Path(sys.argv[sys.argv.index("--report") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "dry-checks.txt").write_text("\n".join(lines) + "\n")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
