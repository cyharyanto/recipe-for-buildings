#!/usr/bin/env python3
"""The home as solids: python3 house.py MODEL.json [UNITS.json]

Both halves come from the same lines, turned over at the border. What stands there only today, and what only after the split, lies on two layers
of its own, so that each configuration can be looked at and tested by itself.
"""

import functools
import json
import math
import sys

import furnish
import layers as ly
import plan
import services
import solids
import things
import units
from units import define
from levels import BACK, BALCONY, COL, DEPTH, EDGE, F1, F2, FINISH, FRONT, IN, LINES, OUT, ROOF, ROWS, SLAB1, SLAB2, STAIR, WIDTH, x_of
from plan import CEIL1, CEIL2, CEIL_BATH, CEIL_KITCHEN, ENTRY, HATCHES, HOOD, ROOM, SHUT, T, WALLS
from project import NOTE, REVISION
from shapely.geometry import Polygon, box as rect
from shapely.ops import unary_union
from shapes import bx, cut_by, flat, tilted, upright, wall, wedge
from solids import COMP, INST, block, box, frame_to, parts, place, prism
import frame as fr
from bars import STUB

HALVES = "LR"
TERRACE, YARD = 13.90, 0.10  # the covered strip behind the house, and the garden beyond it
PORCH = F1 - 0.02
WAY, FIRM = 1.02, 3.42  # from here to here the ground before the house is firm and closed: the way in, and beside the car
CHANNEL = (0.13, 0.33)  # the grated channel at the street, behind the rails of the gate
LEVEL_FROM = 3.0  # the ground before the house rises to here, then it is level with the porch

MATERIALS = {
    "Concrete": (190, 190, 186, 1),
    "Wall": (244, 241, 234, 1),
    "Partition": (240, 236, 228, 1),
    "Tile": (214, 206, 192, 1),
    "Tile rough": (176, 172, 164, 1),
    "Ceiling": (250, 250, 248, 1),
    "Roof": (120, 126, 130, 1),
    "Insulation": (232, 208, 120, 1),
    "Timber": (170, 124, 82, 1),
    "Timber light": (205, 170, 128, 1),
    "Steel": (150, 154, 158, 1),
    "Dark metal": (60, 62, 66, 1),
    "White": (248, 248, 246, 1),
    "Fabric": (226, 220, 208, 1),
    "Sofa": (150, 168, 146, 1),
    "Glass": (168, 206, 214, 0.35),
    "Stone": (92, 92, 94, 1),
    "Plastic": (92, 128, 160, 1),
    "Tank": (170, 166, 158, 1),
    "Soft joint": (226, 221, 211, 1),
    "Wall, timber boards": (186, 142, 98, 1),
    "Concrete painted": (240, 236, 228, 1),
    "Plant": (88, 130, 78, 1),
    "Paving": (182, 178, 170, 1),
    "Gravel": (158, 150, 138, 1),
    "Grass": (128, 156, 98, 1),
    "Neighbour": (222, 220, 216, 1),
    "Solar": (34, 44, 78, 1),
    "Gas blue": (58, 112, 176, 1),
    "Panel": (210, 188, 158, 1),
    "Pipe cold": (40, 110, 200, 1),
    "Pipe hot": (206, 60, 44, 1),
    "Pipe main": (20, 70, 140, 1),
    "Pipe waste": (120, 84, 54, 1),
    "Pipe rain": (70, 160, 170, 1),
    "Pipe gas": (226, 186, 40, 1),
    "Pipe refrigerant": (190, 120, 70, 1),
    "Pipe condensate": (140, 190, 220, 1),
    "Pipe garden": (70, 150, 90, 1),
    "Sleeve": (110, 110, 116, 1),
    "Duct": (176, 180, 184, 1),
    "Cable": (230, 140, 40, 1),
    "Data cable": (120, 80, 180, 1),
    "Switch": (250, 250, 250, 1),
    "Screen": (96, 98, 100, 0.25),
    "Glass frosted": (222, 232, 234, 0.85),
    "Light": (255, 236, 170, 1),
    "Red": (200, 40, 32, 1),
}
PARTITIONS = (
    "Dinding KM",
    "Dinding KM belakang",
    "Dinding kamar bawah",
    "Dinding dapur",
    "Dinding kamar depan",
    "Dinding ruang cuci",
    "Dinding cuci",
    "Dinding KM atas",
    "Dinding kamar belakang",
)
BOARDED = ("Dinding masuk", "Dinding samping teras")  # where one comes home: boards of wood look over the plaster
columns = lambda grow=0.0: unary_union(
    [rect(u - COL / 2 - grow, y - COL / 2 - grow, u + COL / 2 + grow, y + COL / 2 + grow) for u in LINES.values() for y in ROWS.values()]
)
opening = rect(STAIR[0], STAIR[1] - 0.05, OUT - 0.35, STAIR[2])  # in the floor, between the beams


def sheet_at(y):
    """Underside of the roof sheet: it falls to the street."""
    return ROOF + 0.22 + fr.ROOF_RISE * (y - FRONT)


