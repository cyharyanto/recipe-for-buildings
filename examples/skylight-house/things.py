"""What stands, hangs and works in the home. Each thing says what it is, how large such things are sold, and what it needs at its border.

Own axes: x along the wall with 0 in the middle, y away from the wall, z up. Sizes in metres. Where a size comes from stands in SOURCES and at each kind.
"""

import math

from solids import block, drum, side, solid
from units import Kind, define

FAB, WHT, DRK, WOD, STL, SAGE, GLS, STN, GRN, PLA = "Fabric", "White", "Dark metal", "Timber", "Steel", "Sofa", "Glass", "Stone", "Plant", "Plastic"
S = dict(
    bed="IKEA MALM frames, sold in Indonesia: 1.76 x 2.09 m around a mattress of 160 x 200",
    car="Toyota Avanza: 4.395 x 1.730 x 1.700 m (Auto2000); 1.95 m with its mirrors is our own estimate",
    fridge="LG GN-B312, 315 litres: 0.600 x 0.710 x 1.640 m (LG Indonesia)",
    tank="Penguin Slim Tank SL 70, 700 litres: 1.740 x 0.510 x 1.140 m, 31 kg (Penguin catalogue, April 2026)",
    human="a seated person and a chair pushed back take 0.75 m from the edge of the table: our own measure, a common one in design guides",
    common="a common size, of no maker in particular",
    single="IKEA MALM frames, sold in Indonesia: 1.05 x 2.09 m around a mattress of 90 x 200",
    washer="LG FB1208S6W, front loader of 8 kg: 0.600 x 0.565 x 0.850 m (page of a shop in Indonesia)",
    ac_out="LG E06SV5, 1/2 PK inverter with R32: 0.717 x 0.230 x 0.497 m (LG Indonesia); drawn with room for others. 150 mm of air behind it is our own margin",
    ac_in="LG E06SV5, 1/2 PK inverter with R32: 0.756 x 0.184 x 0.265 m (LG Indonesia); drawn with room for others",
    heater="Ariston Andris R, 15 litres: 0.360 x 0.346 x 0.360 m (data sheet of the maker, as a search quotes it; a shop says 385 mm high); its safety valve drips where one sees it",
    pump="Panasonic GA-200FA, booster of 200 W that draws 460 W at most: 0.178 x 0.219 x 0.199 m (page of the maker, as a search quotes it)",
    scooter="Honda BeAT: 1.876 x 0.669 x 1.080 m (several shops, as a search quotes them)",
    hob="hob of 600 mm for a cut-out of 560 x 490 mm, a common size. Many hobs with two burners sold in Indonesia are 730 to 780 mm wide: they do not fit here",
    toilet="cistern of 4.5 and 3 litres; a common size. An outlet to the wall has to be asked for: most toilets in the shops let down through the floor",
    septic="2.1 m3 for five people is what papers quote from SNI 2398:2017; 1.10 x 1.70 x 1.45 m outside holds that, cast on site or made with its filter inside. The round one for five to six people that a search shows, 1.10 m across, goes in as well and holds 1.2 m3 only",
)
SEAT = 0.75  # from the edge of a table to the back of an occupied chair
MAKE = 0.60  # beside a bed, to change its sheets


def legs(x0, x1, y0, y1, h, t=0.05, mat=WOD, z=0.0):
    pts = ((x0, y0), (x1 - t, y0), (x0, y1 - t), (x1 - t, y1 - t))
    return [block(f"leg {i}", mat, x, x + t, y, y + t, z, h) for i, (x, y) in enumerate(pts, 1)]


# ---- furniture
def divan(mattress, one_side=MAKE, other=MAKE):
    """A box with its mattress, no wider than the mattress: the usual bed in Indonesia, and 160 mm less in the way of a wheelchair"""
    m = mattress / 2
    comp = define(
        f"Bed {mattress * 100:.0f} x 200, divan",
        [
            block("head", WOD, -m, m, 0, 0.04, 0, 1.0),
            block("box", FAB, -m, m, 0.04, 2.04, 0.12, 0.30),
            block("mattress", FAB, -m, m, 0.04, 2.04, 0.30, 0.50),
            *legs(-m + 0.05, m - 0.05, 0.10, 1.98, 0.12),
            *(block(f"pillow {n}", FAB, s * m / 2 - 0.3, s * m / 2 + 0.3, 0.06, 0.46, 0.50, 0.62) for n, s in ((1, -1), (2, 1))),
        ],
    )
    spaces = (
        ("use", "to change the sheets, and beside a chair with wheels", (-m - one_side, -m, 0.45, 2.04, 0.02, 1.9)),
        ("use", "to change the sheets", (m, m + other, 0.45, 2.04, 0.02, 1.9)),
    )
    return Kind(comp, spaces=spaces, source="divan and spring mattress of 140 x 200, a common size in shops in Indonesia", size=(mattress, 2.04, 1.0))


def bed(wide, mattress, one_side=MAKE, other=MAKE):
    w = wide / 2
    m = mattress / 2
    pillows = (
        [block("pillow", FAB, -0.3, 0.3, 0.06, 0.46, 0.50, 0.62)]
        if mattress < 1.3
        else [block(f"pillow {n}", FAB, s * m / 2 - 0.3, s * m / 2 + 0.3, 0.06, 0.46, 0.50, 0.62) for n, s in ((1, -1), (2, 1))]
    )
    comp = define(
        f"Bed {mattress * 100:.0f} x 200, frame {wide * 1000:.0f} x 2090",
        [
            block("head", WOD, -w, w, 0, 0.04, 0, 1.0),
            block("frame", WOD, -w, w, 0.04, 2.09, 0.08, 0.30),
            block("mattress", FAB, -m, m, 0.05, 2.05, 0.30, 0.50),
            *pillows,
        ],
    )
    # the sheets are reached from the free half of the side; at a wall the head end counts less than the way along it
    spaces = [
        ("use", "to change the sheets", (-w - one_side, -w, 0.45, 2.09, 0.02, 1.9)),
        ("use", "to change the sheets", (w, w + other, 0.45, 2.09, 0.02, 1.9)),
    ]
    if one_side == 0:
        spaces = spaces[1:]
    if other == 0:
        spaces = spaces[:1]
    return Kind(comp, spaces=tuple(spaces), source=S["bed"] if mattress > 1.2 else S["single"], size=(wide, 2.09, 1.0))


def wardrobe(w, d=0.60, h=2.35):
    n = max(2, round(w / 0.8))
    k = w / n
    comp = define(
        f"Wardrobe {w * 1000:.0f} x {d * 1000:.0f} x {h * 1000:.0f}, sliding doors",
        [block("body", WHT, -w / 2, w / 2, 0, d - 0.03, 0, h)]
        + [
            block(
                f"door {i + 1}",
                WOD,
                max(-w / 2, -w / 2 + i * k - 0.02),
                min(w / 2, -w / 2 + (i + 1) * k + 0.02),
                *((d - 0.03, d - 0.016) if i % 2 else (d - 0.014, d)),
                0.05,
                h - 0.03,
            )
            for i in range(n)
        ],
    )
    return Kind(
        comp,
        spaces=(("use", "to stand before the open wardrobe", (-w / 2, w / 2, d, d + 0.60, 0.02, 1.9)),),
        source="built in, from boards 600 mm deep",
        size=(w, d, h),
        stores=0.85 * w * d * h,
    )


def shelves(w, d, h, what="Shelves", doors=False):
    n = max(3, round(h / 0.42))
    comp = define(
        f"{what} {w * 1000:.0f} x {d * 1000:.0f} x {h * 1000:.0f}{', with doors' if doors else ''}",
        [block("side 1", WOD, -w / 2, -w / 2 + 0.02, 0, d, 0, h), block("side 2", WOD, w / 2 - 0.02, w / 2, 0, d, 0, h)]
        + [
            block(f"shelf {i + 1}", WOD, -w / 2 + 0.02, w / 2 - 0.02, 0, d, z, z + 0.02)
            for i, z in enumerate([0.06 + (h - 0.08) * i / n for i in range(n + 1)])
        ]
        + ([block(f"door {i + 1}", WOD, -w / 2 + i * w / 2 + 0.002, i * w / 2 - 0.002, d, d + 0.02, 0.04, h - 0.01) for i in range(2)] if doors else []),
    )
    return Kind(
        comp, spaces=(("use", "to reach the shelves", (-w / 2, w / 2, d, d + 0.60, 0.02, 1.9)),), source="built in", size=(w, d, h), stores=0.85 * w * d * h
    )


