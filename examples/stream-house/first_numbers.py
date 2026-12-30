#!/usr/bin/env python3
"""First numbers of the sketch: what the place and the wishes dictate before anything is worked out.   python3 first_numbers.py [MODEL.json]
They are rough on purpose, and no check of a finished design."""

import json
import sys

import plan as P
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

EYE, FAR = 1.60, -7.5  # the eye of somebody on the far side of the street


def look():
    out = {}
    walls = unary_union(
        [box(*[w[i] for i in (0, 2, 1, 3)]) for w in (r.walls for r in P.ROOFS.values())]
        + [box(P.E1, P.F1, P.E2, P.BACK), box(P.E0, P.CROSS[0], P.E1, P.CROSS[1])]
    )
    out["home inside its outer walls and posts, m2"] = walls.area
    cover = unary_union(
        [
            box(a, c, b, d)
            for a, b, c, d in (
                (max(r.rect[0], r.clip[0]), min(r.rect[1], r.clip[1]), max(r.rect[2], r.clip[2]), min(r.rect[3], r.clip[3])) for r in P.ROOFS.values()
            )
        ]
        + [box(P.GATE[0], P.GATE[2], P.GATE[1], P.GATE[3])]
    )
    out["roofs with their eaves, share of the plot"] = cover.area / (P.WIDE * P.DEEP)
    a, b, c, d = P.RAMPS
    out["ramps, 1 in"], out["way beside the home, 1 in"] = (b - a) / (P.A - P.M), (P.STEPS[2] + 0.9 - P.FRONT) / (0.10 - P.GARDEN)
    for k, r in P.ROOFS.items():
        (x0, x1, y0, y1), eave = r.rect, r.eave
        top = eave + P.SLOPE * min(x1 - x0, y1 - y0) / 2
        out[f"ridge of the roof '{k}', m above the street"] = top
        if k == "front":
            slope = (top - EYE) / ((y0 + y1) / 2 - FAR)
        else:
            out["  hidden behind the front roof, m to spare"] = min(
                out.get("  hidden behind the front roof, m to spare", 99), EYE + slope * (y0 + min(x1 - x0, y1 - y0) / 2 - FAR) - top
            )
    for name, z in (("sitting at the table", P.D + 1.15), ("standing on the terrace", P.D + 1.60)):
        for y in (52.0, 100.0):
            out[f"the sea, {name}: plants {y - 50:.0f} m behind the boundary may grow to, m"] = z - P.land(y)
    # what can be closed and cooled
    size = lambda n: (P.ROOMS[n][1] - P.ROOMS[n][0]) * (P.ROOMS[n][3] - P.ROOMS[n][2])
    x0, x1, y0, y1 = P.COOL_WAY
    cool = sum(map(size, P.COOL)) + (x1 - x0) * (y1 - y0)
    every = sum(map(size, P.ROOMS)) + (x1 - x0) * (y1 - y0) + (P.E2 - P.E1) * (P.DINING - P.FRONT)
    out["rooms that can be closed and cooled, m2"], out["of all floors under a roof, share"] = cool, cool / every
    out["cooling when all of them run, kW"] = 0.12 * cool  # 120 W/m2: a rule of thumb for shaded rooms with insulation in the tropics
    out["kWh a day: cooling"] = 0.12 * cool / 4.0 * 5  # four parts of cool for one of power; as if all ran at full power for 5 h
    # the stream
    vol = [P.volume(k) for k in range(len(P.POOLS))]
    area = sum(P.stream(y0, y1).area for y0, y1, _ in P.POOLS)
    out["stream and pond, m2 of water"], out["stream and pond, m3"], out["of that the large pond, m3"] = area, sum(vol), vol[-1]
    lift = P.POOLS[0][2] - P.POOLS[-1][2]
    flow = P.SPILL * 100 * 0.140  # m3/h: 125 to 150 litres an hour for each cm of a fall, rules of thumb from pond builders
    out["falls"], out["height of all falls, m"], out["water over the falls, m3/h"] = len(P.POOLS) - 1, lift, flow
    power = lambda q, h: q / 3600 * 1000 * 9.81 * h / 0.5 / 1000  # kW, half of it lost in pump and motor
    falls, filt = power(flow, lift + 1.5), power(vol[-1], 1.5)  # 1.5 m lost in pipes and filter; the pond through its filter once an hour
    out["kWh a day: falls, day and night"], out["kWh a day: filter of the large pond"] = falls * 24, filt * 24
    run = 0.02 * area
    out["large pond rises when the pump stops, m"] = run / P.stream(*P.POOLS[-1][:2]).area
    x0, x1, y0, y1 = P.SWIM
    out["swimming pool, m3"] = (x1 - x0) * (y1 - y0) * P.SWIM_DEEP
    out["kWh a day: swimming pool, 6 h"] = 0.75 * 6
    out["lost to the air a day, m3"] = 0.006 * (area + (x1 - x0) * (y1 - y0))
    # what a cyclone does to the open roof over the table: rough, to see the order of it
    v = (
        json.loads((P.HERE / "regions.json").read_text(encoding="utf-8"))["Cairns, northern Queensland"]["design_wind"]["value"] * 0.91
    )  # low above flat, open ground
    lift = 1.2 * 0.6 * v * v / 1000 - 0.9 * 0.4  # kPa: a net 1.2 times the pressure of the wind upwards, less the weight of a light roof. Both assumed
    out["cyclone lifts the open roof, kPa"], out["one post beside the water holds down, kN"] = lift, lift * 3.0 * (P.E2 - P.E0 + 0.8) / 2
    return out


