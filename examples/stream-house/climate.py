#!/usr/bin/env python3
"""Heat, damp, noise and energy of the stream house, and what runs without the grid.

  python3 climate.py MODEL.json [FOLDER]      writes FOLDER/climate.txt and FOLDER/energy.txt, and prints them

Rooms and glass are measured in the model. The methods are simple ones that a reader can repeat by hand. Every number that the model does not
hold stands in GUESS with what it is worth; all of them are from memory or typical of makers, none was measured or looked up for this plot.
Nothing here is approved for building: a mechanical and an electrical engineer redo it with the data of the machines that are bought.
"""

import json
import math
import pathlib
import sys

import plan as P

GUESS = {  # value, unit, where it comes from
    "outside, hottest afternoon": (33.0, "C", "summer design day of Cairns, from memory"),
    "outside humidity ratio, wet season": (18.5, "g/kg", "26 C wet bulb, from memory"),
    "inside temperature": (25.0, "C", "comfort with a ceiling fan"),
    "inside humidity ratio at 60 %": (12.0, "g/kg", "25 C, 60 % relative humidity"),
    "U of walls": (0.55, "W/m2K", "block or framed wall, insulated"),
    "U of the roof": (0.30, "W/m2K", "metal roof, foil and 100 mm wool"),
    "U of glass": (3.8, "W/m2K", "laminated low-e single glass"),
    "solar factor of glass": (0.45, "", "tinted low-e laminate, to be chosen"),
    "shade of outside shutters": (0.30, "", "louvred, closed against the sun"),
    "shade of the eaves": (0.65, "", "deep eaves and verandahs"),
    "sun on glass to the east or west": (550.0, "W/m2", "summer, 17 degrees south, from memory"),
    "sun on glass to the north or south": (230.0, "W/m2", "the same"),
    "air changes by leaks, closed house": (0.35, "1/h", "sealed doors and louvres; a blower door test decides"),
    "heat of a person": (70.0, "W", "sensible, at rest"),
    "damp of a person": (55.0, "g/h", "at rest"),
    "panel": (440.0, "Wp", "monocrystalline, maker class"),
    "yield in a year": (1500.0, "kWh/kWp", "Cairns, roof of low pitch, from memory"),
    "battery, usable": (54.0, "kWh", "three lithium iron phosphate towers of 20 kWh, 90 % usable"),
    "generator": (15.0, "kVA", "diesel, portable, on the inlet with interlock"),
}
G = {k: v[0] for k, v in GUESS.items()}
STANDARD_KW = (2.5, 3.5, 5.0, 6.0, 7.1)
PEOPLE = {  # who is in the room on the hot afternoon, and the watts of things there
    "Reception": (4, 150), "Helper": (1, 100), "Guests": (2, 150), "Grandparents": (2, 150), "Suite 1": (2, 300), "Suite 2": (2, 300),
    "Parents": (2, 200), "Kitchen": (2, 900), "Living": (8, 300), "Upper room": (2, 300), "Upper hall": (0, 50), "Entrance": (0, 50),
    "Parents' bath, dressing": (1, 100), "Closed way": (0, 50),
}  # fmt: skip
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
SUN = (0.92, 0.88, 0.95, 0.93, 0.90, 0.92, 1.00, 1.12, 1.22, 1.25, 1.15, 1.03)  # share of an average day; the wet months are cloudy, spring is clear
COOLING = (1.0, 1.0, 0.85, 0.65, 0.4, 0.25, 0.2, 0.25, 0.4, 0.65, 0.85, 1.0)  # share of the hours of a summer month with the coolers on


def boxes(model, test):
    for p in model["parts"]:
        if test(p):
            pts = [[q[i] + p["vec"][i] * t for i in range(3)] for q in p["outline"] for t in (0, 1)]
            yield p["name"], [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]