def structure(h):
    for l, u in LINES.items():
        for r, y in ROWS.items():
            bx(h, f"Kolom {l}{r}", ly.FRAME, "Concrete painted", u - COL / 2, u + COL / 2, y - COL / 2, y + COL / 2, SLAB1, ROOF + STUB)
    A, B = LINES["A"], LINES["B"]
    cut = columns()
    for k, top, names in (("B", SLAB2, "Balok lt 2"), ("R", ROOF, "Balok atap")):
        b, d, _ = fr.SECTIONS[k]
        z0, z1 = top - d, top - (fr.SLAB if k == "B" else 0)
        for r, y in ROWS.items():
            bx(h, f"{names} as {r}", ly.FRAME, "Concrete painted", A + COL / 2, B - COL / 2, y - b / 2, y + b / 2, z0, z1)
        for l, u in LINES.items():
            for a, c in ((1, 2), (2, 3)):
                bx(h, f"{names} as {l} {a}-{c}", ly.FRAME, "Concrete painted", u - b / 2, u + b / 2, ROWS[a] + COL / 2, ROWS[c] - COL / 2, z0, z1)
    b, d, _ = fr.SECTIONS["A"]
    w = fr.SECTIONS["B"][0] / 2
    bx(h, "Balok anak BA1", ly.FRAME, "Concrete", A + w, B - w, EDGE - b / 2, EDGE + b / 2, SLAB2 - d, SLAB2 - fr.SLAB)
    bx(h, "Balok anak BA2", ly.FRAME, "Concrete", STAIR[0] - 0.25, STAIR[0], ROWS[2] + w, EDGE - b / 2, SLAB2 - d, SLAB2 - fr.SLAB)
    holes = unary_union([opening, cut, *(rect(*q) for q in services.HOLES_FLOOR.values())])
    flat(
        h,
        "Pelat lantai 2",
        ly.FRAME,
        "Concrete",
        unary_union([rect(IN, FRONT, OUT, BACK), rect(IN, BALCONY, OUT, FRONT)]).difference(holes),
        SLAB2 - fr.SLAB,
        SLAB2,
    )
    (u0, u1), (y0, y1) = (fr.EDGE_OF_RAFT[0], 6 - fr.EDGE_OF_RAFT[0]), (FRONT - fr.EDGE_OF_RAFT[1], BACK + fr.EDGE_OF_RAFT[1])
    pits = unary_union([rect(*q) for q in services.HOLES_RAFT.values()])
    flat(h, "Pelat rakit", ly.FRAME, "Concrete", rect(u0, y0, u1, y1).difference(pits), SLAB1 - fr.RAFT, SLAB1)
    ribs = unary_union(
        [rect(u - fr.RIB[0] / 2, y0, u + fr.RIB[0] / 2, y1) for u in LINES.values()]
        + [rect(u0, y - fr.RIB[0] / 2, u1, y + fr.RIB[0] / 2) for y in (*ROWS.values(), *fr.RIBS)]
    )
    flat(h, "Rusuk rakit", ly.FRAME, "Concrete", ribs.intersection(rect(u0, y0, u1, y1)).difference(pits), SLAB1 - fr.RIB[1], SLAB1 - fr.RAFT)


def frame_boxes():
    """Columns and beams as u0, u1, y0, y1, z0, z1"""
    half = COL / 2
    out = [(u - half, u + half, y - half, y + half, SLAB1, ROOF + STUB) for u in LINES.values() for y in ROWS.values()]
    for k, top in (("B", SLAB2), ("R", ROOF)):
        w, d, _ = fr.SECTIONS[k]
        out += [(LINES["A"], LINES["B"], y - w / 2, y + w / 2, top - d, top) for y in ROWS.values()]
        out += [(u - w / 2, u + w / 2, ROWS[1], ROWS[3], top - d, top) for u in LINES.values()]
    w, d, _ = fr.SECTIONS["A"]
    return [*out, (LINES["A"], LINES["B"], EDGE - w / 2, EDGE + w / 2, SLAB2 - d, SLAB2), (STAIR[0] - 0.25, STAIR[0], ROWS[2], EDGE, SLAB2 - d, SLAB2)]


box_of = lambda w: (*w.span, *w.at, *w.z) if w.along == "u" else (*w.at, *w.span, *w.z)
from_above = lambda walls: [rect(q[0], q[2], q[1], q[3]) for q in map(box_of, walls)]


