"""Water, waste, rain, gas, air, electricity and network of a half, as pipes and cables that end where the things say that they need them.

Every pipe lies where somebody can reach it: outside at the back in a cupboard, outside on the wall before the car, or above a ceiling. Under the
house lie straight pipes only, each in a sleeve or open at both ends, so that a rod goes through and a pipe can be drawn out.
"""

import layers as ly
import numpy as np
import things as t
from levels import BACK, F1, F2, FRONT, IN, OUT, x_of
from plan import CEIL1, CEIL2, CEIL_BATH, CEIL_KITCHEN, CEILING, FACE, HOOD, T
from shapes import bx, rod, tilted
from shapely.geometry import box as rect
from solids import block
from units import AFTER, BOTH, TODAY, UNITS, Kind, define, put

INNER, OUTER = IN + T, OUT - T
YARD, PORCH = 0.10, F1 - 0.02
ground = lambda y: (PORCH - 0.005) * min(y, 3.0) / 3.0  # in front of the house

# openings (u0, y0, u1, y1) that the concrete leaves free, each for one purpose
HOLES_FLOOR = {
    "saringan KM atas": (1.00, 10.72, 1.12, 11.40),
    "pipa mesin cuci": (0.87, 10.37, 0.97, 10.45),
    "kabel ke lantai 2": (1.24, 9.54, 1.36, 9.70),
    "saringan cuci": (0.50, 9.55, 0.90, 9.66),
    "talang tegak 1": (0.10, 2.50, 0.24, 2.66),
    "talang tegak 2": (5.76, 2.50, 5.90, 2.66),
}
HOLES_RAFT = {"pipa belakang": (2.62, 12.62, 2.90, 12.80), "kloset bawah": (4.21, 5.00, 4.35, 5.145), "saringan KM bawah": (5.30, 5.72, 5.42, 6.38)}
DRAINS = {F1: [(5.315, 5.745, 5.405, 6.355)], F2: [(1.015, 10.755, 1.105, 11.365), (0.495, 9.555, 0.905, 9.645)]}
PITS = [(2.60, 13.25, 3.00, 13.65), (3.10, 13.95, 3.50, 14.35)]
FRONT_PITS = [
    (2.60, 2.10, 3.00, 2.50),
    (5.76, 2.50, 5.90, 2.66),
    (0.85, 0.52, 1.35, 1.02),
    (0.85, 1.47, 1.35, 1.97),
    (0.28, 0.74, 0.39, 0.86),
    (2.93, 0.36, 3.23, 0.58),
]

KINDS = {  # name of the solids, material, layer, usual diameter
    "cold": ("Pipa air dingin", "Pipe cold", ly.WATER, 0.025),
    "hot": ("Pipa air panas", "Pipe hot", ly.WATER, 0.025),
    "main": ("Pipa air PAM", "Pipe main", ly.WATER, 0.025),
    "waste": ("Pipa air kotor", "Pipe waste", ly.WASTE, 0.05),
    "rain": ("Pipa air hujan", "Pipe rain", ly.STORM, 0.10),
    "gas": ("Pipa gas", "Pipe gas", ly.GEAR, 0.016),
    "refrigerant": ("Pipa AC", "Pipe refrigerant", ly.AIR, 0.03),
    "condensate": ("Pipa buangan AC", "Pipe condensate", ly.AIR, 0.02),
    "air": ("Saluran udara", "Duct", ly.AIR, 0.10),
    "power": ("Kabel daya", "Cable", ly.POWER, 0.016),
    "data": ("Kabel data", "Data cable", ly.NET, 0.016),
    "garden": ("Pipa taman", "Pipe garden", ly.WATER, 0.02),
    "overflow": ("Pipa luapan", "Pipe condensate", ly.WATER, 0.05),
}
JOINTS = {
    "waste": ("Bak kontrol",),
    "rain": ("Tangki air hujan", "Bak hujan"),
    "power": ("Rak kabel",),
    "data": ("Rak kabel",),
}  # what pipes and cables pass through
RUNS = []  # (half, kind, diameter, points, when)
SOURCES = {}  # what each kind of pipe has to reach: a word that begins the name of the unit or solid at its other end
CIRCUITS = {}  # {name: (half, amperes, watts)}
_count = {}


def run(h, kind, points, d=None, when=BOTH):
    name, mat, tag, usual = KINDS[kind]
    tag = {BOTH: tag, TODAY: ly.TODAY, AFTER: ly.AFTER}[when]
    d = d or usual
    points = [p for i, p in enumerate(points) if i == 0 or max(abs(a - b) for a, b in zip(p, points[i - 1])) > 1e-6]
    RUNS.append((h, kind, d, points, when))
    for a, b in zip(points, points[1:]):
        n = _count[h, kind] = _count.get((h, kind), 0) + 1
        seen = kind == "rain" and max(a[2], b[2]) > 0.3  # what stands in sight is painted like the gutter; what lies in the ground keeps the colour of its kind
        rod(h, f"{name} {n}", tag, "Dark metal" if seen else mat, a, b, d, long=min(d / 2, 0.03))


def way(*corners):
    """A path that goes from corner to corner along one axis at a time, in the order u, y, z of what changes"""
    out = [corners[0]]
    for c in corners[1:]:
        p = out[-1]
        for i in range(3):
            if abs(c[i] - p[i]) > 1e-6:
                p = tuple(c[j] if j == i else p[j] for j in range(3))
                out.append(p)
    return out


