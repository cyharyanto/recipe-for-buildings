"""Doors, windows, kitchen, baths and furniture, each at its place: today, and in the two homes after the split.

Everything is put by its unit, so its needs come along. When a thing is moved, they move with it, and the checks ask again.
"""

import math

import layers as ly
import things as t
from levels import BACK, DEPTH, F1, F2, FRONT, IN, OUT, STAIR
from plan import FACE, HATCHES, HOOD, T, WALLS
from shapes import bx
from solids import block, solid
from solids import side as profile
from units import AFTER, BOTH, TODAY, Kind, define, put

JAMB, LEAF = 0.045, 0.04
INNER, OUTER = IN + T, OUT - T  # faces of the walls at the border and at the neighbour
TURN = {"back": 1, "front": -1, "out": -1, "in": 1}  # which way the own x axis runs along the wall
CLEAR = {}  # what is left to walk through
LEDGE = BACK - T - 0.10  # the panel before the pipes of the upper bath


def leaf_at(w, h, hinge, turn, name="leaf", mat="Timber", z=0.008, part=(0.0, None), across=(0.0, -LEAF)):
    """A leaf of width w that turns about hinge (x), opened by `turn` degrees; it lies along -sign(hinge) when it is shut.
    part and across: only a piece of it, such as its handle: from and to along the leaf, and through its thickness"""
    s = -1 if hinge > 0 else 1
    c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    d, e = (s * c, n), (-s * n, c)
    at = lambda p, q: (hinge + d[0] * p + e[0] * q, d[1] * p + e[1] * q)
    p0, p1 = part[0], w if part[1] is None else part[1]
    return solid(name, mat, [(*at(p, q), z) for p, q in ((p0, across[0]), (p1, across[0]), (p1, across[1]), (p0, across[1]))], (0, 0, h))


def handles(w, hinge, turn):
    """A lever on each side, which a closed fist can press, 1.0 m high"""
    return [
        leaf_at(w, 0.025, hinge, turn, f"handle {n} of the leaf", "Steel", 1.0, (w - 0.17, w - 0.04), q)
        for n, q in ((1, (0.055, 0.0)), (2, (-LEAF, -LEAF - 0.055)))
    ]


