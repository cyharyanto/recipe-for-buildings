#!/usr/bin/env python3
"""A draft for taste: the stream house with a garage for 2 x 2 cars, a music room, a room for movies and games, and both suites upstairs.

    python3 option_e.py FOLDER     the model and what the picture program needs: option-e.json, option-e-places.json, option-e.pickle
    python3 option_e.py FOLDER ask walk     asks a program of this house about the draft: held, whole, through, planting or walk

NOT FINISHED, and not for construction. Nothing here was calculated, and most of home_checks/ was not asked. It changes the data of plan.py while it
runs and then lets house.py build, so that the checked design stays as it is. What the trades drew (gutters, rafters, lamps, pipes) is taken from
result/stream-house.json where nothing changes, and is left out where something does. When the owner agrees, this moves into plan.py and the trades.
"""

import dataclasses
import json
import math
import pathlib
import runpy
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / "skills/design-buildings/scripts")]

import plan as P  # noqa: E402 - its data change before anything else reads them
from shapely.geometry import box  # noqa: E402

A, M, D, U = P.A, P.M, P.D, P.U
W0, W1, W2, E0, E1 = P.W0, P.W1, P.W2, P.E0, P.E1

# ---- levels and lines of the draft
CARS_AT = -0.53  # the floor of the garage: near the land as it lies, and 20 mm above the way indoors behind it, so that a wheel rolls in
V = 2.30  # movies and games, over the laundry and the music room. The rooms behind it lie at the level of the upper room
DOOR_Y, GARAGE_END, GARAGE_X = 6.15, 18.05, 8.10  # the face to the street, the middle of the wall behind, the middle of the wall to reception and court
MUSIC, STEP, NEAR, SUITE_2 = 21.0, 26.655, 28.5, 35.3  # laundry | music; movies | hall; bath 1 | suite 1; hall | suite 2
BATH_2 = 33.5
PORCH_END = 8.39  # so far reaches the low roof over the porch and the gate; behind it the garage is as high as its roof
WING_X = 2.55  # the outer wall upstairs stands further in, because higher parts keep 2.0 m from the boundary with their eaves
BELOW_V, BELOW_U = V - 0.28, U - 0.28  # where walls end that carry an upper floor
STUDIO = (23.3, 25.7)  # a fixed window between the music room and the way indoors, which has glass to the court
WC_X, WC_Y = 9.65, 6.31  # a toilet for visitors under the roof of the porch, beside the garage: the reception keeps its size
SILL_2 = 0.342  # the window of suite 2 begins above the roof of the parents, which lies 0.18 m above that floor: a seat with a view to the sea
BACK_SLOPE = 0.30  # with the slope of the other roofs the wide one at the back would stand higher than 8.5 m above the ground

# ---- small shrubs at the lower end of the pond, along both boundaries, and shade where it was asked for: kind, x, y, height
SHRUBS = [
    *(
        ("beach cabbage", x, y, h)
        for x, y, h in ((19.58, 36.0, 0.7), (19.6, 39.1, 0.75), (19.66, 43.5, 0.7), (19.5, 44.5, 0.8), (19.25, 45.6, 0.9), (18.95, 46.35, 0.8))
    ),
    *(("cordyline", x, y, h) for x, y, h in ((19.68, 38.3, 1.3), (19.68, 40.1, 1.2), (19.62, 45.1, 1.4), (19.6, 46.3, 1.3))),
    *(("beach cabbage", x, y, h) for x, y, h in ((18.5, 48.6, 0.85), (17.85, 48.72, 0.7), (16.35, 48.7, 0.8), (15.65, 48.62, 0.9), (13.95, 48.7, 0.75))),
]
SHADE = [
    *(
        ("tree fern", x, y, h) for x, y, h in ((19.42, 9.3, 2.9), (19.4, 14.2, 2.7), (17.05, 22.35, 2.5), (17.05, 24.6, 2.4), (17.05, 30.95, 2.4))
    ),  # over the stream
    *(("palm", x, y, h) for x, y, h in ((0.36, 43.9, 4.6), (0.38, 45.5, 5.2), (0.36, 47.0, 4.4))),  # north of the pool: slender, no child climbs them
    *(("cordyline", x, y, h) for x, y, h in ((0.45, 44.7, 1.8), (0.42, 46.3, 1.9), (0.45, 47.7, 1.7))),
    *(
        ("native gardenia", x, y, h) for x, y, h in ((0.62, 2.6, 4.2), (11.9, 2.9, 3.9), (9.1, 3.6, 3.7), (11.0, 4.3, 3.2), (15.9, 2.0, 3.6))
    ),  # before the house
]