def water(h):
    cup, y = 2.66, 12.64  # the riser in the cupboard behind the kitchen
    # from the street to the tank, in a sleeve under the house
    run(
        h,
        "main",
        [
            (3.08, 0.47, -0.12),
            (3.08, 0.47, -0.20),
            (5.15, 0.47, -0.20),
            (5.15, 0.47, -0.28),
            (5.15, 14.15, -0.28),
            (5.74, 14.15, -0.28),
            (5.74, 14.545, -0.28),
            (5.74, 14.545, 1.25),
            (5.62, 14.545, 1.25),
        ],
    )
    rod(h, "Selongsong pipa PAM", ly.WATER, "Sleeve", (5.15, 2.60, -0.28), (5.15, 13.35, -0.28), 0.05)
    # tank, pump, riser
    run(h, "cold", [(3.88, 14.545, 0.35), (3.72, 14.545, 0.35), (3.72, 14.545, 0.27), (3.72, 14.59, 0.27), (3.57, 14.59, 0.27)])
    run(
        h,
        "cold",
        [
            (3.45, 14.59, 0.51),
            (3.45, 14.59, 0.62),
            (3.05, 14.59, 0.62),
            (3.05, 14.59, -0.16),
            (2.52, 14.59, -0.16),
            (2.52, 12.72, -0.16),
            (cup, 12.72, -0.16),
            (cup, y, -0.16),
            (cup, y, 3.86),
        ],
    )
    # kitchen
    run(h, "cold", [(cup, y, 0.75), (2.60, y, 0.75), (2.60, 12.45, 0.75), (1.65, 12.45, 0.75)])
    # lower bath: above the ceiling to the wall before the car, where taps and joints are outside
    z, o = 2.945, 5.07
    run(h, "cold", [(cup, y, z), (2.12, y, z), (2.12, 5.60, z), (5.745, 5.60, z), (5.745, 6.07, z), (5.745, 6.07, 1.24)])
    run(h, "cold", [(3.54, 5.60, z), (3.54, o, z), (3.54, o, 0.64), (4.03, o, 0.64), (4.03, o, 0.675), (4.03, FACE, 0.675)])
    run(h, "cold", [(3.54, o, 0.82), (3.565, o, 0.82), (3.565, FACE, 0.82)])
    run(h, "cold", [(5.13, 5.60, z), (5.13, 7.18, z), (5.13, 7.18, 2.12), (5.13, 7.07, 2.12), (5.13, 7.07, 2.20)])
    run(
        h,
        "hot",
        [
            (5.27, 7.07, 2.20),
            (5.27, 7.07, 2.12),
            (5.27, 7.18, 2.12),
            (5.27, 7.18, 2.80),
            (5.27, 6.90, 2.80),
            (5.40, 6.90, 2.80),
            (5.40, 6.25, 2.80),
            (5.745, 6.25, 2.80),
            (5.745, 6.25, 1.24),
        ],
    )
    run(h, "hot", [(5.27, 6.90, 2.80), (4.12, 6.90, 2.80), (4.12, o, 2.80), (3.85, o, 2.80), (3.85, o, 0.82), (3.765, o, 0.82), (3.765, FACE, 0.82)])
    run(h, "overflow", [(5.20, 7.205, 2.20), (5.20, 7.205, 0.32)], 0.015)  # what the safety valve lets go drips where one sees it, and runs to the drain
    # upper bath: behind a panel, and along the walls to the shower
    e = 12.455
    run(h, "cold", [(cup, y, 3.86), (2.32, y, 3.86), (2.32, e, 3.86), (1.02, e, 3.86), (1.02, e, 4.04), (1.02, 12.37, 4.04)])
    run(h, "cold", [(1.68, e, 3.86), (1.68, e, 3.94), (1.68, 12.37, 3.94)])
    run(h, "cold", [(2.32, e, 3.86), (2.32, e, 5.88), (2.32, 10.66, 5.88), (0.26, 10.66, 5.88), (0.26, 10.94, 5.88), (0.26, 10.94, 4.48)])
    run(h, "cold", [(2.32, e, 5.30), (2.32, 11.82, 5.30), (2.20, 11.82, 5.30), (2.20, 11.82, 5.44)])
    run(h, "hot", [(2.20, 11.68, 5.44), (2.20, 11.68, 5.20), (2.20, e, 5.20), (2.20, e, 4.12), (1.22, e, 4.12), (1.22, e, 4.04), (1.22, 12.37, 4.04)])
    run(
        h,
        "hot",
        [
            (2.20, 11.68, 5.20),
            (2.325, 11.68, 5.20),
            (2.325, 11.45, 5.20),
            (2.325, 11.45, 5.78),
            (2.325, 10.60, 5.78),
            (0.26, 10.60, 5.78),
            (0.26, 10.76, 5.78),
            (0.26, 10.76, 4.48),
        ],
    )
    run(h, "overflow", [(2.335, 11.75, 5.44), (2.335, 11.75, 3.57)], 0.015)
    # washing machine, from the bath through the wall
    run(h, "cold", [(0.26, 10.66, 5.88), (0.26, 10.41, 5.88), (0.26, 10.41, 4.55), (0.52, 10.41, 4.55), (0.52, 10.45, 4.55)])
    # a valve for each room and one for all, each where a hand reaches it
    for name, u, yy, z_ in (
        ("utama", cup, y, 1.45),
        ("dapur", 1.95, 12.44, 0.75),
        ("KM bawah", 3.54, o, 1.40),
        ("KM atas", 2.32, 12.437, 4.70),
        ("mesin cuci", 0.26, 10.41, 4.74),
    ):
        bx(h, f"Keran henti {name}", ly.WATER, "Red", u - 0.03, u + 0.03, yy - 0.03, yy + 0.03, z_ - 0.03, z_ + 0.03)
    bx(h, "Meter air", ly.WATER, "Pipe main", 2.98, 3.18, 0.40, 0.54, -0.18, -0.06)
    tilted(
        h, "Tutup bak meter air", ly.WATER, "Steel", rect(2.935, 0.365, 3.225, 0.575), lambda yy: ground(yy) - 0.018, 0.018
    )  # beside the car, flush with the way in