def door(o, thick, upstairs=False):
    """Own y runs to the side where it opens; 0 is the face of the wall there."""
    w, h = round(o.b - o.a, 3), o.z1
    r = w / 2
    side = (1 if o.hinge == "b" else -1) * TURN[o.into]  # at which end of its own axis it hangs
    if o.kind == "sliding":
        trim = 0.02
        body = [
            block("lining 1", "Timber light", -r, -r + trim, -thick, 0, 0, h),
            block("lining 2", "Timber light", r - trim, r, -thick, 0, 0, h),
            block("lining 3", "Timber light", -r + trim, r - trim, -thick, 0, h - trim, h),
        ]
        x = side * 0.45  # drawn half open
        body += [
            block("leaf", "Timber", x - r - 0.02, x + r + 0.02, 0.01, 0.05, 0.01, h + 0.01),
            block("track", "Dark metal", *sorted((-side * (r + 0.03), side * (r + w + 0.03))), 0.0, 0.055, h + 0.02, h + 0.07),
        ]
        edge = x - side * (r - 0.05)  # the end of the leaf that one pulls
        body += [
            block("handle 1 of the leaf", "Steel", edge - 0.012, edge + 0.012, 0.05, 0.09, 0.85, 1.15),
            block("handle 2, let into the leaf", "Steel", edge - 0.02, edge + 0.02, 0.006, 0.01, 0.85, 1.15),
            block("lock of the leaf, opens from outside", "Steel", *sorted((edge - side * 0.045, edge - side * 0.015)), 0.05, 0.065, 0.78, 0.83),
        ]
        CLEAR[o.name] = w - 2 * trim
        spaces = (("move", "the leaf slides here", (*sorted((side * r, side * (r + w + 0.02))), 0.0, 0.095, 0.02, h)),)
        return Kind(
            define(f"Sliding door {w * 1000:.0f} x {h * 1000:.0f}, wall {thick * 1000:.0f}, to the {'right' if side > 0 else 'left'}", body),
            spaces=spaces,
            held="wall",
            source="opening of SNI 03-0675-1989; the leaf of 940 mm hangs before the wall",
            size=(w, thick, h),
        )
    main = 0.90 if o.kind == "entrance" else w - 2 * JAMB + 0.01
    hang = side * (r - JAMB)
    body = [
        block("jamb 1", "Timber light", -r, -r + JAMB, -thick, 0, 0, h),
        block("jamb 2", "Timber light", r - JAMB, r, -thick, 0, 0, h),
        block("head", "Timber light", -r + JAMB, r - JAMB, -thick, 0, h - JAMB, h),
    ]
    glass, turn = o.kind == "garden", 90 if o.kind == "entrance" else 50
    up = 0.043 if glass and upstairs else 0.008  # on the balcony the leaf shuts against a sill; below, a seal drops when it shuts, and wheels roll in
    body.append(leaf_at(main, h - JAMB - 0.007 - up, hang, turn, mat="Glass frosted" if o.name == "P9" else "Glass" if glass else "Timber", z=up))
    body += handles(main, hang, turn)
    if glass:
        body += [
            leaf_at(main, 0.05, hang, turn, f"mark {i + 1} of the leaf", "Glass frosted", z, (0.06, main - 0.06), (0.001, -LEAF - 0.001))
            for i, z in enumerate((1.05, 1.50))
        ]
        # on the balcony the leaf shuts behind an upstand that is higher than its lower edge, so no wind drives rain below it
        body += (
            [
                block("sill", "Steel", -r + JAMB, r - JAMB, -LEAF - 0.004, 0, 0, 0.035),
                block("sill, upstand", "Steel", -r + JAMB, r - JAMB, -thick, -LEAF - 0.004, 0, 0.055),
            ]
            if upstairs
            else []
        )
        inner = 0.0 if upstairs else -thick  # the face towards the room
        body += [block("screen in its case above the door", "Dark metal", -r, r, *sorted((inner, inner + (0.05 if upstairs else -0.05))), h + 0.005, h + 0.06)]
    if o.kind in ("entrance", "garden"):  # a second catch, too high for a small child
        body += [
            leaf_at(
                main,
                0.05,
                hang,
                turn,
                "high catch of the leaf",
                "Steel",
                1.55,
                (main - 0.10, main - 0.04),
                (0.02, 0.0) if o.kind == "entrance" or upstairs else (-LEAF, -LEAF - 0.02),
            )
        ]
    if o.kind in ("entrance", "garden") and not upstairs:  # the step of 20 mm becomes a slope
        a, b = (0.0, 0.07) if o.kind == "garden" else (-thick, -thick - 0.07)
        body += [profile("bevel", "Steel", [(a, -0.019), (b, -0.019), (b, -0.016), (a, 0.0)], -r + JAMB, r - JAMB)]
    if o.kind in ("entrance", "garden") and not upstairs:
        body += [leaf_at(main, 0.012, hang, turn, "drop seal of the leaf", "Dark metal", 0.0, (0.02, main - 0.02), (-0.012, -0.028))]
    CLEAR[o.name] = w - 2 * JAMB - (0 if glass else LEAF)  # the glass doors hang on hinges that take the leaf out of the opening
    if o.kind == "entrance":
        rest = w - 2 * JAMB - main
        body.append(leaf_at(rest, h - JAMB - 0.015, -hang, 0, "second leaf"))
        CLEAR[o.name] = main - LEAF
        CLEAR[o.name + " with both leaves"] = w - 2 * JAMB - 2 * LEAF
    swing = (*sorted((hang, hang - side * main)), 0.0, main, 0.02, h)
    names = dict(entrance="Front door", garden="Glass door", hinged="Door")
    comp = define(
        f"{names[o.kind]} {w * 1000:.0f} x {h * 1000:.0f}, wall {thick * 1000:.0f}, hung {'right' if side > 0 else 'left'}{', with a sill' if glass and upstairs else ''}",
        body,
    )
    return Kind(comp, spaces=(("move", "the leaf turns here", swing),), held="wall", source="opening and leaf of SNI 03-0675-1989", size=(w, thick, h))


OUT_OF = ("J8",)  # the only opening to the outside of a room to sleep in: somebody has to get out through it


