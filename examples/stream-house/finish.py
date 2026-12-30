"""What one touches, hangs, opens and lies on: taps, mirrors, hooks, screens against flies, curtains, rugs, a stool, a picture.

build(use) adds them to the model, so that drawings, quantities and pictures show the same home. Sizes are of things that shops sell or that
a joiner makes from boards. Nothing here is there to be admired.
"""

import math

import house
import joinery
import plan as P
import solids

LAYER, TRIM = "40 Joinery", "41 Edges and trims"
MATERIALS = {
    "Mirror": (196, 204, 206, 1),
    "Tile hand": (150, 160, 146, 1),
    "Rug": (176, 164, 140, 1),
    "Rug dark": (112, 116, 104, 1),
    "Paper": (236, 232, 222, 1),
    "Red": (168, 40, 32, 1),
    "Print": (128, 138, 128, 1),
    "Mesh": (40, 42, 42, 0.28),
    "Bronze": (92, 74, 52, 1),
}
block, define, stand, put, joinery_case = solids.block, solids.define, house.stand, house.put, house.CASE
METAL = "Bronze"


def drum(name, mat, x, y, r, z0, z1, n=14):
    return joinery.ring(name, mat, x, y, r, 0, z0, z1, n)


def mirror(w, h):
    return define(
        f"Mirror {w * 100:.0f} x {h * 100:.0f}",
        [block("glass", "Mirror", 0, w, 0.012, 0.018, 0, h), block("back", "Timber light", 0.01, w - 0.01, 0.018, 0.034, 0.01, h - 0.01)],
    )


def hooks(w):
    """A board with pegs. A wet towel dries on it, and a child finds it"""
    n = max(2, round(w / 0.16))
    pegs = [block(f"peg {k + 1}", "Timber", w * (k + 0.5) / n - 0.009, w * (k + 0.5) / n + 0.009, 0.0, 0.075, 0.035, 0.053) for k in range(n)]
    return define(f"Hooks {w * 100:.0f}", [block("board", "Timber", 0, w, 0.075, 0.095, 0, 0.09), *pegs])


def towel_rail(w=0.6):
    bar = [block(f"bar {k + 1}", METAL, 0, w, 0.0, 0.016, z, z + 0.016) for k, z in enumerate((0.0, 0.22, 0.44))]
    return define(
        f"Towel rail {w * 100:.0f}",
        [
            *bar,
            *(
                block(f"arm {k + 1}.{j}", METAL, x, x + 0.016, 0.016, 0.075, z, z + 0.016)
                for k, z in enumerate((0.0, 0.22, 0.44))
                for j, x in enumerate((0.02, w - 0.036))
            ),
        ],
    )


def shower():
    """A rail with a head that one takes in the hand, high for the tall and low for who sits; the wide head above; one plate for warm and cold"""
    return define(
        "Set for a shower",
        [
            block("rail", METAL, 0.141, 0.159, 0.045, 0.063, 0.90, 2.12),
            block("arm", METAL, 0.141, 0.159, -0.30, 0.063, 2.12, 2.138),
            drum("head", METAL, 0.15, -0.30, 0.11, 2.095, 2.12, 24),
            block("hand head", METAL, 0.125, 0.175, 0.0, 0.045, 1.46, 1.66),
            block("mixer", METAL, 0.10, 0.20, 0.082, 0.095, 0.98, 1.12),
            block("lever", METAL, 0.142, 0.158, 0.02, 0.082, 1.045, 1.06),
            block("shelf", "Stone light", -0.12, 0.42, 0.0, 0.095, 0.86, 0.88),
        ],
    )


def grab(w=0.6):
    return define(
        f"Rail to hold {w * 100:.0f}",
        [
            block("bar", METAL, 0, w, 0.0, 0.032, 0, 0.032),
            block("foot 1", METAL, 0.02, 0.05, 0.032, 0.08, 0, 0.032),
            block("foot 2", METAL, w - 0.05, w - 0.02, 0.032, 0.08, 0, 0.032),
        ],
    )


def seat():
    return define(
        "Seat in the shower, folds up",
        [block(f"slat {k + 1}", "Timber", 0, 0.42, 0.05 + 0.068 * k, 0.11 + 0.068 * k, 0.44, 0.462) for k in range(5)]
        + [block(f"bearer {k}", METAL, x, x + 0.03, 0.05, 0.40, 0.425, 0.44) for k, x in enumerate((0.05, 0.34), 1)]
        + [block("hinge", METAL, 0.04, 0.38, 0.39, 0.40, 0.36, 0.44)],
    )


def tap():
    """Stands behind the bowl, turns, and leaves room for the big pot"""
    return define(
        "Tap of the kitchen",
        [
            drum("foot", METAL, 0, 0, 0.026, 0, 0.012),
            drum("neck", METAL, 0, 0, 0.012, 0.012, 0.30),
            block("reach", METAL, -0.011, 0.011, -0.20, 0.011, 0.30, 0.322),
            block("mouth", METAL, -0.011, 0.011, -0.20, -0.178, 0.25, 0.30),
            block("lever", METAL, 0.010, 0.09, -0.007, 0.007, 0.06, 0.074),
        ],
    )


def bedside(w=0.45):
    d, h = 0.36, 0.48
    return define(
        "Bedside table" if w == 0.45 else "Narrow bedside table",
        [
            block("top", "Timber", 0, w, 0, d, h - 0.022, h),
            block("drawer", "Timber", 0.02, w - 0.02, 0.006, d - 0.01, h - 0.15, h - 0.022),
            *(
                block(f"leg {k}", "Timber", x, x + 0.03, y, y + 0.03, 0, h - 0.15)
                for k, (x, y) in enumerate(((0.02, 0.01), (w - 0.05, 0.01), (0.02, d - 0.04), (w - 0.05, d - 0.04)), 1)
            ),
            block("shelf", "Timber", 0.05, w - 0.05, 0.02, d - 0.02, 0.14, 0.158),
        ],
    )


