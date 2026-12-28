"""One example facade, Japandi, as a layer over the base building: hide its layer and the base building is there unchanged.

INVARIANTS (house_checks): it takes nothing away from the base building and enters none of it; each unit carries its own half, clear
of the earthquake gap; only the cover board crosses the border, fixed to the left unit. Another facade = another file like this one.
"""

from shapely.geometry import box as sb
from shapely.ops import unary_union
from solids import define, block, side, solid
import doors, services as mep
from levels import F1, F2
from roof import under

O, B, R = "Facade oak", "Facade black steel", "Facade roof sheet"
MATERIALS = {O: (190, 146, 100, 1), B: (38, 38, 40, 1), R: (58, 60, 64, 1), "Facade stone": (176, 172, 162, 1), "Facade plaster": (238, 235, 228, 1)}


def pads():
    """What hangs on the front wall and stays free of the cladding: (x0, x1, z0, z1)."""
    size = dict(socket=(0.15, 0.085), bell=(0.05, 0.13))
    size["wall light"] = (0.10, 0.22)
    out = []
    for q in mep.DEV:
        if q["f"] == "-y" and abs(q["y"] - 5.0) < 0.001:
            w, h = size[q["kind"]]
            out.append((q["x"] - w / 2 - 0.006, q["x"] + w / 2 + 0.006, q["z"] - h / 2 - 0.006, q["z"] + h / 2 + 0.006))
    return out


def cladding(x0, x1, z0, top, holes, w=0.1125, gap=0.008):
    """Vertical boards, 24 mm, each cut exactly at the openings."""
    n = round((x1 - x0) / w)
    w = (x1 - x0) / n
    cut = unary_union([sb(a, c, b, d) for a, b, c, d in holes])
    out = []
    for i in range(n):
        g = sb(x0 + i * w, z0, x0 + (i + 1) * w - gap, top).difference(cut)
        for q in g.geoms if hasattr(g, "geoms") else [g]:
            if q.area > 0.0004:
                out.append(
                    solid(
                        f"board {len(out) + 1}",
                        O,
                        [(x, 4.976, z) for x, z in list(q.simplify(1e-6).exterior.coords)[:-1]],
                        (0, 0.024, 0),
                        [[(x, 4.976, z) for x, z in list(h.coords)[:-1]] for h in q.interiors],
                    )
                )
    return out


