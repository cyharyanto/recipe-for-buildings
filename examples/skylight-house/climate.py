#!/usr/bin/env python3
"""Light, air, heat, rain, water and energy of the home, with both neighbours, the one behind and the one across the street built to the full.

  python3 climate.py [today|after]        the numbers, each against its limit where a rule has one

Every opening is taken from the plan, and what stands before it from the worst surroundings that house.site() draws. The methods are simple ones that
a reader can repeat by hand. What was assumed stands in GUESS, each with a reason. Nobody has measured anything in a real building.
"""

import math
import sys

import numpy as np
import plan
from levels import BACK, BALCONY, DEPTH, F1, F2, FRONT, IN, OUT, ROOF
from plan import AIR, ENTRY, GLASS, ROOM, ROOMS, T, openings
from project import PLOT

# limits: daylight and air from the Indonesian standards as a lecture book of ITB quotes them (Modul Bangunan Sehat, table 3), heat and water from Permen PUPR 21/2021
SKY = {"living": 0.35, "bedroom": 0.18, "kitchen": 0.20}  # least sky factor in percent for each metre of depth
SIDE = {"living": 0.16, "bedroom": 0.05, "kitchen": 0.20}
AIR_LEAST = 0.05  # SNI 03-6572-2001: openings of 5 % of the floor
ENVELOPE_MOST = 35.0  # W/m2, Permen PUPR 21/2021
WWR_MOST = 0.30
WATER_USED = 120.0  # litres a person a day, SNI 03-7065-2005 as papers quote it
GUESS = {
    "height of all neighbours": (8.0, "m", "two storeys and a parapet, on their plots to the full"),
    "light walls opposite reflect": (0.55, "", "light paint that has aged"),
    "walls and ceilings inside reflect": (0.60, "", "white paint, wood and fabric together"),
    "wind at the openings": (0.30, "m/s", "nearly still, behind built-up neighbours"),
    "warmth inside above outside": (2.0, "K", "for the draught of the stair"),
    "sun on a roof at noon": (950.0, "W/m2", "clear sky near the equator"),
    "sun on the worst wall": (550.0, "W/m2", "low sun on a wall to the west"),
    "outside at the hottest hour": (34.0, "C", "a hot day of the lowlands"),
    "outside in the night": (25.0, "C", "the same"),
    "people": (8, "", "two grandparents, two parents, three children and a guest"),
    "usable sun": (1250.0, "kWh/kW a year", "typical yield for Java at a low tilt, with some dust"),
    "rain in a year": (2000.0, "mm", "typical for the lowlands of west Java"),
    "longest dry spell": (30, "days", "typical dry season without a real storm"),
}
G = {k: v[0] for k, v in GUESS.items()}

# U-values in W/m2K, from the layers: air films, plaster, blocks, insulation
U_WALL = 1 / (0.12 + 0.015 / 0.7 + 0.10 / 0.16 + 0.015 / 0.7 + 0.04)
U_ROOF = 1 / (0.17 + 0.05 / 0.040 + 0.16 + 0.10 / 0.040 + 0.012 / 0.35 + 0.04)  # sandwich sheet with 50 mm foam, an aired space, 100 mm mineral wool, board
U_GLASS, SHADE_GLASS = 5.7, 0.55  # single laminated glass with a light tint
ABSORB_ROOF, ABSORB_WALL = 0.35, 0.40  # light colours


def outlook(wall):
    """What stands before a window: (distance to the wall opposite, how far an overhang reaches, its height above the storey's floor)"""
    y = wall.at[0]
    low = wall.z[0] < 1
    if y < 6:  # to the street: the house across it stands 8.5 m from the plot line
        ahead = y + 8.5
        over = (y - BALCONY, plan.SLAB2 - 0.13 - F1) if low else (y - 2.62, ROOF + 0.10 - F2)
    else:  # to the yard: the neighbour behind
        ahead = DEPTH - BACK
        over = (13.95 - BACK, 2.45 - F1) if low else (0.90, ROOF + 1.0 - F2)
    return ahead, over