def towel_ring():
    """A short rail with a towel on it, beside a basin: within reach of wet hands"""
    return define(
        "Towel ring with a towel",
        [
            block("plate", METAL, 0.075, 0.105, 0.056, 0.064, 0.29, 0.33),
            block("arm", METAL, 0.083, 0.097, 0.018, 0.056, 0.303, 0.317),
            block("bar", METAL, 0.0, 0.18, 0.018, 0.032, 0.305, 0.317),
            block("towel", "Linen", 0.015, 0.165, 0.005, 0.045, 0.0, 0.305),
        ],
    )


def paper_on_an_arm():
    """Where no wall or side of a cupboard stands beside the pan: an arm brings the roll from the wall behind to where the hand is"""
    return define(
        "Paper holder on an arm",
        [
            block("foot", "Bronze", 0.076, 0.106, 0.443, 0.450, 0.035, 0.080),
            block("arm", "Bronze", 0.085, 0.097, 0.050, 0.443, 0.050, 0.062),
            block("roll", "Paper", 0.0, 0.11, 0.0, 0.11, 0.0, 0.11),
        ],
    )


def stool():
    legs = [
        solids.solid(
            f"leg {k + 1}",
            "Timber",
            [(math.cos(a + e) * r - 0, math.sin(a + e) * r, 0) for r, e in ((0.175, -0.07), (0.205, -0.07), (0.205, 0.07), (0.175, 0.07))],
            (-0.05 * math.cos(a), -0.05 * math.sin(a), 0.62),
        )
        for k, a in enumerate((0.8, 2.36, 3.93, 5.5))
    ]
    return define("Stool", [drum("seat", "Timber", 0, 0, 0.17, 0.62, 0.655, 24), *legs])


def rug(w, l, mat="Rug"):
    return define(f"Rug {w * 100:.0f} x {l * 100:.0f}", [block("rug", mat, 0, w, 0, l, 0, 0.007)])


def picture(w, h, wide=0.05):
    t = 0.018
    frame = [
        block("side l", "Timber", 0, t, 0, 0.028, 0, h),
        block("side r", "Timber", w - t, w, 0, 0.028, 0, h),
        block("foot", "Timber", t, w - t, 0, 0.028, 0, t),
        block("head", "Timber", t, w - t, 0, 0.028, h - t, h),
    ]
    return define(
        f"Picture {w * 100:.0f} x {h * 100:.0f}",
        [
            *frame,
            block("paper", "Paper", t, w - t, 0.014, 0.020, t, h - t),
            block("print", "Print", t + wide, w - t - wide, 0.012, 0.014, t + wide, h - t - wide),
        ],
    )


def glass_with_curtains():
    """Every wide glass door of a cool room: how it runs, the line of its curtains, the face of its wall, from, to, floor, and where the curtains hang when they are open.
    They hang before the wall and not before the glass, so that one sees out and walks through"""

    def aside(w, edge, way):
        """How much wall there is beside the glass, up to the next opening or the end of the wall; half of it where another curtain comes from the other side"""
        others = [abs(q - edge) / 2 - 0.02 for o in w.openings for q in o[:2] if (q - edge) * way > 0.01]
        for v in P.WALLS:  # a wall that runs into this one ends what there is beside the glass
            if v.way != w.way and v.a - 0.2 < w.at < v.b + 0.2 and abs(v.floor - w.floor) < 1.0 and (v.at - edge) * way > 0.01:
                others.append(abs(v.at - edge) - 0.13)
        for v in P.WALLS:  # nor where the leaf of a door beside it lies open: the leaf reaches from its wall as far as it is wide
            if v.way == w.way or abs(v.floor - w.floor) > 1.0:
                continue
            for p, q, sill, _h, what in v.openings:
                if not what.startswith("door") or min(abs(p - w.at), abs(q - w.at)) > 0.25:
                    continue
                swing = (1 if v.way == "x" else -1) * (-1 if "back" in what else 1)
                lo, hi = sorted((v.at, v.at + swing * (q - p)))
                near, far = (lo - edge, hi - edge) if way > 0 else (edge - hi, edge - lo)
                if far > 0.0 and near < 0.44:
                    others.append(max(0.0, near - 0.03))
        return min([0.44, abs((w.b if way > 0 else w.a) - edge) - 0.13, *others])

    for w in P.WALLS:
        for a, b, _sill, _head, what in w.openings:
            if what != "glass" or b - a < 1.5:
                continue
            high_side = (w.way == "x" and w.at == 9.9) or (w.way == "y" and w.at == P.E0 and w.floor != P.D)  # the side on which the room lies
            face = w.lo + w.t if high_side else w.lo
            hang = [(p, q) for p, q in ((a - aside(w, a, -1), a + 0.03), (b - 0.03, b + aside(w, b, 1))) if q - p >= 0.12]
            yield w.way, face + (0.14 if high_side else -0.14), face, a, b, w.floor, hang


CURTAIN = 2.50  # the lower edge of the rail above the floor


def curtain_places():
    """x, y to x, y, from floor to rail: for the pictures"""
    for way, line, _face, _a, _b, floor, hang in glass_with_curtains():
        for p, q in hang:
            yield [p, line, q, line, floor, floor + CURTAIN] if way == "x" else [line, p, line, q, floor, floor + CURTAIN]