def change_the_plan():
    O, door, glass, high = P.O, P.door, P.glass, P.high
    middle = P.MID
    rooms = P.ROOMS
    for gone in ("Helper", "Helper's bath", "Laundry, technical"):
        rooms.pop(gone)
    rooms.update(
        {
            "Garage": (W0, GARAGE_X, DOOR_Y, GARAGE_END, CARS_AT),
            "Reception": (GARAGE_X, P.ENTRY, P.FRONT, P.F1, A),
            "WC at the entrance": (GARAGE_X, WC_X, WC_Y, P.FRONT, A),
            "Laundry, technical": (W0, W1, GARAGE_END, MUSIC, M),
            "Music room": (W0, W1, MUSIC, P.WEST2, M),
            "Closed way": (W1, W2, GARAGE_END, P.WEST2, M),
            "Movies and games": (WING_X, W2, GARAGE_END, STEP, V),
            "Hall of the suites": (W1, W2, STEP, SUITE_2, U),
            "Bath 1": (WING_X, W1, STEP, NEAR, U),
            "Suite 1": (WING_X, W1, NEAR, BATH_2, U),
            "Bath 2": (WING_X, W1, BATH_2, SUITE_2, U),
            "Suite 2": (WING_X, W2, SUITE_2, P.BACK, U),
        }
    )
    P.COOL = (*(n for n in P.COOL if n != "Helper"), "Music room", "Movies and games")
    P.WAYS_INSIDE = (*P.WAYS_INSIDE, "Hall of the suites")
    P.EAVES.update({CARS_AT: P.EAVES[A], V: V + P.EAVES[U] - U})

    wall, stone, boards = P.Wall, dict(mat="Stone", t=P.STONE), dict(mat="Boards", t=P.LIGHT)
    cut = lambda w, **k: dataclasses.replace(w, **k)
    kept = []
    for w in P.WALLS:
        line = (w.way, round(w.at, 2), round(w.a, 2), w.floor)
        stays = line in (("x", 9.9, round(P.ENTRY, 2), A), ("x", P.F1, E0, A), ("y", E1, 9.9, A))
        if w.floor == A and not stays:
            continue  # laundry, helper and the old walls of the reception
        if w.floor == M and w.at < W2 - 0.1 and w.way == "y" or w.floor == M and w.way == "x" and w.a < W2 and w.at < P.WEST2:
            continue  # both suites and their baths
        if line == ("x", P.WEST2, W0, M):
            w = cut(w, top=BELOW_V)
        elif line == ("x", P.WEST2, W1, M):
            w = cut(w, top=BELOW_U)
        elif line == ("y", W2, P.F1, M):
            kept.append(
                cut(w, a=GARAGE_END, b=P.WEST2, top=BELOW_V, openings=(glass(19.25, 1.81), door(P.ACROSS, ", back"), glass(23.2, 2.41), glass(25.6, 1.81)))
            )
            w = cut(w, a=P.WEST2, b=28.0, top=BELOW_U, openings=())
        elif w.floor == D and (w.a if w.way == "x" else w.at) < W2 - 0.1 and w.at not in (W0, P.BACK):
            w = cut(w, top=BELOW_U)
        kept.append(w)
    P.WALLS[:] = [
        *kept,
        # the garage
        wall("x", DOOR_Y + 0.1, W0 - 0.1, GARAGE_X + 0.1, CARS_AT, (O(2.45, 7.75, "gate of the garage", 0, 2.35),), **stone, top=2.40),
        *(wall("y", x, DOOR_Y + 0.2, PORCH_END, CARS_AT, (), **stone, top=2.40) for x in (W0, GARAGE_X)),  # under the porch roof
        wall("y", W0, PORCH_END, GARAGE_END, CARS_AT, (high(9.0, 11.4), high(13.0, 15.4), door(17.0)), **stone),  # bicycles leave by the side way
        wall("y", GARAGE_X, PORCH_END, GARAGE_END, CARS_AT, (glass(16.20, 2.17),), **stone),
        wall("x", GARAGE_END, W0, W2 + 0.07, CARS_AT, (door(middle),), **stone, top=BELOW_V),
        wall("x", GARAGE_END, W2 + 0.07, GARAGE_X + 0.1, CARS_AT, (), **stone),
        # the reception, 1.5 m further towards the street under the roof that is there
        wall("x", P.FRONT, GARAGE_X, P.ENTRY, A, (glass(10.93, 2.41), door(8.95, ", other side")), **stone),
        wall("x", WC_Y, GARAGE_X, WC_X + 0.07, A, (O(8.85, 9.45, "high", 1.46, 2.07),), **stone, top=2.40),
        wall("y", WC_X, WC_Y + 0.1, P.FRONT, A, (), **boards, top=2.40),
        wall("y", P.ENTRY, P.FRONT, 9.9, A, (), **stone),
        wall("x", P.F1, GARAGE_X, E0, A, (glass(9.24, 1.81),)),  # no wider than the steps behind it
        # laundry and music room: a wall of block between the drums and everybody else, no window to the neighbour, and daylight over the way indoors
        wall("y", W0, GARAGE_END, P.WEST2, M, (door(18.95, ", back"),), **stone),
        wall("y", W1, GARAGE_END, P.WEST2, M, (door(19.8), door(22.3, ", other side"), O(*STUDIO, "gap", 0.90, 2.10)), **stone, top=BELOW_V),
        wall("x", MUSIC, W0, W1, M, (), **stone, top=BELOW_V),
        # upstairs
        wall("y", WING_X, GARAGE_END - 0.048, STEP - 0.01, V, (high(19.6, 21.2), high(23.0, 24.6)), **boards),
        wall("x", GARAGE_END + 0.02, WING_X - 0.068, W2 + 0.068, V, (), **boards),
        wall("y", W2, GARAGE_END - 0.048, STEP - 0.01, V, (P.louvre(19.0, 20.6), P.louvre(23.2, 25.6)), **boards),
        wall("x", STEP, WING_X, W2, U, (O(middle - 0.46, middle + 0.46, "door, other side, back", V - U, V - U + P.DOOR_HEAD),)),
        wall("y", WING_X, STEP - 0.01, P.BACK, U, (O(27.1, 27.9, "high", 1.65, 2.26), P.louvre(30.0, 32.4), high(34.0, 34.8), P.louvre(36.2, 38.2)), **boards),
        wall(
            "y", W2, STEP, P.KITCHEN, U, (O(27.675, 29.485, "glass", 0, 2.058),), **boards
        ),  # an outer door: glass in its frame, and the half over the landing opens
        wall("y", W1, STEP, SUITE_2, U, (door(27.88), door(29.72, ", other side"))),  # bath 1 from the hall as well, for whoever looks at a film
        wall("x", NEAR, WING_X, W1, U, (door(4.6),)),
        wall("x", BATH_2, WING_X, W1, U, ()),
        wall("x", SUITE_2, WING_X, W2, U, (door(4.6, ", other side, back"), door(middle, ", other side"))),
        wall("y", W2, 37.9, P.BACK, U, (), **boards),
        wall("x", P.BACK, WING_X - 0.07, W2 + 0.07, U, (O(3.238, 5.922, "glass", SILL_2, 2.4),), **boards),  # the roof of the parents lies against its foot
    ]
    P.POSTS[:] = [q for q in P.POSTS if q != (7.7, 8.5)]

    r = P.ROOFS
    r["garage"] = P.Roof((P.GUTTER, 8.35, 9.0, 30.0), P.EAVES[A], (W0, GARAGE_X + 0.1, DOOR_Y, 18.15), (-9, 99, -9, 18.17))
    r["suites"] = dataclasses.replace(r["suites"], walls=(W0, W2, GARAGE_END, P.WEST2))
    r["wing"] = P.Roof((2.0, 7.12, 17.4, 29.6), P.EAVES[V], (WING_X - 0.07, W2 + 0.07, GARAGE_END - 0.05, 33.0))
    r["upper"] = P.Roof((2.0, r["upper"].rect[1], *r["upper"].rect[2:]), P.EAVES[U], (WING_X - 0.07, E0, P.KITCHEN, P.BACK))


slope_of = lambda rect: BACK_SLOPE if rect == P.ROOFS["upper"].rect else P.SLOPE


def roof_under(x, y, floor):
    """plan.roof_under, for roofs that differ in slope"""
    got = [
        (r.eave, r.eave + slope_of(r.rect) * min(x - r.rect[0], r.rect[1] - x, y - r.rect[2], r.rect[3] - y))
        for r in P.ROOFS.values()
        if max(r.rect[0], r.clip[0]) <= x <= min(r.rect[1], r.clip[1]) and max(r.rect[2], r.clip[2]) <= y <= min(r.rect[3], r.clip[3])
    ]
    own = [z for eave, z in got if eave == P.EAVES[floor]]
    return max(own or [z for _, z in got], default=None)


change_the_plan()
P.roof_under = roof_under
P.ROOMS["Helper's bath"] = (-9.0, -9.0, -9.0, -9.0, A)  # house.py asks for its ceiling while it is loaded

import house as H  # noqa: E402 - it reads the plan when it is loaded

del P.ROOMS["Helper's bath"], H.FLAT["Helper's bath"]
import planting  # noqa: E402
import solids  # noqa: E402

bx, plate, prism, put, stand = H.bx, H.plate, H.prism, H.put, H.stand
GROUND, FLOORS, WALLS, OPEN, FRAME, ROOF, FENCES, THINGS, SUN = H.GROUND, H.FLOORS, H.WALLS, H.OPEN, H.FRAME, H.ROOF, H.FENCES, H.THINGS, H.SUN