def window(o, thick):
    """Outside is -y. From there inwards: glass, and a fine mesh of steel wire in a frame. One thing keeps out mosquitoes and burglars and a small child in, and
    one sees through it. The glass slides or folds behind it, moved through a flap in the frame"""
    w, h = round(o.b - o.a, 3), round(o.z1 - o.z0, 3)
    r, f = w / 2, 0.05
    y0, y1 = -thick + 0.03, -thick + 0.09
    body = [
        block("frame 1", "Dark metal", -r, -r + f, y0, y1, 0, h),
        block("frame 2", "Dark metal", r - f, r, y0, y1, 0, h),
        block("frame 3", "Dark metal", -r + f, r - f, y0, y1, 0, f),
        block("frame 4", "Dark metal", -r + f, r - f, y0, y1, h - f, h),
    ]
    out = o.name in OUT_OF
    if o.kind == "window":
        body += [
            block("pane fixed", "Glass", -r + f, 0.02, y0 + 0.01, y0 + 0.02, f, h - f),
            block("pane sliding", "Glass", -0.02, r - f, y0 + 0.035, y0 + 0.045, f, h - f),
            block("meeting rail", "Dark metal", -0.02, 0.02, y0 + 0.02, y0 + 0.035, f, h - f),
        ]
        if out:  # the mesh before the sliding pane hangs in a frame of its own
            a, b, z = 0.0, r - f, min(1.45 - o.z0, h - 0.12)
            body += [
                block(f"escape frame {i}", "Steel", *q)
                for i, q in enumerate(
                    (
                        (a, a + 0.02, y1 + 0.012, y1 + 0.022, f, h - f),
                        (b - 0.02, b, y1 + 0.012, y1 + 0.022, f, h - f),
                        (a + 0.02, b - 0.02, y1 + 0.012, y1 + 0.022, f, f + 0.02),
                        (a + 0.02, b - 0.02, y1 + 0.012, y1 + 0.022, h - f - 0.02, h - f),
                    ),
                    1,
                )
            ]
            body += [block("release of the mesh, without a key", "Steel", a + 0.002, a + 0.032, y1 + 0.022, y1 + 0.032, z, z + 0.08)]
    elif o.kind == "tall":
        body += [
            block("pane, frosted", "Glass frosted", -r + f, r - f, y0 + 0.02, y0 + 0.03, f, 1.45),
            block("rail", "Dark metal", -r + f, r - f, y0, y1, 1.45, 1.50),
        ]
        k = math.ceil((h - f - 1.50) / 0.075)
        step = (h - f - 1.50 - 0.005) / k
        body += [
            profile(
                f"louvre {i + 1}",
                "Glass frosted",
                [
                    (y0 + 0.004, 1.50 + i * step),
                    (y1 - 0.004, 1.50 + (i + 1) * step - 0.004),
                    (y1 - 0.004, 1.50 + (i + 1) * step + 0.004),
                    (y0 + 0.004, 1.50 + i * step + 0.008),
                ],
                -r + f,
                r - f,
            )
            for i in range(k)
        ]
    else:
        body += [
            block("pane, frosted", "Glass frosted", -r + f, r - f, y0 + 0.02, y0 + 0.03, f, h - f),
            block("hinge 1", "Steel", -r + 0.12, -r + 0.18, y0 - 0.012, y0, h - f - 0.01, h - 0.01),
            block("hinge 2", "Steel", r - 0.18, r - 0.12, y0 - 0.012, y0, h - f - 0.01, h - 0.01),
            block("handle", "Steel", -0.05, 0.05, y1 + 0.012, y1 + 0.03, 0.015, 0.035),
        ]
    body += [block("mesh", "Screen", -r + 0.01, r - 0.01, y1 - 0.007, y1 - 0.005, (1.46 if o.kind == "tall" else 0.01), h - 0.01)]
    names = dict(
        window="Sliding window with a steel mesh" + (", half of it opens from inside" if out else ""),
        tall="Tall window with louvres and a steel mesh",
        high="High window, hinged above, with a steel mesh",
    )
    return Kind(
        define(f"{names[o.kind]} {w * 1000:.0f} x {h * 1000:.0f}, wall {thick * 1000:.0f}", body),
        held="wall",
        source="opening of SNI 03-0675-1989",
        size=(w, thick, h),
    )


def vent(o, thick):
    """Open while the fan runs, shut while the air conditioner does"""
    w, h = round(o.b - o.a, 3), round(o.z1 - o.z0, 3)
    body = [block(f"slat {i + 1}", "Timber light", -w / 2, w / 2, -thick + 0.01, -0.02, 0.02 + i * 0.075, 0.035 + i * 0.075) for i in range(5)]
    body += [
        block("shutter, drawn half open", "Timber", 0.0, w / 2, -0.016, -0.004, 0.0, h - 0.004),
        block("knob of the shutter", "Steel", w / 2 - 0.03, w / 2 - 0.01, -0.004, 0.012, 0.03, 0.05),
        block("rod of the shutter", "Steel", w / 2 - 0.024, w / 2 - 0.016, 0.012, 0.020, -0.62, 0.05),
    ]  # one moves it from the floor
    return Kind(
        define(f"Air grille {w * 1000:.0f} x {h * 1000:.0f} with a shutter, wall {thick * 1000:.0f}", body), held="wall", source="built in", size=(w, thick, h)
    )


def doors_and_windows(h):
    for w in WALLS:
        floor, thick = (F1 if w.z[0] < 1 else F2), round(w.at[1] - w.at[0], 3)
        for o in w.openings:
            if o.kind in ("gap", "wardrobe", "duct"):
                continue
            into = o.into or {"u": "back" if w.at[0] < 7 else "front", "y": "out"}[w.along]
            face = w.at[1] if into in ("back", "out") else w.at[0]
            m = (o.a + o.b) / 2
            u, y = (m, face) if w.along == "u" else (face, m)
            kind = vent(o, thick) if o.kind == "vent" else window(o, thick) if o.kind in ("window", "tall", "high") else door(o, thick, floor == F2)
            put(h, o.name, kind, u, y, floor + o.z0, into, ly.OPEN, o.rooms[0])
            if o.name in ("J4", "J5", "J6", "J8", "P5"):  # rooms to sleep in can be shut off from sight and glare
                inner = w.at[1] if w.at[0] < 7 else w.at[0]
                put(
                    h,
                    f"Tirai {o.name}",
                    t.blind(round(o.b - o.a, 3), 0 if o.kind == "garden" else 0.45),
                    m,
                    inner,
                    floor + o.z1 + (0.07 if o.kind == "garden" else 0.01),
                    "back" if w.at[0] < 7 else "front",
                    ly.FURN,
                    o.rooms[0],
                )


