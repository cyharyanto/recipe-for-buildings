"""Rev C, the coordinated house. The LEFT half is the public side with the only front door; the RIGHT half is private. The bay
between the front and middle pillars is open, so today both halves share one wide living room; the back bay is walled.
At the split the right side gets a stair and a front door, and the two openings in the border are closed.

Datum 0.00 = 200 mm below the ground floor. Street -0.20, so the floor stands 400 mm above the road. Storey 3.10 m; a flat
ceiling at 2.64 m hides beams, drains and cables. SDS 0.80, columns 300 x 300: the owner's choices, 28 Dec 2026.
INVARIANTS (house_checks.py, on the saved file): nothing of one unit comes within 75 mm of the border or side line except covers
over the gap; no wall, door, pipe or device shares space with the frame; water always runs away from the house; every room
can be entered with its door open. What is only there until the split is tagged 17, what comes with it 18 and 19.
Needs the Python environment of structure/ (numpy, shapely).
"""

import json, math, sys
import numpy as np
import project
import services as mep
import doors
import roof
from roof import SKY, under, roof_slope
from shapely.geometry import Polygon, box as sb
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
import bars
import objects as ob
import facade as skin
from solids import COMP, INST, box, prism, mirror, parts, define, block, solid, copy_of, place, frame_to

G, T = bars.G, 0.15
F1, F2, C1, C2 = mep.F1, mep.F2, mep.C1, mep.C2
XO, XP = G, 6 - G  # outer faces of the unit
assert abs(roof.TOP - 6.0 - bars.fr.RISE) < 1e-9
ST, CG = bars.SLAB_TOP, C1  # top of the upper slab, underside of the ground floor ceiling
SU = ST - 0.12  # underside of the slab
STREET = -0.20
TAGS = [
    "01 Existing site",
    "02 Ground and paving",
    "03 Frame",
    "03 Frame, roof beams",
    "04 Walls",
    "05 Doors and windows",
    "06 Upper floor",
    "07 Upper walls",
    "08 Upper doors and windows",
    "09 Roof and ceiling",
    "10 Gutters and rain canopies",
    "11 Carport canopy",
    "12 Kitchen and bath",
    "13 Upper bath",
    "14 Stair",
    "15 Furniture and cars",
    "16 Upper furniture",
    "17 Only until the split, ground floor",
    "17 Only until the split, upper floor",
    "18 Right side after the split",
    "19 Future split walls",
    "20 Flashing over the gap",
    "30 Storm water",
    "31 Waste water",
    "32 Cold and hot water",
    "33 Water equipment",
    "34 Lights",
    "35 Switches and sockets",
    "36 Power equipment and AC",
    "37 Network and signals",
    "38 Door swings, ground floor",
    "38 Door swings, upper floor",
    "40 Facade, Japandi example",
    "41 Facade, garden example",
    "42 Facade, board over the joint until the split",
]
(
    SITE,
    LAND,
    FRAME,
    FROOF,
    WALLS,
    OPEN,
    UFLOOR,
    UWALLS,
    UOPEN,
    ROOF,
    RAIN,
    CANOPY,
    FIT,
    UFIT,
    STAIR,
    FURN,
    UFURN,
    DECK,
    DECKU,
    FSTAIR,
    SPLIT,
    FLASH,
    STORM,
    WASTE,
    WATER,
    WEQ,
    LIGHT,
    SWS,
    POWER,
    NET,
    SWING,
    SWINGU,
    SKIN,
    SKING,
    SKINJ,
) = TAGS
MAT = dict(roof.MATERIALS)
MAT.update(
    {
        "Compacted fill": (176, 152, 120, 1),
        "Pipe storm": (70, 130, 190, 1),
        "Pipe soil": (120, 84, 60, 1),
        "Pipe vent": (150, 150, 150, 1),
        "Pipe cold": (40, 90, 220, 1),
        "Pipe hot": (220, 60, 40, 1),
        "Steel": (150, 156, 160, 1),
        "Light on": (255, 226, 160, 1),
        "Device white": (248, 248, 248, 1),
        "Data": (60, 170, 120, 1),
        "Door solid wood": (122, 74, 42, 1),
        "Door engineered": (214, 186, 146, 1),
        "Door waterproof": (226, 230, 232, 1),
        "Sofa sage": (164, 168, 153, 1),
        "Plinth": (150, 146, 138, 1),
        "Insulation": (232, 208, 120, 1),
        "Seam panel": (206, 176, 136, 1),
        "Door swing": (240, 150, 60, 0.45),
        "Tank": (210, 140, 70, 1),
    }
)


MAT.update(skin.MATERIALS)


def flat(g, name, tag, mat, poly, z0, z1):
    """A level slab from a shapely polygon."""
    n = 0
    for p in poly.geoms if hasattr(poly, "geoms") else [poly]:
        if p.is_empty or p.area < 1e-5:
            continue
        p = orient(p.simplify(1e-6))
        n += 1
        prism(
            g,
            name if n == 1 else f"{name} {n}",
            tag,
            mat,
            [(x, y, z0) for x, y in list(p.exterior.coords)[:-1]],
            (0, 0, z1 - z0),
            [[(x, y, z0) for x, y in list(h.coords)[:-1]] for h in p.interiors],
        )


def slope(g, name, tag, mat, x0, x1, pts):
    """A piece with a fall towards the street or yard: its outline in (y, z), run along x."""
    prism(g, name, tag, mat, [(x0, y, z) for y, z in pts], (x1 - x0, 0, 0))


def frame(g):
    """The frame of structure/ as ONE component, "Structure, one unit", made of columns, footings, beams and the slab, each a
    component of its own. Joined so that no two pieces share space: columns first, then y beams, then x beams."""
    out, kids = [], []
    S = bars.solids
    cols = [s for s in S if s["kind"] == "Kolom"]
    cp = unary_union([sb(s["b"][0], s["b"][2], s["b"][1], s["b"][3]) for s in cols])

    def member(n, make, tag, mat, b):
        """A straight member as a copy of the member of that size. Beams have their own x along their length."""
        x, y, z = b[1] - b[0], b[3] - b[2], b[5] - b[4]
        mm = lambda v: f"{v * 1000:.0f}"
        if make in ("Column K1", "Footing"):
            c, M = define(f"{make} {mm(x)} x {mm(y)} x {mm(z)}", [block("body", mat, 0, x, 0, y, 0, z)]), frame_to((b[0], b[2], b[4]))
        else:
            l, w = max(x, y), min(x, y)
            c = define(f"{make} {mm(w)} x {mm(z)}, length {mm(l)}", [block("body", mat, 0, l, 0, w, 0, z)])
            M = frame_to((b[0], b[2], b[4])) if x >= y else frame_to((b[1], b[2], b[4]), (0, 1, 0), (-1, 0, 0))
        kids.append(copy_of(c, M, n, tag))
        out.append(tuple(b))

    for s in S:
        if s["kind"] == "Fondasi":
            member("Footing " + s["name"], "Footing", FRAME, "Concrete", s["b"])
    for s in cols:
        member("Column " + s["name"][3:], "Column K1", FRAME, "Structure grey", s["b"])
    slab = []
    for kind, tag, label in (("Sloof", FRAME, "Tie beam"), ("Balok lantai", UFLOOR, "Floor beam"), ("Balok atap", FROOF, "Roof beam")):
        done = cp
        for s in sorted((s for s in S if s["kind"] == kind), key=lambda s: (s["name"] == "BA", s["name"][-1].isdigit())):
            b = s["b"]
            top = b[5] - (0.12 if kind == "Balok lantai" else 0)
            p = sb(b[0], b[2], b[1], b[3])
            left = p.difference(done)
            done = done.union(p)
            k = 0
            for q in sorted((q for q in (left.geoms if hasattr(left, "geoms") else [left]) if q.area > 1e-5), key=lambda q: q.bounds):
                k += 1
                e = q.bounds
                assert abs(q.area - (e[2] - e[0]) * (e[3] - e[1])) < 1e-6, (label, s["name"])
                member(f"{label} {s['name'].split()[-1]}" + (f" {k}" if k > 1 else ""), label, tag, "Structure grey", (e[0], e[2], e[1], e[3], b[4], top))
    slab = orient(bars.SLAB_POLY.difference(cp).simplify(1e-6))
    c3 = lambda r_: [(x, y, SU) for x, y in list(r_.coords)[:-1]]
    kids.append(
        copy_of(
            define("Slab, upper floor, 120 thick", [solid("body", "Concrete", c3(slab.exterior), (0, 0, ST - SU), [c3(h) for h in slab.interiors])]),
            None,
            "Upper slab",
            UFLOOR,
        )
    )
    place(g, "Structure", FRAME, define("Structure, one unit", [], kids, "SRPMK frame, SDS 0.80. The right unit is the same component turned over."))
    return out, cp