def waste(h):
    s, y = 2.80, 12.715  # the stack, in the cupboard
    run(h, "waste", [(s, y, 7.95 + 0.62), (s, y, -0.115)], 0.11)
    run(h, "waste", [(s, 13.45, -0.10), (s, 2.45, -0.32)], 0.11)  # under the house: from pit to pit, a fall of 1:50
    run(h, "waste", [(1.93, 12.32, 3.67), (1.93, y, 3.66), (s, y, 3.63)], 0.11)
    run(h, "waste", [(1.12, 12.25, 4.01), (1.12, 12.41, 4.00), (1.12, 12.41, 3.79), (1.12, y, 3.78), (s, y, 3.74)])
    run(h, "waste", [(0.92, 10.42, 4.17), (0.92, 10.42, 2.95), (1.06, 10.42, 2.95)])
    run(h, "waste", [(1.06, 11.06, 3.418), (1.06, 11.06, 2.945)], 0.063)
    run(h, "waste", [(1.06, 10.42, 2.95), (1.06, y, 2.925), (s, y, 2.905)], 0.063)
    run(h, "waste", [(1.75, 12.17, 0.67), (1.75, 12.438, 0.665)], when=BOTH if h == "L" else AFTER)
    run(h, "waste", [(1.75, 12.438, 0.665), (2.60, 12.438, 0.65), (2.60, y, 0.645), (s, y, 0.64)])
    # lower bath: through the wall before the car, down, and straight to the street; its upper end is a lid for a rod
    v = 5.07  # in the wall before the car
    run(h, "waste", [(4.28, FACE + 0.05, 0.43), (4.28, v, 0.425)], 0.11)
    run(h, "waste", [(4.28, v, 0.80), (4.28, v, -0.12), (4.28, 2.45, -0.17), (s, 2.45, -0.20)], 0.11)
    run(h, "waste", [(3.665, FACE + 0.12, 0.77), (3.665, v, 0.76), (4.28, v, 0.74)])
    run(h, "waste", [(5.36, 6.05, 0.178), (5.36, 6.05, -0.10), (5.36, 2.45, -0.14), (4.28, 2.45, -0.17)], 0.063)
    run(h, "waste", [(s, 2.15, -0.34), (1.30, 2.15, -0.37), (1.30, 2.02, -0.38)], 0.11)
    run(h, "waste", [(0.70, 0.45, -0.38), (0.70, 0.20, -0.385)], 0.11)
    # the laundry has a drain of its own, so that a burst hose does not run down the stair
    run(h, "waste", [(0.70, 9.60, 3.418), (0.70, 9.60, 2.985), (1.06, 9.60, 2.975)], 0.05)
    run(h, "waste", [(1.06, 9.60, 2.975), (1.06, 10.42, 2.955)], 0.05)
    bx(h, "Tutup pembersih pipa tegak", ly.WASTE, "Red", s - 0.045, s + 0.045, y + 0.05, y + 0.068, 1.15, 1.25)
    p = lambda name, kind, u, yy, z, w="back": put(h, name, kind, u, yy, z, w, ly.WASTE, "outside")
    p("Bak kontrol belakang", t.chamber(depth=0.45), s, 13.25, PORCH)
    put(h, "Bak kontrol depan", t.chamber(depth=0.60), s, 2.10, ground(2.10), "back", ly.WASTE, "outside", tilt=ground(1.0))  # its lid lies in the slope
    p("Tangki septik", t.septic((ground(0.77), ground(1.72))), 1.10, 0.40, 0.0)


