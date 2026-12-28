"""Furniture, fittings and equipment as components, in metres, with the sizes such things are sold in.

Own axes of everything that stands at a wall: x along the wall, y away from it, z up from the floor it stands on.
Sizes are common ones (queen bed 1.60 x 2.00, dining table 0.75 high, 1/2 PK outdoor unit 0.66 x 0.24 x 0.50 ...), not from one maker.
"""

from solids import define, block, drum, side, solid, copy_of, frame_to

F, W, D, T, X, S, G, C = "Fabric", "Fittings", "Frame dark", "Timber", "Steel", "Sofa sage", "Glass", "Concrete"
legs = lambda xs, ys, h, t=0.05, m=D, z=0: [block(f"leg {i + 1}", m, x, x + t, y, y + t, z, h) for i, (x, y) in enumerate((x, y) for x in xs for y in ys)]


def bed(w=1.6):
    return define(
        f"Bed {w * 1000:.0f} x 2000",
        [
            block("base", T, 0, w, 0, 2, 0, 0.28),
            block("mattress", F, 0, w, 0, 2, 0.28, 0.50),
            block("pillow left", W, w / 4 - 0.30, w / 4 + 0.30, 0.05, 0.45, 0.50, 0.62),
            block("pillow right", W, w * 0.75 - 0.30, w * 0.75 + 0.30, 0.05, 0.45, 0.50, 0.62),
        ],
    )


def wardrobe(w):
    n = 2 if w <= 1.6 else 3
    k = w / n
    return define(
        f"Wardrobe {w * 1000:.0f} x 580 x 2200",
        [block("body", T, 0, w, 0, 0.56, 0, 2.2)]
        + [block(f"sliding door {i + 1}", W, i * k + 0.003, (i + 1) * k - 0.003, 0.56, 0.58, 0.06, 2.18) for i in range(n)],
    )


def seat(w):
    g = 0.003
    return define(
        f"Sofa, seat {w * 1000:.0f}",
        [
            block("frame", S, g, w - g, 0, 0.10, 0.06, 0.66),
            block("base", S, g, w - g, 0.10, 0.93, 0.06, 0.30),
            block("seat cushion", S, g, w - g, 0.25, 0.93, 0.30, 0.46),
            block("back cushion", S, g, w - g, 0.10, 0.25, 0.30, 0.86),
        ]
        + legs((0.04, w - 0.09), (0.04, 0.84), 0.06),
    )


def arm(a):
    return define(f"Sofa, arm {a * 1000:.0f}", [block("arm", S, 0, a, 0, 0.93, 0.06, 0.62)] + legs((a / 2 - 0.025,), (0.04, 0.84), 0.06))


def ottoman(w):
    return define(
        f"Sofa, ottoman {w * 1000:.0f} x 660",
        [block("ottoman base", S, 0.003, w - 0.003, 0, 0.66, 0.06, 0.30), block("ottoman cushion", S, 0.003, w - 0.003, 0, 0.66, 0.30, 0.46)]
        + legs((0.04, w - 0.09), (0.04, 0.57), 0.06),
    )


def sofa(n, w, a, ott=False):
    L = 2 * a + n * w
    at = lambda x, y=0: frame_to((x, y, 0))
    return define(
        f"Sofa, {n} seats, {L * 1000:.0f} x {1620 if ott else 950:.0f}",
        [],
        [copy_of(arm(a), at(0)), copy_of(arm(a), at(L - a))]
        + [copy_of(seat(w), at(a + i * w)) for i in range(n)]
        + ([copy_of(ottoman(w), at(a, 0.955)), copy_of(ottoman(w), at(a + (n - 1) * w, 0.955))] if ott else []),
    )


def sofa_L(w=0.575, a=0.15):
    q = define(
        "Sofa, corner 930",
        [
            block("frame", S, 0, 0.93, 0, 0.10, 0.06, 0.66),
            block("frame side", S, 0, 0.10, 0.10, 0.93, 0.06, 0.66),
            block("base", S, 0.10, 0.93, 0.10, 0.93, 0.06, 0.30),
            block("seat cushion", S, 0.25, 0.927, 0.25, 0.927, 0.30, 0.46),
            block("back cushion", S, 0.10, 0.927, 0.10, 0.25, 0.30, 0.86),
            block("back cushion side", S, 0.10, 0.25, 0.25, 0.927, 0.30, 0.86),
        ]
        + legs((0.04, 0.84), (0.04, 0.84), 0.06),
    )
    return define(
        "Sofa, L-shaped 2230 x 1505",
        [],
        [
            copy_of(q),
            copy_of(seat(w), frame_to((0.93, 0, 0))),
            copy_of(seat(w), frame_to((0.93 + w, 0, 0))),
            copy_of(arm(a), frame_to((0.93 + 2 * w, 0, 0))),
            copy_of(seat(w), frame_to((0, 0.93, 0), (0, 1, 0), (1, 0, 0))),
        ],
    )