def teach_the_builder():
    """What house.py has to know of the draft"""
    H.there = lambda trade: trade != "structure"
    H.deep_rafters = H.hips_of = lambda name: H.Polygon()
    planes = H.planes

    def planes_(rect, eave):
        keep, P.SLOPE = P.SLOPE, slope_of(rect)
        try:
            return planes(rect, eave)
        finally:
            P.SLOPE = keep

    H.planes = planes_
    ends = H.open_ends  # a board closes the end of a lower roof at the step of two terraces; the new roofs end elsewhere
    H.open_ends = lambda name: [(a, b, y, y + 0.019) for a, b, y, _ in ends(name) if name == "grandparents" and y < P.CROSS[0]]
    H.OPEN_BESIDE = (
        ("x", 9.9, P.ENTRY, E1, A),
        ("x", P.FRONT + 0.1, GARAGE_X, P.ENTRY, A),
        ("y", P.ENTRY, P.FRONT, 9.9, A),
        ("y", E1, 9.9, P.F1, A),
        ("y", E1, P.F1, P.CROSS[0], M),
        ("y", E1, P.CROSS[1], P.EAST2, M),
        ("x", P.CROSS[0], E0, E1, M),
        ("x", P.CROSS[1], E0, E1, M),
        ("x", P.EAST2, E0, E1, M),
        ("x", P.KITCHEN, W2, E0, U),
        ("x", 37.9, W2, E0, U),
    )
    H.BEAMS = tuple((n, e, P.ENTRY + 0.1 if n == "Beam in front" else x0, *rest) for n, e, x0, *rest in H.BEAMS)
    for name, under in (("Laundry, technical", 1.94), ("Music room", 1.94), ("Closed way", 1.94), ("Movies and games", V + 2.45), ("Second kitchen", 1.35)):
        H.FLAT[name] = (*H.FLAT[name][:4], under) if name in H.FLAT else (W0 + 0.1, W1 - 0.1, MUSIC + 0.1, P.WEST2 - 0.1, under)
    for name in ("Bath 1", "Bath 2", "Suite 1", "Suite 2", "Hall of the suites"):
        H.FLAT[name] = (*H.FLAT[name][:4], U + (2.65 if name.startswith("Hall") else 2.45))  # the steps to the movies need the height
    for name in ("Movies and games", "Suite 1", "Suite 2", "Bath 1", "Bath 2"):  # up to the boards on the walls, and not into them
        (x0, x1, y0, y1, z), wide = H.FLAT[name], name in ("Movies and games", "Suite 2")
        H.FLAT[name] = (x0 + P.LINED, x1 - P.LINED * wide, y0 + P.LINED * (name == "Movies and games"), y1 - P.LINED * (name == "Suite 2"), z)
    head = H.head_of  # the door to the kitchens reaches up to the floor above it, which carries itself there: the leaf of every other door is as high
    H.head_of = lambda w, a, b, high_: 1.50 if (w.way, w.at, w.floor) == ("x", P.WEST2, M) and a > W1 else head(w, a, b, high_)
    between = lambda w: (w.way, w.at, w.floor) == ("y", W2, U) and w.a == P.KITCHEN  # a room on both sides
    H.lined = lambda w: 0 if w.mat != "Boards" or w.floor not in (U, V) else 1 if between(w) else P.inward(w, (w.a + w.b) / 2)
    H.flat_ceilings = lambda: H.FLAT
    slots = H.under_a_higher_roof  # no boards go up from a wall that has a storey on it now
    below = lambda way, line, a, floor: floor < 0 and (a if way == "x" else line) < W2 + 0.2 and (line if way == "x" else a) > GARAGE_END - 0.2
    H.under_a_higher_roof = lambda: [
        q for q in slots() if not below(*q[:3], q[4]) and not (q[4] == CARS_AT and q[2] < PORCH_END) and not (q[4] == A and q[:2] == ("y", WC_X))
    ]
    H.yard = H.below_front_terrace = lambda: None
    # things that lose their place: the draft sets its own below
    gone = ("helper", "Laundry row", "Bench at the door", "Linen cupboard", "Cupboard for brooms", "suite 1", "suite 2", "Sofa of the guests")
    lost = (*(f"{what} {k}" for what in ("Shower", "Toilet", "Basin") for k in (1, 2)), "Armchair", "Car", "Cooling unit, reception")
    fits = lambda name: name not in lost and not any(g in name for g in gone)
    stand_, put_, chairs_ = H.stand, H.put, H.table_with_chairs
    H.stand = lambda name, *a, **k: stand_(name, *a, **k) if fits(name) else None
    H.put = lambda name, comp, x, *a, **k: put_(name, comp, x, *a, **k) if fits(name) and not (name == "Low table" and x < 8) else None
    H.table_with_chairs = lambda name, *a, **k: chairs_(name, *a, **k) if fits(name) else None


def line_the_other_side():
    """The wall between the upper room and the suites has a room on both sides"""
    keep = H.lined
    H.lined = lambda w: -1 if (w.way, w.at, w.floor, w.a) == ("y", W2, U, P.KITCHEN) else 0
    H.inner_lining()
    H.lined = keep


def fix_the_pane_beside_the_landing():
    """The outer door upstairs is twice as wide as the landing behind it. The half towards the street does not open: it has no handle and no latch"""
    moves = lambda b: b["name"].startswith(("handle", "latch"))
    at = lambda q: abs(q["M"][0][3] - W2) < 0.1 and 27.6 < q["M"][1][3] < 27.8 and q["M"][2][3] > U - 0.1
    key, door_ = next((k, q) for k, q in solids.INST.items() if q["name"].startswith("Glass door") and at(q))
    door_["comp"] = solids.define(f"{door_['comp']}, fixed", [b for b in solids.COMP[door_["comp"]]["body"] if not moves(b)])
    H.parts[:] = [p for p in H.parts if not (p.get("inst") == key and any(w in p["name"] for w in ("handle", "latch")))]


def drop(*starts, where=lambda p: True):
    """Takes solids out again that house.py drew for the old plan"""
    H.parts[:] = [p for p in H.parts if not (p["name"].startswith(starts) and where(p))]


def size(p):
    c = [[q[i] + v[i] for i in range(3)] for q in p["outline"] for v in ((0, 0, 0), p["vec"])]
    return [min(q[i] for q in c) for i in range(3)], [max(q[i] for q in c) for i in range(3)]


GOING, STEPS_Y = 0.35, 5.15  # of the steps from the drive to the porch