class House:
    def __init__(s, g, left):
        s.g, s.left = g, left
        s.fr, s.cp = frame(g)

    def wall(s, name, tag, ax, w0, w1, poly, mat="Wall white"):
        """A wall across axis ax between w0 and w1, its face a polygon in (other axis, z). The frame is cut out of it; where a
        beam is thinner than the wall, a skin of render closes the difference, so the face stays flush."""
        u = 1 - ax
        solid = poly
        skins = []
        for b in s.fr:
            lo, hi = max(b[2 * ax], w0), min(b[2 * ax + 1], w1)
            if hi - lo < 1e-4:
                continue
            r = sb(b[2 * u], b[4], b[2 * u + 1], b[5])
            hit = solid.intersection(r)
            if hit.area < 1e-5:
                continue
            solid = solid.difference(r)
            for p, q in ((w0, lo), (hi, w1)):
                if q - p > 1e-3:
                    for c in s.fr:  # the skin must miss the other beams and columns too
                        if min(c[2 * ax + 1], q) - max(c[2 * ax], p) > 1e-4:
                            hit = hit.difference(sb(c[2 * u], c[4], c[2 * u + 1], c[5]))
                    skins.append((p, q, hit))
        for k, (p, q, face) in enumerate([(w0, w1, solid)] + skins):
            n = 0
            for f in face.geoms if hasattr(face, "geoms") else [face]:
                if f.geom_type != "Polygon" or f.area < 1e-4:
                    continue
                f = orient(f.simplify(1e-6))
                P = (lambda c: (p, c[0], c[1])) if ax == 0 else (lambda c: (c[0], p, c[1]))
                n += 1
                nm = name + (f" render {k}" if k else "") + (f" {n}" if n > 1 else "")
                prism(
                    s.g,
                    nm,
                    tag,
                    mat,
                    [P(c) for c in list(f.exterior.coords)[:-1]],
                    (q - p, 0, 0) if ax == 0 else (0, q - p, 0),
                    [[P(c) for c in list(h.coords)[:-1]] for h in f.interiors],
                )

    def pipe(s, name, sy, dia, pts, tag=None):
        tag = tag or {"storm": STORM, "spout": STORM, "soil": WASTE, "vent": WASTE, "waste": WASTE, "ac": POWER, "duct": POWER, "air": RAIN, "cond": STORM}.get(
            sy, WATER
        )
        for i, (p, q) in enumerate(zip(pts, pts[1:]), 1):
            v = [b - c for b, c in zip(q, p)]
            L = math.dist(p, q)
            n = [c / L for c in v]
            e = (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0)
            u = [n[1] * e[2] - n[2] * e[1], n[2] * e[0] - n[0] * e[2], n[0] * e[1] - n[1] * e[0]]
            m = math.sqrt(sum(c * c for c in u))
            u = [c / m for c in u]
            w = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]]
            prism(
                s.g,
                f"{name} #{i}",
                tag,
                mep.COLOUR[sy],
                [[c + dia / 2 * (math.cos(t * math.pi / 6) * x + math.sin(t * math.pi / 6) * y) for c, x, y in zip(p, u, w)] for t in range(12)],
                v,
            )

    def device(s, D, only=None):
        size = dict(
            downlight=(0.10, 0.10, 0.03),
            ceiling=(0.30, 0.30, 0.06),
            outdoor=(0.12, 0.12, 0.05),
            socket=(0.15, 0.012, 0.085),
            switch=(0.085, 0.012, 0.085),
            data=(0.085, 0.012, 0.085),
            wifi=(0.20, 0.20, 0.035),
            smoke=(0.11, 0.11, 0.04),
            camera=(0.09, 0.12, 0.09),
            bell=(0.05, 0.025, 0.13),
            panel=(0.30, 0.09, 0.42),
            meter=(0.24, 0.12, 0.36),
            ev=(0.12, 0.03, 0.12),
            netbox=(0.40, 0.12, 0.50),
            ac=(0.80, 0.21, 0.29),
            heater=(0.36, 0.32, 0.36),
            fan=(0.20, 0.20, 0.05),
        )
        size["ceiling fan"] = (0.16, 0.16, 0.23)
        size["heater 30 L"] = (0.45, 0.37, 0.45)
        size["night light"] = (0.08, 0.02, 0.08)
        size["wall light"] = (0.10, 0.10, 0.22)
        tag = dict(downlight=LIGHT, ceiling=LIGHT, outdoor=LIGHT, socket=SWS, switch=SWS, data=NET, wifi=NET, smoke=NET, camera=NET, bell=NET, netbox=NET)
        tag["wall light"] = tag["night light"] = LIGHT
        mt = dict(
            downlight="Light on",
            ceiling="Light on",
            outdoor="Light on",
            data="Data",
            wifi="Data",
            netbox="Steel",
            panel="Steel",
            meter="Steel",
            camera="Frame dark",
            bell="Frame dark",
        )
        mt["wall light"] = mt["night light"] = "Light on"
        w, dp, h = size[D["kind"]]
        x, y, z = D["x"], D["y"], D["z"]
        f = D["f"]
        name = D["kind"][0].upper() + D["kind"][1:]
        mat = mt.get(D["kind"], "Device white")
        if D["kind"] == "ceiling fan":
            c, M = ob.ceiling_fan(), frame_to((x, y, z))
        elif f == "down":
            c = define(f"{name}, ceiling" if D["kind"] in ("wifi", "fan", "smoke") else name, [block("body", mat, -w / 2, w / 2, -dp / 2, dp / 2, -h, 0)])
            M = frame_to((x, y, z), (1, 0, 0), (0, 1, 0))
        else:  # own axes: y points away from the wall it hangs on
            c = define(name, [block("body", mat, -w / 2, w / 2, 0, dp, -h / 2, h / 2)])
            M = frame_to(
                (x, y, z), *{"+y": ((1, 0, 0), (0, 1, 0)), "-y": ((-1, 0, 0), (0, -1, 0)), "+x": ((0, -1, 0), (1, 0, 0)), "-x": ((0, 1, 0), (-1, 0, 0))}[f]
            )
        place(s.g, f"{D['id']} {D['kind']}", only or tag.get(D["kind"], POWER), c, M)


def with_doors(poly, ds, z0):
    for p, q, h in ds:
        poly = poly.difference(sb(p, z0 - 0.01, q, h))
    return poly


HALF = math.radians(45)  # a door is drawn half open, so that its side and swing can be read


def door_component(d):
    """Frame and leaf as two components, joined in a third. Own axes: the hinge at the origin, x along the wall, y to the side it
    opens to. Every door of the same make and size is a copy of the same one; other hands are the same copy turned over."""
    F, P, lw, lh, t, tw = doors.FR, doors.PLAY / 2, d["lw"], d["lh"], d["t"], round(d["w"][1] - d["w"][0], 3)
    m = doors.SPEC[d["kind"]][2]
    gap = 0.020 if d["kind"] == doors.WET else 0.008
    top = round(d["top"] - d["z"], 3)
    kind = {doors.SOLID: "solid wood", doors.ENG: "engineered", doors.WET: "waterproof", doors.ALU: "aluminium and glass"}[d["kind"]]
    size = f"{kind} {lw * 1000:.0f} x {lh * 1000:.0f}"
    fr_ = define(
        f"Door frame, {size}, wall {tw * 1000:.0f}",
        [
            block("jamb a", m, -P - F, -P, -tw, 0, 0, top),
            block("jamb b", m, lw + P, lw + P + F, -tw, 0, 0, top),
            block("head", m, -P, lw + P, -tw, 0, lh + 0.005, top),
        ]
        + [
            block(f"hinge {'abcd'[i]}", "Steel", -P, 0, -t + 0.005, -0.005, q - 0.05, q + 0.05)
            for i, q in enumerate((0.20, 1.05, 1.90 if lh > 1.95 else 1.75) + ((1.45,) if d["kind"] == doors.SOLID else ()))
        ],
    )
    if d["kind"] == doors.ALU:
        e = 0.07
        leaf = [
            solid(
                "leaf",
                m,
                [(0, -t, gap), (lw, -t, gap), (lw, -t, lh), (0, -t, lh)],
                (0, t, 0),
                [[(e, -t, gap + e), (lw - e, -t, gap + e), (lw - e, -t, lh - e), (e, -t, lh - e)]],
            ),
            block("leaf glass", "Glass", e, lw - e, -t / 2 - 0.004, -t / 2 + 0.004, gap + e, lh - e),
        ]
    else:
        leaf = [block("leaf", m, 0, lw, -t, 0, gap, lh)]
    lf = define(
        f"Door leaf, {size}",
        leaf
        + [
            block("handle in", "Steel", lw - 0.155, lw - 0.035, -t - 0.045, -t, 1.0, 1.03),
            block("handle out", "Steel", lw - 0.155, lw - 0.035, 0, 0.045, 1.0, 1.03),
        ],
    )
    turn = np.eye(4)
    turn[:2, :2] = [[math.cos(HALF), -math.sin(HALF)], [math.sin(HALF), math.cos(HALF)]]
    return define(
        f"Door, {size}, wall {tw * 1000:.0f}",
        [],
        [copy_of(fr_), copy_of(lf, turn)],
        f"{doors.SPEC[d['kind']][0]}. Opening in the wall {d['o'][1] - d['o'][0]:.3f} x {top:.3f} m. Turn the leaf component to open or shut it.",
    )