def curtains():
    # the low June sun comes through the high louvre at the dining place onto the grandparents' pillows: a roll blind, pulled from the bed side
    y, z = P.EAST2 - 0.1, P.M + 2.33  # under the head of the opening, below the strip of light over the bed
    house.bx("Blind of the grandparents' high louvre, roll", LAYER, "Linen", 11.302, 13.098, y - 0.05, y, z, z + 0.068)
    house.bx("Blind of the grandparents' high louvre, cord", LAYER, "Linen", 13.06, 13.064, y - 0.012, y - 0.008, P.M + 1.05, z)
    k = 0
    for i, (way, line, face, a, b, floor, hang) in enumerate(glass_with_curtains(), 1):
        if not hang:  # no wall beside it for a curtain to stand on: a roll blind over its head, drawn at night
            y0, y1 = sorted((face, line))
            box_ = lambda n, p, q, u0, u1, z0, z1: house.bx(n, LAYER, "Linen", *((u0, u1, p, q) if way == "x" else (p, q, u0, u1)), z0, z1)
            across = [v for v in P.WALLS if v.way != way and abs(v.floor - floor) < 0.5 and a < v.at < b and v.a - 0.2 < line < v.b + 0.2]
            for n, (p, q) in enumerate(
                zip([a - 0.03, *(v.lo + v.t for v in across)], [*(v.lo for v in across), b + 0.03]), 1
            ):  # it laps onto the wall; a wall that ends here divides it
                box_(f"Blind, glass {i}, roll {n}", y0, y0 + 0.07, p, q, floor + 2.40, floor + 2.47)
            box_(f"Blind, glass {i}, cord", y0 + 0.03, y0 + 0.034, a + 0.01, a + 0.014, floor + 1.05, floor + 2.40)
            continue
        z = floor + CURTAIN
        p0, p1 = min(a + 0.08, hang[0][0]), max(b - 0.08, hang[-1][1])  # past the glass only where a curtain hangs
        both = lambda n, m, u0, u1, v0, v1, z0, z1: house.bx(n, LAYER, m, *((u0, u1, *sorted((v0, v1))) if way == "x" else (*sorted((v0, v1)), u0, u1)), z0, z1)
        both(f"Curtain rail {i}", METAL, p0, p1, line - 0.012, line + 0.012, z, z + 0.024)
        for n, u in enumerate((p0 + 0.02, (p0 + p1) / 2, p1 - 0.035), 1):
            on = face + math.copysign(P.LINED, line - face) if floor == P.U else face  # upstairs the wall is lined
            both(f"Curtain rail {i}, arm {n}", METAL, u, u + 0.015, line, on, z + 0.024, z + 0.039)
        for u0, u1 in hang:
            k += 1
            long = u1 - u0
            n = max(4, round(long / 0.055)) * 2
            folds = [(long * j / n, 0.032 * math.sin(math.pi * j / 2)) for j in range(n + 1)]
            at = lambda s, t, u0=u0, line=line, way=way, floor=floor: (u0 + s, line + t, floor + 0.015) if way == "x" else (line + t, u0 + s, floor + 0.015)
            outline = [at(s, t - 0.004) for s, t in folds] + [at(s, t + 0.004) for s, t in reversed(folds)]
            solids.prism("Home", f"Curtain {k}", LAYER, "Linen", outline, (0, 0, CURTAIN - 0.015))


BEDROOMS = ("Helper", "Guests", "Grandparents", "Suite 1", "Suite 2", "Parents", "Upper room")


def pleated():
    """Insect screens for what one walks or reaches through: folded into a slim cassette at one jamb, drawn across on a rail that lies flush"""
    t = 0.04
    for i, w in enumerate(P.WALLS, 1):
        for a, b, sill, head, what in w.openings:
            way_in = P.inward(w, (a + b) / 2)
            if not way_in or not ("door" in what or what in ("glass", "servery", "slide")):
                continue
            z0, z1 = w.floor + sill, w.floor + head
            if what == "front door":  # it opens inwards: the screen hangs outside
                side_ = -way_in
            elif "door" in what:  # on the face that the leaf does not swing to
                side_ = (-1 if w.way == "x" else 1) * (-1 if "back" in what else 1)
            else:  # towards the room
                side_ = way_in
            proud = 0.002 if "door" in what else 0.0  # the frame of a hinged door stands a little proud; the screen is screwed to the wall beside it
            d0 = w.lo + w.t + proud if side_ > 0 else w.lo - proud - t
            q = lambda s0, s1, r0, r1: (s0, s1, r0, r1) if w.way == "x" else (r0, r1, s0, s1)
            name = f"Fly screen, wall {i} {a:.2f}"
            # the cassette stands on the jamb that has wall beside it: at the other one, where a wall runs into this one
            if any(
                v.way != w.way and abs(v.floor - w.floor) < 1.0 and v.a - 0.2 < w.at < v.b + 0.2 and v.lo < a - 0.002 and v.lo + v.t > a - 0.06 for v in P.WALLS
            ):
                q = lambda s0, s1, r0, r1, w=w, a=a, b=b: (a + b - s1, a + b - s0, r0, r1) if w.way == "x" else (r0, r1, a + b - s1, a + b - s0)
            house.bx(
                f"{name}, cassette of the pleated screen", TRIM, "Bronze green", *q(a - 0.045, a + 0.002, d0, d0 + t), z0 + 0.004, z1 - 0.03
            )  # on the wall: it takes nothing from the way through
            house.bx(f"{name}, track at the head", TRIM, "Bronze green", *q(a - 0.045, b + 0.016, d0, d0 + t), z1 - 0.03, z1 - 0.002)
            house.bx(f"{name}, rail in the floor", TRIM, "Bronze green", *q(a + 0.002, b + 0.016, d0 + 0.008, d0 + t), z0, z0 + 0.005)