def ground_and_floors():
    fall = lambda x, y: (CARS_AT - 0.01) * max(0.0, min(1.0, y / DOOR_Y))
    front = [p for p in H.parts if p["name"].startswith("Front garden")]
    soil = H.unary_union([H.Polygon([q[:2] for q in p["outline"]], [[q[:2] for q in h] for h in p["holes"]]) for p in front])
    drop("Front garden", "Drive", "Cover over the rain tank", "Way before the house", "Way beside the home 1", "Step inside", "Step to the court")
    drop("Hand rail in the closed way", "Hand rail to the court", "Floor of the front terrace", "Floor of the suites", "Paving at the foot", "Fin between")
    drive = box(1.25, 0, 8.3, DOOR_Y).union(box(0.15, 4.4, 2.0, DOOR_Y))
    steps = box(8.45, STEPS_Y, 8.3 + 3 * GOING, 6.0)
    porch = box(8.3 + 3 * GOING, 4.9, P.SIDE - 1.75, 6.0)
    kerb = box(8.3, 0.75, 8.45, DOOR_Y)
    plate(
        "Front garden",
        GROUND,
        "Soil",
        soil.union(box(7.9, 0.0, 8.7, 6.0)).difference(H.unary_union([drive, steps, kerb, porch])),
        lambda x, y: 0.05 * y / 8.4 - 0.62,
        0.60,
    )
    hatch = box(4.142, 2.302, 4.758, 2.918)  # over the tank for rain water, which stays below the drive
    plate("Drive", GROUND, "Paving", drive.difference(hatch), lambda x, y: fall(x, y) - 0.5, 0.5)
    for n, mat, area in (("frame", "Steel", hatch.difference(hatch.buffer(-0.012))), ("paving", "Paving", hatch.buffer(-0.012))):
        plate(f"Cover over the rain tank, {n}", GROUND, mat, area, lambda x, y: fall(x, y) - 0.086, 0.086)
    bx("Drain before the garage", GROUND, "Grate", 0.17, 8.28, DOOR_Y - 0.16, DOOR_Y - 0.02, CARS_AT - 0.1, CARS_AT - 0.004)
    plate("Kerb beside the drive", GROUND, "Stone", kerb.difference(box(8, STEPS_Y, 9, 6.0)), -0.7, 0.82)
    first = fall(0, 6.0) + 0.19  # the drive falls beside them, and nowhere is the first step higher than this
    for k in range(3):  # from the drive up to the porch, which is the fourth
        top = first + (0.155 - first) * k / 3
        bx(f"Step from the drive {k + 1}", GROUND, "Paving", 8.3 + GOING * k, 8.3 + GOING * (k + 1), STEPS_Y, 6.0, -0.7, top)
    plate("Way to the porch", GROUND, "Paving", porch, -0.5, 0.655)
    small = box(GARAGE_X + 0.1, WC_Y - 0.1, WC_X + 0.07, P.FRONT)
    plate("Porch", GROUND, "Paving", box(8.2, 6.0, P.ARRIVE - P.GATE_WIDE / 2, P.FRONT).difference(small), lambda x, y: 0.195 - 0.0075 * (12.8 - x) - 0.6, 0.6)
    y0, z0, y1, z1 = DOOR_Y, CARS_AT - 0.05, 17.4, M - 0.05
    plate("Way beside the home 1", GROUND, "Paving", box(0, y0, W0, y1), lambda x, y: z0 + (z1 - z0) * (y - y0) / (y1 - y0) - 0.015 * (W0 - x) - 0.6, 0.6)
    court = [p for p in H.parts if p["name"] == "Court" or p["name"].startswith("Court ") and p["tag"] == GROUND]
    drop("Court", where=lambda p: p["tag"] == GROUND)
    room = box(6.0, 14.0, GARAGE_X + 0.1, GARAGE_END + 0.1)
    for k, p in enumerate(court):
        plate(f"Court{'' if k == 0 else f' {k + 1}'}", GROUND, "Soil", H.Polygon([q[:2] for q in p["outline"]]).difference(room), P.COURT - 0.6, 0.6)
    left = GARAGE_X + 0.12
    for k in range(4):
        z = A - (A - P.COURT - P.PAVED) * (k + 1) / 5
        bx(f"Step to the court {k + 1}", FLOORS, "Paving", left, 10.30, P.F1 + 0.32 * k, P.F1 + 0.32 * (k + 1), P.COURT - 0.3, z)
    # under the eave of the grandparents' roof there is no head room for a step: leaves stand there
    bx("Bed beside the steps to the court", GROUND, "Soil", 10.30, E0 - 0.08, P.F1, P.F1 + 1.28, P.COURT - 0.6, P.COURT)
    bx("Paving at the foot of the steps", GROUND, "Paving", left, E0 - 0.12, P.F1 + 1.28, P.F1 + 2.03, P.COURT - 0.3, P.COURT + P.PAVED)
    H.hand_rail("to the court", 8.45, 0, P.F1 + 0.37, P.F1 + 1.28, A, P.COURT + P.PAVED)
    base = lambda y: P.land(y) - 0.45
    bx("Floor of the front terrace", FLOORS, "Floor", GARAGE_X + 0.1, E1, P.FRONT, P.F1, base(P.F1), A)
    bx("Ceiling of the WC at the entrance", ROOF, "White", GARAGE_X + 0.1, WC_X - 0.07, WC_Y + 0.1, P.FRONT, 2.36, 2.40)
    bx("Floor of the WC at the entrance", FLOORS, "Tile rough", *small.bounds[::2], *small.bounds[1::2], base(P.FRONT), A)
    bx("Floor of the garage", FLOORS, "Concrete", W0, GARAGE_X + 0.1, DOOR_Y, GARAGE_END, base(GARAGE_END), CARS_AT)
    bx("Floor of laundry, music room and way", FLOORS, "Floor", W0, W2, GARAGE_END, P.WEST2, base(P.WEST2), M)
    # upstairs
    bx("Floor of movies and games", FLOORS, "Floor boards", WING_X - 0.07, W2 + 0.07, GARAGE_END - 0.05, STEP + 0.052, V - 0.28, V)
    baths = {n: box(WING_X + 0.07, a + 0.057, W1 - 0.055, b - 0.055) for n, a, b in (("1", STEP, NEAR), ("2", BATH_2, SUITE_2))}
    suites = box(WING_X - 0.07, STEP + 0.057, W2 - 0.077, P.BACK - 0.002).difference(H.unary_union(list(baths.values())))
    plate("Floor of the suites", FLOORS, "Floor boards", suites, U - 0.28, 0.28)
    for n, area in baths.items():
        plate(f"Floor of bath {n} upstairs, tiles", FLOORS, "Tile rough", area, U - 0.28, 0.28)
    bx("Floor at the door from the landing", FLOORS, "Floor boards", W2 - 0.077, W2 + 0.07, STEP + 0.057, P.KITCHEN - 0.077, U - 0.28, U)
    for k in range(2):
        bx(
            f"Step up to the movies {k + 1}",
            FLOORS,
            "Timber light",
            W1 + 0.06,
            W2 - 0.08,
            STEP + 0.057,
            STEP + 0.057 + 0.3 * (2 - k),
            U + (V - U) * k / 3,
            U + (V - U) * (k + 1) / 3,
        )


