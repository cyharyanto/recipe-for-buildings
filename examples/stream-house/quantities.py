#!/usr/bin/env python3
"""Quantities of the stream house, counted on the finished model (house.py writes it, every trade adds its parts).

  python3 quantities.py MODEL.json [FOLDER]     prints them; writes FOLDER/reports/quantities.txt with the second counts

No quantity is typed. Each solid of the model, and each placed component, is answered for by exactly one rule: it is counted into one
or more items, or it is named as lying inside the price of another item, or as something that a builder does not price (the family's
furniture, water). A part that no rule knows is listed, and costs.py stops until a rule answers for it. take() keeps for every item the
parts it was counted from.

Allowances are quantities that the model does not hold as solids (core fill, paint, formwork, membranes, excavation). Each is a stated
factor on counted items, so that it moves with the model. Reinforcement is taken from the bar list of the structure.

second_counts() counts the large quantities again in another way (from the lines of the design, from the polylines that the trades
hand to their pipe drawers, from footprints), and says how far the two are apart. Nothing here is approved for building or ordering.
"""

import collections
import functools
import json
import math
import pathlib
import re
import sys

import numpy as np
import plan as P
import planting
import read_model

OCTAGON = math.pi / (2 * math.sqrt(2))  # filled area of the drawn eight sided pile over the circle that is drilled (2.828 r2 / pi r2)
CORE = 0.12  # m3 of grout in a m2 of 190 block with every core filled (assumed, as block makers give it: 0.11 to 0.13)
SLOPE_F = math.hypot(1, P.SLOPE)

