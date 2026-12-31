#!/usr/bin/env python3
"""What the stream house costs to build and to keep for 50 years, its energy, water and carbon. Counted on the finished model.

  python3 costs.py MODEL.json FOLDER     writes FOLDER/stream-house-costs.xlsx and FOLDER/reports/{cost,life,energy-water,carbon}.txt

Quantities come from quantities.py, prices from prices.json (each with its source, date and range). The workbook holds them as
inputs and computes everything from them with formulas, so that an estimator changes a price or a factor and sees the total move.
The same figures are computed here in Python for the reports and sheets; quantity_checks.py holds the two against each other after
the workbook has been recalculated. A first estimate: not a quotation, not approved for building or ordering.
"""

import datetime
import json
import math
import pathlib
import re
import sys

import climate as CL
import plan as P
import planting
import quantities as Q

HERE = pathlib.Path(__file__).resolve().parent
YEARS = 50
FINISH = ("Ground", "Structure", "Walls", "Roof", "Timber and steel", "Doors and windows", "Finishes", "Joinery", "Water and bathrooms",
          "Cooling and air", "Power and data", "Fences and gates", "Pool and pond", "Garden and outside")  # fmt: skip

# ---------------------------------------------------------------- 50 years
# (item, what is done, every how many years, share of the item's price each time, who, how it is reached)
LIFE = [
    ("roof_sheet", "Roof replaced (marine grade sheet 100 m from the sea)", 40, 1.0, "roofer", "scaffold"),
    ("roof_glass", "Glass roof over the way: seals and panes", 25, 0.6, "glazier", "ladder"),
    ("ridge", "Ridge and flashings: fixings and sealant", 15, 0.3, "roofer", "roof"),
    ("gutter", "Gutters and guards replaced", 20, 1.0, "roofer", "ladder or scaffold"),
    ("gutter_outlet", "Gutter outlets and leaf guards replaced", 15, 1.0, "roofer", "ladder"),
    ("downpipe", "Downpipes and clips replaced", 25, 1.0, "plumber", "ladder"),
    ("pipe_box", "Timber boxes of downpipes replaced", 20, 1.0, "carpenter", "ladder"),
    ("limewash", "Limewash renewed outside and in", 7, 0.8, "painter", "ladder, scaffold at the upper storey"),
    ("render", "Render patched where salt lifts it", 15, 0.15, "plasterer", "ladder"),
    ("paint", "Boards painted or oiled again", 6, 0.9, "painter", "ladder"),
    ("clad_wall", "Timber cladding boards replaced", 30, 0.35, "carpenter", "scaffold"),
    ("floor_tile", "Floor tiles regrouted and sealed", 15, 0.08, "tiler", "floor"),
    ("waterproof", "Wet rooms stripped, waterproofed and tiled again", 25, 3.0, "tiler and plumber", "room"),
    ("floor_timber", "Timber floor sanded and oiled", 10, 0.12, "floor finisher", "room"),
    ("decking", "Decking and landings replaced", 20, 1.0, "carpenter", "ground"),
    ("step_timber", "Timber steps refinished", 15, 0.3, "carpenter", "floor"),
    ("paving", "Paving relaid where it settles", 20, 0.2, "paver", "ground"),
    ("door_int", "Doors: hardware and seals", 20, 0.35, "carpenter", "floor"),
    ("door_front", "Front door refinished", 8, 0.08, "joiner", "floor"),
    ("sliding_glass", "Sliding doors: rollers, seals, hardware", 15, 0.12, "glazier", "floor"),
    ("window_glass", "Glazing: seals and screens", 20, 0.2, "glazier", "floor"),
    ("shutter", "Shutters oiled, runners renewed", 8, 0.12, "joiner", "floor; ladder upstairs"),
    ("shutter", "Shutters replaced", 30, 1.0, "joiner", "floor; ladder upstairs"),
    ("gate_leaf", "Entrance gate replaced", 25, 1.0, "joiner", "ground"),
    ("car_gate", "Car gate replaced", 20, 1.0, "joiner", "ground"),
    ("blind", "Blinds replaced", 8, 1.0, "maker", "floor"),
    ("curtain", "Curtains replaced", 12, 1.0, "maker", "floor"),
    ("flyscreen", "Insect screens: mesh replaced", 10, 0.5, "screen fitter", "floor; ladder upstairs"),
    ("screen_track", "Screen track and rollers", 15, 0.5, "joiner", "ladder"),
    ("cabinet", "Kitchen and laundry rebuilt", 25, 1.0, "joiner", "floor"),
    ("cabinet_tall", "Cupboards: hinges and fronts", 25, 0.35, "joiner", "floor"),
    ("appliances", "Appliances replaced", 12, 1.0, "supplier", "floor"),
    ("sink_tap", "Kitchen taps replaced", 12, 1.0, "plumber", "floor"),
    ("vanity", "Basin mixers and vanities", 20, 0.6, "plumber, joiner", "floor"),
    ("toilet", "Toilet suites replaced", 25, 1.0, "plumber", "floor"),
    ("shower", "Shower mixers and screens", 15, 0.4, "plumber", "floor"),
    ("valve", "Valves, traps and taps replaced", 20, 1.0, "plumber", "cabinets and lids"),
    ("pipe_water", "Water pipes renewed (PEX has a rated life of about 50 years)", 50, 1.0, "plumber", "under slabs through sleeves, not all of it in reach"),
    ("pit", "Grates and covers replaced", 20, 0.25, "plumber", "ground"),
    ("channel", "Channel drain grates replaced", 20, 0.3, "plumber", "ground"),
    ("pump_water", "Water and sewage pumps replaced", 10, 1.0, "plumber", "lid from above"),
    ("water_plant", "Filters and UV unit renewed", 10, 1.0, "plumber", "cabinet"),
    ("heatpump_hw", "Hot water heat pumps replaced", 10, 1.0, "plumber", "ground"),
    ("ac_outdoor", "Outdoor cooling units replaced (salt air)", 12, 1.0, "refrigeration mechanic", "ground"),
    ("ac_indoor", "Indoor cooling units replaced", 15, 1.0, "refrigeration mechanic", "ladder"),
    ("fan", "Ceiling fans replaced", 15, 1.0, "electrician", "ladder"),
    ("exhaust_fan", "Exhaust fans replaced", 12, 1.0, "electrician", "from below, through its grille"),
    ("hood", "Rangehoods replaced", 15, 1.0, "electrician", "floor"),
    ("cowl", "Roof cowls replaced", 25, 1.0, "roofer", "roof"),
    ("condensate_trap", "Membrane traps of the cooling units replaced", 10, 1.0, "plumber", "step ladder"),
    ("pv", "Solar panels replaced", 27, 0.8, "solar installer", "roof"),
    ("inverter", "Inverter replaced", 12, 1.0, "solar installer", "ground"),
    ("battery", "Battery towers replaced", 13, 0.8, "solar installer", "ground"),
    ("board", "Switchboards: devices renewed", 30, 0.5, "electrician", "floor"),
    ("breaker", "Safety switches replaced", 20, 0.5, "electrician", "boards"),
    ("charger", "Car chargers replaced", 12, 1.0, "electrician", "ground"),
    ("gate_motor", "Gate motor replaced", 10, 1.0, "gate fitter", "ground"),
    ("light", "Light fittings and drivers replaced", 15, 1.0, "electrician", "ladder"),
    ("strip", "Light strips replaced", 10, 1.0, "electrician", "under rails and shelves"),
    ("point", "Sockets and switches replaced", 25, 1.0, "electrician", "floor"),
    ("data_dev", "Network equipment replaced", 7, 1.0, "network installer", "cupboard"),
    ("security", "Cameras and intercom replaced", 8, 1.0, "security installer", "ladder"),
    ("alarm", "Smoke and heat alarms replaced (10 years is the law's life)", 10, 1.0, "electrician", "ladder"),
    ("lines", "Washing lines replaced", 10, 1.0, "handyman", "ground"),
    ("gate_rod", "Gate closers and latches", 8, 0.25, "metal worker", "ground"),
    ("gate_glass", "Glass gate hinges and latch", 8, 0.35, "glazier", "ground"),
    ("storm_shutter", "Steel shutters: coating and runners, replaced", 25, 1.0, "joiner", "floor; ladder upstairs"),
    ("child_catch", "Child catches replaced", 10, 1.0, "handyman", "floor"),
    ("casing", "Joinery casings and fronts repaired", 25, 0.35, "joiner", "floor"),
    ("fascia", "Fascia boards replaced", 25, 1.0, "carpenter", "ladder or scaffold"),
    ("kerb", "Timber kerbs replaced", 20, 1.0, "carpenter", "ground"),
    ("umbrella", "Umbrella replaced", 8, 1.0, "supplier", "ground"),
    ("fire_safety", "Extinguishers and blankets renewed", 10, 1.0, "fire equipment service", "floor"),
    ("rail_timber", "Timber balustrades replaced", 20, 1.0, "carpenter", "floor"),
    ("screen_slat", "Slat screens replaced", 20, 1.0, "carpenter", "ground"),
    ("bridge", "Bridge rail replaced", 15, 1.0, "carpenter", "over the pond"),
    ("pool_tile", "Pool drained, mosaic regrouted and relaid in part", 15, 0.4, "pool tiler", "empty pool"),
    ("coping", "Coping rebedded", 20, 0.25, "stonemason", "ground"),
    ("pond_liner", "Pond liner replaced (planting and pebbles lifted)", 25, 2.5, "pond builder", "drained pond"),
    ("pond_plant", "Pumps, filters and lamp of the pond replaced", 8, 0.8, "pond service", "room of the pond, hatch"),
    ("pool_plant", "Pool pump, filter cartridge, chlorinator cell", 6, 0.7, "pool service", "box beside the pool"),
    ("planting", "Mulch and drip lines of the beds renewed", 10, 0.25, "gardener", "ground and banks"),
]
# small plants are replaced where they fail; those that grow higher than a person are meant to stay
TREES = {Q.plant_code(k) for k, v in planting.KINDS.items() if v[2] >= 1.8}
LIFE += [
    (Q.plant_code(k), f"{v[1]} replaced where it failed", 10, 0.25, "gardener", "ground and banks")
    for k, v in planting.KINDS.items()
    if Q.plant_code(k) not in TREES
]
# items that are meant to last the 50 years: structure, what is buried or cast in, stone
LASTING = {
    "excavation", "soil", "lawn", "pile_350", "pile_wall", "pier_stream", "conc_pile", "conc_beam", "conc_slab", "conc_wall", "conc_pool",
    "core_fill", "rebar", "rebar316", "formwork", "membrane", "block_wall", "block_garden", "stone_wall", "stud_wall", "lvl", "batten",
    "glulam", "steel", "stainless", "strap", "post_foot", "brace_panel", "granite_pier", "ceiling_flat", "insulation", "stone_counter",
    "shelves", "bench_builtin", "lining_timber", "ceiling_timber",  # the two linings are oiled with the other boards ("paint")
    "splash", "bedside", "mirror", "bath_fit", "gate_post", "glass_fence", "pool_rail", "pond_rock",
    "pebbles", "boulder", "fall_stone", "seat_stone", "granite_cap", "glass_channel", "wall_lining", "ladder", "pipe_waste", "pipe_storm", "pipe_pond", "sleeve", "manifold",
    "refrigerant", "condensate", "duct", "cable", "conduit", "data_run", "solar_cable",
} | TREES  # fmt: skip
# what recurs without being tied to one item: (what, times a year, AUD each time, who, how it is reached)
ROUTINE = [
    ("Wash salt off roof, gutters, steel, frames and rails with fresh water", 4, 450, "cleaner", "ladder; roof anchors for the roof"),
    ("Clear gutters, outlets, grates and pits before and in the wet season", 3, 350, "gardener or roofer", "ladder"),
    ("Inspect stainless, galvanised steel, straps and tie rods for rust", 1, 600, "builder", "ceiling voids and ladder"),
    ("Engineer's inspection of structure, after a cyclone and every 5 years", 0.2, 2500, "engineer", "all round"),
    ("Termite inspection", 1, 400, "pest inspector", "perimeter"),
    ("Pool: water, cell, cartridge", 26, 110, "pool service", "beside the pool"),
    ("Pond and stream: filters, plants, water tests, fish", 26, 130, "pond service", "banks and hatch"),
    ("Garden: pruning, mulching, weeding", 26, 220, "gardener", "ground"),
    ("Cooling units: filters and coils; outdoor coils rinsed", 2, 900, "refrigeration mechanic", "ladder"),
    ("Solar panels washed and checked; battery and inverter checked", 1, 500, "solar installer", "roof anchors"),
    ("Sewage and water pumps serviced; tank checked, desludged every 3 years", 1, 700, "plumber", "lids from above"),
    ("Gate motor, closers, pool gate latch checked (the law for pool barriers)", 2, 180, "handyman", "ground"),
    ("Sliding doors, shutters and locks: tracks cleared, oiled", 2, 300, "handyman", "floor and ladder"),
]
# ---------------------------------------------------------------- energy, water, carbon
CARS_KWH = 14.0  # a day: two cars, 40 km each (as climate.py assumes)
IMPORT_SHARE = 0.10  # share of the use still bought in months with a surplus: cloud, night peaks beyond the battery (assumed)
GRID_KG = 0.71  # kg CO2e a kWh of the Queensland grid (assumed, about the published factor of recent years)
WATER = {  # assumed
    "people": (8, "people at home"),
    "wc": (18.0, "L a person a day: 4 flushes of 4.5 L"),
    "washer": (15.0, "L a person a day"),
    "drip": (1.5, "L a day for a metre of drip line, May to November"),
    "runoff": (0.85, "share of the rain on the roof that reaches the tank (first flush, splash)"),
    "tank": (8.9, "m3 below the overflow (wet_checks.py)"),
}
RAIN = (388.7, 475.5, 367.4, 178.1, 81.0, 42.6, 35.5, 26.6, 28.4, 63.4, 85.1, 185.9)  # mm, Cairns 1991-2020, en.wikipedia.org/wiki/Cairns
CATCH = ("D01", "D02", "D03", "D04")  # the downpipes of the front collector that wet.py leads into the tank
CARBON = {  # kg CO2e a unit of the item, cradle to gate, fossil only (all assumed, from memory of the usual factor tables)
    "conc_pile": 380, "conc_beam": 380, "conc_slab": 380, "conc_wall": 380, "conc_pool": 400, "core_fill": 350, "rebar": 1400, "rebar316": 4500,
    "block_wall": 25, "block_garden": 20, "stone_wall": 150, "render": 6, "stud_wall": 18, "clad_wall": 35, "lining_timber": 5,
    "lvl": 220, "batten": 0.5, "glulam": 250, "steel": 2.8, "stainless": 5.0, "roof_sheet": 25, "roof_glass": 60, "gutter": 8, "downpipe": 6,
    "ceiling_timber": 6, "ceiling_flat": 4, "insulation": 4, "floor_tile": 30, "floor_timber": 12, "decking": 8, "paving": 30,
    "sliding_glass": 110, "window_glass": 100, "shutter": 25, "cabinet": 150, "cabinet_tall": 90, "appliances": 600, "toilet": 60,
    "pipe_waste": 4, "pipe_storm": 4, "pipe_water": 1, "pipe_pond": 3, "glass_fence": 45, "glass_channel": 30, "storm_shutter": 40, "wall_lining": 6, "pool_tile": 20, "coping": 15,
    "pond_liner": 10, "pv": 450, "battery": 1800, "inverter": 200, "ac_outdoor": 700, "ac_indoor": 150, "heatpump_hw": 600, "cable": 0.3, "light": 8,
}  # fmt: skip