def outside():
    """And the fixed things of the new rooms"""
    # where the wall behind the garage ends below the roof, beside the new storey
    below = lambda *xs: [(x, roof_under(x, GARAGE_END + 0.05, CARS_AT) - 0.205) for x in xs]
    for n, line in (
        ("left", [(W0 + 0.1, BELOW_V), (WING_X - 0.075, BELOW_V), *below(WING_X - 0.075, W0 + 0.1)]),
        ("right", [(W2 + 0.072, 3.31), (7.0, 3.31), *below(7.0, W2 + 0.072)]),
    ):
        prism("Home", f"Boards beside the new storey, {n}", WALLS, "Boards", [(x, GARAGE_END, z) for x, z in line], (0, 0.08, 0))
    # the fixed window of the music room: two panes of different thickness, far apart, because of the sound
    (y0, y1), z0, z1 = STUDIO, M + 0.90, M + 2.10
    for n, x, t in (("way", W1 + 0.05, 0.012), ("music room", W1 - 0.062, 0.010)):
        bx(f"Window of the music room, pane to the {n}", OPEN, "Glass", x, x + t, y0 + 0.04, y1 - 0.04, z0 + 0.04, z1 - 0.04)
    for n, a, b, c, d in (("foot", y0, y1, z0, z0 + 0.04), ("head", y0, y1, z1 - 0.04, z1), ("left", y0, y0 + 0.04, z0 + 0.04, z1 - 0.04), ("right", y1 - 0.04, y1, z0 + 0.04, z1 - 0.04)):  # fmt: skip
        bx(f"Window of the music room, {n}", OPEN, "Timber", W1 - 0.09, W1 + 0.09, a, b, c, d)
    # a rail at the three steps to the movies
    x, line = W1 + 0.055, [(STEP + 0.09, V + 0.88), (STEP + 0.66, U + 0.90), (27.40, U + 0.90)]  # it ends before the door to bath 1
    prism(
        "Home", "Hand rail to the movies", FENCES, "Timber", [(x + 0.05, y, z) for y, z in [*line, *((y, z - 0.045) for y, z in reversed(line))]], (0.044, 0, 0)
    )
    for k, (y, z) in enumerate(((STEP + 0.15, V + 0.749), (27.36, U + 0.825)), 1):
        bx(f"Hand rail to the movies, bracket {k}", FENCES, "Bronze", x, x + 0.08, y - 0.008, y + 0.008, z - 0.015, z + 0.03)
    # the gate of the garage: boards like the gate to the street, in five leaves that roll up
    x0, x1, z0 = 2.45, 7.75, CARS_AT + 0.02
    for k in range(15):
        bx(f"Gate of the garage, board {k + 1}", OPEN, "Timber", x0 + 0.01, x1 - 0.01, DOOR_Y + 0.10, DOOR_Y + 0.14, z0 + 0.153 * k, z0 + 0.153 * k + 0.145)
    tops = [(x, roof_under(x, PORCH_END, CARS_AT) - 0.205) for x in (GARAGE_X - 0.1, 2.5, W0 + 0.1)]
    gable = [(x, PORCH_END, z) for x, z in ((W0 + 0.1, 2.40), (GARAGE_X - 0.1, 2.40), *tops)]
    prism("Home", "Boards over the gate of the garage", WALLS, "Boards", gable, (0, 0.06, 0))
    for k, x in enumerate((x0, x1 - 0.01), 1):
        bx(f"Gate of the garage, track {k}", OPEN, "Steel", x, x + 0.01, DOOR_Y + 0.08, DOOR_Y + 0.16, CARS_AT, CARS_AT + 2.34)
    drop("Small gable above the second kitchen", "Side of the balcony, left")
    for k, x in enumerate((3.2, 4.1, 5.0, 5.9)):  # a rail of glass before the sea window of suite 2: there is no balcony behind it
        if k < 3:
            bx(
                f"Glass rail before the window of suite 2, {k + 1}",
                FENCES,
                "Glass",
                3.25 + 0.9 * k,
                4.11 + 0.9 * k,
                P.BACK + 0.03,
                P.BACK + 0.042,
                U + SILL_2 - 0.03,
                U + 1.35,
            )
    for z in (SILL_2 - 0.03, 1.35):  # a metre above the sill, because a child climbs on it
        bx(f"Glass rail before the window of suite 2, holder {z}", FENCES, "Dark metal", 3.2, 5.96, P.BACK + 0.0, P.BACK + 0.05, U + z - 0.02, U + z + 0.02)
    # gutters of the new roofs, and the pipes that take the rain down
    g = lambda n, x0_, x1_, y0_, y1_, eave: bx(f"Gutter of the draft {n}", "20 Gutters", "Gutter steel", x0_, x1_, y0_, y1_, eave - 0.09, eave + 0.025)
    w, b, c = P.ROOFS["wing"], P.ROOFS["upper"], P.ROOFS["garage"]
    g("wing, left", w.rect[0] - 0.14, w.rect[0], w.rect[2] - 0.14, 28.1, w.eave)
    g("wing, street", w.rect[0], w.rect[1], w.rect[2] - 0.14, w.rect[2], w.eave)
    g("wing, court", w.rect[1], w.rect[1] + 0.14, w.rect[2] - 0.14, 28.05, w.eave)
    g("back, left", b.rect[0] - 0.14, b.rect[0], 29.6, b.rect[3], b.eave)
    g("back, sea", b.rect[0] - 0.14, 5.95, b.rect[3], b.rect[3] + 0.14, b.eave)
    g("garage, court", c.rect[1], c.rect[1] + 0.14, 15.95, 18.15, c.eave)
    for n, x, y, top, foot in (("1", 2.42, 18.5, V + 2.4, 2.70), ("2", 2.43, 39.0, U + 2.4, 2.0), ("3", 8.42, 17.9, c.eave - 0.09, P.COURT - 0.02)):
        bx(f"Downpipe of the draft {n}", "20 Gutters", "Gutter steel", x - 0.05, x + 0.05, y - 0.05, y + 0.05, foot, top)
    # the panels that lay on the roofs of the suites lie on the new ones
    k, run = 0, 1.134
    for (x0_, x1_, y0_, y1_), eave, slope, side_, rows in (
        (w.rect, w.eave, P.SLOPE, 1, 1),
        (w.rect, w.eave, P.SLOPE, -1, 1),
        (b.rect, b.eave, BACK_SLOPE, 1, 4),
    ):
        wide = run / math.hypot(1, slope)
        plane = (lambda p, _, e=eave, s=slope, a=x0_: e + s * (p - a) + 0.17) if side_ > 0 else (lambda p, _, e=eave, s=slope, a=x1_: e + s * (a - p) + 0.17)
        for row in range(rows):
            far = 0.40 + row * (wide + 0.03)  # from the eave, along the ground
            x = x0_ + far if side_ > 0 else x1_ - far - wide
            y = y0_ + far + wide + 0.15  # the hips leave less room the higher a row lies
            stop = (26.6 if rows == 1 else y1_) - (0.0 if rows == 1 else far + wide + 0.15)
            y = max(y, 29.9) if rows > 1 else y
            while y + 1.762 < stop:
                k += 1
                plate(f"Solar panel of the draft {k}", SUN, "Solar", box(x, y, x + wide, y + 1.762), plane, 0.035)
                for e_ in (0.20, wide - 0.24):
                    rail = lambda p, q, f=plane: f(p, q) - 0.045
                    plate(f"Rail of solar panel {k} of the draft, {e_:.1f}", SUN, "Steel", box(x + e_, y, x + e_ + 0.04, y + 1.762), rail, 0.045)
                y += 1.78
    return k