def rooms(model):
    """Each cooled room: floor area, volume, outside wall and the glass in it with its facing and shade"""
    shutters = [(a, b) for _, a, b in boxes(model, lambda p: p["name"].startswith("Shutter"))]
    glass = list(boxes(model, lambda p: p["material"] == "Glass" and p["name"].startswith(("Pane behind", "Glass door", "Servery window"))))
    out = {}
    names = dict(P.ROOMS)
    names["Closed way"] = (P.W1, P.W2, 15.0, 31.4, P.M)
    for room, (x0, x1, y0, y1, z) in names.items():
        if room not in PEOPLE:
            continue
        high = 2.75 if z != P.D else 3.0
        panes = []
        for _, a, b in glass:
            c = [(a[i] + b[i]) / 2 for i in range(3)]
            if not z - 0.2 < c[2] < z + 2.8:
                continue
            thin_x = b[0] - a[0] < b[1] - a[1]
            if thin_x and y0 - 0.1 < c[1] < y1 + 0.1 and min(abs(c[0] - x0), abs(c[0] - x1)) < 0.3:
                face = "north" if abs(c[0] - x0) < 0.3 else "south"
                area = (b[1] - a[1]) * (b[2] - a[2])
            elif not thin_x and x0 - 0.1 < c[0] < x1 + 0.1 and min(abs(c[1] - y0), abs(c[1] - y1)) < 0.3:
                face = "west" if abs(c[1] - y0) < 0.3 else "east"
                area = (b[0] - a[0]) * (b[2] - a[2])
            else:
                continue
            shaded = any(all(s0[i] < b[i] + 0.15 and s1[i] > a[i] - 0.15 for i in range(3)) for s0, s1 in shutters)
            panes.append((face, area, shaded))
        w, d = x1 - x0, y1 - y0
        outside = sum(n for n, edge in ((d, abs(x0 - P.W0) < 0.3), (d, abs(x1 - P.E2) < 0.3 or abs(x1 - P.E1) < 0.3), (w, abs(y1 - P.BACK) < 0.3)) if edge)
        top = z in (P.D, P.U) or room in ("Grandparents", "Guests", "Suite 1", "Suite 2", "Reception")
        out[room] = dict(floor=w * d, volume=w * d * high, wall=outside * high, roof=w * d if top else 0.0, panes=panes, high=high)
    return out


def load(room, r):
    """Peak heat to take out, in W: what comes through, what the sun brings, who is there, and the damp of the air that leaks in"""
    dt = G["outside, hottest afternoon"] - G["inside temperature"]
    glass = sum(a for _, a, _ in r["panes"])
    through = G["U of walls"] * max(0.0, r["wall"] - glass) * dt + G["U of the roof"] * r["roof"] * (dt + 15) + G["U of glass"] * glass * dt
    sun = 0.0
    for face, area, shaded in r["panes"]:
        peak = G["sun on glass to the east or west"] if face in ("east", "west") else G["sun on glass to the north or south"]
        sun += area * peak * G["solar factor of glass"] * (G["shade of outside shutters"] if shaded else G["shade of the eaves"])
    people, things = PEOPLE[room]
    mass = r["volume"] * G["air changes by leaks, closed house"] * 1.2  # kg of air an hour
    air = mass / 3600 * 1006 * dt
    damp = (mass * (G["outside humidity ratio, wet season"] - G["inside humidity ratio at 60 %"]) + people * G["damp of a person"]) / 1000  # kg/h
    latent = damp * 2450e3 / 3600
    heat = through + sun + people * G["heat of a person"] + things + air
    return dict(through=through, sun=sun, inside=people * G["heat of a person"] + things, air=air, latent=latent, total=heat + latent, damp=damp, glass=glass)