def shell(h):
    bodies = frame_boxes()
    for i, w in enumerate(WALLS):
        low = w.z[0] < 1
        wall(
            h,
            w,
            F1 if low else F2,
            ly.WALLS,
            "Partition" if w.name in PARTITIONS else "Wall, timber boards" if w.name in BOARDED else "Wall",
            bodies=bodies,
            walls=[box_of(v) for v in WALLS[:i]],
        )
    # 20 mm stay open below the beams, so that the frame can move in an earthquake. A soft joint closes them against wind, rain and insects
    for w in WALLS:
        if w.z in (plan.LOW, plan.HIGH, (SLAB1, SLAB2 - 0.42)):
            a, b = w.span
            line = rect(a, w.at[0] + 0.015, b, w.at[1] - 0.015) if w.along == "u" else rect(w.at[0] + 0.015, a, w.at[1] - 0.015, b)
            gaps = [rect(o.a, 0, o.b, 20) if w.along == "u" else rect(-1, o.a, 7, o.b) for o in w.openings if o.z1 > 5]
            z = w.z[1]
            at = lambda q: rect(q[0], q[2], q[1], q[3])
            beams = unary_union([at(q).buffer(1e-4, join_style="mitre") for q in bodies if q[4] < z + 0.03 and q[5] > z])
            others = [at(box_of(v)).difference(beams) for v in WALLS if v is not w and v.z[0] < z + 0.019 and v.z[1] > z + 0.001]
            flat(
                h,
                f"Sela lentur {w.name}",
                ly.WALLS,
                "Soft joint",
                line.difference(unary_union([columns(), *gaps, *others, *(at(q) for q in bodies if q[4] < z + 0.019 and q[5] > z + 0.001)])),
                z,
                z + 0.02,
            )
    # what closes the openings between the halves later
    for key, name, z in (
        ("front", "Penutup bukaan depan", (F1, plan.LOW[1])),
        ("back", "Penutup bukaan belakang", (F1, plan.LOW[1])),
        ("upper", "Penutup bukaan atas", (F2, F2 + 2.1)),
    ):
        a, b = SHUT[key]
        upright(h, name, ly.AFTER, "Wall", rect(a, z[0], b, z[1]), "y", (IN, IN + T))

    # floors, each up to the walls, and columns left out
    def sills(floor):
        """Where a door stands, the floor runs on through the wall."""
        doors = [(w, o) for w in WALLS for o in w.openings if o.z0 == 0 and o.kind != "duct" and (w.z[0] < 1) == (floor == F1)]
        return unary_union([rect(o.a, w.at[0], o.b, w.at[1]) if w.along == "u" else rect(w.at[0], o.a, w.at[1], o.b) for w, o in doors])

    for floor, name in ((F1, "Lantai bawah"), (F2, "Lantai atas")):
        rooms = [r for r in plan.ROOMS if r.floor == floor and r.id != "upper bay"]
        falls = lambda r: r.use == "bath" or r.id == "wash"
        dry = unary_union([rect(a, c, b, d) for r in rooms if not falls(r) for a, b, c, d in r.parts] + [sills(floor)]).difference(columns())
        wet = unary_union([rect(a, c, b, d) for r in rooms if falls(r) for a, b, c, d in r.parts]).difference(columns())
        drains = unary_union([rect(*q) for q in services.DRAINS[floor]])
        flat(h, name, ly.FLOOR, "Tile", dry.difference(wet).difference(drains), floor - FINISH, floor)
    # the floors of the baths fall 1:100 from the door to the drain, and from the far wall back to it
    for name, floor, (door, far), (d0, d1), (y0, y1), notch in (
        ("Lantai bawah KM", F1, (3.30, OUT - T), (5.315, 5.405), (HOOD + T, 7.22), (LINES["B"] - COL / 2, ROWS[2] - COL / 2, 7.22)),
        ("Lantai atas KM", F2, (2.35, IN + T), (1.105, 1.015), (10.55, BACK - T), (LINES["A"] + COL / 2, ROWS[3] - COL / 2, BACK - T)),
    ):
        low, base = floor - 0.004 - abs(door - d0) / 100, floor - FINISH
        wedge(h, name + " miring dari pintu", ly.FLOOR, "Tile rough", door, d0, floor - 0.004, low, base, y0, y1)
        for i, (a, b, u) in enumerate(((y0, notch[1], far), (notch[1], y1, notch[0])), 1):
            wedge(h, f"{name} miring dari dinding {i}", ly.FLOOR, "Tile rough", u, d1, low + abs(u - d1) / 100, low, base, a, b)
        q = services.DRAINS[floor][0]
        for i, (a, b) in enumerate(((y0, q[1]), (q[3], y1)), 1):
            bx(h, f"{name} jalur saringan {i}", ly.FLOOR, "Tile rough", min(d0, d1), max(d0, d1), a, b, base, low)
    a, b, y0, y1 = ROOM["wash"].parts[0]
    d = services.DRAINS[F2][1]
    low = F2 - 0.014
    tilted(
        h,
        "Lantai cuci miring dari selasar",
        ly.FLOOR,
        "Tile rough",
        rect(a, y0, b, d[1]),
        lambda y: F2 - 0.004 - (F2 - 0.004 - low) * (y - y0) / (d[1] - y0) - 0.034,
        0.034,
    )
    tilted(h, "Lantai cuci miring dari dinding", ly.FLOOR, "Tile rough", rect(a, d[3], b, y1), lambda y: low + (y - d[3]) / 100 - 0.034, 0.034)
    for i, (p, q) in enumerate(((a, d[0]), (d[2], b)), 1):
        bx(h, f"Lantai cuci jalur saringan {i}", ly.FLOOR, "Tile rough", p, q, d[1], d[3], F2 - FINISH, low)
    # ceilings, with a way through each where something above has to be reached
    ways = lambda z: unary_union([rect(u - w / 2, y - e / 2, u + w / 2, y + e / 2) for _, _, (u, y), (w, e), at in HATCHES if at == z])
    inside = lambda floor, wanted: unary_union([rect(a, c, b, d) for r in plan.ROOMS if r.floor == floor and wanted(r) for a, b, c, d in r.parts]).difference(
        columns()
    )
    flat(h, "Plafon bawah", ly.CEIL, "Ceiling", inside(F1, lambda r: r.use == "living"), CEIL1, CEIL1 + 0.012)
    flat(
        h,
        "Plafon dapur dan kamar",
        ly.CEIL,
        "Ceiling",
        inside(F1, lambda r: r.id in ("kitchen", "bedroom")).difference(ways(CEIL_KITCHEN)),
        CEIL_KITCHEN,
        CEIL_KITCHEN + 0.012,
    )
    flat(h, "Plafon KM bawah", ly.CEIL, "Ceiling", inside(F1, lambda r: r.id == "bath").difference(ways(CEIL_BATH)), CEIL_BATH, CEIL_BATH + 0.012)
    # where a ceiling ends at the open space over the stair, a board closes what lies above it
    z1 = SLAB2 - fr.SECTIONS["A"][1]
    bx(h, "Lis tepi plafon 1", ly.CEIL, "Ceiling", STAIR[0], STAIR[0] + 0.012, 7.34, 9.28, CEIL1, z1)
    bx(h, "Lis tepi plafon 2", ly.CEIL, "Ceiling", STAIR[0], 3.20, 7.321, 7.333, CEIL1, SLAB2 - fr.SECTIONS["B"][1] + 0.05)
    bx(h, "Lis tepi plafon 3", ly.CEIL, "Ceiling", STAIR[0] + 0.012, 2.65, 9.266, 9.278, CEIL1, z1)
    sky = rect(SKY[0], SKY[2], SKY[1], SKY[3])
    flat(
        h,
        "Plafon atas",
        ly.CEIL,
        "Ceiling",
        unary_union([rect(IN + T, FRONT + T, OUT - T, BACK - T)]).difference(
            unary_union([sky.buffer(0.02, join_style="mitre"), columns(), ways(CEIL2), *from_above(w for w in WALLS if w.z[1] > CEIL2)])
        ),
        CEIL2,
        CEIL2 + 0.012,
    )
    beams = unary_union([rect(IN, y - 0.13, OUT, y + 0.13) for y in ROWS.values()])
    flat(
        h,
        "Insulasi di atas plafon",
        ly.CEIL,
        "Insulation",
        rect(LINES["A"] + 0.14, FRONT + 0.4, LINES["B"] - 0.14, BACK - 0.4).difference(
            unary_union([sky.buffer(0.03, join_style="mitre"), columns(0.01), beams, ways(CEIL2)])
        ),
        CEIL2 + 0.06,
        CEIL2 + 0.16,
    )
    for name, room, (u, y), (w, e), at in HATCHES:
        if at == CEIL2:
            bx(
                h,
                "Insulasi lepas di atas pintu ruang atap",
                ly.CEIL,
                "Insulation",
                u - w / 2 + 0.01,
                u + w / 2 - 0.01,
                y - e / 2 + 0.01,
                y + e / 2 - 0.01,
                CEIL2 + 0.06,
                CEIL2 + 0.16,
            )


SKY = (3.30, 4.90, 7.62, 8.92)  # the light over the stair: u0, u1, y0, y1