def rain(h):
    import house

    z = house.sheet_at(2.62) - 0.10
    run(h, "rain", [(0.17, 2.56, z), (0.17, 2.56, 1.60), (0.335, 2.56, 1.50), (0.335, 2.56, 1.32)])
    run(h, "rain", [(5.83, 2.56, z), (5.83, 2.56, -0.15), (5.83, 0.24, -0.21)])
    for u, q in ((0.24, 0.17), (5.76, 5.83)):  # the channel of the balcony empties into both pipes
        run(h, "rain", [(u + (0.03 if u < 3 else -0.03), 2.56, 3.443), (q, 2.56, 3.435)], 0.03)
    run(h, "rain", [(0.335, 0.91, 1.24), (0.335, 0.80, 1.24), (0.335, 0.80, -0.20), (0.335, 0.24, -0.24)], 0.075)
    run(h, "garden", [(0.335, 0.91, 0.32), (0.335, 0.86, 0.32)])
    run(h, "rain", [(3.30, 13.99, -0.211), (3.30, 0.26, -0.341)], 0.11)  # the yard: under the house to the street, a fall of 1:105
    # a second way out for the yard, 50 mm above the garden and 70 below the terrace: when leaves block the pit, water leaves here
    run(h, "rain", [(3.62, 14.16, 0.145), (3.62, 14.16, -0.212), (3.62, 0.26, -0.344)], 0.11)
    for i, (uu, yy, zz) in enumerate(((0.17, 2.61, 1.95), (5.83, 2.61, 1.30)), 1):
        bx(h, f"Tutup pembersih talang {i}", ly.STORM, "Red", uu - 0.04, uu + 0.04, yy - 0.005, yy + 0.015, zz, zz + 0.10)
    put(h, "Alas tangki hujan", t.base(1.78, 0.55, 0.14), 0.06, 1.78, 0.08, "out", ly.GEAR, "outside")
    put(h, "Tangki air hujan", t.tank("Rain tank"), 0.08, 1.78, 0.22, "out", ly.GEAR, "outside")
    put(h, "Bak hujan halaman", t.chamber("Rain pit with grate", depth=0.50, grate=True), 3.30, 13.95, YARD, "back", ly.STORM, "outside")


def gear(h):
    p = lambda name, kind, u, y, z, w, tag=ly.GEAR: put(h, name, kind, u, y, z, w, tag, "outside")
    p("Alas tangki air", t.base(1.80, 0.60, 0.15), 4.75, 14.85, YARD, "front")
    p("Tangki air", t.tank(), 4.75, 14.80, YARD + 0.15, "front")
    run(h, "overflow", [(3.88, 14.545, 1.29), (3.80, 14.545, 1.29), (3.80, 14.30, 1.29), (3.80, 14.30, 0.12)])  # when the float valve fails, somebody sees it
    p("Alas pompa", t.base(0.44, 0.44, 0.05), 3.45, 14.82, YARD, "front")
    p("Pompa", t.pump(), 3.45, 14.80, YARD + 0.05, "front")
    run(
        h,
        "gas",
        when=BOTH if h == "L" else AFTER,
        points=[(2.20, 12.62, 0.98), (2.20, 12.44, 0.98), (2.62, 12.44, 0.98), (2.62, 11.20, 0.98), (2.62, 11.20, 0.95)],
    )
    cup = define(
        "Cupboard before the pipes at the back, with doors",
        [
            block("side 1", "Dark metal", -0.24, -0.23, 0, 0.20, 0.0, 2.29),
            block("side 2", "Dark metal", 0.23, 0.24, 0, 0.20, 0.0, 2.29),
            block("door 1", "Dark metal", -0.23, 0.0, 0.19, 0.20, 0.05, 2.29),
            block("door 2", "Dark metal", 0.0, 0.23, 0.19, 0.20, 0.05, 2.29),
        ],
    )
    p(
        "Lemari pipa belakang",
        Kind(
            cup,
            spaces=(("care", "to open it and reach every valve", (-0.24, 0.24, 0.20, 0.80, 0.02, 1.9)),),
            held="wall",
            source="built in",
            size=(0.48, 0.20, 2.29),
        ),
        2.75,
        BACK,
        PORCH,
        "back",
        ly.WASTE,
    )
    a, b = -0.488, 0.488
    cover = define(
        "Cover of steel and mineral wool before the pipes in the wall to the car, with locks and a door before the valve",
        [
            block("front", "Steel", a, b, 0.0, 0.01, 1.325, 3.03),
            block("front below", "Steel", a, b, 0.0, 0.01, 0.0, 1.015),
            block("front beside the valve", "Steel", a, b - 0.225, 0.0, 0.01, 1.02, 1.32),
            block("door before the valve", "Steel", b - 0.22, b, 0.0, 0.01, 1.02, 1.32),
            block("handle, let in", "Dark metal", b - 0.05, b - 0.02, 0.004, 0.0099, 1.12, 1.22),
            block("lock 1", "Dark metal", a + 0.03, a + 0.05, 0.004, 0.0099, 0.50, 0.52),
            block("lock 2", "Dark metal", a + 0.03, a + 0.05, 0.004, 0.0099, 2.20, 2.22),
        ],
    )
    # it lies on the face of the wall, 10 mm deep, and leaves the car place its 5 m
    p(
        "Tutup pipa di dinding mobil",
        Kind(
            cover,
            spaces=(("care", "to reach the valve while the car stands there", (b - 0.02, b + 0.55, 0.02, 0.60, 0.05, 1.8)),),
            held="wall",
            source="built in",
            size=(0.976, 0.01, 2.98),
        ),
        3.95,
        HOOD + 0.01,
        PORCH,
        "front",
        ly.WASTE,
    )