def screens():
    """Fine mesh in every opening that has louvres or shutters, on the side of the room, and a leaf of it for each glass door. So the night comes in, and the mosquitoes do not"""
    t = 0.022
    for i, w in enumerate(P.WALLS, 1):
        for a, b, sill, head, what in w.openings:
            if what not in ("louvre", "high", "vent", "storm"):
                continue
            # a louvre to the dining place, half outside, lets the mosquitoes in as much as one to the garden; so does one above the low roof of a room
            open_side = [r == "Dining, half outside" or bool(r) and P.ROOMS[r][4] < w.floor - 0.5 for r in P.sides(w, (a + b) / 2)]
            way_in = P.inward(w, (a + b) / 2) or (1 if open_side[0] else -1 if open_side[1] else 0)
            if not way_in:
                continue
            z0, z1 = w.floor + sill, w.floor + head
            name = f"Fly screen, wall {i} {a:.2f}"
            # in the depth of the wall, behind the blades and the sashes; where the wall is thin it stands a little proud of the inner face
            deep = w.lo + (w.t if way_in > 0 else 0.0)
            inside = deep - way_in * (w.t - max(w.t - 0.03, 0.112)) - (t if way_in < 0 else 0.0)
            put_ = lambda n, m, p, q, r, s, d0=0.0, d1=t: house.bx(
                f"{name}, {n}", TRIM, m, *((p, q, inside + d0, inside + d1) if w.way == "x" else (inside + d0, inside + d1, p, q)), r, s
            )
            f = 0.02
            put_("frame l", "Bronze green", a + 0.002, a + f, z0 + 0.002, z1 - 0.002)
            put_("frame r", "Bronze green", b - f, b - 0.002, z0 + 0.002, z1 - 0.002)
            put_("frame foot", "Bronze green", a + f, b - f, z0 + 0.002, z0 + f)
            put_("frame head", "Bronze green", a + f, b - f, z1 - f, z1 - 0.002)
            put_("mesh", "Mesh", a + f, b - f, z0 + f, z1 - f, 0.010, 0.012)
            # one turns the blades from the room, through the frame of the screen, sitting or standing; for the high ones a rod comes down
            on_low = way_in < 0
            reach, u = w.floor + 1.05, a + 0.004
            grip = min(z0 + 0.10, reach) if z0 > reach else max(z0 + 0.06, reach)
            d = (-0.022, 0.0) if on_low else (t, t + 0.022)
            if what == "storm":  # shutters of steel, no blades to turn
                continue
            if (w.at, a) in P.FAR_WINDER:
                u = b - 0.034  # on the other jamb's frame
            banks = [("winder", u, z0, u)]
            if what == "louvre" and sill < 1.2 and head - sill > 1.2:  # two banks of blades, each with its winder
                banks.append(("bank 2, winder", u, z0 + 0.72, u + 0.011))  # its cord runs beside the lower plate
            for key, at_u, foot, cord_u in banks:
                plate_z = max(foot, grip - 0.03) if foot <= reach else foot
                put_(f"{key}, plate", METAL, at_u, at_u + 0.03, plate_z, plate_z + 0.09, *d)
                if foot > reach:
                    face_in = w.lo + (w.t if way_in > 0 else 0.0)  # below the sill the rod comes down before the wall
                    tiled = 0.012 if "Upper bath" in P.sides(w, (a + b) / 2) else 0.0  # its tiles lie before the face of the wall
                    out = sorted(face_in + way_in * (d_ + tiled) - inside for d_ in (0.010, 0.022))  # clear of tiles
                    # a cord with a short pull at the height of a hand, as makers of high louvres sell it (assumed): no dark rod down the wall
                    put_(f"{key}, cord", "Linen", cord_u + 0.013, cord_u + 0.017, reach, foot + 0.02, *out)
                    put_(f"{key}, pull", METAL, cord_u + 0.008, cord_u + 0.022, reach - 0.06, reach, *out)
            for k_, zz in ((1, z0 + 0.08), (2, z1 - 0.18)):
                put_(f"hinge {k_}", METAL, b - 0.006, b - 0.002, zz, zz + 0.10, *(((t - 0.002, t + 0.006)) if way_in > 0 else (-0.006, 0.002)))
            beside = P.sides(w, (a + b) / 2)
            looked_down_on = what == "high" and "Closed way" in beside  # from the steps of the way one looks in over its sill
            if (what == "louvre" or looked_down_on) and any(r in BEDROOMS for r in beside):  # one lies there unseen, and the air still comes in
                put_(
                    "blind of linen that is drawn up from below",
                    "Linen",
                    a + 0.09,
                    b - 0.02,
                    z0 + 0.004,
                    z0 + 0.064,
                    *((-0.06, 0.0) if on_low else (t, t + 0.06)),
                )


def on_the_tiles(back):
    """What was set last against a wall that is tiled stands the thickness of a tile further out"""
    k, way = {"street": (1, 1), "sea": (1, -1), "left": (0, 1), "stream": (0, -1)}[back]
    key, inst = next(reversed(solids.INST.items()))
    inst["M"][k][3] += way * 0.009
    for p in solids.parts:
        if p.get("inst") == key:
            p["outline"] = [[c + (way * 0.009 if i == k else 0) for i, c in enumerate(q)] for q in p["outline"]]


def onto_the_tiles(what):
    """A fitting that was set on the wall sits on the tile, where the wall is tiled"""
    span = lambda p: [(min(v), max(v)) for v in zip(*([c + d for c, d in zip(q, e)] for q in p["outline"] for e in ((0, 0, 0), p["vec"])))]
    tiles = [span(p) for p in solids.parts if p["name"].startswith("Tiles ")]
    for p in solids.parts:
        if not p["name"].endswith(what):
            continue
        for tile in tiles:
            mine = span(p)
            if all(min(a[1], b[1]) - max(a[0], b[0]) > 0.001 for a, b in zip(mine, tile)):
                k = min(range(3), key=lambda i: tile[i][1] - tile[i][0])  # the way the tile is thin
                by = tile[k][1] - mine[k][0] if sum(mine[k]) > sum(tile[k]) else tile[k][0] - mine[k][1]
                p["outline"] = [[c + (by if i == k else 0) for i, c in enumerate(q)] for q in p["outline"]]