# code: (what, unit, group)
ITEMS = {
    "excavation": ("Excavation and spoil taken away", "m3", "Ground"),
    "soil": ("Ground shaped, topsoil 150 mm", "m2", "Garden and outside"),
    "planting": ("Beds and banks: soil mix, mulch, drip line and care (plants apart)", "m2", "Garden and outside"),
    "lawn": ("Lawn", "m2", "Garden and outside"),
    "pile_350": ("Concrete piles 350, drilled and poured, without bars", "m", "Ground"),
    "pile_wall": ("Bored piers of boundary walls, without bars", "m", "Ground"),
    "pier_stream": ("Piers 300 under the stream, without bars", "m", "Ground"),
    "conc_pile": ("Concrete in piles and piers (in the pile rate)", "m3", "Ground"),
    "conc_beam": ("Concrete 40 MPa in ground beams and footing beams", "m3", "Structure"),
    "conc_slab": ("Concrete 40 MPa in suspended slabs", "m3", "Structure"),
    "conc_wall": ("Concrete in retaining walls, bond beams and block lintels", "m3", "Structure"),
    "conc_pool": ("Concrete 40 MPa: pool, pond shell, tank, pits, pads", "m3", "Structure"),
    "core_fill": ("Grout in the cores of the block walls", "m3", "Structure"),
    "rebar": ("Reinforcing bar D500N, cut, bent and fixed", "t", "Structure"),
    "rebar316": ("Reinforcing bar stainless 316, cut, bent and fixed", "t", "Structure"),
    "formwork": ("Formwork to beams and slabs", "m2", "Structure"),
    "membrane": ("Vapour and salt barrier under slabs and beams, void former", "m2", "Structure"),
    "block_wall": ("Core filled block 190, laid", "m2", "Walls"),
    "block_garden": ("Core filled block 140, garden boundary walls", "m2", "Walls"),
    "stone_wall": ("Masonry of low walls, piers and kerbs", "m3", "Walls"),
    "render": ("Bag rendered block faces", "m2", "Finishes"),
    "limewash": ("Limewash on render, two coats", "m2", "Finishes"),
    "stud_wall": ("Stud walls, lined both sides", "m2", "Walls"),
    "clad_wall": ("Light upper walls: framed, plywood braced, timber clad, lined", "m2", "Walls"),
    "lining_timber": ("Timber lining boards up to the roof", "m2", "Finishes"),
    "lvl": ("Engineered timber framing (LVL), fixed", "m3", "Timber and steel"),
    "batten": ("Roof battens 70 x 35, fixed", "m", "Timber and steel"),
    "glulam": ("Glue laminated posts and beams, oiled", "m3", "Timber and steel"),
    "steel": ("Structural steel, galvanised and painted", "kg", "Timber and steel"),
    "stainless": ("Stainless 316: tie rods, guide posts", "kg", "Timber and steel"),
    "strap": ("Stainless straps and hangers, with screws", "pcs", "Timber and steel"),
    "post_foot": ("Stainless post feet", "pcs", "Timber and steel"),
    "brace_panel": ("Steel bracing panels in stud walls", "pcs", "Timber and steel"),
    "granite_pier": ("Granite piers of the bridge", "pcs", "Timber and steel"),
    "roof_sheet": ("Standing seam roof, marine grade, with foil and blanket", "m2", "Roof"),
    "roof_glass": ("Laminated glass roof over the way", "m2", "Roof"),
    "ridge": ("Ridge, hip and flashings", "m", "Roof"),
    "gutter": ("Gutters, marine grade, with guard", "m", "Roof"),
    "gutter_outlet": ("Gutter outlets with leaf guard", "pcs", "Roof"),
    "downpipe": ("Downpipes, marine grade, with clips", "m", "Roof"),
    "ceiling_timber": ("Raked timber ceiling lining, hoop pine ply", "m2", "Finishes"),
    "ceiling_flat": ("Flat ceilings, moisture resisting board", "m2", "Finishes"),
    "insulation": ("Ceiling and wall insulation", "m2", "Finishes"),
    "pipe_box": ("Timber boxing around downpipes", "m", "Finishes"),
    "floor_tile": ("Floor tiles or stone on a screed bed", "m2", "Finishes"),
    "waterproof": ("Waterproofing under tiles of wet rooms", "m2", "Finishes"),
    "floor_timber": ("Upper floor: structural ply and spotted gum boards", "m2", "Finishes"),
    "decking": ("Spotted gum decking, landings and stair treads", "m2", "Finishes"),
    "step_timber": ("Timber steps inside", "pcs", "Finishes"),
    "wall_lining": ("Board lining on one face of a wall, on battens", "m2", "Finishes"),
    "fascia": ("Fascia boards, hardwood, oiled", "m", "Timber and steel"),
    "ladder": ("Fixed steel ladder, galvanised and painted", "m", "Timber and steel"),
    "paint": ("Paint and oil on boards", "m2", "Finishes"),
    "paving": ("Paving on a bed, steps and ways", "m2", "Garden and outside"),
    "door_int": ("Internal and side doors, hinged or sliding, hung, with lever set", "pcs", "Doors and windows"),
    "door_front": ("Front door 1200 wide, solid timber, with hardware", "pcs", "Doors and windows"),
    "sliding_glass": ("Sliding and stacking glass doors, laminated low-e, cyclone rated", "m2", "Doors and windows"),
    "shutter": ("Timber louvre shutters and screens", "m2", "Doors and windows"),
    "gate_leaf": ("Timber leaves of the entrance gate", "m2", "Doors and windows"),
    "window_glass": ("Window sashes, glazed, with frames, cyclone rated", "m2", "Doors and windows"),
    "storm_shutter": ("Steel shutters with their tracks", "m2", "Doors and windows"),
    "child_catch": ("Catches and locks that a child cannot open", "pcs", "Doors and windows"),
    "blind": ("Linen drop blinds of the dining place", "m", "Doors and windows"),
    "screen_track": ("Track of the sliding screens", "m", "Doors and windows"),
    "car_gate": ("Timber sliding car gate, slats and rails", "m2", "Doors and windows"),
    "stone_counter": ("Stone counter of the servery", "m2", "Joinery"),
    "casing": ("Joinery casings, access doors and small cupboard fronts", "m2", "Joinery"),
    "umbrella": ("Large umbrella with its sleeve cast in the ground", "pcs", "Garden and outside"),
    "fire_safety": ("Extinguishers, fire blankets and safety signs", "pcs", "Joinery"),
    "cabinet": ("Kitchen and laundry cabinets with benchtops", "m", "Joinery"),
    "cabinet_tall": ("Wardrobes, pantry and linen cupboards", "m", "Joinery"),
    "shelves": ("Open shelves", "m", "Joinery"),
    "bench_builtin": ("Timber benches made to measure", "pcs", "Joinery"),
    "appliances": ("Appliances, allowance for each cabinet row (cooking, washing, cold)", "pcs", "Joinery"),
    "lines": ("Washing lines", "pcs", "Joinery"),
    "splash": ("Glazed hand made tiles behind hobs and sinks", "m2", "Joinery"),
    "sink_tap": ("Kitchen and laundry mixer taps", "pcs", "Joinery"),
    "bedside": ("Bedside tables made to measure", "pcs", "Joinery"),
    "mirror": ("Mirrors in timber backs", "pcs", "Water and bathrooms"),
    "bath_fit": ("Hooks, towel and grab rails, shower seat", "pcs", "Water and bathrooms"),
    "curtain": ("Linen curtains, area of the cloth as it hangs", "m2", "Doors and windows"),
    "flyscreen": ("Insect screens in bronze coloured frames", "m2", "Doors and windows"),
    "toilet": ("Toilet suites", "pcs", "Water and bathrooms"),
    "vanity": ("Basins on timber vanities, with mixer", "pcs", "Water and bathrooms"),
    "shower": ("Showers: screen, mixer, rail, grate", "pcs", "Water and bathrooms"),
    "pipe_waste": ("Waste, vent and rising pipes uPVC and PE", "m", "Water and bathrooms"),
    "pipe_storm": ("Stormwater and drain pipes", "m", "Water and bathrooms"),
    "pipe_water": ("Cold, hot and rain water pipes PEX, insulated where hot", "m", "Water and bathrooms"),
    "sleeve": ("Sleeves through concrete and walls", "pcs", "Water and bathrooms"),
    "pit": ("Drainage pits, shafts and hatches with covers", "pcs", "Water and bathrooms"),
    "channel": ("Channel drains with grate", "m", "Water and bathrooms"),
    "valve": ("Valves, traps, taps and fittings of brass", "pcs", "Water and bathrooms"),
    "manifold": ("Manifold cabinets", "pcs", "Water and bathrooms"),
    "pump_water": ("Water and sewage pumps", "pcs", "Water and bathrooms"),
    "water_plant": ("Filters, ultraviolet lamps, meter boxes and fittings", "pcs", "Water and bathrooms"),
    "heatpump_hw": ("Heat pump hot water 315 l, marine grade", "pcs", "Water and bathrooms"),
    "gate_rod": ("Self closing child gates of rods, with closer and latch", "pcs", "Fences and gates"),
    "gate_post": ("Posts of those gates", "pcs", "Fences and gates"),
    "kerb": ("Timber kerbs at edges one could step off", "m", "Fences and gates"),
    "rail_timber": ("Timber balustrades and hand rails", "m", "Fences and gates"),
    "screen_slat": ("Slatted timber screens, metres of slat", "m", "Fences and gates"),
    "glass_fence": ("Frameless pool glass 12 mm", "m", "Fences and gates"),
    "glass_channel": ("Stainless channel that holds the pool glass, with wedges and anchors", "m", "Fences and gates"),
    "gate_glass": ("Glass pool gate with soft close hinges and latch", "pcs", "Fences and gates"),
    "bridge": ("Timber rails and posts of the bridge (boards and beams apart)", "m", "Fences and gates"),
    "pool_rail": ("Stainless hand rail of the pool", "pcs", "Fences and gates"),
    "pool_tile": ("Glass mosaic in the pool, on waterproofing", "m2", "Pool and pond"),
    "coping": ("Honed granite coping", "m", "Pool and pond"),
    "pond_liner": ("Pond liner with underlay over the shell", "m2", "Pool and pond"),
    "pond_rock": ("Rock edging of pools and falls", "m3", "Pool and pond"),
    "pebbles": ("River pebbles and gravel", "m3", "Pool and pond"),
    "boulder": ("Boulders placed by machine", "pcs", "Pool and pond"),
    "fall_stone": ("Stones of the falls, set", "pcs", "Pool and pond"),
    "seat_stone": ("Stone seat, birdbath, spring mouth and fish screen", "pcs", "Garden and outside"),
    "granite_cap": ("Granite caps of seat walls", "m", "Garden and outside"),
    "pond_plant": ("Drum filter, biofilter, lamp, air pump, stream and pond pumps", "pcs", "Pool and pond"),
    "pool_plant": ("Pool pump, filter, chlorinator and box", "pcs", "Pool and pond"),
    "pipe_pond": ("Pond, air and pool pipework", "m", "Pool and pond"),
    "ac_outdoor": ("Outdoor units of the multi split cooling, coastal coating", "pcs", "Cooling and air"),
    "ac_indoor": ("Indoor cooling units, quiet", "pcs", "Cooling and air"),
    "refrigerant": ("Refrigerant pipe pairs, insulated", "m", "Cooling and air"),
    "condensate": ("Condensate drains", "m", "Cooling and air"),
    "condensate_trap": ("Condensate traps with a membrane, each behind a small cover", "pcs", "Cooling and air"),
    "duct": ("Exhaust ducts", "m", "Cooling and air"),
    "cowl": ("Roof cowls and flashings", "pcs", "Cooling and air"),
    "exhaust_fan": ("Quiet inline exhaust fans with sensor", "pcs", "Cooling and air"),
    "hood": ("Rangehoods ducted out", "pcs", "Cooling and air"),
    "fan": ("DC ceiling fans", "pcs", "Cooling and air"),
    "pv": ("Solar panels of 440 W with rails", "pcs", "Power and data"),
    "inverter": ("Hybrid inverter 15 kW three phase", "pcs", "Power and data"),
    "battery": ("Battery tower LFP 15 kWh", "pcs", "Power and data"),
    "board": ("Switchboards with surge protection", "pcs", "Power and data"),
    "breaker": ("Breakers and safety switches", "pcs", "Power and data"),
    "cable": ("Power cable, run length times circuits", "m", "Power and data"),
    "conduit": ("Conduit and pulling", "m", "Power and data"),
    "data_run": ("Data cable Cat6A in conduit", "m", "Power and data"),
    "solar_cable": ("Solar DC cable in steel conduit", "m", "Power and data"),
    "light": ("Light fittings, warm, with driver", "pcs", "Power and data"),
    "strip": ("Hidden light strips", "m", "Power and data"),
    "point": ("Sockets, switches, isolators, outlets", "pcs", "Power and data"),
    "charger": ("Car chargers 7 kW", "pcs", "Power and data"),
    "gate_motor": ("Car gate motor", "pcs", "Power and data"),
    "data_dev": ("Network: access points, data outlets, rack cupboard", "pcs", "Power and data"),
    "security": ("Cameras, intercom, bell, call points and chimes", "pcs", "Power and data"),
    "alarm": ("Smoke and heat alarms, interconnected", "pcs", "Power and data"),
}


