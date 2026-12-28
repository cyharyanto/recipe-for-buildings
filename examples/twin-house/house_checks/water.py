"""Water runs away from the house, reaches every tap, and leaves by a drain."""

import math

import numpy as np
import services
from checking import Seen, check
from levels import STREET
from measure import in_box, to_box, to_line, top_at, underside_at
from project import PLOT

LEAST_FALL = 0.0095  # 1 %, with a little for rounding
FULL = 0.70  # share of a gutter or pipe that a design rain may fill
# surface, from y, to y, least fall
SURFACES = (
    ("Carport paving 1", 2.4, 0.1, 0.015),
    ("Carport paving 3", 4.9, 2.9, 0.015),
    ("Front garden", 2.4, 0.1, 0.015),
    ("Yard paving", 12.6, 14.4, 0.015),
    ("Back balcony finish 2", 12.55, 13.7, 0.01),
    ("Carport balcony finish 2", 4.95, 3.85, 0.01),
    ("Canopy sheet", 4.9, 0.2, 0.02),
    ("Rain canopy bedroom window roof", 2.45, 1.95, 0.02),
)
YARD_CHANNEL = (("a", 0.15, 4.35), ("b", 5.95, 4.60))  # each bed falls from the first x to the second
OUTSIDE_THE_PUMP = {"Air bersih dari meter", "Keran taman depan"}  # filled by the street's own pressure
BEYOND_THE_SEPTIC_UNIT = {"Buangan septik", "Bekas bak dapur"}  # the way out, and the sink that goes through the grease trap


@check("every drain falls the whole way", serves=["rain-runs-away"])
def drains_fall(house):
    drains = house.pipes.of("storm", "soil", "waste", "spout", "cond")
    yield Seen(f"{len(drains)} drains, at least 1 %")
    for p in drains:
        for a, b in zip(p["pts"], p["pts"][1:]):
            run = math.dist(a[:2], b[:2])
            if run > 0.12 and (a[2] - b[2]) / run < LEAST_FALL:
                yield f"{p['name']}: fall {(a[2] - b[2]) / run:.2%}"


@check("ground, yard, balconies and canopies fall away from the house", serves=["rain-runs-away"])
def surfaces_fall(house):
    yield Seen(f"{len(SURFACES)} surfaces in each unit")
    for name, y0, y1, least in SURFACES:
        for unit in house.units:
            s = unit.named(name)
            fall = (top_at(s, s.middle[0], y0) - top_at(s, s.middle[0], y1)) / abs(y1 - y0)
            if fall < least - 1e-4:
                yield f"{unit.name} {name}: {fall:.2%}"


@check("used air leaves the house", serves=["services-of-today"])
def air_leaves(house):
    ducts = house.pipes.of("air")
    yield Seen(f"{len(ducts)} ducts")
    for p in ducts:
        _, y, z = p["pts"][-1]
        if not (z > 7.5 or y > 12.55):
            yield f"{p['name']} does not end in the open"


@check("gutters and the yard channel fall to their outlets", serves=["rain-runs-away"])
def gutters_fall(house):
    yield Seen("gutters 0.5 %, yard channel 1 %")
    for unit in house.units:
        for s in unit.starting("Gutter"):
            if " end " in s.name:
                continue
            outlet, far = sorted((unit.x(s.lo[0]), unit.x(s.hi[0])))
            outlet, far = unit.x(outlet + 0.01), unit.x(far - 0.01)
            fall = (underside_at(s, far, s.middle[1]) - underside_at(s, outlet, s.middle[1])) / abs(far - outlet)
            if fall < 0.0049:
                yield f"{unit.name} {s.name} falls {fall:.2%}"
        for bed, high, low in YARD_CHANNEL:
            s = unit.named(f"Yard channel bed {bed}")
            fall = (top_at(s, unit.x(high), 14.55) - top_at(s, unit.x(low), 14.55)) / abs(low - high)
            if fall < LEAST_FALL:
                yield f"{unit.name} channel bed {bed} falls {fall:.2%}"