def bench(w, d=0.40):
    """To sit down and change shoes, with a rest for the arm at both ends. The shoes stand below it"""
    k = w / 2
    ends = [
        q
        for n, s in ((1, -1), (2, 1))
        for q in (
            block(f"side {n}", WOD, *sorted((s * k, s * (k - 0.03))), 0, d, 0, 0.68),
            block(f"arm {n}", WOD, *sorted((s * k, s * (k - 0.06))), 0, d, 0.68, 0.71),
        )
    ]
    comp = define(
        f"Shoe bench {w * 1000:.0f} x {d * 1000:.0f} x 450 with arm rests",
        [
            *ends,
            block("seat", WOD, -k + 0.03, k - 0.03, 0, d, 0.42, 0.45),
            *(block(f"shelf {i}", WOD, -k + 0.03, k - 0.03, 0, d, z, z + 0.02) for i, z in ((1, 0.05), (2, 0.23))),
        ],
    )
    return Kind(
        comp,
        spaces=(("use", "to sit and change shoes", (-k, k, d, d + 0.60, 0.02, 1.3)),),
        held="ground",
        source="built in, bolted to the floor",
        size=(w, d, 0.71),
        stores=0.85 * w * d * 0.36,
    )


def sofa(w, d=0.85):
    k = w / 2
    comp = define(
        f"Sofa {w * 1000:.0f} x {d * 1000:.0f}",
        [
            block("base", SAGE, -k + 0.12, k - 0.12, 0.05, d, 0.10, 0.30),
            block("seat", SAGE, -k + 0.12, k - 0.12, 0.25, d, 0.30, 0.45),
            block("back", SAGE, -k + 0.12, k - 0.12, 0.05, 0.25, 0.30, 0.82),
            block("arm 1", SAGE, -k, -k + 0.12, 0.05, d, 0.10, 0.60),
            block("arm 2", SAGE, k - 0.12, k, 0.05, d, 0.10, 0.60),
        ]
        + legs(-k + 0.02, k - 0.02, 0.07, d - 0.02, 0.10, 0.05, DRK),
    )
    return Kind(comp, spaces=(("use", "knees and feet of who sits there", (-k + 0.12, k - 0.12, d, d + 0.45, 0.02, 1.2)),), size=(w, d, 0.82))


def dining_bench(w=1.40, d=0.45):
    """Along a wall, so that nobody has to push a chair back on that side"""
    k = w / 2
    comp = define(
        f"Dining bench {w * 1000:.0f} x {d * 1000:.0f}",
        [block("seat", WOD, -k, k, 0.05, d, 0.42, 0.46), block("back", WOD, -k, k, 0.0, 0.05, 0.42, 0.88), *legs(-k + 0.05, k - 0.05, 0.06, d - 0.04, 0.42)],
    )
    return Kind(comp, size=(w, d, 0.88))


def armchair():
    k = 0.36
    comp = define(
        "Armchair 720 x 760",
        [
            block("seat", SAGE, -k, k, 0.05, 0.76, 0.12, 0.42),
            block("back", SAGE, -k, k, 0.05, 0.22, 0.42, 0.82),
            *legs(-k + 0.03, k - 0.03, 0.08, 0.73, 0.12, 0.04, WOD),
        ],
    )
    return Kind(comp, spaces=(("use", "knees and feet", (-k, k, 0.76, 1.15, 0.02, 1.2)),), size=(0.72, 0.76, 0.82))


def low_table(w=0.9, d=0.5):
    return Kind(
        define(f"Low table {w * 1000:.0f} x {d * 1000:.0f}", [block("top", WOD, -w / 2, w / 2, 0, d, 0.36, 0.40), *legs(-w / 2, w / 2, 0, d, 0.36, 0.04)]),
        size=(w, d, 0.40),
    )


def table(w, d):
    """A small one stands on a foot in the middle, so that no knee meets a leg"""
    m = d / 2
    foot = [block("foot", DRK, -0.30, 0.30, m - 0.14, m + 0.14, 0, 0.03), block("column", DRK, -0.05, 0.05, m - 0.05, m + 0.05, 0.03, 0.71)]
    return Kind(
        define(
            f"Table {w * 1000:.0f} x {d * 1000:.0f} x 750",
            [block("top", WOD, -w / 2, w / 2, 0, d, 0.71, 0.75), *(foot if 0.9 < w < 1.3 else legs(-w / 2, w / 2, 0, d, 0.71, 0.06))],
        ),
        size=(w, d, 0.75),
    )


def chair():
    """Its wall is the edge of the table: y runs from the table to the back of who sits there."""
    comp = define(
        "Chair 440 x 500, tucked in",
        [
            block("seat", WOD, -0.22, 0.22, -0.20, 0.22, 0.43, 0.46),
            block("back", WOD, -0.22, 0.22, 0.22, 0.25, 0.46, 0.84),
            *legs(-0.21, 0.21, -0.18, 0.23, 0.43, 0.035),
        ],
    )
    return Kind(
        comp,
        spaces=(("use", "somebody sits here with the chair pushed back", (-0.24, 0.24, 0.0, SEAT, 0.02, 1.3)),),
        source=S["human"],
        size=(0.44, 0.50, 0.84),
    )


def desk(w=1.2, d=0.6):
    comp = define(
        f"Desk {w * 1000:.0f} x {d * 1000:.0f} x 750 with a chair",
        [
            block("top", WOD, -w / 2, w / 2, 0, d, 0.72, 0.75),
            *legs(-w / 2, w / 2, 0, d, 0.72, 0.05),
            block("chair seat", FAB, -0.22, 0.22, d - 0.1, d + 0.34, 0.42, 0.48),
            block("chair back", FAB, -0.22, 0.22, d + 0.34, d + 0.38, 0.48, 0.88),
            block("chair foot", DRK, -0.04, 0.04, d + 0.08, d + 0.16, 0, 0.42),
        ],
    )
    return Kind(
        comp,
        spaces=(("use", "somebody sits here with the chair pushed back", (-0.3, 0.3, d + 0.38, d + SEAT, 0.02, 1.3)),),
        source=S["human"],
        size=(w, d, 0.75),
    )


def tv(inch=50, beside=0.10):
    w, h = inch * 0.0254 * 0.872, inch * 0.0254 * 0.49
    comp = define(
        f"TV {inch} inch on a cabinet, both on brackets in the wall",
        [
            block("cabinet", WOD, -w / 2 - beside, w / 2 + beside, 0, 0.35, 0.12, 0.45),
            block("feet", DRK, -w / 2, w / 2, 0.05, 0.30, 0, 0.12),
            block("screen", DRK, -w / 2, w / 2, 0.02, 0.08, 0.62, 0.62 + h),
            block("bracket 1", STL, -0.15, 0.15, 0.0, 0.02, 0.80, 0.95),
            block("bracket 2", STL, -0.05, 0.05, 0.0, 0.02, 0.36, 0.42),
        ],
    )
    return Kind(
        comp, ports=(("power", (w / 2 + 0.01, 0, 0.52)), ("data", (w / 2 + 0.01, 0, 0.58))), size=(w + 2 * beside, 0.35, 1.2), watts=100, circuit="sockets"
    )


def tv_on_wall(inch=40):
    w, h = inch * 0.0254 * 0.872, inch * 0.0254 * 0.49
    comp = define(
        f"TV {inch} inch on the wall",
        [block("bracket", STL, -0.15, 0.15, 0, 0.03, 1.10, 1.30), block("screen", DRK, -w / 2, w / 2, 0.03, 0.08, 0.95, 0.95 + h)],
    )
    return Kind(comp, ports=(("power", (-0.2, 0, 1.0)), ("data", (-0.2, 0, 1.06))), held="wall", size=(w, 0.08, h), watts=80, circuit="sockets")