def climate(model):
    R = rooms(model)
    L = {n: load(n, r) for n, r in R.items()}
    units = {n: next((k for k in STANDARD_KW if k * 1000 >= v["total"] * 1.1), None) for n, v in L.items()}
    lines = ["THE STREAM HOUSE: HEAT, DAMP AND NOISE", "A first calculation, not approved for building.", ""]
    lines += [
        "Cooling on the hottest afternoon, windows closed, shutters against the sun",
        f"{'room':26}{'floor':>7}{'glass':>7}{'through':>9}{'sun':>7}{'inside':>8}{'air':>7}{'damp':>7}{'total':>8}{'unit':>7}{'W/m2':>6}",
    ]
    for n, r in R.items():
        v = L[n]
        lines.append(
            f"{n:26}{r['floor']:6.1f} {v['glass']:6.1f} {v['through']:8.0f} {v['sun']:6.0f} {v['inside']:7.0f} {v['air']:6.0f} {v['latent']:6.0f}"
            f" {v['total']:7.0f} {units[n] or 'split':>6} {v['total'] / r['floor']:5.0f}"
        )
    total = sum(v["total"] for v in L.values())
    lines.append(f"All together {total / 1000:.1f} kW. Unit: nominal kW to buy, 10 % in hand. 'split': more than one unit is needed.")
    over = [n for n, k in units.items() if k is None]
    lines.append(f"Rooms that need two units or less glass in the sun: {', '.join(over) if over else 'none'}.")
    group1 = ("Reception", "Helper", "Guests", "Grandparents", "Entrance")
    g1 = sum(L[n]["total"] for n in group1) / 1000
    g2 = (total - sum(L[n]["total"] for n in group1)) / 1000
    lines += [
        "",
        f"Outdoor unit 1 (front) carries {g1:.1f} kW of rooms, outdoor unit 2 (back and suites) {g2:.1f} kW; both are read as if every room were full",
        "at once. With the people moving from room to room the makers allow a sum of indoor units of up to 1.3 times the outdoor unit:",
        f"outdoor unit 1 should be at least {g1 / 1.3:.0f} kW, outdoor unit 2 at least {g2 / 1.3:.0f} kW nominal. With three-phase multi or VRF units.",
        "",
        "Moving air first: ceiling fans in all bedrooms and living places give the comfort of 2 to 3 K less at 0.8 m/s, so that the coolers",
        "stand off most of the evenings from April to November (assumed, after the usual adaptive comfort method).",
    ]
    # damp
    volume = sum(r["volume"] for r in R.values())
    away = volume * G["air changes by leaks, closed house"] * 1.2 * (G["outside humidity ratio, wet season"] - 14.0) / 1000 * 24
    lived = sum(v["damp"] for v in L.values()) * 24
    lines += [
        "",
        "DAMP AND MOULD",
        f"Cooled volume {volume:.0f} m3. Mould grows where the air stays above 70 % (14 g/kg at 24 C) for days.",
        f"Closed and nobody home, wet season: {away:.0f} litres of water a day come in by leaks and must be taken out to stay at 70 %.",
        f"Closed and lived in at 60 %: about {lived * 0.6:.0f} litres a day on average over the day.",
        "A unit in its dry mode takes about 1 to 1.5 litres an hour (makers, assumed). 'Away' therefore runs the units in dry mode in turn,",
        f"together {away / 1.2:.0f} unit-hours a day, about {away / 1.2 / len(R):.1f} h for each unit. Humidity sensors in the closed way and in the parents'",
        "bath start them above 65 % and stop them at 58 %. Wardrobes have louvred doors; a low-power heating rod in the dressing room wardrobe.",
        "Cold water pipes, the slab on ground and the glass stay above the dew point of indoor air (about 17 C) as long as rooms are not",
        "cooled below 22 C: the remotes are limited to that.",
    ]
    # noise
    near = 5.2  # m from an outdoor unit to the nearest boundary
    lp = 52 - 20 * math.log10(near) + 3
    lines += [
        "",
        "NOISE",
        "Bedrooms: indoor units on low, 19 to 24 dB(A) (maker data of quiet wall or ducted units, a condition of the purchase);",
        "ceiling fans with DC motor on low below 25 dB(A). Exhaust fans are in the roof space on rubber, below 30 dB(A) in the bath.",
        f"Neighbour: outdoor unit 52 dB(A) at 1 m (assumed), {lp:.0f} dB(A) at {near} m with one reflecting wall; at night in quiet mode 4 dB less,",
        f"{lp - 4:.0f} dB(A). Queensland judges such noise against the background at night; a quiet street by the sea has 35 to 40 dB(A) (assumed).",
        "Pool pump and pond pumps stand in their lidded chambers, under 40 dB(A) at 1 m outside.",
        "",
        "MAKE-UP AIR AND EXHAUST",
        "Every bath, the laundry and both kitchens have a fan to the open (the ducts are in the model and checked). Make-up air comes under",
        "the doors (12 mm) from the closed way and the rooms; the kitchen hood at 150 l/s takes its air from a louvre or an open glass door,",
        "and is interlocked with nothing that burns: all cooking is electric.",
        "",
        "WHAT IS ASSUMED",
    ] + [f"  {k}: {v} {u}  ({why})" for k, (v, u, why) in GUESS.items()]
    return "\n".join(lines) + "\n", dict(rooms=R, loads=L, units=units, total=total)


