"""Lights, switches, sockets and circuits: held by something, within reach, and enough of them."""

import collections
import math

import numpy as np
import services
from checking import Seen, check
from layers import ANY_WALL, CANOPY, FIT, FRAME, FURN, OPEN, ROOF, UFIT, UFLOOR, UFURN, UOPEN, WEQ, numbers
from measure import in_box

LOOKS = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "down": (0, 0, -1)}
HOLDS = numbers(FRAME, UFLOOR, ROOF, CANOPY, FIT, UFIT) + ANY_WALL
BLOCKS = ANY_WALL + numbers(OPEN, UOPEN, FIT, UFIT, FURN, UFURN, WEQ)
BEDROOM = (("downlight", 3), ("switch", 2), ("socket", 3), ("data", 1), ("ac", 1), ("smoke", 1))
BATHROOMS, BATHROOM = ("K. mandi 1", "K. mandi 2"), ("downlight", "switch", "socket", "fan")
SHOWERS = ((3, (0.64, 1.72, 8.30, 9.10)), (6.2, (3.95, 4.75, 5.15, 5.95)))  # ceiling of its floor, x0 x1 y0 y1
LAMPS = ("downlight", "ceiling", "outdoor", "wall light")
NO_CIRCUIT = {"Cat6", "baterai", "cadangan"}


def back_corners(body, way):
    """Four points just behind a device, near its corners. All of them need something solid."""
    axis = int(np.flatnonzero(way)[0])
    others = [i for i in range(3) if i != axis]
    half = (body.hi - body.lo) / 2
    for a in (-1, 1):
        for b in (-1, 1):
            p = body.middle.copy()
            p[axis] -= way[axis] * (half[axis] + 0.004)
            p[others[0]] += a * (half[others[0]] - 0.012)
            p[others[1]] += b * (half[others[1]] - 0.012)
            yield p


def is_solid_at(solids, p):
    return any(in_box(p, s.lo, s.hi) and s.mesh.contains([p])[0] for s in solids)


@check("every device sits on a wall or ceiling", serves=["services-of-today"])
def held(house):
    holds = [s for s in house.left if s.layer in HOLDS or s.name == "Floor slab"]
    yield Seen(f"{len(house.devices)} devices")
    for d in house.devices:
        for p in back_corners(house.device(house.left, d), np.array(LOOKS[d["f"]], float)):
            if not is_solid_at(holds, p):
                yield f"{d['id']} {d['kind']} in {d['room']}: nothing behind it at {p.round(2).tolist()}"
                break


@check("switches, sockets and data points can be reached", serves=["services-of-today"])
def within_reach(house):
    points = [d for d in house.devices if d["kind"] in ("switch", "socket", "data")]
    yield Seen(f"{len(points)} points")
    things = house.left.on(*BLOCKS)
    for d in points:
        body, way = house.device(house.left, d), np.array(LOOKS[d["f"]], float)
        hand = body.middle + way * (np.abs(way) @ (body.hi - body.lo) / 2 + 0.10)
        if thing := next((s for s in things if in_box(hand, s.lo, s.hi)), None):
            yield f"{d['id']} {d['kind']} in {d['room']}: blocked by {thing.name}"


@check("every room is lit, switched, served and cabled", serves=["services-of-today"])
def rooms_served(house):
    there = collections.defaultdict(collections.Counter)
    for d in house.devices:
        there[d["room"]][d["kind"]] += 1
    yield Seen(f"{len(there)} rooms")
    for room, kinds in there.items():
        if room.startswith(("K. tidur", "R. depan")):
            yield from (f"{room}: {kinds[kind]} {kind}, {least} needed" for kind, least in BEDROOM if kinds[kind] < least)
    for room in BATHROOMS:
        yield from (f"{room}: no {kind}" for kind in BATHROOM if not there[room][kind])
        if not any(kind.startswith("heater") for kind in there[room]):
            yield f"{room}: no heater"


@check("every lamp has its switch, and every switch a lamp", serves=["services-of-today"])
def lamps_and_switches(house):
    switches, used = {d["id"] for d in house.devices if d["kind"] == "switch"}, set()
    lamps = [d for d in house.devices if d["kind"] in LAMPS and not d["note"].startswith("sensor")]
    yield Seen(f"{len(lamps)} lamps, {len(switches)} switches")
    for d in lamps:
        for gang in d["note"].split("/"):
            switch = gang.rstrip("abcd")
            used.add(switch)
            if switch not in switches:
                yield f"{d['id']}: switch {gang} does not exist"
    yield from (f"{s} works no light" for s in sorted(switches - used))


@check("circuits, breakers and earth-leakage switches fit", serves=["services-of-today", "nobody-gets-hurt"])
def circuits(house):
    rows, _ = services.power()
    known = {c[0] for c in services.CIRCUITS} | NO_CIRCUIT
    yield Seen(f"{len(rows)} circuits, the fullest at {max(r[6] for r in rows):.0%} of its breaker")
    yield from (f"circuit {c[0]} has no earth-leakage switch" for c in services.CIRCUITS if c[0] not in services.RCD)
    yield from (f"{d['id']}: circuit {d['circuit']} does not exist" for d in house.devices if d["circuit"] and d["circuit"] not in known)
    yield from (f"{r[0]}: {r[6]:.0%} of its breaker, drop {r[7]:.1%}" for r in rows if r[6] > 0.8 or r[7] > 0.04)


@check("no socket is near a shower", serves=["nobody-gets-hurt"])
def dry_sockets(house):
    sockets = [d for d in house.devices if d["kind"] == "socket" and d["room"].startswith("K. mandi")]
    yield Seen(f"{len(sockets)} sockets in bathrooms, 0.6 m")
    for d in sockets:
        for z, (x0, x1, y0, y1) in SHOWERS:
            away = math.hypot(max(x0 - d["x"], 0, d["x"] - x1), max(y0 - d["y"], 0, d["y"] - y1))
            if z - 3.2 <= d["z"] < z and away < 0.6:
                yield f"{d['id']}: {away:.2f} m from the shower"