def plant(r=0.18, h=1.3):
    return Kind(
        define(f"Plant in a pot {r * 2000:.0f} wide", [drum("pot", STN, 0, r, r, 0, 0.35), drum("leaves", GRN, 0, r, r * 0.9, 0.35, h, 9)]),
        size=(2 * r, 2 * r, h),
    )


# ---- kitchen
def worktop(w, d=0.60, what="Kitchen cabinet", blind=False):
    """blind: in a corner, opened through the cabinet beside it. Washed dishes drip there on a board that falls to the sink"""
    front = "panel, fixed" if blind else "doors"
    end = w / 2 - (0.08 if blind else 0)  # the pipes pass behind it, along the other wall
    comp = define(
        f"{what} {w * 1000:.0f} x {d * 1000:.0f} x 860{', corner with a draining board, open to the sink cabinet' if blind else ''}",
        [
            *([block("draining board", STL, -w / 2 + 0.04, w / 2 - 0.04, 0.06, d - 0.06, 0.86, 0.872)] if blind else []),
            block("body", WHT, -w / 2, end, 0.07, d - 0.03, 0.10, 0.82),
            block("plinth", DRK, -w / 2, end, 0.07, d - 0.08, 0, 0.10),
            block(front, WOD, -w / 2 + 0.003, end - 0.003, d - 0.03, d - 0.01, 0.11, 0.81),
            block("top", STN, -w / 2, w / 2, 0, d, 0.82, 0.86),
        ],
    )
    return Kind(
        comp,
        spaces=() if blind else (("use", "to work and to open the doors", (-w / 2, w / 2, d, d + 0.75, 0.02, 1.9)),),
        source="cabinets of 600 mm depth, a common module",
        size=(w, d, 0.86),
        stores=0.8 * w * 0.5 * 0.7,
    )


def sink(w=0.60, d=0.60):
    r = w / 2
    comp = define(
        f"Sink cabinet {w * 1000:.0f} x {d * 1000:.0f}",
        [
            block("side 1", WHT, -r, -r + 0.02, 0.08, 0.14, 0.10, 0.82),  # no more than a strip: through here one reaches into the corner
            block("side 2", WHT, r - 0.02, r, 0.08, d - 0.03, 0.10, 0.82),
            block("floor", WHT, -r, r, 0.08, d - 0.03, 0.08, 0.10),
            block("plinth", DRK, -r, r, 0.08, d - 0.08, 0, 0.08),
            block("doors", WOD, -r + 0.003, r - 0.003, d - 0.03, d - 0.01, 0.11, 0.81),
            solid(
                "top",
                STN,
                [(-r, 0, 0.82), (r, 0, 0.82), (r, d, 0.82), (-r, d, 0.82)],
                (0, 0, 0.04),
                [[(-0.21, 0.12, 0.82), (0.21, 0.12, 0.82), (0.21, 0.49, 0.82), (-0.21, 0.49, 0.82)]],
            ),
            block("bowl", STL, -0.21, 0.21, 0.12, 0.49, 0.64, 0.655),
            block("tap", STL, -0.015, 0.015, 0.05, 0.08, 0.86, 1.12),
            block("spout", STL, -0.012, 0.012, 0.08, 0.26, 1.09, 1.115),
            drum("trap", PLA, 0, 0.30, 0.035, 0.40, 0.64),
        ],
    )
    return Kind(
        comp,
        ports=(("cold", (0.10, 0.02, 0.50)), ("waste", (0.0, 0.30, 0.42))),
        spaces=(("use", "to wash up", (-r, r, d, d + 0.75, 0.02, 1.9)), ("wet", "splashes of the tap", (-0.55, 0.55, -0.1, d + 0.30, 0.0, 2.25))),
        source="cabinet of 600 x 600 mm, a common module",
        size=(w, d, 1.12),
    )


def hob(w=0.60, d=0.60):
    r = w / 2
    comp = define(
        f"Gas hob 600 with a guard at its edge, on a cabinet {w * 1000:.0f} x {d * 1000:.0f}",
        [
            block("body", WHT, -r, r, 0.06, d - 0.03, 0.10, 0.82),
            block("plinth", DRK, -r, r, 0.06, d - 0.08, 0, 0.10),
            block("doors", WOD, -r + 0.003, r - 0.003, d - 0.03, d - 0.01, 0.11, 0.81),
            block("top", STN, -r, r, 0, d, 0.82, 0.86),
            block("burners", DRK, -0.28, 0.28, 0.06, 0.52, 0.86, 0.90),
            block("guard", STL, -r + 0.01, r - 0.01, d - 0.03, d - 0.02, 0.86, 0.98),
        ],
    )
    return Kind(
        comp,
        ports=(("gas", (0.0, 0.0, 0.70)),),
        spaces=(("use", "to cook", (-r, r, d, d + 0.75, 0.02, 1.9)),),
        apart=(("window", 0.0),),
        source=S["hob"],
        size=(w, d, 0.90),
    )


def hood(w=0.60):
    comp = define(
        f"Hood {w * 1000:.0f}, with a duct to the outside",
        [block("body", STL, -w / 2, w / 2, 0, 0.48, 1.55, 1.63), block("chimney", STL, -0.11, 0.11, 0, 0.24, 1.63, 2.545)],
    )
    return Kind(comp, ports=(("power", (0.18, 0, 1.70)), ("air", (0, 0.12, 2.28))), held="wall", size=(w, 0.48, 0.75), watts=150, circuit="kitchen")


def wall_cabinet(w, d=0.35, z0=1.45, z1=2.35):
    comp = define(
        f"Wall cabinet {w * 1000:.0f} x {d * 1000:.0f} x {(z1 - z0) * 1000:.0f}",
        [block("body", WHT, -w / 2, w / 2, 0, d - 0.02, z0, z1), block("doors", WOD, -w / 2 + 0.003, w / 2 - 0.003, d - 0.02, d, z0 + 0.003, z1 - 0.003)],
    )
    return Kind(comp, held="wall", size=(w, d, z1 - z0), stores=0.85 * w * d * (z1 - z0))


def fridge():
    comp = define(
        "Fridge 600 x 710 x 1640",
        [
            block("body", STL, -0.30, 0.30, 0.05, 0.70, 0.03, 1.64),
            block("door low", WHT, -0.298, 0.298, 0.70, 0.76, 0.05, 1.12),
            block("door high", WHT, -0.298, 0.298, 0.70, 0.76, 1.13, 1.63),
            *legs(-0.28, 0.28, 0.08, 0.66, 0.03, 0.04, DRK),
        ],
    )
    return Kind(
        comp,
        ports=(("power", (0.22, 0, 1.75)),),
        spaces=(
            ("move", "its door opens and somebody stands there", (-0.30, 0.30, 0.76, 1.40, 0.02, 1.7)),
            ("care", "warm air rises behind and above it", (-0.30, 0.30, 0.0, 0.05, 0.1, 1.64)),
            ("care", "warm air leaves above it", (-0.30, 0.30, 0.0, 0.70, 1.65, 1.85)),
        ),
        source=S["fridge"],
        size=(0.60, 0.71, 1.64),
        watts=60,
        circuit="kitchen",
    )


def pantry(w, d=0.60, h=2.35):
    k = wardrobe(w, d, h)
    comp = define(
        f"Pantry {w * 1000:.0f} x {d * 1000:.0f} x {h * 1000:.0f}",
        [block("body", WHT, -w / 2, w / 2, 0, d - 0.02, 0, h), block("doors", WOD, -w / 2 + 0.003, w / 2 - 0.003, d - 0.02, d, 0.06, h - 0.02)],
    )
    return Kind(comp, spaces=k.spaces, source=k.source, size=k.size, stores=k.stores)