def roof(h):
    y0, y1 = 2.62, BACK + 0.90
    slope = lambda name, tag, mat, u0, u1, a, b, up, thick: prism(
        h,
        name,
        tag,
        mat,
        [
            (x_of(h, u0), a, sheet_at(a) + up),
            (x_of(h, u0), b, sheet_at(b) + up),
            (x_of(h, u0), b, sheet_at(b) + up + thick),
            (x_of(h, u0), a, sheet_at(a) + up + thick),
        ],
        (x_of(h, u1) - x_of(h, u0), 0, 0),
    )
    s0, s1, t0, t1 = SKY
    for name, u0, u1, a, b in (
        ("Atap lembaran sisi batas", 0.03, s0 - 0.02, y0, y1),
        ("Atap lembaran sisi tetangga", s1 + 0.02, 5.97, y0, y1),
        ("Atap lembaran depan", s0 - 0.02, s1 + 0.02, y0, t0 - 0.02),
        ("Atap lembaran belakang", s0 - 0.02, s1 + 0.02, t1 + 0.02, y1),
    ):
        slope(name, ly.ROOF, "Roof", u0, u1, a, b, 0, 0.05)
    for i, u in enumerate((0.62, 1.90, 3.20, 5.00, 5.42)):
        slope(f"Kasau {i + 1}", ly.ROOF, "Steel", u - 0.03, u + 0.03, y0 + 0.1, y1 - 0.1, -0.16, 0.12)
        for r, y in ROWS.items():
            bx(h, f"Tumpuan kasau {i + 1} as {r}", ly.ROOF, "Steel", u - 0.04, u + 0.04, y - 0.04, y + 0.04, ROOF, sheet_at(y - 0.04) - 0.16)
    n = 9
    for i in range(n):
        y = y0 + 0.25 + i * (y1 - y0 - 0.5) / (n - 1)
        for k, (u0, u1) in enumerate(((0.05, 3.17), (5.03, 5.95)) if t0 - 0.1 < y < t1 + 0.1 else ((0.05, 5.95),)):
            slope(f"Gording {i + 1}{'ab'[k]}", ly.ROOF, "Steel", u0, u1, y - 0.03, y + 0.03, -0.04, 0.04)
    # light gables between the frame and the roof
    for name, a, b in (("Dinding ringan batas", IN, IN + 0.10), ("Dinding ringan tetangga", OUT - 0.10, OUT)):
        shape = Polygon([(FRONT, ROOF), (BACK, ROOF), (BACK, sheet_at(BACK) - 0.05), (FRONT, sheet_at(FRONT) - 0.05)])
        upright(h, name, ly.ROOF, "Panel", cut_by(shape, "y", (a, b), frame_boxes(), 0.0), "y", (a, b))
    louvre = lambda: rect(IN + 0.10, ROOF, OUT - 0.10, sheet_at(BACK - 0.10) - 0.165).difference(rect(1.0, ROOF + 0.35, 5.0, ROOF + 0.75))
    upright(h, "Dinding ringan belakang", ly.ROOF, "Panel", cut_by(louvre(), "u", (BACK - 0.10, BACK), frame_boxes(), 0.0), "u", (BACK - 0.10, BACK))
    for k in range(5):  # air for the space under the roof
        bx(h, f"Kisi atap {k + 1}", ly.ROOF, "Dark metal", 1.0, 5.0, BACK - 0.08, BACK - 0.03, ROOF + 0.36 + k * 0.08, ROOF + 0.38 + k * 0.08)
    # the light over the stair: a shaft, with louvres under its glass on two sides
    z1 = lambda y: sheet_at(y) + 0.05
    for name, u0, u1, a, b in (
        ("Cerobong 1", s0 - 0.02, s0, t0 - 0.02, t1 + 0.02),
        ("Cerobong 2", s1, s1 + 0.02, t0 - 0.02, t1 + 0.02),
        ("Cerobong 3", s0, s1, t0 - 0.02, t0),
        ("Cerobong 4", s0, s1, t1, t1 + 0.02),
    ):
        bx(h, name, ly.ROOF, "White", u0, u1, a, b, CEIL2, z1(t1) + (0.10 if name[-1] in "34" else 0.36))
    top = z1(t1) + 0.36
    for k in range(3):
        for name, a in (("depan", t0 - 0.02), ("belakang", t1)):
            bx(h, f"Kisi cahaya {name} {k + 1}", ly.ROOF, "Dark metal", s0, s1, a, a + 0.02, z1(t1) + 0.13 + 0.08 * k, z1(t1) + 0.15 + 0.08 * k)
    bx(h, "Kaca atap 8 mm berlapis", ly.ROOF, "Glass", s0 - 0.12, s1 + 0.12, t0 - 0.20, t1 + 0.20, top, top + 0.012)
    bx(h, "Rangka kaca atap", ly.ROOF, "Dark metal", s0 - 0.12, s0 - 0.02, t0 - 0.20, t1 + 0.20, top - 0.03, top)
    bx(h, "Rangka kaca atap lain", ly.ROOF, "Dark metal", s1 + 0.02, s1 + 0.12, t0 - 0.20, t1 + 0.20, top - 0.03, top)
    # sun panels before the light, on rails
    tilt = math.atan(fr.ROOF_RISE)
    for i in range(4):
        u = 0.85 + i * 1.22
        M = frame_to((x_of(h, u), 3.60, sheet_at(3.60) + 0.13), (1, 0, 0), (0, math.cos(tilt), math.sin(tilt)))
        M[:3, 2] = (0, -math.sin(tilt), math.cos(tilt))
        place(h, f"Panel surya {i + 1}", ly.ROOF, things.SOLAR, M)
    for i, y in enumerate((3.95, 5.00)):
        slope(f"Rel panel surya {i + 1}", ly.ROOF, "Steel", 0.25, 5.10, y - 0.02, y + 0.02, 0.05, 0.075)
    # gutter with an open front edge that lets a blocked one spill to the street side
    z = sheet_at(y0) - 0.02
    gutter = [(2.50, z - 0.14), (2.66, z - 0.14), (2.66, z), (2.65, z), (2.65, z - 0.13), (2.51, z - 0.13), (2.51, z - 0.03), (2.50, z - 0.03)]
    prism(h, "Talang depan 160 x 140", ly.RAIN, "Steel", [(x_of(h, 0.03), y, q) for y, q in gutter], (x_of(h, 5.97) - x_of(h, 0.03), 0, 0))
    prism(
        h,
        "Saringan daun di atas talang",
        ly.RAIN,
        "Steel",
        [(x_of(h, 0.05), y, q) for y, q in ((2.51, z - 0.029), (2.649, z - 0.029), (2.649, z - 0.025), (2.51, z - 0.025))],
        (x_of(h, 5.95) - x_of(h, 0.05), 0, 0),
    )
    for i, (u, y) in enumerate(((2.90, 6.40), (2.90, 10.20)), 1):  # for whoever goes to the glass and the panels, tied on
        bx(h, f"Angkur atap {i}", ly.ROOF, "Steel", u - 0.05, u + 0.05, y - 0.05, y + 0.05, sheet_at(y) + 0.056, sheet_at(y) + 0.16)
    # covers over the gaps
    slope("Penutup celah tetangga", ly.COVER, "Steel", 5.72, 5.995, y0, y1, 0.05, 0.012)
    if h == "L":
        prism(
            "S",
            "Penutup celah tengah, lepas di satu sisi",
            ly.COVER,
            "Steel",
            [(5.78, y0, sheet_at(y0) + 0.05), (5.78, y1, sheet_at(y1) + 0.05), (5.78, y1, sheet_at(y1) + 0.062), (5.78, y0, sheet_at(y0) + 0.062)],
            (0.44, 0, 0),
        )