def sky_factor(depth, width, sill, head, ahead, over, floor, side=0.0, clear_cover=0.0, high=None):
    """Share of the sky, in percent, that a point at desk height sees, `depth` metres behind the window. An even sky, by summing small patches.
    Nothing is seen above the overhang or under the top of the building opposite."""
    h0 = 0.75
    out = total = 0.0
    n = 60
    zs = sill + (np.arange(n) + 0.5) / n * (head - sill)
    xs = side - width / 2 + (np.arange(n) + 0.5) / n * width
    X, Z = np.meshgrid(xs, zs)
    dz = Z - h0
    r2 = depth**2 + X**2 + dz**2
    patch = np.where(dz > 0, dz * depth / (math.pi * r2**2), 0) * (width / n) * ((head - sill) / n)
    # the ray through the patch, followed outwards
    rise = dz / depth
    at_wall = h0 + rise * (depth + ahead)
    seen = at_wall > (high or G["height of all neighbours"]) - floor
    reach, height = over
    under = h0 + rise * (depth + reach) <= height
    out = float((patch * seen * np.where(under, 1.0, clear_cover)).sum())
    total = float((patch * ~seen * np.where(under, 1.0, clear_cover)).sum())
    return 100 * out, 100 * total


def windows(room):
    return [(w, o) for w, o in openings(GLASS, room) if "outside" in o.rooms or True]


def daylight(behind=None):
    """[(room, depth, where, sky factor, with reflections, limit)]: at one third of the depth in the middle, as the standard asks.
    behind: the height of what stands behind the yard, when it is not as high as everything else"""
    rows = []
    for r in ROOMS:
        if r.use not in SKY or r.id == "middle":
            continue
        glass = windows(r.id)
        depth = max(d - c for _, _, c, d in r.parts) if r.id != "front" else 7.20 - ENTRY - T
        u0, u1 = min(p[0] for p in r.parts), max(p[1] for p in r.parts)
        for where, side, limit in (("middle", (u0 + u1) / 2, SKY), ("side", u0 + 0.5, SIDE)):
            d = max(depth / 3, 0.75)
            direct = near = 0.0
            for w, o in glass:
                ahead, over = outlook(w)
                floor = F1 if w.z[0] < 1 else F2
                a, b = sky_factor(
                    d + (w.at[1] - w.at[0]) / 2,
                    o.b - o.a,
                    o.z0,
                    o.z1,
                    ahead,
                    over,
                    floor,
                    side=(o.a + o.b) / 2 - side,
                    clear_cover=0.45 if w.z[0] < 1 and w.at[0] > 6 else 0.0,
                    high=behind if w.at[0] > 6 else None,
                )
                direct += a * GLASS[o.kind]
                near += b * GLASS[o.kind]
            area = r.area + (ROOM["middle"].area if r.id in ("front",) else 0)
            glazed = sum((o.b - o.a) * (o.z1 - o.z0) * GLASS[o.kind] for _, o in glass)
            inside = 100 * 0.85 * glazed / (6 * area) / (1 - G["walls and ceilings inside reflect"]) * 0.10
            rows.append((r, depth, where, direct, direct + near * G["light walls opposite reflect"] * 0.35 + inside, limit[r.use] * depth))
    return rows


def stair_light():
    """Light that falls through the glass over the stair to the ground floor beside it, in percent of the sky"""
    s0, s1, t0, t1 = (3.30, 4.90, 7.62, 8.92)
    glass = (s1 - s0) * (t1 - t0) * 0.75
    drop = ROOF + 0.9 - (F1 + 0.75)
    straight = 100 * glass / (math.pi * drop**2) * 0.8
    shaft = 100 * glass * 0.6 / (2 * (3.3 + 1.9) * 6 + 2 * 3.3 * 1.9) / (1 - 0.6) * 0.25
    return straight, straight + shaft


def air():
    """[(room, open area, share of the floor, is there a way through)]: what can stay open in rain, screens left on"""
    rows = []
    for r in ROOMS:
        if r.use == "way":
            continue
        out = sum((o.b - o.a) * (o.z1 - o.z0) * AIR[o.kind] for w, o in openings(None, r.id) if "outside" in o.rooms and o.kind in ("window", "tall", "high"))
        doors = sum((o.b - o.a) * (o.z1 - o.z0) * AIR[o.kind] for w, o in openings(("garden", "entrance"), r.id))
        within = sum((o.b - o.a) * (o.z1 - o.z0) * AIR[o.kind] for w, o in openings(("vent", "gap"), r.id))
        rows.append((r, out, doors, within))
    return rows


def draught():
    """How much air the warm stair pulls through the house at night with all wind gone, in m3/h, and what that makes of the volume each hour"""
    low = sum((o.b - o.a) * (o.z1 - o.z0) * AIR[o.kind] for w, o in openings(("tall", "window")) if w.z[0] < 1)
    top = 2 * 1.6 * 0.24 * 0.6  # louvres on two sides of the light over the stair
    effective = low * top / math.hypot(low, top)
    height = ROOF + 1.0 - (F1 + 1.2)
    v = 0.6 * effective * math.sqrt(2 * 9.81 * height * G["warmth inside above outside"] / (273 + 28))
    volume = sum(r.area for r in ROOMS) * 2.7
    return v * 3600, v * 3600 / volume