# ---- bath
def toilet(at_hand=False, cold=0.25):
    """at_hand: the spray hangs beside the knee, for somebody who cannot turn round"""
    spray = block("spray", STL, 0.285, 0.312, 0.34, 0.38, 0.60, 0.74) if at_hand else block("spray", STL, 0.24, 0.27, 0.0, 0.05, 0.48, 0.62)
    holder = [block("holder of the spray", STL, 0.294, 0.303, 0.0, 0.34, 0.62, 0.63)] if at_hand else []
    comp = define(
        f"Toilet with cistern, outlet to the wall, 380 x 700{', spray beside the knee' if at_hand else ''}",
        [
            block("cistern", WHT, -0.19, 0.19, 0.0, 0.17, 0.38, 0.80),
            block("foot", WHT, -0.12, 0.12, 0.05, 0.60, 0, 0.30),
            block("bowl", WHT, -0.18, 0.18, 0.17, 0.70, 0.30, 0.42),
            block("seat", WHT, -0.185, 0.185, 0.19, 0.70, 0.42, 0.45),
            spray,
            *holder,
        ],
    )
    return Kind(
        comp,
        ports=(("cold", (cold, 0, 0.45)), ("soil", (0, 0.05, 0.18))),
        spaces=(("use", "to sit, and to help somebody", (-0.38, 0.38, 0.70, 1.20, 0.02, 1.9)),),
        source=S["toilet"],
        size=(0.38, 0.70, 0.80),
    )


def rail(L, name="Grab rail"):
    comp = define(
        f"{name} {L * 1000:.0f}",
        [
            block("bar", STL, -L / 2, L / 2, 0.045, 0.077, -0.016, 0.016),
            block("foot 1", STL, -L / 2, -L / 2 + 0.05, 0.002, 0.045, -0.025, 0.025),
            block("foot 2", STL, L / 2 - 0.05, L / 2, 0.002, 0.045, -0.025, 0.025),
            block("plate", "Wall", -L / 2 - 0.08, L / 2 + 0.08, -0.018, 0.002, -0.10, 0.10),
        ],
    )
    return Kind(comp, held="wall", source="bar of 32 mm, 45 mm from the wall", size=(L, 0.077, 0.05))


def fold_rail():
    comp = define(
        "Fold-down support rail 700",
        [
            block("upper bar, folds up", STL, -0.016, 0.016, 0.02, 0.70, 0.70, 0.732),
            block("lower bar, folds up", STL, -0.016, 0.016, 0.02, 0.62, 0.56, 0.592),
            block("front, folds up", STL, -0.016, 0.016, 0.67, 0.70, 0.60, 0.70),
            block("plate", STL, -0.05, 0.05, 0.0, 0.02, 0.52, 0.80),
        ],
    )
    return Kind(comp, held="wall", source="rail of 700 mm that folds up; a common size", size=(0.1, 0.70, 0.3))


def basin(w=0.50, d=0.42, seated=False, hot=-0.10):
    """seated: a mirror that begins just above the tap, for somebody who sits; otherwise a cabinet behind a mirror"""
    k = w / 2
    above = block("mirror", GLS, -k, k, 0, 0.01, 0.98, 1.88) if seated else block("mirror cabinet", GLS, -k, k, 0, 0.12, 1.20, 1.85)
    comp = define(
        f"Basin {w * 1000:.0f} x {d * 1000:.0f} with {'a low mirror' if seated else 'mirror cabinet'}",
        [
            solid(
                "bowl",
                WHT,
                [(-k, 0, 0.72), (k, 0, 0.72), (k, d, 0.72), (-k, d, 0.72)],
                (0, 0, 0.13),
                [[(-k + 0.05, 0.10, 0.72), (k - 0.05, 0.10, 0.72), (k - 0.05, d - 0.05, 0.72), (-k + 0.05, d - 0.05, 0.72)]],
            ),
            block("bottom", WHT, -k + 0.05, k - 0.05, 0.10, d - 0.05, 0.72, 0.74),
            block("tap", STL, -0.015, 0.015, 0.04, 0.07, 0.85, 0.97),
            block("lever", STL, -0.012, 0.012, 0.07, 0.17, 0.95, 0.97),
            drum("trap", STL, 0, 0.12, 0.03, 0.50, 0.72),
            above,
        ],
    )
    return Kind(
        comp,
        ports=(("cold", (-hot, 0, 0.55)), ("hot", (hot, 0, 0.55)), ("waste", (0, 0.12, 0.52))),
        spaces=(
            ("use", "to wash", (-0.33, 0.33, d, d + 0.55, 0.02, 1.9)),
            ("wet", "splashes of the tap", (-w / 2 - 0.30, w / 2 + 0.30, -0.05, d + 0.30, 0.0, 2.25)),
        ),
        held="wall",
        source="a common size; free below for a chair with wheels",
        size=(w, d, 0.13),
    )


def shower(w=0.95, d=1.10, seated=False):
    """Fixed to the wall behind it: tap, and hand shower on a rail. seated: it hangs where somebody who sits takes it"""
    hangs = 1.12 if seated else 1.90  # where the hand that takes it can be
    parts = [
        block("rail", STL, 0.20, 0.224, 0.075, 0.099, 0.96, 1.95),
        block("hand shower", STL, 0.17, 0.254, 0.099, 0.18, hangs, hangs + 0.06),
        block("mixer", STL, 0.05, 0.37, 0.0, 0.07, 0.96, 1.02),
    ]
    parts += [block("cover before the pipes", WHT, 0.07, 0.37, 0.0, 0.055, 1.02, 2.28)]  # nobody touches the hot one
    comp = define(f"Shower {w * 1000:.0f} x {d * 1000:.0f}{', hand shower for who sits' if seated else ''}", parts)
    return Kind(
        comp,
        ports=(("cold", (0.12, 0, 0.99)), ("hot", (0.30, 0, 0.99))),
        spaces=(
            ("use", "to shower, also with a child or a helper", (-w / 2, w / 2, 0.19, d, 0.5, 1.9)),
            ("wet", "the shower, and 600 mm around it", (-w / 2 - 0.60, w / 2 + 0.60, -0.05, d + 0.60, 0.0, 2.25)),
        ),
        held="wall",
        source="thermostat that stops at 38 degrees; a common size",
        size=(0.32, 0.18, 1.3),
    )


def shower_seat():
    """On the wall beside the tap, so that who sits there reaches it with an arm stretched forward"""
    comp = define(
        "Folding shower seat 420 x 400",
        [block("folding seat", WOD, -0.21, 0.21, 0.02, 0.42, 0.46, 0.49), block("plate", STL, -0.18, 0.18, 0.0, 0.02, 0.36, 0.56)],
    )
    return Kind(
        comp,
        spaces=(("use", "knees and feet of who sits there", (-0.25, 0.25, 0.42, 0.85, 0.02, 1.3)),),
        held="wall",
        source="seat for 150 kg; a common size",
        size=(0.42, 0.42, 0.20),
    )


def curtain(L, hung=False):
    """Keeps the water with the shower, and is pushed aside for a chair. hung: its near end hangs from the ceiling"""
    parts = [block("rail", STL, -0.012, 0.012, 0.0, L, 2.00, 2.024), block("cloth, folds up", FAB, -0.05, 0.05, 0.03, 0.38, 0.12, 2.00)] + (
        [block("hanger", STL, -0.008, 0.008, L - 0.03, L - 0.014, 2.024, 2.70)] if hung else []
    )
    return Kind(define(f"Shower curtain on a rail of {L * 1000:.0f}", parts), held="wall", source="cut from a common rail", size=(0.10, L, 1.9))


def drain(w=0.60, d=0.08):
    comp = define(
        f"Floor drain {w * 1000:.0f} x {d * 1000:.0f} with water seal of 50 mm",
        [block("grate", STL, -w / 2, w / 2, 0, d, -0.012, 0.0), block("trap", PLA, -w / 2 + 0.02, w / 2 - 0.02, 0.01, d - 0.01, -0.085, -0.012)],
    )
    return Kind(
        comp,
        ports=(("waste", (0, d / 2, -0.06)),),
        spaces=(("care", "to lift the grate and clean the seal", (-w / 2, w / 2, -0.1, d + 0.1, 0.02, 0.6)),),
        source="linear drain with a removable seal; a common size",
        size=(w, d, 0.085),
    )


def heater():
    comp = define("Water heater 15 litres 350 W, 360 x 385 x 350", [block("body", WHT, -0.18, 0.18, 0.0, 0.35, 0, 0.385)])
    return Kind(
        comp,
        ports=(("cold", (0.07, 0.15, 0.0)), ("hot", (-0.07, 0.15, 0.0)), ("overflow", (0, 0.015, 0.0)), ("power", (0.24, 0, 0.19))),
        spaces=(("care", "to unscrew and lift it off", (-0.25, 0.25, 0.0, 0.60, -0.15, 0.38)),),
        held="wall",
        apart=(),
        source=S["heater"],
        size=(0.36, 0.35, 0.385),
        watts=350,
        circuit="water heaters",
    )