def cooling(h):
    a = lambda name, kind, u, y, z, w, room: put(h, name, kind, u, y, z, w, ly.AIR, room)
    # each blows along the foot of the bed and not over who sleeps in it
    a("AC dalam kamar bawah", t.ac_in(), 3.24, BACK - T, F1 + 2.20, "front", "bedroom")
    a("AC dalam kamar belakang", t.ac_in(), 3.47, BACK - T, F2 + 2.25, "front", "upper back")
    a("AC dalam kamar depan", t.ac_in(), 2.72, FRONT + T, F2 + 2.25, "back", "upper front")
    bars = t.slotted("cage leaf", "Dark metal", 0.80, 1.40, 0.02, 0.47, 0.485)  # nobody climbs from one unit to the next
    stand = define(
        "Stand for two AC units, with a cage that opens",
        [bars]
        + [
            block(f"post {i + 1}", "Dark metal", x, x + 0.03, y, y + 0.03, 0, 1.0)
            for i, (x, y) in enumerate(((-0.40, 0.14), (0.37, 0.14), (-0.40, 0.42), (0.37, 0.42)))
        ]
        + [
            block(f"beam {i + 1}", "Dark metal", -0.37, 0.37, y, y + 0.03, z, z + 0.03)
            for i, (y, z) in enumerate(((0.17, 0.07), (0.39, 0.07), (0.17, 0.79), (0.39, 0.79)))
        ],
    )
    a("Rangka AC halaman", Kind(stand, held="ground", source="built in", size=(0.80, 0.35, 1.42)), 5.87, 13.30, PORCH, "in", "outside")
    a("AC luar kamar bawah", t.ac_out(), 5.87, 13.30, PORCH + 0.10, "in", "outside")
    a("AC luar kamar belakang", t.ac_out(), 5.87, 13.30, PORCH + 0.82, "in", "outside")
    # it looks at the street through open bars; the railing around it is 2.2 m high, so that nobody climbs over it
    a("AC luar kamar depan", t.ac_out(front=0.32, feet=True), 5.22, FRONT, F2 + 0.05, "front", "outside")
    v = 12.66
    run(
        h,
        "refrigerant",
        [(3.60, 12.44, 2.50), (3.60, v, 2.50), (5.82, v, 2.50), (5.82, v, 0.48), (5.82, 13.72, 0.48), (5.59, 13.72, 0.48), (5.59, 13.65, 0.48)],
    )
    run(
        h,
        "refrigerant",
        [
            (3.83, 12.44, 5.79),
            (3.83, v, 5.80),
            (3.83, v, 6.02),
            (5.76, v, 6.02),
            (5.76, v, 1.20),
            (5.76, 13.72, 1.20),
            (5.59, 13.72, 1.20),
            (5.59, 13.65, 1.20),
        ],
    )
    run(h, "refrigerant", [(2.36, 3.51, 5.79), (2.36, 3.31, 5.79), (5.64, 3.31, 5.79), (5.64, 3.31, 3.69), (4.85, 3.31, 3.69), (4.85, 3.07, 3.69)])
    run(h, "condensate", [(3.54, 12.44, 2.47), (3.54, 12.63, 2.46), (5.66, 12.63, 2.43), (5.66, 13.95, 2.38), (5.66, 13.95, 0.08)])
    run(
        h, "condensate", [(3.77, 12.44, 5.76), (3.77, 12.63, 5.75), (2.93, 12.63, 5.735), (2.93, 12.63, 0.26)]
    )  # below the window it cannot pass, so it goes down in the cupboard of the pipes
    run(h, "condensate", [(2.42, 3.51, 5.76), (2.42, 3.29, 5.75), (5.74, 3.29, 5.71), (5.74, 3.29, 3.60), (5.74, 2.56, 3.58), (5.83, 2.56, 3.58)])
    run(h, "air", d=0.15, when=BOTH if h == "L" else AFTER, points=[(2.53, 11.20, 2.53), (2.53, 11.20, 2.72), (2.53, 12.78, 2.72)])
    if h == "R":  # the ways through the wall for the later kitchen are there from the beginning, with a lid on each
        rod(h, "Selongsong udara dapur", ly.AIR, "Sleeve", (2.53, 12.46, 2.72), (2.53, 12.62, 2.72), 0.17)
        rod(h, "Selongsong gas dapur", ly.GEAR, "Sleeve", (2.20, 12.46, 0.98), (2.20, 12.62, 0.98), 0.04)
    a("Kipas buang KM bawah", t.extract(), 4.55, 6.55, CEIL_BATH, "back", "bath")
    run(h, "air", [(4.55, 6.55, 2.73), (4.55, 6.55, 2.80), (4.55, 4.94, 2.80)])
    a("Kipas buang KM atas", t.wall_extract(), 1.80, BACK - T, F2 + 2.45, "front", "upper bath")
    run(h, "air", [(1.80, 12.47, F2 + 2.45), (1.80, 12.70, F2 + 2.45)])
    # the damp of the wash leaves through the space under the roof, also when it rains and every window is shut
    a("Kipas buang jemuran", t.extract(), 2.02, 8.05, CEIL2, "front", "hall")
    run(h, "air", [(2.02, 8.05, 6.23), (2.02, 8.05, 6.80), (2.02, 12.72, 6.80)])


TRAY = {F1: 1.70, F2: 1.70}


def level(floor, y):
    return 6.226 if floor == F2 else 2.832 if y > 9.385 else 2.89


