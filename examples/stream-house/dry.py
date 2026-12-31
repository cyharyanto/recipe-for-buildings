"""Power, light, switches, sockets, data, alarms, cooling and air of the stream house.  house.py calls build(use) after everything else.

What must hold, and how the parts say it:
- every point is a part with a name "<Kind> <id> [<circuit>] <room>", so that the finished model can be read back and checked;
- every component name carries what the product does (lumens, watts, beam, colour), as its data sheet would;
- every circuit has a breaker on its board, and conduits that reach from that board to each of its points; a conduit lists its circuits in {};
- pipes and ducts begin and end at the things they serve, read from the parts that house.py has already built.
Coordinates and levels are those of plan.py. Product data are typical values from memory ("assumed") until a product is chosen.
"""

import functools
import heapq
import json
import ast
import math
import pathlib
import re
import sys

import lanes
import plan as P
import solids
from shapely.geometry import Point
from shapely.prepared import prep
from solids import block, define, frame_to, place

POWER, LIGHT, PLATES, NET, AIR = "30 Power", "31 Lights", "32 Switches and sockets", "33 Network and alarms", "34 Cooling and air"
MATERIALS = {
    "Plate": (236, 232, 222, 1),
    "Bronze": (128, 96, 60, 1),
    "Lamp warm": (255, 214, 150, 1),
    "Lamp amber": (255, 170, 70, 1),
    "Shade": (222, 204, 168, 1),
    "Conduit": (90, 92, 96, 1),
    "Data line": (70, 120, 200, 1),
    "Copper": (184, 115, 70, 1),
    "Drain line": (110, 170, 190, 1),
    "Duct": (176, 180, 182, 1),
    "Alarm": (244, 244, 240, 1),
    "Red mark": (168, 50, 40, 1),
    "Board steel": (206, 208, 206, 1),
    "Battery case": (226, 228, 230, 1),
}

M, D, A, U, G = P.M, P.D, P.A, P.U, P.GARDEN
FLOOR = {n: r[4] for n, r in P.ROOMS.items()}
FLOOR["Closed way"] = M
CEIL = {  # underside of the ceiling: flat ceilings at eave + 0.26 (requests R3, R4)
    A: P.EAVES[A] + 0.26,
    M: P.EAVES[M] + 0.26,
    D: P.EAVES[D] + 0.26,
    U: P.EAVES[U] + 0.26,
}
BAY = 0.10  # below the plane of a roof: the middle of the rafters, between the boards under them and the battens over them
LOW_CEILING = ("Kitchen", "Living")  # under the floor of the upper room


def ceiling(room, y=None):
    """The underside of the ceiling of a room: the flat ceiling that house.py hangs there"""
    house = sys.modules.get("house") or sys.modules["__main__"]
    if room in house.FLAT:
        return house.FLAT[room][4]
    if room in LOW_CEILING:
        return 1.40
    return CEIL[FLOOR[room]]


# ---------------------------------------------------------------- products
# name: (body size w, d, h; material). Light data: lumens, watts, exponent n of I = (n+1) flux cos^n / 2 pi, colour
LAMPS = {
    "DL": ("deep downlight, driver comes out through its own hole", 0.09, 550, 7, 4, 2700, "Lamp warm"),
    "DLW": ("deep downlight, wide, IP65, driver comes out through its own hole", 0.09, 600, 8, 2, 2700, "Lamp warm"),
    "DLK": ("deep downlight over the bench, CRI 95, driver comes out through its own hole", 0.09, 900, 11, 4, 2700, "Lamp warm"),
    "MIR": ("mirror light, CRI 95, IP44", 0.45, 450, 6, 1, 2700, "Lamp warm"),
    "RD": ("reading light on a short arm", 0.06, 220, 3, 8, 2700, "Bronze"),
    "PD": ("pendant, glazed stoneware shade, 316 cord, IP44", 0.45, 900, 9, 2, 2700, "Shade"),
    "PDT": ("pendant, dome of woven cord on a 316 frame, UV-stable, lamp deep inside, IP44", 0.50, 900, 9, 2, 2700, "Shade"),
    "COVE": ("light hidden on a ledge, to the ceiling, CRI 95, tunable to 4000 K by day", 0.0, 1500, 13, 1, 2700, "Lamp warm"),
    "STRIP": ("strip under a shelf or in the wardrobe, CRI 95", 0.0, 800, 9, 1, 2700, "Lamp warm"),
    "STEP": ("step light in the wall, shielded, amber, 316, sealed", 0.12, 120, 2, 1, 2200, "Lamp amber"),
    "NIGHT": ("night light with sensor, amber, UV-stable, 316 screws", 0.08, 25, 1, 1, 1800, "Lamp amber"),
    "RAIL": ("strip under a rail or beam, shielded, amber, marine grade, 316 clips", 0.0, 200, 3, 1, 2200, "Lamp amber"),  # per metre
    "WALL": ("wall light that only shines down, 316", 0.14, 350, 5, 2, 2200, "Lamp amber"),
    "POOL": ("pool light 12 V, faces away from the sea, 316", 0.20, 900, 12, 2, 2700, "Lamp warm"),
}

PARTS_N = {}  # running numbers by kind
BOARDS = {}  # name: (x, y, z) where its cables begin
POINTS = []  # dict(kind, id, circuit, room, at, zone, watts)
OVER_MIRROR = 2.08  # a mirror over a basin ends 1.95 above the floor
BESIDE_MIRROR = 1.60  # at the height of the face
BESIDE = 0.16  # m from the edge of a door opening to the middle of the switch beside it
CIRCUITS = {}  # name: dict(board, amps, mm2, rcd, essential, phase, what)


def num(kind):
    PARTS_N[kind] = PARTS_N.get(kind, 0) + 1
    return f"{PARTS_N[kind]:03d}"


def put(tag, name, comp, o, normal=(0, 0, 1)):
    """A component whose own +y points out of the wall (normal), or that lies on the ceiling (normal z)"""
    nx, ny, nz = normal
    if nz:
        ex, ey = (1, 0, 0), (0, 1, 0)
    else:
        ex, ey = (ny, -nx, 0), (nx, ny, 0)
    place("Dry", name, tag, comp, frame_to(o, ex, ey))


def free(o, normal):
    """Room for a plate here: no wall comes across and no furniture stands before it"""
    q = [o[i] + 0.03 * normal[i] for i in range(3)]
    for p in solids.parts:
        if p["tag"][:2] not in ("03", "09") and not p["name"].startswith("Box of hoop pine around downpipe"):
            continue
        pts = [[v[i] + p["vec"][i] * t for i in range(3)] for v in p["outline"] for t in (0, 1)]
        if all(
            min(v[i] for v in pts) - 0.065 * (i < 2 and not normal[i]) < q[i] < max(v[i] for v in pts) + 0.065 * (i < 2 and not normal[i]) for i in range(3)
        ):
            return False
    return True


def beside_door(o, normal):
    """A switch by a door stands in one place for every door: its middle BESIDE the edge of the opening"""
    x, y, z = o
    for w in P.WALLS:
        if (w.way == "x") != (normal[1] != 0):
            continue
        across, along = (y, x) if w.way == "x" else (x, y)
        if not (w.lo - 0.08 <= across <= w.lo + w.t + 0.08 and w.a <= along <= w.b and -0.2 < z - w.floor < 1.9):
            continue
        for lo, hi, _, _, what in w.openings:
            if not what.startswith(("door", "slide", "glass", "gap", "front")):
                continue
            d = max(lo - along, along - hi)
            if -0.05 < d < 0.42:
                s = lo - BESIDE if abs(along - lo) < abs(along - hi) else hi + BESIDE
                moved = (s, y, z) if w.way == "x" else (x, s, z)
                return moved if free(moved, normal) else o
    return o


def clear_of_curtains(o, normal):
    """A switch or socket where a curtain hangs open moves along its wall past curtain and glass, to the nearer side"""
    import finish  # the curtains are its knowledge

    x, y, z = o
    for way, line, _face, a, b, floor, hang in finish.glass_with_curtains():
        s, across = (x, y) if way == "x" else (y, x)
        if not hang or abs(across - line) > 0.2 or (normal[0] if way == "x" else normal[1]) or not floor < z < floor + finish.CURTAIN:
            continue
        if any(u0 - 0.07 < s < u1 + 0.07 for u0, u1 in hang):
            left, right = min(a, hang[0][0]) - 0.11, max(b, hang[-1][1]) + 0.11
            s = left if s - left < right - s else right
            return (round(s, 3), y, z) if way == "x" else (x, round(s, 3), z)
    return o


def point(tag, kind, comp, circuit, room, o, normal, zone, watts=0, cable=True):
    if kind in ("Switch", "Socket"):
        o = clear_of_curtains(o, normal)
    if kind == "Switch":
        moved = beside_door(o, normal)
        if not any(p["kind"] == "Switch" and math.dist(p["at"], moved) < 0.14 for p in POINTS):
            o = moved
    pid = num(kind)
    name = f"{kind} {pid} [{circuit}] {room}"
    put(tag, name, comp, o, normal)
    POINTS.append(dict(kind=kind, id=pid, circuit=circuit, room=room, at=tuple(o), zone=zone, watts=watts, tag=tag, cable=cable, normal=normal))
    return name


# ---------------------------------------------------------------- walls: where the face of a wall is
def face(room, side, s):
    """The inner face of the wall on one side of a room, at s along it. side: w (x0), e (x1), s (y0, street), n (y1, sea)"""
    if room == "Closed way":
        x0, x1, y0, y1 = P.COOL_WAY
        floor = M if s < P.WEST2 else D
    else:
        x0, x1, y0, y1, floor = P.ROOMS[room]
    way, at = {"w": ("y", x0), "e": ("y", x1), "s": ("x", y0), "n": ("x", y1)}[side]
    out = 1 if side in "ws" else -1
    found = [w for w in P.WALLS if w.way == way and abs(w.at - at) < 0.051 and w.a - 0.12 <= s <= w.b + 0.12]
    if room == "Closed way":
        found = [w for w in found if w.floor in (M, D)]
    else:
        found = [w for w in found if abs(w.floor - floor) < 0.01] or found
    if not found:
        raise SystemExit(f"dry.py: {room} has no wall on side {side} at {s}")
    w = found[0]
    f = w.lo + (w.t if out == 1 else 0)
    normal = (out, 0, 0) if way == "y" else (0, out, 0)
    return (f, s) if way == "y" else (s, f), normal


def mirrors():
    """Where the mirrors hang, read from the table in finish.py, which hangs them after this module has run: one source, no copy"""
    src = (pathlib.Path(__file__).parent / "finish.py").read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.For) and 'f"Mirror of {name}"' in (ast.get_source_segment(src, node) or ""):
            names = dict(P=P, A=P.A, M=P.M, D=P.D, U=P.U, s=P.SPOTS)
            return {row[0]: row[1:] for row in eval(compile(ast.Expression(node.iter), "finish.py", "eval"), names)}
    raise SystemExit("dry.py: finish.py no longer has its table of mirrors. Ask for it in plan.py")


def mirror_light(room, circuit, mirror, zone):
    """Above the mirror of the basin, wherever the mirror hangs"""
    table = mirrors()
    if mirror not in table:
        raise SystemExit(f"dry.py: finish.py hangs no mirror of {mirror}")
    w, h, back, wall, start, z = table[mirror]
    nx, ny = {"street": (0, 1), "sea": (0, -1), "left": (1, 0), "stream": (-1, 0)}[back]
    along = start + w / 2
    o = (along, wall, z + h + 0.10) if ny else (wall, along, z + h + 0.10)
    feed = (o[0] + 0.05, o[1], o[2]) if ny else (o[0], o[1] + 0.05, o[2])  # beside the middle, clear of the tie-down rods
    light("MIR", circuit, room, o, zone, (nx, ny, 0), feed=feed)


def covered():
    """What finish.py and the joiner put on a wall where plates sit: the run of that wall, its face, along, up, thickness"""
    splash = (D + 0.82, D + 1.70, 0.009)  # tiles
    return (
        ("x", P.KITCHEN + 0.1, 6.76, 10.52, *splash),
        ("x", P.WEST2 + 0.1, 2.11, 4.23, *splash),
        ("y", 6.72, 31.42, 33.52, D, D + 2.20, 0.012),  # the back of a tall cupboard
    )


def lining_on(room, side, s, z):
    """How thick the boards are that line this wall here. Upstairs they lie on the inner face of the timber walls, in the bath above its tiles.
    The two rooms under the front terrace have a lining before their street wall"""
    if side == "s" and room in ("Suite 1", "Guests") and z < P.A:
        return max(0.0, P.F1 + {"Suite 1": 0.08, "Guests": 0.10}[room] - face(room, side, s)[0][1])  # as house.py draws it
    if P.ROOMS.get(room, (0,) * 5)[4] != P.U:
        return 0.0
    way, at = {"w": ("y", 0), "e": ("y", 1), "s": ("x", 2), "n": ("x", 3)}[side]
    at = P.ROOMS[room][at]
    lined = [w for w in P.WALLS if w.floor == P.U and w.way == way and w.mat == "Boards" and abs(w.at - at) < 0.051 and w.a - 0.12 <= s <= w.b + 0.12]
    return P.LINED if lined and not (room == "Upper bath" and z < P.U + P.BATH_TILES) else 0.0


def on_wall(tag, kind, comp, circuit, room, side, s, h, zone, watts=0, floor=None, **kw):
    (x, y), n = face(room, side, s)
    z = (FLOOR[room] if floor is None else floor) + h
    wall = (x, y, z)
    for way, at, a, b, z0, z1, thick in covered():
        u, v = (x, y) if way == "x" else (y, x)
        if a <= u <= b and abs(v - at) < 0.03 and z0 <= z <= z1:
            x, y = x + n[0] * thick, y + n[1] * thick
    boards = lining_on(room, side, s, z)
    x, y = x + n[0] * boards, y + n[1] * boards
    out = point(tag, kind, comp, circuit, room, (x, y, z), n, zone, watts, **kw)
    # the cable ends at the wall, where the plate went if a curtain or a door moved it; what covers it is drilled for the box
    POINTS[-1]["at"] = tuple(wall[i] + POINTS[-1]["at"][i] - (x, y, z)[i] for i in range(3))
    return out


# ---------------------------------------------------------------- components
def plate(what, w=0.116, h=0.076, extra=(), mat="Plate", about=""):
    body = [block("body", mat, -w / 2, w / 2, 0, 0.012, -h / 2, h / 2)]
    body += [block(f"key {k}", "Bronze", x - 0.008, x + 0.008, 0.012, 0.018, -0.018, 0.018) for k, x in enumerate(extra, 1)]
    return define(what, body, about=about)


PIN = {
    k.split(".")[1]: v["value"]
    for k, v in json.loads((pathlib.Path(__file__).parent.parent / "standards" / "australia.json").read_text())["values"].items()
    if k.startswith("plug.")
}


def slot(name, x, z, turn):
    """A slot of a power point as it is seen: the blade of the country's plug, turned by `turn` degrees from the vertical, on the face of the plate"""
    w, t = PIN["blade"][0] / 2000, PIN["blade"][1] / 2000
    a = math.radians(turn)
    pts = [(x + u * math.cos(a) - v * math.sin(a), 0.012, z + u * math.sin(a) + v * math.cos(a)) for u, v in ((-t, -w), (t, -w), (t, w), (-t, w))]
    return solids.solid(name, "Dark metal", pts, (0, 0.0006, 0))


def outlet(k, x, lid=False):
    """One outlet: its small rocker above, the two slanted slots like a V upside down, the upright earth slot below"""
    r, a, z = PIN["radius"] / 1000, math.radians(PIN["angle"]), -0.008
    out = [block(f"key {k}", "Bronze", x - 0.006, x + 0.006, 0.012, 0.017, 0.012, 0.028)]
    # seen from the front, the x of the plate runs to the left or to the right: the pair is the same either way
    out += [slot(f"slot {k}, {n}", x + s * r * math.cos(a), z + r * math.sin(a), s * PIN["angle"]) for n, s in (("left", -1), ("right", 1))]
    out.append(slot(f"slot {k}, earth", x, z - PIN["earth_radius"] / 1000, 0))
    if lid:  # its lid stands open above it
        out.append(block(f"lid {k}", "Plate", x - 0.024, x + 0.024, 0.012, 0.030, 0.030, 0.035))
    return out


def point_plate(what, outlets, w=0.116, ports=0, about=""):
    body = [block("body", "Plate", -w / 2, w / 2, 0, 0.012, -0.038, 0.038)]
    for k, x in enumerate((-0.029, 0.029) if outlets == 2 else (0.0,), 1):
        body += outlet(k, x, "IP56" in what)
    body += [block(f"port {k}", "Dark metal", x - 0.0045, x + 0.0045, 0.012, 0.0126, -0.033, -0.029) for k, x in enumerate((-0.009, 0.009)[:ports], 1)]
    return define(what, body, about=about)


def floor_box(what):
    """An outlet in the floor as it is seen: shut, its lid carrying the boards of the floor inside a rim that stands 3 mm"""
    return define(
        f"Floor box, shut flush, with {what} under its lid",
        [block("rim", "Bronze", -0.07, 0.07, -0.07, 0.07, 0.0, 0.002), block("lid", "Timber light", -0.058, 0.058, -0.058, 0.058, 0.002, 0.003)],
    )


def jacks(what, n):
    body = [block("body", "Plate", -0.038, 0.038, 0, 0.012, -0.038, 0.038)]
    body += [
        block(f"jack {k}", "Dark metal", x - 0.006, x + 0.006, 0.012, 0.0126, -0.006, 0.005) for k, x in enumerate((-0.012, 0.012) if n == 2 else (0.0,), 1)
    ]
    return define(what, body)


SOCKET = lambda ip="": point_plate(f"Double socket 10A{ip}, switched, safety shutters", 2)
SOCKET_USB = lambda: point_plate("Double socket 10A with USB-C, switched", 2, ports=2)
SINGLE = lambda what: point_plate(f"Outlet for a fixed appliance, {what}", 1, w=0.076)
ISOLATOR = lambda what: plate(
    f"Isolator, {what}" + (", UV-stable polycarbonate, 316 screws" if "IP66" in what else ""), w=0.076, h=0.116, extra=(0.0,), mat="Plate"
)
SWITCH = lambda n: plate(
    f"Switch plate, {n} wide rockers, bronze",
    w=0.076 if n < 3 else 0.116,
    h=0.116,
    extra=tuple(-0.024 * (n - 1) / 1 + 0.048 * k for k in range(n)) if n < 4 else (-0.04, -0.013, 0.013, 0.04),
)
DATA = lambda n: jacks(f"Data outlet Cat6A, {n} ports", n)
SENSOR = lambda: define("Motion sensor", [block("body", "Plate", -0.03, 0.03, 0, 0.02, -0.03, 0.03)])


