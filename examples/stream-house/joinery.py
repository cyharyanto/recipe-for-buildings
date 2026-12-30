"""Cupboards, benches and what stands in a bath, as a joiner builds them: carcass, fronts with a joint of 3 mm, a dark gap above to pull
them open by. No handle sticks out, nothing shines. Each function gives the solids of one thing: its front lies at y = 0, its back at y = d.

The size of a thing stays what the plan says, because walking, reaching and buying are measured on it.
"""

import math

import solids

block, solid = solids.block, solids.solid
WOOD, DARK, TOP = "Timber light", "Dark metal", "Stone light"
BOARD, JOINT, PULL, KICK = 0.018, 0.003, 0.024, 0.10  # a board, the joint between fronts, the gap one pulls at, the recess for the feet


def feet(w, d):
    """The recess for the toes in front, and what carries the cupboard behind"""
    return [block("kick", DARK, 0.01, w - 0.01, 0.06, 0.08, 0, KICK), block("bearer", WOOD, 0.01, w - 0.01, d - 0.05, d - 0.03, 0, KICK)]


def front(name, x0, x1, z0, z1, mat=WOOD):
    return block(name, mat, x0 + JOINT / 2, x1 - JOINT / 2, 0.0, BOARD, z0 + JOINT / 2, z1 - JOINT / 2)


def doors(name, x0, x1, z0, z1):
    n = max(1, round((x1 - x0) / 0.5)) if x1 - x0 > 0.62 else 1
    e = (x1 - x0) / n
    return [front(f"{name}, door {k + 1}", x0 + e * k, x0 + e * (k + 1), z0, z1) for k in range(n)]


def drawers(name, x0, x1, z0, z1, shares=(1, 1.6, 1.9)):
    """The top one low, for what one takes most often"""
    out, z, whole = [], z1, sum(shares)
    for k, s in enumerate(shares):
        low = z - (z1 - z0) * s / whole
        out.append(front(f"{name}, drawer {k + 1}", x0, x1, low, z - PULL * (k > 0)))
        z = low
    return out


def carcass(name, x0, x1, d, z0, z1, shelves=(), back=True):
    """Two sides, a floor, shelves, and a thin back"""
    y0, w = BOARD + 0.002, 0.016
    out = [
        block(f"{name}, side l", WOOD, x0, x0 + w, y0, d, z0, z1),
        block(f"{name}, side r", WOOD, x1 - w, x1, y0, d, z0, z1),
        block(f"{name}, floor", WOOD, x0 + w, x1 - w, y0, d, z0, z0 + w),
    ]
    if back:
        out.append(block(f"{name}, back", WOOD, x0 + w, x1 - w, d - 0.01, d, z0 + w, z1))
    return out + [block(f"{name}, shelf {k + 1}", WOOD, x0 + w, x1 - w, y0 + 0.02, d - 0.012, z, z + w) for k, z in enumerate(shelves)]