def table(l, w):
    return define(
        f"Dining table {l * 1000:.0f} x {w * 1000:.0f} x 750", [block("top", T, 0, l, 0, w, 0.71, 0.75)] + legs((0, l - 0.06), (0, w - 0.06), 0.71, 0.06, T)
    )


def desk(l=1.4, w=0.6):
    return define(f"Desk {l * 1000:.0f} x {w * 1000:.0f} x 750", [block("top", T, 0, l, 0, w, 0.72, 0.75)] + legs((0, l - 0.04), (0, w - 0.04), 0.72, 0.04, T))


def chair():
    return define(
        "Chair 420 x 430 x 850",
        [block("seat", F, 0, 0.42, 0, 0.43, 0.42, 0.46), block("back", F, 0, 0.42, 0.40, 0.43, 0.46, 0.85)]
        + legs((0.01, 0.375), (0.01, 0.385), 0.42, 0.035, T),
    )


def shelves():
    return define(
        "Store shelves 1600 x 420 x 2000",
        [block("side a", T, 0, 0.02, 0, 0.42, 0, 2), block("side b", T, 1.58, 1.6, 0, 0.42, 0, 2)]
        + [block(f"shelf {i + 1}", T, 0.02, 1.58, 0, 0.42, z, z + 0.02) for i, z in enumerate((0.10, 0.55, 1.0, 1.45, 1.98))],
    )


def tv():
    return define(
        "TV 65 inch on a cabinet 1800",
        [
            block("cabinet", T, 0, 1.8, 0, 0.40, 0, 0.45),
            block("stand", D, 0.80, 1.0, 0.05, 0.25, 0.45, 0.55),
            block("panel", D, 0.175, 1.625, 0.10, 0.15, 0.55, 1.38),
        ],
    )


def toilet():
    return define(
        "Toilet 380 x 700, outlet 305",
        [
            block("tank", W, -0.19, 0.19, 0, 0.20, 0, 0.78),
            block("bowl", W, -0.18, 0.18, 0.20, 0.70, 0, 0.39),
            block("lid", W, -0.18, 0.18, 0.20, 0.70, 0.39, 0.42),
        ],
    )


def basin():
    return define(
        "Wash basin 500 x 420",
        [
            block("basin", W, -0.25, 0.25, 0, 0.42, 0.65, 0.85),
            block("tap", X, -0.02, 0.02, 0.04, 0.08, 0.85, 0.97),
            block("spout", X, -0.015, 0.015, 0.08, 0.18, 0.94, 0.97),
        ],
    )


def screen(l):
    return define(f"Shower screen, tempered glass {l * 1000:.0f} x 2000", [block("glass", G, 0, l, 0, 0.01, 0, 2)])


def drain():
    return define("Floor drain 120 x 120", [block("body", X, -0.06, 0.06, -0.06, 0.06, 0, 0.004)])


def fridge():
    return define(
        "Fridge 600 x 650 x 1750",
        [
            block("body", X, 0, 0.6, 0, 0.60, 0, 1.75),
            block("door above", X, 0.003, 0.597, 0.60, 0.65, 1.16, 1.745),
            block("door below", X, 0.003, 0.597, 0.60, 0.65, 0.05, 1.15),
        ],
    )


def hob():
    return define("Hob 600 x 510", [block("body", D, 0, 0.6, 0, 0.51, 0, 0.01)])


def hood():
    return define("Range hood 600 x 500", [block("body", X, 0, 0.6, 0, 0.50, 0, 0.30)])


def sink():
    return define(
        "Kitchen sink 500 x 400 with tap",
        [
            block("basin", X, -0.25, 0.25, 0, 0.40, 0, 0.01),
            block("tap", X, -0.02, 0.02, -0.035, 0, 0, 0.25),
            block("spout", X, -0.015, 0.015, 0, 0.18, 0.22, 0.25),
        ],
    )


def washer():
    return define(
        "Washing machine 600 x 600 x 850",
        [
            block("body", W, 0, 0.6, 0, 0.58, 0, 0.85),
            solid(
                "door",
                D,
                [(0.30 + 0.17 * __import__("math").cos(k * 0.3927), 0.58, 0.45 + 0.17 * __import__("math").sin(k * 0.3927)) for k in range(16)],
                (0, 0.02, 0),
            ),
        ],
    )