def electricity(h):
    P = lambda name, kind, u, y, z, w, tag, room, when=BOTH: put(h, name, kind, u, y, z, w, tag, room, when)
    P("Panel listrik", t.panel(), 2.75, 4.81, F1 + 1.35, "in", ly.POWER, "front")
    lights = {
        ("front", F1): [(1.70, 5.60, 12)],
        ("middle", F1): [],
        ("kitchen", F1): [(1.85, 10.90, 12), (1.75, 11.75, 9)],
        ("bath", F1): [(4.60, 5.80, 9)],
        ("bedroom", F1): [],
        ("hall", F2): [(1.10, 8.30, 9)],
        ("wash", F2): [(0.72, 9.85, 7)],
        ("upper bath", F2): [(1.40, 11.40, 9)],
        ("upper front", F2): [(1.30, 4.60, 9)],
        ("upper back", F2): [],
    }
    for (room, floor), spots in lights.items():
        for i, (u, y, w) in enumerate(spots, 1):
            z = CEILING[room]
            P(f"Lampu {room} {i}", t.lamp(w), u, y, z, "back", ly.LIGHT, room)
    for room, u, y, z in (
        ("front", 1.70, 6.30, CEIL1),
        ("middle", 1.30, 8.32, CEIL1),
        ("kitchen", 0.95, 10.95, CEIL_KITCHEN),
        ("bedroom", 4.10, 10.85, CEIL_KITCHEN),
        ("upper front", 3.10, 5.20, CEIL2),
        ("upper back", 4.00, 10.96, CEIL2),
    ):
        P(f"Kipas dan lampu {room}", t.fan(), u, y, z, "back", ly.LIGHT, room)
    if h == "R":
        P("Lampu ruang keluarga", t.wall_lamp(), OUTER, 8.98, F1 + 1.95, "in", ly.TODAY, "bay", TODAY)
        P("Kipas dinding ruang keluarga", t.wall_fan(), 5.05, 9.28, F1 + 2.10, "front", ly.TODAY, "bay", TODAY)
        P("Stopkontak TV keluarga", t.plate("Socket with shutter", "sockets", 150), 3.90, 7.32, F1 + 0.80, "back", ly.TODAY, "bay", TODAY)
        P("Stop data TV keluarga", t.plate("Data outlet", "", port="data", mat="Data cable"), 3.78, 7.32, F1 + 0.80, "back", ly.TODAY, "bay", TODAY)
    P("Lampu tangga", t.wall_lamp(), OUTER, 7.48, F2 + 0.30, "in", ly.LIGHT, "bay")  # reached from the landing
    P("Lampu mobil", t.wall_lamp(12, sensor=True), 3.12, HOOD, F1 + 1.95, "front", ly.LIGHT, "outside")
    P("Lampu teras", t.wall_lamp(12, sensor=True), 1.35, 4.50, F1 + 1.95, "front", ly.LIGHT, "outside")
    P("Lampu halaman", t.wall_lamp(), 1.525, BACK, F1 + 1.95, "back", ly.LIGHT, "outside")
    P("Lampu malam kamar bawah", t.night_lamp(), 2.65, 9.44, F1 + 0.30, "in", ly.LIGHT, "kitchen")
    P("Lampu malam tengah", t.night_lamp(), INNER, 7.42, F1 + 0.18, "out", ly.LIGHT, "middle")
    P("Lampu malam tempat tidur", t.night_lamp(), 2.75, 9.442, F1 + 0.18, "out", ly.LIGHT, "bedroom")
    P("Lampu malam KM bawah", t.night_lamp(), 3.30, 7.12, F1 + 0.18, "out", ly.LIGHT, "bath")
    P("Lampu malam selasar", t.night_lamp(), 0.92, 7.15, F2 + 0.15, "back", ly.LIGHT, "hall")
    P("Lampu malam ke KM", t.night_lamp(), 3.20, 7.11, F1 + 0.30, "in", ly.LIGHT, "front")
    # switches 1.0 m high, where a hand finds them at the handle and somebody who sits reaches them
    s = lambda name, u, y, floor, w, room: P(f"Saklar {name}", t.plate("Switch", "lights"), u, y, floor + 1.0, w, ly.SWITCH, room)
    s("masuk", 2.70, 4.63, F1, "back", "front")
    s("tengah", INNER, 7.42, F1, "out", "middle")
    s("dapur", 2.65, 9.44, F1, "in", "kitchen")
    s("dapur dari taman", INNER, 12.12, F1, "out", "kitchen")
    s("KM bawah", 3.20, 5.95, F1, "in", "front")
    s("kamar bawah", 2.99, 9.38, F1, "back", "bedroom")
    s("selasar", 0.60, 7.15, F2, "back", "hall")
    s("cuci", 1.25, 9.52, F2, "in", "wash")
    s("KM atas", 1.35, 9.56, F2, "out", "hall")
    s("kamar depan", 1.15, 7.05, F2, "front", "upper front")
    s("kamar belakang", 3.40, 9.45, F2, "back", "upper back")
    for room, name, floor, ys in (
        ("bedroom", "tidur bawah", F1, (10.02, 12.15)),
        ("upper front", "tidur depan", F2, (4.07, 6.33)),
        ("upper back", "tidur belakang", F2, (9.83, 12.09)),
    ):
        for i, y in enumerate(ys, 1):  # the light and the fan obey from the pillow
            P(f"Saklar {name} {i}", t.plate("Switch", "lights"), OUTER, y, floor + 0.70, "in", ly.SWITCH, room)
    # sockets with a shutter, 450 mm high; at the worktop 1.15 m
    k = lambda name, u, y, z, w, room, circuit="sockets", watts=150: P(
        f"Stopkontak {name}", t.plate("Socket with shutter", circuit, watts), u, y, z, w, ly.SWITCH, room
    )
    k("tamu", INNER, 6.85, F1 + 0.45, "out", "front")
    k("ruang tamu 2", 3.20, 6.00, F1 + 0.55, "in", "front")
    k("TV", INNER, 7.62, F1 + 0.55, "out", "middle")
    k("kulkas", INNER, 9.48, F1 + 1.75, "out", "middle", "kitchen", 0)
    k("dapur 1", 2.65, 11.58, F1 + 1.15, "in", "kitchen", "kitchen", 800)
    k("dapur 2", 2.65, 11.72, F1 + 1.15, "in", "kitchen", "kitchen", 800)
    k("meja samping", INNER, 8.72, F1 + 1.15, "out", "middle", "kitchen", 400)
    P("Stopkontak mesin cuci", t.plate("Socket with shutter, IP44, for the washing machine", ""), 0.63, 10.45, F2 + 1.45, "front", ly.SWITCH, "wash")
    P(
        "Sakelar pompa", t.plate("Isolator of the pump, IP65", ""), 5.08, BACK, F1 + 1.30, "back", ly.SWITCH, "outside"
    )  # dry under the canopy, from firm ground, in sight of the pump
    P(
        "Meter listrik",
        t.small("Electricity meter of the grid", "Dark metal", 0.16, 0.26, 0.10, ports=(("power", (0, 0, 0.13)),)),
        0.22,
        4.50,
        F1 + 1.45,
        "front",
        ly.POWER,
        "outside",
    )
    k("tempat tidur bawah 1", OUTER, 10.12, F1 + 0.70, "in", "bedroom")
    k("tempat tidur bawah 2", OUTER, 12.055, F1 + 0.70, "in", "bedroom")
    k("tempat tidur depan 1", OUTER, 4.18, F2 + 0.70, "in", "upper front")
    k("tempat tidur depan 2", OUTER, 6.22, F2 + 0.70, "in", "upper front")
    k("meja depan", 2.95, FRONT + T, F2 + 0.45, "back", "upper front")
    k("tempat tidur belakang 1", OUTER, 9.94, F2 + 0.70, "in", "upper back")
    k("tempat tidur belakang 2", OUTER, 11.98, F2 + 0.70, "in", "upper back")
    k("selasar", 1.10, 7.15, F2 + 0.45, "back", "hall")
    k("teras belakang", 5.20, BACK, F1 + 1.10, "back", "outside")
    k("mobil", 2.97, HOOD, F1 + 1.10, "front", "outside", "car", 0)
    n = lambda name, u, y, z, w, room: P(f"Stop data {name}", t.plate("Data outlet", "", port="data", mat="Data cable"), u, y, z, w, ly.NET, room)
    n("TV", INNER, 7.50, F1 + 0.55, "out", "middle")
    n("kamar bawah", OUTER, 9.90, F1 + 0.70, "in", "bedroom")
    n("kamar depan", 3.07, FRONT + T, F2 + 0.45, "back", "upper front")
    n("kamar belakang", OUTER, 9.70, F2 + 0.70, "in", "upper back")
    P("Router di selasar", t.router(), 0.75, 7.15, F2 + 1.80, "back", ly.NET, "hall")
    P("Alarm panas dapur", t.alarm(heat=True), 2.52, 9.55, CEIL_KITCHEN, "back", ly.NET, "kitchen")
    call = lambda what, half="White": t.small(f"{what}, battery and radio", half, parts=[block("battery", "Dark metal", -0.02, 0.02, 0.025, 0.03, -0.02, 0.02)])
    P("Tombol panggil kamar bawah", call("Call button"), OUTER, 10.18, F1 + 1.10, "in", ly.NET, "bedroom")
    P("Penerima panggilan", call("Chime for the call buttons"), 1.10, 7.15, F2 + 1.80, "back", ly.NET, "hall")
    # away from the breath of the air conditioners and of the fans
    for room, u, y, z in (
        ("front", 0.55, 4.98, CEIL1),
        ("bedroom", 2.85, 9.48, CEIL_KITCHEN),
        ("hall", 1.30, 7.55, CEIL2),
        ("upper front", 1.55, 6.55, CEIL2),
        ("upper back", 2.73, 9.60, CEIL2),
    ):
        P(f"Alarm asap {room}", t.alarm(), u, y, z, "back", ly.NET, room)