def plant_code(kind):
    return "plant_" + kind.replace(" ", "_")


# one item for each kind of planting.py, counted by the piece as a nursery sells them; its pot size stands with its price in prices.json
ITEMS |= {plant_code(k): (f"{v[1]} ({v[0]})", "pcs", "Garden and outside") for k, v in planting.KINDS.items()}
ALLOWANCES = {  # item: (factor list [(item, factor)], what it says)
    "core_fill": ([("block_wall", CORE), ("block_garden", CORE * 0.7)], "m3 of grout per m2 of block"),
    "render": ([("block_wall", 2.0), ("block_garden", 2.0), ("stone_wall", 8.0)], "both faces of block; 8 m2 of face in a m3 of low wall"),
    "limewash": ([("block_wall", 2.0), ("block_garden", 2.0), ("stone_wall", 8.0)], "as the render"),
    "paint": (
        [("stud_wall", 2.0), ("clad_wall", 2.0), ("wall_lining", 1.0), ("lining_timber", 1.0), ("ceiling_timber", 1.0), ("ceiling_flat", 1.0)],
        "the faces of boards",
    ),
    "insulation": ([("ceiling_flat", 1.0), ("roof_sheet", 1.0), ("clad_wall", 1.0)], "over flat ceilings, under the roof, in light walls"),
    "formwork": ([("conc_beam", 6.5), ("conc_slab", 5.0)], "m2 per m3: sides and soffit of a 350 x 500 beam, soffit of a 200 slab"),
    "membrane": ([("conc_slab", 5.5), ("conc_beam", 3.0)], "plan of slab and beam with laps"),
    "excavation": ([("conc_pile", 1.25), ("conc_beam", 1.6), ("conc_pool", 3.0)], "spoil of piles and trenches, and the holes of pool, tank, pits"),
}
OWNERS = re.compile(
    r"^(Bed |Bunk |Stand for umbrellas|Sofa|Table |Dining chair|Car,|Bin |Picture |Rug |Stool$|Sun lounger |Small table )"
)  # the family's own things, no builder prices them
SECTIONS = {  # kg a metre of the steel sections that the model draws as solid bars (assumed from the usual section tables)
    r"^Steel bracing panel": 5.0,
    r"^Steel channel": 40.0,
    r"^Steel core|^Steel post": 12.5,
    r"column": 22.0,
    r"beam (above|below)": 27.0,
    r"^Steel stool": 12.5,
    r"^Steel of the stair|^Post of the stair roof": 8.0,
    r"^Lintel": 25.0,
}
COUNT = lambda p, q: 1.0
LENGTH = lambda p, q: q["len"]
LONG = lambda p, q: q["long"]
VOL = lambda p, q: q["vol"]
FACE = lambda p, q: q["face"]
PLAN = lambda p, q: q["plan"]
TOP = lambda p, q: q["top"]
SKIN = lambda p, q: q["skin"]  # one side of a thin sheet, also a folded one


def bar_mass(d):
    return d * d * 0.006165  # kg/m of a round steel bar of d mm


def steel_kg(p, q):
    for pat, w in SECTIONS.items():
        if re.search(pat, p["name"]):
            return w * q["long"]
    raise SystemExit(f"quantities.py: no steel section for '{p['name']}'. Add its kg a metre to SECTIONS.")


def kg_of(p, q):
    """A fitting of stainless drawn as a solid plate or bar: its weight"""
    return q["vol"] * 7900


def circuits_of(name):
    return [x for x in re.split(r"[,;]", re.search(r"\{(.*)\}", name).group(1)) if x]


# (tags, name pattern, material pattern, [(item, measure)], note) in order; the first that matches answers for the part.
# No item: the part lies inside another price, and the note says which
R = []


def rule(tags, pat, *counts, mat=None, note=""):
    R.append((tags.split(), re.compile(pat), mat and re.compile(mat), list(counts), note))