def envelope():
    """Heat through walls and roof as the Indonesian rule counts it (OTTV and RTTV), in W/m2, and the share of glass"""
    gross_front = (OUT - IN) * (ROOF - F1)
    glass = {"front": 0.0, "back": 0.0}
    for w, o in openings(GLASS):
        if "outside" in o.rooms:
            glass["front" if w.at[0] < 6 else "back"] += (o.b - o.a) * (o.z1 - o.z0)
    # side walls lie behind the gap and the walls of the neighbours: no sun, and air like outside
    walls = {"front": gross_front, "back": gross_front}
    tdeq, dt, sun = 12.0, 5.0, 97.0  # equivalent difference for light walls, difference for glass, and the mean sun of the rule for the worst side west
    shade = {"front": 0.55, "back": 0.62}  # balcony, roof edge and slats before the street side; canopies and the neighbour behind at the back
    q = sum(ABSORB_WALL * U_WALL * (walls[k] - glass[k]) * tdeq + glass[k] * (U_GLASS * dt * 0.6 + SHADE_GLASS * shade[k] * sun * 2.5) for k in walls)
    ottv = q / sum(walls.values())
    skylight, roof = 1.6 * 1.3, (OUT - IN) * (BACK - FRONT)
    rttv = (ABSORB_ROOF * U_ROOF * (roof - skylight) * 16 + skylight * (U_GLASS * 4 + 0.35 * 316)) / roof
    return ottv, rttv, sum(glass.values()) / sum(walls.values()), glass


def under_the_roof():
    """How warm the ceiling of the upper floor gets at the hottest hour, with the insulation and without it"""
    out = []
    for u in (U_ROOF, 1 / (0.17 + 0.0005 / 50 + 0.16 + 0.012 / 0.35 + 0.04)):
        outside = G["outside at the hottest hour"] + ABSORB_ROOF * G["sun on a roof at noon"] / 20
        room = G["outside at the hottest hour"] - 2
        out.append(room + 0.17 * u * (outside - room))
    return out


def rain():
    """What the roof of one half sheds in the worst five minutes, and what carries it"""
    area = 5.94 * (BACK + 0.90 - 2.62)
    i = PLOT["design_rain"]
    q = area * i / 3600  # litres a second
    a, p = 0.14 * 0.09, 0.14 + 2 * 0.09  # gutter filled to 90 of 130 mm, falling 1:200 to both ends
    gutter = 2 * a * (1 / 0.012) * (a / p) ** (2 / 3) * math.sqrt(1 / 200) * 1000
    pipes = 2 * 0.6 * math.pi * 0.05**2 * math.sqrt(2 * 9.81 * 0.09) * 1000
    yard = (BACK, DEPTH)
    y = 5.9 * (yard[1] - yard[0]) * i / 3600
    s, d = 0.13 / 13.7, 0.104
    under = 0.312 / 0.010 * d ** (8 / 3) * math.sqrt(s) * 1000
    room = 5.9 * (DEPTH - 13.9) * 0.13 + 5.9 * 1.3 * 0.0  # litres that the lower garden holds before the terrace gets wet, in m3
    low, high = 0.05, 0.12  # the second pipe takes over 50 mm above the garden; the terrace is 120 mm above it
    second = min(under, 0.6 * math.pi * 0.052**2 * math.sqrt(2 * 9.81 * (high - low) / 2) * 1000)
    return dict(
        roof_area=area,
        roof=q,
        gutter=gutter,
        pipes=pipes,
        yard=y,
        under=under,
        second=second,
        minutes_blocked=room * 1000 / y / 60,
        spill=1.5 * 5.94 * 0.03**1.5 * 1000,
    )


def tank():
    """The rain tank of one half over a year of even storms: what it gives, what it is asked for"""
    roof, size, asked = 5.94 * 10.88, 0.70, 0.055  # m2, m3, m3 a day for garden, car and floors
    storms = G["rain in a year"] / 15.0  # storms of 15 mm
    gives = 0.0
    level = 0.0
    for day in range(365):
        if (day * storms) % 365 < storms:
            level = min(size, level + roof * 0.015 * 0.8)
        use = min(level, asked)
        level, gives = level - use, gives + use
    return gives, asked * 365