def baths(h):
    g = lambda name, kind, u, y, z, way, when=BOTH: put(h, name, kind, u, y, z, way, ly.FIT, "bath", when)
    f = F1
    a, b = 3.42, 4.76  # the board before the pipes. It carries the basin, the toilet and its rails, with a steel frame behind it
    board = define(
        "Board before the pipes of the lower bath, on a steel frame of 50 x 35 x 4 from raft to floor slab",
        [
            block("front", "Ceiling", -(b - a) / 2, 4.56 - (a + b) / 2, 0.005, 0.025, 0.0, 2.42),
            block("front below the window", "Ceiling", 4.56 - (a + b) / 2, (b - a) / 2, 0.005, 0.025, 0.0, 1.22),
            *(
                block(f"shim {i}", "Timber light", x - (a + b) / 2, x + 0.03 - (a + b) / 2, 0.0, 0.005, 0.0, 1.18)
                for i, x in ((1, a), (2, 4.45), (3, 4.595), (4, b - 0.03))
            ),
            *(
                block(f"frame {i}", "Steel", x - 0.025 - (a + b) / 2, x + 0.025 - (a + b) / 2, -0.03, 0.005, -0.05, 3.03)
                for i, x in ((1, 3.945), (2, 4.14), (3, 3.49))
            ),
            *(block(f"frame, rail {i}", "Steel", 3.50 - (a + b) / 2, 3.92 - (a + b) / 2, -0.03, 0.005, z, z + 0.03) for i, z in ((1, 0.74), (2, 1.24))),
        ],
    )
    g(
        "Papan pipa KM bawah",
        Kind(
            board,
            held="floor",
            source="built in. Basin, toilet and rail are bolted to the steel frame; the pipes are reached from the car place, and nothing comes loose then",
            size=(b - a, 0.055, 2.42),
        ),
        (a + b) / 2,
        HOOD + T,
        f,
        "back",
    )
    g("Wastafel KM bawah", t.basin(0.42, 0.42, seated=True, hot=0.10), 3.655, FACE, f, "back")
    g("Kloset KM bawah", t.toilet(at_hand=True, cold=-0.25), 4.28, FACE, f, "back")
    g("Pegangan lipat 1", t.fold_rail(), 3.945, FACE, f, "back")
    g("Pegangan lipat 2", t.fold_rail(), 4.61, FACE, f, "back")
    g(
        "Tombol panggil KM bawah",
        t.small(
            "Call button with a cord, battery and radio",
            "White",
            parts=[block("cord", "Red", -0.003, 0.003, 0.003, 0.009, -0.43, -0.043), block("battery", "Dark metal", -0.02, 0.02, 0.025, 0.03, -0.02, 0.02)],
        ),
        4.90,
        HOOD + T,
        f + 0.60,
        "back",
    )
    g("Pancuran KM bawah", t.shower(1.10, 0.95, seated=True), OUTER, 5.95, f, "in")
    g("Kursi lipat pancuran", t.shower_seat(), 5.30, HOOD + T, f, "back")
    g("Tirai pancuran bawah", t.curtain(2.08), 4.76, 7.22, f, "front")
    g("Pegangan pancuran", t.rail(0.45), OUTER, 5.52, f + 0.80, "in")
    g("Saringan lantai KM bawah", t.drain(), 5.32, 6.05, f - 0.026, "out")
    g("Pemanas air KM bawah", t.heater(), 5.20, 7.22, f + 1.95, "front")
    g("Pegangan pintu KM", t.rail(0.45), 4.45, 7.22, f + 0.80, "front")
    f = F2
    q = lambda name, kind, u, y, z, way: put(h, name, kind, u, y, z, way, ly.FIT, "upper bath")
    panel = define(
        "Panel before the pipes, 1850 x 100 x 1150, screwed",
        [
            block("front", "Ceiling", -0.925, 0.925, 0.085, 0.10, 0, 1.13),
            block("top", "Stone", -0.925, 0.925, 0.0, 0.10, 1.13, 1.15),
            *(block(f"bracket {i} of the basin, in the wall", "Steel", x, x + 0.03, 0.0, 0.085, 0.71, 0.79) for i, x in ((1, 0.15), (2, 0.43))),
        ],
    )
    q("Panel pipa KM atas", Kind(panel, held="floor", source="built in; it comes off with six screws", size=(1.85, 0.10, 1.15)), 1.425, BACK - T, f, "front")
    q("Kloset KM atas", t.toilet(at_hand=True, cold=0.25), 1.93, LEDGE, f, "front")
    q("Wastafel KM atas", t.basin(0.45, 0.38), 1.12, LEDGE, f, "front")
    q("Pancuran KM atas", t.shower(0.95, 0.95), INNER, 11.06, f, "out")
    q("Tirai pancuran atas", t.curtain(1.05, hung=True), 1.26, 10.55, f, "back")
    q("Saringan lantai KM atas", t.drain(), 1.02, 11.06, f - 0.018, "out")
    q("Pemanas air KM atas", t.heater(), 2.35, 11.75, f + 1.95, "in")
    q("Pegangan KM atas", t.rail(0.45), 2.35, 11.90, f + 0.80, "in")
    put(h, "Saringan lantai cuci", t.drain(0.40), 0.70, 9.56, F2 - 0.014, "back", ly.FIT, "wash")
    put(h, "Alas mesin cuci", t.base(0.68, 0.58, 0.075), 0.72, 10.385, f - 0.015, "front", ly.FIT, "wash")  # level, on a floor that falls
    put(h, "Mesin cuci", t.washer(), 0.72, 10.45, f + 0.06, "front", ly.FIT, "wash")
    put(h, "Rak di atas mesin cuci", t.wall_cabinet(0.90, 0.35, 1.55, 2.45), 0.77, 10.45, f, "front", ly.FIT, "wash")