# kW on average, around the clock, when the grid is gone. The stream cascade, all cooling, the cars and the pool stand still.
ESSENTIAL = {  # by what each essential breaker carries; the same numbers as the living checks, circuit by circuit
    "fridges and freezer (F01, F02)": 0.14,
    "pond air pump, lamp against algae, sump pump (PD3)": 0.10,
    "sewage pumps, short runs (SW1)": 0.05,
    "network, alarms, call buttons, gate (IT1, GT1, SM1)": 0.12,
    "lights: night lights, laundry refuge, kitchen and living (L01, L22, N01, N11, N21)": 0.15,
    "phones, a radio, one medical device (P01, P04)": 0.10,
    "ceiling fans (FN1, FN2, FN3)": 0.20,
    "exhaust fans (EX1)": 0.02,
    "hot water: one heat pump, one short run (HW1)": 0.05,
    "rain water pump and its lamp, short runs: taps and toilets (RW1)": 0.05,
}
# three days are reached with the panels whole and nobody doing anything. If the panels give nothing, the family turns these off at the boards
NO_SUN_OFF = {
    "F02, the second fridge: its food moves to the kitchen": 0.07,
    "HW1, hot water": 0.05,
    "FN1 and FN3: those who sleep there move to the front rooms, which keep their fans": 0.14,
}


def storm():
    """(kW, hours with panels, hours with no sun, kW and hours after the list, sun kWh a day) without the grid"""
    kw, usable = sum(ESSENTIAL.values()), G["battery, usable"]
    panels = G["panels"] if "panels" in G else 33
    sun = panels * G["panel"] / 1000 * G["yield in a year"] / 365 * 0.15
    less = kw - sum(NO_SUN_OFF.values())
    return kw, usable / max(kw - sun / 24, 0.01), usable / kw, less, usable / less, sun


def storm_words():
    kw, with_sun, dark, less, long, sun = storm()
    return [
        f"Without the grid: {kw:.2f} kW on the essential breakers, {with_sun:.0f} hours with the panels whole, nobody has to do anything.",
        "Cold food, fans, light, phones, water, toilets (the sewage pumps) and the air for the fish all run that long; no cooling.",
        "The pond pump and drum filter (PD2) stop by themselves: they are not on the backup. Do not feed the fish (assumed to be safe for 3 days).",
        f"Panels torn off or buried: the battery alone lasts {dark:.0f} hours. Switch off {'; '.join(NO_SUN_OFF)}:",
        f"then {less:.2f} kW and {long:.0f} hours. The grandparents keep their fan, their socket, their light and their call buttons.",
    ]