def rained_on(model):
    """Floors that belong under a roof and have none above them: {room: m2}"""
    roofs = unary_union(
        [
            Polygon([q[:2] for q in p["outline"]]).buffer(1e-4)
            for p in model["parts"]
            if p["tag"].startswith("06") and p["material"] in ("Roof", "Stone", "Glass")
        ]
    )
    (x0, x1, y0, y1), (a, b, c, d) = P.COOL_WAY, (P.E1, P.E2, P.FRONT, P.DINING)
    under = {n: box(r[0], r[2], r[1], r[3]) for n, r in P.ROOMS.items()}
    under |= {
        "closed way along the court": box(x0, y0, x1, y1),
        "ramps and porch": box(a, c, b, d),
        "way across the court": box(P.W2, P.CROSS[0] + 0.1, P.E0, P.CROSS[1] - 0.1),
        "way before the bedrooms": box(P.E0, P.CROSS[0], P.E1, P.CROSS[1]),
    }
    under |= {"stair to the upper room": box(P.STAIR[0], P.STAIR[2], P.STAIR[1], P.KITCHEN - 0.1)}
    under |= {"before the door": box(P.W0, 7.7, P.ARRIVE, P.FRONT)}
    return {n: round(q.difference(roofs).area, 2) for n, q in under.items() if q.difference(roofs).area > 0.01}


if __name__ == "__main__":
    got = look()
    if len(sys.argv) > 1:
        n = sum(p["name"].startswith("Solar panel") for p in json.load(open(sys.argv[1], encoding="ascii"))["parts"])
        south = sum(p["name"].startswith("Solar panel south") for p in json.load(open(sys.argv[1], encoding="ascii"))["parts"])
        sun = json.loads((P.HERE / "regions.json").read_text(encoding="utf-8"))["Cairns, northern Queensland"]["sun"]["value"]
        got["solar panels"], got["of these to the south"] = n, south
        got["kWh a day from them (0.44 kW each; to the south 0.85 of that, our own guess)"] = 0.44 * sun * (n - south * 0.15)
    for name, room in P.ROOMS.items():
        got[f"room, m2: {name}"] = (room[1] - room[0]) * (room[3] - room[2])
    if len(sys.argv) > 1:
        print("RAIN COMES IN, m2:", rained_on(json.load(open(sys.argv[1], encoding="ascii"))) or "nowhere")
    for k, v in got.items():
        print(f"{v:8.2f}  {k}")