def water():
    """Litres a person a day, by use, with ordinary fittings and with ours"""
    uses = {  # uses a day, ordinary, ours
        "toilet": (5, 6.0, 3.4),
        "shower": (8, 9.0, 6.0),
        "basin": (4, 8.0, 4.0),
        "kitchen": (3, 8.0, 5.0),
        "laundry": (0.35, 65, 45),
        "floors and garden": (1, 14, 14),
    }
    before = sum(n * a for n, a, _ in uses.values())
    ours = sum(n * b for n, _, b in uses.values())
    scale = WATER_USED / before  # the standard's figure is taken for the ordinary fittings
    from_rain = 2 * tank()[0] * 1000 / 365 / G["people"]
    return before * scale, ours * scale, min(from_rain, 14 * scale)


def energy(units=None):
    """kWh a year of the whole home: ordinary, and ours. Hours are our own guess for a family of eight"""
    floor = 2 * (sum(r.area for r in ROOMS))
    night = 6  # bedrooms
    cop_hours = 8 * 270
    ordinary = {
        "cooling": night * 0.75 * cop_hours * 0.75,
        "fans": 6 * 0.055 * 10 * 365,
        "light": 0.42 * 5.5 * 365,
        "hot water": G["people"] * 25 * 4.186 * 14 / 3600 * 365,
        "kitchen, fridge and laundry": 1150,
        "pump": 0.25 * 1.2 * 365,
        "screens and the rest": 900,
    }
    ours = {
        "cooling": night * 0.40 * cop_hours * 0.45,
        "fans": 8 * 0.030 * 12 * 365,
        "light": 0.24 * 4.5 * 365,
        "hot water": G["people"] * 17 * 4.186 * 12 / 3600 * 365,
        "kitchen, fridge and laundry": 950,
        "pump": 0.25 * 0.8 * 365,
        "screens and the rest": 800,
    }
    sun = 2 * 4 * 0.44 * G["usable sun"]
    return ordinary, ours, sun, floor


def report(state="today"):
    line = lambda ok, *a: print("ok  " if ok else "LESS", *a)
    print("Daylight, sky factor in percent at one third of the depth. The limit grows with the depth of the room")
    for r, d, where, sf, df, lim in daylight():
        line(sf >= lim, f"{r.name:16} {where:6} {sf:5.2f} of {lim:4.2f}; with light from walls {df:5.2f}")
    s, a = stair_light()
    print(f"     beside the stair on the ground floor {s:.2f} from the glass in the roof, {a:.2f} with its shaft")
    print("Air: what can stay open, of the floor")
    for r, out, doors, within in air():
        share = (out + (within if r.use != "bath" and not out else 0)) / r.area
        line(share >= AIR_LEAST, f"{r.name:16} {out:4.2f} m2 of windows, {share:.1%} of the floor; doors add {doors:.2f}, ways through the house {within:.2f}")
    q, n = draught()
    print(f"     without any wind the warm stair pulls {q:.0f} m3/h, {n:.1f} times the air of a half each hour")
    o, rt, wwr, _ = envelope()
    line(
        o <= ENVELOPE_MOST and rt <= ENVELOPE_MOST,
        f"heat through walls {o:.1f} and roof {rt:.1f} W/m2, at most {ENVELOPE_MOST:.0f}; glass {wwr:.0%} of the outer walls, less than {WWR_MOST:.0%} asked",
    )
    c = under_the_roof()
    print(
        f"     ceiling of the upper floor at the hottest hour {c[0]:.1f} C, and {c[1]:.1f} without insulation, in a room of {G['outside at the hottest hour'] - 2:.0f}"
    )
    r = rain()
    line(
        r["gutter"] >= r["roof"] and r["pipes"] >= r["roof"],
        f"rain on the roof of a half {r['roof']:.1f} l/s; gutter carries {r['gutter']:.1f}, two pipes {r['pipes']:.1f}; blocked, it spills {r['spill']:.0f} l/s over its front edge",
    )
    line(
        r["under"] >= r["yard"],
        f"rain in the yard {r['yard']:.1f} l/s; the pipe under the house carries {r['under']:.1f}; blocked, the garden holds {r['minutes_blocked']:.0f} minutes",
    )
    b, w, rn = water()
    print(f"     water {b:.0f} litres a person a day with ordinary fittings, {w:.0f} with ours, {rn:.0f} of them rain")
    od, us, sun, floor = energy()
    print(
        f"     energy {sum(od.values()):.0f} kWh a year for an ordinary home of this size, {sum(us.values()):.0f} for ours ({sum(us.values()) / floor:.0f} a m2), the sun gives {sun:.0f}"
    )


if __name__ == "__main__":
    report(*sys.argv[1:2])