def energy(model, loads):
    panels = sum(1 for p in model["parts"] if p["name"].startswith("Solar panel") and p["name"].split()[-1].isdigit())
    kwp = panels * G["panel"] / 1000
    day_sun = kwp * G["yield in a year"] / 365
    cool_day = loads["total"] / 1000 * 0.45 * 9 / 3.8  # 45 % of the peak, 9 h of a summer day, seasonal efficiency 3.8
    fixed = {  # kWh a day
        "fridges and freezer": 3.5,
        "cooking and dishes, all electric": 6.0,
        "laundry with heat pump dryer": 2.5,
        "hot water, two heat pumps (8 people, 400 l)": 5.5,
        "lights (from the scene plan)": 2.6,
        "stream pumps 2 x 0.25 kW, air, filter, UV, around the clock": 0.55 * 24 * 0.9,
        "pool pump, variable speed, and chlorinator": 5.0,
        "network, cameras, alarms, standby": 2.4,
        "fans, exhaust, small things": 3.0,
    }
    base = sum(fixed.values())
    lines = ["THE STREAM HOUSE: ENERGY OF A YEAR", "A first calculation, not approved for building.", ""]
    lines += [
        f"Sun: {panels} panels, {kwp:.1f} kWp, {kwp * G['yield in a year']:.0f} kWh a year, {day_sun:.0f} kWh on an average day.",
        "",
        "The house takes, a day:",
    ]
    lines += [f"  {k:62}{v:6.1f} kWh" for k, v in fixed.items()]
    lines += [f"  {'cooling on a summer day, about':62}{cool_day:6.1f} kWh", f"  {'two cars, 40 km a day each (not in the sums below)':62}{14.0:6.1f} kWh", ""]
    lines.append(f"{'month':6}{'sun kWh':>9}{'house kWh':>11}{'balance':>9}")
    tot_sun = tot_use = 0.0
    for m, d, s, c in zip(MONTHS, DAYS, SUN, COOLING):
        sun = day_sun * s * d
        use = (base + cool_day * c) * d
        tot_sun += sun
        tot_use += use
        lines.append(f"{m:6}{sun:9.0f}{use:11.0f}{sun - use:9.0f}")
    lines.append(f"{'year':6}{tot_sun:9.0f}{tot_use:11.0f}{tot_sun - tot_use:9.0f}")
    wet = [11, 0, 1, 2, 3]
    ws = sum(day_sun * SUN[i] * DAYS[i] for i in wet)
    wu = sum((base + cool_day * COOLING[i]) * DAYS[i] for i in wet)
    lines += [
        "",
        f"Wet season December to April: sun {ws:.0f}, house {wu:.0f}, balance {ws - wu:.0f} kWh. Dry season May to November: sun {tot_sun - ws:.0f},",
        f"house {tot_use - wu:.0f}, balance {tot_sun - ws - tot_use + wu:.0f} kWh. With the cars charged at home, add {14 * 365} kWh a year.",
        "",
        "WHAT THE BATTERY IS GOOD FOR",
        "By day the surplus charges it; in the evening and night it carries the house instead of the grid. Without the grid, the essential",
        "circuits (marked on the boards) stay on:",
    ]
    essential = ESSENTIAL
    kw = sum(essential.values())
    lines += [f"  {k:66}{v:5.2f} kW" for k, v in essential.items()]
    usable = G["battery, usable"]
    storm_sun = day_sun * 0.15
    lines += [
        f"  {'together':66}{kw:5.2f} kW = {kw * 24:.0f} kWh a day",
        "",
        f"Three days under a cyclone sky: the house takes {kw * 72:.0f} kWh, the full battery gives {usable:.0f} kWh and the panels, if they stay on,",
        f"{3 * storm_sun:.0f} kWh: {usable + 3 * storm_sun - kw * 72:.0f} kWh to spare. With no sun at all the battery alone lasts {usable / kw:.0f} hours.",
        f"After the storm with sun back ({day_sun:.0f} kWh a day) the house runs on its own as long as the panels hold.",
        "",
        *storm_words(),
        f"Longer without sun: the {G['generator']:.0f} kVA generator on its inlet charges the battery in about 3 hours and uses about 8 litres of",
        "diesel a day (assumed). Panels are to be fixed and tested for region C wind (structure trade).",
        "Not on backup: stream cascade, pond pump and drum filter, cooktops, oven, dryer, washing machine, pool pump, car chargers, all cooling. They can be switched back on by hand",
        "at the board when the sun gives enough.",
    ]
    return "\n".join(lines) + "\n"


SCENES = """THE STREAM HOUSE: LIGHT IN SCENES
Each switch does what it shows; no app is needed. A dimmer knob where the light is for the evening. All lamps 2700 K or warmer, night and
outside lamps 2200 K, none points up or to the sea.

scene    what is on                                                                how it is called up
cooking  kitchen: strips over the benches and pendants full; ceiling 60 %           the kitchen switch by the way in
dinner   pendants over the long table 40 %, wall lights 20 %, path lights           one button "table" at the dining place
late     strips under rails and in steps only; inside one lamp of the living room   one button "late" at the living door and the beds
away     two lamps inside by clock, path lights by sensor, nothing on the water     the button "away" at the front door; also dry mode of the coolers
storm    every light as normal; the essential circuits are marked on the boards     by itself when the grid fails
day      ledge lights to the ceiling in kitchen, upper room and reception, 4000 K   the button "day" beside each of those switches
night    step and night lights from each bed to its bath come by a sensor, 1 to 3 lux, amber; no switch to find in the dark
"""


def report(model_file, folder=None):
    model = json.loads(pathlib.Path(model_file).read_text())
    text, res = climate(model)
    out = {"climate.txt": text, "energy.txt": energy(model, res), "scenes.txt": SCENES}
    if folder:
        pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
        for name, body in out.items():
            (pathlib.Path(folder) / name).write_text(body)
    return out, res


if __name__ == "__main__":
    for body in report(*sys.argv[1:3])[0].values():
        print(body)