def prices():
    d = json.loads((HERE / "prices.json").read_text())
    unsold = [c for c in Q.ITEMS if c.startswith("plant_") and c not in d["pots"]]
    if unsold:
        raise SystemExit(f"costs.py: no pot size for {unsold}. Add them under pots in prices.json.")
    missing = [c for c in Q.ITEMS if c not in d["items"] and c != "conc_pile"]
    if missing:
        raise SystemExit(f"costs.py: no price for {missing}. Add them to prices.json with their source.")
    bad = [c for c, v in d["items"].items() if v[4] not in d["sources"] or v[3] not in ("read", "derived", "assumed") or not v[1] <= 1 <= v[2]]
    if bad:
        raise SystemExit(f"costs.py: price without a source, a kind or a range around 1: {bad}")
    return d


def bill(t, d):
    """One line for each counted item: (group, code, what, unit, qty, rate, low, high, amount)"""
    loc = d["location"][0]
    out = []
    for code, (what, unit, group) in Q.ITEMS.items():
        qty = t.total.get(code, 0.0)
        if not qty or code == "conc_pile":
            continue
        rate, lo, hi = d["items"][code][:3]
        out.append((group, code, what, unit, qty, rate * loc, lo, hi, qty * rate * loc))
    order = {g: k for k, g in enumerate(FINISH)}
    return sorted(out, key=lambda r: (order[r[0]], r[1]))