def washer():
    comp = define(
        "Washing machine 600 x 565 x 850",
        [
            block("body", WHT, -0.30, 0.30, 0.08, 0.62, 0.02, 0.85),
            solid(
                "door",
                DRK,
                [(0.17 * c, 0.62, 0.44 + 0.17 * s) for c, s in ((1, 0), (0.7, 0.7), (0, 1), (-0.7, 0.7), (-1, 0), (-0.7, -0.7), (0, -1), (0.7, -0.7))],
                (0, 0.03, 0),
            ),
            block("feet", DRK, -0.28, 0.28, 0.10, 0.60, 0, 0.02),
        ],
    )
    return Kind(
        comp,
        ports=(("cold", (0.20, 0, 1.00)), ("waste", (-0.20, 0.03, 0.62)), ("power", (0.20, 0, 1.45))),
        spaces=(
            ("use", "to load it, with its door open", (-0.30, 0.30, 0.65, 1.30, 0.02, 1.9)),
            ("care", "hoses behind it", (-0.30, 0.30, 0.0, 0.08, 0.1, 0.85)),
        ),
        source=S["washer"],
        size=(0.60, 0.57, 0.85),
        watts=500,
        circuit="laundry",
    )


def drying(L=3.51, n=6, case=False):
    """Lines over a stairwell, as high as its railing. Each runs round two pulleys, so one hangs and takes the wash over the railing, both feet on the floor,
    and pulls it out. Nothing of it stands in the hall: two short posts are bolted to the side of the beam, behind the railing.
    case: the lines sleep in a slim case at the far wall, and are pulled out to their hooks in a wet week"""
    k = 0.46
    parts = [
        block("wall bar", DRK, -k, k, 0.0, 0.03, 0.99, 1.02),
        block("near bar", DRK, -k, k, L - 0.03, L, 0.99, 1.02),
        block("post 1", DRK, -k, -k + 0.05, L - 0.05, L, -0.30, 0.99),
        block("post 2", DRK, k - 0.05, k, L - 0.05, L, -0.30, 0.99),
    ]
    for i in range(n):
        x = -k + 0.11 + i * (2 * k - 0.22) / (n - 1)
        parts += [
            drum(f"pulley {i + 1} at the wall", PLA, x, 0.06, 0.03, 1.02, 1.04, 12),
            drum(f"pulley {i + 1} at hand", PLA, x, L - 0.06, 0.03, 1.02, 1.04, 12),
        ]
        parts += [block(f"line {i + 1}{c}", FAB, x + s - 0.002, x + s + 0.002, 0.06, L - 0.06, 1.028, 1.032) for c, s in (("a", -0.028), ("b", 0.028))]
    if case:
        parts = (
            [q for q in parts if "pulley" not in q[0] and not q[0].startswith("line") and q[0] != "wall bar"]
            if isinstance(parts[0], tuple)
            else [q for q in parts if "pulley" not in q["name"] and not q["name"].startswith("line") and q["name"] != "wall bar"]
        )
        parts += [
            block("case", WHT, -k, k, 0.0, 0.09, 0.95, 1.05),
            *(
                block(
                    f"hook {i + 1}",
                    STL,
                    -k + 0.11 + i * (2 * k - 0.22) / (n - 1) - 0.006,
                    -k + 0.11 + i * (2 * k - 0.22) / (n - 1) + 0.006,
                    L - 0.05,
                    L - 0.03,
                    1.00,
                    1.02,
                )
                for i in range(n)
            ),
        ]
    comp = define(f"Drying lines {n} x {L * 1000:.0f} {'in a case, pulled out in a wet week' if case else 'on pulleys'}", parts)
    return Kind(
        comp,
        spaces=(
            ("use", "to hang and take the wash, both feet on the floor", (-k, k, L + 0.09, L + 0.70, 0.02, 1.75)),
            ("move", "the wash hangs here", (-k + 0.03, k - 0.03, 0.30, L - 0.12, 0.28, 0.98)),
        ),
        held="wall",
        source="built in from pulleys and lines of 4 mm. Each carries 6 kg and may sag 150 mm. Its posts are tubes of 50 x 50 x 4, bolted to the side of the beam",
        size=(2 * k, L, 1.04),
    )


def shrub(r=0.28, h=0.6):
    comp = define(
        f"Shrub {h * 1000:.0f} high",
        [
            drum("foot of leaves", GRN, 0, 0, r * 0.75, 0, h * 0.35),
            drum("leaves", GRN, 0, 0, r, h * 0.35, h * 0.8),
            drum("top of leaves", GRN, 0, 0, r * 0.6, h * 0.8, h),
        ],
    )
    return Kind(comp, held="ground", source="grows in the shade of a wall; any gardener has some", size=(2 * r, 2 * r, h))


def small_tree(r=0.33, h=2.35, stem=1.45):
    comp = define(
        f"Small tree {h * 1000:.0f} high",
        [
            drum("stem", WOD, 0, 0, 0.035, 0, stem),
            drum("leaves", GRN, 0, 0, r * 0.8, stem, stem + 0.25),
            drum("crown", GRN, 0, 0, r, stem + 0.25, h - 0.2),
            drum("top of the crown", GRN, 0, 0, r * 0.6, h - 0.2, h),
        ],
    )
    return Kind(
        comp, held="ground", source="a frangipani or another that stays small, kept at this height, two hands' width from the wall", size=(2 * r, 2 * r, h)
    )


def garden_bench(w=0.84):
    k = w / 2
    slats = [block(f"seat {i + 1}", WOD, -k, k, 0.02 + i * 0.09, 0.09 + i * 0.09, 0.55, 0.58) for i in range(4)]
    comp = define(
        f"Garden bench {w * 1000:.0f} with a back",
        [
            *slats,
            *(block(f"foot {i}", DRK, *sorted((s * k, s * (k - 0.04))), 0.02, 0.36, 0.0, 0.55) for i, s in ((1, -1), (2, 1))),
            *(block(f"stay {i}", DRK, *sorted((s * k, s * (k - 0.04))), 0.0, 0.02, 0.0, 1.01) for i, s in ((1, -1), (2, 1))),
            block("back 1", WOD, -k, k, 0.02, 0.04, 0.73, 0.83),
            block("back 2", WOD, -k, k, 0.02, 0.04, 0.91, 1.01),
        ],
    )
    return Kind(comp, spaces=(("use", "to sit, and to hold on to its back", (-k, k, 0.38, 0.80, 0.20, 1.6)),), held="ground", size=(w, 0.38, 1.01))


# ---- outside
def car(way_side=-1):
    """way_side: on which side of its own axes somebody gets out onto the way in, with a chair beside the seat"""
    b = [
        side(
            "body",
            STL,
            [(-2.1975, 0.35), (-2.1975, 0.95), (-1.35, 1.02), (-0.65, 1.62), (0.4, 1.70), (1.75, 1.62), (2.1975, 1.0), (2.1975, 0.35)],
            -0.865,
            0.865,
        )
    ]
    b += [
        side(
            f"wheel {n}",
            DRK,
            [(y + 0.31 * c, 0.31 + 0.31 * s) for c, s in ((1, 0), (0.7, 0.7), (0, 1), (-0.7, 0.7), (-1, 0), (-0.7, -0.7), (0, -1), (0.7, -0.7))],
            x,
            x + 0.2,
        )
        for n, (x, y) in enumerate(((-0.86, -1.35), (0.66, -1.35), (-0.86, 1.4), (0.66, 1.4)), 1)
    ]
    b += [block("mirror 1", DRK, -0.975, -0.865, -1.0, -0.8, 1.0, 1.15), block("mirror 2", DRK, 0.865, 0.975, -1.0, -0.8, 1.0, 1.15)]
    out = sorted((way_side * 0.99, way_side * (0.865 + 1.20)))
    return Kind(
        define("Car 4395 x 1730 x 1700, 1950 with mirrors", b),
        spaces=(("use", "to get out of the front seat into a chair with wheels", (*out, -0.95, 0.15, 0.10, 1.7)),),
        held="ground",
        source=S["car"],
        size=(1.95, 4.395, 1.70),
    )