def set_off(name, k, by):
    """A thing that stands at a wall that is tiled after it was set"""
    key = next(key for key, i in solids.INST.items() if i["name"] == name)
    solids.INST[key]["M"][k][3] += by
    for p in solids.parts:
        if p.get("inst") == key:
            p["outline"] = [[c + (by if i == k else 0) for i, c in enumerate(q)] for q in p["outline"]]


def baths(use):
    """What keeps water where it belongs, and what one needs within reach: a pane towards the pan where the shower stands near it, a curtain where a
    wheelchair goes, paper by each pan, a shelf in each shower"""
    A, M, D, U = P.A, P.M, P.D, P.U
    bx = house.bx
    # panes of 10 mm, 2.00 high, in a low channel. way: the line runs along x at y = at, or along y at x = at
    for name, way, at, a, b, floor in (
        ("the parents", "y", 3.33, 31.67, 32.87, D),
        ("the guests", "x", 19.21, P.E0 + 0.11, 11.97, M),
        ("bath 1", "y", 3.035, 21.05, 21.945, M),  # entered from the street side: the pane is towards the pan
        ("bath 2", "y", 4.48, 19.56, 20.33, M),
        ("the upper bath", "x", 30.58, 10.38, P.E0 - 0.08, U),
    ):
        q = lambda s0, s1, t: (s0, s1, at - t, at + t) if way == "x" else (at - t, at + t, s0, s1)
        bx(f"Shower glass of {name}, channel", LAYER, "Steel", *q(a, b, 0.010), floor, floor + 0.020)
        bx(f"Shower glass of {name}, pane", LAYER, "Glass", *q(a, b, 0.005), floor + 0.020, floor + 2.02)
    bx("Shower curtain of the grandparents, rail", LAYER, "Steel", 12.27, 12.29, 22.95, 24.145, M + 2.05, M + 2.07)
    bx("Shower curtain of the grandparents, rail across", LAYER, "Steel", P.E0 + 0.10, 12.29, 22.93, 22.95, M + 2.05, M + 2.07)
    for k in range(5):  # linen, drawn back to the wall: a chair rolls in
        y = 23.80 + 0.065 * k
        bx(
            f"Shower curtain of the grandparents, fold {k + 1}",
            LAYER,
            "Linen",
            12.25 + 0.02 * (k % 2),
            12.29 + 0.02 * (k % 2),
            y,
            y + 0.085,
            M + 0.03,
            M + 2.05,
        )
    # paper by each pan, at the side or before whoever sits, reached without turning: on a wall, on the side of the vanity, or on an arm
    holder = define(
        "Paper holder",
        [
            block("arm", "Bronze", 0, 0.14, 0.05, 0.062, 0.05, 0.062),
            block("foot", "Bronze", 0, 0.012, 0.062, 0.085, 0.04, 0.07),
            block("roll", "Paper", 0.02, 0.13, 0.0, 0.11, 0.0, 0.11),
        ],
    )
    for name, comp, back, wall, start, floor in (
        ("the parents", holder, "stream", 4.36, 31.95, D),  # on the side of the vanity
        ("the guests", paper_on_an_arm(), "sea", 19.945, 12.52, M),  # the shower and the door leave no wall beside this pan
        ("bath 1", holder, "street", 20.26, 3.28, M),  # on the side of the vanity
        ("bath 2", holder, "sea", 21.25, 4.12, M),  # likewise: no wall stands beside this pan
        ("the helper", holder, "sea", 13.345, 6.02, A),
        ("the WC", holder, "stream", 4.12, 31.12, D),  # on the side of the vanity
        ("the WC at the dining place", holder, "sea", 30.145, 11.62, D),
        ("the upper bath", holder, "sea", 31.445, 10.10, U),
    ):
        stand(f"Paper holder of {name}", comp, back, wall, start, floor + 0.65, LAYER)
    # the grandparents: a rail that folds down at the open side of the pan, to stand up by, with the paper under its end
    put(
        "Rail to hold, toilet of the grandparents",
        define(
            "Fold-down rail at a toilet",
            [
                block("plate", "Steel", -0.06, 0.06, -0.015, 0.0, 0.02, 0.20),
                block("tube", "Steel", -0.035, 0.035, -0.745, -0.015, 0.11, 0.15),
                block("drop", "Steel", -0.02, 0.02, -0.745, -0.705, 0.05, 0.11),
            ],
        ),
        12.90,
        24.145,
        M + 0.60,
        "n",
        LAYER,
    )
    put(
        "Paper holder of the grandparents",
        define(
            "Paper holder under a rail",
            [
                block("stirrup", "Bronze", -0.006, 0.006, -0.006, 0.006, 0.105, 0.11),
                block("roll", "Paper", -0.055, 0.055, -0.055, 0.055, 0.0, 0.105),
            ],
        ),
        12.90,
        23.495,
        M + 0.60,
        "n",
        LAYER,
    )
    # at every basin a towel is within reach of wet hands, also where the hooks of the bath hang across the room
    for name, back, wall, start, floor in (
        ("the parents", "street", 31.655, 4.14, D),
        ("the WC", "sea", 31.545, 4.78, D),
        ("the WC at the dining place", "street", 28.70, 12.64, D),
        ("the upper bath", "street", 29.70, 9.86, U + 0.02),  # on the lining above the tiles of the basin, beside those of the shower
        ("the grandparents", "street", 21.755, 12.30, M),
        ("bath 1", "street", 19.555, 3.28, M),
        ("bath 2", "sea", 21.945, 3.86, M),
        ("the helper", "left", 4.905, 11.60, A),
    ):
        stand(f"Towel at the basin of {name}", towel_ring(), back, wall, start, floor + 0.90, LAYER)
    # the shower of the parents is shut off from the side of their wardrobes: a fixed pane and a door that opens out
    y = 32.87
    bx("Shower glass of the parents, side channel", LAYER, "Steel", 2.11, 2.55, y - 0.010, y + 0.010, D, D + 0.020)
    bx("Shower glass of the parents, side pane", LAYER, "Glass", 2.11, 2.55, y - 0.005, y + 0.005, D + 0.020, D + 2.02)
    bx("Shower door of the parents", LAYER, "Glass", 2.557, 3.318, y - 0.005, y + 0.005, D + 0.020, D + 2.02)
    for n, z in enumerate((0.25, 1.70), 1):  # it hangs from the pane beside the pan
        bx(f"Shower door of the parents, hinge {n}", LAYER, "Steel", 3.318, 3.325, y - 0.014, y + 0.014, D + z, D + z + 0.08)
    bx("Shower door of the parents, handle", LAYER, "Steel", 2.62, 2.64, y + 0.005, y + 0.05, D + 0.90, D + 1.20)
    for name, back, wall, start, floor in (
        ("the parents", "left", P.W0 + 0.10, 32.15, D),
        ("the grandparents", "left", P.E0 + 0.10, 23.82, M),
        ("the guests", "street", 18.305, 11.20, M),
        ("bath 1", "left", P.W0 + 0.10, 21.55, M),
        ("bath 2", "stream", P.W1 - 0.055, 20.05, M),
        ("the helper", "stream", P.W2 - 0.055, 11.20, A),
        ("the upper bath", "stream", P.E0 - 0.07, 30.20, U),
    ):
        shelf = define("Shelf in a shower", [block("shelf", "Steel", 0, 0.30, 0, 0.11, 0, 0.012), block("lip", "Steel", 0, 0.30, 0, 0.008, 0.012, 0.035)])
        stand(f"Shelf of the shower of {name}", shelf, back, wall, start, floor + 1.10, LAYER)