# 01 ground
rule("01", r".", ("soil", PLAN), ("planting", PLAN), mat="^Soil$")
rule("01", r".", ("lawn", PLAN), mat="^Grass$")
rule("01", r"^Seat in the court", ("seat_stone", COUNT))
rule("01", r"cap$", ("granite_cap", LONG), mat="Granite")
rule("01", r"^Strip below the glass", note="in the price of the pool glass")
rule("01", r"^Channel of the glass.*bed$", ("glass_channel", LONG))
rule("01", r"^(Channel|Wedge) of the glass", note="cheeks and wedges, in the metre of channel")
rule("01 11", r"^Cover (over|of) .*frame$", ("pit", COUNT))
rule("01", r"^Umbrella", note="in the umbrella")
rule("01", r".", ("paving", PLAN), mat="^Paving$")
rule("01", r".", ("stone_wall", VOL), mat="^(Stone|Rock)$")
rule("01", r".", ("conc_wall", VOL), ("formwork", lambda p, q: q["vol"] * 10), mat="^Concrete$")  # walls that hold ground: two faces of 0.2 m
rule("01", r".", ("pebbles", VOL), mat="^Pebbles$")
# 02 floors
rule("02", r"^Hatch to ", ("pit", COUNT))
rule("02", r"^(Step (inside|down to)|Threshold step)", ("step_timber", COUNT))
rule("02", r"^Batten", ("batten", LONG))
rule("02", r"^Tray ", ("waterproof", PLAN))
rule("02", r"^Membrane", note="the balcony is sealed once: counted with the tray under its boards")
rule("02", r"(^Room for the machines, (floor|sill)|^Floor beside)", ("floor_tile", PLAN))
rule("02", r"^Floor of the upper room", ("floor_timber", PLAN))
rule("02", r"^Floor of the balcony|^Terrace over the chamber|^Landing|^Stair to the upper room, tread|^Bridge, board", ("decking", PLAN))
rule("02", r"^(Floor of|First ramp|Second ramp|Resting place)", ("floor_tile", PLAN))
rule("02", r"^(Terrace( of|$)|Step to the|Step from|Paving|Way across)", ("paving", PLAN))
# 03 walls
rule("03", r"^Boards up to the roof", ("lining_timber", FACE))
rule("03", r"^Cover strip below the ceiling", ("wall_lining", FACE))
rule("03", r".", ("lining_timber", FACE), mat="^Lining boards$")
rule("03", r"^Lining ", ("wall_lining", SKIN), mat="^Wall$")
rule("03", r"^(Side of the balcony|Small gable)", ("clad_wall", FACE))
rule("03", r"^Duct in the corner", ("stud_wall", FACE))
rule("03", r".", ("block_wall", FACE), mat="^Stone$")
rule("03", r".", ("clad_wall", FACE), mat="^(Boards|Timber)$")
rule("03", r"^Wall ", ("stud_wall", FACE), mat="^Wall$")
# 04 doors, shutters, blinds
rule("04", r"^Door frame", note="frame, in the price of the hung door")
rule("04", r"a child cannot open", ("child_catch", COUNT))
rule("04", r"^Sliding door.*, leaf$", ("door_int", COUNT))
rule("04", r"^Sliding door", note="handles, rail, latch and lock, in the price of the hung door")
rule("04", r"^Steel shutter.*, leaf$", ("storm_shutter", SKIN))
rule("04", r"^Steel shutter", note="grips and tracks, in the steel shutter")
rule("04", r"^Store .*, door", ("casing", SKIN))
rule("04", r"^(Store .*, hinge|Drop bolt)", note="hinges and bolts, in the door or screen")
rule("04", r"^Blind", ("blind", LONG))
# 05 posts and beams drawn by the house
rule("05", r"^Track of the screens", ("screen_track", LONG))
rule("05", r"^(Steel of the stair roof|Post of the stair roof)", ("steel", steel_kg))
rule("05", r"^Shoe, post", ("post_foot", COUNT))
rule("05", r"^Fascia", ("fascia", LONG))
rule("05", r"^(Post|Beam|Rafter|Bridge, beam|Stair to the upper room, beam)", ("glulam", VOL))
# 06 roof
rule("06", r"^Seams", note="standing seams are part of the roof sheet")
rule("06", r"^Glass roof", ("roof_glass", TOP))
rule("06", r"^(Roof|Porch roof)", ("roof_sheet", TOP))
rule("06", r"^(Ceiling|Lining under the roof)", ("ceiling_timber", TOP))
rule("06", r"^(Flat ceiling|Room for the machines, lid)", ("ceiling_flat", PLAN))
# 07 water
rule("07", r"^Swimming pool, (shell|floor of the shell)", ("conc_pool", VOL))
rule("07", r"^Swimming pool, mosaic", ("pool_tile", lambda p, q: q["vol"] / 0.015))
rule("07", r"^Swimming pool, floor$", ("pool_tile", PLAN))
rule("07", r"^Swimming pool, step", ("pool_tile", TOP))
rule("07", r"^Coping", ("coping", lambda p, q: q["vol"] / (0.40 * 0.04)))
rule("07", r"^Rim of pool", ("pond_rock", VOL))
rule("07", r"^Stone of fall", ("fall_stone", COUNT))
rule("07", r"^(Shelf|Bed) of pool", ("pebbles", VOL), ("pond_liner", lambda p, q: q["plan"] * 1.25))
rule("07", r"^(Fall |Water of|Swimming pool, water)", note="water: filled, not built")
# 08 fences, gates and street walls
rule("08", r"^Gate to the water, pool( by the pond)?, (hinge|latch|closer)", note="in the price of the glass gate")
rule("08", r"^Gate to the water, pool( by the pond)?$", ("gate_glass", COUNT))
rule("08", r"^Gate (to|at) .*, rail$", ("gate_rod", COUNT))
rule("08", r"^Gate (to|at) ", note="bars, foot, hinges, closer and latch of a child gate, in the gate")
rule("08", r"^Post of the gate .*base plate$", note="in the gate post")
rule("08", r"^Post of the gate (to|at) ", ("gate_post", COUNT))
rule("08", r"^Glass (fence to the pool|at the end of the garden)", ("glass_fence", LONG))
rule("08", r"^Hand rail of the pool$", ("pool_rail", COUNT))
rule("08", r"^Hand rail of the pool", note="posts of the pool rail")
rule("08", r"^Bridge, rail", ("bridge", lambda p, q: q["long"] / 2))  # a rail on each side: half their length is its length
rule("08", r"^Bridge", note="posts, in the metre of bridge")
rule("08", r"^Gate for cars, slat", ("car_gate", lambda p, q: 0.12 * 1.90))
rule(
    "08",
    r"^(Gate for cars|Guide (of|post of) the gate for cars|Receiving channel of the gate for cars)",
    note="rails, wheels, guides and catch, in the car gate",
)
rule("08", r"^Screen .*(slat|board) \d", ("screen_slat", LONG))
rule("08", r"^Screen ", note="posts, rails, track and hinges, in the slats")
rule("08", r"^Rail of .*, rail$", ("rail_timber", LONG))
rule("08", r"^Hand rail ", ("rail_timber", LONG), mat="^Timber$")  # also the rail of the garden steps
rule("08", r"^(Rail of|Hand rail )", note="bars, posts, brackets and foot, in the metre of balustrade")
rule("08", r"^Kerb ", ("kerb", LONG), mat="^Timber$")
rule("08", r"^Seat .*, board$", ("bench_builtin", COUNT))
rule("08", r"^Seat beside", note="legs, back and dowels, in the bench")
rule("08", r"^Capping", ("granite_cap", LONG), mat="^Granite$")
rule("08", r"^Sign for", ("fire_safety", COUNT))
rule("08", r"^Garden wall", ("block_garden", lambda p, q: q["vol"] / 0.15))
rule("08", r"^(Wall to the street|Pier of the gate|Low wall|Front of the room of the pond)", ("stone_wall", VOL))
rule("08", r"^Meter box", ("water_plant", COUNT))
rule("08", r"^(Letters|Bell with a camera|Gate leaf|Street number)", note="letters, number, bell and fittings of the entrance gate, in gate and security")
# 09 things
rule("09", r"^Line for the washing 1$", ("lines", COUNT))
rule("09", r"^(Line for the washing|Arm of the lines)", note="in the washing lines")
rule("09", r"^Counter of the servery", ("stone_counter", PLAN))
rule("09", r"^Store .*, shelf", ("shelves", LONG))
rule("09", r"^Umbrella.*, pole$", ("umbrella", COUNT))
rule("09", r"^Umbrella", note="canvas, in the umbrella")
# 10 sun
rule("10", r"^Rail of solar panel", note="rails, in the price of the panel")
rule("10", r"^Solar panel", ("pv", COUNT))
# 11 machines drawn by the house, pond and tank shells
rule("11", r"^Rainwater tank|^Room of the pond|^Plinth|^Pumps for the waste water, shaft|[Bb]ase( of outdoor unit|$| \d)", ("conc_pool", VOL), mat="^Concrete$")
rule("11", r"^Pumps for the waste water, lid", note="lid of the shaft, in the shaft")
rule("11", r"^(Pump of the (stream|pond)|Drum filter|Biofilter|Lamp against algae|Air pump)", ("pond_plant", COUNT))
rule("11", r"^Machines of the swimming pool", ("pool_plant", COUNT))
rule("11", r"^Outdoor unit .*foot", note="feet, in the outdoor unit")
rule("11", r"^Air pipe of .*grille$", note="in the air pipe")
rule("11", r"^Air pipe of ", ("duct", LENGTH))
rule("11", r"^Cover of ", note="lid, hinges, springs and lock, in the hatch counted on its frame")
rule("11", r"^Hood over [^,]+$", ("hood", COUNT))
rule("11", r"^Hood over ", note="flue and cowl, in the hood")
rule("11", r"^Ladder .*, side", ("ladder", lambda p, q: q["long"] / 2))
rule("11", r"^Ladder ", note="rungs, in the metre of ladder")
# 12 below ground
rule("12", r"^(Concrete pile|Short pile|Pile of|Tension pile)", ("pile_350", LENGTH), ("conc_pile", lambda p, q: q["vol"] / OCTAGON))
rule("12", r"^Bored pier", ("pile_wall", LENGTH), ("conc_pile", lambda p, q: q["vol"] / OCTAGON))
rule("12", r"^Pier under the stream", ("pier_stream", LENGTH), ("conc_pile", lambda p, q: q["vol"] / OCTAGON))
rule("12", r"^(Ground beam|Footing beam|Capping beam)", ("conc_beam", VOL))
rule("12", r"^Suspended slab", ("conc_slab", VOL))
rule("12", r"^Upstand under", ("block_wall", lambda p, q: q["vol"] / 0.19))
rule("12", r"^(Base under|Concrete flight|Concrete shell|Pad of|Plinth|Stub under)", ("conc_pool", VOL))
rule("12", r"^Anchor of .*channel", note="anchors, in the metre of glass channel")
# 13 frame
rule("13", r"^(Bond beam|Lintel)", ("conc_wall", VOL), mat="^Concrete$")
rule("13", r".", ("lvl", VOL), mat="^LVL$")
rule("13", r"^Guide post", ("stainless", lambda p, q: q["long"] * 12.0))
rule("13", r"^Steel bracing panel.*post 1$", ("brace_panel", COUNT))
rule("13", r"^Steel bracing panel", note="straps and second post, in the bracing panel")
rule("13", r"^Tie-down rod", ("stainless", lambda p, q: q["long"] * bar_mass(12)))
rule("13", r"^(Tail tie|Gate roof strap)", ("strap", COUNT))
rule("13", r".", ("stainless", kg_of), mat="^Stainless$")
rule("13", r".", ("steel", steel_kg), mat="^Steel$")
rule("13", r"^Granite pier", ("granite_pier", COUNT))
# 14 roof framing
rule("14", r"^Batten", ("batten", LONG))
rule("14", r"face hanger .*flange$", note="the second leaf of a face hanger, counted with its side")
rule("14", r"^(Strap|Hanger|Tail tie)", ("strap", COUNT))
rule("14", r"^Hip or ridge", ("lvl", VOL), ("ridge", LONG))
rule("14", r".", ("lvl", VOL), mat="^LVL$")
# 20 to 26, water
rule("20 21 22 23 24 25 26", r"^Sleeve", ("sleeve", COUNT))
rule("20", r"^Gutter \d", ("gutter", LENGTH))
rule("20", r"^Gutter of ", ("gutter", LONG))
rule("20", r"(?i)^(outlet|overflow spout) ", ("gutter_outlet", COUNT))
rule("20", r"^Tray ", ("waterproof", PLAN))
rule("20", r"^Bracket of ", note="brackets, in the metre of gutter")
rule("20", r"^Stop end of ", note="stop ends, in the metre of gutter")
rule("20", r"^DP ", ("downpipe", LENGTH))
rule("20", r"^Clip of downpipe", note="in the downpipe")
rule("20 22", r"^Box of hoop pine", ("pipe_box", LONG))
rule("21", r"^Channel drain.*body", ("channel", LONG))
rule("21", r"^Spreader", ("pebbles", VOL))
rule("21", r"^Flushing point ", ("valve", COUNT))
rule("21", r"^Riser to ", ("pipe_storm", LONG))
rule("21 22 23", r"(?i)(pit|shaft).*floor$|^Boundary shaft", ("pit", COUNT), mat="^Concrete pit$")
rule("21 22 23", r"(?i)(pit|shaft).*wall", note="walls of the pit")
rule("22", r"^Concrete casing", ("conc_pool", VOL))
rule("22", r"(?i)membrane|^Water stop in the doorway", note="in the waterproofing of the wet room")
rule("25", r"^(Comb of the spillway|Spillway)", note="spillway and comb, in the rock edging")
rule("25", r"^Grate over the overflow", ("pond_rock", VOL), mat="^Rock$")
rule("25", r"^Lid over ", note="in the valve")
rule("25", r"^Skimmer of the pond, (?!with a basket)", note="mouth, floor, basket, rod and lid, in the skimmer")
rule("25", r"^(Air diffuser|Bottom drain|Cup|Grille|Skimmer)", ("valve", COUNT))
rule("25", r"^(Alarm float|Sump pump)", ("pump_water", COUNT))
rule("25", r"^(Mouth|Screen of stones)", ("seat_stone", COUNT))
rule("26", r"^Skimmer of the pool", ("pit", COUNT))
rule("26", r"^(Lid of skimmer|Main drain|Relief)", ("valve", COUNT))
rule("26", r"^(Cartridge|Chlorinator|Pump of the pool)", ("pool_plant", COUNT))
rule("26", r"^Lining of the box", note="in the pool plant")
rule("21 22 23 25 26", r".", note="grates, covers and baskets, in the pit or drain", mat="^(Grate|Paving)$")
rule("20 21 22 23 24", r"^(SW) ", ("pipe_storm", LENGTH), mat="^Pipe storm$")
rule("22", r"^(WS|RM|VT|Trap)", ("pipe_waste", LENGTH), mat="^Pipe (waste|vent)$")
rule("23 24", r"^(C|RW|H|HR) ", ("pipe_water", LENGTH), mat="^Pipe (cold|hot|rain water)$")
rule("25 26", r"^(ST|AIR|PL) ", ("pipe_pond", LENGTH), mat="^Pipe (pond|air|pool)$")
rule("22 23 24 25 26", r".", ("valve", COUNT), mat="^Brass$")
rule("23", r"^Manifold.*cabinet", ("manifold", COUNT))
rule("22 23 24", r"^(Grinder|Submersible|Ring pump)|float", ("pump_water", COUNT), mat="^(Pump|Cabinet)$")
rule("22 23", r"^Boxed ", ("pipe_box", LONG), mat="^Cabinet$")  # a timber box round pipes, no filter
rule("23", r"^Post of ", ("glulam", VOL), mat="^Cabinet$")
rule("22 23", r".", ("water_plant", COUNT), mat="^Cabinet$")
rule("22", r"^Flashing and cowl", ("cowl", COUNT))
# 30 to 34, power, light, data, cooling
rule("30", r"^Conduit ", ("conduit", LENGTH), ("cable", lambda p, q: q["len"] * len(circuits_of(p["name"]))))
rule("30", r"^Bonding conductor", ("cable", LENGTH))
rule("30", r"^Breaker", ("breaker", COUNT))
rule("30", r"^(Downrod|Canopy of the fan)", note="in the fan")
rule("30", r"^Flashed boot", ("cowl", COUNT))
rule("30", r"^Solar cable", ("solar_cable", LENGTH))
rule("31", r"^(Cord of pendant|Flex of|Post of the step light)", note="in the pendant, reading or step light")
rule("32", r"^(Casing of the cable|Cover strip)", note="cover of a cable, in the price of the cable")
# 33 and 34
rule("33", r"^Data conduit", ("data_run", lambda p, q: q["len"] * len(circuits_of(p["name"]))))
rule("33", r"^Casing of the data", note="cover of the data lines, in the data cable")
rule("34", r"^Sleeve", ("sleeve", COUNT))
rule("34", r"^Refrigerant", ("refrigerant", LENGTH))
rule("34", r"^Condensate", ("condensate", LENGTH))
rule("34", r"^Trap of the condensate", ("condensate_trap", COUNT))
rule("34", r"^Cover of the condensate trap", note="with its trap")
rule("34", r"^Duct", ("duct", LENGTH))
rule("34", r"cowl$", ("cowl", COUNT))
rule("34", r"flashing$", note="in the cowl")
rule("34", r"^Boxed chimney", note="in the rangehood")
# 40 and 41, what is hung and opened
rule("40", r"^Curtain", ("curtain", SKIN), mat="^Linen$")
rule("40", r"^Curtain rail", note="rails and their arms, in the curtain")
rule("40", r"^Shower curtain.*fold", ("curtain", SKIN))
rule("40", r"^Shower curtain.*rail$", ("bath_fit", COUNT))
rule("40", r"^Shower curtain", note="second leg of the curtain rail")
rule("40", r"^Shower glass", note="screen of the shower, in the price of the shower")
rule("40", r"^Shower door of the parents$", ("bath_fit", COUNT))
rule("40", r"^Shower door of the parents, ", note="hinges and handle, in the door of the shower")
rule("40", r"^Blind.*roll", ("blind", LONG))
rule("40", r"^Blind", note="cord of the blind")
rule("40", r"^(Grip|Lid) of the grill", note="the grill, in the appliances")
rule("40", r"^Sign for", ("fire_safety", COUNT))
rule("40", r"^(Casing|Top cupboard|Access door)", ("casing", SKIN))
rule("41", r"^Fly screen.*mesh", ("flyscreen", SKIN))
rule("41", r"^Fly screen.*blind of linen", ("blind", LONG))
rule("41", r"^Fly screen", note="frame, hinges, winder, cassette and tracks, in the insect screen")