OCTAGON = ((1, 0), (0.7, 0.7), (0, 1), (-0.7, 0.7), (-1, 0), (-0.7, -0.7), (0, -1), (0.7, -0.7))


def motorcycle():
    q = [
        side("body, rolls away", DRK, [(-0.55, 0.45), (-0.60, 0.80), (0.10, 0.78), (0.55, 1.02), (0.62, 0.90), (0.45, 0.30), (-0.35, 0.28)], -0.15, 0.15),
        block("handlebar, rolls away", DRK, -0.35, 0.35, 0.50, 0.54, 1.02, 1.08),
    ]
    q += [side(f"wheel {n}, rolls away", DRK, [(y + 0.28 * c, 0.28 + 0.28 * s) for c, s in OCTAGON], -0.05, 0.05) for n, y in ((1, -0.66), (2, 0.66))]
    return Kind(define("Motorcycle 1900 x 700 x 1080", q), held="ground", source=S["scooter"], size=(0.70, 1.90, 1.08))


def bins():
    return Kind(
        define(
            "Two bins of 40 litres",
            [
                q
                for i, x in ((1, -0.36), (2, 0.02))
                for q in (
                    block(f"body {i}, rolls away", STN if i == 1 else "Tank", x, x + 0.34, 0, 0.34, 0, 0.56),
                    block(f"lid {i}, rolls away", DRK, x, x + 0.34, 0, 0.34, 0.56, 0.59),
                )
            ],
        ),
        held="ground",
        size=(0.72, 0.34, 0.59),
    )


def slotted(name, mat, w, h, z0, y0, y1, x0=None, gap=0.075, bar=0.035, rim=0.04):
    """An upright leaf of bars in a frame, as one body: nothing to climb on, and no gap that a small head passes"""
    x0 = -w / 2 if x0 is None else x0
    n = max(1, math.ceil((w - 2 * rim + bar) / (gap + bar)))
    k = (w - 2 * rim + bar) / n
    ring = lambda p, q, r, s: [(p, y0, r), (q, y0, r), (q, y0, s), (p, y0, s)]
    return solid(
        name,
        mat,
        ring(x0, x0 + w, z0, z0 + h),
        (0, y1 - y0, 0),
        [ring(x0 + rim + i * k, x0 + rim + (i + 1) * k - bar, z0 + rim, z0 + h - rim) for i in range(n)],
    )


def child_gate(w=0.88, h=1.05, leaves=1):
    """Opens away from the stair, with one hand, and shuts by itself. Drawn half open. Two leaves where little room is before it"""
    r, c, L = w / 2, math.sqrt(0.5), (w - 0.08) / leaves - 0.01
    at = lambda s, t, m: (m * (-r + 0.04 + (s - t) * c), 0.032 + (s + t) * c)  # along the leaf, and across it; m: which end it hangs at
    plate = lambda name, m, s0, s1, t, z0, z1: solid(
        name, "Timber light", [(*at(s0, 0, m), z0), (*at(s1, 0, m), z0), (*at(s1, t, m), z0), (*at(s0, t, m), z0)], (0, 0, z1 - z0)
    )
    k = math.ceil(L / 0.10)
    leaf = [
        q
        for m, side_ in ((1, "left"), (-1, "right"))[:leaves]
        for q in (
            plate(f"lower rail of the {side_} leaf", m, 0, L, 0.02, 0.06, 0.09),
            plate(f"upper rail of the {side_} leaf", m, 0, L, 0.02, h - 0.03, h),
            *(
                plate(f"bar {i + 1} of the {side_} leaf", m, 0.002 + i * (L - 0.016) / k, 0.014 + i * (L - 0.016) / k, 0.012, 0.09, h - 0.03)
                for i in range(k + 1)
            ),
        )
    ]
    comp = define(
        f"Child gate {w * 1000:.0f} x {h * 1000:.0f} with a latch, {leaves} leaf",
        [
            block("post 1", DRK, -r, -r + 0.03, 0, 0.03, 0, h),
            block("post 2", DRK, r - 0.03, r, 0, 0.03, 0, h),
            *leaf,
            block("latch, press and lift", STL, r - 0.05, r - 0.03, 0, 0.03, h - 0.06, h),
        ],
    )
    return Kind(
        comp,
        spaces=(("move", "the gate turns here", (-r + 0.03, r - 0.03, 0.03, L + 0.05, 0.06, h)),),
        source="bars less than 100 mm apart; a common kind",
        size=(w, 0.04, h),
    )


def tank(what="Water tank"):
    comp = define(
        f"{what} 700 l, 1740 x 510 x 1140, with a lock on its lid",
        [
            block("body", "Tank", -0.87, 0.87, 0, 0.51, 0, 1.10),
            block("lid", DRK, -0.22, 0.22, 0.05, 0.46, 1.10, 1.14),
            block("lock", STL, -0.03, 0.03, 0.46, 0.50, 1.10, 1.15),
        ],
    )
    rain = what.startswith("Rain")
    ports = (
        (("rain", (-0.80, 0.255, 1.10)), ("rain out", (0.87, 0.255, 1.02)), ("garden", (0.87, 0.255, 0.10)))
        if rain
        else (("main", (-0.87, 0.255, 1.00)), ("suction", (0.87, 0.255, 0.10)), ("overflow", (0.87, 0.255, 1.04)))
    )
    return Kind(
        comp,
        ports=ports,
        spaces=(
            ("care", "to open the lid", (-0.40, 0.40, 0.0, 0.51, 1.15, 1.75)),
            ("care", "to stand before it and clean it", (-0.40, 0.40, 0.51, 0.95, 0.05, 1.75)),
        ),
        held="ground",
        source=S["tank"],
        size=(1.74, 0.51, 1.14),
    )


def base(w, d, h):
    return Kind(
        define(f"Concrete base {w * 1000:.0f} x {d * 1000:.0f} x {h * 1000:.0f}", [block("body", "Concrete", -w / 2, w / 2, 0, d, 0, h)]),
        held="ground",
        size=(w, d, h),
    )


def pump():
    comp = define(
        "Pressure pump 200 W under a sloping cover",
        [
            block("feet", DRK, -0.13, 0.13, 0.08, 0.34, 0, 0.03),
            block("body", STL, -0.12, 0.12, 0.09, 0.33, 0.03, 0.30),
            block("check valve", DRK, -0.03, 0.03, 0.18, 0.24, 0.30, 0.36),
            side("cover", PLA, [(0.0, 0.70), (0.42, 0.42), (0.42, 0.44), (0.0, 0.72)], -0.20, 0.20),
            block("post 1", STL, -0.20, -0.18, 0, 0.02, 0, 0.68),
            block("post 2", STL, 0.18, 0.20, 0, 0.02, 0, 0.68),
        ],
    )
    return Kind(
        comp,
        ports=(("suction", (-0.12, 0.21, 0.12)), ("cold", (0, 0.21, 0.36)), ("power", (0.16, 0.02, 0.60))),
        spaces=(("care", "to reach and lift it out", (-0.20, 0.20, 0.42, 0.85, 0.02, 1.0)),),
        held="ground",
        source=S["pump"],
        size=(0.26, 0.26, 0.33),
        watts=460,
        circuit="pump",
    )


def ac_out(front=0.50, feet=False):
    """front: how far its breath goes before it meets anything but open bars"""
    legs_ = [block(f"foot {i}", DRK, x, x + 0.05, 0.18, 0.41, -0.08, 0.0) for i, x in ((1, -0.30), (2, 0.25))] if feet else []
    comp = define(
        f"AC outdoor unit 720 x 290 x 550{', on feet' if feet else ''}",
        [*legs_, block("body", WHT, -0.36, 0.36, 0.15, 0.44, 0.0, 0.55), block("fan", DRK, -0.22, 0.12, 0.44, 0.45, 0.08, 0.47)],
    )
    return Kind(
        comp,
        ports=(("power", (0.30, 0.20, 0.55)), ("refrigerant", (0.36, 0.28, 0.15))),
        spaces=(
            ("care", "air behind it", (-0.36, 0.36, 0.0, 0.15, 0, 0.55)),
            ("care", "to reach its valves and to lift it out", (0.42, 0.62, 0.12, 0.60, 0.05, 0.55)),
            ("care", "its breath, and somebody who cleans it", (-0.36, 0.36, 0.45, 0.45 + front, 0.0, 0.55)),
        ),
        held="ground",
        source=S["ac_out"],
        size=(0.72, 0.29, 0.55),
        watts=400,
        circuit="AC",
    )