def fire():
    """A fire blanket and an extinguisher within reach of every place where one cooks, on the way out and not over the flames"""
    D = P.D
    blanket = define("Fire blanket", [block("case", "Red", 0, 0.26, 0, 0.04, 0, 0.30), block("tab", "Dark metal", 0.10, 0.16, -0.004, 0.0, 0.0, 0.05)])
    extinguisher = define(
        "Extinguisher",
        [
            drum("cylinder", "Red", 0.08, 0.08, 0.075, 0.0, 0.38),
            drum("valve", "Dark metal", 0.08, 0.08, 0.03, 0.38, 0.45),
            block("bracket", "Dark metal", 0.05, 0.11, 0.154, 0.165, 0.10, 0.32),
        ],
    )
    # the kitchen's own hang beside its door to the way, on the end of the tall cupboards: met on coming in, and not seen from the table
    for name, back, wall, start in (("the kitchen", "sea", 31.42, 6.78), ("the second kitchen", "street", P.WEST2 + 0.1, 5.02)):
        stand(f"Fire blanket of {name}", blanket, back, wall, start, D + 1.35, LAYER)
        stand(f"Extinguisher of {name}", extinguisher, back, wall, start + 0.05, D + 0.80, LAYER)
    # the small sign over them
    house.bx("Sign for the fire blanket and the extinguisher", LAYER, "Red", 6.86, 6.96, 31.418, 31.42, D + 1.72, D + 1.82)