# placed components: (component pattern, [(item, measure of the component)], note)
C = []


def comp(pat, *counts, note=""):
    C.append((re.compile(pat), list(counts), note))


def size(name):
    """'Sliding glass 1205 x 2400' -> (1.205, 2.4) m"""
    a, b = re.search(r"(\d+) x (\d+)", name).groups()
    return int(a) / 1000, int(b) / 1000


area_mm = lambda c: size(c)[0] * size(c)[1]
ONE = lambda c: 1.0
WIDE = lambda c: int(re.search(r"(\d+) x \d+", c).group(1)) / 100  # "Row 375 x 60 x 90": centimetres
comp(r"^Fridge", ("appliances", ONE))
comp(r"^Corner", ("cabinet", WIDE))
comp(r"(?i)bedside table", ("bedside", ONE))
comp(r"^Mirror", ("mirror", ONE))
comp(r"^Tiles", ("splash", lambda c: size(c)[0] * size(c)[1] * 100))  # "Tiles 154 x 72": centimetres
comp(r"^Tap of the kitchen", ("sink_tap", ONE))
comp(r"^(Hooks|Towel rail|Towel ring|Fold-down rail|Rail to hold|Seat in the shower|Paper holder|Shelf in a shower)", ("bath_fit", ONE))
comp(r"^Shelf \d+ x \d+", ("shelves", WIDE))
comp(r"^Shelf for", ("shelves", lambda c: 0.5))
comp(r"^Seat for shoes", ("bench_builtin", ONE))
comp(r"^(Extinguisher|Fire blanket|Sign for)", ("fire_safety", ONE))
comp(r"^Set for a shower", note="in the price of the shower")
comp(r"^Door 1200", ("door_front", ONE))
comp(r"^Door ", ("door_int", ONE))
comp(r"^Sliding glass", ("sliding_glass", area_mm))
comp(r"^(Shutter|Side screen|Sliding screen)", ("shutter", area_mm))
comp(r"^Window sash", ("window_glass", area_mm))
comp(r"^Gate leaf", ("gate_leaf", area_mm))
comp(r"^Boulder", ("boulder", ONE))
comp(r"^Basin", ("vanity", ONE))
comp(r"^Toilet", ("toilet", ONE))
comp(r"^Shower", ("shower", ONE))
comp(r"^Row", ("cabinet", WIDE), ("appliances", ONE))
comp(r"^Island", ("cabinet", WIDE))
comp(r"^(Case|Tall)", ("cabinet_tall", WIDE))
comp(r"^Shelves", ("shelves", WIDE))
comp(r"^Bench", ("bench_builtin", ONE))
comp(r"^(Ceiling|Wall) fan", ("fan", ONE))
comp(r"^Cooling unit", ("ac_indoor", ONE))
comp(r"^Outdoor unit", ("ac_outdoor", ONE))
comp(r"^Heat pump for hot water", ("heatpump_hw", ONE))
comp(r"^Fan canopy", note="motor feed, in the fan")
comp(r"^Battery tower", ("battery", ONE))
comp(r"^Hybrid inverter", ("inverter", ONE))
comp(r"^Car charger", ("charger", ONE))
comp(r"^(Main switchboard|Sub-board)", ("board", ONE))
comp(r"^Gate motor", ("gate_motor", ONE))
comp(r"^(Floor box.*socket|Generator inlet|Isolator|Outlet for|Double socket|Switch plate|Shaver|All out|Motion sensor)", ("point", ONE))
comp(r"^Light (RAIL|COVE|STRIP)", ("strip", lambda c: float(re.search(r" L(\d+\.\d+)", c).group(1)) or 1.0))  # L0.00: a short strip, 1 m
comp(r"^Light ", ("light", ONE))
comp(r"^(Smoke alarm|Heat alarm|Flashing light and bed shaker)", ("alarm", ONE))
comp(r"^(Floor box.*data outlet|Data outlet|Wi-Fi|Communications cupboard)", ("data_dev", ONE))
comp(r"^(Camera|Intercom|Bell|Call|Chime)", ("security", ONE))
comp(r"^Exhaust fan", ("exhaust_fan", ONE))
comp(r"^Rangehood", ("hood", ONE))