def tank():
    return define("Water tank 500 L, 740 x 1250", [drum("body", "Tank", 0, 0, 0.37, 0, 1.20), drum("lid", D, 0, 0, 0.20, 1.20, 1.25)])


def pump():
    return define("Booster pump on a bracket", [block("bracket", X, 0, 0.24, 0, 0.30, -0.02, 0), block("motor", X, 0, 0.24, 0.06, 0.30, 0, 0.24)])


def septic():
    return define("Septic biofilter 1230 x 1150 x 1000", [block("tank", "Tank", 0, 1.23, 0, 1.15, 0, 1.0), block("lid", X, 0.35, 0.85, 0.30, 0.80, 1.0, 1.045)])


def ac_out():
    return define(
        "AC outdoor unit 1/2 PK, 660 x 240 x 500",
        [
            block("unit", W, 0, 0.66, 0.06, 0.30, 0, 0.50),
            solid(
                "fan",
                D,
                [(0.24 + 0.19 * __import__("math").cos(k * 0.3927), 0.30, 0.25 + 0.19 * __import__("math").sin(k * 0.3927)) for k in range(16)],
                (0, 0.008, 0),
            ),
            block("bracket a", X, 0.05, 0.08, 0, 0.30, -0.03, 0),
            block("bracket b", X, 0.58, 0.61, 0, 0.30, -0.03, 0),
        ],
    )


def car():
    import math

    p = [(0, 0.28), (4.4, 0.28), (4.4, 0.85), (4.25, 0.95), (3.45, 1.08), (2.85, 1.65), (0.55, 1.70), (0.12, 1.35), (0, 0.95)]
    q = [(0.45, 1.10), (3.25, 1.10), (2.78, 1.55), (0.65, 1.60)]
    return define(
        "Car, family MPV 1730 x 4400 x 1700",
        [side("shell", "Car", p, 0, 1.73), side("windows left", G, q, -0.003, 0), side("windows right", G, q, 1.73, 1.733)]
        + [
            side(f"wheel {i + 1}", D, [(y + 0.31 * math.cos(k * math.pi / 10), 0.31 + 0.31 * math.sin(k * math.pi / 10)) for k in range(20)], x, x + 0.20)
            for i, (x, y) in enumerate((x, y) for x in (0.01, 1.52) for y in (0.80, 3.50))
        ],
    )


def window(w, h, panes, kind):
    """Frame 50 x 60 in the middle of a 150 mm wall; own origin at the outer face, lower corner."""
    f = 0.05
    pw = (w - f * (panes + 1)) / panes
    ps = [(f + i * (pw + f), f + i * (pw + f) + pw) for i in range(panes)]
    r = lambda a, b, z0, z1: [(a, 0.045, z0), (b, 0.045, z0), (b, 0.045, z1), (a, 0.045, z1)]
    return define(
        f"{kind} {w * 1000:.0f} x {h * 1000:.0f}, {panes} pane{'s' * (panes > 1)}",
        [solid("frame", D, r(0, w, 0, h), (0, 0.06, 0), [r(a, b, f, h - f) for a, b in ps])]
        + [block(f"glass {i + 1}", G, a, b, 0.065, 0.085, f, h - f) for i, (a, b) in enumerate(ps)],
    )


def shade(w, deep):
    fz = 0.05 * deep
    rod = [(0, 0.40), (0, 0.38), (deep - 0.13, 0.04 - 0.05 * (deep - 0.13)), (deep - 0.10, 0.04 - 0.05 * (deep - 0.10))]
    return define(
        f"Rain canopy {w * 1000:.0f} x {deep * 1000:.0f}",
        [
            side("roof", D, [(0, 0), (deep, -fz), (deep, 0.04 - fz), (0, 0.04)], 0, w),
            side("rod a", D, rod, 0.12, 0.135),
            side("rod b", D, rod, w - 0.135, w - 0.12),
        ],
    )


def hatch():
    return define("Ceiling hatch 500 x 500", [block("body", W, 0, 0.5, 0, 0.5, 0, 0.02)])


def post(h):
    return define(f"Canopy post 80 x 80, {h * 1000:.0f}", [block("body", "Canopy", 0, 0.08, 0, 0.08, 0, h)])


def ceiling_fan():
    """Low profile: blades 0.24 m under the ceiling, 2.40 m above the ground floor."""
    return define(
        "Ceiling fan 1200, low profile",
        [block("body", W, -0.08, 0.08, -0.08, 0.08, -0.23, 0)]
        + [
            block(f"blade {i + 1}", T, *b, -0.24, -0.23)
            for i, b in enumerate(((0.06, 0.60, -0.06, 0.06), (-0.60, -0.06, -0.06, 0.06), (-0.06, 0.06, 0.08, 0.60), (-0.06, 0.06, -0.60, -0.08)))
        ],
    )