def hole(x0, x1, y0, y1, z):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def disc(name, mat, x, z, r, y0, y1, n=28):
    """A round piece in a front: seen from before it, a circle"""
    pts = [(x + r * math.cos(2 * math.pi * k / n), y0, z + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return solid(name, mat, pts, (0, y1 - y0, 0))


def laundry_machine(name, what, m, d, top):
    """A front loader of 600 as sold here: a round door with its ring, above it a washer's drawer and knob, or a dryer's panel. 580 wide, so that each
    shows its own edge and can be pulled out. It stands on the floor"""
    out = [block(f"{name}, machine", "White", m - 0.29, m + 0.29, 0.01, d - 0.03, 0.01, top)]
    out.append(disc(f"{name}, door, seam", DARK, m, 0.42, 0.215, 0.006, 0.01))
    if what == "washer":
        out.append(disc(f"{name}, door, ring", "Steel", m, 0.42, 0.205, -0.004, 0.006))
        out.append(disc(f"{name}, door, window", "Dark glass", m, 0.42, 0.14, -0.012, -0.004))
        out.append(block(f"{name}, drawer, seam", DARK, m - 0.27, m - 0.07, 0.006, 0.01, top - 0.125, top - 0.03))
        out.append(block(f"{name}, drawer", "White", m - 0.264, m - 0.076, 0.0, 0.006, top - 0.119, top - 0.036))
        out.append(disc(f"{name}, knob", "Steel", m + 0.05, top - 0.077, 0.034, -0.012, 0.01))
        out.append(block(f"{name}, display", "Dark glass", m + 0.13, m + 0.26, 0.006, 0.01, top - 0.105, top - 0.05))
    else:
        out.append(disc(f"{name}, door", "White", m, 0.42, 0.205, -0.008, 0.006))
        out.append(disc(f"{name}, door, window", "Dark glass", m, 0.42, 0.085, -0.012, -0.008))
        out.append(block(f"{name}, panel", "Dark glass", m - 0.26, m + 0.08, 0.006, 0.01, top - 0.105, top - 0.05))
        out.append(disc(f"{name}, knob", "Steel", m + 0.18, top - 0.077, 0.034, -0.012, 0.01))
    return out


def row(w, d, h, parts, top=TOP):
    """A worktop on cupboards. parts: (x0, x1, what), from the left as one stands before it"""
    t, under = 0.03, h - 0.03
    out, holes = [*feet(w, d)], []
    face = under - PULL
    for x0, x1, what in parts:
        n, m = f"{what} {x0 * 100:.0f}", (x0 + x1) / 2
        if what in ("washer", "dryer"):  # the machine itself
            out += laundry_machine(n, what, m, d, under - 0.02)
            continue
        out += carcass(n, x0, x1, d, KICK, under, () if what in ("drawers", "sink", "dishwasher", "hob", "bins", "grill") else (0.46,), back=what != "sink")
        out.append(block(f"{n}, gap to pull at", DARK, x0 + 0.017, x1 - 0.017, BOARD + 0.004, BOARD + 0.010, face, under))
        if what == "bins":  # one pull, and four bins come out: rubbish, what is recycled, glass, and what goes to the garden
            out.append(front(f"{n}, pull-out", x0, x1, KICK, face))
            for k, (p, r) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1)), 1):
                bw, bd = (x1 - x0 - 0.05) / 2, (d - 0.10) / 2
                out.append(
                    block(
                        f"{n}, bin {k}",
                        DARK,
                        x0 + 0.02 + p * (bw + 0.01),
                        x0 + 0.02 + p * (bw + 0.01) + bw,
                        0.04 + r * (bd + 0.01),
                        0.04 + r * (bd + 0.01) + bd,
                        KICK + 0.016,
                        face - 0.05,
                    )
                )
        elif what in ("drawers", "hob"):
            out += drawers(n, x0, x1, KICK, face)
        elif what == "dishwasher":
            out.append(front(f"{n}, door", x0, x1, KICK, face))
        else:
            out += doors(n, x0, x1, KICK, face)
        if what == "sink":
            wide = x1 - x0 > 0.85  # a bowl and a half, and grooves in the stone that drain to them
            bowls = [(m - 0.42, m - 0.10, 0.20), (m - 0.07, m + 0.10, 0.14)] if wide else [(m - 0.25, m + 0.25, 0.20)]
            if w < 1.1:  # a row as short as this has its switches at its end: a bowl of 0.40, towards the other side of its cupboard
                bowls = [(m - 0.17, m + 0.23, 0.20)]
            for j, (a, b, deep) in enumerate(bowls):
                c, e, tag = 0.09, 0.48, f"{n}, bowl" + (" " + str(j + 1) if j else "")
                holes.append(hole(a, b, c, e, under))
                z0 = h - deep
                for k, (p, q, r, s) in enumerate(
                    ((a - 0.003, a, c, e), (b, b + 0.003, c, e), (a - 0.003, b + 0.003, c - 0.003, c), (a - 0.003, b + 0.003, e, e + 0.003)), 1
                ):
                    out.append(block(f"{tag} {k}", "Steel", p, q, r, s, z0, under))
                out.append(block(f"{tag}, floor", "Steel", a - 0.003, b + 0.003, c - 0.003, e + 0.003, z0 - 0.003, z0))
            if wide:
                out += [block(f"{n}, drainer groove {k + 1}", DARK, m + 0.14 + 0.05 * k, m + 0.15 + 0.05 * k, 0.12, 0.46, h, h + 0.0006) for k in range(6)]
        if what == "hob":
            half = 0.43 if x1 - x0 > 0.85 else 0.289
            holes.append(hole(m - half - 0.001, m + half + 0.001, 0.05, 0.56, under))
            out.append(block(f"{n}, glass", "Dark glass", m - half, m + half, 0.051, 0.559, h - 0.006, h - 0.0005))
        if what == "grill":  # built in, stainless; house.py puts its lid on it
            holes.append(hole(x0 + 0.04, x1 - 0.04, 0.06, 0.54, under))
            out.append(block(f"{n}, pan", "Steel", x0 + 0.04, x1 - 0.04, 0.06, 0.54, h - 0.16, h))

    out.append(solid("top", top, hole(0, w, 0, d, under), (0, 0, t), holes))
    return out