def newell(pts):
    v = np.zeros(3)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        v += np.cross(a, b)
    return float(np.linalg.norm(v) / 2)


def measures(p, s):
    """All the ways in which one solid is measured. face: the outline less its holes; plan: seen from above; top: the sloped surface"""
    out = np.array(p["outline"], float)
    edges = np.linalg.norm(out[:, None] - out[None, :], axis=2)  # the longest line across the outline
    n, a = s.mesh.face_normals[:, 2], s.mesh.area_faces
    face = newell([np.array(q, float) for q in p["outline"]]) - sum(newell([np.array(q, float) for q in h]) for h in p["holes"])
    length = float(np.linalg.norm(p["vec"]))
    return dict(
        vol=abs(float(s.mesh.volume)),
        plan=float((a * np.abs(n)).sum() / 2),
        top=float(a[np.abs(n) > 0.3].sum() / 2),
        face=face,
        skin=float(s.mesh.area) / 2,
        len=length,
        long=max(length, float(edges.max())),
    )


class Take:
    """rows: (item, layer, source name, quantity). kept: parts that no item counts, with why. unknown: names that no rule knows"""

    def __init__(t):
        t.rows, t.kept, t.unknown, t.total = [], [], [], collections.Counter()
        t.answered = collections.Counter()  # how often each solid of the model that is no component is answered for

    def add(t, item, tag, name, q):
        t.rows.append((item, tag, name, float(q)))
        t.total[item] += float(q)