FLOORS = ("floor_tile", "floor_timber")


def totals(lines, t, d):
    """[(label, central, low, high)] from the works to the total with GST. Low and high take every price at its end at once"""
    x = d["extras"]
    works = [sum(r[8] * f for r in lines) for f in (1,)][0], sum(r[8] * r[6] for r in lines), sum(r[8] * r[7] for r in lines)
    out = [("Building work, as counted", *works)]
    floor = sum(t.total.get(c, 0) for c in FLOORS)
    for key, qty in (("connections", 1), ("termite", floor)):
        label, rate, lo, hi = x[key][:4]
        out.append((label, rate * qty, rate * qty * lo, rate * qty * hi))
    sub = [sum(r[i] for r in out) for i in (1, 2, 3)]
    out.append(("Direct cost", *sub))
    for key in ("preliminaries", "margin", "contingency", "gst"):
        label, share, lo, hi = x[key][:4]
        add = (sub[0] * share, sub[1] * share * lo, sub[2] * share * hi)
        out.append((label, *add))
        sub = [a + b for a, b in zip(sub, add)]
    out.append(("Total to build, with GST", *sub))
    return out


def life(lines, t):
    """[(what, item, qty, unit, every, AUD each unit each time, times, AUD over the years, who, reach)]"""
    rate = {r[1]: r[5] for r in lines}
    out = []
    for code, what, every, share, who, reach in LIFE:
        if not t.total.get(code):
            continue
        times = (YEARS - 1) // every
        each = rate[code] * share
        out.append((what, code, t.total[code], Q.ITEMS[code][1], every, each, times, t.total[code] * each * times, who, reach))
    return out


def unplanned(t):
    """Counted items that are neither planned for replacement nor said to last: a gap in the plan of 50 years"""
    planned = {r[0] for r in LIFE}
    return sorted(c for c in t.total if c not in planned and c not in LASTING)


def heights(model):
    """How high above the land below them the things stand that somebody has to reach: {what: m}"""
    out = {}
    for what, pat in (("gutters", r"^Gutter \d"), ("roof", r"^(Roof|Porch roof)"), ("solar panels", r"^Solar panel"), ("roof cowls", r"cowl")):
        best = 0.0
        for p in model["parts"]:
            if re.search(pat, p["name"]):
                for q in p["outline"]:
                    best = max(best, max(q[2], q[2] + p["vec"][2]) - P.land(q[1]))
        out[what] = best
    return out


def fan_reach(model):
    """How the exhaust fans are reached, as the fans of the model say it themselves"""
    fans = [i["comp"] for i in model["instances"] if i["comp"].startswith("Exhaust fan")]
    if fans and all("come out downwards" in c for c in fans):
        return "Exhaust fans come out downwards through their grilles; the joints of their ducts in the ceiling voids still need a way to be seen."
    return "Each exhaust fan and duct joint in a ceiling void needs a hatch or a fitting that comes out from below."


def cooling(model):
    """Cooling load and the fixed uses of a day, taken from climate.py, so that the two say the same"""
    res = CL.climate(model)[1]
    text = CL.energy(model, res)
    block = text.split("The house takes, a day:")[1].split("\n\n")[0]
    rows = [(m.group(1).strip(), float(m.group(2))) for m in re.finditer(r"^  (.+?)\s+([\d.]+) kWh", block, re.M)]
    fixed = [(k, v) for k, v in rows if not k.startswith(("cooling", "two cars"))]
    cool = [v for k, v in rows if k.startswith("cooling")]
    if len(fixed) < 5 or len(cool) != 1:
        raise SystemExit("costs.py: climate.py's energy report changed its form; read the uses of a day anew in cooling()")
    return fixed, cool[0]


def energy(model, t):
    fixed, cool = cooling(model)
    kwp = t.total["pv"] * CL.G["panel"] / 1000
    day = kwp * CL.G["yield in a year"] / 365
    base = sum(v for _, v in fixed)
    months = []
    for m, days, sun, share in zip(CL.MONTHS, CL.DAYS, CL.SUN, CL.COOLING):
        s, house, cars = day * sun * days, (base + cool * share) * days, CARS_KWH * days
        use = house + cars
        bought = max(use - s, 0) + IMPORT_SHARE * min(use, s)
        sold = max(s - use, 0) + IMPORT_SHARE * min(use, s)
        months.append((m, days, sun, share, s, house, cars, bought, sold))
    return dict(kwp=kwp, day=day, fixed=fixed, cool=cool, months=months, sun=sum(m[4] for m in months),
                house=sum(m[5] for m in months), cars=sum(m[6] for m in months), bought=sum(m[7] for m in months), sold=sum(m[8] for m in months))  # fmt: skip