def tall(w, d, h, parts):
    out = [*feet(w, d)]
    for x0, x1, what in parts:
        n = f"{what} {x0 * 100:.0f}"
        out += carcass(
            n,
            x0,
            x1,
            d,
            KICK,
            h,
            {"pantry": (0.45, 0.8, 1.15, 1.5, 1.85), "linen": (0.5, 0.9, 1.3, 1.7), "oven": (0.74, 1.36), "brooms": (1.85,)}.get(what, ()),
        )
        if what == "fridge":  # two doors above, a drawer for the cold below, all behind the same wood
            m = (x0 + x1) / 2
            out += [front(f"{n}, door 1", x0, m, 0.80, h), front(f"{n}, door 2", m, x1, 0.80, h), front(f"{n}, drawer", x0, x1, KICK, 0.80 - PULL)]
        elif what == "oven":
            out += drawers(n, x0, x1, KICK, 0.74, (1, 1))
            out.append(block(f"{n}, glass", "Dark glass", x0 + 0.003, x1 - 0.003, 0.0, 0.02, 0.76, 1.355))
            out.append(front(f"{n}, door", x0, x1, 1.36, h))
        else:
            out += doors(n, x0, x1, KICK, h)
    return out


SUITCASE = 0.75  # the length of a large case, as airlines and shops have it


def wardrobe(w, d, h):
    """Doors from the floor to the top in pairs, with a slot between them for the hand. A wide one keeps a bay open: hats, a bag, what one takes off in the evening"""
    out, x = [*feet(w, d)], 0.0
    if w >= 2.4:
        out += carcass("open bay", 0, 0.5, d, KICK, h, (0.55, 0.95, 1.95))
        x = 0.5
    pairs = max(1, round((w - x) / 1.0))
    e = (w - x) / pairs
    for k in range(pairs):
        a, b = x + e * k, x + e * (k + 1)
        out += carcass(f"bay {k + 1}", a, b, d, KICK, h, (0.42, 2.0))
        out.append(block(f"bay {k + 1}, rail", "Steel", a + 0.016, b - 0.016, d / 2 - 0.012, d / 2 + 0.012, 1.90, 1.924))
        m = (a + b) / 2
        if b - a > 0.62:
            out += [front(f"bay {k + 1}, door l", a, m - 0.011, KICK, h), front(f"bay {k + 1}, door r", m + 0.011, b, KICK, h)]
            out.append(block(f"bay {k + 1}, slot", DARK, m - 0.010, m + 0.010, BOARD + 0.003, BOARD + 0.008, KICK + 0.016, h))
        else:
            out.append(front(f"bay {k + 1}, door", a, b - 0.02, KICK, h))
    out.append(block("top", WOOD, 0, w, BOARD + 0.002, d, h - 0.016, h))
    if pairs == 2 and e - 0.032 < SUITCASE:  # a narrow pair of bays: the division ends at the top shelf, so that a large case lies on it
        gone = ("bay 1, shelf 2", "bay 2, shelf 2", "bay 1, side r", "bay 2, side l")
        out = [b for b in out if b["name"] not in gone]
        y0, m = BOARD + 0.002, x + e
        out.append(block("bay 1, side r", WOOD, m - 0.016, m, y0, d, KICK, 2.0))
        out.append(block("bay 2, side l", WOOD, m, m + 0.016, y0, d, KICK, 2.0))
        out.append(block("bay 1, shelf 2", WOOD, x + 0.016, w - 0.016, y0 + 0.02, d - 0.012, 2.0, 2.016))
    return out