@check("the water of every air conditioner runs to a drain", serves=["services-of-today", "rain-runs-away"])
def conditioners_drain(house):
    units = [d for d in house.devices if d["kind"] == "ac"]
    channels = [s for s in house.left if "channel" in s.name]
    storm = house.pipes.of("storm")
    yield Seen(f"{len(units)} units")
    for d in units:
        run = house.pipes.runs.get(f"Kondensat {d['id']}")
        if run is None:
            yield f"{d['id']}: no pipe for its water"
            continue
        body = house.device(house.left, d)
        start, end, heights = np.array(run["pts"][0]), run["pts"][-1], [p[2] for p in run["pts"]]
        if not in_box(start, body.lo - 0.02, body.hi + 0.02) or start[2] > body.middle[2]:
            yield f"{d['id']}: its water pipe does not start at the tray"
        if any(b >= a for a, b in zip(heights, heights[1:])):
            yield f"{d['id']}: its water pipe rises"
        away = min([to_line(end, p["pts"]) for p in storm] + [to_box(end, s.lo, s.hi) for s in channels])
        if away > 0.06:
            yield f"{d['id']}: its water ends {away:.2f} m from any drain"


@check("the floor lies above street, carport and yard", serves=["rain-runs-away"])
def levels(house):
    road = next(s for s in house if s.name == "Road").hi[2]
    floor = house.left.named("Floor slab").hi[2]
    carport = house.left.named("Carport paving 3")
    to_street = [p for p in house.pipes if p["pts"][-1][1] == STREET]  # pipes that end at the street drain, 0.20 m before the plot
    rows = {
        "floor over road": (floor - road, 0.40),
        "floor over carport at the door": (floor - top_at(carport, carport.middle[0], 4.95), 0.15),
        "floor over yard": (floor - 0.10, 0.10),
        "yard over the outlet of its pipe": (0.06 - services.PIPES[2]["pts"][-1][2], 0.25),
        "outlets over the bottom of the street drain": (min(p["pts"][-1][2] - p["d"] / 2 for p in to_street) + 0.65, 0.15),
    }
    yield Seen(", ".join(f"{what} {is_ * 1000:.0f} mm" for what, (is_, _) in rows.items()))
    yield from (f"{what}: {is_ * 1000:.0f} mm, {least * 1000:.0f} needed" for what, (is_, least) in rows.items() if is_ < least - 1e-4)


@check("a heavy rain fills no gutter or pipe too far", serves=["rain-runs-away"])
def rain(house):
    rows = services.hydraulics()
    fullest = max(rows, key=lambda r: r[2] / r[3])
    yield Seen(f"{PLOT['design_rain']:.0f} mm/h, the fullest: {fullest[0]} {fullest[2] / fullest[3]:.0%}, limit {FULL:.0%}")
    yield from (f"{name}: {flow / room:.0%}" for name, _, flow, room in rows if flow / room > FULL)


@check("every fixture gets its water and its drain", serves=["services-of-today"])
def fixtures(house):
    """A pipe that only passes by brings no water: one of its two ends must be at the fixture."""
    yield Seen(f"{len(services.FIXTURES)} fixtures")
    for name, bounds, systems in services.FIXTURES:
        lo, hi = np.array(bounds[::2]), np.array(bounds[1::2])
        for system in systems:
            runs = house.pipes.of(system)
            whole = name.startswith("Pemanas") and system == "hot"  # hot water leaves a heater in both directions
            away = min((to_box(p, lo, hi) for r in runs for p in (r["pts"] if whole else (r["pts"][0], r["pts"][-1]))), default=9)
            if away > 0.10:
                yield f"{name}: no {system} pipe ends there; the nearest end is {away:.2f} m away"


@check("the sink drains through its grease trap", serves=["services-of-today"])
def grease_trap(house):
    trap = house.left.named("Grease trap")
    into, out = house.pipes["Bekas bak dapur"], house.pipes["Keluar perangkap lemak"]
    yield Seen(f"{into['name']}, then {out['name']}")
    inside = lambda p: in_box(np.array(p), trap.lo - 0.02, trap.hi + 0.04)
    round_it = min(to_line(into["pts"][-1], p["pts"]) for p in house.pipes.of("waste", "soil") if p is not into)
    if not (inside(into["pts"][-1]) and inside(out["pts"][0]) and not inside(out["pts"][-1])) or round_it < 0.10:
        yield "the water does not go in at one side of the trap and out at the other"


@check("every pipe leads back to the pump or on to the septic unit", serves=["services-of-today"])
def all_connected(house):
    clean = house.pipes.reached_from("Air bersih rumah", "cold")
    foul = house.pipes.reached_from("Air kotor utama", "soil", "waste", "vent")
    yield Seen(f"{len(clean)} pipes from the pump, {len(foul)} to the septic unit")
    yield from (f"{p['name']}: not connected to the pump" for p in house.pipes.of("cold") if p["name"] not in clean | OUTSIDE_THE_PUMP)
    yield from (f"{p['name']}: does not reach the septic unit" for p in house.pipes.of("soil", "waste") if p["name"] not in foul | BEYOND_THE_SEPTIC_UNIT)