def kitchen(h, tag, when):
    c = lambda name, kind, u, y, way, z=F1: put(h, name, kind, u, y, z, way, tag, "kitchen", when)
    # the hob stands away from the corner, so that one can cook while another washes up; between them lies the place to prepare
    c("Kabinet dapur 1", t.worktop(0.45), 2.65, 10.675, "in")
    c("Kompor", t.hob(), 2.65, 11.20, "in")
    c("Kabinet dapur 2", t.worktop(0.30), 2.65, 11.65, "in")
    c("Kabinet sudut", t.worktop(0.67, blind=True), 2.65, 12.135, "in")
    above = define(
        "Boards above the wall cabinets, 2020 x 350 x 195",
        [block("front", "White", -1.01, 1.01, 0.33, 0.35, 2.352, 2.545), block("side 1", "White", -1.01, -0.99, 0, 0.33, 2.352, 2.545)],
    )
    c("Papan di atas kabinet", Kind(above, held="wall", source="built in", size=(2.02, 0.35, 0.195)), 2.65, 11.46, "in")
    c("Bak cuci piring", t.sink(), 1.75, BACK - T, "front")
    c("Penyedot asap", t.hood(), 2.65, 11.20, "in")
    c("Kabinet gantung 1", t.wall_cabinet(0.60), 2.65, 11.80, "in")  # it ends before the window
    c("Kabinet gantung 2", t.wall_cabinet(0.45), 2.65, 10.675, "in")
    c("Lampu bawah kabinet", t.strip(0.55), 2.65, 11.80, "in", F1 + 1.45)
    put(h, "Kulkas", t.fridge(), INNER, 9.25, F1, "out", tag, "middle", when)


def seats(h, name, u, y, w, d, sides, tag, room, when):
    """A table and the chairs around it. sides: {way: [offsets along that side]}"""
    put(h, name, t.table(w, d), u, y - d / 2, F1, "back", tag, room, when)
    n = 0
    for way, offsets in sides.items():
        for o in offsets:
            n += 1
            du, dy = dict(front=(o, -d / 2), back=(o, d / 2), out=(w / 2, o), **{"in": (-w / 2, o)})[way]
            put(h, f"{name}, kursi {n}", t.chair(), u + du, y + dy, F1, way, tag, room, when)


def sleeping(h, when_low):
    """The rooms for sleeping; the lower one differs today, because only one half has a stair, with the wardrobe below it"""
    p = lambda name, kind, u, y, z, way, room, when=BOTH, tag=ly.FURN: put(h, name, kind, u, y, z, way, tag, room, when)
    p("Tempat tidur depan", t.bed(1.76, 1.60), OUTER, 5.20, F2, "in", "upper front")
    p("Lemari depan", t.wardrobe(2.40, h=2.62), INNER, 5.72, F2, "out", "upper front")
    p("Meja depan", t.desk(1.2, 0.55), 2.28, FRONT + T, F2, "back", "upper front")
    p("Tempat tidur belakang", t.bed(1.76, 1.60), OUTER, 10.96, F2, "in", "upper back")
    p(
        "Tangga darurat",
        t.small(
            "Escape ladder of 5 m, in a white box at the end of the wardrobe, with hooks",
            "White",
            0.14,
            0.28,
            0.45,
            parts=[block("hooks", "Steel", -0.05, 0.05, 0.05, 0.40, 0.14, 0.17)],
        ),
        2.45,
        12.385,
        F2 + 1.20,
        "out",
        "upper back",
    )
    p("Lemari belakang", t.wardrobe(1.80, h=2.62), 2.45, 11.40, F2, "out", "upper back")
    p("Lemari linen", t.shelves(0.70, 0.35, 2.1, "Linen cupboard", doors=True), INNER, 8.74, F2, "out", "hall")
    # the wash of a family hangs in the air of the stairwell, below the light and the louvres of the roof
    put(
        h, "Jemuran katrol", t.drying(OUTER - 2.26, case=h == "R"), OUTER, 7.86, F2, "in", ly.FURN, "hall"
    )  # on the right they sleep in a case, because the family sits below