def stair_steps():
    """A stair of steel and timber, bolted, that can be put in and taken out: 9 steps, landing, 9 steps. Own axes: u, y and z above the lower floor"""
    u0, y0, y1 = STAIR
    lane, mid = (y1 - y0 - 0.10) / 2, (y0 + y1) / 2
    rise, go = (F2 - F1) / 18, 0.30
    b = []
    for i in range(8):
        z = rise * (i + 1)
        b.append(block(f"tread {i + 1}", "Timber", u0 + i * go, u0 + (i + 1) * go + 0.02, y0 + 0.04, y0 + lane, z - 0.04, z))
        z = rise * (17 - i)
        b.append(block(f"tread {17 - i}", "Timber", u0 + i * go, u0 + (i + 1) * go + 0.02, mid + 0.05, y1 - 0.04, z - 0.04, z))
        if i:  # closed at the back, so that no small foot goes through
            b.append(block(f"riser {i + 1}", "Timber light", u0 + i * go, u0 + i * go + 0.015, y0 + 0.04, y0 + lane, rise * i, rise * (i + 1) - 0.04))
            b.append(block(f"riser {18 - i}", "Timber light", u0 + i * go, u0 + i * go + 0.015, mid + 0.05, y1 - 0.04, rise * (17 - i), rise * (18 - i) - 0.04))
    end = u0 + 8 * go
    b.append(block("riser 1", "Timber light", u0, u0 + 0.015, y0 + 0.04, y0 + lane, 0.0, rise - 0.04))
    b.append(block("riser 9", "Timber light", end, end + 0.015, y0 + 0.04, y0 + lane, rise * 8, rise * 9 - 0.165))
    b.append(block("riser 18", "Timber light", u0, u0 + 0.015, mid + 0.05, y1 - 0.04, rise * 17, rise * 18 - 0.05))
    edge = LINES["B"] - fr.SECTIONS["B"][0] / 2  # the beam of the floor above hangs beyond this line, so the landing ends there
    b.append(block("ledge below the beam", "White", edge, OUT - T - 0.01, y0 + 0.01, y1 - 0.04, 0.0, F2 - F1 - FINISH - fr.SECTIONS["B"][1] - 0.01))
    b.append(block("landing", "Timber", end, edge - 0.005, y0 + 0.04, y1 - 0.04, rise * 9 - 0.04, rise * 9))
    b.append(block("landing frame", "Dark metal", end, edge - 0.005, y0 + 0.06, y1 - 0.06, rise * 9 - 0.16, rise * 9 - 0.04))
    ramp = lambda name, y, a, z, up: solids.solid(
        name, "Dark metal", [(a[0], y, z[0] - 0.20), (a[1], y, z[1] - 0.20), (a[1], y, z[1]), (a[0], y, z[0])], (0, 0.012, 0)
    )
    for name, y in (("string 1", y0 + 0.028), ("string 2", y0 + lane)):
        b.append(ramp(name, y, (u0, end), (rise + 0.02, rise * 9 + 0.02), 1))
    for name, y in (("string 3", mid + 0.038), ("string 4", y1 - 0.04)):
        b.append(ramp(name, y, (u0, end), (rise * 18 - 0.05, rise * 10), 1))
    for n, (u, y) in enumerate(((end + 0.024, y0 + 0.10), (end + 0.024, y1 - 0.18), (edge - 0.12, y0 + 0.10), (edge - 0.12, y1 - 0.18)), 1):
        b.append(block(f"post {n}", "Dark metal", u, u + 0.08, y, y + 0.08, 0, rise * 9 - 0.16))
    # hand rails at 900 mm along both sides of both flights, and balusters less than 100 mm apart where it is open
    rail = lambda name, y, z0, z1, a=u0, c=end: solids.solid(
        name, "Timber", [(a, y, z0 + 0.88), (c, y, z1 + 0.88), (c, y, z1 + 0.92), (a, y, z0 + 0.92)], (0, 0.04, 0)
    )
    b += [
        rail("rail 1", y0 + 0.01, rise, rise * 9),
        rail("rail 2", y0 + lane + 0.012, rise, rise * 9),
        rail("rail 3", mid + 0.0, rise * 18, rise * 10),
        rail("rail 4", y1 - 0.06, rise * 18, rise * 10),
    ]
    k = 0
    for i in range(8):
        for j in range(3):
            k += 1
            u = u0 + (i + (j + 0.5) / 3) * go
            z = rise * (i + 1)
            at = rise + (u - u0) / (end - u0) * rise * 8 + 0.88
            b.append(block(f"baluster {k}", "Dark metal", u - 0.006, u + 0.006, y0 + lane + 0.026, y0 + lane + 0.038, z, at))
            if u < 3.22:  # beyond that a wall stands beside the lower flight
                b.append(block(f"baluster {k + 48}", "Dark metal", u - 0.006, u + 0.006, y0 + 0.022, y0 + 0.034 - 0.007, rise * (i + 1) - 0.15, at))
            z = rise * (17 - i)
            at = rise * 18 - (u - u0) / (end - u0) * rise * 8 + 0.88
            b.append(block(f"baluster {k + 24}", "Dark metal", u - 0.006, u + 0.006, mid + 0.014, mid + 0.026, z, at))
    return b


def guard(h, name, tag, a, b, z, height=1.10):
    """An upright railing between a and b (u, y): balusters at 100 mm, nothing to climb on. A high one is a screen of timber slats"""
    high = height >= 1.5
    mat, half, deep = ("Timber", 0.016, 0.036) if high else ("Dark metal", 0.007, 0.014)
    along = 0 if abs(a[0] - b[0]) > abs(a[1] - b[1]) else 1
    lo, hi = sorted((a[along], b[along]))
    at = a[1 - along]
    q = lambda nm, mat, s0, s1, w, z0, z1: bx(
        h, f"{name} {nm}", tag, mat, *((s0, s1, at - w / 2, at + w / 2) if along == 0 else (at - w / 2, at + w / 2, s0, s1)), z0, z1
    )
    q("handrail", "Timber", lo, hi, 0.05, z + height - 0.05, z + height)
    if hi - lo < 0.07:  # a post closes it
        q("post", mat, lo, hi, 0.03, z, z + height - 0.05)
        return
    q("foot", mat, lo + 0.031, hi - 0.031, 0.04, z + 0.05, z + 0.08)
    n = math.ceil((hi - lo - 0.03) / 0.10)
    for i in range(n + 1):
        s = lo + 0.015 + i * (hi - lo - 0.03) / n
        post = i in (0, n)
        q(
            f"baluster {i + 1}",
            mat,
            s - (0.015 if post else half),
            s + (0.015 if post else half),
            0.03 if post else deep,
            z if post else z + 0.08,
            z + height - 0.05,
        )