def catchment(model):
    """Roof in plan that drains into the tank: the porch, and of the front roof the share of its downpipes that lead there"""
    import wet

    area = lambda pat: sum(Q.newell([[q[0], q[1], 0] for q in p["outline"]]) for p in model["parts"] if p["tag"][:2] == "06" and re.match(pat, p["name"]))
    front = [d for d in wet.DOWNPIPES if d[1] == "front"]
    porch = area(r"Porch roof")
    share = sum(1 for d in front if d[0] in CATCH) / len(front)
    return porch, area(r"Roof front"), share


def water(model, share_of_front=None):
    """share_of_front: what part of the front roof is led to the tank; None: as wet.py draws it"""
    w = {k: v[0] for k, v in WATER.items()}
    porch, front, share = catchment(model)
    share = share if share_of_front is None else share_of_front
    roof = porch + front * share
    drip = sum(math.dist((0, 0, 0), p["vec"]) for p in model["parts"] if p["name"].startswith("RW drip"))
    people = w["people"] * (w["wc"] + w["washer"])
    level, months = w["tank"], []
    for year in range(2):  # the second year starts as the first one ends
        months = []
        for k, (m, days, rain) in enumerate(zip(CL.MONTHS, CL.DAYS, RAIN)):
            garden = drip * w["drip"] * (4 <= k <= 10)
            need = (people + garden) * days / 1000
            have = rain * roof * w["runoff"] / 1000
            used = min(need, level + have)
            level = min(w["tank"], level + have - used)
            months.append((m, days, rain, have, need, used, need - used, level))
    need, mains = sum(m[4] for m in months), sum(m[6] for m in months)
    return dict(roof=roof, porch=porch, front=front, share=share, drip=drip, months=months, need=need, mains=mains)