def cables(h):
    """From each device up to just above the ceiling, across to the tray, and along it to the panel or the router"""
    u0 = TRAY[F1]
    tray = lambda name, y0, y1, z, u=u0: bx(h, name, ly.POWER, "Steel", u - 0.05, u + 0.05, y0, y1, z - 0.012, z + 0.012)
    tray("Rak kabel bawah 1", 4.70, 9.42, 2.89)
    bx(h, "Rak kabel bawah 2", ly.POWER, "Steel", u0 - 0.05, u0 + 0.05, 9.40, 9.42, 2.82, 2.89)
    tray("Rak kabel bawah 3", 9.40, 12.45, 2.832)
    tray("Rak kabel atas", 3.60, 12.46, 6.226)
    done = set()
    for q in [q for q in UNITS if q.half == h]:
        for what, p in q.kind.ports:
            if what not in ("power", "data"):
                continue
            at_back, before = q.at(p)[1] >= BACK - 1e-6, q.at(p)[1] <= HOOD + 1e-6
            x, y, z = np.array(q.at(p)) - (0.012 * np.array(q.M)[:3, 1] if abs(p[1]) < 1e-9 and q.kind.held != "ceiling" else 0)  # in the wall behind it
            u = abs(x - 6.0)
            floor = F1 if z < 3.35 else F2
            top = level(floor, y)
            spot = (q.name, what)
            if spot in done:
                continue
            done.add(spot)
            path = [(u, y, z)]
            if q.room == "outside" and at_back:  # through the back wall
                path += [(u, BACK + 0.02, z)] if abs(y - BACK) > 0.05 else []
                if y > 13.0:  # in the yard: along the wall at the side, and up at the house
                    path = (
                        [(u, y, z), (u, y, 2.30), (5.86, y, 2.30), (5.86, BACK + 0.03, 2.30), (5.15, BACK + 0.03, 2.30)]
                        if u > 5
                        else [(u, y, z), (u, y, 2.33), (5.86, y, 2.33), (5.86, BACK + 0.05, 2.33), (5.05, BACK + 0.05, 2.33)]
                    )
                    u = path[-1][0]
                    y = path[-1][1]
                path += [(u, path[-1][1], 2.72), (u, 12.53, 2.72), (u, 12.53, level(F1, 12.44)), (u, 12.44, level(F1, 12.44))]  # up inside the wall
                y, top = 12.44, level(F1, 12.44)
            elif q.room == "outside" and before and z < 3:
                back = 4.565 if u < 2.75 else 5.115
                path += [(u, back, z)]
                y, top = back, level(F1, back)
            elif q.room == "outside":
                path += [(5.30, y, z), (5.30, FRONT + 0.065, z), (5.30, FRONT + 0.065, 6.12)]
                u, y, top = 5.30, FRONT + 0.065, level(F2, 4)
            y_ = min(max(y, 4.72 if top < 3.3 else 3.62), 12.44)
            if (
                q.room == "bay" and floor == F1 and 7.40 < y < 9.27
            ):  # no ceiling hides it there: along the wall at the side, and across inside the wall of the bedroom
                y_ = 9.33
            path += [(u, y, top), (u, y_, top), (u0, y_, top)]
            run(h, what, path, when=q.when)
    # panel and riser to the upper floor
    run(h, "power", [(2.795, 4.81, F1 + 1.75), (2.795, 4.81, 2.89), (u0, 4.81, 2.89)], 0.04)
    for what, y in (("power", 9.60), ("data", 9.64)):
        run(h, what, [(u0, y, 2.832), (1.30, y, 2.832), (1.30, y, 6.226), (u0, y, 6.226)], 0.03)