def child_gates(h, tag, when):
    """At the foot and at the head of the stair"""
    put(h, "Pintu anak bawah", t.child_gate(0.94, leaves=2), 2.22, 7.83, F1, "in", tag, "middle", when)
    put(h, "Pintu anak atas", t.child_gate(0.95), 2.21, 8.815, F2, "in", tag, "hall", when)


def under_stair(h, tag, when):
    """Two modules of a wardrobe under the high flight, opened from the bedroom, and a store under it, opened from the way"""
    rise = 0.6
    top = lambda u: F2 - F1 - 0.32 - max(0, u - STAIR[0]) * rise  # what is free below the flight
    for i, (u0, u1) in enumerate(((3.34, 4.66), (4.77, 5.42))):
        hgt = min(1.38, top(min(u1, STAIR[0] + 2.4)) - 0.04)
        n = f"{(u1 - u0) * 1000:.0f} x 850 x {hgt * 1000:.0f}"
        w = u1 - u0
        if i == 0:  # a wheelchair folds to about 1.05 x 0.30 x 0.92 m: it rolls in here whole, with suitcases beside it
            box = [
                block("side 1", "White", -w / 2, -w / 2 + 0.02, -0.85, -0.03, 0.0, hgt),
                block("side 2", "White", w / 2 - 0.02, w / 2, -0.85, -0.03, 0.0, hgt),
                block("back", "White", -w / 2 + 0.02, w / 2 - 0.02, -0.85, -0.83, 0.0, hgt),
                block("top", "White", -w / 2 + 0.02, w / 2 - 0.02, -0.83, -0.03, hgt - 0.02, hgt),
                block("shelf", "Timber light", -w / 2 + 0.02, w / 2 - 0.02, -0.83, -0.05, 1.02, 1.04),
            ]
            doors = [
                block(f"door {k + 1}", "Timber", -w / 2 + k * w / 4 + 0.002, -w / 2 + (k + 1) * w / 4 - 0.002, -0.03, -0.01, 0.01, hgt - 0.01) for k in range(4)
            ]
            comp, reach = define(f"Low cupboard under the stair {n}, four doors, no threshold", box + doors), w / 4
        else:
            comp, reach = (
                define(
                    f"Wardrobe under the stair {n}, pulls out on slides",
                    [
                        block("front", "Timber", -w / 2 + 0.003, w / 2 - 0.003, -0.03, -0.01, 0.03, hgt - 0.01),
                        block("body", "White", -w / 2 + 0.03, w / 2 - 0.03, -0.80, -0.03, 0.06, 0.30),
                        block("rod 1", "Steel", -0.16, -0.14, -0.80, -0.03, 1.22, 1.24),
                        block("rod 2", "Steel", 0.14, 0.16, -0.80, -0.03, 1.22, 1.24),
                        block("slide 1", "Steel", -w / 2, -w / 2 + 0.02, -0.80, -0.03, 0.0, 0.08),
                        block("slide 2", "Steel", w / 2 - 0.02, w / 2, -0.80, -0.03, 0.0, 0.08),
                    ],
                ),
                0.75,
            )
        kind = Kind(
            comp,
            spaces=(
                ("use", "to stand before it", (-w / 2, w / 2, 0.0, 0.60, 0.02, 1.9)),
                ("move", "its doors turn, or it comes out", (-w / 2, w / 2, 0.0, reach, 0.02, hgt)),
            ),
            source="built in; its rods hang 1.2 m high, within reach of who sits",
            size=(w, 0.85, hgt),
            stores=0.85 * w * 0.82 * hgt,
        )
        put(h, f"Lemari bawah tangga {i + 1}", kind, (u0 + u1) / 2, 9.38, F1, "back", tag, "bedroom", when)
    for i, (a, b, z0, z1) in enumerate(
        ((3.322, 3.338, 0.0, 1.398), (4.662, 4.768, 0.0, 1.398), (5.422, 5.518, 0.0, 1.398), (3.34, 4.66, 1.382, 1.398), (4.77, 5.42, 1.382, 1.398)), 1
    ):
        bx(h, f"Papan tepi lemari {i}", tag, "White", a, b, 9.29, 9.31, F1 + z0, F1 + z1)  # nothing opens into the stair
    comp = define(
        "Store under the stair, 820 x 860 x 2100",
        [
            block("shelf 1", "Timber", -0.41, 0.41, -0.86, -0.04, 1.35, 1.37),
            block("shelf 2", "Timber", -0.41, 0.41, -0.86, -0.04, 1.75, 1.77),
            block("back", "White", -0.41, 0.41, -0.88, -0.86, 0, 2.1),
            block("door", "Timber", -0.41, 0.41, -0.03, 0.0, 0.02, 2.1),
        ],
    )
    put(
        h,
        "Gudang bawah tangga",
        Kind(
            comp,
            spaces=(("use", "to open it", (-0.41, 0.41, 0.0, 0.82, 0.02, 1.9)),),
            source="built in: brooms, ladder, suitcases, rice",
            size=(0.82, 0.86, 2.1),
            stores=0.85 * 0.82 * 0.86 * 2.1,
        ),
        STAIR[0],
        8.79,
        F1,
        "in",
        tag,
        "middle",
        when,
    )