def rooms_as_lived_in():
    """Simple things, as large as they are: enough to judge the rooms"""
    wood, dark = "Timber light", "Dark metal"
    case = lambda w: H.CASE("Case", w, 0.60, 2.36, wood)
    # reception
    stand("Sofa of the reception", H.sofa(2.3), "left", GARAGE_X + 0.1, 11.0, A)
    put("Low table of the reception", H.table(1.2, 0.45, 0.38), 10.15, 12.15, A, "e")
    for start in (10.9, 12.2):
        stand("Armchair of the reception", H.sofa(0.95, 0.85), "stream", 12.05, start, A)
    # garage: four cars, a bench, bicycles on the wall behind
    wheel = lambda k, x, y: solids.side(
        f"wheel {k}", dark, [(y + 0.32 * math.cos(math.pi * i / 8), 0.32 + 0.32 * math.sin(math.pi * i / 8)) for i in range(16)], x, x + 0.22
    )
    body = solids.side("body", "Car", [(0, 0.35), (0, 0.85), (0.95, 1.0), (1.75, 1.62), (3.6, 1.66), (4.45, 1.05), (4.6, 0.9), (4.6, 0.35)], 0.08, 1.77)
    wheels = [wheel(k, x, y) for k, (x, y) in enumerate(((0.05, 0.85), (1.58, 0.85), (0.05, 3.7), (1.58, 3.7)))]
    car = solids.define("Car, 4.60 x 1.85", [body, H.block("mirrors", dark, -0.05, 1.90, 1.55, 1.72, 0.95, 1.12), *wheels])
    for x in (2.55, 5.25):  # so that each driver gets out between the cars, or before the wall
        for y in (6.55, 12.05):
            put("Car in the garage", car, x, y, CARS_AT)
    stand("Bench of the garage", H.CASE("Row", 1.2, 0.60, 0.90, wood), "sea", GARAGE_END - 0.1, 6.65, CARS_AT)
    ring = [(0.33 * math.cos(math.pi * i / 10), 0.33 * math.sin(math.pi * i / 10)) for i in range(20)]
    tyre = lambda n, cx: solids.solid(
        n, dark, [(cx + p, 0.0, 0.33 + q) for p, q in ring], (0, 0.04, 0), [[(cx + 0.9 * p, 0.0, 0.33 + 0.9 * q) for p, q in ring]]
    )
    bar = lambda n, a, b: solids.solid(
        n, "Bronze green", [(a[0], 0.005, a[1]), (b[0], 0.005, b[1]), (b[0], 0.005, b[1] + 0.035), (a[0], 0.005, a[1] + 0.035)], (0, 0.03, 0)
    )
    bicycle = solids.define("Bicycle", [tyre("wheel 1", 0.34), tyre("wheel 2", 1.36), bar("frame 1", (0.34, 0.33), (0.85, 0.30)), bar("frame 2", (0.62, 0.80), (1.22, 0.84)),
                                        bar("frame 3", (0.85, 0.30), (1.22, 0.80)), bar("frame 4", (0.34, 0.33), (0.62, 0.78)), H.block("saddle", dark, 0.5, 0.74, -0.06, 0.09, 0.90, 0.95),
                                        H.block("bar", dark, 1.16, 1.24, -0.25, 0.29, 1.0, 1.03), H.block("post 1", dark, 0.60, 0.63, 0.0, 0.03, 0.8, 0.9), H.block("post 2", dark, 1.2, 1.23, 0.0, 0.03, 0.84, 1.0)])  # fmt: skip
    for x in (2.13, 3.85):
        put("Bicycle", bicycle, x, 17.62, CARS_AT)
    # laundry and music
    row = [(0.0, 0.24, "doors"), (0.24, 0.84, "dryer"), (0.84, 1.44, "washer"), (1.44, 1.80, "doors"), (1.80, 2.40, "sink")]
    stand("Laundry row", H.CASE("Row", 2.4, 0.60, 0.90, wood, row, "with the machines"), "sea", MUSIC - 0.1, 2.3, M)
    grand = [(0, 0), (1.48, 0), (1.48, 0.75), (1.2, 1.1), (1.0, 1.55), (0.6, 1.75), (0.1, 1.7), (0, 1.5)]
    piano = [solids.solid("case", "Dark glass", [(x, y, 0.66) for x, y in grand], (0, 0, 0.34)), H.block("keys", "White", 0.12, 1.36, -0.16, 0.0, 0.70, 0.74)]
    piano += [
        H.block("shelf of the keys", "Dark glass", 0.0, 1.48, -0.2, 0.0, 0.64, 0.70),
        *(H.block(f"leg {k}", "Dark glass", x, x + 0.09, y, y + 0.09, 0, 0.66) for k, (x, y) in enumerate(((0.08, 0.08), (1.3, 0.08), (0.4, 1.5)))),
    ]
    put("Piano", solids.define("Baby grand, 1.48 x 1.95", piano), 2.35, 22.37, M)
    put("Stool of the piano", H.table(0.6, 0.35, 0.48), 3.1, 21.80, M)
    drums = [
        solids.solid(
            "bass drum", "Boards", [(0.7 + 0.28 * math.cos(math.pi * i / 10), 0.5, 0.28 + 0.28 * math.sin(math.pi * i / 10)) for i in range(20)], (0, 0.42, 0)
        )
    ]
    for n, x, y, r, a, b in (
        ("snare", 0.35, 1.15, 0.18, 0.55, 0.70),
        ("floor tom", 1.15, 1.15, 0.20, 0.25, 0.65),
        ("tom 1", 0.52, 0.72, 0.13, 0.72, 0.92),
        ("tom 2", 0.88, 0.72, 0.15, 0.72, 0.92),
    ):
        drums += [
            solids.drum(n, "Boards", x, y, r, a, b),
            solids.drum(f"{n}, stand", "Steel", x, y, 0.015, 0 if "tom " not in n or n == "floor tom" else 0.48, a),
        ]
    for n, x, y, r, z in (("cymbal 1", 0.15, 0.6, 0.22, 1.15), ("cymbal 2", 1.3, 0.6, 0.25, 1.2)):
        drums += [solids.drum(n, "Bronze", x, y, r, z, z + 0.01), solids.drum(f"{n}, stand", "Steel", x, y, 0.012, 0, z)]
    drums.append(solids.drum("stool", dark, 0.72, 1.55, 0.17, 0, 0.5))
    put("Drums", solids.define("Drums, 1.5 x 1.8", drums), 3.35, 24.35, M)
    # upstairs
    bx("Screen of the movie room, cabinet", THINGS, wood, 3.1, 6.0, GARAGE_END + 0.105, GARAGE_END + 0.49, V, V + 0.75)
    bx("Screen of the movie room", THINGS, "Dark glass", 3.1, 6.0, GARAGE_END + 0.105, GARAGE_END + 0.13, V + 0.75, V + 2.15)
    stand("Sofa of the movie room", H.sofa(3.0), "sea", 22.3, 2.70, V)  # six look at a film, and the table behind them stays free
    for start in (2.70, 4.75):
        stand("Armchair of the movie room", H.sofa(0.95, 0.85), "sea", 20.5, start, V)
    H.table_with_chairs("Table for games", 1.4, 0.9, 4.55, 24.7, V, "y", left=2, stream=2, chairs="Chair at the games")
    bed = H.bed(1.53)
    stand("Bed upstairs, 1", bed, "sea", BATH_2 - 0.055, 3.25, U)
    stand("Wardrobe upstairs, 1", case(1.25), "street", NEAR + 0.055, 2.70, U)
    stand("Bed upstairs, 2", bed, "left", WING_X + 0.07, 36.5, U)
    stand("Wardrobe upstairs, 2", case(1.25), "stream", W2 - 0.082, 37.76, U)
    toilet, basin, shower = (
        H.CASE("Toilet", 0.36, 0.655, 0.42, "White"),
        H.CASE("Basin", 0.6, 0.46, 0.85, "White"),
        H.CASE("Shower", 0.9, 0.9, 0.004, "Tile rough"),
    )
    for n, y0, y1 in (("1", STEP, NEAR), ("2", BATH_2, SUITE_2)):
        for what, comp, back, line, start in (
            ("Shower", shower, "street", y0 + 0.055, 3.45),
            ("Toilet", toilet, "street", y0 + 0.055, 2.75),
            ("Basin", basin, "sea", y1 - 0.055, 2.66),
        ):
            stand(f"{what} upstairs, {n}", comp, back, line, start, U)
        bx(f"Glass beside the shower upstairs, {n}", THINGS, "Glass", 3.42, 3.43, y0 + 0.055, y0 + 0.655, U, U + 2.0)
    stand("Toilet at the entrance", toilet, "street", WC_Y + 0.1, 8.47, A)
    stand("Basin at the entrance", basin, "stream", WC_X - 0.07, 7.25, A)  # beside the pan nobody could stand before it
    holy_family()


def holy_family():
    """A quiet corner beside the window to the sea: a shelf of timber with a picture of the Holy Family, a candle and flowers, and a place to kneel"""
    x0, x1, y = W2 + 0.14, W2 + 0.78, P.BACK - P.STONE
    mid = (x0 + x1) / 2
    bx("Holy Family corner, cabinet for candles and books", THINGS, "Timber light", x0 + 0.02, x1 - 0.02, y - 0.26, y, D, D + 1.05)
    bx("Holy Family corner, shelf", THINGS, "Timber light", x0, x1, y - 0.28, y, D + 1.05, D + 1.09)
    arch = [(mid - 0.20, D + 1.09), (mid + 0.20, D + 1.09), (mid + 0.20, D + 1.52)]
    arch += [(mid + 0.20 * math.cos(math.pi * k / 10), D + 1.52 + 0.20 * math.sin(math.pi * k / 10)) for k in range(1, 10)] + [(mid - 0.20, D + 1.52)]
    prism("Home", "Holy Family corner, board", THINGS, "Timber", [(x, y - 0.03, z) for x, z in arch], (0, 0.03, 0))
    for n, x, h, r, mat in (("Joseph", mid - 0.10, 0.34, 0.045, "Boards"), ("Mary", mid + 0.08, 0.31, 0.045, "Linen"), ("Jesus", mid, 0.19, 0.03, "White")):
        for part, a, b, c in (("robe", 0.0, h * 0.8, r), ("head", h * 0.8, h, r * 0.62)):
            o = [(x + c * math.cos(math.pi * k / 8), y - 0.13 + c * math.sin(math.pi * k / 8), D + 1.09 + a) for k in range(16)]
            prism("Home", f"Holy Family corner, {n}, {part}", THINGS, mat if part == "robe" else "Linen", o, (0, 0, b - a))
    bx("Holy Family corner, candle", THINGS, "White", x0 + 0.04, x0 + 0.09, y - 0.16, y - 0.11, D + 1.09, D + 1.20)
    lamp = box(x0 + 0.02, y - 0.18, x0 + 0.11, y - 0.09)
    plate("Holy Family corner, glass around the candle", THINGS, "Glass", lamp.difference(lamp.buffer(-0.005)), D + 1.09, 0.21)
    for k, x in enumerate((x0, x1 - 0.04), 1):
        bx(f"Holy Family corner, rest for the arms, side {k}", THINGS, "Timber light", x, x + 0.04, y - 0.55, y - 0.45, D, D + 0.72)
    bx("Holy Family corner, rest for the arms", THINGS, "Timber light", x0, x1, y - 0.60, y - 0.42, D + 0.72, D + 0.75)
    bx("Holy Family corner, kneeler", THINGS, "Cushion", x0, x1, y - 0.85, y - 0.55, D, D + 0.14)