def take(model):
    """Counts the model. Each solid and each placed copy is answered for once"""
    t = Take()
    S = read_model.from_data(model).solids
    for k, (p, s) in enumerate(zip(model["parts"], S)):
        if p.get("inst"):
            continue
        tag = p["tag"][:2]
        for tags, pat, mat, counts, note in R:
            if tag in tags and pat.search(p["name"]) and (mat is None or mat.search(p["material"])):
                t.answered[k] += 1
                if counts:
                    q = measures(p, s)
                    for item, f in counts:
                        t.add(item, p["tag"], p["name"], f(p, q))
                else:
                    t.kept.append((p["name"], note))
                break
        else:
            t.unknown.append(f"{p['tag']} | {p['material']} | {p['name']}")
    for i in model["instances"]:
        c, name = i["comp"], i["name"]
        if OWNERS.search(c):
            t.kept.append((name, "the family's own things"))
            continue
        for pat, counts, note in C:
            if pat.search(c):
                if not counts:
                    t.kept.append((name, note))
                for item, f in counts:
                    t.add(item, i["tag"], f"{name} ({c})", f(c))
                break
        else:
            t.unknown.append(f"{i['tag']} | component {c} | {name}")
    for kind, x, y, high, _turn in planting.plants(model):
        t.add(plant_code(kind), "planting", f"planting.py: {kind} at {x:.3f}, {y:.3f}, {high:.2f} m high", 1)
    bar_rows(t)
    allowances(t)
    assert not [x for x in t.total if x not in ITEMS], [x for x in t.total if x not in ITEMS]
    return t


@functools.lru_cache(maxsize=None)
def bar_list():
    from structure import bars

    return bars.build().bars


def bar_rows(t):
    """From the bar list of the structure, which places every bar as a centre line: tonnes by kind, size and steel"""
    by = collections.defaultdict(lambda: [0, 0.0])
    for b in bar_list():
        k = (b["kind"], b["d"], b["steel"])
        by[k][0] += 1
        by[k][1] += b["cut"]
    for (kind, d, steel), (n, length) in sorted(by.items()):
        t.add("rebar316" if steel == "316" else "rebar", "bar list", f"bar list: {kind} N{d}, {n} bars, {length:.0f} m", length * bar_mass(d) / 1000)


def allowances(t):
    for item, (parts, why) in ALLOWANCES.items():
        for other, f in parts:
            if t.total.get(other):
                t.add(item, "allowance", f"allowance: {f:g} x {other} ({why})", f * t.total[other])
    wet = re.compile(r"^Flat ceiling, .*(bath|WC|Laundry)", re.I)  # the wet rooms, from their flat ceilings in the model
    for _, tag, name, q in [r for r in t.rows if r[0] == "ceiling_flat" and wet.search(r[2])]:
        t.add("waterproof", tag, f"wet room under '{name}', floor and upstands (x 1.4)", q * 1.4)
    if t.total.get("shower"):
        t.add("waterproof", "allowance", "allowance: 6 m2 of wall behind each shower", 6 * t.total["shower"])


# ---------------------------------------------------------------- the second way of counting
def drawn_polylines():
    """Builds the house once more and keeps the polylines that the trades hand to their pipe drawers: what they asked for, not what stands"""
    import dry
    import house
    import solids
    import wet

    saved = list(solids.parts), dict(solids.COMP), dict(solids.INST), dict(house.seen)
    solids.parts.clear(), solids.COMP.clear(), solids.INST.clear(), house.seen.clear()
    got = collections.Counter()
    run, line, gone = wet.run, dry.line_solid, dry.line_gone
    kinds = dict(SW="pipe_storm", WS="pipe_waste", RM="pipe_waste", VT="pipe_waste", C="pipe_water", RW="pipe_water", H="pipe_water",
                 HR="pipe_water", ST="pipe_pond", AIR="pipe_pond", PL="pipe_pond", DP="downpipe")  # fmt: skip

    def run_(sys_, name, pts, od):
        got[kinds[sys_]] += sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        return run(sys_, name, pts, od)

    def count(name, L):
        if name.startswith("Conduit "):
            got["conduit"] += L
            got["cable"] += L * len(circuits_of(name))
        elif name.startswith("Data conduit"):
            got["data_run"] += L * len(circuits_of(name))
        elif name.startswith("Refrigerant"):
            got["refrigerant"] += L

    def line_(name, tag, mat, a, b, r):
        count(name, math.dist(a, b))
        return line(name, tag, mat, a, b, r)

    def gone_(name, a, b):  # a run that gives way to other lines: its new lengths are counted as they are drawn
        count(name, -math.dist(a, b))

    wet.run, dry.line_solid, dry.line_gone = run_, line_, gone_
    try:
        house.build("adults")
    finally:
        wet.run, dry.line_solid, dry.line_gone = run, line, gone
        solids.parts[:] = saved[0]
        for store, old in zip((solids.COMP, solids.INST, house.seen), saved[1:]):
            store.clear(), store.update(old)
    return got