def today():
    p = lambda h, name, kind, u, y, way, room, z=F1: put(h, name, kind, u, y, z, way, ly.TODAY, room, TODAY)
    # in front: guests, across both halves. left: grandparents and kitchen
    p("L", "Kursi tamu 1", t.armchair(), 0.72, 4.63, "back", "front")
    p("R", "Kursi tamu 2", t.armchair(), 0.72, 4.63, "back", "front")
    p("R", "Sofa tamu", t.sofa(1.45), 1.28, 7.30, "front", "front")
    p("R", "Meja tamu", t.low_table(0.32, 0.45), 1.27, 4.64, "back", "front")  # beside the armchair, out of the way to the bath
    # between the fridge and the way in: a place to put the shopping down, for the rice cooker, and dry food above and below
    p("L", "Meja dapur samping", t.worktop(1.20), INNER, 8.30, "out", "middle")
    p("L", "Lemari pangan", t.wall_cabinet(1.20), INNER, 8.30, "out", "middle")
    p("L", "Lemari mantel", t.wardrobe(0.73, 0.45), 3.20, 5.515, "in", "front")  # coats, umbrellas, the shoes of guests, the pushchair
    p("L", "Tempat tidur bawah", t.divan(1.40, 1.00, 0.62), OUTER, 11.10, "in", "bedroom")
    # right: the family, a guest
    p("R", "TV keluarga", t.tv_on_wall(43), 3.72, 7.32, "back", "bay")
    p("R", "Rak buku keluarga", t.shelves(1.0, 0.30, 2.0, "Book shelves"), INNER, 8.17, "out", "middle")
    p("R", "Meja keluarga", t.low_table(0.40, 0.40), 4.24, 7.35, "back", "bay")
    p("R", "Sofa keluarga 1", t.sofa(1.45), OUTER, 8.12, "in", "bay")
    p("R", "Sofa keluarga 2", t.sofa(1.79), 3.40, 9.28, "front", "bay")
    p("R", "Meja sudut", t.low_table(0.36, 0.36), 5.52, 8.88, "back", "bay")
    seats(
        "R",
        "Meja makan",
        0.75,
        10.60,
        0.90,
        1.80,
        {"in": (-0.60, 0.0, 0.60), "out": (-0.60, 0.0, 0.60), "front": (0.0,), "back": (0.0,)},
        ly.TODAY,
        "kitchen",
        TODAY,
    )
    p("R", "Bufet ruang makan", t.worktop(1.18, 0.45, "Sideboard"), 2.05, BACK - T, "front", "kitchen")  # stands before the pipes of the second kitchen
    p("R", "Tempat tidur tamu", t.bed(1.05, 0.90, 0, 0.60), OUTER - 0.02, 9.93, "in", "bedroom")
    p("R", "Lemari kamar tamu", t.wardrobe(0.95, h=2.05), OUTER, 11.53, "in", "bedroom")


def later():
    """Two homes that stand alone. Each has a table for five in front, a sofa in the middle, and the wardrobe and store under its own stair"""
    for h in "LR":
        p = lambda name, kind, u, y, way, room, z=F1: put(h, name, kind, u, y, z, way, ly.AFTER, room, AFTER)
        p("Sofa rumah", t.sofa(1.40, 0.80), INNER, 8.25, "out", "middle")
        p("TV rumah", t.tv_on_wall(40), 3.20, 5.58, "in", "front")
        p("Bangku makan rumah", t.dining_bench(1.30), INNER, 6.12, "out", "front")  # two sit here
        seats(h, "Meja makan rumah", 1.04, 6.15, 0.70, 1.40, {"out": (-0.23, 0.37), "front": (0.0,)}, ly.AFTER, "front", AFTER)
        p("Tempat tidur rumah", t.divan(1.40, 1.00, 0.62), OUTER, 11.10, "in", "bedroom")


def ground(y):
    import services

    return services.ground(y)