def door(g, d, tag):
    """A copy of the door component in its opening, and the floor its swing needs."""
    (hx, hy), s = doors.hinge(d)
    w = d["way"]
    n = d["name"]
    z = d["z"]
    place(g, n, tag, door_component(d), frame_to((hx, hy, z), (0, s, 0), (w, 0, 0)) if d["ax"] == 0 else frame_to((hx, hy, z), (s, 0, 0), (0, w, 0)))
    zs = z
    if n != "Hall balcony door":
        flat(g, f"{n} swing", SWING if tag == OPEN else SWINGU if tag == UOPEN else tag, "Door swing", doors.sweep(d), zs, zs + 0.004)


def stair(g, tag):
    """17 risers of 182 mm. Seven up beside the front room, four winders round the turn, seven more to the hall.
    INVARIANT: nothing of it stands in front of the wall face x = 2.95, so nobody trips over the stair in the living room. That is
    why the turn has winders and no landing: a level landing would push three steps out into the room."""
    R = (F2 - F1) / 17
    y0, w, y1 = 6.31, 0.845, 7.255
    x1, xl, xt = 2.80, 1.30, 2.80
    G1, G2 = (x1 - xl) / 6, (xt - xl) / 6
    so = 0.20
    za, zl = F1 + 7 * R, F1 + 10 * R
    k1, k2 = R / G1, R / G2

    def P(n, m, y, t, pts):
        prism(g, n, tag, m, [(x, y, z) for x, z in pts], (0, t, 0))

    up = [(x1, F1)] + [q for i in range(6) for q in ((x1 - i * G1, F1 + (i + 1) * R), (x1 - (i + 1) * G1, F1 + (i + 1) * R))]
    P("Stair flight 1", "Timber", y0, w, up + [(xl, za - R - so), (x1 - so / k1, F1)])
    P(
        "Stair flight 2",
        "Timber",
        y1,
        w,
        [(xl, zl)]
        + [q for i in range(6) for q in ((xl + i * G2, zl + (i + 1) * R), (xl + (i + 1) * G2, zl + (i + 1) * R))]
        + [(xt, F2 - R - so), (xl, zl - so)],
    )
    turn, c = sb(0.375, 6.30, xl, 8.10), (xl, 7.205)
    for i in range(4):  # 45 degrees each: 0.35 m deep where people walk, 0.45 m from the post
        a, b = (math.radians(270 - 45 * q) for q in (i, i + 1))
        far = lambda t: (c[0] + 3 * math.cos(t), c[1] + 3 * math.sin(t))
        flat(g, f"Stair winder {i + 1}", tag, "Timber", Polygon([c, far(a), far(b)]).intersection(turn), za + i * R - R - 0.15, za + i * R)
    # a lining from the underside of the stair to the beam: no slot at the wall and no edge of a beam at shoulder height
    P("Stair lining at the wall", "Wall white", 8.10, 0.10, [(0.375, zl - so), (xl, zl - so), (xl + (SU - 0.23 - zl + so) / k2, SU - 0.23), (0.375, SU - 0.23)])
    P("Stair guard 1", "Frame dark", y0 + w, 0.035, [(x1, F1), (x1 - so / k1, F1), (xl, za - R - so), (xl, za + 1.0), (x1, F1 + 1.08)])
    P("Stair guard 2", "Frame dark", y1 - 0.035, 0.035, [(xl, zl - so), (xt, F2 - R - so), (xt, F2 + 1.0), (xl, zl + 1.08)])
    box(g, "Stair post at the turn", tag, "Frame dark", xl, xl + 0.05, y0 + w + 0.035, y1 - 0.035, za - R - 0.1, zl + 1.08)
    box(g, "Stair guard, upper hall", tag, "Frame dark", 2.80, 2.835, 6.31, 7.155, F2, F2 + 1.0)
    # one rail to hold, unbroken from the first step to the hall, on the outer side where the winders are widest; always 0.90 m
    # above the front edges of the steps
    h = lambda n: F1 + n * R + 0.90
    ya, yb, xw = 6.35, 8.05, 0.425
    rail(
        g,
        "Stair handrail",
        tag,
        [
            (2.74, ya, h(1) + 0.06 * k1),
            (xl, ya, h(7)),
            (xw, ya, h(8)),
            (xw, 7.205, h(9)),
            (xw, yb, h(10)),
            (xl, yb, h(11)),
            (2.80, yb, h(17)),
            (2.95, yb, h(17)),
        ],
    )
    for n, b in (("a", (2.40, 2.43, 6.30, ya)), ("b", (1.60, 1.63, 6.30, ya))):
        z = h(7) - (b[0] + 0.015 - xl) * k1
        box(g, f"Stair handrail bracket {n}", tag, "Steel", *b, z - 0.05, z - 0.015)
    box(g, "Stair handrail bracket c", tag, "Steel", 0.375, xw, 7.19, 7.22, h(9) - 0.05, h(9) - 0.015)
    for n, x in (("d", 1.70), ("e", 2.40)):
        z = h(11) + (x + 0.015 - xl) * k2
        box(g, f"Stair handrail bracket {n}", tag, "Steel", x, x + 0.03, yb, 8.20 if z > SU else 8.10, z - 0.05, z - 0.015)


def rail(g, name, tag, pts, d=0.04):
    """A round bar through points, for a hand to follow."""
    for i, (p, q) in enumerate(zip(pts, pts[1:]), 1):
        v = np.subtract(q, p)
        n = v / np.linalg.norm(v)
        u = np.cross(n, (0, 0, 1))
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        prism(
            g,
            f"{name} {i}",
            tag,
            "Steel",
            [tuple(np.array(p) + d / 2 * (math.cos(t * math.pi / 5) * u + math.sin(t * math.pi / 5) * w)) for t in range(10)],
            tuple(v),
        )


PANEL, LAP = 0.02, 0.05  # seam panels: thickness, and how far the floor panel rests on each unit
UPH = sb(3.15, 7.30, 3.65, 7.80)  # hatch in the upper hall
SEAT1, SEAT2 = sb(XP - LAP, 5.304, XP, 8.096), sb(XP - LAP, 7.154, XP, 8.046)


def seam():
    """Panels that hide the 150 mm between the units while it is one house. INVARIANT: each is fixed to the left unit only and
    laps over the right one, so the units can move against each other; no panel is wedged between the two. All go at the split."""
    g = "Seam panels (today)"
    w = 12 - XP + LAP
    box(g, "Floor panel, living room, tile as the floor", DECK, "Floor tile", XP - LAP, w, 5.304, 8.096, F1 - PANEL, F1)
    box(g, "Floor panel, upper hallway, tile as the floor", DECKU, "Floor tile", XP - LAP, w, 7.154, 8.046, F2 - PANEL, F2)
    # a pair of pillars reads as one smooth end of a wall
    box(g, "Wall panel over the front pillars", DECK, "Seam panel", 5.62, 6.38, 5.59, 5.59 + PANEL, F1, CG - 0.012)
    box(g, "Wall panel over the middle pillars", DECK, "Seam panel", 5.60, 6.40, 8.10 - PANEL, 8.10, F1, CG - 0.012)
    box(g, "Ceiling panel, living room", DECKU, "Wall white", 5.70, 6.30, 5.59, 8.10, CG - 0.012, CG)
    for n, y in (("front", 7.15), ("back", 8.05 - PANEL)):
        box(g, f"Wall panel, upper hallway, {n}", DECKU, "Seam panel", XP - T, 6 + T + 0.075, y, y + PANEL, F2, F2 + 2.1)
    box(g, "Ceiling panel, upper hallway", DECKU, "Wall white", XP - T, 6 + T + 0.075, 7.15 + PANEL, 8.05 - PANEL, F2 + 2.1 - PANEL, F2 + 2.1)