def jet():
    return define(
        "Toilet jet washer with stop valve",
        [
            block("valve", X, -0.02, 0.02, 0, 0.035, -0.03, 0.03),
            block("spray", W, 0.03, 0.06, 0, 0.04, -0.09, 0.07),
            block("arm", X, 0.02, 0.03, 0.005, 0.02, -0.005, 0.005),
        ],
    )


def airer():
    return define(
        "Drying rail 1800, on a pulley",
        [block(f"rail {i + 1}", X, 0, 1.8, y, y + 0.02, 0, 0.02) for i, y in enumerate((0, 0.16, 0.32))]
        + [
            block(f"cross {i + 1}", X, x, x + 0.02, 0.02 + k * 0.16, 0.16 + k * 0.16, 0, 0.02)
            for i, (x, k) in enumerate((x, k) for x in (0.20, 1.58) for k in (0, 1))
        ]
        + [block(f"rope {i + 1}", D, x + 0.005, x + 0.015, 0.165, 0.175, 0.02, 1.0) for i, x in enumerate((0.20, 1.58))],
    )


def grease():
    return define("Grease trap 300 x 250 x 260", [block("body", X, 0, 0.30, 0, 0.25, 0, 0.24), block("lid", D, 0, 0.30, 0, 0.25, 0.24, 0.26)])


def cover():
    return define("Rodding cover 200 x 200", [block("body", X, 0, 0.2, 0, 0.2, 0, 0.012)])


def panel():
    return define("Access panel 270 x 400", [block("body", W, 0, 0.27, 0, 0.010, 0, 0.40)])


def ac_floor():
    return define(
        "AC outdoor unit 1/2 PK on feet",
        [
            block("unit", W, 0, 0.66, 0.12, 0.36, 0.10, 0.60),
            solid(
                "fan",
                D,
                [(0.24 + 0.19 * __import__("math").cos(k * 0.3927), 0.36, 0.35 + 0.19 * __import__("math").sin(k * 0.3927)) for k in range(16)],
                (0, 0.008, 0),
            ),
            block("foot a", D, 0.06, 0.12, 0.13, 0.35, 0, 0.10),
            block("foot b", D, 0.54, 0.60, 0.13, 0.35, 0, 0.10),
        ],
    )


def ac_out_big():
    return define(
        "AC outdoor unit 1.5 PK, 800 x 300 x 550",
        [
            block("unit", W, 0, 0.80, 0.10, 0.40, 0, 0.55),
            solid(
                "fan",
                D,
                [(0.29 + 0.22 * __import__("math").cos(k * 0.3927), 0.40, 0.275 + 0.22 * __import__("math").sin(k * 0.3927)) for k in range(16)],
                (0, 0.008, 0),
            ),
            block("bracket a", X, 0.06, 0.09, 0, 0.40, -0.03, 0),
            block("bracket b", X, 0.71, 0.74, 0, 0.40, -0.03, 0),
        ],
    )


def shower():
    return define(
        "Shower set: mixer, rail, hand shower",
        [
            block("mixer", X, -0.13, 0.13, 0, 0.05, -0.03, 0.03),
            block("rail", X, -0.01, 0.01, 0.03, 0.05, 0.10, 1.05),
            block("head", X, -0.05, 0.05, 0.05, 0.16, 0.96, 0.99),
            block("holder", X, -0.02, 0.02, 0, 0.03, 0.12, 0.15),
            block("holder above", X, -0.02, 0.02, 0, 0.03, 1.00, 1.03),
            block("hose", D, 0.02, 0.03, 0.03, 0.04, 0.03, 0.97),
        ],
    )


def mirror():
    return define("Mirror 500 x 700", [block("body", G, -0.25, 0.25, 0, 0.02, 0, 0.70)])


def hooks():
    return define(
        "Towel rail 450 with hooks",
        [block("rail", X, 0, 0.45, 0.05, 0.07, 0, 0.02), block("arm a", X, 0, 0.02, 0, 0.05, 0, 0.02), block("arm b", X, 0.43, 0.45, 0, 0.05, 0, 0.02)],
    )


def meter_box():
    return define(
        "Water meter chamber with lid",
        [
            block("wall a", C, 0, 0.28, 0, 0.03, 0, 0.26),
            block("wall b", C, 0, 0.28, 0.27, 0.30, 0, 0.26),
            block("wall c", C, 0, 0.03, 0.03, 0.27, 0, 0.26),
            block("wall d", C, 0.25, 0.28, 0.03, 0.27, 0, 0.26),
            block("lid", X, 0, 0.28, 0, 0.30, 0.26, 0.27),
        ],
    )