def links():
    """What joins the halves today, and is taken out at the split: water behind the house, one meter for electricity, the network"""
    for name, tag, mat, y, z, d in (
        ("Sambungan air antar unit", ly.TODAY, "Pipe cold", 14.86, 0.62, 0.025),
        ("Sambungan listrik antar unit", ly.TODAY, "Cable", 5.20, 2.89, 0.04),
        ("Sambungan data antar unit", ly.TODAY, "Data cable", 9.64, 6.226, 0.016),
    ):
        u = {"Sambungan air antar unit": 3.05, "Sambungan listrik antar unit": 1.70, "Sambungan data antar unit": 1.70}[name]
        from solids import box

        box("S", name, tag, mat, x_of("L", u), x_of("R", u), y - d / 2, y + d / 2, z - d / 2, z + d / 2)
    for h in "LR":
        run(h, "cold", [(3.05, 14.59, 0.62), (3.05, 14.86, 0.62)], when=TODAY)
        bx(h, "Keran henti antar unit", ly.TODAY, "Red", 0.30, 0.36, 14.83, 14.89, 0.59, 0.65)


def build():
    for h in "LR":
        water(h)
        waste(h)
        rain(h)
        gear(h)
        cooling(h)
        electricity(h)
    for h in "LR":
        cables(h)
    links()
    SOURCES.update(
        cold="Pompa",
        hot="Pemanas air",
        main="Meter air",
        waste="Tangki septik",
        rain="Saluran depan",
        gas="Kotak gas",
        refrigerant="AC luar",
        condensate="",
        air="",
        power="Panel listrik",
        data="Router",
    )
    for h in "LR":
        sums = {}
        for q in UNITS:
            if q.half == h and q.kind.circuit:
                floor = "" if q.kind.circuit in ("kitchen", "laundry", "pump", "car") else " bawah" if q.at((0, 0, 0))[2] < 3.3 else " atas"
                name = q.name.replace("AC luar ", "AC ") if q.kind.circuit == "AC" else q.kind.circuit + floor
                if q.kind.circuit == "AC" and not q.name.startswith("AC luar"):
                    continue
                sums[name] = sums.get(name, 0) + (0 if q.when == TODAY and h == "L" and "Kulkas" in q.name else q.kind.watts)
        for name, watts in sums.items():
            CIRCUITS[f"{h} {name}"] = (h, 16 if any(k in name for k in ("kitchen", "laundry", "car")) else 10, watts)