def carbon(t, lines, life_rows, en):
    items = [(code, t.total[code], f, t.total[code] * f) for code, f in CARBON.items() if t.total.get(code)]
    build = sum(r[3] for r in items)
    again = sum(
        t.total[code] * CARBON[code] * min(s, 1.0) * ((YEARS - 1) // every) for code, what, every, s, who, reach in LIFE if code in CARBON and t.total.get(code)
    )
    grid = en["bought"] * GRID_KG * YEARS
    return dict(items=items, build=build, again=again, grid=grid, total=build + again + grid)


def compute(model):
    t = Q.take(model)
    if t.unknown:
        raise SystemExit(f"costs.py: {len(t.unknown)} parts of the model are not answered for (first: {t.unknown[0]}). Add rules in quantities.py.")
    gap = unplanned(t)
    if gap:
        raise SystemExit(f"costs.py: no line in LIFE or LASTING for {gap}")
    d = prices()
    lines = bill(t, d)
    lf = life(lines, t)
    routine = [(what, per, each, per * each * YEARS, who, reach) for what, per, each, who, reach in ROUTINE]
    en = energy(model, t)
    wa = water(model)
    wa["mains_all"] = water(model, 1.0)["mains"]
    r = dict(
        take=t, prices=d, lines=lines, totals=totals(lines, t, d), life=lf, routine=routine, energy=en, water=wa, heights=heights(model), fans=fan_reach(model)
    )
    r["carbon"] = carbon(t, lines, lf, en)
    el, fi, wp = (d["running"][k][0] for k in ("electricity", "feed_in", "water"))
    r["running"] = dict(electricity=(en["bought"] * el - en["sold"] * fi) * YEARS, water=wa["mains"] * wp * YEARS)
    r["kept"] = sum(x[7] for x in lf) + sum(x[3] for x in routine) + sum(r["running"].values())
    return r


# ---------------------------------------------------------------- what if: for the three dearest groups, what each could be without
# group: [(what could be done, [(item, share of its quantity left out, item put in its place or None)], what the home loses by it)]
# Suggestions for the owner to weigh. None is taken, and none is in the figures.
WHATIF = {
    "Ground": [
        ("Piles a fifth shorter, if a soil test finds good ground", [("pile_350", 0.2, None)], "nothing; the same test may make them longer and dearer"),
    ],
    "Structure": [
        (
            "Stainless bar only where salt water reaches: half of it becomes ordinary bar",
            [("rebar316", 0.5, "rebar")],
            "nothing seen; less margin against rust, the engineer decides",
        ),
    ],
    "Walls": [
        (
            "A third less of garden boundary wall in block: planting on an open fence",
            [("block_garden", 1 / 3, None)],
            "privacy and quiet from the neighbours; the fence is not priced",
        ),
    ],
    "Roof": [
        ("A third less gutter, where rain may fall on planting", [("gutter", 1 / 3, None)], "splash and wet ground by the house; less rain to collect"),
    ],
    "Timber and steel": [],
    "Doors and windows": [
        (
            "A quarter of the sliding glass becomes framed wall",
            [("sliding_glass", 0.25, "stud_wall")],
            "rooms open less to the garden and sea; less breeze through",
        ),
        (
            "No steel storm shutters where the glass is cyclone rated",
            [("storm_shutter", 1.0, None)],
            "a second guard against flying debris and intruders when away",
        ),
    ],
    "Finishes": [
        (
            "Flat painted ceilings in place of the raked timber lining",
            [("ceiling_timber", 1.0, "ceiling_flat")],
            "the warm timber roof seen from the rooms: much of the low key character",
        ),
        ("Painted board in place of timber boards up to the roof", [("lining_timber", 1.0, "wall_lining")], "the timber on the high walls"),
    ],
    "Joinery": [("A third of the tall cupboards left for later", [("cabinet_tall", 1 / 3, None)], "storage, until it is made")],
    "Water and bathrooms": [
        ("One bathroom fewer", [("shower", "one", None), ("toilet", "one", None), ("vanity", "one", None)], "a bathroom of its own for one part of the family")
    ],
    "Cooling and air": [
        ("A quarter fewer cooling units: none where one sits only by day", [("ac_indoor", 0.25, None)], "cool rooms on the hottest, stillest days")
    ],
    "Power and data": [
        ("Two battery towers in place of three", [("battery", "one", None)], "hours of running through a long power cut"),
        ("One car charger in place of two", [("charger", "one", None)], "both cars charging at once"),
    ],
    "Fences and gates": [],
    "Pool and pond": [("Only the boulders that show", [("boulder", 0.3, None)], "some of the natural look of the banks, if the wrong ones are left out")],
    "Garden and outside": [],
}


def whatif(r):
    """[(group, its building work, [(what, AUD off the total to build, what is lost)])] for the three dearest groups"""
    rate = {x[1]: x[5] for x in r["lines"]}
    qty = {x[1]: x[4] for x in r["lines"]}
    up = 1.0
    for key in ("preliminaries", "margin", "contingency", "gst"):
        up *= 1 + r["prices"]["extras"][key][1]
    groups = sorted(((sum(x[8] for x in r["lines"] if x[0] == g), g) for g in FINISH), reverse=True)[:3]
    out = []
    for amount, g in groups:
        got = []
        for what, cuts, loses in WHATIF[g]:
            saved = 0.0
            for code, share, instead in cuts:
                if code not in qty:
                    continue
                n = min(1.0, qty[code]) if share == "one" else qty[code] * share
                if instead:
                    rate_in = rate.get(instead, r["prices"]["items"][instead][0] * r["prices"]["location"][0])
                else:
                    rate_in = 0.0
                saved += n * (rate[code] - rate_in)
            if saved > 0:
                got.append((what, saved * up, loses))
        out.append((g, amount, got))
    return out


# ---------------------------------------------------------------- reports
money = lambda v: f"{v:,.0f}"
NOT_IN = [
    "land, and anything on it that has to be taken away first",
    "architect, engineer, certifier, survey, soil test, hydraulic and energy reports, council fees",
    "piling longer or heavier than drawn, rock, acid sulfate soil, dewatering: after the soil test",
    "the family's furniture, rugs, pictures, linen, cars and boat",
    "trees and plants beyond those of the planting plan; fish and their first stocking",
    "rise of prices between now and building; no discounting of later years (all in today's money)",
]
WIDE = [  # where money buys nothing that one would notice; each names the items it is about
    (
        "sleeve",
        "Sleeves: {qty:.0f} holes are cast into beams and slabs, about AUD {cost} of work, much of it pipes that cross beam after beam. Pipes gathered into fewer crossings give the same house, a stronger one and a faster build (request to the water and structure trades).",
    ),
    (
        "battery",
        "Battery: {qty:.0f} towers carry the essential circuits through a day. A further tower would add cost and nothing noticeable while a generator inlet exists.",
    ),
    (
        "boulder",
        "Boulders: {qty:.0f} are counted, about AUD {cost}. Where one is hidden under planting or water it buys nothing; the ones that show are worth choosing one by one.",
    ),
    (
        "rebar316",
        "Stainless bar is worth its price only in what meets salt water and splash (it stays). In members that stay dry and well covered, ordinary bar with the same cover would do the same; the engineer decides.",
    ),
    (
        "sliding_glass",
        "Glass doors are the largest single joinery line, about AUD {cost}. Quality here is noticed every day; a brand's name on the frame is not.",
    ),
]


def report_cost(r):
    t, out = r["take"], ["THE STREAM HOUSE: WHAT IT COSTS TO BUILD", "A first estimate, not a quotation; not approved for building. AUD, today's money.", ""]
    out.append(f"{'':60}{'central':>14}{'low':>14}{'high':>14}")
    for label, c, lo, hi in r["totals"]:
        out.append(f"{label:60}{money(c):>14}{money(lo):>14}{money(hi):>14}")
    total = r["totals"][-1]
    floor = sum(t.total.get(c, 0) for c in FLOORS)
    out += [
        "",
        "Low and high take every price at its end at the same time: outer bounds, not a likely spread.",
        f"Over {floor:.0f} m2 of floor inside (tile and timber, counted) the central total is AUD {money(total[1] / floor)} a m2, garden, pool and pond included.",
        "",
        "BY GROUP (building work, before preliminaries and margin)",
    ]
    for g in FINISH:
        s = sum(x[8] for x in r["lines"] if x[0] == g)
        out.append(f"  {g:40}{money(s):>14}{s / r['totals'][0][1]:8.0%}")
    out += ["", "WHAT DRIVES IT: the fifteen largest lines", f"  {'item':70}{'qty':>10} {'unit':5}{'AUD':>12}  price"]
    for x in sorted(r["lines"], key=lambda x: -x[8])[:15]:
        out.append(f"  {x[2]:70}{x[4]:10.1f} {x[3]:5}{money(x[8]):>12}  {r['prices']['items'][x[1]][3]}")
    n = [r["prices"]["items"][x[1]][3] for x in r["lines"]]
    read = sum(x[8] for x in r["lines"] if r["prices"]["items"][x[1]][3] != "assumed")
    out += [
        "",
        f"WHAT IT RESTS ON: {n.count('read')} prices read on a page, {n.count('derived')} worked from a read price, {n.count('assumed')} assumed.",
        f"Lines with a read or derived price carry {read / r['totals'][0][1]:.0%} of the building work. Shop prices are not builder's prices. Location factor {r['prices']['location'][0]}.",
        "Quantities: counted on the model (quantities.txt), bars from the bar list; allowances are stated factors on counted items.",
        "",
        "NOT IN IT",
    ] + [f"  {x}" for x in NOT_IN]
    out += ["", "WHAT IF: the three dearest groups, and what each could be without (suggestions, not decisions; off the total with GST)"]
    for g, amount, got in whatif(r):
        out.append(f"  {g}, AUD {money(amount)} of building work")
        out += [f"    {what}: about AUD {money(saved)} less. Lost: {loses}." for what, saved, loses in got] or [
            "    Nothing is offered: it holds the house up or keeps the weather out."
        ]
    out += ["", "PLANTS FOR THE NURSERY"]
    out += [f"  {x[4]:6.0f}  {x[2]:60}{r['prices']['pots'][x[1]]}" for x in r["lines"] if x[1].startswith("plant_")]
    out += ["", "WHERE MONEY BUYS NOTHING ONE WOULD NOTICE (quality stays; these are not cheaper choices)"]
    by = {x[1]: x for x in r["lines"]}
    out += [f"  {text.format(qty=by[c][4], cost=money(by[c][8]))}" for c, text in WIDE if c in by]
    return "\n".join(out) + "\n"


def report_life(r):
    out = [
        "THE STREAM HOUSE: FIFTY YEARS OF KEEPING IT",
        "A first plan, not approved. AUD in today's money, no discounting, no rise of prices.",
        "100 m from the sea: intervals are short where salt reaches (assumed from common practice; makers' warranties decide).",
        "",
        "Height above the land below: " + ", ".join(f"{k} up to {v:.1f} m" for k, v in r["heights"].items()) + ".",
        "Above about 3 m a ladder is not enough for long work: roof anchor points and a hard standing for a mobile scaffold are needed.",
        "",
        "REPLACED OR RENEWED",
        f"  {'what':66}{'every':>6}{'times':>6}{'AUD 50 y':>12}  who; how it is reached",
    ]
    for what, code, qty, unit, every, each, times, cost, who, reach in sorted(r["life"], key=lambda x: x[4]):
        out.append(f"  {what[:65]:66}{every:5.0f}y{times:6.0f}{money(cost):>12}  {who}; {reach}")
    out += ["", "EVERY YEAR", f"  {'what':74}{'a year':>7}{'AUD 50 y':>12}  who; how it is reached"]
    for what, per, each, cost, who, reach in r["routine"]:
        out.append(f"  {what[:73]:74}{per:7.1f}{money(cost):>12}  {who}; {reach}")
    a, b = sum(x[7] for x in r["life"]), sum(x[3] for x in r["routine"])
    out += [
        "",
        f"Replaced and renewed {money(a)}; routine {money(b)}; electricity bought less sold {money(r['running']['electricity'])}; mains water {money(r['running']['water'])}.",
        f"Keeping it for {YEARS} years: AUD {money(r['kept'])}, about {money(r['kept'] / YEARS)} a year, beside AUD {money(r['totals'][-1][1])} to build.",
        "Not in it: rates, insurance (large and uncertain for this coast), cyclone damage, changes the family asks for.",
        "",
        "CAN IT BE REACHED: what has to stand",
        "  " + r["fans"],
        "  The roof, its cowls and panels need anchor points fixed to the framing.",
        "  Water pipes cast through sleeves under slabs cannot all be drawn out: joints stay in the manifold cabinets, and a leak has to be findable.",
    ]
    return "\n".join(out) + "\n"


def report_energy_water(r):
    e, w = r["energy"], r["water"]
    out = [
        "THE STREAM HOUSE: ENERGY AND WATER OF A YEAR",
        "A first calculation, not approved for building.",
        "",
        f"{r['take'].total['pv']:.0f} panels of {CL.G['panel']:.0f} W = {e['kwp']:.1f} kWp, {CL.G['yield in a year']:.0f} kWh a kWp a year (assumed).",
        "Uses of a day (climate.py): " + "; ".join(f"{k} {v}" for k, v in e["fixed"]) + f"; cooling on a summer day {e['cool']}; cars {CARS_KWH}.",
        "",
        f"{'month':6}{'sun':>8}{'house':>8}{'cars':>7}{'bought':>8}{'sold':>8}  kWh",
    ]
    out += [f"{m[0]:6}{m[4]:8.0f}{m[5]:8.0f}{m[6]:7.0f}{m[7]:8.0f}{m[8]:8.0f}" for m in e["months"]]
    out += [
        f"{'year':6}{e['sun']:8.0f}{e['house']:8.0f}{e['cars']:7.0f}{e['bought']:8.0f}{e['sold']:8.0f}",
        "",
        f"With the cars the house takes {e['house'] + e['cars']:.0f} kWh a year against {e['sun']:.0f} from the roof: "
        + ("a surplus" if e["sun"] > e["house"] + e["cars"] else "a shortfall")
        + f" of {abs(e['sun'] - e['house'] - e['cars']):.0f} kWh.",
        f"Bought and sold are monthly balances with {IMPORT_SHARE:.0%} of the use passing through the grid anyway (assumed); an hour by hour model is not made.",
        f"Battery: {r['take'].total['battery']:.0f} towers, {CL.G['battery, usable']:.0f} kWh usable; what it carries without the grid is in energy.txt of the dry trade.",
        "",
        "WATER FROM THE ROOF",
        f"Into the tank: the porch roof {w['porch']:.0f} m2 and {w['share']:.0%} of the front roof {w['front']:.0f} m2 = {w['roof']:.0f} m2 in plan. Tank {WATER['tank'][0]} m3.",
        f"Demand: toilets and washing for {WATER['people'][0]} people, {w['drip']:.0f} m of drip line May to November. Pool and pond are filled from the mains.",
        f"{'month':6}{'rain mm':>8}{'in m3':>8}{'need m3':>9}{'from tank':>10}{'from mains':>11}{'left':>6}",
    ]
    out += [f"{m[0]:6}{m[2]:8.1f}{m[3]:8.1f}{m[4]:9.1f}{m[5]:10.1f}{m[6]:11.1f}{m[7]:6.1f}" for m in w["months"]]
    out += [
        "",
        f"A year: need {w['need']:.0f} m3, from the mains {w['mains']:.0f} m3 ({w['mains'] / w['need']:.0%}).",
        "Monthly balance with mean rain (en.wikipedia.org/wiki/Cairns, 1991-2020): a dry year is drier, and within a month the tank runs out sooner.",
        f"With every downpipe of the front roof led to the tank the mains would give {w['mains_all']:.0f} m3 a year instead (request to the water trade).",
    ]
    return "\n".join(out) + "\n"


def report_carbon(r):
    c = r["carbon"]
    out = [
        "THE STREAM HOUSE: CARBON",
        "A first calculation, not approved. kg CO2e, fossil, cradle to gate; factors assumed from memory, to be",
        "replaced by maker's declarations. Timber's stored carbon is not credited.",
        "",
    ]
    out += [
        f"  {Q.ITEMS[code][0][:64]:66}{qty:10.1f} {Q.ITEMS[code][1]:4} x {f:7.1f} = {kg / 1000:8.1f} t"
        for code, qty, f, kg in sorted(c["items"], key=lambda x: -x[3])
    ]
    out += [
        "",
        f"Building: {c['build'] / 1000:.0f} t. Replacements over {YEARS} years: {c['again'] / 1000:.0f} t. Electricity bought, at {GRID_KG} kg a kWh held "
        f"for {YEARS} years (the grid will be cleaner: an upper figure): {c['grid'] / 1000:.0f} t.",
        f"Together about {c['total'] / 1000:.0f} t.",
        "Sold solar is not subtracted. Where it can be lowered without anybody noticing: cement replacement in the concrete (fly ash, slag),",
        "which also serves durability by the sea; recycled steel bar.",
    ]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- the workbook
def workbook(r, path):
    """Inputs (blue) are quantities with their parts, prices with sources, and factors. Everything else is a formula"""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    BLUE, BOLD, HEAD = Font(color="1F4E9A"), Font(bold=True), Font(bold=True, color="FFFFFF")
    FILL = PatternFill("solid", fgColor="1F3A4D")

    def sheet(title, widths, head=None, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        for k, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(k)].width = w
        if head:
            ws.append(head)
            for c in ws[ws.max_row]:
                c.font, c.fill = HEAD, FILL
            ws.freeze_panes = "A2"
        return ws

    def add(ws, row, blue=(), bold=False, fmt=None):
        ws.append(row)
        n = ws.max_row
        for c in ws[n]:
            if c.column in blue:
                c.font = BLUE
            if bold:
                c.font = BOLD
            if fmt and c.column in fmt:
                c.number_format = fmt[c.column]
        return n

    M, N1 = "#,##0", "#,##0.0"
    d, t = r["prices"], r["take"]
    about = sheet("About", [120], first=True)
    for text in (
        "The stream house: quantities, cost, 50 years, energy, water and carbon",
        "A FIRST ESTIMATE, NOT A QUOTATION. Not approved for building or ordering.",
        d["about"],
        f"Prices dated {d['date']}. Blue cells are inputs: change them and every total follows.",
        "Sheets: Takeoff (every quantity with the part of the model it was counted from) > BoQ > Total; Second count; Life 50; Energy; Water; Carbon.",
        "Not in it: " + "; ".join(NOT_IN) + ".",
    ):
        about.append([text])
        about.cell(about.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")
    about["A1"].font = Font(bold=True, size=14)

    pr = sheet("Prices", [14, 70, 6, 10, 7, 7, 9, 90, 12, 70], ["code", "item", "unit", "rate AUD", "low x", "high x", "how", "source", "date", "note"])
    price_row = {}
    for x in r["lines"]:
        rate, lo, hi, how, src, note = d["items"][x[1]]
        price_row[x[1]] = add(pr, [x[1], x[2], x[3], rate, lo, hi, how, d["sources"][src][0], d["sources"][src][1], note], blue=(4, 5, 6))
    add(pr, ["", "Location factor", "x", d["location"][0], None, None, "assumed", d["location"][1]], blue=(4,))
    loc = f"Prices!$D${pr.max_row}"
    extra_row = {}
    for key, (label, rate, lo, hi, *note) in d["extras"].items():
        extra_row[key] = add(pr, [key, label, "", rate, lo, hi, "assumed", note[0] if note else ""], blue=(4, 5, 6))
    for key, (rate, note) in d["running"].items():
        extra_row[key] = add(pr, [key, key.replace("_", " "), "AUD", rate, None, None, "assumed", note], blue=(4,))

    tk = sheet("Takeoff", [14, 20, 100, 12], ["item", "layer", "counted from (part of the model, or allowance)", "quantity"])
    for item, layer, name, q in t.rows:
        add(tk, [item, layer, name, round(q, 6)], blue=(4,))
    last = tk.max_row
    qty = lambda code: f'SUMIF(Takeoff!$A$2:$A${last},"{code}",Takeoff!$D$2:$D${last})'

    bq = sheet("BoQ", [20, 14, 70, 6, 11, 11, 14, 14, 14], ["group", "code", "item", "unit", "quantity", "rate used", "amount", "low", "high"])
    bq_row = {}
    for x in r["lines"]:
        n, p = bq.max_row + 1, price_row[x[1]]
        bq_row[x[1]] = add(bq, [x[0], x[1], x[2], x[3], f"={qty(x[1])}", f"=Prices!D{p}*{loc}", f"=E{n}*F{n}", f"=G{n}*Prices!E{p}", f"=G{n}*Prices!F{p}"],
                           fmt={5: N1, 6: M, 7: M, 8: M, 9: M})  # fmt: skip
    end = bq.max_row

    to = sheet("Total", [58, 16, 16, 16], ["", "central", "low", "high"])
    f3 = {2: M, 3: M, 4: M}
    groups = [add(to, [g, *(f'=SUMIF(BoQ!$A$2:$A${end},"{g}",BoQ!{c}$2:{c}${end})' for c in "GHI")], fmt=f3) for g in FINISH]
    works = add(to, [r["totals"][0][0], *(f"=SUM({c}{groups[0]}:{c}{groups[-1]})" for c in "BCD")], bold=True, fmt=f3)
    floor = "+".join(f"BoQ!E{bq_row[c]}" for c in FLOORS if c in bq_row)
    rows = [works]
    for key, q in (("connections", "1"), ("termite", f"({floor})")):
        p = extra_row[key]
        rows.append(add(to, [d["extras"][key][0], f"=Prices!D{p}*{q}", f"=Prices!D{p}*{q}*Prices!E{p}", f"=Prices!D{p}*{q}*Prices!F{p}"], fmt=f3))
    sub = add(to, ["Direct cost", *("=" + "+".join(f"{c}{n}" for n in rows) for c in "BCD")], bold=True, fmt=f3)
    for key in ("preliminaries", "margin", "contingency", "gst"):
        p = extra_row[key]
        n = add(to, [d["extras"][key][0], f"=B{sub}*Prices!D{p}", f"=C{sub}*Prices!D{p}*Prices!E{p}", f"=D{sub}*Prices!D{p}*Prices!F{p}"], fmt=f3)
        sub = add(to, [f"with {key}", *(f"={c}{sub}+{c}{n}" for c in "BCD")], fmt=f3)
    to.cell(sub, 1).value = r["totals"][-1][0]
    for c in to[sub]:
        c.font = BOLD
    total_row = sub
    add(to, ["Low and high take every price at its end at once: outer bounds."])

    sc = sheet("Second count", [16, 14, 14, 10, 10, 110], ["item", "from Takeoff", "other way", "apart", "allowed", "how the other way counts"])
    for item, mine, other, how, tol in r["second"]:
        n = sc.max_row + 1
        # a part of an item (only some members) is given as the share of the whole, so that it still moves with the takeoff
        whole = t.total[item]
        f = f"={qty(item)}" if abs(mine - whole) < 1e-6 else f"={qty(item)}*{mine / whole:.6f}"
        add(sc, [item, f, round(other, 3), f"=IF(C{n}=0,0,(B{n}-C{n})/C{n})", tol, how], blue=(3, 5), fmt={2: N1, 3: N1, 4: "0.0%", 5: "0%"})

    lf = sheet(
        "Life 50",
        [70, 14, 11, 6, 8, 14, 7, 14, 24, 40],
        ["what", "item", "quantity", "unit", "every (years)", "AUD a unit each time", "times", f"AUD in {YEARS} years", "who", "how it is reached"],
    )
    share = {(x[0], x[1]): x[3] for x in LIFE}
    for what, code, q, unit, every, each, times, cost, who, reach in r["life"]:
        n = lf.max_row + 1
        add(lf, [what, code, f"=BoQ!E{bq_row[code]}", unit, every, f"=BoQ!F{bq_row[code]}*{share[(code, what)]}", f"=INT({YEARS - 1}/E{n})", f"=C{n}*F{n}*G{n}", who, reach],
            blue=(5,), fmt={3: N1, 6: M, 8: M})  # fmt: skip
    a_end = lf.max_row
    a = add(lf, ["Replaced and renewed", None, None, None, None, None, None, f"=SUM(H2:H{a_end})"], bold=True, fmt={8: M})
    add(lf, ["ROUTINE", None, "times a year", None, None, "AUD each time"], bold=True)
    first = lf.max_row + 1
    for what, per, each, cost, who, reach in r["routine"]:
        n = lf.max_row + 1
        add(lf, [what, None, per, None, None, each, None, f"=C{n}*F{n}*{YEARS}", who, reach], blue=(3, 6), fmt={6: M, 8: M})
    b = add(lf, ["Routine", None, None, None, None, None, None, f"=SUM(H{first}:H{lf.max_row})"], bold=True, fmt={8: M})

    e = r["energy"]
    en = sheet("Energy", [56, 12, 12, 12, 12, 12, 12, 12, 12])
    k = {}
    for key, label, value in (("panels", "Solar panels", f"=BoQ!E{bq_row['pv']}"), ("wp", "W a panel", CL.G["panel"]), ("yield", "kWh a kWp a year", CL.G["yield in a year"]),
                              ("cool", "Cooling, kWh on a summer day", e["cool"]), ("cars", "Cars, kWh a day", CARS_KWH), ("import", "Share of use passing the grid anyway", IMPORT_SHARE)):  # fmt: skip
        k[key] = add(en, [label, value], blue=() if key == "panels" else (2,))
    first = en.max_row + 1
    for label, v in e["fixed"]:
        add(en, [label, v], blue=(2,))
    base = add(en, ["Uses of a day without cooling and cars, kWh", f"=SUM(B{first}:B{en.max_row})"], bold=True)
    day = add(en, ["Sun on an average day, kWh", f"=B{k['panels']}*B{k['wp']}/1000*B{k['yield']}/365"], fmt={2: N1})
    add(en, ["month", "days", "sun share", "cooling share", "sun kWh", "house kWh", "cars kWh", "bought kWh", "sold kWh"], bold=True)
    first = en.max_row + 1
    for m, days, sun, cs, *_ in e["months"]:
        n = en.max_row + 1
        thru = f"$B${k['import']}*MIN(F{n}+G{n},E{n})"
        add(en, [m, days, sun, cs, f"=$B${day}*C{n}*B{n}", f"=($B${base}+$B${k['cool']}*D{n})*B{n}", f"=$B${k['cars']}*B{n}",
                 f"=MAX(F{n}+G{n}-E{n},0)+{thru}", f"=MAX(E{n}-F{n}-G{n},0)+{thru}"], blue=(3, 4), fmt={5: M, 6: M, 7: M, 8: M, 9: M})  # fmt: skip
    ey = add(en, ["year", None, None, None, *(f"=SUM({c}{first}:{c}{en.max_row})" for c in "EFGHI")], bold=True, fmt={5: M, 6: M, 7: M, 8: M, 9: M})

    w = r["water"]
    ws = sheet("Water", [44, 12, 12, 12, 12, 12, 12, 12])
    k = {}
    for key, label, value in (("porch", "Porch roof in plan, m2", round(w["porch"], 3)), ("front", "Front roof in plan, m2", round(w["front"], 3)),
                              ("share", "Share of the front roof led to the tank", w["share"]), ("drip", "Drip line, m", round(w["drip"], 3)),
                              ("people", "People", WATER["people"][0]), ("wc", "Toilets, L a person a day", WATER["wc"][0]), ("washer", "Washing, L a person a day", WATER["washer"][0]),
                              ("dripl", "Drip, L a metre a day", WATER["drip"][0]), ("runoff", "Share of rain that reaches the tank", WATER["runoff"][0]), ("tank", "Tank, m3", WATER["tank"][0])):  # fmt: skip
        k[key] = add(ws, [label, value], blue=(2,))
    roof = add(ws, ["Catchment, m2", f"=B{k['porch']}+B{k['front']}*B{k['share']}"], fmt={2: N1})
    add(ws, ["month (the tank starts as a year of the same ends)", "days", "rain mm", "in m3", "need m3", "from tank", "from mains", "left m3"], bold=True)
    first = ws.max_row + 1
    for i, (m, days, rain, *_) in enumerate(w["months"]):
        n = ws.max_row + 1
        before = f"H{n - 1}" if i else f"{round(w['months'][-1][7], 6)}"
        add(ws, [m, days, rain, f"=C{n}*$B${roof}*$B${k['runoff']}/1000",
                 f"=($B${k['people']}*($B${k['wc']}+$B${k['washer']})+{'$B$' + str(k['drip']) + '*$B$' + str(k['dripl']) if 4 <= i <= 10 else '0'})*B{n}/1000",
                 f"=MIN(E{n},{before}+D{n})", f"=E{n}-F{n}", f"=MIN($B${k['tank']},{before}+D{n}-F{n})"], blue=(3,), fmt={4: N1, 5: N1, 6: N1, 7: N1, 8: N1})  # fmt: skip
    wy = add(ws, ["year", None, None, *(f"=SUM({c}{first}:{c}{ws.max_row})" for c in "DEFG")], bold=True, fmt={4: N1, 5: N1, 6: N1, 7: N1})

    c = r["carbon"]
    cb = sheet("Carbon", [70, 14, 11, 14, 14], ["item", "quantity", "kg CO2e a unit", "kg CO2e", "replaced, kg"])
    for code, q, f, kg in c["items"]:
        n = cb.max_row + 1
        again = sum(min(s, 1.0) * ((YEARS - 1) // ev) for c_, _, ev, s, _, _ in LIFE if c_ == code)
        add(
            cb,
            [Q.ITEMS[code][0], f"=BoQ!E{bq_row[code]}" if code in bq_row else f"={qty(code)}", f, f"=B{n}*C{n}", f"=D{n}*{again}"],
            blue=(3,),
            fmt={2: N1, 4: M, 5: M},
        )
    end_c = cb.max_row
    bsum = add(cb, ["Building and replacing", None, None, f"=SUM(D2:D{end_c})", f"=SUM(E2:E{end_c})"], bold=True, fmt={4: M, 5: M})
    gf = add(cb, ["Grid, kg a kWh (assumed)", GRID_KG], blue=(2,))
    grid = add(cb, [f"Electricity bought in {YEARS} years, kg", f"=Energy!H{ey}*B{gf}*{YEARS}"], fmt={2: M})
    add(cb, ["Together, t CO2e", f"=(D{bsum}+E{bsum}+B{grid})/1000"], bold=True, fmt={2: M})

    run = lf.max_row + 2
    lf.cell(run, 1, "Electricity bought less sold")
    lf.cell(run, 8, f"=(Energy!H{ey}*Prices!D{extra_row['electricity']}-Energy!I{ey}*Prices!D{extra_row['feed_in']})*{YEARS}").number_format = M
    lf.cell(run + 1, 1, "Mains water")
    lf.cell(run + 1, 8, f"=Water!G{wy}*Prices!D{extra_row['water']}*{YEARS}").number_format = M
    lf.cell(run + 2, 1, f"Keeping the house for {YEARS} years, AUD").font = BOLD
    lf.cell(run + 2, 8, f"=H{a}+H{b}+H{run}+H{run + 1}").number_format = M
    lf.cell(run + 2, 8).font = BOLD

    for ws_ in wb.worksheets:
        ws_.sheet_properties.pageSetUpPr.fitToPage = True
        ws_.page_setup.orientation, ws_.page_setup.paperSize, ws_.page_setup.fitToHeight = "landscape", 8, 0
    stamp = datetime.datetime(2026, 12, 30)  # the same data gives the same file
    wb.properties.created = wb.properties.modified = stamp
    wb.properties.creator = "costs.py"
    wb.save(path)
    return {"total": ("Total", f"B{total_row}"), "low": ("Total", f"C{total_row}"), "high": ("Total", f"D{total_row}"), "kept": ("Life 50", f"H{run + 2}"),
            "sun": ("Energy", f"E{ey}"), "bought": ("Energy", f"H{ey}"), "mains": ("Water", f"G{wy}")}  # fmt: skip


def expected(r):
    """The figures that the recalculated workbook has to give"""
    return dict(
        total=r["totals"][-1][1],
        low=r["totals"][-1][2],
        high=r["totals"][-1][3],
        kept=r["kept"],
        sun=r["energy"]["sun"],
        bought=r["energy"]["bought"],
        mains=r["water"]["mains"],
    )


def build(model, folder, polylines=None):
    folder = pathlib.Path(folder)
    r = compute(model)
    r["second"] = Q.second_counts(r["take"], model, polylines)
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    for name, fn in (("cost", report_cost), ("life", report_life), ("energy-water", report_energy_water), ("carbon", report_carbon)):
        (reports / f"{name}.txt").write_text(fn(r))
    (reports / "quantities.txt").write_text(Q.text(r["take"], r["second"], model))
    r["cells"] = workbook(r, folder / "stream-house-costs.xlsx")
    (folder / "costs-expected.json").write_text(json.dumps(dict(cells=r["cells"], values=expected(r)), indent=1))
    return r


if __name__ == "__main__":
    model = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    r = build(model, sys.argv[2])
    print(report_cost(r))
    print(report_life(r))
    print(report_energy_water(r))
    print(report_carbon(r))