def second_counts(t, model, polylines=None):
    """(item, counted on the model, counted the other way, how the other way works, tolerance). The tolerance is what the two ways
    may differ by for reasons that are known and said; more than that is a finding"""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    from structure import design as S

    out = []
    share = lambda item, pat: sum(q for i, _, n, q in t.rows if i == item and re.match(pat, n))
    row = lambda item, other, how, tol, mine=None: out.append((item, t.total[item] if mine is None else mine, other, how, tol))
    beams, piles = S.foundation()
    pile_m = len(piles) * S.PILE_L + 5 * S.PORCH_PIER + 8 * 5.0 + 4 * 5.05 + sum(q[3] for q in S.garden_piles())
    row("pile_350", pile_m, "number of piles of the design times their lengths", 0.05)
    row("conc_slab", sum(shape.area * S.SLAB_T for _, shape, _z in S.slabs()), "slab outlines of the structure times 200 mm", 0.03)
    beam = sum((b["b"] - b["a"]) * S.BEAM_W * (S.BEAM_D - S.SLAB_T) for b in beams)
    row(
        "conc_beam",
        beam,
        "ground beam lines of the structure times 350 x 300 (footing beams of walls not in this row)",
        0.06,
        share("conc_beam", r"Ground beam \d"),
    )
    block = 0.0
    for w in P.WALLS:
        if w.mat == "Stone":  # no part of a wall is higher than what lies on it (plan.seat), so its top may slope
            z1 = S.wall_z1(w)
            top = lambda q: min(z1, P.seat(w, q) or z1)
            n = max(1, round((w.b - w.a) / 0.1))
            high = sum(top(w.a + (w.b - w.a) * (k + 0.5) / n) for k in range(n)) / n
            block += (w.b - w.a) * (high - w.floor + (0.02 if w.floor < 1 else 0))
            for a, b, sill, head, _ in w.openings:
                low = min(top(a), top((a + b) / 2), top(b))
                block -= (b - a) * (min(w.floor + head, low - 0.12) - (w.floor + sill - (0.05 if sill == 0 else 0)))
    row(
        "block_wall",
        block,
        "walls of plan.py: length times height under the roof, less openings (machine room and upstand not in this row)",
        0.03,
        share("block_wall", r"Wall "),
    )
    seen = unary_union(
        [box(r.rect[0], r.rect[2], r.rect[1], r.rect[3]).intersection(box(r.clip[0], r.clip[2], r.clip[1], r.clip[3])) for r in P.ROOFS.values()]
    )
    x0, x1, y0, y1 = P.PORCH[:4]
    g = P.GATE
    stair = (P.STAIR[1] - P.STAIR[0] + 0.14) * (28.30 - (P.STAIR[2] - 0.18))
    roof = seen.area * SLOPE_F + box(x0, y0, x1, y1).difference(seen).area + ((g[1] - g[0]) * (g[3] - g[2]) + stair) * SLOPE_F
    row("roof_sheet", roof, "outlines of the roofs in plan.py, joined, times the slope (where one roof runs under another it is counted once here)", 0.10)
    _, rafters, hips, _ = S.roof_framing()
    timber = sum((r["s1"] - r["s0"]) * SLOPE_F * S.RAFTER[r["size"]][0] * S.RAFTER[r["size"]][1] for r in rafters)
    timber += sum(math.dist(h["p"], h["q"]) * 1.09 * 0.045 * 0.24 for h in hips)
    timber += sum((b - a) * 0.045 * 0.24 for _, a, b in S.upper_joists())
    row(
        "lvl",
        timber,
        "rafters, hips and floor joists of the design (lintels, plates, truss webs not in these two)",
        0.12,
        share("lvl", r"(Rafter|Truss top chord|Hip|Floor joist)"),
    )
    row("batten", roof / S.BATTEN_S, "roof area over the batten spacing of 0.9 m (they stand closer at the edges, so the model has more)", 0.35)
    glass = sum((b - a) * (head - sill) for w in P.WALLS for a, b, sill, head, what in w.openings if what in ("glass", "pane", "servery"))
    row("sliding_glass", glass, "glass openings of plan.py, before the frames' deductions", 0.08)
    end = P.EDGE + 0.244
    runs = [((P.POOL_EDGE, P.GLASS_Y), (P.GATES["pool"][0], P.GLASS_Y)), ((P.GATES["pool"][1], P.GLASS_Y), (P.TURN_X, P.GLASS_Y)),
            ((P.POOL_EDGE, P.GLASS_Y), (P.POOL_EDGE, end)), ((P.TURN_X, P.GLASS_Y), (P.TURN_X, end)), ((0.15, end), (P.WIDE - 0.15, end))]  # fmt: skip
    row(
        "glass_fence", sum(math.dist(a, b) for a, b in runs), "lines of the glass in plan.py (the gaps between panes are no glass, so the model has less)", 0.08
    )
    ground = [
        Polygon([(x, y) for x, y, _ in p["outline"]], [[(x, y) for x, y, _ in h] for h in p["holes"]]).buffer(0)
        for p in model["parts"]
        if p["tag"][:2] == "01" and p["material"] == "Paving" and abs(p["vec"][2]) > 0
    ]
    mine = sum(q for i, tag, n, q in t.rows if i == "paving" and tag.startswith("01"))
    row("paving", unary_union(ground).area, "footprints of the ground paving joined: a second layer over the same ground would show", 0.03, mine)
    lines = drawn_polylines() if polylines is None else polylines
    for item in ("pipe_storm", "pipe_waste", "pipe_water", "pipe_pond", "downpipe", "conduit", "cable", "data_run", "refrigerant"):
        row(item, lines[item], "polylines handed to the pipe and cable drawers", 0.03)
    n12 = bar_mass(12) / 1000
    slabs = sum(shape.area for _, shape, _z in S.slabs()) * 2 * 2 / 0.20 * n12
    row("rebar", slabs, "slabs only: area x 2 layers x 2 ways of N12 at 200, without laps", 0.12, share("rebar", r"bar list: slab"))
    row(
        "rebar",
        6 * sum(t.total[k] for k in ("pile_350", "pile_wall", "pier_stream")) * bar_mass(16) / 1000,
        "piles and piers only: 6 N16 along each one of the model",
        0.05,
        share("rebar", r"bar list: pile N16"),
    )
    return out


def difference(mine, other):
    return (mine - other) / other if other else (0.0 if not mine else 1.0)


def text(t, second, model):
    lines = ["THE STREAM HOUSE: QUANTITIES COUNTED ON THE MODEL", "A first count, not approved for building or for ordering.", ""]
    group = None
    for code, (what, unit, g) in sorted(ITEMS.items(), key=lambda kv: kv[1][2]):
        if not t.total.get(code):
            continue
        if g != group:
            group = g
            lines += ["", g.upper()]
        lines.append(f"  {what:72}{t.total[code]:10.1f} {unit}")
    if t.unknown:
        lines += ["", f"NOT ANSWERED FOR ({len(t.unknown)}). Each needs a rule in quantities.py:"] + [f"  {u}" for u in t.unknown[:60]]
    lines += ["", "SECOND COUNT OF THE LARGE QUANTITIES", f"  {'item':16}{'model':>10}{'other':>10}{'apart':>8}  how the other count works"]
    for item, mine, other, how, tol in second:
        d = difference(mine, other)
        lines.append(f"  {item:16}{mine:10.1f}{other:10.1f}{d:8.1%}  {how}{'' if abs(d) <= tol else '   <-- MORE THAN ' + format(tol, '.0%')}")
    lines += [
        "",
        "Piles are drawn with eight sides: their concrete is counted as the round hole that is drilled (11 % more than the drawn solid).",
        f"{len(model['parts'])} solids and {len(model['instances'])} placed components; {len(t.kept)} of them lie inside another price or are the family's own.",
        f"=> {len(t.unknown)} parts not answered for; {sum(abs(difference(m, o)) > tol for _, m, o, _, tol in second)} second counts further apart than allowed",
    ]
    return "\n".join(lines) + "\n"


def report(model, folder=None, polylines=None):
    t = take(model)
    second = second_counts(t, model, polylines)
    body = text(t, second, model)
    if folder:
        pathlib.Path(folder, "reports").mkdir(parents=True, exist_ok=True)
        pathlib.Path(folder, "reports", "quantities.txt").write_text(body)
    return t, second, body


if __name__ == "__main__":
    model = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(report(model, sys.argv[2] if len(sys.argv) > 2 else None)[2])