def one_unit(ST, SKY, roof_holes):
    d, k = doors.BY["Front door"], doors.BY["Hall balcony door"]
    win = lambda n: (doors.WINDOWS[n][1], doors.WINDOWS[n][2], doors.WINDOWS[n][3], doors.WINDOWS[n][4])
    P = pads()
    s = cladding(3.08, 5.87, F1, 2.47, [(*d["o"], F1 - 1, d["top"]), win("Living window")] + P)
    zc = F2 + 2.27  # the rain canopy over the balcony door, and the feet of its rods
    up = cladding(
        3.08,
        5.87,
        ST + 0.052,
        under(5.0) - 0.02,
        [
            (*k["o"], F2 - 1, k["top"]),
            win("Upper bath window"),
            (3.15, 5.41, zc - 0.006, zc + 0.046),
            (3.27, 3.305, zc + 0.33, zc + 0.41),
            (5.255, 5.29, zc + 0.33, zc + 0.41),
        ]
        + P,
    )
    for i, q in enumerate(up):
        q["name"] = f"board, upper {i + 1}"
    s += up
    for n, w in (("lower", "Front bedroom window"), ("upper", "Upper front bedroom window")):
        a, b, z0, z1 = win(w)
        t = 0.05
        r = lambda e: [(a - e, 2.42, z0 - e), (b + e, 2.42, z0 - e), (b + e, 2.42, z1 + e), (a - e, 2.42, z1 + e)]
        s.append(solid(f"window surround, {n}", B, r(t), (0, 0.08, 0), [r(0)]))
    a, b, z0, z1 = win("Upper front bedroom window")  # slatted screen, slid half over the window
    s += [
        block("screen track, lower", B, 0.42, 2.80, 2.29, 2.50, z0 - 0.20, z0 - 0.16),
        block("screen track, upper", B, 0.42, 2.80, 2.29, 2.50, z1 + 0.14, z1 + 0.18),
    ] + [block(f"screen slat {i + 1}", O, 0.46 + 0.092 * i, 0.502 + 0.092 * i, 2.30, 2.36, z0 - 0.16, z1 + 0.14) for i in range(13)]

    # dark sheet with standing seams laid over the roof
    def sheet(n, x0, x1, ya, yb):
        pt = lambda x, y: (x, y, under(y) + 0.14)
        inn = [q for q in roof_holes + [SKY] if q[0] >= x0 and q[1] <= x1 and q[2] >= ya and q[3] <= yb]
        return solid(
            n,
            R,
            [pt(x0, ya), pt(x1, ya), pt(x1, yb), pt(x0, yb)],
            (0, 0, 0.004),
            [[pt(q[0], q[2]), pt(q[1], q[2]), pt(q[1], q[3]), pt(q[0], q[3])] for q in inn],
        )

    s += [
        sheet("roof sheet, front of the bedrooms", 0.13, 3.0, 1.9, 7.5),
        sheet("roof sheet, front of the hall", 3.0, 5.87, 4.4, 7.5),
        sheet("roof sheet, back", 0.13, 5.87, 7.5, 13.1),
    ]
    seam = lambda n, x, ya, yb: side(
        n, R, [(ya, under(ya) + 0.144), (yb, under(yb) + 0.144), (yb, under(yb) + 0.176), (ya, under(ya) + 0.176)], x - 0.012, x + 0.012
    )
    for i, x in enumerate((0.30, 0.70, 1.20, 1.70, 2.10, 2.50, 2.90, 3.25, 3.65, 4.05, 4.70, 5.10, 5.70)):
        y0 = 1.9 if x < 3 else 4.4
        for j, (ya, yb) in enumerate(((y0, SKY[2] - 0.04), (SKY[3] + 0.04, 7.5)) if SKY[0] < x < SKY[1] else ((y0, 7.5),)):
            s.append(seam(f"roof seam {i + 1}{'ab'[j]}", x, ya, yb))
        s.append(seam(f"roof seam {i + 1}, back", x, 7.5, 13.1))
    for n, x0, x1, ya, yb in (("bedrooms", 0.08, 2.98, 1.905, 2.497), ("hall", 3.02, 5.87, 4.405, 4.975)):
        s.append(side(f"oak soffit, {n}", O, [(ya, under(ya) - 0.012), (yb, under(yb) - 0.012), (yb, under(yb)), (ya, under(ya))], x0, x1))
    # balcony: slats in front of the base rail and a cap on it
    s += [block("handrail cap", O, 3.0, 5.92, 3.60, 3.69, F2 + 1.0, F2 + 1.035)] + [
        block(f"rail slat {i + 1}", O, 3.03 + 0.1 * i, 3.07 + 0.1 * i, 3.605, 3.63, ST + 0.19, F2 + 0.985) for i in range(29)
    ]
    # a fascia closes the front of the balcony: slab edge, beam end and service panel become one line. The pipes to the AC pass beside it
    s += [block("balcony fascia", "Facade plaster", 3.13, 5.92, 3.575, 3.60, 2.79, F2 - 0.06)]
    # battens under the carport sheet, clear of its lamp
    zs = lambda y: 2.44 + 0.03 * y
    s += [
        side(f"carport batten {i + 1}", O, [(y, zs(y) - 0.02), (y + 0.045, zs(y + 0.045) - 0.02), (y + 0.045, zs(y + 0.045)), (y, zs(y))], 3.30, 5.80)
        for i, y in enumerate(0.40 + 0.15 * j for j in range(30))
        if not 2.87 < y < 3.10 and y < 4.85
    ]
    return define("Facade, Japandi, one unit", s, about="Example only. A customer request, not part of the base building.")


def closed_door():
    """Until the split the right unit's front door is a window like its neighbour: the boards run on below and beside it. Above the door they are
    already there, as part of the unit."""
    d, w = doors.BY["Front door"], doors.WINDOWS["Living window"]
    return define("Facade, Japandi, boards below the window of the future door", cladding(d["o"][0], d["o"][1], F1, d["top"], [(*d["o"], w[3], d["top"])]))


def cover(ST):
    """The board that hides the joint between the units. Fixed to the left unit, laps over the right."""
    return define(
        "Facade, Japandi, cover board over the joint",
        [block("lower", O, 5.83, 6.17, 4.955, 4.976, F1, 2.47), block("upper", O, 5.83, 6.17, 4.955, 4.976, ST + 0.20, under(5.0) - 0.036)]
        + [block(f"rail slat {'ab'[i]}", O, x, x + 0.04, 3.605, 3.63, ST + 0.19, F2 + 0.985) for i, x in enumerate((5.945, 6.015))]
        + [
            block("handrail cap", O, 5.92, 6.08, 3.60, 3.69, F2 + 1.0, F2 + 1.035),
            block("balcony fascia", "Facade plaster", 5.85, 6.15, 3.553, 3.575, 2.79, F2 - 0.06),
        ],
    )


def garden():
    g = lambda y: -0.14 + 0.02 * y
    return define(
        "Facade, Japandi, front garden",
        [
            block("bench seat", O, 1.35, 2.45, 1.92, 2.26, 0.30, 0.36),
            block("bench leg a", B, 1.45, 1.51, 1.95, 2.23, g(2.1) - 0.02, 0.30),
            block("bench leg b", B, 2.29, 2.35, 1.95, 2.23, g(2.1) - 0.02, 0.30),
        ]
        + [
            side(
                f"stepping stone {i + 1}",
                "Facade stone",
                [(y, g(y) - 0.04), (y + 0.36, g(y + 0.36) - 0.04), (y + 0.36, g(y + 0.36) + 0.015), (y, g(y) + 0.015)],
                2.25,
                2.95,
            )
            for i, y in enumerate((0.10, 0.56, 1.02, 1.48))
        ],
    )