def stairs():
    comp = define("Stair, steel and timber, 18 steps", stair_steps())
    for h, tag in (("L", ly.STAIR), ("R", ly.AFTER)):
        M = frame_to((x_of(h, 0), 0, F1), (1 if h == "R" else -1, 0, 0), (0, 1, 0))
        place(h, "Tangga", tag, comp, M)
        guard(h, "Pagar tangga atas", tag, (STAIR[0] - 0.03, 7.16), (STAIR[0] - 0.03, STAIR[1] + 0.98), F2)
    # where the second stair comes, nothing is built today: the family sits two storeys high under the light of the roof. One railing
    # goes all along the opening until the stair is there
    guard("R", "Pagar tangga sementara", ly.TODAY, (STAIR[0] - 0.03, 7.16), (STAIR[0] - 0.03, STAIR[2] + 0.06), F2)
    bx("R", "Papan penutup lubang lemari", ly.TODAY, "Partition", 3.322, 5.518, 9.29, 9.37, F1 + 0.002, F1 + 1.398)  # until the stair and its wardrobe come


def outside(h):
    # the ground in front: one plane that rises 1:13, then level. No kerb and no step between car, path and porch
    raft = (FRONT - fr.EDGE_OF_RAFT[1], BACK + fr.EDGE_OF_RAFT[1])
    front_pits = unary_union([rect(*q) for q in services.FRONT_PITS])
    for name, mat, u0, u1 in (
        ("Jalan masuk 1:13", "Paving", WAY, FIRM),
        ("Tempat mobil, blok berlubang", "Gravel", FIRM, 5.88),
        ("Tanam depan", "Grass", 0.06, WAY),
    ):
        shape = rect(u0, CHANNEL[1], u1, raft[0]).difference(front_pits)
        tilted(h, name, ly.LAND, mat, shape, lambda y: services.ground(y) - 0.10, 0.10)
    holes = unary_union([columns()] + [rect(*q) for q in services.HOLES_RAFT.values()])
    out = lambda y: SLAB1 + 0.018 * (y - raft[0]) / (ENTRY - raft[0])  # what the rain wets falls 1:97 to the street, away from the door
    tilted(h, "Teras depan", ly.LAND, "Tile rough", rect(0.05, raft[0], 2.75, ENTRY).difference(holes), out, PORCH - SLAB1 - 0.018)
    flat(
        h,
        "Lantai mobil",
        ly.LAND,
        "Paving",
        rect(2.75, raft[0], 5.90, HOOD).difference(unary_union([holes, *from_above(w for w in WALLS if w.z[0] < 1)])),
        SLAB1,
        PORCH - 0.01,
    )
    bx(h, "Saluran depan berkisi", ly.STORM, "Concrete", 0.03, 5.89, *CHANNEL, -0.45, -0.04)
    bx(h, "Ambang jalan", ly.LAND, "Concrete", 0.0, 5.89, 0.0, CHANNEL[0], -0.30, -0.005)  # the edge at the street
    tilted(
        h, "Kisi saluran depan", ly.STORM, "Steel", rect(0.03, CHANNEL[0], 5.89, CHANNEL[1]), lambda y: services.ground(y) - 0.04, 0.04
    )  # it lies in the slope of the way in, so no wheel meets an edge
    bx(h, "Pagar samping depan", ly.LAND, "Wall", 5.90, 5.99, 0.0, raft[0], -0.30, 1.60)
    bx(h, "Pagar samping depan di atas rakit", ly.LAND, "Wall", 5.90, 5.99, raft[0], HOOD, SLAB1, 1.60)
    pits = unary_union([rect(*q) for q in (*services.HOLES_RAFT.values(), *services.PITS)])
    tilted(
        h,
        "Teras belakang",
        ly.LAND,
        "Tile rough",
        rect(0.05, BACK, 5.88, TERRACE).difference(pits),
        lambda y: SLAB1 + 0.013 * (TERRACE - y) / (TERRACE - BACK),
        PORCH - SLAB1 - 0.013,
    )
    flat(
        h,
        "Tanah di bawah teras",
        ly.LAND,
        "Gravel",
        rect(0.05, raft[1], 5.88, TERRACE).difference(unary_union([rect(*q) for q in services.PITS])),
        -0.10,
        SLAB1,
    )
    flat(h, "Taman belakang", ly.LAND, "Grass", rect(0.03, TERRACE, 5.88, DEPTH - 0.10).difference(unary_union([rect(*q) for q in services.PITS])), -0.10, YARD)
    for i in range(6):  # a low kerb in a light colour keeps wheels and feet on the terrace; the rain runs out between its pieces
        bx(h, f"Tepi teras {i + 1}", ly.LAND, "White", 0.10 + i * 0.88, 0.10 + i * 0.88 + 0.82, TERRACE - 0.08, TERRACE, PORCH - 0.0115, PORCH + 0.05)
    for i, (a, b) in enumerate(
        ((2.12, 3.05), (3.88, 4.28)), 1
    ):  # something to hold on to at the edge, with ways through to the cupboard, the pump and the tank. Before the bench its back does that
        bx(h, f"Pegangan tepi teras {i} handrail", ly.LAND, "Timber", a, b, TERRACE - 0.14, TERRACE - 0.09, PORCH + 0.84, PORCH + 0.89)
        for k, u in enumerate((a + 0.02, b - 0.05), 1):
            bx(h, f"Pegangan tepi teras {i} post {k}", ly.LAND, "Dark metal", u, u + 0.03, TERRACE - 0.13, TERRACE - 0.10, PORCH - 0.012, PORCH + 0.84)
    bx(h, "Dinding halaman samping", ly.LAND, "Wall", 5.89, 5.99, raft[1], DEPTH, -0.30, 2.40)
    bx(h, "Dinding halaman samping di atas rakit", ly.LAND, "Wall", 5.90, 5.99, BACK, raft[1], SLAB1, 2.40)
    bx(h, "Dinding halaman belakang", ly.LAND, "Wall", 0.0, 5.89, DEPTH - 0.10, DEPTH - 0.01, -0.30, 2.40)
    # after the split a wall stands on the border, before and behind the house
    bx(h, "Pagar batas depan", ly.AFTER, "Wall", 0.0, 0.05, CHANNEL[1], ENTRY, -0.10, 1.60)
    bx(h, "Layar batas balkon", ly.AFTER, "Panel", 0.15, 0.18, BALCONY + 0.16, FRONT - 0.02, F2 - 0.03, F2 + 2.0)  # two families do not look at each other
    bx(h, "Dinding batas halaman", ly.AFTER, "Wall", 0.0, 0.05, BACK + 0.02, DEPTH - 0.10, YARD, 2.40)
    # the tank for rain stands at the way in, so it wears timber: slats that lift off their hooks, and a bed of plants before them
    slats = lambda a, b, z0, z1, k: rect(a, z0, b, z1).difference(
        unary_union([rect(a + 0.04 + i * (b - a - 0.045) / k, z0 + 0.04, a + 0.04 + (i + 1) * (b - a - 0.045) / k - 0.035, z1 - 0.04) for i in range(k)])
    )
    for i, (a, b) in enumerate(((0.755, 1.700), (1.705, 2.650)), 1):
        upright(h, f"Selubung tangki hujan {i} leaf", ly.LAND, "Timber", slats(a, b, 0.24, 1.44, 9), "y", (0.625, 0.650))
    upright(h, "Selubung tangki hujan 3 leaf", ly.LAND, "Timber", slats(0.06, 0.62, 0.14, 1.44, 5), "u", (0.715, 0.740))
    upright(h, "Selubung tempat sampah leaf", ly.LAND, "Timber", slats(0.55, 1.29, 0.24, 0.94, 7), "u", (2.745, 2.770))
    upright(
        h, "Selubung tempat sampah 2 leaf", ly.LAND, "Timber", slats(0.55, 1.29, 0.25, 0.94, 7), "u", (3.210, 3.235)
    )  # nor does who comes out of the door look at them
    # balcony and rain covers
    tall = 2.20  # around the AC unit: whoever climbs on that still finds a railing of more than 1.1 m before them
    guard(h, "Pagar balkon", ly.OPEN, (0.28, BALCONY + 0.05), (3.88, BALCONY + 0.05), F2 - 0.03)
    guard(h, "Pagar balkon tinggi", ly.OPEN, (3.90, BALCONY + 0.05), (5.72, BALCONY + 0.05), F2 - 0.03, tall)
    for n, (a, b) in enumerate(
        (((0.28, 2.575), (0.28, 2.61)), ((0.13, 2.627), (0.295, 2.627)), ((5.72, 2.575), (5.72, 2.61)), ((5.705, 2.627), (5.87, 2.627))), 1
    ):
        guard(h, f"Pagar sudut {n}", ly.OPEN, a, b, F2 - 0.03, tall)  # around the pipes that carry the rain down at both corners
    guard(h, "Pagar balkon tetangga", ly.OPEN, (OUT - 0.02, BALCONY + 0.15), (OUT - 0.02, FRONT - 0.02), F2 - 0.03, tall)
    guard(
        h, "Pagar balkon batas", ly.OPEN, (IN + 0.02, BALCONY + 0.15), (IN + 0.02, FRONT - 0.02), F2 - 0.03, tall
    )  # beyond it lies the gap between the halves
    tilted(
        h,
        "Lantai balkon",
        ly.FLOOR,
        "Tile rough",
        rect(IN, BALCONY + 0.10, OUT, FRONT).difference(unary_union([rect(*q) for q in services.HOLES_FLOOR.values()])),
        lambda y: SLAB2 + 0.008 * (y - BALCONY - 0.10) / 0.75,
        F2 - 0.038 - SLAB2,
    )
    bx(h, "Saluran balkon berkisi", ly.STORM, "Steel", 0.24, 5.76, BALCONY + 0.022, BALCONY + 0.098, SLAB2, F2 - 0.045)
    prism(
        h,
        "Kanopi belakang",
        ly.RAIN,
        "Glass",
        [(x_of(h, 0.15), BACK, 2.58), (x_of(h, 0.15), 13.95, 2.44), (x_of(h, 0.15), 13.95, 2.46), (x_of(h, 0.15), BACK, 2.60)],
        (x_of(h, 5.25) - x_of(h, 0.15), 0, 0),
    )
    for i, u in enumerate((0.25, 2.05, 3.85, 5.15)):
        prism(
            h,
            f"Rusuk kanopi {i + 1}",
            ly.RAIN,
            "Dark metal",
            [(x_of(h, u), BACK, 2.48), (x_of(h, u), 13.90, 2.40), (x_of(h, u), 13.90, 2.44), (x_of(h, u), BACK, 2.575)],
            (0.04 if h == "R" else -0.04, 0, 0),
        )
    bx(h, "Kanopi J8", ly.RAIN, "Glass", 3.86, 5.55, BACK, BACK + 0.60, 5.94, 5.952)  # of glass: with a neighbour behind, the sky comes in just below it
    bx(h, "Kanopi J7", ly.RAIN, "Glass", 1.50, 2.30, BACK, BACK + 0.45, 5.64, 5.67)
    bx(h, "Kanopi P5 J5", ly.RAIN, "Glass", 0.55, 2.70, FRONT - 0.60, FRONT, 5.64, 5.67)
    bx(h, "Kanopi J6", ly.RAIN, "Glass", 3.20, 5.20, FRONT - 0.60, FRONT, 5.64, 5.67)