def ac_in():
    comp = define("AC indoor unit 790 x 230 x 290", [block("body", WHT, -0.395, 0.395, 0, 0.23, 0, 0.29)])
    return Kind(
        comp,
        ports=(("power", (0.44, 0, 0.20)), ("refrigerant", (-0.36, 0.03, 0.05)), ("condensate", (-0.30, 0.03, 0.02))),
        spaces=(("care", "to take out the filters", (-0.395, 0.395, 0.23, 0.75, -0.1, 0.29)), ("care", "air above it", (-0.395, 0.395, 0.0, 0.23, 0.29, 0.34))),
        held="wall",
        source=S["ac_in"],
        size=(0.79, 0.23, 0.29),
        watts=0,
        circuit="AC",
    )


def gas_box():
    comp = define(
        "Gas cylinder 12 kg in a ventilated box outside, with a catch for two hands, a valve and a regulator",
        [
            block("catch 1 for two hands", STL, 0.14, 0.20, 0.35, 0.37, 0.80, 0.86),
            block("catch 2 for two hands", STL, -0.20, -0.14, 0.35, 0.37, 0.80, 0.86),
            block("valve", "Red", -0.03, 0.03, 0.26, 0.30, 0.72, 0.78),
            block("regulator", STL, -0.04, 0.04, 0.13, 0.21, 0.60, 0.66),
            drum("cylinder", "Gas blue", 0, 0.17, 0.15, 0.03, 0.60),
            block("back", STL, -0.24, 0.24, 0.0, 0.01, 0.15, 0.89),
            block("door", STL, -0.24, 0.24, 0.34, 0.35, 0.15, 0.89),
            block("roof", STL, -0.24, 0.24, 0.0, 0.35, 0.89, 0.91),
            block("foot 1", STL, -0.24, -0.22, 0.01, 0.34, 0, 0.89),
            block("foot 2", STL, 0.22, 0.24, 0.01, 0.34, 0, 0.89),
            block("floor", STL, -0.22, 0.22, 0.01, 0.34, 0.01, 0.03),
        ],
    )
    return Kind(
        comp,
        ports=(("gas", (0, 0.02, 0.75)),),
        spaces=(("care", "to change the cylinder", (-0.24, 0.24, 0.37, 0.98, 0.02, 1.0)),),
        held="ground",
        apart=(("power", 0.5), ("drain opening", 0.5)),
        source="cylinder of 12 kg, 300 mm wide; open below and above, because the gas sinks",
        size=(0.48, 0.35, 0.91),
    )