CAR = 2.56  # its middle


def outside(h):
    p = lambda name, kind, u, y, z, way, tag=ly.FURN: put(h, name, kind, u, y, z, way, tag, "outside")
    # the left car stands with its nose to the street, the right one with its nose to the house: so in both the front passenger gets out on the way in
    s = -1 if h == "L" else 1  # which way its nose points: to the street or to the house
    y0, y1 = CAR - (1.35 if s < 0 else 1.40), CAR + (1.40 if s < 0 else 1.35)  # its wheels
    slope = (ground(y1) - ground(y0)) / (y1 - y0)
    put(h, "Mobil", t.car(way_side=s), 4.36, CAR, ground(y0) + (CAR - y0) * slope + 0.004, "back" if s < 0 else "front", ly.FURN, "outside", tilt=-s * slope)
    lift = ground(1.76)
    put(h, "Motor", t.motorcycle(), 1.40, 1.76, lift + 0.004, "front", ly.FURN, "outside", tilt=-ground(1.0))
    p("Tempat sampah", t.bins(), 0.92, 2.82, 0.2175, "back")  # away from the fence, where they would be a step
    p("Bangku sepatu", t.bench(0.88), 0.97, 4.50, 0.2295, "front")  # beside the door, before the frosted window
    p(
        "Kotak surat dan bel",
        t.small(
            "Letter box with bell and number of the house, lit, battery",
            "Dark metal",
            0.30,
            0.36,
            0.12,
            parts=[
                block("slot", "White", -0.11, 0.11, 0.12, 0.122, 0.08, 0.11),
                block("bell", "Red", -0.02, 0.02, 0.12, 0.13, -0.10, -0.06),
                block("number", "Light", -0.10, 0.10, 0.12, 0.122, -0.03, 0.05),
                block("battery", "Dark metal", 0.08, 0.13, 0.02, 0.06, -0.185, -0.18),
            ],
        ),
        0.34,
        0.715,
        1.10,
        "front",
    )  # on the timber before the tank, towards the street
    bx(h, "Ganjal roda", ly.LAND, "Concrete", 3.50, 5.20, 4.30, 4.40, 0.2205, 0.3205)  # the car stops here, 0.2 m before the wall
    put(h, "Kotak gas", t.gas_box(), 2.20, BACK, F1 - 0.02, "back", ly.GEAR if h == "L" else ly.AFTER, "outside", BOTH if h == "L" else AFTER)
    p("Lemari kebun", t.garden_locker(), 1.60, 14.83, 0.10, "front")
    # a place to be: a bench at the edge of the terrace, a small tree behind it, green along the wall and at the way in
    p("Bangku taman", t.garden_bench(), 0.56, 14.31, 0.10, "front", ly.LAND)
    p("Tanaman rambat 1", t.climber(0.86), 0.53, DEPTH - 0.10, 0.90, "front", ly.LAND)
    p("Tanaman rambat 2", t.climber(0.80), 2.72, DEPTH - 0.10, 0.90, "front", ly.LAND)
    p("Pohon kecil", t.small_tree(), 0.50, 14.51, 0.10, "back", ly.LAND)
    p("Semak taman", t.shrub(0.22, 0.7), 2.72, 14.62, 0.10, "back", ly.LAND)
    p("Semak depan 1", t.shrub(0.16, 0.55), 0.24, 0.53, ground(0.70), "back", ly.LAND)
    p("Semak depan 2", t.shrub(0.16, 0.45), 0.62, 0.53, ground(0.70), "back", ly.LAND)
    for i, u in enumerate((0.45, 2.95, 5.35), 1):  # who cleans the gutter hangs on these, and cannot fall over the edge
        p(
            f"Angkur pengaman {i}",
            t.small(
                "Safety anchor, stainless, 12 kN",
                "Steel",
                0.08,
                0.08,
                0.012,
                parts=[block("eye", "Steel", -0.02, 0.02, 0.012, 0.05, -0.008, 0.008)],
                source="anchor of EN 795 type A, bolted through to the roof beam",
            ),
            u,
            FRONT,
            F2 + 2.62,
            "front",
            ly.OPEN,
        )


def hatches(h):
    for name, room, (u, y), (w, d), z in HATCHES:
        put(h, name, t.hatch(w, d, z - (F1 if z < F2 else F2) - 0.03), u, y, z, "back", ly.CEIL, room)


def build():
    for h in "LR":
        doors_and_windows(h)
        baths(h)
        sleeping(h, BOTH if h == "L" else AFTER)
        outside(h)
        hatches(h)
        child_gates(h, *((ly.STAIR, BOTH) if h == "L" else (ly.AFTER, AFTER)))
    kitchen("L", ly.FIT, BOTH)
    kitchen("R", ly.AFTER, AFTER)
    under_stair("L", ly.FIT, BOTH)
    under_stair("R", ly.AFTER, AFTER)
    today()
    later()