def lamp(code, size=None, flux=None, groove=False):
    what, w, lm, watt, n, k, mat = LAMPS[code]
    length = size or w or 1.2
    lm_, watt_ = flux or (lm, watt)
    if code == "RAIL":
        lm_, watt_ = round(lm * length), max(1, round(watt * length))
    if code == "COVE":  # per metre
        lm_, watt_ = round(lm * length), round(watt * length)
    if groove:  # less light is needed under the middle of the rail, and less reaches the neighbour
        lm_ = round(150 * length)
    name = f"Light {code} {lm_}lm {watt_}W {k}K n{n}" + (f" L{length:.2f}" if code in ("RAIL", "COVE", "STRIP") else "") + f", {what}"
    if groove:  # a channel of 316 against the hand rail with a lip toward the way: seen only from below
        name += ", in a channel on the inner face of the hand rail"
        body = [
            block("body", mat, -length / 2, length / 2, -0.011, 0.008, -0.012, 0.0),
            block("lip b", "Bronze green", -length / 2, length / 2, 0.008, 0.012, -0.028, 0.0),
        ]
    elif code == "COVE":  # a ledge with a lip: one sees a lit ceiling, never the source
        body = [
            block("body", mat, -length / 2, length / 2, 0, 0.022, -0.012, 0.0),
            block("ledge", "White", -length / 2, length / 2, 0, 0.09, -0.030, -0.012),
            block("lip", "White", -length / 2, length / 2, 0.076, 0.09, -0.012, 0.022),
        ]
    elif code == "STRIP":
        body = [
            block("body", mat, -length / 2, length / 2, 0, 0.022, -0.012, 0.0),
            block("shelf", "Timber light", -length / 2 - 0.02, length / 2 + 0.02, 0, 0.14, 0.0, 0.025),
        ]
    elif code == "RAIL":
        body = [block("body", mat, -length / 2, length / 2, 0, 0.022, -0.012, 0.0)]
    elif code in ("DL", "DLW", "DLK"):
        body = [block("body", mat, -w / 2, w / 2, -w / 2, w / 2, -0.008, 0.0)]
    elif code == "PD":
        body = [block("body", mat, -w / 2, w / 2, -w / 2, w / 2, -0.20, 0.0)]
    elif code == "PDT":  # a shallow dome, wound in rings: the lamp sits high inside and no eye finds it
        circle = lambda rad, z: [(rad * math.cos(k * math.pi / 12), rad * math.sin(k * math.pi / 12), z) for k in range(24)]
        rings = [(0.250, 0.240), (0.245, 0.222), (0.232, 0.190), (0.202, 0.140), (0.152, 0.070), (0.082, 0)]
        body = [
            solids.solid(
                "body" if k == 0 else f"ring {k}",
                mat,
                circle(out, -0.30 + 0.05 * k),
                (0, 0, 0.05),
                holes=[circle(inner - 0.012, -0.30 + 0.05 * k)] if inner else [],
            )
            for k, (out, inner) in enumerate(rings)
        ]
    elif code == "RD":
        body = [block("body", mat, -0.03, 0.03, 0, 0.14, -0.03, 0.03)]
    else:
        body = [block("body", mat, -w / 2, w / 2, 0, 0.03, -0.04, 0.04)]
    return define(name, body), lm_, watt_


def light(code, circuit, room, o, zone, normal=(0, 0, 1), length=None, turn=None, feed=None, slope=None):
    comp, lm, watt = lamp(code, length, groove=slope is not None)
    pid = num("Light")
    name = f"Light {pid} [{circuit}] {room}"
    if slope is not None:  # along y, rising or falling with the rail
        place("Dry", name, LIGHT, comp, frame_to(o, (0, 1, slope), (-1, 0, 0)))
    elif turn is not None:  # a strip that runs along y; turn says on which side of it the room is
        # a ledge stands off its wall into the room from o, the face it is fixed on: the source lies at the wall, the lip at the outer edge
        ex, ey = ((0, -turn, 0), (turn, 0, 0)) if code == "COVE" else ((0, 1, 0), (-turn, 0, 0))
        place("Dry", name, LIGHT, comp, frame_to(o, ex, ey))
        if code == "COVE":
            normal, feed = (
                (turn, 0, 0),
                (o[0] - (P.LINED + 0.03 if circuit == "L24" else 0.035) * turn, o[1], o[2]),
            )  # from inside the wall, clear of the flat ceiling
    else:
        put(LIGHT, name, comp, o, normal)
    POINTS.append(dict(kind="Light", id=pid, circuit=circuit, room=room, at=tuple(feed or o), zone=zone, watts=watt, tag=LIGHT, cable=True, normal=normal))


def cord(name, o, top):
    solids.box(
        "Dry", f"Cord of {name}", LIGHT, "Dark metal", o[0] - 0.011, o[0] + 0.011, o[1] - 0.011, o[1] + 0.011, o[2], top
    )  # a stiff tube: no swinging in the sea wind


def ceil_light(code, circuit, room, x, y, zone):
    light(code, circuit, room, (x, y, ceiling(room, y)), zone)


def wall_light(code, circuit, room, side, s, h, zone):
    (x, y), n = face(room, side, s)
    z = FLOOR[room] + h
    boards = lining_on(room, side, s, z)
    light(code, circuit, room, (x + n[0] * boards, y + n[1] * boards, z), zone, n, feed=(x, y, z))  # its cable ends in the wall behind the boards


# ---------------------------------------------------------------- circuits
def circuit(name, board, what, amps, mm2, essential=False, phase=1, rcd="RCBO 30 mA"):
    CIRCUITS[name] = dict(board=board, what=what, amps=amps, mm2=mm2, essential=essential, phase=phase, rcd=rcd)


def circuits():
    CIRCUITS.clear()
    c = circuit
    c("L01", "MSB", "lights laundry, helper, reception, entrance", 10, 1.5, True, phase=1)
    c("L02", "MSB", "lights guests and grandparents", 10, 1.5, phase=2)
    c("L03", "MSB", "lights street, cars, porch, ramps", 10, 1.5, phase=3)
    c("N01", "MSB", "night lights and steps, front and stream side", 10, 1.5, True, 1)
    c("P01", "MSB", "sockets laundry and helper", 20, 2.5, True, phase=2)
    c("P02", "MSB", "sockets reception and entrance", 20, 2.5, phase=3)
    c("P03", "MSB", "sockets guests", 20, 2.5, phase=1)
    c("P04", "MSB", "sockets grandparents", 20, 2.5, True, 2)
    c("W01", "MSB", "washing machine", 16, 2.5, phase=3)
    c("W02", "MSB", "clothes dryer, heat pump", 16, 2.5, phase=1)
    c("AC1", "MSB", "cooling, outdoor unit 1, three phases", 20, 4.0, phase=123)
    c("EV1", "MSB", "car charger left, load managed", 32, 6.0, phase=1, rcd="RCD type B 30 mA")
    c("EV2", "MSB", "car charger right, load managed", 32, 6.0, phase=3, rcd="RCD type B 30 mA")
    c("RW1", "MSB", "rain water pump and ultraviolet lamp: taps and toilets", 10, 2.5, True, phase=3)
    c("HW1", "MSB", "hot water heat pump, front", 16, 2.5, True, phase=2)
    c("IT1", "MSB", "network rack, access points, cameras, bell, call buttons", 10, 1.5, True, 1)
    c("GT1", "MSB", "gate motor and intercom", 10, 2.5, True, 3)
    c("SM1", "MSB", "smoke and heat alarms, interconnected, own battery", 10, 1.5, True, 1)
    c("L11", "DB-S", "lights suites, their baths, closed way", 10, 1.5, phase=1)
    c("N11", "DB-S", "night lights closed way and side way", 10, 1.5, True, 2)
    c("P11", "DB-S", "sockets suite 1 and bath 1", 20, 2.5, phase=2)
    c("P12", "DB-S", "sockets suite 2 and bath 2", 20, 2.5, phase=3)
    c("P13", "DB-S", "sockets closed way", 20, 2.5, phase=1)
    c("L21", "DB-D", "lights parents, parents' bath, second kitchen, WC", 10, 1.5, phase=2)
    c("L22", "DB-D", "lights kitchen and living", 10, 1.5, True, 3)
    c("L23", "DB-D", "lights dining place, terrace and water side", 10, 1.5, phase=1)
    c("L24", "DB-D", "lights upper room, stair, balcony", 10, 1.5, phase=2)
    c("N21", "DB-D", "night lights parents, upper, stair", 10, 1.5, True, 3)
    c("P21", "DB-D", "sockets parents and their bath", 20, 2.5, phase=1)
    c("P22", "DB-D", "sockets second kitchen bench", 20, 2.5, phase=3)
    c("P23", "DB-D", "sockets kitchen bench", 20, 2.5, phase=2)
    c("P25", "DB-D", "sockets living", 20, 2.5, phase=3)
    c("P26", "DB-D", "sockets dining place and outdoor cooking", 20, 2.5, phase=2)
    c("P27", "DB-D", "sockets upper room, hall, balcony", 20, 2.5, phase=1)
    c("DW1", "DB-D", "dishwasher, kitchen", 16, 2.5, phase=1)
    c("DW2", "DB-D", "dishwasher, second kitchen", 16, 2.5, phase=2)
    c("F01", "DB-D", "fridge of the kitchen", 10, 2.5, True, 1)
    c("F02", "DB-D", "fridge of the second kitchen", 10, 2.5, True, 2)
    c("CK1", "DB-D", "cooktop, kitchen", 32, 6.0, phase=2)
    c("OV1", "DB-D", "oven", 20, 4.0, phase=3)
    c("CK2", "DB-D", "cooktop, second kitchen", 32, 6.0, phase=1)
    c("FN1", "DB-D", "fans, parents, second kitchen, living, dining place, upper", 10, 1.5, True, 3)
    c("FN2", "MSB", "ceiling fans, front and stream side", 10, 1.5, True, 2)
    c("FN3", "DB-S", "ceiling fans, suites", 10, 1.5, True, 3)
    c("EX1", "MSB", "exhaust fans, front and stream side", 10, 1.5, True, 3)
    c("EX2", "DB-S", "exhaust fans, suites side", 10, 1.5, phase=1)
    c("EX3", "DB-D", "exhaust fans and hoods, sea end and upper", 10, 1.5, phase=2)
    c("AC2", "DB-D", "cooling, outdoor unit 2, three phases", 20, 4.0, phase=123)
    c("HW2", "DB-D", "hot water heat pump, back", 16, 2.5, phase=1)
    c("SW1", "DB-P", "sewage pumps, two, with alarm", 16, 2.5, True, 2)
    c("PD1", "DB-P", "pond pump of the stream", 10, 2.5, False, 3)
    c("PD2", "DB-P", "pond pump and drum filter, off without the grid: the air pump keeps the fish", 10, 2.5, phase=1)
    c("PD3", "DB-P", "pond air pump, lamp against algae, sump pump", 10, 2.5, True, 2)
    c("SP1", "DB-P", "swimming pool pump and chlorinator, by day from the panels, quiet at night", 16, 2.5, phase=3)
    c("L31", "DB-P", "light at the trail seat, 12 V by transformer", 10, 1.5, phase=1)
    c("PL1", "DB-P", "pool lights 12 V by transformer, deck and terrace steps", 10, 1.5, phase=1)


# ---------------------------------------------------------------- the rooms, one by one
def laundry():
    r = "Laundry, technical"
    on_wall(PLATES, "Socket", SINGLE("washing machine, over the bench"), "W01", r, "s", P.SPOTS["Washing machine"][0], 1.15, "A", 2200)
    on_wall(PLATES, "Socket", SINGLE("dryer, over the bench"), "W02", r, "s", P.SPOTS["Dryer"][0] + 0.10, 1.15, "A", 900)
    on_wall(PLATES, "Socket", SOCKET(), "P01", r, "s", 5.50, 1.15, "A", 1000)
    # the one chime that is carried to a bedside when the parents, who get up for a call at night, are away: it stands charged beside the linen
    on_wall(
        NET,
        "Chime",
        plate("Chime of the call buttons that can be carried, in its charging cradle", w=0.09, h=0.14, mat="Alarm"),
        "IT1",
        r,
        "e",
        10.15,
        1.20,
        "A",
        2,
    )
    on_wall(PLATES, "Switch", SWITCH(2), "L01", r, "e", 8.70, 1.0, "A")
    for x in (2.8, 4.2, 5.6):
        ceil_light("DLW", "L01", r, x, 9.7, "A")
    light("STRIP", "L01", r, (4.0, 8.60, A + 1.62), "A", (0, 1, 0), 1.6)
    on_wall(NET, "Data", DATA(2), "IT1", r, "n", 2.75, 1.10, "A")
    fan = define("Wall fan 0.40 m, 35 W DC, quiet, for the refuge", [block("body", "Plate", -0.20, 0.20, 0, 0.16, -0.20, 0.20)])
    on_wall(POWER, "Fan", fan, "FN2", r, "n", 4.20, 1.95, "A", 35)


def helper():
    r = "Helper"
    on_wall(PLATES, "Switch", SWITCH(2), "L01", r, "s", 2.82, 1.0, "A")
    on_wall(PLATES, "Socket", SOCKET_USB(), "P01", r, "n", 3.60, 0.70, "A", 100)
    on_wall(PLATES, "Socket", SOCKET(), "P01", r, "s", 4.15, 0.60, "A", 500)  # clear of the access door to the manifold
    wall_light("RD", "L01", r, "n", 3.50, 1.15, "A")
    on_wall(PLATES, "Switch", SWITCH(2), "L01", r, "n", 3.80, 0.95, "A")
    for x, y in ((2.8, 11.7), (4.3, 14.2)):
        ceil_light("DL", "L01", r, x, y, "A")
    wall_light("NIGHT", "N01", r, "e", 13.45, 0.30, "A")
    wall_light("NIGHT", "N01", r, "w", 12.60, 0.30, "A")
    light("NIGHT", "N01", "Helper's bath", (P.W2 - 0.055, 12.30, A + 0.30), "A", (-1, 0, 0))
    r = "Helper's bath"
    point(PLATES, "Switch", SWITCH(2), "L01", r, (P.HELP + 0.055, 13.20, A + 1.0), (1, 0, 0), "A")
    on_wall(PLATES, "Socket", SOCKET(), "P01", r, "e", 13.15, 1.30, "A", 1000)
    ceil_light("DLW", "L01", r, 5.7, 12.2, "A")
    mirror_light(r, "L01", "the helper", "A")


def reception():
    r = "Reception"
    for side, s, h in (("w", 10.25, 0.60), ("s", 9.15, 0.60)):  # at the two ends of the sofa
        on_wall(PLATES, "Socket", SOCKET(), "P02", r, side, s, h, "A", 200)
    on_wall(PLATES, "Switch", SWITCH(3), "L01", r, "s", 12.0, 1.0, "A")
    for x, y in ((7.5, 11.0), (11.2, 13.8)):
        ceil_light("DL", "L01", r, x, y, "A")
    for y, long in ((10.70, 1.3), (13.57, 2.1)):  # by day the ceiling is the lamp; the ledge ends before the cooling unit
        light("COVE", "L01", r, (face(r, "w", y)[0][0], y, A + 2.30), "A", length=long, turn=1)
    (cx, cy), nrm = face(r, "s", 9.3)
    light("COVE", "L01", r, (cx, cy, A + 2.62), "A", nrm, 4.6)
    r = "Entrance"
    on_wall(PLATES, "Switch", SWITCH(4), "L01", r, "s", 14.66, 1.0, "A")  # the latch side of the side door
    on_wall(
        PLATES,
        "Switch",
        plate("All out, one button: every light but the night lights and steps", w=0.076, h=0.116, extra=(0.0,), mat="Bronze"),
        "L01",
        r,
        "s",
        14.50,
        1.0,
        "A",
    )
    on_wall(NET, "Intercom", plate("Intercom screen with door release", w=0.18, h=0.13, mat="Dark metal"), "IT1", r, "e", 11.55, 1.40, "A", 8)
    on_wall(PLATES, "Socket", SOCKET(), "P02", r, "e", 11.65, 0.60, "A", 1200)
    ceil_light("DLK", "L01", r, 13.6, 10.9, "A")
    ceil_light("DLK", "L01", r, 13.6, 13.2, "A")
    cupboard()


def cupboard():
    """The network rack in the only cool, dry, central place (request R7)"""
    cab = define(
        "Communications cupboard, hoop pine, louvred doors",
        [
            block("side l", "Timber light", 0, 0.02, 0, 0.40, 0, 2.10),
            block("side r", "Timber light", 0.98, 1.0, 0, 0.40, 0, 2.10),
            block("top", "Timber light", 0.02, 0.98, 0, 0.40, 2.08, 2.10),
            *[block(f"door slat {k}", "Timber light", 0.02, 0.98, 0.0, 0.02, 0.05 + 0.08 * k, 0.11 + 0.08 * k) for k in range(25)],
            block("rack 12U", "Board steel", 0.20, 0.80, 0.06, 0.40, 0.90, 1.45),
            block("patch panel", "Dark metal", 0.25, 0.75, 0.05, 0.06, 1.30, 1.38),
            block("switch PoE", "Dark metal", 0.25, 0.75, 0.05, 0.06, 1.18, 1.23),
            block("recorder", "Dark metal", 0.25, 0.75, 0.05, 0.06, 1.05, 1.12),
            block("small battery", "Battery case", 0.25, 0.75, 0.08, 0.38, 0.92, 1.01),
        ],
    )
    place("Dry", "Communications cupboard", NET, cab, frame_to((13.55, 14.40, A), (1, 0, 0), (0, 1, 0)))
    solids.box("Dry", "Casing of the data lines to the ceiling, painted as the wall", NET, "White", 13.95, 14.20, 14.52, 14.68, 1.45, ceiling("Entrance", 14.0))
    BOARDS["RACK"] = (14.05, 14.6, A + 1.34)


def guests():
    r = "Guests"
    on_wall(PLATES, "Switch", SWITCH(2), "L02", r, "n", 13.66, 1.0, "E")
    on_wall(PLATES, "Switch", SWITCH(1), "L02", "Hall of the guests", "e", 18.90, 1.0, "E")  # before the door, not behind its open leaf
    wall_light("NIGHT", "N01", "Hall of the guests", "e", 19.60, 0.30, "E")
    for s in (12.40, 14.34):  # beside the head of the bed, clear of it
        on_wall(PLATES, "Socket", SOCKET_USB(), "P03", r, "s", s, 0.70, "E", 60)
        wall_light("RD", "L02", r, "s", s + (0.06 if s < 13 else 0.11), 1.15, "E")
    on_wall(PLATES, "Switch", SWITCH(2), "L02", r, "s", 14.62, 0.95, "E")
    on_wall(PLATES, "Socket", SOCKET(), "P03", r, "e", 18.45, 0.45, "E", 250)
    for x, y in ((11.6, 17.7), (14.2, 15.6)):
        ceil_light("DL", "L02", r, x, y, "E")
    wall_light("WALL", "L02", "Hall of the guests", "e", 18.90, 2.0, "E")  # above its own switch, before the door that opens along this wall
    wall_light("NIGHT", "N01", r, "n", 13.45, 0.30, "E")
    r = "Guests' bath"
    point(PLATES, "Switch", SWITCH(2), "L02", r, (P.BATH + 0.055, 18.68, M + 1.0), (1, 0, 0), "E")
    on_wall(PLATES, "Socket", SOCKET(), "P03", r, "s", 13.45, 1.30, "E", 1000)
    ceil_light("DLW", "L02", r, 11.5, 19.2, "E")
    mirror_light(r, "L02", "the guests", "E")