def chamber(name="Inspection chamber", w=0.40, depth=0.60, grate=False):
    """grate: rain falls in between bars; otherwise a lid that locks and carries a car"""
    r, n = w / 2, 9
    k = (w - 0.06) / n
    ring = lambda x0, x1, y0, y1, z: [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    if grate:
        top = [
            solid(
                "grate",
                STL,
                ring(-r, r, 0, w, -0.03),
                (0, 0, 0.03),
                [ring(-r + 0.03 + i * k + 0.009, -r + 0.03 + (i + 1) * k - 0.009, 0.03, w - 0.03, -0.03) for i in range(n)],
            )
        ]
    else:
        top = [block("lid", STL, -r, r, 0, w, -0.05, 0), block("lock", DRK, r - 0.08, r - 0.04, 0.04, 0.08, 0, 0.002)]
    up = 0.03 if grate else 0.05
    comp = define(
        f"{name} {w * 1000:.0f} x {w * 1000:.0f} x {depth * 1000:.0f}{'' if grate else ', lid with a lock'}",
        [
            solid("wall", "Concrete", ring(-r, r, 0, w, -depth), (0, 0, depth - up), [ring(-r + 0.05, r - 0.05, 0.05, w - 0.05, -depth)]),
            block("floor", "Concrete", -r, r, 0, w, -depth - 0.05, -depth),
            *top,
        ],
    )
    return Kind(
        comp, spaces=(("care", "to lift the lid and push a rod through", (-r, r, 0.0, w, 0.02, 1.2)),), held="ground", source="cast on site", size=(w, w, depth)
    )


def septic(up=(0.0, 0.0)):
    """up: how high the ground lies above each of its two lids"""
    necks = [
        q
        for n, (y, z) in enumerate(zip((0.15, 1.1), up), 1)
        for q in (
            block(f"neck {n}", PLA, -0.22, 0.22, y, y + 0.44, -0.30, z - 0.05),
            block(f"lid {n}", STL, -0.25, 0.25, y - 0.03, y + 0.47, z - 0.05, z),
            block(f"lock {n}", DRK, 0.17, 0.21, y + 0.01, y + 0.05, z, z + 0.002),
        )
    ]
    comp = define("Septic unit 1100 x 1700 x 1450, lids with a lock", [block("body", PLA, -0.55, 0.55, 0, 1.7, -1.75, -0.30), *necks])
    return Kind(
        comp,
        spaces=tuple(("care", "to lift a locked lid and empty it", (-0.3, 0.3, y - 0.05, y + 0.49, z + 0.02, 1.2)) for y, z in zip((0.15, 1.1), up)),
        held="ground",
        source=S["septic"],
        size=(1.1, 1.7, 1.45),
    )


def garden_locker(w=1.20, d=0.40, h=1.0):
    comp = define(
        f"Garden locker {w * 1000:.0f} x {d * 1000:.0f} x {h * 1000:.0f} with air slots and a sloping top",
        [
            side("body", WOD, [(0, 0.14), (d - 0.03, 0.14), (d - 0.03, h - 0.20), (0, h)], -w / 2, w / 2),
            *legs(-w / 2, w / 2, 0.0, d - 0.03, 0.14, 0.05, DRK),
            block("door 1", WOD, -w / 2 + 0.003, -0.003, d - 0.03, d - 0.01, 0.17, h - 0.24),
            block("door 2", WOD, 0.003, w / 2 - 0.003, d - 0.03, d - 0.01, 0.17, h - 0.24),
            *(block(f"air slot {i + 1}", DRK, -0.45 + i * 0.5, -0.05 + i * 0.5, d - 0.01, d - 0.005, 0.20, 0.22) for i in range(2)),
        ],
    )
    return Kind(
        comp,
        spaces=(("use", "to open it", (-w / 2, w / 2, d, d + 0.50, 0.02, 1.8)),),
        held="ground",
        source="built in: garden tools and a spare gas cylinder",
        size=(w, d, h),
        stores=0.8 * w * d * h,
    )


SOLAR = define("Solar module 1134 x 1762, 440 W", [block("module", "Solar", -0.567, 0.567, 0, 1.762, 0, 0.035)])


# ---- electricity
def lamp(watts=9, r=0.09):
    return Kind(
        define(f"LED light {watts} W", [drum("body", "Light", 0, 0, r, -0.03, 0.0, 16)]),
        ports=(("power", (0, 0, 0.0)),),
        held="ceiling",
        watts=watts,
        circuit="lights",
        source="LED of 100 lm/W; a common size",
        size=(2 * r, 2 * r, 0.03),
    )


def wall_lamp(watts=7, sensor=False):
    """sensor: it wakes when somebody comes by in the dark"""
    return Kind(
        define(
            f"Wall light {watts} W{' with a motion sensor' if sensor else ''}",
            [block("body", "Light", -0.06, 0.06, 0, 0.09, 0, 0.18), *([block("sensor", DRK, -0.02, 0.02, 0.02, 0.05, -0.02, 0.0)] if sensor else [])],
        ),
        ports=(("power", (0, 0, 0.09)),),
        held="wall",
        watts=watts,
        circuit="lights",
        size=(0.12, 0.09, 0.18),
    )


def night_lamp():
    """As flat as a switch: by day nobody sees more than that"""
    return Kind(
        define(
            "Wall light 1 W with a motion sensor, flat",
            [block("body", "Light", -0.04, 0.04, 0, 0.018, 0.05, 0.13), block("sensor", DRK, -0.01, 0.01, 0.018, 0.022, 0.06, 0.08)],
        ),
        ports=(("power", (0, 0, 0.09)),),
        held="wall",
        watts=1,
        circuit="lights",
        size=(0.08, 0.02, 0.08),
    )


def wall_fan():
    ring = [(0.20 * math.cos(a * math.pi / 6), 0.14, 0.20 * math.sin(a * math.pi / 6)) for a in range(12)]
    comp = define(
        "Wall fan 400",
        [
            block("foot", WHT, -0.06, 0.06, 0.0, 0.03, -0.10, 0.10),
            block("arm", WHT, -0.02, 0.02, 0.03, 0.14, -0.02, 0.02),
            solid("cage", WHT, ring, (0, 0.10, 0)),
        ],
    )
    return Kind(
        comp,
        ports=(("power", (0, 0, 0.0)),),
        held="wall",
        watts=45,
        circuit="lights",
        source="a common size, of no maker in particular",
        size=(0.40, 0.24, 0.40),
    )


def climber(w=0.90, h=1.45):
    return Kind(
        define(f"Climbing plant on wires {w * 1000:.0f} x {h * 1000:.0f}", [block("leaves", GRN, -w / 2, w / 2, 0.0, 0.045, 0, h)]),
        held="wall",
        source="a climber that bears shade, planted in the ground below",
        size=(w, 0.045, h),
    )


def strip(L):
    """Below a wall cabinet, before the hands of who works there"""
    return Kind(
        define(f"LED strip {L * 1000:.0f}, 8 W", [block("body", "Light", -L / 2, L / 2, 0.28, 0.31, -0.018, 0.0)]),
        ports=(("power", (0, -0.012, -0.01)),),
        held="ceiling",
        watts=8,
        circuit="lights",
        size=(L, 0.03, 0.018),
    )


def fan(r=0.60):
    comp = define(
        f"Ceiling fan {r * 2000:.0f}, blades 200 below the ceiling",
        [
            drum("rod", STL, 0, 0, 0.05, -0.16, 0.0, 12),
            drum("motor", WHT, 0, 0, 0.11, -0.24, -0.16, 12),
            block("blade 1", WOD, 0.11, r, -0.06, 0.06, -0.21, -0.20),
            block("blade 2", WOD, -r, -0.11, -0.06, 0.06, -0.21, -0.20),
            block("blade 3", WOD, -0.06, 0.06, 0.11, r, -0.21, -0.20),
            block("blade 4", WOD, -0.06, 0.06, -r, -0.11, -0.21, -0.20),
        ],
    )
    return Kind(
        comp,
        ports=(("power", (0, 0, 0.0)),),
        spaces=(("move", "its blades", (-r, r, -r, r, -0.26, -0.15)),),
        held="ceiling",
        watts=30,
        circuit="lights",
        source="fan of 1.2 m with a DC motor of 30 W; a common size",
        size=(2 * r, 2 * r, 0.24),
    )


def plate(name, circuit, watts=0, port="power", mat="Switch", w=0.086):
    return Kind(
        define(f"{name}", [block("plate", mat, -w / 2, w / 2, 0, 0.012, -0.043, 0.043)]),
        ports=((port, (0, 0, 0)),),
        held="wall",
        watts=watts,
        circuit=circuit,
        apart=(("wet", 0),),
        source="a common size",
        size=(w, 0.012, 0.086),
    )


def alarm(heat=False):
    """heat: for a kitchen, where smoke is an everyday thing"""
    return Kind(
        define(
            f"{'Heat' if heat else 'Smoke'} alarm with a battery of ten years, linked by radio",
            [drum("body", WHT, 0, 0, 0.06, -0.035, 0.0, 14), block("battery", DRK, -0.02, 0.02, -0.02, 0.02, -0.040, -0.035)],
        ),
        held="ceiling",
        source="a common size",
        size=(0.12, 0.12, 0.035),
    )


def small(name, mat="Switch", w=0.086, h=0.086, d=0.025, parts=(), ports=(), source="a common size"):
    """Something of a hand's size on a wall"""
    return Kind(define(name, [block("body", mat, -w / 2, w / 2, 0, d, -h / 2, h / 2), *parts]), ports=ports, held="wall", source=source, size=(w, d, h))


def hatch(w=0.60, d=0.60, drop=2.4):
    """A way to what lies above a ceiling, for somebody on a ladder"""
    p, q = w / 2, d / 2
    ring = lambda k: [(-p - k, -q - k, -0.008), (p + k, -q - k, -0.008), (p + k, q + k, -0.008), (-p - k, q + k, -0.008)]
    comp = define(
        f"Access hatch {w * 1000:.0f} x {d * 1000:.0f} with a hinge and a catch",
        [
            solid("frame", WHT, ring(0.03), (0, 0, 0.008), [ring(-0.01)]),
            block("door", WHT, -p + 0.003, p - 0.003, -q + 0.003, q - 0.003, 0.0, 0.012),
            block("hinge", STL, -p + 0.05, p - 0.05, -q + 0.013, -q + 0.021, -0.008, 0.0),
            block("catch", STL, -0.03, 0.03, q - 0.021, q - 0.013, -0.008, 0.0),
        ],
    )
    return Kind(
        comp,
        spaces=(("care", "to stand on a ladder below it", (-0.30, 0.30, -0.30, 0.30, -drop, -0.02)),),
        held="ceiling",
        source="built in",
        size=(w, d, 0.02),
    )


def blind(w, down=0.45):
    """Shuts out sight and glare. down: how far it is drawn"""
    r = w / 2
    comp = define(
        f"Roller blind {w * 1000:.0f}, drawn {down * 1000:.0f}",
        [
            block("roll", WHT, -r, r, 0.0, 0.065, 0.0, 0.07),
            *(
                [
                    block("cloth", FAB, -r + 0.02, r - 0.02, 0.012, 0.015, -down, 0.0),
                    block("weight", DRK, -r + 0.02, r - 0.02, 0.008, 0.019, -down - 0.02, -down),
                ]
                if down
                else []
            ),
        ],
    )
    return Kind(comp, held="wall", source="made to measure from a common roll", size=(w, 0.07, 0.07))


def panel():
    return Kind(
        define(
            "Panel, 18 ways, residual current 30 mA",
            [block("box", WHT, -0.15, 0.15, 0, 0.09, 0, 0.40), block("door", "Ceiling", -0.15, 0.15, 0.09, 0.10, 0, 0.40)],
        ),
        ports=(("power", (0, 0.0, 0.40)),),
        spaces=(("care", "to stand before it", (-0.15, 0.15, 0.10, 0.80, -1.1, 0.7)),),
        held="wall",
        source="18 modules; a common size",
        size=(0.30, 0.10, 0.40),
    )


def router():
    return Kind(
        define("Router and patch box", [block("box", WHT, -0.13, 0.13, 0, 0.07, 0, 0.30)]),
        ports=(("data", (0, 0, 0.30)), ("power", (0.08, 0, 0.30))),
        held="wall",
        watts=12,
        circuit="sockets",
        size=(0.26, 0.07, 0.30),
    )


def extract(r=0.075):
    return Kind(
        define(
            "Exhaust fan 100 that starts by itself when the air is damp",
            [block("grille", WHT, -r, r, -r, r, -0.02, 0.0), drum("fan", DRK, 0, 0, 0.045, 0.013, 0.03, 12)],
        ),
        ports=(("power", (r, 0, 0.0)), ("air", (0, 0, 0.03))),
        held="ceiling",
        watts=15,
        circuit="lights",
        size=(2 * r, 2 * r, 0.02),
    )


def wall_extract():
    return Kind(
        define("Exhaust fan 100 in the wall", [block("grille", WHT, -0.08, 0.08, 0, 0.03, -0.08, 0.08)]),
        ports=(("power", (0.08, 0, 0.0)), ("air", (0, 0.0, 0.0))),
        held="wall",
        watts=15,
        circuit="lights",
        size=(0.16, 0.03, 0.16),
    )