def shelves(w, d, h):
    """Open above for books, closed below for what nobody wants to see"""
    t, n = 0.028, max(2, round(w / 0.62))
    e, out = (w - t) / n, []
    out += [block(f"upright {k + 1}", WOOD, e * k, e * k + t, 0.02, d, 0, h) for k in range(n + 1)]
    for j, z in enumerate((0.06, 0.52, 0.86, 1.18, 1.48, 1.78, h - t)):
        out += [block(f"board {j + 1}.{k + 1}", WOOD, e * k + t, e * (k + 1), 0.02, d - 0.008, z, z + t) for k in range(n)]
    out += [block(f"door {k + 1}", WOOD, e * k + 0.002, e * (k + 1) + t * (k == n - 1) - 0.002, 0.0, 0.0185, 0.062, 0.516) for k in range(n)]
    return [*out, block("back", WOOD, t, w - t, d - 0.008, d, 0.06, h)]


def island(w, d, h, over=0.30):
    """Drawers towards the hob. Towards the sofa the slab reaches out, and one sits there with a cup"""
    t, back = 0.04, d - over
    out = [*feet(w, d - over)]
    parts = ((0.03, 0.93, "drawers"), (0.93, w - 0.03, "drawers"))
    for x0, x1, what in parts:
        n = f"{what} {x0 * 100:.0f}"
        out += carcass(n, x0, x1, back, KICK, h - t)
        out += drawers(n, x0, x1, KICK, h - t - PULL)
        out.append(block(f"{n}, gap to pull at", DARK, x0 + 0.017, x1 - 0.017, BOARD + 0.004, BOARD + 0.010, h - t - PULL, h - t))
    n = round(w / 0.10)
    out += [block(f"lining {k + 1}", WOOD, w * k / n + 0.0015, w * (k + 1) / n - 0.0015, back + 0.001, back + 0.019, 0.0, h - t) for k in range(n)]
    out += [block("end l", WOOD, 0, 0.03, 0.0, back, 0, h - t), block("end r", WOOD, w - 0.03, w, 0.0, back, 0, h - t)]
    return [*out, block("top", TOP, 0, w, 0, d, h - t, h)]


def ring(name, mat, x, y, r, thick, z0, z1, n=28):
    c = lambda q: [(x + q * math.cos(6.28318 * k / n), y + q * math.sin(6.28318 * k / n), z0) for k in range(n)]
    return solid(name, mat, c(r), (0, 0, z1 - z0), [c(r - thick)] if thick else [])


def vanity(w, d, h, open_below=False):
    """A basin that a chair rolls under, when open_below: a thin slab on two brackets, and nothing beneath but the trap at the wall.
    Else two drawers that hang on the wall, so that one can wipe below; a slab; and a bowl set into it"""
    m, y, under = w / 2, 0.235, h - 0.05
    if open_below:
        out = [block(f"bracket {k}", "Bronze", x, x + 0.025, d - 0.20, d, under - 0.10, under - 0.02) for k, x in enumerate((0.02, w - 0.045), 1)]
        out.append(front("drawer 1", 0, w, under - 0.10, under))  # one shallow drawer: knees still pass below
    else:
        out = carcass("drawers", 0, w, d, 0.44, under - 0.02, back=False)
        out += [front("drawer 1", 0, w, 0.64, under - 0.02 - 0.018), front("drawer 2", 0, w, 0.44, 0.64 - 0.02)]
    slab = hole(0, w, 0, d, under - 0.02)
    bowl = [(m + 0.178 * math.cos(6.28318 * k / 28), y + 0.178 * math.sin(6.28318 * k / 28), under - 0.02) for k in range(28)]
    out.append(solid("slab", TOP, slab, (0, 0, 0.02), [bowl]))
    spout = [
        block("spout", "Bronze", m - 0.011, m + 0.011, 0.24, d - 0.002, h + 0.10, h + 0.122),
        block("mouth", "Bronze", m - 0.011, m + 0.011, 0.24, 0.262, h + 0.08, h + 0.10),
    ]
    spout += [
        solids.side(f"tap {k}", "Bronze", [(d - 0.055, h + 0.085), (d - 0.055, h + 0.135), (d - 0.002, h + 0.135), (d - 0.002, h + 0.085)], x - 0.02, x + 0.02)
        for k, x in (("warm", m - 0.11), ("cold", m + 0.11))
    ]
    deep = 0.09 if open_below else 0.15
    return [*out, ring("bowl", "White", m, y, 0.177, 0.010, h - deep, h), ring("bowl, floor", "White", m, y, 0.166, 0, h - deep, h - deep + 0.012), *spout]