def what_the_trades_drew():
    """From the checked design, where nothing changes. In the changed part it would stand in the air or in a wall"""
    old = json.loads((HERE / "result/stream-house.json").read_text(encoding="utf-8"))
    H.MATERIALS.update({k: tuple(v) for k, v in old["materials"].items() if k not in H.MATERIALS})
    tags = [t for t in old["tags"] if t[:2] >= "12"]

    def stays(p, whole=None):
        """whole: the box around a thing of several pieces, which stays as one or goes"""
        (x0, y0, z0), (x1, y1, z1) = whole or size(p)
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if x < 12.45 and 0.9 < y < 15.0 and not (p["tag"][:2] in ("20", "14") and x0 > 8.3 and z0 > 2.5):
            return x > 9 and y < 4  # before the wall to the street
        if x < 8.45 and 15.0 <= y < 18.3 or x0 < 8.3 and x1 < 8.5 and y0 < 18.2 < y1:
            return False
        if x < 6.95 and 18.3 <= y < P.WEST2 + 0.3:
            return p["tag"].startswith("20") and z1 < 2.3
        if x < 7.2 and y >= P.WEST2 and z1 > 1.35 and not (p["tag"].startswith("20") and z1 < 1.6):
            return False  # the old roofs of the parents and of the second kitchen
        if p["tag"][:2] in ("13", "14", "34") and z0 > 3.9 and y > 26:
            return False  # the roof at the back has another slope
        if p["name"].startswith("Curtain") and x < 7.45 and y > 38.5 and z1 < 1.5:
            return False  # it hung where the Holy Family corner is now
        if p["tag"].startswith("20") and z0 > 2.6 and x0 < 6.2 and y > 20:
            return False
        if 6.5 < x < 7.3 and 18.3 <= y < 20.5 and z0 > M - 0.5:
            return False  # around a door of glass that moves
        return True

    for name in ("Basin above", "Toilet above"):  # finish.py sets them before their tiles
        drop(name)
        del solids.INST[f"Home|{name}"]
    lined_roofs = ("Ceiling grandparents", "Ceiling water")  # below rafters that did not change
    drop(*lined_roofs)
    H.parts += [p for p in old["parts"] if p["name"].startswith(lined_roofs)]
    here = {p["name"] for p in H.parts} | {p["inst"].split("|", 1)[1] for p in H.parts if p.get("inst")}
    there = [p for p in old["parts"] if p["tag"] in tags or p["tag"] == THINGS and p["name"] not in here]  # a trade sets small things as well
    pieces = {}
    for p in there:
        pieces.setdefault(p.get("inst"), []).append(size(p))
    whole = {k: ([min(a[i] for a, _ in q) for i in range(3)], [max(b[i] for _, b in q) for i in range(3)]) for k, q in pieces.items() if k}
    used = set()
    for p in there:
        if "DB-S" not in p["name"] and stays(p, whole.get(p.get("inst"))) and p.get("inst") not in solids.INST:
            used.add(p.get("inst"))
            p = dict(p)
            if p["name"] == "Curtain rail 11":  # it ends at the window, so that no curtain reaches the candle
                p["outline"] = [[max(q[0], 7.44), *q[1:]] for q in p["outline"]]
            H.parts.append(p)
    things = [q for q in old["instances"] if f"{q['group']}|{q['name']}" in used]
    kinds = {q["comp"] for q in things}
    return tags, [q for q in old["components"] if q["name"] in kinds - set(solids.COMP)], things


def build():
    teach_the_builder()
    H.names.check()
    H.ground(), H.floors(), H.walls(), H.frame()
    line_the_other_side()
    fix_the_pane_beside_the_landing()
    ground_and_floors()
    north = H.roofs()
    (
        H.water(),
        H.fences(),
        H.upper_rails(),
        H.before_the_parents(),
        H.shower_outside(),
        H.ramp_rail(),
        H.things(),
        H.wing("adults"),
        H.machines(),
        H.pond_room_ways(),
    )
    drop(
        "Rail of the landing, left",  # the door to the new wing is there
        "Access door to the manifold",
        "Post of the balcony 6.72",
        "Shoe, post of the balcony 6.72",
        "Fin between",
        "Heat pump for hot water, front",
        "Heat pump for hot water, base",
        "Posts of the porch",
    )
    drop("Post of the porch", "Shoe, post of the porch", where=lambda p: size(p)[0][0] < 10.5)
    drop("Beam of the porch roof")
    bx("Beam of the porch roof", FRAME, "Timber", WC_X + 0.07, 12.65, 6.21, 6.275, 2.28, 2.406)  # from the wall of the toilet to its post
    drop("Ceiling fan, helper", "Ceiling fan, suite")
    post = next(p for p in H.parts if p["name"] == "Post of the balcony 10.85")  # the roof over it lies flatter now
    post["vec"] = [0, 0, roof_under(10.92, 39.38, U) - 0.25 - post["outline"][0][2]]
    north += outside()
    rooms_as_lived_in()
    H.clear_bars()
    return *what_the_trades_drew(), north


given = planting.plants


def out_of_place(model, plants):
    """Those that stand in no soil and in no lawn, and high ones below a roof"""
    soil, roofs, _ = planting.soil_of(model)
    soft = H.unary_union(
        [planting.flat(p) for p in model["parts"] if p["material"] == "Grass" or p["name"].startswith(("Trail, gravel", "Bed beside the trail"))]
    )
    fits = lambda at, high: (soil.contains(at) or soft.contains(at)) and not (high > 1.3 and roofs.contains(at))
    return [f"{kind} at {x}, {y} stands in no soil, or below a roof" for kind, x, y, high, _ in plants if not fits(planting.Point(x, y), high)]


def plants_of_the_draft(model, seed=5):
    """Those of planting.py, and the ones that were asked for"""
    more = [(kind, x, y, high, round(1.7 * n % 6.28, 2)) for n, (kind, x, y, high) in enumerate([*SHRUBS, *SHADE])]
    if wrong := out_of_place(model, more):
        raise SystemExit("option_e.py: choose another place.\n" + "\n".join(wrong))
    there = [q for q in given(model, seed) if not any(q[3] > 0.3 and math.hypot(q[1] - x, q[2] - y) < 0.35 for _, x, y, *_ in more)]
    under = planting.through_the_bridge(there)  # other beds, other places: what would grow through its boards is not planted
    return [*(q for q in there if (q[0], q[1], q[2]) not in under), *more]


planting.plants = plants_of_the_draft


# ---- what the owner wants now: the brief of the home, with what the changed wishes add to it and change in it
WISHES = HERE / "option-e"


def brief_of_the_draft():
    """The brief as the tools of the recipe read it. What nobody changed has its one home in brief.json"""
    told, new = (json.loads((folder / name).read_text(encoding="utf-8")) for folder, name in ((HERE, "brief.json"), (WISHES, "wishes.json")))
    for line in (*told["wishes"], *told["decided"]):
        if line["id"] in new["changed"]:
            change = new["changed"].pop(line["id"])
            line["understood"] = change["understood"]
            line["said"] += f" Later: {change['confirmed']}" if "confirmed" in change else ""
    if new["changed"]:
        raise SystemExit(f"option-e/wishes.json changes {', '.join(new['changed'])}, and brief.json has no such line")
    return {
        "aim": new["aim"],
        "people": told["people"],
        "wishes": [*new["wishes"], *told["wishes"]],
        "decided": [*new["decided"], *told["decided"]],
        "proposed": new["proposed"],
        "advice": new["advice"],
    }