def grandparents():
    r = "Grandparents"
    on_wall(PLATES, "Switch", SWITCH(3), "L02", r, "n", 14.08, 1.0, "E")  # at the door and at the pillow
    on_wall(PLATES, "Switch", SWITCH(3), "L02", r, "n", 11.30, 0.95, "E")
    on_wall(PLATES, "Switch", SWITCH(2), "L02", r, "s", 13.65, 1.0, "E")
    for s, t in ((11.52, 11.78), (14.08, 13.80)):
        on_wall(PLATES, "Socket", SOCKET_USB(), "P04", r, "n", s, 0.70, "E", 100)
        wall_light("RD", "L02", r, "n", t, 1.15, "E")
    on_wall(NET, "Call", plate("Call button, large, lit ring", w=0.09, h=0.09, extra=(0.0,), mat="Red mark"), "IT1", r, "n", 11.52, 0.88, "E", 1)
    on_wall(
        NET, "Call", plate("Call button, large, lit ring", w=0.09, h=0.09, extra=(0.0,), mat="Red mark"), "IT1", r, "n", 13.50, 1.15, "E", 1
    )  # over the bed head
    on_wall(PLATES, "Socket", SOCKET(), "P04", r, "e", 24.45, 0.60, "E", 250)
    # who hears badly sleeps through a sounder: the alarms also flash and shake the bed
    on_wall(NET, "Chime", plate("Flashing light and bed shaker of the smoke alarms", w=0.09, h=0.12, mat="Alarm"), "IT1", r, "n", 11.30, 1.60, "E", 2)
    on_wall(NET, "Intercom", plate("Intercom handset, large keys", w=0.10, h=0.18, mat="Dark metal"), "IT1", r, "e", 24.40, 1.20, "E", 3)
    for x, y in ((11.6, 27.8), (14.2, 25.1)):
        ceil_light("DL", "L02", r, x, y, "E")
    light(
        "COVE", "L02", r, (12.9, 28.50, M + 2.45), "E", (0, -1, 0), 2.0, feed=(13.75, 28.50, M + 2.45)
    )  # over the bed head: the wall opposite is all cupboard
    for side, s in (("e", 24.60), ("e", 28.30)):
        wall_light("NIGHT", "N01", r, side, s, 0.30, "E")
    # the lobby between the bed and the bath
    r = "Hall of the grandparents"
    on_wall(PLATES, "Switch", SWITCH(1), "L02", r, "e", 22.78, 1.0, "E")
    point(LIGHT, "Sensor", SENSOR(), "N01", r, (P.BATH + 0.055, 23.95, M + 0.45), (1, 0, 0), "E")
    light("WALL", "L02", r, (P.BATH + 0.055, 24.05, M + 2.0), "E", (1, 0, 0))
    for y in (22.0, 24.05):
        wall_light("NIGHT", "N01", r, "e", y, 0.30, "E")
    r = "Grandparents' bath"
    point(PLATES, "Switch", SWITCH(3), "L02", r, (P.BATH + 0.055, 21.87, M + 1.0), (1, 0, 0), "E")
    point(PLATES, "Socket", SINGLE("bidet seat, IP44"), "P04", r, (P.BATH - 0.055, 23.98, M + 0.45), (-1, 0, 0), "E", 800)
    # help is called by a cord that hangs before the sitter on the open side, past the rail that folds down: the hand finds it without turning, and
    # its end is within reach of somebody who lies on the floor there. A button on the wall behind would be neither
    under = ceiling(r, 23.45)
    low = under - (M + 0.10)
    pull = define(
        "Call pull cord from the ceiling before the toilet seat, its ring low enough to reach from the floor",
        [block("body", "Alarm", -0.04, 0.04, -0.04, 0.04, -0.03, 0.0), block("cord", "Red mark", -0.003, 0.003, -0.003, 0.003, -low, -0.03)]
        + [block("ring", "Red mark", -0.025, 0.025, -0.004, 0.004, -low, -low + 0.05)],
    )
    point(NET, "Call", pull, "IT1", r, (13.05, 23.45, under), (0, 0, 1), "E", 1)
    cord_ = define(
        "Call pull cord at the wall of the shower, reaches to 0.30 m above the floor",
        [block("body", "Alarm", -0.03, 0.03, 0.01, 0.04, -0.03, 0.03), block("cord", "Red mark", -0.003, 0.003, 0.022, 0.028, -0.90, -0.03)],  # on the tiles
    )
    on_wall(PLATES, "Socket", SOCKET(), "P04", r, "s", 12.75, 1.20, "E", 1000)  # shaver and toothbrush by the basin, beyond the reach of the shower
    on_wall(NET, "Call", cord_, "IT1", r, "w", 23.35, 1.20, "E", 1)  # inside the shower, away from the rose
    ceil_light("DLW", "L02", r, 11.6, 23.4, "E")
    ceil_light("DLW", "L02", r, 12.9, 22.6, "E")
    mirror_light(r, "L02", "the grandparents, for who sits", "E")
    point(LIGHT, "Light", lamp("NIGHT")[0], "N01", r, (P.BATH - 0.055, 23.6, M + 0.30), (-1, 0, 0), "E", 1)


def closed_way():
    r = "Closed way"
    face_ = lambda y: 5.505 if y > 26.7 else P.W1 + 0.055  # the face of its wall, which steps beside the parents
    for y, fl in ((16.75, M), (18.9, M), (26.4, M), (28.5, D), (31.3, D)):
        light("WALL", "L11", r, (face_(y), y, fl + 2.0), "S" if y < P.WEST2 else "D2", (1, 0, 0))
    for y, fl in ((15.5, M), (19.2, M), (22.3, M), (25.8, M), (26.9, -0.95), (28.6, D), (31.2, D)):
        point(LIGHT, "Light", lamp("NIGHT")[0], "N11", r, (face_(y), y, fl + 0.30), (1, 0, 0), "S" if y < P.WEST2 else "D2", 1)
    for y, fl in ((16.95, M), (21.95, M), (31.20, D)):
        point(PLATES, "Switch", SWITCH(2), "L11", r, (face_(y), y, fl + 1.0), (1, 0, 0), "S" if y < P.WEST2 else "D2")
    on_wall(PLATES, "Socket", SOCKET(), "P13", r, "w", 19.25, 0.60, "S", 1200, floor=M)


def suite(n, use):
    r = f"Suite {n}"
    c = f"P1{n}"
    head = "s" if n == 1 else "n"  # the wall behind the head of the bed
    if n == 1:
        on_wall(PLATES, "Switch", SWITCH(2), "L11", r, "e", 17.10, 1.0, "S")
        # beside the latch of the door to the bath. In the apartment the two plates of this door stand one above the other, so that the sink
        # of its small kitchen is 0.5 m and more from both
        on_wall(PLATES, "Switch", SWITCH(2), "L11", r, "n", 3.34, 0.97 if use == "family" else 1.0, "S")
        sock = [
            (
                "s",
                2.62 if use == "work" else 2.25,
                1.00 if use == "work" else 0.30,
                200,
            ),  # by the window: over the outer end of the desk, where an arm gets to it, else low in the corner
            ("e", 18.60, 1.15, 1000),
        ]
        data = []  # a desk or a screen there is a matter of how the wing is furnished: see as_furnished
        lights = ((2.9, 18.4), (4.6, 15.8))
    else:
        on_wall(PLATES, "Switch", SWITCH(2), "L11", r, "e", 22.45, 1.0, "S")
        sock = [("e", 25.4, 0.60, 200)]  # no desk in this room, however the wing is furnished
        data = []
        lights = ((2.9, 25.8), (4.7, 22.9))
    for side, s, h, w in sock:
        on_wall(PLATES, "Socket", SOCKET(), c, r, side, s, h, "S", w)
    for s, t in (
        ((2.90, 3.25), (5.14, 4.60)) if n == 1 else ((2.72, 3.20), (4.68, 4.20))
    ):  # a socket beside each side of the bed, a reading light over each pillow
        on_wall(PLATES, "Socket", SOCKET_USB(), c, r, head, s, 0.70, "S", 100)
        wall_light("RD", "L11", r, head, t, 1.15, "S")
    for side, s, h in data:
        on_wall(NET, "Data", DATA(2), "IT1", r, side, s, h, "S")
    on_wall(PLATES, "Switch", SWITCH(3), "L11", r, head, 4.95, 1.0, "S")  # within reach of the pillow
    for x, y in lights:
        ceil_light("DL", "L11", r, x, y, "S")


def small_baths(use):
    for r, sw, shav, mir, lights in (
        ("Bath 1", ((3.42, P.ROOMS["Suite 1"][3] - 0.055), (0, -1, 0)), ("e", 20.50), ("e", 19.96), ((2.6, 21.3),)),
        ("Bath 2", ((4.34, P.ROOMS["Suite 2"][2] + 0.055), (0, 1, 0)), ("w", 21.02), ("w", 21.55), ((4.9, 20.0),)),
    ):
        (x, y), nrm = sw
        if use == "family" and r == "Bath 1":  # above the plate of suite 1: see suite()
            point(PLATES, "Switch", SWITCH(2), "L11", r, (3.34, y, M + 1.09), nrm, "S")
        else:
            point(PLATES, "Switch", SWITCH(2), "L11", r, (x, y, M + 1.0), nrm, "S")
        on_wall(PLATES, "Socket", SOCKET(), "P11" if r == "Bath 1" else "P12", r, *shav, 1.30, "S", 1000)
        mirror_light(r, "L11", r.replace("Bath", "bath"), "S")
        for x, y in lights:
            ceil_light("DLW", "L11", r, x, y, "S")
        wall_light("NIGHT", "N11", r, shav[0], 21.40 if r == "Bath 1" else 21.8, 0.30, "S")


def parents():
    r = "Parents"
    on_wall(PLATES, "Switch", SWITCH(2), "L21", r, "e", 35.22, 1.0, "D2")
    for s, t, sw in ((2.62, 2.40, 2.62), (4.92, 4.90, 4.68)):  # the switch towards the bed, the lamp beside it: both sides alike
        on_wall(PLATES, "Socket", SOCKET_USB(), "P21", r, "s", s, 0.70, "D2", 100)
        wall_light("RD", "L21", r, "s", t, 1.15, "D2")
        on_wall(PLATES, "Switch", SWITCH(3), "L21", r, "s", sw, 1.12, "D2")  # both sides of the bed at one height
    on_wall(PLATES, "Socket", SOCKET(), "P21", r, "w", 38.6, 0.60, "D2", 1200)  # by the doors to the sea
    on_wall(NET, "Chime", plate("Chime of the call buttons, with light", w=0.09, h=0.12, mat="Alarm"), "IT1", r, "e", 35.55, 1.50, "D2", 2)
    for x, y in ((2.8, 38.5), (5.8, 36.1)):
        ceil_light("DLK", "L21", r, x, y, "D2")
    for side, s in (("e", 36.0), ("s", 5.30), ("w", 35.45)):
        wall_light("NIGHT", "N21", r, side, s, 0.30, "D2")
    r = "Parents' bath, dressing"
    on_wall(PLATES, "Switch", SWITCH(2), "L21", r, "e", 34.0, 1.0, "D2")  # beside the sliding door
    on_wall(
        PLATES, "Socket", SOCKET(), "P21", r, "s", 5.18, 0.98, "D2", 1000
    )  # for a toothbrush: under the mirror, beside and above the basin, far from the shower
    # the heated rail's own outlet, below it on its wall, at the end farthest from the shower: 1.3 m from the pane
    on_wall(PLATES, "Socket", SINGLE("towel rail with timer"), "P21", r, "w", 34.15, 0.70, "D2", 80)
    ceil_light("DLW", "L21", r, 2.7, 32.3, "D2")
    ceil_light("DL", "L21", r, 3.7, 34.0, "D2")
    mirror_light(r, "L21", "the parents", "D2")
    for side, s in (("e", 34.20), ("w", 33.30)):
        wall_light("NIGHT", "N21", r, side, s, 0.30, "D2")
    r = "Way of the parents"
    on_wall(PLATES, "Switch", SWITCH(1), "L21", r, "e", 32.00, 1.0, "D2")  # beside the latch of its door
    wall_light("WALL", "L21", r, "e", 33.40, 2.00, "D2")
    for s in (32.40, 34.60):
        wall_light("NIGHT", "N21", r, "e", s, 0.30, "D2")


def second_kitchen():
    r = "Second kitchen"
    on_wall(PLATES, "Switch", SWITCH(3), "L21", r, "e", 29.77, 1.0, "D2")  # the third key is the speed of the fan
    on_wall(PLATES, "Switch", SWITCH(1), "L21", r, "n", 3.03, 1.0, "D2")  # beside the latch of the door to the side way
    hob, sink, fridge = (P.SPOTS[f"{what} of the second kitchen"] for what in ("Hob", "Sink", "Fridge"))
    for s in (2.45, hob[0] + 0.65):  # over the bench on both sides of the hob, a hand and more away from it; the wall of the hob has a window and a door
        on_wall(PLATES, "Socket", SOCKET(), "P22", r, "s", s, 1.15, "D2", 1500)
    on_wall(PLATES, "Socket", SINGLE("dishwasher, in the cupboard of the sink"), "DW2", r, "w", sink[1] + 0.25, 0.45, "D2", 2000)
    on_wall(
        PLATES, "Isolator", ISOLATOR("cooktop, second kitchen"), "CK2", r, "s", 2.62, 1.40, "D2", 5500
    )  # beside the hob, never over it; at 2.22, deep in the corner, no arm got there
    on_wall(PLATES, "Socket", SINGLE("fridge"), "F02", r, "s", fridge[0], 1.95, "D2", 150)
    on_wall(PLATES, "Socket", SINGLE("rangehood, over the window"), "EX3", r, "w", hob[1], 2.50, "D2", 150)
    for y in (27.4, 29.1):
        ceil_light("DLK", "L21", r, 3.1, y, "D2")
    wall_light("STRIP", "L21", r, "s", 3.45, 1.55, "D2")
    ceil_light("DLK", "L21", r, 2.7, 28.3, "D2")
    r = "WC"
    on_wall(PLATES, "Switch", SWITCH(2), "L21", r, "s", 3.10, 1.0, "D2")
    on_wall(PLATES, "Switch", SWITCH(2), "L21", r, "e", 31.06, 1.0, "D2")
    ceil_light("DLW", "L21", r, 3.5, 30.6, "D2")
    wall_light("NIGHT", "N21", r, "s", 4.9, 0.30, "D2")
    mirror_light(r, "L21", "the WC", "D2")


def kitchen():
    r = "Kitchen"
    hob, sink, washer, fridge, oven = (P.SPOTS[f"{what} of the kitchen"] for what in ("Hob", "Sink", "Dishwasher", "Fridge", "Oven"))
    for s in (6.92, sink[0] - 0.64):  # between hob and sink, half a metre from the water, clear of the fly screen's winder
        on_wall(PLATES, "Socket", SOCKET(), "P23", r, "s", s, 1.15 if s < 8.3 else 1.00, "K", 1500)  # under the sill of the long window
    on_wall(PLATES, "Socket", SOCKET(), "P23", r, "e", 30.20, 1.15, "K", 800)
    on_wall(PLATES, "Socket", SOCKET(), "P23", r, "s", 10.41, 1.02, "K", 800)  # under the sill, past the end of the lit shelf
    on_wall(PLATES, "Isolator", ISOLATOR("cooktop"), "CK1", r, "s", hob[0] + 0.68, 1.35, "K", 7400)
    on_wall(PLATES, "Socket", SINGLE("dishwasher, in the cupboard of the sink"), "DW1", r, "s", sink[0] + 0.20, 0.45, "K", 2200)
    on_wall(PLATES, "Socket", SINGLE("rangehood, over the hood"), "EX3", r, "s", hob[0], 2.25, "K", 200)
    on_wall(PLATES, "Socket", SINGLE("fridge, in the tall cupboard"), "F01", r, "w", fridge[1], 2.28, "K", 200)
    on_wall(PLATES, "Socket", SINGLE("oven, in the tall cupboard"), "OV1", r, "w", oven[1], 0.45, "K", 3600)
    on_wall(PLATES, "Isolator", ISOLATOR("oven"), "OV1", r, "w", 29.95, 1.35, "K")
    on_wall(PLATES, "Switch", SWITCH(4), "L22", r, "w", 30.26, 1.15, "K")
    on_wall(NET, "Chime", plate("Chime of the call buttons, with light", w=0.09, h=0.12, mat="Alarm"), "IT1", r, "w", 30.26, 1.55, "K", 2)
    on_wall(NET, "Intercom", plate("Intercom handset", w=0.10, h=0.18, mat="Dark metal"), "IT1", r, "w", 29.95, 1.65, "K", 3)
    for x, y in ((7.0, 30.2), (8.7, 30.1), (10.1, 30.1)):
        ceil_light("DLK", "L22", r, x, y, "K")
    for x in (8.65, 9.55):
        light("PD", "L22", r, (x, 31.8, D + 2.05), "K", feed=(x, 31.8, 1.40))
        cord(f"pendant over the island {x}", (x, 31.8, D + 2.05), 1.40)
    mid = (sink[0] + washer[0]) / 2
    for a, b in ((mid - 0.75, sink[0] - 0.07), (sink[0] + 0.07, mid + 0.75)):  # one on each side of the tap
        light("STRIP", "L22", r, ((a + b) / 2, 29.709, D + 1.04), "K", (0, 1, 0), round(b - a, 2), feed=((a + b) / 2, 29.70, D + 1.04))
    light("COVE", "L22", r, (8.61, 29.70, D + 2.43), "K", (0, 1, 0), 3.77)  # by day: the ceiling is the lamp
    light("COVE", "L22", r, (face(r, "w", 31.9)[0][0], 31.9, D + 2.42), "K", length=3.3, turn=1)  # ends before the cooling unit


def living():
    r = "Living"
    for side, s, h, w in (
        ("w", 34.55, 0.60, 300),
        ("w", 37.35, 0.60, 300),
        ("n", 10.45, 0.60, 200),
    ):
        on_wall(PLATES, "Socket", SOCKET(), "P25", r, side, s, h, "K", w)
    on_wall(PLATES, "Switch", SWITCH(3), "L22", r, "w", 33.75, 1.0, "K")
    on_wall(PLATES, "Switch", SWITCH(3), "L22", r, "n", 10.72, 1.0, "K")  # beside the glass door, past where its curtain hangs
    for x, y in ((10.3, 34.2), (7.3, 36.3), (10.3, 38.8)):
        ceil_light("DLK", "L22", r, x, y, "K")
    light("COVE", "L22", r, (face(r, "w", 35.6)[0][0], 35.6, D + 2.42), "K", length=2.0, turn=1)