def unit(kind, kitchen):
    left = kitchen == "cooking"
    g = "Unit A (left)" if left else "tmp"
    H = House(g, left)
    _H1, U1 = F1 + 2.1, F2 + 2.1
    B1_ = F1 - 0.05
    B2_ = F2 - 0.03  # bathroom floors lie lower: 50 mm below, 30 mm and a sill above
    foot = Polygon([(XO, 2.5), (3, 2.5), (3, 5), (XP, 5), (XP, 12.5), (XO, 12.5)])
    tie = unary_union([sb(b[0], b[2], b[1], b[3]) for b in H.fr if b[4] < -0.3 and b[5] > 0])  # tie beams and columns in plan

    # ---- ground: everything falls away from the house, 2 %
    unary_union([sb(b[0], b[2], b[1], b[3]) for b in H.fr if b[5] < -0.5])
    flat(g, "Fill under the floor", LAND, "Compacted fill", foot.difference(tie), -0.45, 0.05)
    bath1, bath2 = sb(0.225, 8.30, 2.85, 9.80), sb(3.975, 5.15, 5.775, 7.05)
    flat(g, "Floor slab", LAND, "Floor tile", foot.difference(H.cp).difference(bath1).difference(SEAT1), 0.05, F1)
    flat(g, "Floor slab, seat of the seam panel", LAND, "Floor tile", SEAT1, 0.05, F1 - PANEL)
    flat(g, "Floor slab, bathroom", LAND, "Floor tile", bath1.difference(H.cp), 0.05, B1_)
    slope(g, "Front garden", LAND, "Garden", 0, 3, [(0, -0.45), (2.5, -0.45), (2.5, -0.09), (0, -0.14)])
    cp = [(3.0, 0), (6, 0), (6, 5), (3.0, 5)]
    # paving goes round the columns that stand proud of the wall; it falls 2 % to the street
    Polygon(cp).difference(H.cp)
    for n, (x0, x1, y0, y1) in enumerate(((3.0, 6, 0, 2.5), (3.075, 6, 2.5, 2.8), (3.05, 6, 2.8, 5.0)), 1):
        z = lambda y: -0.10 + 0.02 * y
        prism(g, f"Carport paving {n}", LAND, "Concrete", [(x0, y0, -0.45), (x0, y1, -0.45), (x0, y1, z(y1)), (x0, y0, z(y0))], (x1 - x0, 0, 0))
    slope(g, "Entrance landing", LAND, "Paving", 3.06, 3.98, [(4.08, -0.0184), (5.0, 0), (5.0, 0.10), (4.08, 0.092)])
    slope(g, "Entrance landing, side", LAND, "Paving", 3.98, 4.25, [(4.62, -0.0076), (5.0, 0), (5.0, 0.10), (4.62, 0.0965)])
    slope(g, "Yard paving", LAND, "Paving", 0.1, 6, [(12.5, -0.45), (14.45, -0.45), (14.45, 0.061), (12.5, 0.10)])
    xs = (mep.XY - 0.08, mep.XY + 0.08)
    for n, p, q, zp, zq in (("a", 0.1, xs[0], -0.002, -0.045), ("b", xs[1], 6, -0.045, -0.031)):
        prism(g, f"Yard channel bed {n}", LAND, "Concrete", [(p, 14.45, -0.45), (q, 14.45, -0.45), (q, 14.45, zq), (p, 14.45, zp)], (0, 0.20, 0))
    box(g, "Yard sump floor, silt trap", LAND, "Concrete", *xs, 14.45, 14.65, -0.45, -0.25)
    box(g, "Yard channel grating", STORM, "Steel", 0.1, 6, 14.45, 14.65, 0.035, 0.055)
    posts = [sb(x, 14.75, x + 0.15, 14.90) for x in (0.10, 2.95, 5.75)]
    flat(g, "Yard edge", LAND, "Paving", sb(0.1, 14.65, 6, 14.9).difference(unary_union(posts)), -0.45, 0.07)
    for i, q in enumerate(posts):
        box(g, f"Yard wall column {i + 1}", WALLS, "Structure grey", *[q.bounds[k] for k in (0, 2, 1, 3)], -0.45, 2)
    box(g, "Yard side wall", WALLS, "Wall white", 0, 0.1, 12.5, 14.9, -0.45, 2)
    box(g, "Yard back wall", WALLS, "Wall white", 0, 6, 14.9, 15, -0.45, 2)
    box(g, "Strip along the side line", LAND, "Compacted fill", 0, XO, 2.5, 12.5, -0.45, -0.10)
    box(g, "Strip along the border", LAND, "Compacted fill", XP, 6, 5, 12.5, -0.45, -0.10)

    # ---- walls, ground floor
    B0, B1 = F1, SU
    H.wall("Side wall", WALLS, 0, XO, XO + T, sb(2.5, B0, 12.5, B1))
    H.wall("Bedroom wall to the carport", WALLS, 0, 2.85, 3.0, sb(2.65, B0, 5.15, B1))
    H.wall("Front bedroom wall", WALLS, 1, 2.5, 2.65, sb(XO + T, B0, 3.0, B1).difference(doors.gap("Front bedroom window")))
    H.wall("Living front wall", WALLS, 1, 5.0, 5.15, with_doors(sb(3.0, B0, XP, B1).difference(doors.gap("Living window")), [doors.hole("Front door")], B0))
    H.wall(
        "Back wall",
        WALLS,
        1,
        12.35,
        12.5,
        with_doors(sb(XO + T, B0, XP, B1).difference(doors.gap("Kitchen window")).difference(doors.gap("Glass doors to the garden")), [], B0),
    )
    H.wall(
        "Partition",
        WALLS,
        0,
        2.85,
        2.95,
        with_doors(
            sb(5.15, B0, 9.9, B1), [doors.hole("Front bedroom door"), (6.31, 7.20, 2.86), doors.hole("Under-stair door"), doors.hole("Bathroom door")], B0
        ),
    )
    H.wall("Border wall, back bay", WALLS, 0, XP - T, XP, sb(8.40, B0, 12.35, B1))
    for n, y in (("bedroom to stair", 6.20), ("stair to bath", 8.20), ("bath to kitchen", 9.80)):
        H.wall(f"Wall, {n}", WALLS, 1, y, y + 0.1, sb(XO + T, B0, 2.85, B1))
    box(g, "Lining beside the stair", WALLS, "Wall white", XO + T, 0.375, 6.30, 8.10, F1, SU - 0.23)  # flush with the beam above, so nobody meets its edge
    # ---- splash-proof plinth over the edge of the floor slab, where rain bounces up
    box(g, "Plinth, front", WALLS, "Plinth", 0.13, 3.0, 2.492, 2.5, -0.085, F1)
    slope(g, "Plinth, carport side", WALLS, "Plinth", 3.0, 3.006, [(2.80, 0.051), (5.0, 0.051), (5.0, F1), (2.80, F1)])
    box(g, "Plinth, entrance", WALLS, "Plinth", 4.25, 5.87, 4.994, 5.0, 0.001, F1)
    box(g, "Plinth, back", WALLS, "Plinth", 0.105, 5.87, 12.5, 12.506, 0.101, F1)
    # ---- upper floor finish. Balconies fall 1.5 % to a grated channel at the edge, with a gully into the downpipe
    holes = unary_union([sb(h[0], h[2], h[1], h[3]) for h in bars.HOLES.values()])
    void = sb(*[bars.VOID[i] for i in (0, 2, 1, 3)])
    top = foot.difference(H.cp).difference(holes).difference(void)
    flat(g, "Upper floor finish", UFLOOR, "Floor tile", top.difference(bath2).difference(SEAT2), ST, F2)
    flat(g, "Upper floor finish, seat of the seam panel", UFLOOR, "Floor tile", SEAT2, ST, F2 - PANEL)
    flat(g, "Upper floor finish, bathroom", UFLOOR, "Floor tile", top.intersection(bath2), ST, B2_)
    for n, x0, x1, y0, yc, h, sp in (("Back", XO, XP, 12.5, 13.70, "rear downpipe", 1.60), ("Carport", 3.0, XP, 5.0, 3.80, "carport downpipe", 4.60)):
        q = bars.HOLES[h]
        w = 1 if yc > y0 else -1
        z = lambda y: ST + 0.045 - 0.015 * abs(y - y0)
        zc_ = z(yc)
        y2, y3 = (q[2], q[3]) if w > 0 else (q[3], q[2])
        k = 0

        def piece(p, r_, a_, b_):
            nonlocal k
            if r_ - p > 0.004 and abs(b_ - a_) > 0.02:
                k += 1
                slope(g, f"{n} balcony finish {k}", UFLOOR, "Paving", p, r_, [(a_, ST), (b_, ST), (b_, z(b_)), (a_, z(a_))])

        for p, r_ in ((x0, q[0]), (q[1], x1)):
            piece(p, r_, y0 if p >= 3.075 or n == "Back" else y0, yc)
        piece(max(q[0], x0), q[1], y3, yc)
        piece(max(q[0], x0), q[1], y0, y2)
        ye = yc + w * 0.10
        lo_, hi_ = sorted((yc, ye))
        e0, e1 = sorted((ye, ye + w * 0.10))
        xg = x0 if n == "Back" else 3.0
        box(g, f"{n} balcony channel grating", STORM, "Steel", xg, x1, lo_, hi_, zc_ - 0.014, zc_ - 0.002)
        for a0, a1 in ((xg, 0.44), (0.56, 5.39), (5.51, x1)) if n == "Back" else ((xg, 3.24), (3.36, x1)):
            if a1 - a0 > 0.02:
                box(g, f"{n} balcony channel bed {'abc'[(a0 > xg) + (a0 > 5)]}", UFLOOR, "Concrete", a0, a1, lo_, hi_, ST, ST + 0.003)
        for a0, a1 in ((xg, sp - 0.03), (sp + 0.03, x1)):
            box(g, f"{n} balcony upstand {'ab'[a0 > xg]}", UFLOOR, "Concrete", a0, a1, e0, e1, ST, ST + 0.18)
        box(g, f"{n} balcony upstand over spout", UFLOOR, "Concrete", sp - 0.03, sp + 0.03, e0, e1, ST + 0.100, ST + 0.18)
        box(g, f"{n} balcony upstand under spout", UFLOOR, "Concrete", sp - 0.03, sp + 0.03, e0, e1, ST, ST + 0.025)
        box(g, f"{n} balcony rail", UWALLS, "Frame dark", xg, x1, e0 + 0.03, e0 + 0.07, ST + 0.18, F2 + 1.0)
        # today nobody may step into the gap between the two balconies
        ys = sorted((y0 + w * 0.004, yc))
        slope(
            g,
            f"{n} balcony plate over the gap",
            DECKU,
            "Steel",
            XP - 0.05,
            5.995,
            [(ys[0], z(ys[0])), (ys[1], z(ys[1])), (ys[1], z(ys[1]) + 0.004), (ys[0], z(ys[0]) + 0.004)],
        )
        box(g, f"{n} balcony guard over the gap", DECKU, "Frame dark", XP, 5.995, e0 + 0.03, e0 + 0.07, ST, F2 + 1.0)
        box(g, f"{n} balcony channel end", DECKU, "Steel", XP, 5.995, lo_, hi_, zc_ - 0.014, zc_ - 0.002)
    slope(g, "Back balcony side screen", UWALLS, "Wall white", XO, XO + 0.1, [(12.5, ST + 0.045), (13.7, ST + 0.027), (13.7, F2 + 1.8), (12.5, F2 + 1.8)])
    # ---- walls, upper floor
    B0, B1 = F2, C2
    gab = lambda y0, y1: Polygon([(y0, B0), (y1, B0), (y1, under(y1))] + ([(7.5, under(7.5))] if y0 < 7.5 < y1 else []) + [(y0, under(y0))])
    H.wall("Upper side wall with gable", UWALLS, 0, XO, XO + T, gab(2.5, 12.5))
    H.wall("Upper bedroom wall to the carport", UWALLS, 0, 2.85, 3.0, gab(2.65, 5.15))
    H.wall("Upper party wall with doorway", UWALLS, 0, XP - T, XP, with_doors(gab(5.0, 12.5), [(7.15, 8.05, U1)], B0))
    H.wall("Upper front bedroom wall", UWALLS, 1, 2.5, 2.65, sb(XO + T, B0, 3.0, under(2.5)).difference(doors.gap("Upper front bedroom window")))
    H.wall(
        "Upper hall and bath front wall",
        UWALLS,
        1,
        5.0,
        5.15,
        with_doors(sb(3.0, B0, XP - T, under(5.0)).difference(doors.gap("Upper bath window")), [doors.hole("Hall balcony door")], B0),
    )
    H.wall(
        "Upper back wall",
        UWALLS,
        1,
        12.35,
        12.5,
        sb(XO + T, B0, XP - T, under(12.5))
        .difference(doors.gap("Upper glass doors, back bedroom", 0.05))
        .difference(doors.gap("Upper glass doors, garden bedroom", 0.05)),
    )
    H.wall("Upper partition, front", UWALLS, 0, 2.85, 2.95, with_doors(sb(5.15, B0, 6.30, B1), [doors.hole("Upper front bedroom door")], B0))
    H.wall("Upper partition, back", UWALLS, 0, 2.85, 2.95, with_doors(sb(8.20, B0, 12.35, B1), [doors.hole("Upper back bedroom door")], B0))
    for n, y in (("bedroom to stair", 6.20), ("stair to back bedroom", 8.20)):
        H.wall(f"Upper wall, {n}", UWALLS, 1, y, y + 0.1, sb(XO + T, B0, 2.85, B1))
    H.wall("Upper wall, hall to bath", UWALLS, 0, 3.875, 3.975, with_doors(sb(5.15, B0, 7.15, B1), [doors.hole("Upper bath door")], B0))
    H.wall("Upper wall, bath to hallway", UWALLS, 1, 7.05, 7.15, sb(3.975, B0, XP - T, B1))
    H.wall("Upper wall, hallway to garden bedroom", UWALLS, 1, 8.05, 8.15, sb(3.975, B0, XP - T, B1))
    H.wall("Upper wall, beside the wardrobe", UWALLS, 0, 3.975, 4.075, sb(8.15, B0, 9.30, B1))
    H.wall("Upper wall, end of hall", UWALLS, 1, 9.30, 9.40, with_doors(sb(2.95, B0, 4.075, B1), [doors.hole("Upper garden bedroom door")], B0))

    # ---- doors and windows
    U = "A" if left else "B"
    for q in doors.DOORS:
        t_, s_ = U + "t" in q["use"], U + "s" in q["use"]
        if t_ or s_:
            door(g, q, (OPEN if q["z"] < 3 else UOPEN) if t_ and s_ else DECK if t_ else FSTAIR)
    if not left:  # openings made now, filled until the split
        h = doors.hole("Front door")
        lv = doors.WINDOWS["Living window"]
        box(g, "Panel in the future front door", DECK, "Wall white", h[0], h[1], 5.0, 5.15, F1, lv[3])
        place(g, "Window in the future front door", DECK, ob.window(h[1] - h[0], round(h[2] - lv[3], 3), 1, "Window, fixed"), frame_to((h[0], 5.0, lv[3])))
        box(g, "Infill of the future stair opening", DECK, "Wall white", 2.85, 2.95, 6.31, 7.20, F1, 2.86)
    for n, (y, x0, x1, z0, z1, k, kind) in doors.WINDOWS.items():
        place(g, n, OPEN if z0 < 3 else UOPEN, ob.window(round(x1 - x0, 3), round(z1 - z0, 3), k, kind), frame_to((x0, y, z0)))
    s_ = F2 + 0.05  # balcony doors stand on a 50 mm sill, so a flooded balcony stays outside
    for n, x0, x1, y in (
        ("hall balcony", 3.075, 3.875, 5.0),
        ("back bedroom", *doors.WINDOWS["Upper glass doors, back bedroom"][1:3], 12.35),
        ("garden bedroom", *doors.WINDOWS["Upper glass doors, garden bedroom"][1:3], 12.35),
    ):
        box(g, f"Raised sill, {n}", UOPEN, "Concrete", x0, x1, y, y + T, F2, s_)

    # ---- roof
    roof_slope(g, "Roof, front slope over bedrooms", XO, 3, 1.9, 7.5, [SKY])
    w2, w3 = (5.41, 5.49, 5.41, 5.49), (4.29, 4.41, 5.89, 6.01)
    roof_slope(g, "Roof, front slope over hall", 3, XP, 4.4, 7.5, [w2, w3])
    v, v2 = (0.405, 0.485, 8.435, 8.515), (0.505, 0.625, 8.535, 8.655)
    roof_slope(g, "Roof, back slope", XO, XP, 7.5, 13.1, [v, v2])
    for p in parts[-3:]:
        p["tag"] = ROOF
    inside = Polygon([(XO + T, 2.65), (2.85, 2.65), (2.85, 5.15), (XP - T, 5.15), (XP - T, 12.35), (XO + T, 12.35)])
    sky = sb(SKY[0], SKY[2], SKY[1], SKY[3])
    flat(
        g,
        "Ceiling",
        ROOF,
        "Wall white",
        inside.difference(H.cp).difference(sky).difference(UPH).difference(unary_union([sb(*[q[i] for i in (0, 2, 1, 3)]) for q in (v, v2, w2)])),
        C2,
        C2 + 0.02,
    )
    x0, x1, y0, y1 = SKY
    w, z = 0.05, C2 + 0.02
    out_ = [sb(x0 - w - 0.01, y0 - w - 0.01, x1 + w + 0.01, y1 + w + 0.01), UPH] + [
        sb(q[0] - 0.02, q[2] - 0.02, q[1] + 0.02, q[3] + 0.02) for q in (v, v2, w2, w3)
    ]
    flat(g, "Roof insulation 75 mm", ROOF, "Insulation", inside.difference(H.cp).difference(unary_union(out_)), z, z + 0.075)
    place(g, "Hatch to the roof space", ROOF, ob.hatch(), frame_to((UPH.bounds[0], UPH.bounds[1], C2)))
    box(g, "Skylight shaft, front", ROOF, "Wall white", x0, x1, y0 - w, y0, z, under(y0 - w))
    box(g, "Skylight shaft, back", ROOF, "Wall white", x0, x1, y1, y1 + w, z, under(y1))
    for n, x in (("left", x0 - w), ("right", x1)):
        prism(
            g, f"Skylight shaft, {n}", ROOF, "Wall white", [(x, y0 - w, z), (x, y1 + w, z), (x, y1 + w, under(y1 + w)), (x, y0 - w, under(y0 - w))], (w, 0, 0)
        )
    prism(g, "Opening skylight over the stair", ROOF, "Glass", [(x, y, under(y) + 0.10) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], (0, 0, 0.03))

    # gutters: 125 x 110 box, 0.5 % fall to the outlet, behind the drip edge of the roof
    def gutter(n, x0, x1, y, way, zt):
        """Falls 0.5 % towards x0, where every outlet is; zt is its top at the high end."""
        t = 0.004
        b, h = 0.125, 0.11
        Y = lambda u: y + way * u
        drop = 0.005 * (x1 - x0)
        lo = zt - drop
        prism(
            g,
            f"Gutter {n}",
            RAIN,
            "Frame dark",
            [
                (x0, Y(0), lo),
                (x0, Y(0), lo - h),
                (x0, Y(b), lo - h),
                (x0, Y(b), lo - 0.01),
                (x0, Y(b - t), lo - 0.01),
                (x0, Y(b - t), lo - h + t),
                (x0, Y(t), lo - h + t),
                (x0, Y(t), lo),
            ],
            (x1 - x0, 0, drop),
        )
        for k, (x, zz) in enumerate(((x0, lo), (x1 - t, zt))):
            e = 0.005 * t
            prism(
                g,
                f"Gutter {n} end {'ab'[k]}",
                RAIN,
                "Frame dark",
                [(x, Y(u), zz - (0 if k == 0 else e) + q) for u, q in ((t, -h + t), (b - t, -h + t), (b - t, -0.01), (t, -0.01))],
                (t, 0, e),
            )

    gutter("back", XO, XP, 13.10, 1, F2 + 2.635)
    gutter("over the bedrooms", XO, 2.98, 1.90, -1, F2 + 2.635)
    gutter("over the hall", 3.02, XP, 4.40, -1, F2 + 3.805)
    # rain canopies over the openings that neither eaves nor balcony shelter
    place(g, "Rain canopy bedroom window", RAIN, ob.shade(2.1, 0.60), frame_to((0.45, 2.5, 2.42), (1, 0, 0), (0, -1, 0)))
    place(g, "Rain canopy balcony door", RAIN, ob.shade(2.24, 0.55), frame_to((3.16, 5.0, F2 + 2.27), (1, 0, 0), (0, -1, 0)))
    # flashing over the 75 mm: one half on each unit, so the joint can move and nothing crosses the border
    for n, x0, x1 in (("border", XP - 0.05, 5.995), ("side line", 0.005, XO + 0.05)):
        fr = 4.4 if n == "border" else 1.9
        slope(
            g,
            f"Flashing on the roof, {n}, front",
            FLASH,
            "Steel",
            x0,
            x1,
            [(fr, under(fr) + 0.14), (7.5, under(7.5) + 0.14), (7.5, under(7.5) + 0.143), (fr, under(fr) + 0.143)],
        )
        slope(
            g,
            f"Flashing on the roof, {n}, back",
            FLASH,
            "Steel",
            x0,
            x1,
            [(7.5, under(7.5) + 0.14), (13.1, under(13.1) + 0.14), (13.1, under(13.1) + 0.143), (7.5, under(7.5) + 0.143)],
        )
        yf = 5.0 if n == "border" else 2.5
        if n == "border":
            box(g, f"Flashing on the front, {n}", FLASH, "Steel", x0, x1, yf - 0.003, yf, 0.10, SU - 0.23)
            box(g, f"Flashing on the front above, {n}", FLASH, "Steel", x0, x1, yf - 0.003, yf, ST + 0.20, under(5.0) - 0.03)
        else:
            box(g, f"Flashing on the front, {n}", FLASH, "Steel", x0, x1, yf - 0.003, yf, -0.05, under(2.5) - 0.03)
        box(g, f"Flashing on the back, {n}", FLASH, "Steel", x0, x1, 12.5, 12.503, 0.12 if n == "border" else 2.0, SU - 0.25)
        box(g, f"Flashing on the back above, {n}", FLASH, "Steel", x0, (x1 if n == "border" else XO), 12.5, 12.503, ST + 0.20, under(12.5) - 0.03)
    # a panel under the balcony hides the pipes over the carport; it lifts out for repair
    flat(g, "Panel under the balcony", UFLOOR, "Wall white", sb(3.0, 3.62, 5.87, 4.97).difference(H.cp).difference(sb(3.05, 4.17, 3.15, 4.27)), 2.80, 2.815)
    box(g, "Panel under the balcony, front", UFLOOR, "Wall white", 3.17, 5.64, 3.62, 3.635, 2.815, SU)
    # ---- carport canopy: 3 % to the street, its own small gutter
    zc = lambda y: 2.44 + 0.03 * y
    for i, x in enumerate((3.0, 5.84)):
        place(g, f"Canopy post {i + 1}", CANOPY, ob.post(2.4344), frame_to((x, 0.20, -0.0944)))
    box(g, "Canopy front beam", CANOPY, "Canopy", 3.0, 5.92, 0.20, 0.28, 2.34, 2.44)
    box(g, "Canopy wall beam", CANOPY, "Canopy", 3.0, 5.87, 4.92, 5.0, 2.48, 2.58)
    slope(g, "Canopy sheet", CANOPY, "Canopy", 3.20, 5.92, [(0.10, zc(0.10)), (4.98, zc(4.98)), (4.98, zc(4.98) + 0.03), (0.10, zc(0.10) + 0.03)])
    [
        slope(g, f"Canopy sheet to the wall {k}", CANOPY, "Canopy", xa_, 3.20, [(p, zc(p)), (q, zc(q)), (q, zc(q) + 0.03), (p, zc(p) + 0.03)])
        for k, xa_, p, q in (("a", 3.0, 0.10, 2.49), ("b", 3.08, 2.49, 2.81), ("c", 3.0, 2.81, 3.80))
    ]

    gutter("over the carport canopy", 3.0, 5.92, 0.10, -1, 2.43)

    # ---- stair, or what keeps its place
    if left:
        stair(g, STAIR)
    else:
        stair(g, FSTAIR)
        x0, x1, y0, y1 = bars.VOID
        flat(g, "Removable floor deck", DECKU, "Timber", sb(x0, y0, x1, y1).difference(H.cp), F2 - 0.15, F2)
        for n, y in (("front", y0), ("back", y1 - 0.05)):
            flat(g, f"Deck bearer, {n}", DECKU, "Structure grey", sb(x0, y, x1, y + 0.05).difference(H.cp), F2 - 0.40, F2 - 0.15)
        place(g, "Store shelves", FURN, ob.shelves(), frame_to((0.38, 6.40, F1), (0, 1, 0), (1, 0, 0)))
        place(g, "Lounge sofa", UFURN, ob.sofa(2, 0.55, 0.125), frame_to((0.38, 6.50, F2), (0, 1, 0), (1, 0, 0)))

    # ---- kitchen, baths, shafts
    K = FIT if left else FSTAIR
    east, west = ((0, 1, 0), (1, 0, 0)), ((0, 1, 0), (-1, 0, 0))  # own x along the street-to-yard direction; facing right, facing left
    place(g, "Tall fridge", K, ob.fridge(), frame_to((0.275, 9.96, F1), *east))
    cab = Polygon([(0.225, 10.62), (0.825, 10.62), (0.825, 11.75), (2.775, 11.75), (2.775, 12.35), (0.225, 12.35)]).difference(H.cp)
    chase = sb(1.13, 12.01, 1.62, 12.35)
    body = lambda n, m, poly, z0, z1: [
        solid(
            n + (f" {i}" if i > 1 else ""),
            m,
            [(x, y, z0) for x, y in list(q.exterior.coords)[:-1]],
            (0, 0, z1 - z0),
            [[(x, y, z0) for x, y in list(h.coords)[:-1]] for h in q.interiors],
        )
        for i, q in enumerate((orient(q.simplify(1e-6)) for q in (poly.geoms if hasattr(poly, "geoms") else [poly])), 1)
    ]
    place(
        g,
        "Kitchen",
        K,
        define(
            "Kitchen, L-shaped, worktop 600 deep, 890 high",
            body("cabinets", "Timber", cab.difference(chase.buffer(0.05, join_style=2)), 0.10, 0.85)
            + body("cabinets plinth", "Frame dark", cab.buffer(-0.05, join_style=2).difference(chase.buffer(0.05, join_style=2)), 0, 0.10)
            + body("worktop", "Fittings", cab, 0.85, 0.89),
        ),
        frame_to((0, 0, F1)),
    )
    place(g, "Sink", K, ob.sink(), frame_to((1.18, 12.28, F1 + 0.89), (1, 0, 0), (0, -1, 0)))
    place(g, "Hob", K, ob.hob(), frame_to((0.27, 10.92, F1 + 0.89), *east))
    place(g, "Range hood", K, ob.hood(), frame_to((0.225, 10.92, F1 + 1.55), *east))
    place(g, "Toilet", FIT, ob.toilet(), frame_to((0.225, 9.39, B1_), *east))
    place(g, "Wash basin", FIT, ob.basin(), frame_to((2.20, 8.30, F1)))
    place(g, "Shower screen", FIT, ob.screen(0.80), frame_to((1.72, 8.30, B1_), *east))
    place(g, "Shower set", FIT, ob.shower(), frame_to((1.24, 8.30, 1.17)))
    place(g, "Mirror", FIT, ob.mirror(), frame_to((2.20, 8.30, F1 + 0.95)))
    place(g, "Towel rail", FIT, ob.hooks(), frame_to((2.30, 9.80, F1 + 1.40), (1, 0, 0), (0, -1, 0)))
    place(g, "Floor drain 1", FIT, ob.drain(), frame_to((1.21, 8.86, B1_)))
    place(g, "Upper toilet", UFIT, ob.toilet(), frame_to((5.775, 6.20, B2_), *west))
    place(g, "Upper wash basin", UFIT, ob.basin(), frame_to((4.85, 7.05, F2), (1, 0, 0), (0, -1, 0)))
    place(g, "Upper shower screen", UFIT, ob.screen(0.445), frame_to((3.975, 5.95, B2_)))
    place(g, "Upper shower set", UFIT, ob.shower(), frame_to((3.975, 5.55, F2 + 1.0), *east))
    place(g, "Upper mirror", UFIT, ob.mirror(), frame_to((4.85, 7.05, F2 + 0.99), (1, 0, 0), (0, -1, 0)))
    place(g, "Upper towel rail", UFIT, ob.hooks(), frame_to((5.20, 7.05, F2 + 1.55), (1, 0, 0), (0, -1, 0)))
    box(g, "Upper bathroom sill", UFIT, "Fittings", 3.875, 3.975, 6.095, 6.905, F2, F2 + 0.018)
    place(g, "Floor drain 2", UFIT, ob.drain(), frame_to((4.41, 5.56, B2_)))
    lambda x0, x1, y0, y1, t=0.012: sb(x0, y0, x1, y1).difference(sb(x0 + t, y0 + t, x1 - t, y1 - t))
    # risers boxed tight into their corners: no slot behind that nobody can clean
    c1 = sb(0.225, 8.30, 0.64, 8.67).difference(sb(0.392, 8.412, 0.628, 8.658)).difference(H.cp)
    c2 = sb(5.31, 5.15, XP - T, 5.59).difference(sb(5.322, 5.322, 5.578, 5.578)).difference(H.cp)
    flat(g, "Vent shaft casing, ground floor", FIT, "Wall white", c1, B1_, CG)
    flat(g, "Vent shaft casing, upper floor", UFIT, "Wall white", c1, F2, C2 - 0.36)
    flat(g, "Vent shaft casing, upper floor, top", UFIT, "Wall white", c1.difference(sb(0, 0, 9, 8.38)).difference(sb(0, 0, 0.36, 9)), C2 - 0.36, C2)
    flat(g, "Pipe casing in the living room", FIT, "Wall white", c2, F1, CG)
    flat(g, "Vent casing in the upper bath", UFIT, "Wall white", c2, B2_, C2 - 0.36)
    flat(g, "Vent casing in the upper bath, top", UFIT, "Wall white", c2.difference(sb(0, 0, 9, 5.28)).difference(sb(5.64, 0, 9, 9)), C2 - 0.36, C2)
    # ---- one flat ceiling over the ground floor, with hatches where pipes must be reached
    rooms = [sb(0.225, 2.65, 2.85, 6.20), sb(0.225, 8.30, 2.85, 9.80), sb(0.225, 9.90, 2.95, 12.35), sb(2.95, 5.15, XP - T, 12.35)]
    hatch = [sb(4.45, 5.75, 4.95, 6.25), sb(5.05, 6.35, 5.55, 6.85), sb(1.90, 9.05, 2.40, 9.55)]
    cl = unary_union(rooms).difference(H.cp).difference(sb(5.31, 5.15, XP - T, 5.59)).difference(sb(0.225, 8.30, 0.64, 8.67)).difference(unary_union(hatch))
    flat(g, "Ground floor ceiling", ROOF, "Wall white", cl, CG, CG + 0.02)
    for i, q in enumerate(hatch):
        place(g, f"Ceiling hatch {'abc'[i]}", ROOF, ob.hatch(), frame_to((q.bounds[0], q.bounds[1], CG)))

    place(g, "Jet washer 1", FIT, ob.jet(), frame_to((0.55, 9.80, 0.62), (1, 0, 0), (0, -1, 0)))
    place(g, "Jet washer 2", UFIT, ob.jet(), frame_to((5.775, 6.50, F2 + 0.35), (0, -1, 0), (-1, 0, 0)))
    place(g, "Grease trap", K, ob.grease(), frame_to((1.09, 11.98, F1)))
    box(g, "Hood duct cover, below", K, "Wall white", 0.565, 0.74, 10.98, 12.35, 2.645, 2.665)
    box(g, "Hood duct cover, side", K, "Wall white", 0.72, 0.74, 10.98, 12.35, 2.665, CG)
    box(g, "Hood duct cover, end", K, "Wall white", 0.565, 0.72, 10.98, 11.00, 2.665, CG)
    flat(g, "Hood chimney", K, "Steel", sb(0.55, 11.115, 0.72, 11.285).difference(sb(0.57, 11.135, 0.70, 11.265)), F1 + 1.85, 2.645)
    place(g, "Access panel to the stack", FIT, ob.panel(), frame_to((5.31, 5.24, F1 + 0.15), (0, 1, 0), (-1, 0, 0)))
    place(g, "Drying rail", WEQ, ob.airer(), frame_to((2.45, 13.20, 2.13)))
    for n, x, y in (("roof drain, left", 0.50, 12.95), ("roof drain, turn", 4.22, 12.95)):
        place(g, f"Rodding cover, {n}", WEQ, ob.cover(), frame_to((x - 0.1, y - 0.1, 0.10 - 0.02 * (y - 0.1 - 12.5) - 0.010), (1, 0, 0), (0, 1, -0.02)))
    for n, x in (("roof drain, with flap valve", 4.12), ("yard drain, with flap valve", 4.38), ("carport drain, with flap valve", 3.14)):
        place(g, f"Rodding cover, {n}", WEQ, ob.cover(), frame_to((x, 0.60, -0.098), (1, 0, 0), (0, 1, 0.02)))
    place(g, "Rodding cover, front downpipe", WEQ, ob.cover(), frame_to((0.11, 0.60, -0.138), (1, 0, 0), (0, 1, 0.02)))
    place(g, "Rodding cover, stack in the living room", WEQ, ob.cover(), frame_to((5.35, 6.55, F1 - 0.012)))
    place(g, "Water meter chamber", WEQ, ob.meter_box(), frame_to((1.59, 0, -0.405)))

    # ---- furniture and car
    if left:
        place(g, "Front room sofa", FURN, ob.sofa(2, 0.62, 0.15), frame_to((0.24, 3.19, F1), *east))
        place(g, "Front room desk", FURN, ob.desk(), frame_to((0.45, 5.58, F1)))
        place(g, "Front room chair", FURN, ob.chair(), frame_to((0.94, 5.73, F1), (1, 0, 0), (0, -1, 0)))
        place(g, "Dining table", FURN, ob.table(1.6, 0.85), frame_to((4.15, 10.35, F1)))  # one end at the border wall: a wide way past it
        for i, x in enumerate((4.26, 4.74, 5.22)):
            place(g, f"Dining chair {i + 1}", FURN, ob.chair(), frame_to((x, 11.05, F1)))
            place(g, f"Dining chair {i + 4}", FURN, ob.chair(), frame_to((x, 10.50, F1), (1, 0, 0), (0, -1, 0)))
    else:
        # the owner's TV room: the TV on the border wall, an L-shaped sofa in the corner across from it, glass doors free
        place(g, "L sofa", FURN, ob.sofa_L(), frame_to((0.235, 9.915, F1), *east))
        place(g, "TV", FURN, ob.tv(), frame_to((5.765, 10.0, F1), *west))
        place(g, "Bedroom 1 bed", FURN, ob.bed(1.4), frame_to((0.24, 3.28, F1), *east))
        place(g, "Bedroom 1 wardrobe", FURN, ob.wardrobe(1.6), frame_to((0.24, 6.17, F1), (1, 0, 0), (0, -1, 0)))
    place(g, "Bedroom 2 bed", UFURN, ob.bed(1.4), frame_to((0.24, 3.28, F2), *east))
    place(g, "Bedroom 2 wardrobe", UFURN, ob.wardrobe(1.6), frame_to((0.24, 6.17, F2), (1, 0, 0), (0, -1, 0)))
    place(g, "Bedroom 3 bed", UFURN, ob.bed(), frame_to((0.24, 9.66, F2), *east))
    place(g, "Bedroom 3 wardrobe", UFURN, ob.wardrobe(1.2), frame_to((0.68, 8.31, F2)))
    place(g, "Bedroom 4 bed", UFURN, ob.bed(), frame_to((5.76, 10.12, F2), *west))
    place(g, "Bedroom 4 wardrobe", UFURN, ob.wardrobe(1.5), frame_to((4.10, 8.16, F2)))
    place(g, "Car", FURN, ob.car(), frame_to((4.03, 0.12, -0.0976), (1, 0, 0), (0, 1, 0.02)))

    # ---- MEP
    for p in mep.PIPES:
        H.pipe(p["name"], p["sys"], p["d"], p["pts"], FSTAIR if not left and p["name"] in mep.KITCHEN else None)
    for q in mep.DEV:
        H.device(q)
    if not left:
        for q in mep.RIGHT_TODAY:
            H.device(q, DECK)
    place(g, "Septic biofilter", WEQ, ob.septic(), frame_to((0.40, 0.30, -1.16)))
    slope(g, "Tank plinth", LAND, "Concrete", 0.74, 1.44, [(12.62, 0.0976), (13.32, 0.0836), (13.32, 0.20), (12.62, 0.20)])
    place(g, "Water tank", WEQ, ob.tank(), frame_to((1.07, 12.97, 0.20)))
    place(g, "Booster pump", WEQ, ob.pump(), frame_to((1.48, 12.50, 0.42)))
    box(g, "Water meter", WEQ, "Steel", 1.66, 1.80, 0.08, 0.22, -0.31, -0.19)
    for n, x, z in ((4, 5.02, F2 + 0.10), (3, 2.46, F2 + 0.10)):
        place(g, f"AC outdoor unit {n}", POWER, ob.ac_out(), frame_to((x, 12.5, z)))  # on brackets, clear of every door
    place(g, "AC outdoor unit 5", POWER, ob.ac_out_big(), frame_to((4.62, 12.5, 2.38)))
    # both front units stand at the house wall under the bathroom window: hidden by the rail, and a metre away from it, so that
    # no child can climb over on them
    for n, x in ((1, 4.19), (2, 5.00)):
        place(g, f"AC outdoor unit {n}", POWER, ob.ac_floor(), frame_to((x, 5.0, ST + 0.045), (1, 0, 0), (0, -1, -0.015)))
    place(g, "Washing machine", WEQ, ob.washer(), frame_to((2.76, 12.58, 0.10)))

    # ---- the example facade: a layer over the base building, a customer request
    place(g, "Facade", SKIN, skin.one_unit(ST, SKY, [v, v2, w2, w3]))
    place(g, "Facade garden", SKING, skin.garden())

    if not left:
        place(g, "Facade at the future door", SKINJ, skin.closed_door())

    # ---- the day of the split
    H.wall("Future border wall, front bay", SPLIT, 0, XP - T, XP, sb(5.3, F1, 8.1, SU), "Future split wall")
    H.wall("Future wall in the upper doorway", SPLIT, 0, XP - T, XP, sb(7.15, F2, 8.05, U1), "Future split wall")
    slope(
        g, "Future yard wall", SPLIT, "Future split wall", 5.925, 6, [(12.52, 0.0996), (14.40, 0.062), (14.40, 0.075), (14.90, 0.075), (14.90, 2), (12.52, 2)]
    )
    for n, y0, y1 in (("back", 12.52, 13.70), ("carport", 3.80, 4.98)):
        box(g, f"Future {n} balcony screen", SPLIT, "Future split wall", 5.87, 5.92, y0, y1, ST + 0.045, F2 + 1.8)