def seam():
    """Between the halves lies a gap of 200 mm that an earthquake needs. Today panels cover it. Each is fixed to the left half and slides on the right one."""
    x0, x1 = x_of("L", IN), x_of("R", IN)
    for key, floor, top, ceil in (("front", F1, plan.LOW[1], CEIL1), ("back", F1, plan.LOW[1], CEIL_KITCHEN), ("upper", F2, F2 + 2.1, None)):
        a, b = SHUT[key]
        prism(
            "S",
            f"Panel lantai di atas celah, {key}",
            ly.TODAY,
            "Steel",
            [
                (x0 - 0.10, a, floor),
                (x1 + 0.10, a, floor),
                (x1 + 0.10, a, floor + 0.001),
                (x1 + 0.085, a, floor + 0.006),
                (x0 - 0.085, a, floor + 0.006),
                (x0 - 0.10, a, floor + 0.001),
            ],
            (0, b - a, 0),
        )  # chequer plate: a wheel rolls over its bevelled edge
        for i, y in enumerate((a, b)):
            s = -1 if i == 0 else 1
            box(
                "S",
                f"Panel sisi celah, {key} {i + 1}",
                ly.TODAY,
                "Timber light",
                x0 + 0.002,
                x1 - 0.002,
                *sorted((y, y + s * 0.02)),
                floor + 0.006,
                (ceil or top) - 0.002,
            )
        z = ceil or top
        box(
            "S",
            f"Panel atas celah, {key}",
            ly.TODAY,
            "Timber light",
            x0 - T + 0.002,
            x1 + T - 0.002,
            a,
            b,
            *((z - 0.02, z) if key == "upper" else (z, z + 0.02)),
        )
    box("S", "Penutup celah depan", ly.COVER, "Steel", x0 - 0.04, x1 + 0.04, ENTRY - 0.012, ENTRY, PORCH, SLAB2 - 0.15)
    box("S", "Penutup celah depan atas", ly.COVER, "Steel", x0 - 0.04, x1 + 0.04, FRONT - 0.012, FRONT, F2, ROOF)
    box("S", "Penutup celah belakang", ly.COVER, "Steel", x0 - 0.04, x1 + 0.04, BACK, BACK + 0.012, PORCH, ROOF)
    box("S", "Lantai teras di atas celah", ly.LAND, "Tile rough", 5.95, 6.05, 2.75, ENTRY, 0.0, PORCH)
    box("S", "Teras belakang di atas celah", ly.LAND, "Tile rough", 5.95, 6.05, BACK, TERRACE, 0.0, PORCH)
    box("S", "Taman di atas batas", ly.LAND, "Grass", 5.97, 6.03, TERRACE, DEPTH - 0.10, -0.10, YARD)
    prism(
        "S",
        "Tanam depan di atas batas",
        ly.LAND,
        "Grass",
        [(5.94, y, services.ground(y) + z) for y, z in ((CHANNEL[1], -0.10), (2.75, -0.10), (2.75, 0.0), (CHANNEL[1], 0.0))],
        (0.12, 0, 0),
    )