# ---- what the walk has to know: where one stands in the new rooms, and that one walks upstairs in the new wing as well
GONE = ("Room for the machines", "Lines for the washing", "Machines for cooling", "Bed of the helper", "Bath of the helper", "Side way, at the door of suite 1")
NEW_PLACES = {
    "Sofa of the guests": (9.5, 12.1),
    "WC at the entrance": (8.65, 7.8),
    "Laundry": (3.6, 19.7),
    "Driver's door, car 1": (4.82, 8.6),
    "Driver's door, car 2": (7.55, 8.6),
    "Driver's door, car 3": (4.82, 14.1),
    "Driver's door, car 4": (7.55, 14.1),
    "Bicycles": (3.2, 17.0),
    "Music room": (4.7, 23.3),
    "Holy Family corner": (7.1, 38.0),
    "Side way, at the door of the laundry": (1.0, 18.95),
}
NEW_ABOVE = {
    "Movies": (4.2, 20.95),
    "Table for games": (6.1, 25.6),
    "Suite 1": (3.6, 30.6),
    "Bath 1": (4.4, 27.9),
    "Suite 2": (5.3, 36.3),
    "Bath 2": (3.9, 34.85),
}
NEW_WAYS = [
    ("Driver's door, car 1", "Second kitchen", "with the shopping"),
    ("Driver's door, car 4", "Kitchen", "with the shopping"),
    ("Driver's door, car 1", "Front door", "to meet somebody"),
    ("Driver's door, car 3", "Court with the tree", "a day with guests"),
    ("Front door", "Music room", "friends come to play"),
    ("Front door", "Movies", "friends come for a film"),
    ("Movies", "Bath 1", "during a film"),
    ("Sofa of the guests", "WC at the entrance", "a visitor"),
    ("Bicycles", "Side way, at the door of the laundry", "with a bicycle, past the cars"),
    ("Suite 1", "Bath 1", "at night"),
    ("Suite 2", "Bath 2", "at night"),
    ("Suite 2", "Dining table", "joins the family"),
    ("Bed of the grandparents", "Holy Family corner", "to pray"),
    ("Side way, at the door of the laundry", "Swimming pool", "who keeps the pool"),
]
UPPER_PRIVATE = ("Suite 1", "Bath 1", "Suite 2", "Bath 2")


def load(program, name=None):
    """One of the programs of this house, told about the draft where it knows the house by name"""
    source = (HERE / f"{program}.py").read_text(encoding="utf-8")
    if program == "walk":
        for old, new in (
            ("(ground < np.where(zone, 2.2, 1.3))", "(ground < np.where(zone, 2.6, 1.3))"),
            ("    good = (above - ground >= tall)", "    zone |= upper & in_the_wing(where_x, where_y)\n    good = (above - ground >= tall)"),
            ("(abs(z1 - P.U) < 0.03)", "((abs(z1 - P.U) < 0.03) | (abs(z1 - 2.30) < 0.03))"),
            ('    "Gate for cars",\n', '    "Gate for cars",\n    "Gate of the garage, board",\n'),
            ("DATA = NAMES = LOOKS = None\n", "DATA = NAMES = LOOKS = None\nteach(globals())\n"),
        ):
            assert source.count(old) == 1, old
            source = source.replace(old, new)
    if program == "planting":  # it asks about its own plants, so it gets those of the draft
        old = 'if __name__ == "__main__":'
        assert source.count(old) == 1, old
        source = source.replace(old, "plants = plants_of_the_draft\n" + old)
    module = type(sys)(name or f"{program}_of_the_draft")
    module.__file__ = str(HERE / f"{program}.py")
    module.in_the_wing = lambda x, y: (x > WING_X) & (x < W2 + 0.05) & (y > GARAGE_END) & (y < P.BACK)
    module.teach, module.plants_of_the_draft = teach_the_walk, plants_of_the_draft
    sys.modules[module.__name__] = module
    exec(compile(source, module.__file__, "exec"), module.__dict__)  # noqa: S102 - a program of this folder
    return module.__dict__


def ask(program, file, *more):
    """Runs one of the programs of this house for the draft, with its own report"""
    sys.argv = [f"{program}.py", str(file), *more]
    load(program, "__main__")


def teach_the_walk(walk):
    places = walk["PLACES"]
    for name in GONE:
        places.pop(name)
    places.update(NEW_PLACES | NEW_ABOVE)
    walk["ABOVE"] = (*walk["ABOVE"], *NEW_ABOVE)
    old = [w for w in walk["FROM_TO"] if w[0] in places and w[1] in places and not {w[0], w[1]} & {"Suite 1", "Suite 2", "Driver's door, car 1", "Bath 1"}]
    walk["FROM_TO"][:] = [*old, *NEW_WAYS]
    walk["AT_HOME"] = (
        "Sofa of the guests",
        "Family sofa",
        "Kitchen",
        "Laundry",
        "Music room",
        "Driver's door, car 1",
        "Bed of the parents",
        "Bed of the grandparents",
    )
    walk["OUTSIDE"] = ("Terrace", "Trail beside the pond", "Resting place at the stream", "Side way, at the door of the laundry")
    below = [n for n in walk["PRIVATE"] if n in P.ROOMS and n not in UPPER_PRIVATE]
    cell, np = walk["cell"], walk["np"]

    def room_at(at):
        hits = [n for n, (x0, x1, y0, y1, _) in P.ROOMS.items() if x0 <= at[0] <= x1 and y0 <= at[1] <= y1]
        up = [n for n in hits if P.ROOMS[n][4] > 1]
        return (up if at in NEW_ABOVE.values() else [n for n in hits if n not in up] or up or [None])[0]

    def closed_rooms(*open_):
        shut = np.zeros((walk["NX"], walk["NY"]), bool)
        keep = {r for o in open_ for r in (o, walk["SUITE"].get(o))}
        upstairs = walk["NAMES"] is not None and walk["LOOKS"] is walk["NAMES"][1]
        for name in (*below, *(UPPER_PRIVATE if upstairs else ())):
            x0, x1, y0, y1, floor = P.ROOMS[name]
            if name in keep or upstairs and floor < 1 and x1 <= W2 and y0 > GARAGE_END - 1:
                continue
            shut[cell(x0 + 0.1, 0)[0] : cell(x1 - 0.1, 0)[0], cell(0, y0 + 0.1)[1] : cell(0, y1 - 0.1)[1]] = True
        return shut

    walk["room_at"], walk["closed_rooms"] = room_at, closed_rooms


def main():
    out = pathlib.Path(sys.argv[1]).resolve()
    if sys.argv[2:3] == ["ask"]:
        return ask(sys.argv[3], out / "option-e.json", *sys.argv[4:])
    out.mkdir(parents=True, exist_ok=True)
    tags, kinds, things, panels = build()
    tags = [GROUND, FLOORS, WALLS, OPEN, FRAME, ROOF, H.WATER, FENCES, THINGS, SUN, H.PIPES, *tags]
    used = {p["material"] for p in H.parts}
    file = out / "option-e.json"
    solids.write(
        file,
        dict(
            note="Option E, a draft for taste. NOT CHECKED. Not for construction.",
            parts=H.parts,
            components=[*solids.COMP.values(), *kinds],
            instances=[*solids.INST.values(), *things],  # the picture program sets its chairs and beds by them
            tags=tags,
            materials={k: v for k, v in H.MATERIALS.items() if k in used},
            scenes=[dict(name="From the street", tags=tags, eye=(10, -30, 24), target=(10, 22, 0), ortho=0)],
        ),
    )
    print(len(H.parts), "solids,", panels, "solar panels. NOT CHECKED")
    sys.argv = ["places.py", str(out / "option-e-places.json"), str(file), str(out / "option-e.pickle")]
    runpy.run_path(str(HERE / "places.py"))


if __name__ == "__main__":
    main()