def build(use="adults"):
    A, M, D, U = P.A, P.M, P.D, P.U
    s = P.SPOTS
    put_in = lambda name, comp, back, wall, start, z: stand(name, comp, back, wall, start, z, LAYER)
    # kitchens: tiles where it splashes, taps, stools at the bench
    put_in(
        "Tiles behind the hob", define("Tiles 154 x 72", [block("tiles", "Tile hand", 0, 1.54, 0, 0.009, 0, 0.72)]), "street", P.KITCHEN + 0.1, 6.76, D + 0.90
    )
    put_in(
        "Tiles below the window",
        define("Tiles 221 x 18", [block("tiles", "Tile hand", 0, 2.21, 0, 0.009, 0, 0.18)]),
        "street",
        P.KITCHEN + 0.1,
        8.301,
        D + 0.90,
    )
    put_in(
        "Tiles behind the second sink", define("Tiles 120 x 5", [block("tiles", "Tile hand", 0, 1.2, 0, 0.009, 0, 0.05)]), "left", P.W0 + 0.1, 27.42, D + 0.90
    )
    put_in(
        "Tiles behind the second hob",
        define("Tiles 211 x 60", [block("tiles", "Tile hand", 0, 2.11, 0, 0.009, 0, 0.60)]),
        "street",
        P.WEST2 + 0.1,
        2.11,
        D + 0.90,
    )
    put("Tap of the kitchen", tap(), s["Sink of the kitchen"][0], P.KITCHEN + 0.16, D + 0.90, "s", LAYER)
    put("Tap of the second kitchen", tap(), P.W0 + 0.16, s["Sink of the second kitchen"][1], D + 0.90, "e", LAYER)
    put("Tap of the laundry", tap(), s["Laundry tub"][0], P.FRONT + 0.26, A + 0.90, "s", LAYER)
    put("Tap of the cooking place outside", tap(), s["Sink of the cooking place outside"][0], 30.36, D + 0.90, "s", LAYER)
    if use == "family":  # the small kitchen of the apartment, its back to bath 1
        put("Tap of the small kitchen", tap(), 4.05, 19.38, M + 0.90, "n", LAYER)
        put_in(
            "Tiles behind the small sink", define("Tiles 60 x 5", [block("tiles", "Tile hand", 0, 0.60, 0, 0.009, 0, 0.05)]), "sea", 19.43, 3.75, M + 0.90
        )  # not under the switches beside it
    for y in (31.75, 32.20, 32.65):
        put("Stool at the island", stool(), 9.54, y, D, "n", LAYER)
    # baths: a mirror over each basin, or beside it where a window is above it
    for name, w, h, back, wall, start, z in (
        ("the parents", 0.90, 0.68, "street", 31.655, 4.36, D + 1.06),
        ("the grandparents, for who sits", 0.90, 0.38, "street", 21.80, 11.36, M + 0.98),
        ("the grandparents, for who stands", 0.40, 0.90, "left", P.E0 + 0.10, 21.83, M + 1.06),
        ("the guests", 0.60, 0.68, "street", 18.305, 12.60, M + 1.06),
        ("bath 1", 0.60, 0.68, "stream", P.BATHS - 0.055, 19.66, M + 1.06),
        ("bath 2", 0.60, 0.68, "left", P.BATHS + 0.055, 21.25, M + 1.06),
        ("the helper", 0.60, 0.68, "street", 11.055, 4.96, A + 1.06),
        ("the WC", 0.60, 0.68, "sea", 31.545, 4.12, D + 1.06),
        ("the WC at the dining place", 0.60, 0.68, "street", 28.70, 12.88, D + 1.06),
        ("the upper bath", 0.40, 0.68, "left", P.HALL + 0.055, 29.76, U + 1.06),
    ):
        put_in(f"Mirror of {name}", mirror(w, h), back, wall, start, z)
    for name, back, wall, start, z in (  # the middle of the tray
        ("the parents", "street", 31.655, 2.57, D),
        ("the grandparents", "sea", 24.145, 11.52, M),
        ("the guests", "street", 18.305, 11.37, M),
        ("bath 1", "sea", 21.945, 2.42, M),
        ("bath 2", "street", 19.555, 4.79, M),
        ("the helper", "street", 11.055, 5.93, A),
        ("the upper bath", "street", 29.67, 10.26, U),
    ):
        put_in(f"Shower set of {name}", shower(), back, wall, start, z)
        on_the_tiles(back)
    # tiles around each shower, from the floor to the height of the doors: the two walls it stands at
    for name, wide, back, wall, start, side_, z in (
        ("the parents", 1.2, "street", 31.655, 2.10, ("left", P.W0 + 0.10), D),
        ("the grandparents", 1.2, "sea", 24.145, 11.05, ("left", P.E0 + 0.10), M),
        ("the guests", 0.9, "street", 18.305, 11.05, ("left", P.E0 + 0.10), M),
        ("bath 1", 0.9, "sea", 21.945, 2.10, ("left", P.W0 + 0.10), M),
        ("bath 2", 0.9, "street", 19.555, 4.495, ("stream", P.W1 - 0.055), M),
        ("the helper", 0.9, "street", 11.055, 5.665, ("stream", P.W2 - 0.055), A),
        ("the upper bath", 0.9, "street", 29.67, 9.98, ("stream", P.E0 - 0.07), U),
    ):
        face = define(f"Tiles {wide * 100:.0f} x 210", [block("tiles", "Tile hand", 0, wide, 0, 0.009, 0, 2.10)])
        put_in(f"Tiles behind the shower of {name}", face, back, wall, start, z)
        first = house.wall_face(back, wall, start, z)
        put_in(f"Tiles beside the shower of {name}", face, side_[0], side_[1], first + 0.009 if back == "street" else first - 0.009 - wide, z)
    # the upper bath lies on a floor of timber: the walls that get wet beside the shower are tiled to 1.2 m, behind the basin and behind the pan
    for what, wide, back, wall, start in (("basin", 1.105, "street", 29.67, 8.875), ("pan", 0.866, "stream", P.E0 - 0.07, 30.579)):
        face = define(f"Tiles {wide * 100:.0f} x 120", [block("tiles", "Tile hand", 0, wide, 0, 0.009, 0, 1.20)])
        put_in(f"Tiles behind the {what} of the upper bath", face, back, wall, start, U)
    for what, k, by in (("Basin above", 1, 0.009), ("Toilet above", 0, -0.009)):
        set_off(what, k, by)  # they stand before these tiles
    top = house.FLAT["Entrance"][4]
    for what, x0, x1, y0, y1 in (("door", 13.55, 14.55, 14.40, 14.418), ("side l", 13.55, 13.57, 14.418, 14.80), ("side r", 14.53, 14.55, 14.418, 14.80)):
        house.bx(f"Top cupboard of the network, {what}", LAYER, "Timber light", x0, x1, y0, y1, A + 2.10, top)
    # the pipes from the manifold in the wall to shower, basin and pan run behind a casing that the vanity closes from above
    for what, x0, x1, y0, y1, z0, z1 in (
        ("front", 9.200, 9.218, 29.679, 30.170, 0.0, 0.44),
        ("side", 8.875, 9.200, 30.152, 30.170, 0.0, 0.44),
        ("lid", 8.875, 9.200, 29.679, 30.152, 0.432, 0.44),
    ):
        house.bx(f"Casing beside the vanity of the upper bath, {what}", LAYER, "Timber light", x0, x1, y0, y1, U + z0, U + z1)
    put_in("Seat in the shower of the grandparents", seat(), "left", P.E0 + 0.10, 23.35, M)
    on_the_tiles("left")
    put_in("Rail to hold, shower of the grandparents", grab(0.6), "left", P.E0 + 0.10, 23.20, M + 0.80)
    on_the_tiles("left")
    for name, w, back, wall, start, z in (
        ("bath of the guests", 0.45, "stream", P.BATH - 0.055, 18.31, M),  # clear of the open door, towels and all
        ("bath of the grandparents", 0.45, "stream", P.BATH - 0.055, 23.30, M),
        ("bath 1", 0.60, "left", P.W0 + 0.10, 19.62, M),
        ("bath 2", 0.60, "stream", P.W1 - 0.055, 20.42, M),  # clear of the open door
        ("bath of the helper", 0.45, "sea", 13.345, 5.05, A),
        ("upper bath", 0.60, "sea", 31.445, 9.76, U),  # clear of the door when it stands open, towels and all
        ("entrance, hats and bags", 0.90, "sea", P.F1 - 0.055, 12.42, A),
    ):
        put_in(f"Hooks, {name}", hooks(w), back, wall, start, z + 1.55)
    put_in("Hooks, entrance, for the small ones", hooks(0.90), "sea", P.F1 - 0.055, 12.42, A + 0.90)
    # coming home: a seat to take off shoes, a shelf for keys, a mirror before going out, and a place for umbrellas at the door
    bench = define(
        "Seat for shoes",
        [
            block("seat", "Timber", 0, 1.0, 0, 0.36, 0.41, 0.44),
            *(block(f"end {k}", "Timber", x, x + 0.03, 0.02, 0.34, 0, 0.41) for k, x in enumerate((0.03, 0.94), 1)),
        ],
    )
    stand("Seat for shoes at the entrance", bench, "sea", P.F1 - 0.055, 12.40, A, "09 Things")
    put_in(
        "Shelf for keys",
        define("Shelf for keys", [block("shelf", "Timber", 0, 0.24, 0, 0.12, 0, 0.02), block("lip", "Timber", 0, 0.24, 0, 0.012, 0.02, 0.035)]),
        "stream",
        P.E1 - 0.055,
        11.16,
        A + 1.20,
    )
    put_in("Mirror at the entrance", mirror(0.28, 1.20), "sea", P.F1 - 0.055, 14.565, A + 0.60)  # beside the cupboard, where one passes going out
    stand_ = define(
        "Stand for umbrellas",
        [
            block("floor", "Dark metal", 0, 0.28, 0, 0.28, 0, 0.012),
            *(
                block(f"side {k}", "Dark metal", *q, 0.012, 0.52)
                for k, q in enumerate(((0, 0.012, 0, 0.28), (0.268, 0.28, 0, 0.28), (0.012, 0.268, 0, 0.012), (0.012, 0.268, 0.268, 0.28)), 1)
            ),
        ],
    )
    put("Stand for umbrellas", stand_, 12.20, 8.10, A - 0.007, "n", "09 Things")
    put_in("Towel rail of the parents", towel_rail(0.9), "left", P.W0 + 0.10, 33.38, D + 0.95)  # two towels side by side, in their bath, not in their way
    put_in("Hooks, robes of the parents", hooks(0.36), "left", P.W0 + 0.10, 32.93, D + 1.70)
    baths(use)
    fire()
    # places for what a family owns
    put_in("Store for suitcases and walking frames", joinery_case("Tall", 1.2, 0.50, 2.2), "sea", 31.545, 2.12, D)
    for k in range(3):
        put_in(
            "Pantry shelf over the sink",
            define(
                "Shelf 115 x 28",
                [
                    block("board", "Timber light", 0, 1.15, 0, 0.28, 0, 0.026),
                    *(block(f"arm {j}", METAL, x, x + 0.02, 0.04, 0.28, -0.03, 0.0) for j, x in enumerate((0.16, 0.97), 1)),
                ],
            ),
            "stream",
            P.W1 - 0.055,
            27.45,
            D + 1.56 + 0.34 * k,
        )
    # beside the beds
    for name, back, wall, start, z in (
        ("the parents, left", "street", 35.06, 2.25, D),
        ("the parents, right", "street", 35.06, 4.80, D),
        ("the grandparents, left", "sea", 28.49, 11.37, M),
        ("the grandparents, right", "sea", 28.49, 13.87, M),
        ("the guests, left", "street", 15.00, 12.24, M),  # narrower: the wardrobe stands beside it
        ("the guests, right", "street", 15.00, 14.22, M),
        ("the helper", "sea", 14.83, 3.44, A),
    ):
        put_in(f"Bedside table of {name}", bedside(0.33 if name == "the guests, left" else 0.45), back, wall, start, z)
    for name, back, wall, start, when in (
        ("suite 2, left", "sea", P.WEST2 - 0.11, 2.35, True),
        ("suite 2, right", "sea", P.WEST2 - 0.11, 4.52, True),
        ("suite 1, left", "street", P.F1 + 0.185, 2.66, use == "adults"),
        ("suite 1, right", "street", P.F1 + 0.185, 4.88, use == "adults"),  # where one works, the desk and the table for talks stand here
    ):
        if when:
            put_in(f"Bedside table of {name}", bedside(), back, wall, start, M)
    if use == "family":  # beside each arm of the sofa that opens into a bed: somewhere for glasses, water and a telephone
        for side_, start in (("left", 2.60), ("right", 5.01)):
            put_in(f"Bedside table of the sofa bed, {side_}", bedside(0.33), "street", P.F1 + 0.185, start, M)
        for side_, start in (("left", 32.62), ("right", 34.66)):  # the bed of the upper room, for those who stay
            put_in(f"Bedside table of the upper room, {side_}", bedside(0.33), "left", 6.70, start, U)
    # underfoot, before the sofa only: an edge elsewhere trips a walking frame
    put("Rug of the living room", rug(2.4, 1.9), 7.72, 34.75, D, "n", LAYER)
    # on the walls; what the family brings, its photographs among it, is in the pictures only
    put_in("Picture in the living room", picture(1.20, 0.80, 0.09), "left", P.W2 + 0.10, 35.30, D + 1.10)
    curtains()
    screens()
    pleated()
    onto_the_tiles(", winder, plate")