def site():
    s = "Existing site"
    STREET + 0.05  # the street as estimated, not surveyed
    for n, x0, x1 in (("left", -3, 0), ("right", 12, 15)):
        box(s, f"Neighbour ground {n}", SITE, "Open ground", x0, x1, 0, 15, -0.25, -0.15)
    box(s, "Drain wall, road side", SITE, "Concrete", -3, 15, -0.85, -0.65, -0.65, -0.22)
    box(s, "Drain bottom", SITE, "Frame dark", -3, 15, -0.85, 0, -0.75, -0.65)
    outs = [(q[0], q[2], p["d"] / 2) for p in mep.PIPES for q in (p["pts"][0], p["pts"][-1]) if q[1] == -0.20]
    w = sb(-3, -0.65, 15, -0.17)
    for x, z, r in outs:
        for q in (x, 12 - x):
            w = w.difference(sb(q - r - 0.002, z - r - 0.002, q + r + 0.002, z + r + 0.002))
    for n, p in enumerate(w.geoms if hasattr(w, "geoms") else [w], 1):
        p = orient(p.simplify(1e-6))
        prism(
            s,
            f"Drain wall, plot side {n}",
            SITE,
            "Concrete",
            [(x, -0.2, z) for x, z in list(p.exterior.coords)[:-1]],
            (0, 0.2, 0),
            [[(x, -0.2, z) for x, z in list(h.coords)[:-1]] for h in p.interiors],
        )
    box(s, "Crossing over the drain, 6.1 m", SITE, "Concrete", 2.95, 9.05, -0.85, -0.65, -0.22, -0.10)
    box(s, "Drain grating, lift-out, for cars, 6.1 m", SITE, "Steel", 2.95, 9.05, -0.65, -0.2, -0.16, -0.10)
    box(s, "Crossing edge", SITE, "Concrete", 2.95, 9.05, -0.2, 0, -0.17, -0.10)
    box(s, "Verge", SITE, "Garden", -3, 15, -1.1, -0.85, -0.30, -0.15)
    box(s, "Kerb", SITE, "Structure grey", -3, 15, -1.25, -1.1, -0.30, -0.13)
    box(s, "Road", SITE, "Concrete", -3, 15, -7.25, -1.25, -0.35, STREET)