def dining():
    r = "Dining, half outside"
    ip = ", IP56, lid"
    gx, gy = P.SPOTS["Grill of the cooking place outside"]
    point(PLATES, "Socket", SOCKET(ip), "P26", r, (gx, gy + 0.30, D + 0.70), (0, 1, 0), "CO", 2300)  # on the end of the bench unit, a metre from the bowl
    for side, (x0, x1, y0, y1) in enumerate(((-0.015, 0.015, -0.060, -0.056), (-0.015, -0.011, -0.056, -0.016), (0.011, 0.015, -0.056, -0.016)), 1):
        ring = [(gx + u, gy + 0.30 + v, D + 0.116) for u, v in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        solids.prism("Dry", f"Casing of the cable inside the outdoor bench, side {side}", PLATES, "Dark metal", ring, (0, 0, 0.62))
    for side, s, h, w in (("w", 36.50, 0.70, 200),):
        (x, y), n = ((11.05, s), (1, 0, 0)) if side == "w" else ((s, 30.30), (0, 1, 0))
        point(PLATES, "Socket", SOCKET(ip), "P26", r, (x, y, D + h), n, "N", w)
    point(
        PLATES,
        "Switch",
        plate("Switch plate IP56, 4 gang", w=0.116, h=0.12, extra=(-0.036, -0.012, 0.012, 0.036)),
        "L23",
        r,
        (11.05, 33.45, D + 1.0),
        (1, 0, 0),
        "N",
    )
    for y in (34.3, 35.4):
        light("PDT", "L23", r, (P.TABLE[0], y, D + 1.75), "N", feed=(P.TABLE[0], y, roof_z(P.TABLE[0], y) - BAY))
        cord(f"pendant over the long table {y}", (P.TABLE[0], y, D + 1.75), roof_z(P.TABLE[0], y) - 0.202)
    for y in (33.35, 36.55):
        light("WALL", "L23", r, (11.05, y, D + 1.95), "N", (1, 0, 0))
    light("WALL", "L23", r, (13.00, 30.30, D + 1.95), "N", (0, 1, 0))
    r = "WC at the dining place"
    point(PLATES, "Switch", SWITCH(1), "L23", r, (13.50, 28.98, D + 1.30), (-1, 0, 0), "WD")  # above the wet zone over its basin
    point(
        PLATES, "Switch", SWITCH(2), "L23", "Lobby at the dining place", (face("Lobby at the dining place", "e", 29.9)[0][0], 29.90, D + 1.0), (-1, 0, 0), "N"
    )
    point(LIGHT, "Sensor", SENSOR(), "L23", r, (13.50, 28.9, D + 2.2), (-1, 0, 0), "WD")
    mirror_light(r, "L23", "the WC at the dining place", "WD")
    ceil_light("DLW", "L23", r, 12.4, 29.4, "WD")


def upper(use):
    r = "Upper room"
    # the bed of a child is narrower than the sofa bed: its lights and sockets stand beside it, clear of its head board
    beside, lit = ((32.80, 34.85), (32.80, 34.83)) if use == "family" else ((33.15, 35.65), (33.05, 35.75))
    # one by the head of the sofa bed; the desk has its own in the floor. The family's second one: see second_sleeper
    on_wall(PLATES, "Socket", SOCKET(), "P27", r, "w", beside[0], 0.60, "U", 100)
    # the long desk stands free beside the sea glass: its power and data come up through the floor under it, so no lead crosses the way of a chair.
    # Both outlets lie between the two places and at the far side of the top, where no foot and no chair leg comes
    point(PLATES, "Socket", floor_box("double socket 10A, switched, safety shutters"), "P27", r, (9.43, 35.85, U), (0, 0, 1), "K", 400)
    point(NET, "Data", floor_box("data outlet Cat6A, 2 ports"), "IT1", r, (9.43, 36.15, U), (0, 0, 1), "K")  # both from under the floor
    for s in lit:
        wall_light("RD", "L24", r, "w", s, 1.15, "U")
    on_wall(PLATES, "Switch", SWITCH(3), "L24", r, "w", 31.70, 1.0, "U")
    on_wall(PLATES, "Switch", SWITCH(2), "L24", r, "n", 10.35, 1.0, "U")
    for x, y in ((7.4, 37.0), (10.2, 32.4)):
        ceil_light("DL", "L24", r, x, y, "U")
    for y, long, side in ((33.05, 2.0, 1), (36.45, 2.0, 1), (34.7, 3.6, -1)):  # by day the ceiling is the lamp; clear of the cooling unit
        x = face(r, "w" if side > 0 else "e", y)[0][0]
        light("COVE", "L24", r, (x + side * P.LINED, y, U + 2.56), "U", length=long, turn=side)  # its ledge is fixed on the lining
    r = "Upper hall"
    on_wall(PLATES, "Switch", SWITCH(1), "L24", r, "e", 30.30, 1.0, "U")
    on_wall(PLATES, "Socket", SOCKET(), "P27", r, "w", 30.5, 0.60, "U", 1200)
    ceil_light("DL", "L24", r, 7.6, 30.5, "U")
    wall_light("NIGHT", "N21", r, "w", 30.0, 0.30, "U")
    wall_light("NIGHT", "N21", "Upper room", "w", 32.50, 0.30, "U")  # clear of the bedside table where a bed stands here
    r = "Upper bath"
    # beside the basin on the side wall, above the light switch: 1.2 m from the grate of the shower, which no place of the wall behind the
    # basin is, on the latch side of the door and beside the lamp of the mirror, not under it
    on_wall(PLATES, "Socket", SOCKET(), "P27", r, "w", 30.30, 1.30, "U", 1000)
    point(PLATES, "Switch", SWITCH(2), "L24", r, (P.HALL + 0.055, 30.30, U + 1.0), (1, 0, 0), "U")
    ceil_light("DLW", "L24", r, 9.6, 30.9, "U")
    mirror_light(r, "L24", "the upper bath", "U")
    wall_light("NIGHT", "N21", r, "n", 9.1, 0.30, "U")
    r = "Balcony"
    point(LIGHT, "Light", lamp("WALL")[0], "L24", r, (7.0, 37.97, U + 1.9), (0, 1, 0), "U", 5)


def rail_posts():
    """(x, y) of the posts of the hand rail beside the ramps, from the street down"""
    posts = [extent_of(p) for p in solids.parts if re.match(r"Hand rail beside the ramps, post \d+$", p["name"])]
    return sorted((((b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2) for b in posts), key=lambda q: q[1])


def up_the_post(p, post):
    """The cable rises inside the hollow post, thin, and runs on in the channel of the rail"""
    p["at"] = (post[0], post[1], p["at"][2])
    THIN.add((round(post[0], 3), round(post[1], 3)))


def on_post(p, x):
    """The cable runs down the face of the post, thin: no timber is drilled along its grain"""
    p.update(at=(x, p["at"][1], p["at"][2]), normal=(0, 0, 1))
    THIN.add((round(x, 3), round(p["at"][1], 3)))


def outside():
    r = "Gate and street"
    for y, z in ((1.7, 0.06), (3.5, 0.11), (5.45, 0.17), (7.1, 0.20)):
        x = 14.40 if y < 2 else 14.37  # on the face of the pier, the others on their own posts
        light("STEP", "L03", r, (x, y, z + 0.36), "F", (-1, 0, 0), feed=(x + 0.05, y, z + 0.36))  # through the pier or its post
        if y > 2:  # beside the way no wall stands: the lamp has its own low post of 316, the cable inside, on the way side of the fence
            solids.box("Dry", f"Post of the step light at {y}", LIGHT, "Dark metal", x, x + 0.04, y - 0.02, y + 0.02, z - 0.2, z + 0.42)
            POINTS[-1].update(at=(x + 0.02, y, z + 0.36), normal=(0, 0, 1))
            THIN.add((round(x + 0.02, 3), round(y, 3)))
    point(LIGHT, "Light", lamp("WALL")[0], "L03", r, (P.ARRIVE + 1.10, 0.55, 1.75), (0, -1, 0), "F", 5)
    point(
        NET,
        "Camera",
        define("Bell with a camera, wired to the rack, 316 face, IP66", [block("body", "Dark metal", -0.02, 0.02, 0, 0.004, -0.02, 0.02)]),
        "IT1",
        r,
        (extent("Bell with a camera")[0][0] + 0.05, extent("Bell with a camera")[1][1], 1.45),
        (0, -1, 0),
        "F",
        6,
    )
    point(
        POWER,
        "Motor",
        define("Gate motor, sliding, soft stop, manual release, battery", [block("body", "Dark metal", -0.09, 0.09, 0, 0.12, 0, 0.30)]),
        "GT1",
        r,
        (7.322, 0.94, 0.06),
        (0, 1, 0),
        "F",
        200,
    )
    point(
        NET,
        "Camera",
        define(
            "Camera, small, looks at the car gate only, mask on the street, 316 housing, IP67", [block("body", "Dark metal", -0.05, 0.05, 0, 0.09, -0.04, 0.04)]
        ),
        "IT1",
        r,
        (8.3, 0.55, 1.75),
        (0, -1, 0),  # on the street face of the wall: it sees who waits
        "F",
        8,
    )
    light("WALL", "L03", "Porch", (14.55, 9.955 - 0.11, A + 2.0), "A", (0, -1, 0))
    # cars
    r = "Cars"
    light("WALL", "L03", r, (3.55, 6.40, 2.05), "F", (0, -1, 0))
    # on the side of the post: its cable runs up the same face under a cover strip, so nothing is bored into what carries the porch
    light("WALL", "L03", r, (7.73, 6.245, 2.05), "F", (1, 0, 0))
    POINTS[-1].update(at=(7.718, 6.245, 2.05), normal=(0, 0, 1))
    THIN.add((7.718, 6.245))
    for side, (x0, x1, y0, y1) in enumerate(((7.726, 7.730, 6.225, 6.265), (7.670, 7.726, 6.225, 6.231), (7.670, 7.726, 6.259, 6.265)), 1):
        ring = [(x0, y0, 0.05), (x1, y0, 0.05), (x1, y1, 0.05), (x0, y1, 0.05)]
        solids.prism("Dry", f"Cover strip of the car port cable, side {side}", PLATES, "Timber", ring, (0, 0, 2.15))
    charger = define("Car charger 7 kW, tethered, load managed, small, matte dark", [block("body", "Dark metal", -0.09, 0.09, 0, 0.09, -0.15, 0.15)])
    for x, cir in ((2.30, "EV1"), (4.05, "EV2")):  # on the wall of the room for the machines, ahead of the cars: the gate slides clear of them
        point(POWER, "Charger", charger, cir, r, (x, 6.40, 1.05), (0, -1, 0), "F", 7000)
    light("WALL", "L03", "Drying place", (4.45, 6.82, 2.05), "F", (1, 0, 0))
    # the way along the ramps: a strip hidden under the hand rail in every other bay, so the floor is seen and the water stays dark
    posts = rail_posts()
    bays = [(a, b) for a, b in zip(posts, posts[1:]) if b[1] - a[1] < 1.7]  # not across the gap where the bridge leaves
    for a, b in bays[::2]:
        y0, y1 = a[1] + 0.04, b[1] - 0.04
        ym = (y0 + y1) / 2
        light(
            "RAIL",
            "N01",
            "Way along the water",
            (a[0], ym, P.gallery(ym) + 0.855),
            "GL",
            length=round(y1 - y0, 2),
            slope=(P.gallery(y1) - P.gallery(y0)) / (y1 - y0),
        )
        up_the_post(POINTS[-1], a)
    for px, py in P.POSTS:  # beside the dining place the lamps sit low on the posts of the roof
        if abs(px - P.WATER_X) < 0.09 and P.RAMPS[3] < py < 39.5:
            point(LIGHT, "Light", lamp("NIGHT", flux=(35, 1))[0], "N01", "Way along the water", (px - 0.07, py, D + 0.35), (-1, 0, 0), "GL", 1)
            on_post(POINTS[-1], 16.214)  # the cable beside the steel core of the post, not in it
    for y in (25.0, 30.50):  # on a post of the hand rail: somebody who comes is seen
        post = min(rail_posts(), key=lambda q: abs(q[1] - y))
        point(LIGHT, "Sensor", SENSOR(), "N01", "Way along the water", (post[0] - 0.012, post[1], P.gallery(post[1]) + 0.70), (-1, 0, 0), "GL")
        up_the_post(POINTS[-1], post)
    for part in [p for p in solids.parts if p["name"].startswith("Bridge, rail ")][:1]:
        n = len(part["outline"]) // 2
        under = sorted(part["outline"][n:])  # the lower edge of the hand rail of the bridge
        post = min((extent_of(p) for p in solids.parts if p["name"].startswith("Bridge, post ")), key=lambda b: (b[0][1], b[0][0]))
        face_y = post[1][1] + 0.007  # the inner face of its posts
        for k, (a, b) in enumerate(list(zip(under, under[1:]))[1::2]):
            mid = [(a[i] + b[i]) / 2 for i in range(3)]
            mid[1] += 0.0701  # on the inner face of the slim rail
            mid[2] += 0.012
            comp, lm, watt = lamp("RAIL", b[0] - a[0])
            pid = num("Light")
            place("Dry", f"Light {pid} [N01] Way over the bridge", LIGHT, comp, frame_to(tuple(mid), (1, 0, (b[2] - a[2]) / (b[0] - a[0])), (0, 1, 0)))
            x = (post[0][0] + post[1][0]) / 2
            POINTS.append(
                dict(
                    kind="Light",
                    id=pid,
                    circuit="N01",
                    room="Way over the bridge",
                    at=(x, face_y, a[2] - 0.006),
                    zone="GL",
                    watts=watt,
                    tag=LIGHT,
                    cable=k == 0,  # one cable up the first post; the strips pass it on in their channel
                    normal=(0, 0, 1),
                )
            )
            if k == 0:
                THIN.add((round(x, 3), round(face_y, 3)))
    x0, x1, y0, steps, going = P.STAIR
    for k in range(1, steps, 2):  # a strip hidden under every second tread lights the one below
        z = P.COURT + P.PAVED + (k + 1) * (P.U - P.COURT - P.PAVED) / (steps + 1) - 0.042
        light(
            "RAIL",
            "N21",
            "Stair to the upper room",
            ((x0 + x1) / 2, y0 + going * k + 0.03, z),
            "ST",
            (0, 1, 0),
            x1 - x0 - 0.24,
        )
    # glass doors on both sides of one short pier, and the downpipe boxed cornerwise before its post. The switch and the eye above it sit on the strip
    # of the pier that the box leaves free, on the side of who comes to the stair, before the first step
    for kind, comp, circuit, h in (("Switch", SWITCH(1), "L24", 1.10), ("Sensor", SENSOR(), "N21", 1.45)):
        z = P.COURT + P.PAVED + h
        point(PLATES if kind == "Switch" else LIGHT, kind, comp, circuit, "Stair to the upper room", (P.W2 + 0.055, 24.455, z), (1, 0, 0), "ST")
    light(
        "RAIL",
        "N01",
        "Way along the water",
        (15.6, 8.50, extent("Beam in front")[0][2]),
        "G",
        (0, 1, 0),
        1.2,
        feed=(16.19, 8.58, extent("Beam in front")[0][2]),
    )  # under the beam in front
    point(LIGHT, "Sensor", SENSOR(), "N01", "Way along the water", (16.23, 8.60, A + 1.9), (-1, 0, 0), "G")
    on_post(POINTS[-1], 16.214)
    # court
    for y, z, side in ((20.045, 1.75, 1), (21.655, 1.69, -1)):
        light("RAIL", "N11", "Court", (8.589, y, z), "X", (0, side, 0), 3.822, feed=(6.668, y, z))  # from the wall of the closed way
    for k in range(4):  # in the riser of each step, the cable in the slab under it
        top = A - (A - P.COURT - P.PAVED) * (k + 2) / 5
        light("STEP", "N01", "Court", (10.2, P.F1 + 0.32 * (k + 1), top + 0.085), "C", (0, 1, 0))
    # side way, steps to the garden and the outdoor shower
    for y in (9.5, 13.0, 17.0, 20.5, 24.5, 28.0, 32.4, 34.5, 38.5):  # 32.4: past the shaft of the waste pumps and the door
        z = side_ground(y) + 0.45
        light("STEP", "N11" if y > 15 else "N01", "Side way", (1.90 if y > 8.4 else 1.9, y, z), "W", (-1, 0, 0))
    point(LIGHT, "Sensor", SENSOR(), "N11", "Side way", (1.90, 19.6, side_ground(19.6) + 2.1), (-1, 0, 0), "W")
    light("WALL", "N11", "Side way", (1.90, 29.83, D + 1.9), "W", (-1, 0, 0))
    # terrace and garden steps: only under rails and in risers, amber, nothing to the sea
    for k in range(4):  # under the nosing of each tread, only as wide as the steps
        z = D - P.LIP - (D - P.LIP - G) * (k + 1) / 5
        light(
            "RAIL", "PL1", "Steps to the garden", (sum(P.STEPS[:2]) / 2, P.STEPS[2] + 0.3 * k - 0.005, z + 0.14), "P", (0, 1, 0), P.STEPS[1] - P.STEPS[0] - 0.1
        )
    for x0, x1 in P.SEA_BEDS:  # a soft line under the cap of the seat wall, shining down on the deck
        light("RAIL", "PL1", "Seat wall", ((x0 + x1) / 2, P.STEPS_END - 0.03, G + P.SEAT - 0.06), "P", (0, 1, 0), min(3.0, x1 - x0 - 0.4))
    light("RAIL", "L23", "Terrace", (P.W0 - 0.04, 40.05, D + 1.0), "W", length=1.2, turn=-1, feed=(P.W0 - 0.012, 40.05, D + 1.0))  # beside the foot of the rail
    THIN.add((round(P.W0 - 0.012, 3), 40.05))
    # pool: seen from the house, never from the beach
    for x in (4.6, 9.2):
        light("POOL", "PL1", "Swimming pool", (x, P.SWIM[3], P.SWIM_LEVEL - 0.55), "P", (0, -1, 0))
    point(
        NET,
        "Camera",
        define("Camera, small, looks along the side way only, 316 housing, IP67", [block("body", "Dark metal", -0.05, 0.05, 0, 0.09, -0.04, 0.04)]),
        "IT1",
        "Side way",
        (1.90, 30.8, D + 2.25),  # not over the shaft of the waste pumps, so its cable passes beside it
        (-1, 0, 0),
        "W",
        8,
    )


def trail_seat_light():
    """One low lamp behind the seat on the trail, 12 V, switched by hand with the dining place. The trail itself stays dark: the frogs have the night"""
    y0, y1 = P.TRAIL_SEAT
    z = next(h for a, b, h in P.trail_treads() if a <= (y0 + y1) / 2 < b)
    x, y = 19.82, round(y0 + 0.02, 2)
    solids.box("Dry", "Post of the step light at the trail seat", LIGHT, "Dark metal", x, x + 0.04, y - 0.02, y + 0.02, z - 0.25, z + 0.34)
    light("STEP", "L31", "Trail along the water", (x, y, z + 0.28), "P", (-1, 0, 0), feed=(x + 0.02, y, z + 0.28))
    POINTS[-1].update(at=(x + 0.02, y, z + 0.28), normal=(0, 0, 1))
    THIN.add((round(x + 0.02, 3), round(y, 3)))


def side_ground(y):
    stops = [(P.FRONT, 0.19), (17.4, M - 0.05), (19.5, M - 0.05), (28.4, D - 0.05), (31.2, D - 0.05), (P.STEPS_END, G)]
    if y <= stops[0][0]:
        return 0.19
    for (a, za), (b, zb) in zip(stops, stops[1:]):
        if y <= b:
            return za + (zb - za) * (y - a) / (b - a)
    return G


# ---------------------------------------------------------------- plant, water, fans, alarms
FANS = {"reception": "FN2", "helper": "FN2", "guests": "FN2", "grandparents": "FN2", "suite 1": "FN3", "suite 2": "FN3"}
FAN_ROOM = {
    "reception": ("Reception", "A"),
    "helper": ("Helper", "A"),
    "guests": ("Guests", "E"),
    "grandparents": ("Grandparents", "E"),
    "suite 1": ("Suite 1", "S"),
    "suite 2": ("Suite 2", "S"),
    "parents": ("Parents", "D2"),
    "living, street": ("Living", "K"),
    "living, sea": ("Living", "K"),
    "dining place, street": ("Dining, half outside", "N"),
    "dining place, sea": ("Dining, half outside", "N"),
    "upper room": ("Upper room", "U"),
}


def extent(prefix):
    """The box around the parts of one thing that house.py has built"""
    pts = [
        [q[i] + v[i] * t for i in range(3)]
        for p in solids.parts
        if p["name"] == prefix or p["name"].startswith(prefix + " ")
        for q in p["outline"]
        for t in (0, 1)
        for v in (p["vec"],)
    ]
    if not pts:
        return None
    return [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]


def fan_points():
    """Where the motor of each fan hangs: the cable ends there. A regulator stands at the door."""
    for what, (room, zone) in FAN_ROOM.items():
        b = extent(f"Ceiling fan, {what} hub")
        if not b:
            continue
        (x0, y0, z0), (x1, y1, z1) = b
        top = extent(f"Ceiling fan, {what}")[1][2]  # above its canopy
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        raked = room.startswith("Dining")
        over = roof_z(x, y) - 0.202 if raked else ceiling(room, y)
        # its own canopy fills what the fan's rod leaves open under a flat ceiling, a few millimetres at least for the terminals
        t = 0.004 if raked else 0.05 if over - top > 0.06 else max(round(over - top, 3), 0.004)
        comp = define(
            f"Fan canopy and motor feed, {t * 1000:.0f} mm, 35 W DC fan, quiet, with regulator",
            [block("body", "Dark metal", -0.04, 0.04, -0.04, 0.04, -t, 0.0)],
        )
        if over - top > 0.06:
            solids.box(
                "Dry", f"Downrod of the fan, {what}", POWER, "Dark metal", x - 0.012, x + 0.012, y - 0.012, y + 0.012, top, over - (0.02 if raked else 0.05)
            )
        if raked:  # a sloped canopy that lies on the lining
            falls = [(roof_z(x + i, y + j) - roof_z(x - i, y - j)) / 0.02 for i, j in ((0.01, 0), (0, 0.01))]  # of the slope that it hangs from
            ring = [(x + i, y + j, over + i * falls[0] + j * falls[1]) for i, j in ((-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05))]
            solids.prism("Dry", f"Canopy of the fan, {what}", POWER, "Dark metal", ring, (0, 0, -0.04))
        point(POWER, "Fan", comp, FANS.get(what, "FN1"), room, (x, y, over - (0.02 if raked else 0.0)), (0, 0, 1), zone, 35)
        if raked:  # the fan hangs from a rafter and its cable comes down beside that rafter, under the canopy
            POINTS[-1]["at"] = (x, y + 0.048, over - 0.02)
    # where the strong cooking is done air comes from one side only: a fan on the wall across the room from the hob, set low, moves air past
    # whoever cooks towards the wall of the hood, not across the hob. Drawn after the other fans, so that none of those changes its number
    wall = define("Wall fan 0.40 m, 35 W DC, quiet, in a guard, set low, its speed at the door", [block("body", "Plate", -0.20, 0.20, 0, 0.16, -0.20, 0.20)])
    on_wall(POWER, "Fan", wall, "FN1", "Second kitchen", "n", 4.20, 2.25, "D2", 35)


def alarms():
    smoke = define("Smoke alarm, photoelectric, interconnected, 10 year battery, AS 3786", [block("body", "Alarm", -0.06, 0.06, -0.06, 0.06, -0.045, 0.0)])
    heat = define(
        "Heat alarm, interconnected with the smoke alarms",
        [block("body", "Alarm", -0.055, 0.055, -0.055, 0.055, -0.05, 0.0), block("ring", "Red mark", -0.02, 0.02, -0.02, 0.02, -0.052, -0.05)],
    )
    for room, x, y, zone in (
        ("Helper", 3.4, 14.1, "A"),
        ("Guests", 12.9, 17.9, "E"),
        ("Grandparents", 13.9, 26.4, "E"),
        ("Suite 1", 5.0, 17.0, "S"),
        ("Suite 2", 4.9, 24.4, "S"),
        ("Parents", 5.8, 37.3, "D2"),
        ("Upper room", 8.0, 32.6, "U"),
        ("Closed way", 6.03, 17.3, "S"),
        ("Closed way", 6.03, 23.6, "S"),
        ("Way of the parents", 6.0, 32.6, "D2"),
        ("Entrance", 13.0, 12.3, "A"),
        ("Reception", 7.4, 12.6, "A"),
        ("Upper hall", 7.2, 30.9, "U"),
    ):
        point(NET, "Smoke", smoke, "SM1", room, (x, y, ceiling(room, y)), (0, 0, 1), zone, 1)
    for room, x, y, zone in (("Kitchen", 9.7, 32.2, "K"), ("Second kitchen", 3.9, 28.3, "D2"), ("Laundry, technical", 5.6, 9.6, "A")):
        point(NET, "Heat", heat, "SM1", room, (x, y, ceiling(room, y)), (0, 0, 1), zone, 1)


def network():
    ap = define("Wi-Fi access point, ceiling, PoE", [block("body", "Alarm", -0.10, 0.10, -0.10, 0.10, -0.035, 0.0)])
    for room, x, y, z, zone in (
        ("Reception", 9.3, 13.4, None, "A"),
        ("Closed way", 6.03, 21.0, None, "S"),
        ("Living", 8.8, 36.3, None, "K"),
    ):
        point(NET, "Point", ap, "IT1", room, (x, y, ceiling(room, y)), (0, 0, 1), zone, 12)


def plant():
    # boards, inverter, battery
    msb = define(
        "Main switchboard MSB, IP43, 72 modules, surge arresters, changeover to generator",
        [block("body", "Board steel", -0.40, 0.40, -0.13, 0.07, -0.50, 0.50), block("handle", "Bronze", 0.30, 0.34, 0.07, 0.09, -0.05, 0.05)],
    )
    put(POWER, "Board MSB", msb, (2.10, 7.12, 1.40), (1, 0, 0))
    BOARDS["MSB"] = (2.07, 7.12, 1.90)
    inv = define(
        "Hybrid inverter 15 kW, three phases, with islanding, silent below 30 dB(A)", [block("body", "Battery case", -0.33, 0.33, 0, 0.24, -0.30, 0.30)]
    )
    put(POWER, "Inverter", inv, (2.10, 7.95, 1.45), (1, 0, 0))
    bat = define(
        "Battery tower LFP 20 kWh, AS IEC 62619",
        [block("body", "Battery case", -0.30, 0.30, 0, 0.25, 0, 1.90), block("mark", "Red mark", -0.05, 0.05, 0.25, 0.252, 1.70, 1.76)],
    )
    for k, x in enumerate((2.70, 3.315, 3.93), 1):
        put(POWER, f"Battery {k}", bat, (x, 6.60, extent("Room for the machines, floor")[1][2]), (0, 1, 0))
    put(
        POWER,
        "Generator inlet, with interlock in MSB",
        define("Generator inlet 32A, three phases, IP66", [block("body", "Red mark", -0.07, 0.07, -0.07, 0.02, -0.09, 0.09)]),
        (4.45, 6.85, 0.95),
        (1, 0, 0),
    )
    for name, o, n in (
        ("DC isolator of the roof, south", (2.10, 8.335, 1.95), (1, 0, 0)),
        ("DC isolator of the roof, north", (2.10, 8.335, 1.75), (1, 0, 0)),
        ("Battery isolator", (4.25, 6.95, 1.20), (-1, 0, 0)),
    ):
        put(POWER, name, ISOLATOR(name.lower()), o, n)
    # sub boards
    sub = define(
        "Sub-board, recessed 90 mm in the 200 mm stone wall, 36 modules, lockable door",
        [
            block("body", "Board steel", -0.27, 0.27, -0.09, 0.012, -0.32, 0.32),
            block("door", "Plate", -0.29, 0.29, 0.012, 0.022, -0.34, 0.34),
            block("handle", "Bronze", 0.20, 0.23, 0.022, 0.030, -0.03, 0.03),
        ],
    )
    put(POWER, "Board DB-S", sub, (6.52, 26.90, M + 1.45), (-1, 0, 0))
    BOARDS["DB-S"] = (6.62, 26.90, M + 1.77)
    put(POWER, "Board DB-D", sub, (6.52, 27.6, D + 2.02), (-1, 0, 0))  # above the hand rail of the steps
    BOARDS["DB-D"] = (6.62, 27.6, D + 2.34)
    subp = define(
        "Sub-board for pool and pond, outdoor IP66, 316 stainless, lockable door",
        [block("body", "Board steel", -0.26, 0.26, 0, 0.15, -0.35, 0.35), block("door", "Steel", -0.27, 0.27, 0.15, 0.165, -0.36, 0.36)],
    )
    put(POWER, "Board DB-P", subp, (P.W0 - 0.10, 34.70, D + 0.75), (-1, 0, 0))  # on the side way, clear of the downpipe, far from the outdoor shower
    BOARDS["DB-P"] = (P.W0 - 0.05, 34.70, D + 1.10)  # into its back, out of the wall
    # the steel of the pool, its rails and the board, joined to earth
    shell = extent("Swimming pool, shell")
    way = [(1.95, 34.70, D + 0.40), (1.95, 34.70, -2.65), (1.95, shell[0][1] + 0.05, -2.65), (shell[0][0] + 0.05, shell[0][1] + 0.05, -2.65)]
    for k, (a, b) in enumerate(zip(way, way[1:]), 1):
        line_solid(f"Bonding conductor of the pool steel, 6 mm2 green and yellow {k}", POWER, "Conduit", a, b, 0.008)
    # outdoor units and hot water
    for k, (cir, zone) in enumerate((("AC1", "F"), ("AC2", "F")), 1):
        b = extent(f"Outdoor unit {k}")
        x = (b[0][0] + b[1][0]) / 2
        point(POWER, "Isolator", ISOLATOR(f"outdoor unit {k}, IP66"), cir, "Cars", (4.45, 8.2, 1.45 + 0.25 * (k - 1)), (1, 0, 0), zone, 4800)
    point(
        POWER,
        "Isolator",
        define("Isolator, hot water heat pump front, IP66, UV-stable, 316 screws, flush", [block("body", "Plate", -0.038, 0.038, -0.05, 0.012, -0.058, 0.058)]),
        "HW1",
        "Drying place",
        (4.45, 8.20, 1.20),
        (1, 0, 0),
        "F",
        1100,
    )
    point(POWER, "Isolator", ISOLATOR("hot water heat pump back, IP66"), "HW2", "Side way", (P.W0 - 0.10, 32.75, D + 1.0), (-1, 0, 0), "W", 1100)
    point(
        POWER, "Socket", SINGLE("rain water pump and ultraviolet lamp, IP56"), "RW1", "Drying place", (4.45, 6.61, 0.95), (1, 0, 0), "F", 900
    )  # beside its cabinet: the lead to the pump in the tank goes through the cabinet
    # pool, pond, sewage
    box_ = extent("Machines of the swimming pool, in a box")
    point(
        POWER,
        "Isolator",
        ISOLATOR("pool pump and chlorinator, IP66"),
        "SP1",
        "Swimming pool",
        ((box_[0][0] + box_[1][0]) / 2, box_[1][1], -1.60),
        (0, 1, 0),
        "P",
        1250,
    )  # on the box of the machines, the side away from the water
    point(POWER, "Isolator", ISOLATOR("sewage pumps with level alarm, IP66"), "SW1", "Side way", (P.W0 - 0.10, 33.6, D + 1.0), (-1, 0, 0), "W", 3000)
    x0, x1, y0, y1 = P.CHAMBER
    for k, (cir, what, w) in enumerate((("PD1", "stream pump", 550), ("PD2", "pond pump and drum filter", 700), ("PD3", "air pump, UV, sump", 640))):
        point(POWER, "Socket", SINGLE("pond plant, IP56"), cir, "Room of the pond", (x0 + 0.6 + 0.6 * k, y1 - 0.20, D - 0.40), (0, -1, 0), "P", w)


# ---------------------------------------------------------------- the ways of the cables
ABOVE = P.CLEAR + 0.105  # a run lies on the flat ceiling of its terrace
ZA, ZM, ZD, ZK, ZU = P.A + ABOVE, P.M + ABOVE + 0.135, P.D + ABOVE, 1.46, P.U + ABOVE  # ZM: over the higher ceiling of the closed way
TRUNKS = {  # zone: polylines. Each begins where it leaves another, so that the graph is one
    "A": [
        [(2.07, 7.12, 1.90), (2.07, 7.12, 2.25), (2.07, 8.42, 2.25), (2.07, 8.42, ZA), (2.07, 9.3, ZA), (2.35, 9.3, ZA)],
        [(2.35, 9.3, ZA), (2.35, 10.3, ZA), (4.6, 10.3, ZA), (6.9, 10.3, ZA), (11.6, 10.3, ZA)],
        [(6.9, 10.3, ZA), (7.05, 10.3, ZA), (7.05, 14.6, ZA)],
        [(2.35, 9.3, ZA), (2.35, 14.6, ZA)],
        [(4.6, 10.3, ZA), (4.6, 14.6, ZA)],
        [(11.6, 10.3, ZA), (11.6, 14.6, ZA), (14.4, 14.6, ZA)],
    ],
    "E": [[(11.6, 14.6, ZA), (11.6, 14.9, ZA), (11.6, 14.9, ZM), (11.6, 28.3, ZM)]],
    "C": [[(5.2, 20.1, ZM), (5.47, 20.1, ZM), (5.47, 20.1, -0.75), (6.62, 20.1, -0.75), (6.62, 20.1, -1.05), (10.2, 20.1, -1.05), (10.2, 15.0, -1.05)]],
    "S": [
        [(4.6, 14.6, ZA), (4.6, 14.9, ZA), (4.6, 14.9, ZM), (4.6, 15.1, ZM), (5.2, 15.1, ZM), (5.2, 26.5, ZM)],
        [(6.62, 26.90, M + 1.77), (6.62, 26.90, -0.75), (5.47, 26.90, -0.75), (5.47, 26.5, -0.75), (5.47, 26.5, ZM), (5.2, 26.5, ZM)],  # up from the sub-board
    ],
    "D2": [
        [(5.2, 26.5, ZM), (5.2, 26.6, ZM), (5.2, 26.6, ZD), (5.2, 31.4, ZD)],
        [(5.2, 31.4, ZD), (5.2, 31.65, ZD), (5.25, 31.65, ZD), (5.25, 39.1, ZD)],  # across the closed way inside the wall
        [
            (6.62, 27.6, D + 2.34),
            (6.62, 28.3, D + 2.34),
            (6.62, 28.3, D - 0.2),
            (5.47, 28.3, D - 0.2),
            (5.47, 28.3, ZD),
            (5.2, 28.3, ZD),
        ],  # down past the end of the upstand
    ],
    "K": [
        [(5.25, 31.65, ZD), (6.62, 31.65, ZD), (6.62, 31.65, ZK), (6.9, 31.65, ZK)],
        [(6.9, 31.65, ZK), (6.9, 39.1, ZK)],
        [(6.9, 31.65, ZK), (6.9, 29.95, ZK), (10.7, 29.95, ZK)],
        [(6.9, 31.65, ZK), (10.7, 31.65, ZK), (10.7, 39.1, ZK)],
    ],
    "ST": [  # to the foot of the stair and up in the groove of its stringer
        [(5.47, 26.90, -0.75), (5.47, 24.615, -0.75), (6.645, 24.615, -0.75), (P.STAIR[0] + 0.08, 24.615, -0.75)],  # under the floor, not along the upstand
        [(P.STAIR[0] + 0.08, 24.615, -0.75), (P.STAIR[0] + 0.08, P.STAIR[2] + 0.03, -0.482)],
        [(P.STAIR[0] + 0.08, P.STAIR[2] + 0.03, -0.482), (P.STAIR[0] + 0.08, P.STAIR[2] + 0.03 + 13 * P.STAIR[4], 1.598)],
    ],
    "CO": [
        [(6.62, 28.3, D - 0.2), (7.0, 28.3, D - 0.2), (7.0, 29.6, D - 0.2), (12.32, 29.6, D - 0.2), (12.32, 31.5, D - 0.2)]
    ],  # under the floor to the outdoor bench
    # under the floor to the wall of the small toilet and up to just over its ceiling: nothing of it crosses the low roof over that room
    "WD": [[(12.32, 29.6, D - 0.2), (13.55, 29.6, D - 0.2), (13.55, 28.75, D - 0.2), (13.55, 28.75, 1.25), (13.55, 29.4, 1.25), (12.4, 29.4, 1.25)]],
    "N": [],  # in the lining of the raked roof of the dining pavilion: see roof_runs
    "U": [[(6.62, 31.65, ZK), (6.62, 31.4, ZK), (6.62, 31.4, ZU), (8.8, 31.4, ZU)], [(8.8, 31.4, ZU), (8.8, 37.6, ZU)], [(8.8, 31.4, ZU), (8.8, 30.3, ZU)]],
    "G": [  # in the front wall to the beam in front, and in the lining of the roof down to the beam along the way
        [(14.4, 14.6, ZA), (14.9, 14.6, ZA), (14.9, 15.0, 3.0), (15.6, 15.0, 2.69), (16.3, 15.0, 2.42)],
        [(16.3, 15.0, 2.42), (16.3, 28.5, 2.42)],
        [(14.9, 14.6, ZA), (14.9, 10.3, ZA)],  # from here in the lining of the roof to the beam in front: see roof_runs
    ],
    "F": [
        [(14.42, 1.15, -0.60), (14.42, 7.1, -0.60)],
        [(2.07, 7.12, 1.90), (2.07, 7.12, -0.55), (1.20, 7.12, -0.55), (1.20, 1.15, -0.60), (15.0, 1.15, -0.60)],
        # inside the masonry of the room for the machines: its wall lights, chargers and access point are drilled through from here
        [(2.07, 7.12, 1.90), (2.07, 7.12, 2.285), (2.07, 6.50, 2.285), (4.35, 6.50, 2.285), (4.35, 7.12, 2.285)],
        # under the paving to the post of the porch that carries a light
        [(2.07, 7.12, -0.55), (7.69, 7.12, -0.55), (7.69, 6.245, -0.55), (7.69, 6.245, 2.05)],
    ],
    "X": [  # to the beams over the way across the court, in their grooves
        [(5.2, 19.89, ZM), (5.47, 19.89, ZM), (5.47, 19.89, -0.75), (6.62, 19.89, -0.75), (6.62, 19.89, 1.75)],  # between the posts of the bracing
        [(6.62, 19.89, 1.75), (6.62, 21.7, 1.75), (6.62, 21.7, 1.69)],
    ],
    "GL": [  # in the slabs under the way along the water, up through a post to each light
        [(14.4, 14.6, ZA), (14.9, 14.6, ZA), (14.9, 14.95, ZA), (14.9, 14.95, P.gallery(14.95) - 0.3), (16.18, 14.95, P.gallery(14.95) - 0.3)],
        [(16.18, y, P.gallery(y) - 0.3) for y in (8.6, 11.0, 14.95, 20.0, 21.8, 25.2, 28.5, 31.0, 36.4, 39.1)],
    ],
    "W": [
        [
            (1.20, 7.12, -0.55),
            (0.30, 7.12, -0.55),
            (0.30, 8.4, -0.45),
            (0.30, 17.4, M - 0.60),
            (0.30, 19.5, M - 0.60),
            (0.30, 28.4, D - 0.60),
            (0.30, 31.2, D - 0.60),
            (0.30, 38.92, -2.65),
            (0.30, 39.9, G - 0.55),
        ],
        [(0.30, 38.92, -2.65), (0.30, 34.70, -2.65), (1.95, 34.70, -2.65), (1.95, 34.70, D + 1.10)],
    ],
    "P": [
        [(1.95, 34.70, -2.65), (1.78, 34.70, -2.65), (1.78, 38.92, -2.65)],
        [(1.78, 38.92, -2.65), (1.78, 39.6, -2.75), (13.0, 39.6, -2.75), (13.9, 39.6, -2.75)],
        [(13.0, 39.6, -2.75), (12.9, 43.2, -2.75), (12.9, 48.0, -2.75)],
        [(0.30, 39.9, G - 0.55), (0.30, 48.0, G - 0.55)],
        [(12.9, 48.0, -2.75), (12.9, 49.2, -2.75), (18.0, 49.2, -2.75)],  # to the machines of the pool
        [(18.0, 49.2, -2.75), (19.86, 49.2, -2.75), (19.86, 31.3, -2.75)],  # to the seat on the trail, on the side away from the water
    ],
}
ZONE_OF_BOARD = {"MSB": ("A", "F"), "RACK": ("A",), "DB-S": ("S",), "DB-D": ("D2",), "DB-P": ("W", "P")}

rd = lambda p: tuple(round(c, 3) for c in p)


def graph():
    edges = []  # (a, b, zone)
    for zone, lines in TRUNKS.items():
        for line in lines:
            for a, b in zip(line, line[1:]):
                edges.append((rd(a), rd(b), zone))
    # a node that lies on another edge splits it
    nodes = {n for a, b, _ in edges for n in (a, b)}
    out = []
    for a, b, zone in edges:
        d = [b[i] - a[i] for i in range(3)]
        L2 = sum(c * c for c in d)
        on = []
        for n in nodes:
            t = sum((n[i] - a[i]) * d[i] for i in range(3)) / L2
            if 1e-4 < t < 1 - 1e-4 and math.dist(n, [a[i] + t * d[i] for i in range(3)]) < 2e-3:
                on.append((t, n))
        chain = [a, *[n for _, n in sorted(on)], b]
        out += [(p, q, zone) for p, q in zip(chain, chain[1:]) if p != q]
    return out


def attach(edges, p, zones, corner_x_first=True):
    """The way from the trunk to a point: across the ceiling to above (or below) it, then straight down or up in the wall"""
    best = None
    for k, (a, b, zone) in enumerate(edges):
        if zone not in zones:
            continue
        d = [b[i] - a[i] for i in range(3)]
        if abs(d[2]) > 0.9 * math.hypot(*d):
            continue
        L2 = d[0] ** 2 + d[1] ** 2
        if L2 < 1e-9:
            continue
        t = max(0, min(1, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / L2))
        q = [a[i] + t * d[i] for i in range(3)]
        cost = abs(p[0] - q[0]) + abs(p[1] - q[1]) + 0.3 * abs(p[2] - q[2])
        if best is None or cost < best[0]:
            best = (cost, k, rd(q))
    if best is None:
        raise SystemExit(f"dry.py: no trunk in {zones} for {p}")
    _, k, q = best
    a, b, zone = edges[k]
    if q not in (a, b):
        edges[k] = (a, q, zone)
        edges.append((q, b, zone))
    corner = rd((p[0], q[1], q[2]) if corner_x_first else (q[0], p[1], q[2]))
    top = rd((p[0], p[1], q[2]))
    way = [q]
    for n in (corner, top, rd(p)):
        if n != way[-1]:
            way.append(n)
    return way


def openings():
    """Windows, shutters and doors, as boxes: nothing runs through one"""
    out = []
    for p in solids.parts:
        if p["tag"].startswith("04") and re.match(r"^(Sash|Louvre|Pane behind|Glass door|Shutter|Fixed glass|Servery|Door|Front door)", p["name"]):
            pts = [[q[i] + p["vec"][i] * t for i in range(3)] for q in p["outline"] for t in (0, 1)]
            out.append(([min(q[i] for q in pts) - 0.04 for i in range(3)], [max(q[i] for q in pts) + 0.04 for i in range(3)]))
    for w in P.WALLS:  # and every opening of the plan, whatever fills it: no run lies across one
        for a, b, sill, head, what in w.openings:
            z0, z1 = w.floor + sill + 0.02, w.floor + head - 0.02
            lo, hi = w.lo - 0.01, w.lo + w.t + 0.01
            out.append(((a, lo, z0), (b, hi, z1)) if w.way == "x" else ((lo, a, z0), (hi, b, z1)))
    return out


def crosses(way, boxes):
    for a, b in zip(way, way[1:]):
        for lo, hi in boxes:
            if all(max(min(a[i], b[i]), lo[i]) <= min(max(a[i], b[i]), hi[i]) for i in range(3)):
                return True
    return False


def drop(edges, at, n, zones, boxes):
    """The way down or up inside the wall behind a fitting. Where a window or door is in the way, the run goes beside it, at the height of the box"""
    inside_ = rd(tuple(at[i] - 0.045 * n[i] for i in range(3)))
    along = (abs(n[1]), abs(n[0]), 0)
    for s in [0.0] + [k * sign * 0.1 for k in range(1, 30) for sign in (1, -1)]:
        beside = rd(tuple(inside_[i] + s * along[i] for i in range(3)))
        way = attach(edges, beside, zones)
        full = way + ([inside_] if s else []) + [rd(at)]
        if not crosses(full[-4:], boxes):
            return full
    return attach(edges, inside_, zones) + [rd(at)]


def shortest(edges, start):
    near = {}
    for a, b, _ in edges:
        L = math.dist(a, b)
        near.setdefault(a, []).append((b, L))
        near.setdefault(b, []).append((a, L))
    dist, back, q = {start: 0.0}, {}, [(0.0, start)]
    while q:
        d, n = heapq.heappop(q)
        if d > dist[n]:
            continue
        for m, L in near.get(n, []):
            if d + L < dist.get(m, 1e9):
                dist[m], back[m] = d + L, n
                heapq.heappush(q, (d + L, m))
    return back


def line_solid(name, tag, mat, a, b, r):
    """A square conduit from a to b"""
    d = [b[i] - a[i] for i in range(3)]
    L = math.hypot(*d)
    if L < 1e-4:
        return
    u = (-d[1], d[0], 0) if math.hypot(d[0], d[1]) > 1e-6 else (1, 0, 0)
    lu = math.hypot(*u)
    u = [c / lu for c in u]
    v = [(d[1] * u[2] - d[2] * u[1]) / L, (d[2] * u[0] - d[0] * u[2]) / L, (d[0] * u[1] - d[1] * u[0]) / L]
    ring = [tuple(a[i] + r * (s * u[i] + t * v[i]) for i in range(3)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    solids.prism("Dry", name, tag, mat, ring, tuple(d))


def line_gone(name, a, b):
    """A drawn run that gives way to another way: what counts the runs asked for takes it off again"""


FLATS = []


def in_roof(n, r=0.016):
    """The height of a run at this place. Over a flat ceiling it lies on the ceiling; under a raked roof it lies between the rafters, under
    the plane by BAY, drilled across them. A run lower than the ceiling, in a wall or in the ground stays where it is"""
    x, y, z = n
    if z < -0.4 or y < 8.45:  # the ground, the street front and the porch with its thin roof
        return n
    house = sys.modules.get("house") or sys.modules["__main__"]
    hits = roofs_at(x, y)  # where one roof lies over another, the one nearest to the run
    plane = min(hits.values(), key=lambda v: abs(v - z)) if hits else None
    if plane is None or z < plane - 2.0:
        return n
    ceilings = [u for x0, x1, y0, y1, u in house.FLAT.values() if x0 - 0.2 <= x <= x1 + 0.2 and y0 - 0.2 <= y <= y1 + 0.2 and u - 0.05 <= z <= u + 0.75]
    if ceilings:  # where two meet, the higher one decides
        under = max(ceilings)
        return (x, y, round(max(under + 0.082 + r, min(under + 0.098, plane - 0.02 - r)), 3))
    if z < plane - 1.0:
        return n
    if not FLATS:
        FLATS.extend(extent_of(p) for p in solids.parts if p["tag"][:2] in ("03", "08"))
    if any(all(b[0][i] < n[i] < b[1][i] for i in range(3)) for b in FLATS):
        return n
    return (x, y, round(plane - BAY, 3))


def along_roof(a, b, r=0.016):
    """The stretch from a to b, in the roof where it runs there: cut into short pieces that follow its hips and slopes, then joined where straight"""
    run = math.hypot(b[0] - a[0], b[1] - a[1])
    n = max(1, math.ceil(run / 0.15)) if run > 2 * abs(b[2] - a[2]) else 1
    pts = [tuple(a[i] + (b[i] - a[i]) * k / n for i in range(3)) for k in range(n + 1)]
    pts = [in_roof(tuple(round(c, 3) for c in p), r) for p in pts]
    out = [pts[0]]
    for p, q in zip(pts[1:], pts[2:]):
        o = out[-1]
        u, v = [p[i] - o[i] for i in range(3)], [q[i] - o[i] for i in range(3)]
        cross = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if math.hypot(*cross) > 0.004 * math.hypot(*v):
            out.append(p)
    out.append(pts[-1])
    return list(zip(out, out[1:]))


THIN = set()  # (x, y) of the risers inside a post


def flats():
    return (sys.modules.get("house") or sys.modules["__main__"]).FLAT.values()


def cables():
    """One conduit for each stretch, with the list of what runs in it. Power and data never share one."""
    for data in (False, True):
        edges = graph()
        boxes = openings() + [  # nor down through the steel post of a bracing panel that stands in the wall
            ([min(c) for c in zip(*q)], [max(c) for c in zip(*q)])
            for p in solids.parts
            if re.match(r"Steel bracing panel.*post", p["name"])
            for q in [[[v[i] + p["vec"][i] * t for i in range(3)] for v in p["outline"] for t in (0, 1)]]
        ]
        want = []
        for p in POINTS:
            if not p["cable"]:
                continue
            is_data = p["tag"] == NET and p["kind"] != "Smoke" and p["kind"] != "Heat"
            if is_data != data:
                continue
            zones = (p["zone"],)
            n = p["normal"]
            if n[2] == 0:  # down or up inside the wall, 45 mm behind its face, and out to the box
                way = drop(edges, p["at"], n, zones, boxes)
            else:
                top = next(
                    (
                        u + 0.082 + 0.016
                        for x0, x1, y0, y1, u in flats()
                        if x0 - 0.1 <= p["at"][0] <= x1 + 0.1 and y0 - 0.1 <= p["at"][1] <= y1 + 0.1 and -0.12 < p["at"][2] - u < 0.02 and p["normal"][2] == 1
                    ),
                    None,
                )
                way = attach(edges, p["at"] if top is None else (*p["at"][:2], top), zones)
            want.append((p, way))
        boards = {name: rd(at) for name, at in BOARDS.items() if (name == "RACK") == data}
        for name, at in boards.items():
            zones = ZONE_OF_BOARD[name]
            way = attach(edges, at, (zones[0],))
            edges += [(a, b, zones[0]) for a, b in zip(way, way[1:])]
        for p, way in want:
            edges += [(a, b, p["zone"]) for a, b in zip(way, way[1:]) if (a, b, p["zone"]) not in edges]
        used = {}
        trees = {name: shortest(edges, at) for name, at in boards.items()}

        def walk(board, end, what):
            tree = trees[board]
            n = end
            while n != boards[board]:
                if n not in tree:
                    raise SystemExit(f"dry.py: {what} is not reached from {board} at {n}")
                m = tree[n]
                used.setdefault(tuple(sorted((n, m))), set()).add(what)
                n = m

        for p, way in want:
            board = "RACK" if data else CIRCUITS[p["circuit"]]["board"]
            walk(board, way[-1], f"D{p['id']}{p['kind'][:2]}" if data else p["circuit"])
        if not data:  # the sub-mains, the car chargers' control, inverter and battery
            for sub in ("DB-S", "DB-D", "DB-P"):
                walk("MSB", boards[sub], f"SUB-{sub}")
        fixed = {way[-1] for _, way in want} | set(boards.values())
        rad = 0.012 if data else 0.016
        pieces = {}
        for (a, b), what in used.items():
            for p, q in along_roof(a, b, rad):
                if a in fixed:  # the end at a fitting stays at the fitting
                    p = a if math.dist(p[:2], a[:2]) < 1e-3 and abs(p[2] - in_roof(a, rad)[2]) < 2e-3 else p
                if b in fixed:
                    q = b if math.dist(q[:2], b[:2]) < 1e-3 and abs(q[2] - in_roof(b, rad)[2]) < 2e-3 else q
                pieces.setdefault(tuple(sorted((p, q))), set()).update(what)
            for end in (a, b):  # and from the run in the roof to it
                if end in fixed and math.dist(end, in_roof(end, rad)) > 1e-3:
                    pieces.setdefault(tuple(sorted((end, in_roof(end, rad)))), set()).update(what)
        used = pieces
        for k, ((a, b), what) in enumerate(sorted(used.items()), 1):
            r = (0.010 if len(what) <= 4 else 0.020) if data else (0.010 if len(what) <= 4 else 0.016)
            if data:
                line_solid(f"Data conduit {k} {{{','.join(sorted(what))}}}", NET, "Data line", a, b, min(r, 0.012))
            else:
                thin = (round(a[0], 3), round(a[1], 3)) in THIN and a[:2] == b[:2]
                line_solid(f"Conduit {k} {{{','.join(sorted(what))}}}", POWER, "Conduit", a, b, 0.006 if thin else r)


# ---------------------------------------------------------------- the breakers on the boards
def breakers():
    at = {}
    for name, c in CIRCUITS.items():
        board = c["board"]
        k = at[board] = at.get(board, -1) + 1
        row, col = divmod(k, 12 if board == "MSB" else 8)
        text = f"Breaker [{name}] {c['amps']}A {c['mm2']}mm2 ph{c['phase']} {c['rcd']} {'essential ' if c['essential'] else ''}on {board}, {c['what']}"
        if board == "MSB":
            x, y, z = 2.17, 6.77 + 0.059 * col, 1.78 - 0.13 * row
            solids.box("Dry", text, POWER, "Dark metal", x, x + 0.012, y, y + 0.05, z, z + 0.09)
        elif board == "DB-S":
            x, y, z = 6.512, 26.66 + 0.06 * col, M + 1.64 - 0.11 * row
            solids.box("Dry", text, POWER, "Dark metal", x, x + 0.006, y, y + 0.05, z, z + 0.08)
        elif board == "DB-D":
            x, y, z = 6.512, 27.36 + 0.06 * col, D + 2.21 - 0.11 * row
            solids.box("Dry", text, POWER, "Dark metal", x, x + 0.006, y, y + 0.05, z, z + 0.08)
        else:
            x, y, z = P.W0 - 0.256, BOARDS["DB-P"][1] - 0.24 + 0.06 * col, D + 0.9 - 0.13 * row
            solids.box("Dry", text, POWER, "Dark metal", x, x + 0.006, y, y + 0.05, z, z + 0.085)


# ---------------------------------------------------------------- cooling: two systems, pipes, condensate
SYSTEMS = {
    1: ("reception", "helper", "guests", "grandparents"),
    2: ("suite 1", "suite 2", "closed way", "parents' bath", "parents", "kitchen", "living", "upper room"),
}
CONDENSATE = {  # from the unit to where it ends: inside the walls, and it only ever goes down
    "reception": [(6.625, None, None), (6.625, None, A + 0.45)],
    "helper": [(2.8, 14.90, None), (1.97, 14.90, None), (1.97, 14.90, 0.02), (1.86, 14.90, None)],
    "guests": [(None, 18.25, None), (12.75, 18.25, None), (12.75, 18.25, M + 0.45)],
    "grandparents": [(None, 24.29, None), (10.95, 24.29, None), (10.95, 24.5, None), (10.95, 24.5, M - 0.02)],  # past the vent pipe
    "suite 1": [(3.0, 14.92, None), (2.01, 14.92, None), (2.01, 14.92, M - 0.10), (1.86, 14.92, None)],  # beside the one of the helper
    "suite 2": [(3.0, 26.6, None), (1.97, 26.6, None), (1.97, 26.6, D + 0.10), (1.86, 26.6, None)],
    "closed way": [(P.W1, 21.45, None), (P.W1, 21.45, M - 0.02)],
    "parents' bath": [(P.ROOMS["Parents' bath, dressing"][1], 32.4, None), (P.ROOMS["Parents' bath, dressing"][1], 32.4, D - 0.02)],
    "parents": [(None, 35.03, None), (6.62, 35.03, None), (6.62, 34.3, None), (6.62, 34.3, D - 0.02)],
    "kitchen": [(6.62, 32.0, None), (6.62, 32.0, D - 0.02)],
    "living": [(6.62, 39.14, None), (6.62, 39.14, D + 0.03)],
    "upper room": [(6.625, 34.53, None), (6.625, 34.53, D + 0.10)],  # straight down, to the trap in the parents' bath
}


# A drain that runs into the waste has its trap at the unit and not under the floor: there somebody reaches it, and a membrane closes it when nothing
# drips for months, where water in a bend would dry out and let the smell of the sewer into the room. A small cover hides it, a little over two
# metres above the floor. room: (height of its middle, the axis square to the wall, the face of the wall on the side of the cover, +1 or -1)
TRAPS = {
    "reception": (A + 2.13, 0, 6.675, 1),
    "guests": (M + 2.17, 1, 18.195, -1),
    "closed way": (M + 2.29, 0, 5.505, 1),
    "parents' bath": (D + 2.19, 0, 5.475, 1),  # these four in the way of the parents
    "parents": (D + 2.13, 0, 6.52, -1),
    "upper room": (D + 2.13, 0, 6.52, -1),
    "kitchen": (D + 2.13, 0, 6.52, -1),
}


def trap_at_the_unit(room, pts):
    z, ax, face_, way = TRAPS[room]
    x, y = next(a[:2] for a, b in zip(pts, pts[1:]) if math.dist(a[:2], b[:2]) < 0.005 and b[2] < z - 0.06 and a[2] > z + 0.06)  # where the line falls
    solids.box("Dry", f"Trap of the condensate, {room}", AIR, "Drain line", x - 0.022, x + 0.022, y - 0.022, y + 0.022, z - 0.055, z + 0.055)
    near, far = sorted((face_, face_ + 0.004 * way))
    side = (near, far, y - 0.05, y + 0.05) if ax == 0 else (x - 0.05, x + 0.05, near, far)
    solids.box("Dry", f"Cover of the condensate trap, {room}, painted as the wall", AIR, "White", *side, z - 0.07, z + 0.07)


def extra_units():
    c = lambda what: define(
        f"Cooling unit, {798} x {219} x {299}, {what}",
        [block("body", "White", 0, 0.798, 0, 0.219, 0, 0.299), block("slot", "Dark metal", 0.05, 0.748, 0.02, 0.10, -0.004, 0.0)],
    )
    comp = c("2.2 kW, 19 dB(A) low")
    place(
        "Dry", "Cooling unit, closed way", AIR, comp, frame_to((P.W1 + 0.055, 21.95, ceiling("Closed way") - 0.37), (0, -1, 0), (1, 0, 0))
    )  # 70 mm of air above
    place(
        "Dry",
        "Cooling unit, parents' bath",
        AIR,
        comp,
        frame_to((P.ROOMS["Parents' bath, dressing"][1] - 0.055, 32.0, ceiling("Parents' bath, dressing") - 0.37), (0, 1, 0), (-1, 0, 0)),
    )


def into_wall(box):
    """The point inside the wall behind a cooling unit, beside its middle: pipes and drains leave through its back and are never seen"""
    (x0, y0, z0), (x1, y1, z1) = box
    mid = [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]
    ax = 0 if x1 - x0 < y1 - y0 else 1
    for depth, face_, way in [(k, f, w) for k in (0.03, 0.06, 0.09) for f, w in ((box[0][ax], -1), (box[1][ax], 1))]:
        q = list(mid)
        q[ax] = face_ + depth * way
        for p in solids.parts:
            if p["tag"][:2] != "03":
                continue
            pts = [[v[i] + p["vec"][i] * t for i in range(3)] for v in p["outline"] for t in (0, 1)]
            if all(min(v[i] for v in pts) <= q[i] <= max(v[i] for v in pts) for i in range(3)):
                q[ax] = face_ + (depth + 0.025) * way
                return q, ax
    q = list(mid)  # no wall behind it: it stands against the raked lining, on its lower x or y side
    q[ax] = box[0][ax] - 0.06
    return q, ax


def sleeves():
    """Where a pipe or drain passes a bond beam, a sleeve is cast in: one for each crossing, asked of the structure"""
    within = lambda q, b: all(b[0][i] <= q[i] <= b[1][i] for i in range(3))
    beams = [(p, extent_of(p)) for p in solids.parts if p["name"].startswith("Bond beam, wall ")]
    cast = [extent_of(p) for p in solids.parts if p["name"].startswith("Sleeve of the pipes")]
    backs = list(units().values())  # once: finding them reads every part of the house
    for p in [p for p in solids.parts if p["name"].startswith(("Refrigerant ", "Condensate, "))]:
        a, _, r = lanes.ends(p)
        along = max(range(3), key=lambda i: abs(p["vec"][i]))
        covered = lambda q, b: all(b[0][i] <= q[i] - r * (i != along) + 1e-6 and q[i] + r * (i != along) - 1e-6 <= b[1][i] for i in range(3))
        for k in range(41):
            q = [a[i] + p["vec"][i] * k / 40 for i in range(3)]
            hit = next((beam for beam, box in beams if within(q, box)), None)
            if hit and not any(covered(q, box) for box in cast):
                wall = hit["name"].split(",")[1].strip()
                lo, hi = [v - r - 0.012 for v in q], [v + r + 0.012 for v in q]  # the pipe and its insulation, no wider
                thick = next(box for beam, box in beams if beam is hit)  # no wider than the beam
                across = 0 if thick[1][0] - thick[0][0] < thick[1][1] - thick[0][1] else 1
                lo[across], hi[across] = max(lo[across], thick[0][across]), min(hi[across], thick[1][across])
                for u0, u1 in backs:  # it ends at the back of a cooling unit
                    if all(lo[i] < u1[i] and u0[i] < hi[i] for i in range(3)):
                        ax = 0 if u1[0] - u0[0] < u1[1] - u0[1] else 1
                        if q[ax] < u0[ax]:
                            hi[ax] = u0[ax]
                        else:
                            lo[ax] = u1[ax]
                solids.box(
                    "Dry", f"Sleeve of the pipes through the bond beam, {wall}, {len(cast) + 1}", AIR, "Conduit", lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]
                )
                cast.append((lo, hi))


STEEL = r"Steel bracing panel.*post"


def openings_and_steel():
    return openings() + [extent_of(p) for p in solids.parts if re.match(STEEL, p["name"])]


PITS = ("Pit of the side way ", "Court pit ", "First flush pit", "Skimmer of the pond")  # storm water stands in them, and no line passes
SHAFT = "Pumps for the waste water, shaft"  # of concrete, full of water and pumps: no line goes through it


def rafters_at_beams(by):
    """The rafters where they lie on a bond beam, a little widened"""
    beams = [extent_of(p) for p in solids.parts if p["name"].startswith("Bond beam, wall ")]
    near = lambda lo, hi: any(all(lo[i] - 0.08 < b1[i] and b0[i] < hi[i] + 0.08 for i in range(3)) for b0, b1 in beams)
    boxes = [b for p in solids.parts if p["name"].startswith("Rafter ") for b in lanes.boxes_of(p)]
    return [([v - by for v in lo], [v + by for v in hi]) for lo, hi in boxes if near(lo, hi)]


def cooling_clear():
    """The lines of the cooling move clear of water, ducts, condensate, fans and boards, and the second system clear of the first"""
    for system in SYSTEMS:
        mine = [p for p in solids.parts if p["name"].startswith(f"Refrigerant {system}.")]

        def others(system=system):
            space = lanes.obstacles(
                lambda n: (
                    lanes.water_and_air(n)
                    or n.startswith(
                        ("Exhaust ", "Board DB", "Ceiling ", "Lintel, ", SHAFT, "Flat ceiling", "Porch roof", "Room for the machines, lid", "Truss ", *PITS)
                    )
                    or n.startswith("Refrigerant ")
                    and not n.startswith(f"Refrigerant {system}.")
                ),
                openings_and_steel() + rafters_at_beams(0.014),  # a line is drilled through a rafter; beside a beam its sleeve needs room
                flat="$^",  # its lines go through no ceiling at all: they come down inside walls
            )
            wood = lanes.Timbers()
            space.shut = lambda q, r: in_the_sheet(q, r) or wood.shut(q, r)
            return space

        def draw(p, k, a, b, r):
            number, rooms = p["name"].split(" ", 2)[1:]
            line_solid(f"Refrigerant {number}{k:02d} {rooms}", AIR, "Copper", a, b, r)

        stuck = lanes.clear(mine, others, ceiling, draw, line_gone)
        if stuck:
            raise SystemExit("dry.py: the cooling finds no free way:\n  " + "\n  ".join(stuck))


PLANES = {}


def in_the_sheet(q, r):
    """Is q in a roof, or so near under it that a run there would stand in its sheets?"""
    if q[2] <= -0.4 or q[1] <= 8.45:
        return False
    at = (round(q[0], 2), round(q[1], 2))
    if at not in PLANES:  # asked many times for the same place
        PLANES[at] = tuple(roofs_at(*at).values())
    return any(v - 0.05 < q[2] + r and q[2] - r < v + 0.06 for v in PLANES[at])


TRENCH = -1.5  # below this, west of the house, lies the trench of the side way


def buried_pipes():
    """The pipes in that trench, each box widened by the 100 mm that a buried cable keeps from a drain or a water service up to DN65.
    Source: WA guidance IB 52 on AS/NZS 3000, read at second hand, not in the standard; it asks orange tape and a protecting conduit"""
    out = []
    for p in solids.parts:
        if lanes.PIPE.match(p["name"]):
            lo, hi = extent_of(p)
            if hi[2] < TRENCH and lo[0] < P.W0:
                out += [([v - 0.10 for v in a], [v + 0.10 for v in b]) for a, b in lanes.boxes_of(p)]
    return out


def cables_clear():
    """Every cable moves clear of what is not a cable: each kind of line has its own lane"""
    kinds = (("Conduit ", POWER, "Conduit"), ("Data conduit ", NET, "Data line"), ("Solar cable", POWER, "Red mark"), ("Bonding conductor", POWER, "Conduit"))
    stuck = []
    for start, tag, mat in kinds:
        mine = [p for p in solids.parts if p["name"].startswith(start)]

        def draw(p, k, a, b, r, tag=tag, mat=mat):
            line_solid(p["name"], tag, mat, a, b, r)

        def others(start=start):
            space = lanes.obstacles(
                lambda n: (
                    lanes.water_and_air(n)
                    or n.startswith(("Refrigerant ", "Sleeve of the pipes", "Porch roof", "Room for the machines, lid", SHAFT, "Truss ", *PITS))
                ),
                openings_and_steel(),
            )
            for lo, hi in buried_pipes():
                space.add((tuple(lo), tuple(hi)), beside=True)
            wood = lanes.Timbers()
            inside = start.endswith("onduit ")  # the cables of the panels do go out through the roof
            space.shut = lambda q, r: inside and in_the_sheet(q, r) or wood.shut(q, r)
            return space

        stuck += lanes.clear(mine, others, ceiling, draw, line_gone)
        if start.endswith("onduit "):  # one number for each length, as before
            for k, p in enumerate((p for p in solids.parts if p["name"].startswith(start)), 1):
                p["name"] = f"{start}{k} {p['name'][p['name'].index('{') :]}"
    if stuck:
        raise SystemExit("dry.py: cables find no free way:\n  " + "\n  ".join(stuck))


def extent_of(p):
    pts = [[q[i] + p["vec"][i] * t for i in range(3)] for q in p["outline"] for t in (0, 1)]
    return [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]


def units():
    got = {}
    for room in (*SYSTEMS[1], *SYSTEMS[2]):
        b = extent(f"Cooling unit, {room}")
        if b:
            got[room] = b
    return got


COOL_ZONE = {
    "reception": "A",
    "helper": "A",
    "guests": "E",
    "grandparents": "E",
    "suite 1": "S",
    "suite 2": "S",
    "closed way": "S",
    "parents' bath": "D2",
    "parents": "D2",
    "kitchen": "K",
    "living": "K",
    "upper room": "U",
}


def refrigerant(found):
    """A pair of pipes in one insulated sleeve from the outdoor unit to each indoor unit, along the same zones as the cables, 60 mm below"""
    for system, rooms in SYSTEMS.items():
        edges = graph()
        out = extent(f"Outdoor unit {system}")
        x, y = (out[0][0] + out[1][0]) / 2, out[0][1] + 0.02  # they leave the foot of the unit and lie under the paving: no pipe crosses the yard in the open
        start = rd((x, y, out[0][2] - 0.03))  # under the unit, where its valves are
        lead = [start, rd((x, y, -0.45)), rd((4.35, y, -0.45)), rd((4.35, 6.50, -0.45)), rd((4.35, 6.50, 2.285)), rd((4.35, 7.12, 2.285))]
        lead = [p for k, p in enumerate(lead) if k == 0 or p != lead[k - 1]]
        way0 = attach(edges, lead[-1], ("F",))  # to the trunk, before the lead is one of its edges
        edges += [(a, b, "F") for way_ in (way0, lead) for a, b in zip(way_, way_[1:])]
        ends = []
        for room in rooms:
            (x0, y0, z0), (x1, y1, z1) = found[room]
            end = rd(((x0 + x1) / 2, (y0 + y1) / 2, z1 - 0.06))
            back, ax = into_wall(found[room])
            inside_ = rd((back[0], back[1], end[2])) if back else end
            way = attach(edges, inside_, (COOL_ZONE[room],))
            if back:  # it leaves through the back of the unit
                face_ = found[room][0][ax] if back[ax] < end[ax] else found[room][1][ax]
                end = rd(tuple(face_ + math.copysign(0.03, back[ax] - end[ax]) if i == ax else end[i] for i in range(3)))
                way = [*way, end]  # from the trunk to the back of the unit, and through it
            edges += [(a, b, COOL_ZONE[room]) for a, b in zip(way, way[1:])]
            ends.append((room, way[-1]))
        if system == 2:  # and where they pass the bond beam of the wall of the kitchen
            solids.box("Dry", "Sleeve of the pipes through the bond beam, wall 40", AIR, "Conduit", 6.52, 6.72, 31.30, 31.62, 1.36, 1.517)
        if system == 2:  # the drain of the upper room passes the same beam
            solids.box("Dry", "Sleeve of the pipes through the bond beam, wall 40, for the drain", AIR, "Conduit", 6.52, 6.72, 34.46, 34.60, 1.30, 1.517)
        tree = shortest(edges, start)
        used = {}
        for room, end in ends:
            n = end
            while n != start:
                m = tree[n]
                used.setdefault(tuple(sorted((n, m))), set()).add(room)
                n = m
        off = (0.03 * (system - 2), 0.0, 0.0)
        for k, ((a, b), what) in enumerate(sorted(used.items()), 1):
            move = lambda p: p if p == start or any(p == e for _, e in ends) else tuple(p[i] + off[i] for i in range(3))
            rad = 0.028 if len(what) > 2 else 0.022
            a, b = move(a), move(b)
            fixed = {start, *(e for _, e in ends)}
            pieces = along_roof(a, b, rad)
            for end in (a, b):
                if end in fixed and math.dist(end, in_roof(end, rad)) > 1e-3:
                    pieces = [(end, in_roof(end, rad)), *pieces] if end == a else [*pieces, (in_roof(end, rad), end)]
            for j, (p, q) in enumerate(pieces):
                line_solid(f"Refrigerant {system}.{100 * k + j} {{{';'.join(sorted(what))}}}", AIR, "Copper", p, q, rad)


def condensate(found):
    for room, way in CONDENSATE.items():
        (x0, y0, z0), (x1, y1, z1) = found[room]
        here = ((x0 + x1) / 2, (y0 + y1) / 2, z0 + 0.05)
        back, ax = into_wall(found[room])
        if room == "parents":  # its way runs beside the tie-down rod in the wall, not through it
            back = None
        z = here[2] if back else z0 - 0.015  # without a way through the back it leaves below
        here = (here[0], here[1], z)
        pts = [here]
        if back:  # out of the back of the unit first, then along inside the wall
            face_ = (x0, y0)[ax] if back[ax] < here[ax] else (x1, y1)[ax]
            pts = [tuple(face_ + math.copysign(0.013, back[ax] - here[ax]) if i == ax else here[i] for i in range(3))]
            z -= 0.004
            pts.append((back[0], back[1], z))
            aside = 0.033 if room == "grandparents" else 0.0  # beside the vent pipe that stands in the middle of this wall
            way = [tuple(back[i] + aside if i == ax else q[i] for i in range(3)) for q in way]
        for q in way:
            prev = pts[-1]
            x = prev[0] if q[0] is None else q[0]
            y = prev[1] if q[1] is None else q[1]
            flat = math.hypot(x - prev[0], y - prev[1])
            z = q[2] if q[2] is not None else prev[2] - 0.012 * flat
            pts.append((x, y, z))
        for k, (a, b) in enumerate(zip(pts, pts[1:]), 1):
            line_solid(f"Condensate, {room} {k}", AIR, "Drain line", a, b, 0.012)
        if room in TRAPS:
            trap_at_the_unit(room, pts)


# ---------------------------------------------------------------- air: a fan for every wet room and hood, a duct to the open
EXHAUSTS = {  # room: (fan x, y, where it goes: (x, y) of the cowl, litres a second, circuit, zone)
    "Laundry, technical": ((3.0, 10.3), (3.0, 10.3), 40, "EX1", "A"),
    "Helper's bath": ((6.0, 11.7), (6.0, 11.7), 25, "EX1", "A"),
    "Guests' bath": ((12.1, 19.2), (12.1, 19.2), 25, "EX1", "E"),
    "Grandparents' bath": ((12.2, 23.0), (12.2, 23.0), 25, "EX1", "E"),
    "Bath 1": ((2.6, 20.6), (2.6, 20.6), 25, "EX2", "S"),
    "Bath 2": ((4.4, 20.7), (4.4, 20.7), 25, "EX2", "S"),
    "Parents' bath, dressing": ((2.9, 33.0), (2.9, 33.0), 40, "EX3", "D2"),
    "WC": ((2.7, 30.8), (2.7, 30.8), 25, "EX3", "D2"),
    "WC at the dining place": ((12.6, 28.95), (12.6, 28.95), 25, "EX3", "WD"),
    "Upper bath": ((10.2, 31.0), (10.2, 31.0), 25, "EX3", "U"),
}


@functools.cache
def seen():
    """The roofs as one sees them, worked out once: they do not change during a build"""
    house = sys.modules.get("house") or sys.modules["__main__"]
    return tuple((n, prep(region.buffer(0.02)), plane) for n, _, region, plane in house.seen_roofs(P.ROOFS))


def roofs_at(x, y):
    """{name of the roof: the height of its top face at x, y}"""
    out = {}
    at = Point(x, y)
    for n, region, (a, b, c) in seen():
        if region.contains(at):
            out[n] = max(out.get(n, -9), a * x + b * y + c)
    return out


def roof_z(x, y):
    return max(roofs_at(x, y).values(), default=None)


def roof_runs():
    """Where no flat ceiling hides a run, it lies in the lining of the roof: to the lamps at the front of the way, and to the lamps and fans of the dining
    pavilion, which leaves the wall of the upper room high up"""
    TRUNKS["G"].append(  # level under the hip of the front roof
        [(14.9, 10.3, ZA), (14.9, 8.62, ZA), (16.2, 8.62, ZA), (16.2, 8.62, 2.90)]
    )
    # the data and lights of the way from the front wall, between the rafters of the grandparents' roof on the way down to the beam
    z = 3.0
    down = [(14.9, 14.6, ZA)]
    for x in (14.9, 15.25, 15.6, 15.95, 16.3):
        z = min((p - BAY for p in roofs_at(x, 15.0).values()), key=lambda v: abs(v - z), default=z)
        down.append((x, 15.0, round(z, 3)))
    TRUNKS["G"][0] = [(14.4, 14.6, ZA), *down]
    TRUNKS["G"][1] = [down[-1], (16.3, 15.0, 2.42), (16.3, 28.5, 2.42)]
    low = lambda x, y: round(roofs_at(x, y)["water"] - BAY, 3)
    high = low(11.5, 33.45)
    # up inside the wall of the upper room, then in the lining of the roof: along the wall side, across both ends and along the beam at the water
    TRUNKS["N"].append([(10.7, 33.45, ZK), (10.95, 33.45, ZK), (10.95, 33.45, high), (11.5, 33.45, high)])
    ys = (30.6, 31.5, 32.75, 33.45, 34.3, 35.4, 37.3, 38.3, 39.15)
    TRUNKS["N"].append([(11.5, y, low(11.5, y)) for y in ys])
    across = (11.5, 12.6, 13.8, 15.0, 16.2)
    for y in (30.6, 39.15):
        TRUNKS["N"].append([(x, y, low(x, y)) for x in across])
    TRUNKS["N"].append([(16.2, y, low(16.2, y)) for y in ys])
    ys = (31.5, 32.75, 34.3, 35.4, 37.3, 38.3)
    for y in ys:
        xs = (12.2, 12.8, 13.4, 13.75)
        TRUNKS["N"].append([(11.5, y, low(11.5, y)), *((x, y, low(x, y)) for x in xs)])


def cowl(name, x, y):
    """A flashing that lies on the sheet, and the cowl on it, each following the slope. The sheet is cut under them for the duct"""
    top = lambda qx, qy: roof_z(qx, qy) + P.SHEET
    for what, half, mat, z0, z1 in (("flashing", 0.14, "Roof seam", 0.025, 0.030), ("cowl", 0.10, "Dark metal", 0.030, 0.18)):
        ring = [(x + sx * half, y + sy * half, top(x + sx * half, y + sy * half) + z0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        solids.prism("Dry", f"{name}, {what}", AIR, mat, ring, (0, 0, z1 - z0))


@functools.cache
def obstacles():
    """What no duct passes, with its box, gathered once: the home stands before the ducts are drawn. A duct begins above its flat ceiling"""
    return tuple(
        (p, extent_of(p))
        for p in solids.parts
        if p["tag"][:2] in ("05", "09", "10", "13", "14", "40") or p["name"].startswith(("Roof ", "Ceiling ", "Flat ceiling"))
    )


@functools.cache
def panels():
    return tuple(box for p, box in obstacles() if p["name"].startswith(("Solar panel", "Rail of solar panel")))


def shaded(x, y):
    """Under or beside a solar panel: a cowl does not come out there"""
    return any(box[0][0] - 0.2 < x < box[1][0] + 0.2 and box[0][1] - 0.2 < y < box[1][1] + 0.2 for box in panels())


def within_part(q, p):
    """Is q inside this prism?"""
    o, v = p["outline"], p["vec"]
    a, b, c = o[0], o[1], o[2]
    u, w = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    along = sum(n[i] * v[i] for i in range(3))
    if abs(along) < 1e-12:
        return False
    t = sum(n[i] * (q[i] - a[i]) for i in range(3)) / along
    if not 0 < t < 1:
        return False
    drop_ = max(range(3), key=lambda i: abs(n[i]))
    i, j = (k for k in range(3) if k != drop_)
    s = [q[k] - v[k] * t for k in range(3)]
    inside_ = False
    for p0, p1 in (edge for ring in (o, *p.get("holes", ())) for edge in zip(ring, ring[1:] + ring[:1])):
        if (p0[j] > s[j]) != (p1[j] > s[j]) and s[i] < p0[i] + (s[j] - p0[j]) / (p1[j] - p0[j]) * (p1[i] - p0[i]):
            inside_ = not inside_
    return inside_


def in_the_way(way, radius):
    """What a round duct along these points would pass through: timber, concrete, furniture, a panel. The sheet is cut under its flashing"""
    lo, hi = [min(q[i] for q in way) - radius for i in range(3)], [max(q[i] for q in way) + radius for i in range(3)]
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    near_ = [(p, (a, b)) for p, (a, b) in obstacles() if a[1] <= y1 and y0 <= b[1] and a[0] <= x1 and x0 <= b[0] and a[2] <= z1 and z0 <= b[2]]
    for a, b in zip(way, way[1:]):
        L = math.dist(a, b)
        d = [(b[i] - a[i]) / L for i in range(3)]
        u = (1, 0, 0) if abs(d[2]) > 0.9 else (-d[1], d[0], 0)
        lu = math.hypot(*u)
        u = [c / lu for c in u]
        w = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
        # points close enough that no board of 45 mm passes between them
        ring = [(f * math.cos(m * math.pi / 8), f * math.sin(m * math.pi / 8)) for f in (radius, radius * 0.55) for m in range(16)] + [(0, 0)]
        for k in range(int(L / 0.04) + 1):
            c = [a[i] + d[i] * min(L - 0.01, max(0.01, k * 0.04)) for i in range(3)]
            for s, t in ring:
                q = [c[i] + s * u[i] + t * w[i] for i in range(3)]
                for p, box in near_:
                    if (
                        box[0][0] <= q[0] <= box[1][0]
                        and box[0][1] <= q[1] <= box[1][1]
                        and box[0][2] <= q[2] <= box[1][2]
                        and within_part(q, p)
                        and not (p["name"].startswith("Roof ") and q[2] > (roof_z(q[0], q[1]) or -9) - 0.02)
                    ):
                        return p["name"]
    return None


def on_one_sheet(x, y, half):
    """Is the square under a cowl covered by one sheet of roofing, the same at every corner: no cowl lies on an edge, a valley or a step"""

    def covers(p, q):
        ring = [(v[0], v[1]) for v in p["outline"]]
        hit = False
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
            if (y0 > q[1]) != (y1 > q[1]) and q[0] < x0 + (q[1] - y0) / (y1 - y0) * (x1 - x0):
                hit = not hit
        return hit

    sheets = [p for p, _ in obstacles() if p["name"].startswith("Roof ")]
    under = [{p["name"] for p in sheets if covers(p, (x + i, y + j))} for i in (-half, half) for j in (-half, half)]
    return len(under[0]) == 1 and all(u == under[0] for u in under)


def duct_way(x, y, z, cx, cy, radius=0.108):
    """From a fan up through the roof near (cx, cy): straight, or first along under the rafters; the nearest such way that meets nothing"""
    spots = sorted(((0.1 * i, 0.1 * j) for i in range(-35, 36) for j in range(-35, 36)), key=lambda q: math.hypot(*q))
    seen = 0
    for dx, dy in spots:
        qx, qy = round(cx + dx, 2), round(cy + dy, 2)
        plane = roof_z(qx, qy)
        corners = [(qx + i, qy + j) for i in (-0.2, 0.2) for j in (-0.2, 0.2)]
        if plane is None or shaded(qx, qy) or not on_one_sheet(qx, qy, 0.2) or any(len(roofs_at(*c)) != 1 for c in corners):  # whole on one roof
            continue
        end = (
            qx,
            qy,
            round(min(roof_z(qx + i, qy + j) for i in (-0.08, 0.08) for j in (-0.08, 0.08)) - 0.004, 3),
        )  # no corner of the square duct over the sheet
        if math.hypot(qx - x, qy - y) < 0.01:
            ways = [[(x, y, z), end]]
        else:
            low = min(roof_z(x + (qx - x) * k / 10, y + (qy - y) * k / 10) or 99 for k in range(11)) - P.RAFTER_SEAT - radius - 0.015
            run = max(z, min(low, z + 0.3))
            ways = [[(x, y, z), (x, y, run), (qx, qy, run), end] if run > z + 0.005 else [(x, y, z), (qx, qy, z), end], [(x, y, z), end]]
            if run > z + 0.005:
                ways.append([(x, y, z), (qx, qy, z), end])
        for way in ways:
            way = [p for k, p in enumerate(way) if k == 0 or math.dist(p, way[k - 1]) > 0.02]
            seen += 1
            if in_the_way(way, radius) is None:
                return way
        if seen > 2400:
            break
    return None


def exhaust():
    def fan(thick):
        return define(
            f"Exhaust fan in a ceiling {thick * 1000:.0f} mm thick, motor and wheel come out downwards through the white grille (no hatch), quiet 25 dB(A), run-on timer and humidity sensor",
            [block("body", "Duct", -0.12, 0.12, -0.12, 0.12, thick, thick + 0.14), block("grille", "Plate", -0.15, 0.15, -0.15, 0.15, -0.012, 0.0)],
        )

    for room, ((x, y), (cx, cy), flow, cir, zone) in EXHAUSTS.items():
        # the fan moves along its ceiling until its duct has a free way to the roof
        for dx, dy in ((0, 0), (0, 0.3), (0, -0.3), (0.3, 0), (-0.3, 0), (0, 0.6), (0, -0.6), (0.6, 0), (0.9, 0), (1.2, 0), (1.5, 0), (1.5, 0.6), (1.5, -0.6)):
            x0, x1, y0, y1 = P.ROOMS[room][:4]
            if (dx or dy) and not (x0 + 0.25 <= x + dx <= x1 - 0.25 and y0 + 0.25 <= y + dy <= y1 - 0.25):
                continue  # it stays in its own room
            z = ceiling(room, y + dy)
            over_ceiling = [(x + dx, y + dy, z + 0.09), (x + dx, y + dy, z + 0.21)]
            if in_the_way(over_ceiling, 0.17):
                continue  # the motor itself would stand in a timber
            on = next((extent_of(p) for p in solids.parts if p["name"] == f"Flat ceiling, {room}"), None)  # this room's own, by its whole name
            thick = round(on[1][2] - on[0][2], 3) if on else 0.08
            way = duct_way(x + dx, y + dy, z + thick + 0.14, cx + dx, cy + dy, radius=0.09)
            if way and room == "WC at the dining place":
                # round the vent pipe at (13.60, 28.70) and short of the lining of the grandparents' roof, which begins at y 28.70
                run = (13.45, 28.58, z + thick + 0.14)
                up = (13.70, 28.58, run[2])
                top = min(roof_z(up[0] + i, up[1] + j) for i in (-0.08, 0.08) for j in (-0.08, 0.08)) - 0.004
                way = [way[0], run, up, (up[0], up[1], round(top, 3))]
            if way:
                break
        else:
            raise SystemExit(f"dry.py: no free way for the duct of {room} to the roof: move its fan or ask the roof for room")
        point(AIR, "Exhaust", fan(thick), cir, room, (x + dx, y + dy, z), (0, 0, 1), zone, 25 if flow < 30 else 40)
        for k, (a, b) in enumerate(zip(way, way[1:]), 1):
            line_solid(f"Duct of {room}, {flow} l/s, DN125, part {k}", AIR, "Duct", a, b, 0.0625)
        cowl(f"Exhaust of {room}", way[-1][0], way[-1][1])
    # hoods
    for room, (x, y), side in (("Kitchen", P.SPOTS["Hob of the kitchen"], "K"), ("Second kitchen", P.SPOTS["Hob of the second kitchen"], "D2")):
        hood = define(
            f"Rangehood 900, ducted to outside, 150 l/s boost, {room.lower()}",
            [block("body", "Board steel", -0.45, 0.45, -0.30, 0.30, 0.0, 0.08), block("neck", "Board steel", -0.10, 0.10, -0.10, 0.10, 0.08, 0.30)],
        )
        ex, ey = ((1, 0, 0), (0, 1, 0)) if room == "Kitchen" else ((0, 1, 0), (-1, 0, 0))
        place("Dry", f"Rangehood, {room}", AIR, hood, frame_to((x, y, D + 1.62), ex, ey))
        # its duct up to the ceiling is inside a chimney of the same steel, as any rangehood is bought
        solids.box(
            "Dry", f"Boxed chimney of the rangehood, {room.lower()}", AIR, "Board steel", x - 0.11, x + 0.11, y - 0.11, y + 0.11, D + 1.92, ceiling(room)
        )
    for name, spot, near_, lead in (
        ("the kitchen hood", "Hob of the kitchen", (5.6, 30.30), [(P.SPOTS["Hob of the kitchen"][1])]),
        ("the second hood", "Hob of the second kitchen", (2.6, 27.70), []),
    ):
        hx, hy = P.SPOTS[spot]
        if name == "the kitchen hood":  # over the kitchen wall in the void, then up
            first = [(hx, hy, D + 1.92), (hx, hy, 1.56), (6.0, hy, 1.56), (6.0, hy, 1.90)]  # up clear of the top plate of wall 36
        else:
            first = [(hx, hy, D + 1.92), (hx, hy, ceiling("Second kitchen") + 0.16)]
        last = duct_way(*first[-1], *near_)
        if last is None:
            raise SystemExit(f"dry.py: no free way for the duct of {name} to the roof: ask the roof for room")
        way = first[:-1] + last
        for k, (a, b) in enumerate(zip(way, way[1:]), 1):
            line_solid(f"Duct of {name}, 150 l/s, DN150, part {k}", AIR, "Duct", a, b, 0.075)
        cowl(f"Exhaust of {name}", way[-1][0], way[-1][1])


# ---------------------------------------------------------------- solar
def solar():
    """Strings from each group of panels down through the roof to the inverter. They run where nobody touches them, in steel conduit, with a mark"""
    groups = {}
    for p in solids.parts:
        if p["name"].startswith("Solar panel"):
            xs = [q[0] for q in p["outline"]]
            ys = [q[1] for q in p["outline"]]
            zs = [q[2] for q in p["outline"]]
            c = (sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs))
            key = (
                "suites, north"
                if p["name"].startswith("Solar panel north") and c[1] < 27
                else "suites, south"
                if p["name"].startswith("Solar panel south")
                else "parents and second kitchen"
            )
            groups.setdefault(key, []).append(c)
    for key, cs in groups.items():
        a = min([c for c in cs if c[0] < 5.2] or cs, key=lambda c: (c[1], abs(c[0] - 4)))
        trunk_z = ZM if a[1] < 26.5 else ZD
        # in the void above each flat ceiling, never below one; down inside the street wall of the laundry, beside its window, to the inverter
        void = lambda y: 3.08 if y < 14.9 else 2.60 if y < 26.6 else 1.88
        if key.startswith("suites"):  # the boot stands beside the seam of the roof sheet, not on it
            a = (a[0], a[1] + 0.07, a[2])
        x, y = a[0], a[1]
        way = [a, (x, y, void(y)), (2.9, y, void(y))]
        for edge, over, under in ((26.6, 1.88, 2.60), (14.9, 2.60, 3.08)):
            if way[-1][1] > edge:
                way += [(2.9, edge, over), (2.9, edge, under)]
        z = 2.22 + (0 if trunk_z == ZM else 0.05)
        way += [(2.9, 9.3, 3.08), (2.35, 9.3, 3.05), (2.35, 8.50, 3.05), (2.35, 8.50, z), (2.35, 8.30, z), (2.35, 8.30, z - 0.36), (2.10, 8.30, z - 0.36)]
        under = lambda q: round(min(q[2], (roof_z(q[0], q[1]) or 99) - BAY), 3)
        way = [way[0], *((q[0], q[1], under(q) if q[2] > 1.0 else q[2]) for q in way[1:])]
        top = roof_z(x, y) + P.SHEET
        ring = [(x + i, y + j, roof_z(x + i, y + j) + P.SHEET + 0.025) for i, j in ((-0.06, -0.06), (0.06, -0.06), (0.06, 0.06), (-0.06, 0.06))]
        solids.prism("Dry", f"Flashed boot of the solar cable, {key}, under its panels", POWER, "Roof seam", ring, (0, 0, 0.005))
        way = [(x, y, min(a[2], top + 0.03)), *way[1:]]
        for k, (p, q) in enumerate(zip(way, way[1:]), 1):
            line_solid(f"Solar cable, {key} {k}, {len(cs)} panels", POWER, "Red mark", p, q, 0.014)


# ---------------------------------------------------------------- which switch works which lamps
# A place without a switch of its own is worked from this room
SWITCHED_FROM = {
    "Trail along the water": "Dining, half outside",
    "Gate and street": "Entrance",
    "Porch": "Entrance",
    "Cars": "Entrance",
    "Drying place": "Laundry, technical",
    "Balcony": "Upper room",
    "Way of the parents": "Way of the parents",
    "Side way": "Closed way",
    "Steps to the garden": "Dining, half outside",
    "Seat wall": "Dining, half outside",
    "Terrace": "Dining, half outside",
    "Swimming pool": "Dining, half outside",
}
ALSO = {"Stair to the upper room": "Upper hall", "Lobby at the dining place": "Dining, half outside"}
GROUPS = dict(DL="ceiling", DLW="ceiling", DLK="ceiling", PD="pendants", PDT="pendants", COVE="ledge", STRIP="strip", MIR="mirror", WALL="wall")
GROUPS.update(dict(RAIL="hidden strips", POOL="pool", STEP="steps", RD="reading", NIGHT="night", FAN="fan"))
ORDER = ("ceiling", "pendants", "wall", "ledge", "strip", "mirror", "hidden strips", "steps", "pool", "fan")


def rockers_of(comp):
    m = re.search(r"(\d+) (wide rockers|gang)", comp)
    return int(m.group(1)) if m else 0  # a button for a scene has none


def switching(points):
    """points: dict(kind, id, circuit, room, at, comp) of the lamps, fans and switches.
    Returns (rockers, by, loose): {switch id: [[(group name, [ids of lamps])], ...]}, {lamp id: what works it}, groups that no rocker works"""
    switches = sorted((p for p in points if p["kind"] == "Switch" and rockers_of(p["comp"])), key=lambda p: p["id"])
    rockers = {p["id"]: [] for p in switches}
    size = {p["id"]: rockers_of(p["comp"]) for p in switches}
    by, groups, reading = {}, {}, []
    for p in sorted(points, key=lambda p: p["id"]):
        if p["kind"] not in ("Light", "Fan"):
            continue
        code = p["comp"].split()[1] if p["kind"] == "Light" else "FAN"
        key = p["kind"][0] + p["id"]
        if code in ("NIGHT", "STEP") and p["circuit"].startswith("N"):
            by[key] = "sensor"
        elif code == "RAIL" and p["circuit"].startswith("N"):
            by[key] = "dusk and sensor"
        elif code == "RD":
            reading.append(p)
        else:
            home = SWITCHED_FROM.get(p["room"], p["room"])
            name = GROUPS[code] if home == p["room"] else f"{p['room'].lower()} lights"
            groups.setdefault(home, {}).setdefault(name, []).append(key)
    for p in reading:  # at the pillow
        near = [s for s in switches if s["room"] == p["room"] and len(rockers[s["id"]]) < size[s["id"]]]
        if not near:
            groups.setdefault(p["room"], {}).setdefault("reading", []).append("L" + p["id"])
            continue
        s = min(near, key=lambda s: math.dist(s["at"], p["at"]))
        rockers[s["id"]].append([("its reading light", ["L" + p["id"]])])
    loose = []
    for room, mine in groups.items():
        here = [s["id"] for s in switches if s["room"] == room]
        order = sorted(mine, key=lambda g: (ORDER.index(g) if g in ORDER else len(ORDER), g))
        placed = set()
        for s in here:  # what is not yet worked from anywhere first, then a second place for the main groups
            for g in [g for g in order if g not in placed] + [g for g in order if g in placed]:
                if len(rockers[s]) >= size[s]:
                    break
                if any(g in [n for n, _ in r] for r in rockers[s]):
                    continue
                rockers[s].append([(g, mine[g])])
                placed.add(g)
        for g in [g for g in order if g not in placed]:  # no rocker left: it goes on with the ceiling lights at the door
            own = [r for s in here for r in rockers[s] if r[0][0] != "its reading light"]
            if own:
                own[0].append((g, mine[g]))
            else:
                loose.append(f"{room}: {g}")
    for s, rows in rockers.items():
        for r in rows:
            for _, lamps in r:
                for key in lamps:
                    by.setdefault(key, [])
                    if isinstance(by[key], list) and "S" + s not in by[key]:
                        by[key].append("S" + s)
    for s in switches:  # at the foot of the stair and in the lobby there is no lamp of their own: a second place for the lights they lead to
        other = ALSO.get(s["room"])
        if other and not rockers[s["id"]]:
            mine = [r for t in switches if t["room"] == other for r in rockers[t["id"]] if r[0][0] != "its reading light"]
            rockers[s["id"]] = [[(f"{other.split(',')[0].lower()} {n}", lamps) for n, lamps in r] for r in mine[: size[s["id"]]]]
            for r in rockers[s["id"]]:
                for _, lamps in r:
                    for key in lamps:
                        if "S" + s["id"] not in by[key]:
                            by[key].append("S" + s["id"])
    by = {k: ", ".join(v) if isinstance(v, list) else v for k, v in by.items()}
    return rockers, by, loose


def as_furnished(use):
    """What only one way of furnishing the home needs. Drawn after all others, so that no other point changes its number"""
    if use == "family":  # the bed upstairs takes two sleepers, each with a socket
        on_wall(PLATES, "Socket", SOCKET(), "P27", "Upper room", "w", 34.85, 0.60, "U", 100)
    if use == "family":  # above the table and under the sill, at its far end, where a hand gets to it from the end of the table
        on_wall(PLATES, "Socket", SOCKET(), "P11", "Suite 1", "w", 17.18, 0.86, "S", 200)
    if use != "adults":  # a desk, or the television of the apartment, in the corner of suite 1
        on_wall(NET, "Data", DATA(2), "IT1", "Suite 1", "s", 2.45, 1.00 if use == "work" else 0.30, "S")


def suite_nights():
    """A low amber lamp with its sensor on the way from each suite's bed to its bath and its door, however the suite is furnished.
    Drawn after all others, so that no other point changes its number"""
    # suite 1: beside the bed, and on both walls between its doors and the wardrobe; no lamp in a door or behind an open leaf.
    # Suite 2: before its door, and beside the bed
    for r, places in (("Suite 1", (("e", 16.00), ("w", 18.55), ("e", 18.65))), ("Suite 2", (("e", 22.35), ("e", 24.90)))):
        for side, s in places:
            wall_light("NIGHT", "N11", r, side, s, 0.30, "S")


def build(use="adults"):
    POINTS.clear()
    seen.cache_clear()
    obstacles.cache_clear()
    panels.cache_clear()
    FLATS.clear()
    THIN.clear()
    PARTS_N.clear()
    BOARDS.clear()
    circuits()
    laundry()
    helper()
    reception()
    guests()
    grandparents()
    closed_way()
    suite(1, use)
    suite(2, use)
    small_baths(use)
    parents()
    second_kitchen()
    kitchen()
    living()
    dining()
    upper(use)
    outside()
    plant()
    fan_points()
    alarms()
    network()
    trail_seat_light()
    as_furnished(use)
    suite_nights()
    extra_units()
    found = units()
    exhaust()
    roof_runs()
    cables()
    breakers()
    refrigerant(found)
    condensate(found)
    solar()
    cooling_clear()  # before the sleeves: they are cast where the lines end up
    sleeves()
    cables_clear()