def shower_floor(w, d):
    """Tiles that fall from a lip of 5 mm to a grate along the wall: the water stays in, and no edge to trip over"""
    fall = [(0.0, 0.0), (0.0, 0.005), (d - 0.08, 0.002), (d - 0.08, 0.0)]
    return [
        solids.side("tiles, falling to the grate", "Tile rough", fall, 0, w),
        block("grate, bed", "Tile rough", 0, w, d - 0.08, d, 0.0, 0.001),
        block("grate", "Steel", 0.02, w - 0.02, d - 0.07, d - 0.01, 0.001, 0.002),
        block("edge behind the grate", "Tile rough", 0, w, d - 0.01, d, 0.001, 0.002),
    ]


def toilet(w, d, h):
    """Back to the wall, with its own cistern of 170 mm up to 0.80: nothing sits in a thin wall, and every part of it can be reached"""
    m, back = w / 2, d - 0.17

    def shell(name, mat, r, y0, end, z0, z1):
        pts = [(m + r * math.cos(a), y0 + r * 1.18 + r * 1.18 * math.sin(a), z0) for a in [math.pi + math.pi * k / 14 for k in range(15)]]
        return solid(name, mat, [*pts, (m + r, end, z0), (m - r, end, z0)], (0, 0, z1 - z0))

    return [
        shell("foot", "White", 0.135, 0.09, back, 0.0, 0.10),
        shell("pan", "White", 0.172, 0.012, back, 0.10, h - 0.035),
        shell("seat", "White", w / 2, 0.0, back - 0.02, h - 0.035, h),
        block("cistern", "White", 0, w, back, d, 0.0, 0.80),
        block("button to flush", "Bronze", m - 0.05, m + 0.05, back + 0.04, back + 0.11, 0.80, 0.806),
    ]


def bunk(w, d):
    """Two beds, the upper one with a rail on all sides and a ladder whose steps a bare foot likes"""
    t = 0.07
    out = [block(f"post {k}", WOOD, x, x + t, y, y + t, 0, 1.95) for k, (x, y) in enumerate(((0, 0.0), (w - t, 0.0), (0, d - t), (w - t, d - t)), 1)]
    for name, z in (("lower", 0.22), ("upper", 1.32)):
        out += [block(f"{name} side {k}", WOOD, t, w - t, y, y + 0.03, z, z + 0.14) for k, y in enumerate((0.02, d - 0.05), 1)]
        out += [block(f"{name} end {k}", WOOD, x, x + 0.03, t, d - t, z, z + 0.14) for k, x in enumerate((0.02, w - 0.05), 1)]
        out += [
            block(f"{name} slats", WOOD, 0.05, w - 0.05, 0.05, d - 0.05, z + 0.02, z + 0.04),
            block(f"{name} mattress", "Linen", 0.05, w - 0.05, 0.05, d - 0.05, z + 0.04, z + 0.20),
        ]
    for k, z in enumerate((1.62, 1.72, 1.82), 1):  # nobody rolls out, and no head fits between
        out += [
            block(f"rail behind {k}", WOOD, t, w - t, d - 0.05, d - 0.03, z, z + 0.06),
            block(f"rail before {k}", WOOD, 0.55, w - t, 0.02, 0.04, z, z + 0.06),
        ]
        out += [block(f"rail end {j}.{k}", WOOD, x, x + 0.02, t, d - t, z, z + 0.06) for j, x in enumerate((0.02, w - 0.04), 1)]
    out.append(block("post of the ladder", WOOD, 0.50, 0.55, 0.0, 0.05, 0, 1.90))
    return out + [block(f"step {k + 1}", WOOD, t, 0.50, 0.0, 0.06, 0.30 + 0.26 * k, 0.33 + 0.26 * k) for k in range(5)]


def bench(w, d, h, mat="Timber"):
    n = max(2, round(d / 0.14))
    e = d / n
    out = [block(f"board {k + 1}", mat, 0, w, e * k + 0.003, e * (k + 1) - 0.003, h - 0.038, h) for k in range(n)]
    for k, x in enumerate((0.10, w - 0.16), 1):
        out += [block(f"leg {k}.{j}", mat, x, x + 0.06, y, y + 0.06, 0, h - 0.098) for j, y in enumerate((0.03, d - 0.09), 1)]
        out.append(block(f"rail {k}", mat, x, x + 0.06, 0.02, d - 0.02, h - 0.098, h - 0.038))
    return out