def reception():
    """The front bay, left and right together, as the place to receive guests: the owner's choice, a modular sofa of four seats
    with an ottoman at each end, its back to the panel over the middle pillars. Symmetric about the border; 2.90 x 1.62 m."""
    place("Facade over the joint (today)", "Facade cover board", SKINJ, skin.cover(ST))
    place("Guest reception (today)", "Reception sofa", FURN, ob.sofa(4, 0.65, 0.15, ott=True), frame_to((4.55, 8.06, F1), (1, 0, 0), (0, -1, 0)))


def build():
    bars.build()
    parts.clear()
    COMP.clear()
    INST.clear()
    unit("tmp", "storage")
    b = list(mirror(parts, "Unit B (right)"))
    over = np.diag([-1.0, 1, 1, 1])
    over[0, 3] = 12
    right = {k.replace("tmp|", "Unit B (right)|"): dict(q, group="Unit B (right)", M=(over @ np.array(q["M"])).tolist()) for k, q in INST.items()}
    for p in b:
        if "inst" in p:
            p["inst"] = p["inst"].replace("tmp|", "Unit B (right)|")
    parts.clear()
    INST.clear()
    unit("Unit A (left)", "cooking")
    parts.extend(b)
    INST.update(right)
    site()
    seam()
    reception()
    MEPT = {t for t in TAGS if "30" <= t[:2] <= "37"}
    SW_ = {SWING, SWINGU}
    fut = {FSTAIR, SPLIT}
    now = {DECK, DECKU, FURN, UFURN}
    up = {UFLOOR, UWALLS, UOPEN, UFIT, UFURN, DECKU, SWINGU}
    lid = {ROOF, FROOF, RAIN, CANOPY, FLASH}
    pick = lambda *h: [t for t in TAGS if t not in set().union(*h, {SKIN, SKING, SKINJ})]
    plan = dict(eye=(6, 6.5, 40), target=(6, 6.5, 0), ortho=18)
    ins = dict(eye=(6, -7, 18), target=(6, 8, 3), ortho=0)
    pic = dict(eye=(-7, -15, 9), target=(6, 6, 2.6), ortho=0)
    sc = [
        dict(name="1 Today - one house", tags=pick(fut, MEPT - {STORM}, SW_), **pic),
        dict(name="2 Ground floor today", tags=pick(fut, lid, up, MEPT), **plan),
        dict(name="3 Upper floor today", tags=pick(fut, lid, MEPT, {SWING}), **plan),
        dict(name="4 Inside, roof off", tags=pick(fut, lid, MEPT, SW_), **ins),
        dict(name="5 Ground floor after the split", tags=pick(now, lid, up, MEPT), **plan),
        dict(name="6 Upper floor after the split", tags=pick(now, lid, MEPT, {SWING}), **plan),
        dict(name="7 Frame", tags=[LAND, FRAME, FROOF, UFLOOR, STAIR], eye=(-7, -13, 8), target=(6, 7, 2), ortho=0),
        dict(name="8 Rain and drainage", tags=[FRAME, UFLOOR, RAIN, STORM, WASTE, WEQ, SITE], eye=(-7, -13, 8), target=(6, 7, 2), ortho=0),
        dict(
            name="9 Water, power, lights, network",
            tags=[FRAME, UFLOOR, STAIR, WATER, WASTE, WEQ, LIGHT, SWS, POWER, NET, FIT, UFIT],
            eye=(-7, -13, 9),
            target=(6, 7, 2.5),
            ortho=0,
        ),
    ]
    sc.insert(1, dict(name="1b Today, with the example facade", tags=pick(fut, MEPT - {STORM}, SW_, {FURN}) + [SKIN, SKING, SKINJ], **pic))
    return dict(note=project.NOTE, components=list(COMP.values()), instances=list(INST.values()), parts=list(parts), tags=TAGS, materials=MAT, scenes=sc)


if __name__ == "__main__":
    json.dump(build(), open(sys.argv[1], "w"), indent=1)
    print(len(parts), "solids;", len(COMP), "components, placed", len(INST), "times")