def site():
    """The worst that may stand around it: neighbours who built on their whole plots, two storeys high, on three sides, and across the street"""
    z = 8.0
    box("S", "Tetangga kiri, terbangun penuh", ly.SITE, "Neighbour", -6.0, -0.005, 2.5, DEPTH, 0, z)
    box("S", "Tetangga kanan, terbangun penuh", ly.SITE, "Neighbour", WIDTH + 0.005, WIDTH + 6.0, 2.5, DEPTH, 0, z)
    box("S", "Tetangga belakang, terbangun penuh", ly.SITE, "Neighbour", -6.0, WIDTH + 6.0, DEPTH + 0.005, DEPTH + 6, 0, z)
    box("S", "Seberang jalan, terbangun penuh", ly.SITE, "Neighbour", -6.0, WIDTH + 6.0, -14.5, -8.5, 0, z)
    box("S", "Jalan", ly.SITE, "Concrete", -6.0, WIDTH + 6.0, -6.0, -0.40, -0.12, -0.02)


def skin(h):
    """One look, laid over the base building: timber slats, light plaster. It can be left out or replaced and nothing else changes"""
    for i in range(8):  # it goes on as the high railing before the air conditioner, which is part of the building
        u = 3.12 + i * 0.097
        bx(h, f"Kisi kayu {i + 1}", ly.SKIN, "Timber", u, u + 0.03, BALCONY + 0.002, BALCONY + 0.022, F2 + 0.02, F2 + 2.17)
    for z in (F2 + 0.10, F2 + 2.05):
        bx(h, f"Rel kisi {z:.2f}", ly.SKIN, "Dark metal", 3.12, 3.86, BALCONY + 0.022, BALCONY + 0.03, z, z + 0.04)
    bx(h, "Papan nama kayu", ly.SKIN, "Timber", IN, OUT, BALCONY, BALCONY + 0.02, SLAB2, F2 - 0.03)


def scenes():
    eye = lambda name, a, b, hide=(), ortho=None: dict(name=name, tags=[t for t in ly.TAGS if t[:2] not in hide], eye=a, target=b, ortho=ortho)
    later, now, around = ly.ONLY_AFTER, ly.ONLY_TODAY, ly.numbers(ly.SITE)
    high = ly.numbers(ly.ROOF, ly.CEIL, ly.COVER, ly.RAIN)
    return [
        eye("Rumah hari ini", (3.0, -13.0, 7.0), (6.0, 5.0, 3.0), (*later, *around)),
        eye("Dari belakang", (12.0, 27.0, 9.0), (6.0, 9.0, 2.5), (*later, *around)),
        eye("Denah atas", (6.0, 7.5, 40.0), (6.0, 7.5, 0.0), (*later, *around, *high), 17),
        eye("Dua rumah setelah dipisah", (3.0, -13.0, 7.0), (6.0, 5.0, 3.0), (*now, *around)),
        eye("Denah atas setelah dipisah", (6.0, 7.5, 40.0), (6.0, 7.5, 0.0), (*now, *around, *high), 17),
        eye("Rangka saja", (-6.0, -9.0, 9.0), (6.0, 8.0, 2.5), [t[:2] for t in ly.TAGS if t != ly.FRAME]),
        eye(
            "Pipa dan kabel",
            (-6.0, -9.0, 9.0),
            (6.0, 8.0, 2.5),
            [t[:2] for t in ly.TAGS if t[:2] not in ly.numbers(ly.STORM, ly.WASTE, ly.WATER, ly.GEAR, ly.POWER, ly.NET, ly.AIR, ly.FIT)],
        ),
    ]


@functools.lru_cache(maxsize=1)
def build():
    """The model. Made once in a run, however often somebody asks"""
    site()
    for h in HALVES:
        structure(h)
        shell(h)
        roof(h)
        outside(h)
        skin(h)
    stairs()
    seam()
    furnish.build()
    services.build()
    return dict(
        note=NOTE + f" Rev {REVISION}",
        parts=parts,
        components=list(COMP.values()),
        instances=list(INST.values()),
        tags=ly.TAGS,
        materials=MATERIALS,
        scenes=scenes(),
    )


if __name__ == "__main__":
    model = build()
    solids.write(sys.argv[1], model)
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            json.dump(dict(units=units.as_data(), sources=services.SOURCES, circuits=services.CIRCUITS), f)
    print(f"{len(parts)} solids, {len(units.UNITS)} units, {len(COMP)} components")
