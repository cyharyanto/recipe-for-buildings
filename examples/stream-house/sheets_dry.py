#!/usr/bin/env python3
"""The sheets of power, light, network, alarms, cooling and air of the stream house, A3: what an electrician wires the house from.

  python3 sheets_dry.py MODEL.json OUT.pdf      draws them alone and runs the layout test

make(model, results) adds them to the set that somebody else binds. Every point on a plan and every line of a schedule is read from the model:
the marks, the heights, the circuits, which rocker works which lamps (dry.switching), the cables and their ways (dry_checks.paths), the
pipes and the free space round the outdoor units. Plans are in two halves at 1:75 on the grid axes of the structure.
"""

import collections
import copy
import hashlib
import json
import math
import pathlib
import re
import sys
import textwrap

import climate
import dry
import dry_checks as C
import evidence
import plan as P
from revision import REVISION
import sheet
from sheet import BLUE, BROWN, GREEN, GREY, INK, RED
from sheets_kit import BODY, HALVES, Model, Plan, head, new, notes, shadow, table

AMBER, PALE = "#b9771d", "#eef1f3"
# ---- the plan of the whole plot at 1:150, which the sheets of water draw on too
K = 1000 / 150
X0, Y0 = 34, 274
at = lambda x, y: (X0 + y * K, Y0 - x * K)  # the street on the left, the sea on the right
upstairs = lambda p: p["at"][2] > P.U - 0.2 and P.W2 - 0.1 < p["at"][0] < P.E0 + 0.1 and 28.0 < p["at"][1] < 40.2
UPPER = ("Upper room", "Upper hall", "Upper bath", "Balcony")


def base(s):
    """Walls with their openings"""
    s.rect(*at(P.WIDE, 0), 50 * K, P.WIDE * K, w=0.4, c=GREY)
    for x0, x1, y0, y1, _ in P.SWIM and [(*P.SWIM[:2], *P.SWIM[2:], 0)]:
        s.rect(*at(x1, y0), (y1 - y0) * K, (x1 - x0) * K, fill="#dceef3", w=0.15, c=BLUE)
    for y0, y1, _ in P.POOLS:
        for g in getattr(P.stream(y0, y1), "geoms", [P.stream(y0, y1)]):
            if g.geom_type == "Polygon" and not g.is_empty:
                s.poly([at(*c) for c in g.exterior.coords[:-1]], fill="#dceef3", w=0.1, c=BLUE)
    for x0, x1, y0, y1 in wall_pieces(lambda w: w.floor < P.U - 0.5):
        s.rect(*at(x1, y0), (y1 - y0) * K, (x1 - x0) * K, fill="#c9c9c4", w=0.08, c=GREY)


def wall_pieces(keep):
    for w in P.WALLS:
        if not keep(w):
            continue
        holes = sorted((a, b) for a, b, sill, head_, what in w.openings if sill < 1.2 < head_)
        span, k = [], w.a
        for a, b in holes:
            span.append((k, a))
            k = b
        span.append((k, w.b))
        for a, b in span:
            if b - a >= 0.05:
                yield (a, b, w.lo, w.lo + w.t) if w.way == "x" else (w.lo, w.lo + w.t, a, b)


SHORT = {"Laundry, technical": "Laundry", "Parents' bath, dressing": "Dressing", "Dining, half outside": "Dining", "WC at the dining place": "WC"}


def names(s, small=False):
    for n, (x0, x1, y0, y1, _) in P.ROOMS.items():
        if n in UPPER:
            continue
        x, y = at((x0 + x1) / 2, (y0 + y1) / 2)
        if (x1 - x0) * K > 8 and (y1 - y0) * K > 10:
            s.text(x, y, SHORT.get(n, n), 2.0, ha="center", c=GREY, bg=True)


def segments(data, pattern):
    r = re.compile(pattern)
    for p in data["parts"]:
        if r.search(p["name"]):
            o, v = p["outline"], p["vec"]
            a = [sum(q[i] for q in o) / len(o) for i in range(3)]
            yield p["name"], a, [a[i] + v[i] for i in range(3)]


# ---------------------------------------------------------------- what the electrician reads from the model
MARK = dict(Switch="S", Socket="G", Outlet="G", Isolator="I", Charger="EV", Motor="M", Data="D", Point="AP", Camera="CAM", Smoke="SA")
MARK.update(Heat="HA", Sensor="PIR", Call="CB", Bell="BL", Chime="CH", Intercom="IC", Fan="F", Light="", Exhaust="EX")
LAMP_NAME = dict(
    DL="downlight",
    DLW="downlight, wet places",
    DLK="downlight over bench",
    RD="reading light",
    PD="pendant",
    PDT="dome over the long table",
    MIR="mirror light",
    RAIL="hidden strip",
    STEP="step light",
    NIGHT="night light",
    WALL="wall light, down",
    POOL="pool light 12 V",
    COVE="ledge light",
    STRIP="strip under shelf",
)


def plain(comp):
    return comp.split(",")[0]


class Wiring:
    """The points with their marks, the circuits with their cables and ways, the rockers with their lamps"""

    def __init__(w, data):
        m = C.Model(copy.deepcopy(data))
        w.model, w.kit = m, Model(data)
        w.points = []
        for p in m.points:
            q = dict(p, at=[p["M"][r][3] for r in range(3)])
            q["code"] = p["comp"].split()[1] if p["kind"] == "Light" else ""
            w.points.append(q)
        for i in data["instances"]:  # what dry.py names outside the pattern of the checks: chime, intercom
            found = re.match(r"^(Chime|Intercom|Bell|Motor|Outlet) (\d+) \[(\w+)\] (.*)$", i["name"])
            if found and not any(p["name"] == i["name"] for p in w.points):
                at_ = [i["M"][r][3] for r in range(3)]
                w.points.append(dict(kind=found[1], id=found[2], circuit=found[3], room=found[4], at=at_, comp=i["comp"], name=i["name"], code=""))
        w.points.sort(key=lambda p: (p["kind"], p["id"]))
        for p in w.points:
            p["key"] = p["kind"][0] + p["id"] if p["kind"] in ("Light", "Fan") else p["kind"] + p["id"]
            p["mark"] = MARK.get(p["kind"], p["kind"][0]) + str(int(p["id"]))
        w.rockers, w.by, w.loose = dry.switching(w.points)
        mark_of = {p["key"]: p["mark"] for p in w.points}
        sw = {p["id"]: p["mark"] for p in w.points if p["kind"] == "Switch"}
        w.mark_of = mark_of
        for p in w.points:
            if p["kind"] in ("Light", "Fan"):
                got = w.by.get(p["key"], "")
                p["by"] = re.sub(r"S(\d+)", lambda g: sw.get(g[1], g[0]), got)
        w.far, w.sub = C.paths(m)
        w.circuits = []
        for name, b in m.breakers.items():
            text = next(q["name"] for q in data["parts"] if q["name"].startswith(f"Breaker [{name}]"))
            what = text.split(" on " + b["board"] + ", ")[1]
            amps = C.design_current(m, name)
            far = w.far.get(name)
            vd = None
            if far is not None:
                vd = C.MV[b["mm2"]] * amps * far / 1000 / 230 * 100 * (0.5 if b["phase"] == 123 else 1.0)
                if b["board"] in C.SUBMAIN and w.sub[b["board"]] is not None:
                    mm2, a = C.SUBMAIN[b["board"]]
                    vd += C.MV[mm2] * 0.866 * a * 0.6 * w.sub[b["board"]] / 1000 / 400 * 100
            total = sum(math.dist(a, c) for n, a, c in segments(data, r"^Conduit \d+ \{") if name in n.split("{")[1][:-1].split(","))
            mine = [p for p in w.points if p["circuit"] == name]
            rooms = list(dict.fromkeys(p["room"] for p in mine))
            w.circuits.append(dict(b, name=name, what=what, amps_used=amps, far=far, vd=vd, total=total, count=len(mine), rooms=rooms))

    def height(w, p):
        x, y, z = p["at"]
        if p["room"] in dry.FLOOR:
            return f"{z - dry.FLOOR[p['room']]:.2f}"
        return f"RL {z:+.2f}"


def floor_z(p):
    return dry.FLOOR.get(p["room"])


# ---------------------------------------------------------------- signs
def symbol(s, p, q):
    """One sign for each kind, the same on every sheet; see the legend. Returns half its size"""
    x, y = q
    k, c = p["kind"], p.get("code", "")
    if k == "Light":
        col = AMBER if c in ("STEP", "NIGHT", "RAIL", "WALL") else INK
        if c in ("RAIL", "COVE", "STRIP"):
            s.rect(x - 2.4, y - 0.7, 4.8, 1.4, fill="#f3d9a4" if c == "RAIL" else "#fff3c4", w=0.2, c=col)
        elif c in ("PD", "PDT"):
            s.circ(x, y, 2.0, w=0.35, c=col)
            s.circ(x, y, 0.6, fill=col, w=0.1, c=col)
        elif c in ("STEP", "NIGHT"):
            s.poly([(x - 1.3, y - 1.0), (x + 1.3, y - 1.0), (x, y + 1.3)], fill=col, w=0.1, c=col)
        elif c == "WALL":
            s.rect(x - 1.1, y - 1.1, 2.2, 2.2, fill=col, w=0.1, c=col)
        elif c == "RD":
            s.circ(x, y, 1.3, w=0.35, c=col)
            s.line(x - 0.9, y - 0.9, x + 0.9, y + 0.9, w=0.3)
        else:
            s.circ(x, y, 1.3, w=0.35, c=col)
            s.line(x - 1.3, y, x + 1.3, y, w=0.15, c=col)
    elif k == "Switch":
        s.circ(x, y, 0.9, fill=INK, w=0.1)
        s.line(x, y, x + 2.0, y + 2.0, w=0.3)
    elif k in ("Socket", "Outlet"):
        s.rect(x - 1.2, y - 1.2, 2.4, 2.4, fill="#ffffff", w=0.35, c=BLUE)
        s.line(x - 1.2, y, x + 1.2, y, w=0.25, c=BLUE)
    elif k in ("Isolator", "Charger", "Motor"):
        s.rect(x - 1.3, y - 1.3, 2.6, 2.6, fill=BROWN, w=0.15, c=BROWN)
    elif k == "Data":
        s.poly([(x - 1.3, y - 1.0), (x + 1.3, y - 1.0), (x, y + 1.3)], w=0.35, c=GREEN)
    elif k == "Point":
        s.circ(x, y, 1.9, w=0.45, c=GREEN)
        s.circ(x, y, 0.7, fill=GREEN, w=0.1, c=GREEN)
    elif k == "Camera":
        s.poly([(x - 1.6, y - 1.2), (x + 1.6, y), (x - 1.6, y + 1.2)], fill=GREEN, w=0.1, c=GREEN)
    elif k in ("Smoke", "Heat"):
        s.circ(x, y, 1.7, fill="#ffffff" if k == "Smoke" else "#f1b0a8", w=0.45, c=RED)
    elif k == "Sensor":
        s.circ(x, y, 0.9, w=0.35, c=GREEN)
        s.circ(x, y, 1.7, w=0.2, c=GREEN)
    elif k in ("Call", "Bell", "Chime", "Intercom"):
        s.circ(x, y, 1.4, fill=RED, w=0.1, c=RED)
    elif k == "Fan":
        for a in (0, 2.094, 4.189):
            s.line(x, y, x + 2.6 * math.cos(a), y + 2.6 * math.sin(a), w=0.6, c=GREY)
        s.circ(x, y, 0.8, fill="#ffffff", w=0.3)
    elif k == "Board":
        s.rect(x - 2.2, y - 1.0, 4.4, 2.0, fill=INK, w=0.2)
    return 2.2


L = lambda code: dict(kind="Light", code=code)
Kd = lambda kind: dict(kind=kind, code="")


def legend(s, x, y, items, wide=52, step=6.0):
    for n, (p, text) in enumerate(items):
        xx, yy = x + wide * (n % 2), y - step * (n // 2)
        symbol(s, p, (xx + 3, yy))
        s.text(xx + 7, yy, text)
    return y - step * ((len(items) + 1) // 2)


# ---------------------------------------------------------------- the plans
def room_box(v, data):
    """Walls, furniture faintly, and the walls solid on top"""
    for p in data.kit.parts:
        if p["tag"].startswith("09") and p["hi"][2] < P.U - 0.3 and min(p["hi"][:2] - p["lo"][:2]) > 0.12:
            v.shape(shadow(p), fill=None, w=0.07, c="#b9b9b3")
    for x0, x1, y0, y1 in wall_pieces(lambda w: w.floor < P.U - 0.5):
        v.shape(rect(x0, y0, x1, y1), fill="#c9c9c4", w=0.12, c=GREY)


def rect(x0, y0, x1, y1):
    from shapely.geometry import box

    return box(x0, y0, x1, y1)


RINGS = [(0, 0)] + [
    (r * math.cos(a), r * math.sin(a))
    for r in (4.2, 6.0, 8.2, 11.0, 14.0, 18.0, 23.0)
    for a in (math.radians(d) for d in (0, 180, 90, 270, 35, 145, 215, 325, 60, 120, 240, 300))
]


def label(v, q, text, c=INK, rings=RINGS):
    """The mark beside its sign, where no other word or sign is; a thin lead back to the sign if it had to go far"""
    x, y = q
    got = v.words.put(x, y, text, BODY, tries=[(dx, dy) for dx, dy in rings[1:]], force=False, c=c, bg=True)
    if got is None:
        got = v.words.put(x, y, text, BODY, tries=[(dx * 1.8, dy * 1.8) for dx, dy in rings[1:]], force=True, c=c, bg=True) or (x + 4, y + 4)
    if math.dist(got, q) > 7.0:
        v.s.line(x, y, x + (got[0] - x) * 0.55, y + (got[1] - y) * 0.55, w=0.1, c=GREY)


def room_names(v, half_names, extra=lambda n: ""):
    for n, (x0, x1, y0, y1, _) in P.ROOMS.items():
        if n in half_names:
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            if v.has(x, y):
                t = SHORT.get(n, n) + extra(n)
                v.words.put(*v.P(x, y), t, BODY, tries=[(0, 0), (0, 7), (0, -7), (8, 0), (-8, 0), (0, 13), (0, -13)], force=True, c="#6b6b66", bg=True)


def plan_half(no, title, w, half, kinds, entries, heading, text, link=False, circuit_of=None, below=None):
    """One half of the home at 1:75 with every point of these kinds, each with its mark"""
    s = new(no, title, "1:75")
    head(s, 14, 284, title)
    name, ys = HALVES[half]
    v = Plan(s, 34, 46, 75, ys)
    room_box(v, w)
    here = [p for p in w.points if p["kind"] in kinds and not upstairs(p) and v.has(p["at"][0], p["at"][1])]
    if link:
        links(v, w, here)
    for p in here:
        q = v.P(*p["at"][:2])
        r = symbol(s, p, q)
        v.words.block(q[0] - r + 0.4, q[1] - r + 0.4, q[0] + r - 0.4, q[1] + r - 0.4)
    v.grid()
    extra = (lambda n: "\n" + circuit_of(n)) if circuit_of else (lambda n: "")
    room_names(v, [n for n in P.ROOMS if n not in UPPER], extra)
    for p in here:
        label(v, v.P(*p["at"][:2]), p["mark"], c=RED if p["kind"] == "Switch" else INK)
    s.text(v.ox, 37, "< street" if half == 0 else "< street half", bold=True)
    s.text(v.ox + v.w, 37, "sea half >" if half == 0 else "sea >", ha="right", bold=True)
    x = v.ox + v.w + 10
    y = head(s, x, 268, "Signs", wrap=405 - x)
    y = legend(s, x, y, entries, wide=(405 - x) / 2)
    y = head(s, x, y - 3, heading, wrap=405 - x)
    y = notes(s, x, y, text, 405 - x)
    if below:
        below(s, w, here, x, y)
    return s


def links(v, w, here):
    """A dashed line from a switch to the lamps it works, lamp to lamp by the shortest hop; one line for each rocker"""
    by_key = {p["key"]: p for p in w.points}
    drawn = set()
    for p in here:
        if p["kind"] != "Switch":
            continue
        for k, rocker in enumerate(w.rockers.get(p["id"], [])):
            keys = [key for _, lamps in rocker for key in lamps]
            if tuple(keys) in drawn:  # a second place for the same lamps: its mark stands in their schedule
                continue
            drawn.add(tuple(keys))
            left = [by_key[key] for key in keys if key in by_key and by_key[key]["kind"] == "Light"]
            left = [q for q in left if v.has(*q["at"][:2]) and not upstairs(q)]
            here_ = p["at"][:2]
            while left:
                n = min(left, key=lambda q: math.dist(q["at"][:2], here_))
                if math.dist(n["at"][:2], here_) < 7.0:
                    v.s.line(*v.P(*here_), *v.P(*n["at"][:2]), w=0.13, c="#8a8a84", st=(0, (3, 2)))
                here_ = n["at"][:2]
                left.remove(n)


def aloft(a, b):
    """A run that belongs to the upper floor: it is drawn on its sheet, not on the plans of the halves"""
    return upstairs(dict(at=a)) and upstairs(dict(at=b)) and min(a[2], b[2]) > P.U - 0.1


def runs(w, keys):
    """The marks of these lamps and fans, numbers that follow each other written as one run"""
    marks = sorted({w.mark_of[k] for k in keys}, key=lambda m: (m.rstrip("0123456789"), int(re.sub(r"\D", "", m))))
    out = []
    for m in marks:
        n, pre = int(re.sub(r"\D", "", m)), m.rstrip("0123456789")
        if out and out[-1][0] == pre and n == out[-1][2] + 1:
            out[-1][2] = n
        else:
            out.append([pre, n, n])
    return ",".join(f"{p}{a}" if a == b else f"{p}{a}-{b}" for p, a, b in out)


def columns(s, x, y, width, ncol, items, floor=34):
    """Short entries in columns, read down and then across. Returns what did not fit"""
    rows = int((y - floor) / 4.3)
    for k, t in enumerate(items[: rows * ncol]):
        s.text(x + (k // rows) * width / ncol, y - 4.3 * (k % rows), t)
    return items[rows * ncol :]


def switch_lines(w, switches, width):
    out = []
    for p in switches:
        mine = w.rockers.get(p["id"])
        parts = [f"{k} = {runs(w, [key for _, ls in r for key in ls])}" for k, r in enumerate(mine or [], 1)]
        text = ";  ".join(parts) if parts else "one button: all out"
        for j, t in enumerate(textwrap.wrap(text, int((width - 12) / (BODY * 0.56)))):
            out.append((p["mark"] if j == 0 else "", t))
    return out


def side_switches(s, w, here, x, y):
    y = head(s, x, y - 3, "Switches: rocker = lamps, fans", wrap=405 - x)
    for mark, t in switch_lines(w, sorted((p for p in here if p["kind"] == "Switch"), key=lambda p: p["id"]), 405 - x):
        if y < 34:
            break
        s.text(x, y, mark, bold=True)
        s.text(x + 11, y, t)
        y -= 4.3


def side_outlets(s, w, here, x, y):
    mine = sorted(
        (p for p in here if p["kind"] in ("Socket", "Outlet", "Isolator", "Charger", "Motor")), key=lambda p: (p["mark"].rstrip("0123456789"), int(p["id"]))
    )
    y = head(s, x, y - 3, "Outlets: mark, height m, circuit", wrap=405 - x)
    columns(s, x, y, 405 - x, 3, [f"{p['mark']}  {w.height(p)}  {p['circuit']}" for p in mine])


def upper_sheet(no, w):
    s = new(no, "Upper floor: light, switches, power, data, alarms", "1:50")
    for title, kinds, link, oy in (
        ("Light and switching", ("Light", "Switch", "Fan", "Sensor"), True, 160),
        ("Power, data and alarms", ("Socket", "Outlet", "Isolator", "Data", "Point", "Smoke", "Board"), False, 36),
    ):
        head(s, 14, oy + 124, title)
        v = Plan(s, 34, oy, 50, (28.4, 40.4), (6.3, 11.4))
        for x0, x1, y0, y1 in wall_pieces(lambda wl: wl.floor >= P.U - 0.5):
            v.shape(rect(x0, y0, x1, y1), fill="#c9c9c4", w=0.12, c=GREY)
        here = [p for p in w.points if p["kind"] in kinds and upstairs(p)]
        if link:
            drawn, by_key = set(), {p["key"]: p for p in w.points}
            for p in here:
                for rocker in w.rockers.get(p["id"], []) if p["kind"] == "Switch" else []:
                    keys = tuple(key for _, lamps in rocker for key in lamps)
                    if keys in drawn:
                        continue
                    drawn.add(keys)
                    at_ = p["at"][:2]
                    left = [by_key[key] for key in keys if key in by_key and by_key[key]["kind"] == "Light" and upstairs(by_key[key])]
                    while left:
                        n = min(left, key=lambda q: math.dist(q["at"][:2], at_))
                        v.s.line(*v.P(*at_), *v.P(*n["at"][:2]), w=0.13, c="#8a8a84", st=(0, (3, 2)))
                        at_ = n["at"][:2]
                        left.remove(n)
        for p in here:
            q = v.P(*p["at"][:2])
            size = symbol(s, p, q)
            v.words.block(q[0] - size + 0.4, q[1] - size + 0.4, q[0] + size - 0.4, q[1] + size - 0.4)
        room_names(v, UPPER)
        for p in here:
            label(v, v.P(*p["at"][:2]), p["mark"], c=RED if p["kind"] == "Switch" else INK)
        (side_switches if link else side_outlets)(s, w, here, v.ox + v.w + 12, oy + 124)
    y = head(s, 292, 66, "Upper floor", wrap=112)
    notes(
        s,
        292,
        y,
        ["Cables from DB-D inside the wall at the head of the stair, then above the flat ceiling.", "Stair lights under the treads: sheet of the sea half."],
        112,
    )


def site_sheet(no, w):
    """The whole plot at 1:150: what stands outside the two halves, and the ways in the ground"""
    s = new(no, "Whole plot: outside lights, power and the cables in the ground", "1:150")
    base(s)
    names_ = [n for n in P.ROOMS if n not in UPPER]
    for n in names_:
        x0, x1, y0, y1, _ = P.ROOMS[n]
        if (x1 - x0) * K > 12 and (y1 - y0) * K > 22:
            s.text(*at((x0 + x1) / 2, (y0 + y1) / 2), SHORT.get(n, n), c=GREY, ha="center")
    ground = [(n, a, b) for n, a, b in segments(w.kit.data, r"^Conduit \d+ \{") if a[2] < -0.2 and b[2] < -0.2]
    for _, a, b in ground:
        s.line(*at(*a[:2]), *at(*b[:2]), w=0.3, c="#8a5a2a", st=(0, (4, 2)))
    out = [
        p
        for p in w.points
        if not upstairs(p) and (p["room"] not in P.ROOMS or p["at"][1] < HALVES[0][1][0] or p["at"][1] > HALVES[1][1][1] or p["at"][0] > 16.0)
    ]
    out = [p for p in out if p["kind"] != "Board"]
    words = sheet_words(s)
    for n, c, lo, hi in units_of(w):
        if n.startswith("Outdoor"):
            (ax, ay), (bx_, by_) = at(hi[0], lo[1]), at(lo[0], hi[1])
            s.rect(ax, ay, bx_ - ax, by_ - ay, fill="#777777", w=0.2)
            words.put((ax + bx_) / 2 + 10, (ay + by_) / 2, f"outdoor {n[-1]}", BODY, tries=[(0, 0), (0, 5), (0, -5), (8, 0)], force=True)
    for p in out:
        q = at(*p["at"][:2])
        symbol(s, p, q)
        words.block(q[0] - 1.6, q[1] - 1.6, q[0] + 1.6, q[1] + 1.6)
    v = type("V", (), dict(words=words, s=s))
    for p in out:
        label(v, at(*p["at"][:2]), p["mark"])
    s.text(34, 280, "< street", bold=True)
    s.text(34 + 50 * K, 280, "sea >", bold=True, ha="right")
    y = head(s, 14, 118, "Outside")
    y = legend(
        s,
        14,
        y,
        [
            (L("WALL"), "wall light, down"),
            (L("STEP"), "step light"),
            (L("RAIL"), "strip under rail or tread"),
            (L("POOL"), "pool light 12 V"),
            (Kd("Sensor"), "sensor"),
            (Kd("Socket"), "socket, IP56"),
            (Kd("Isolator"), "isolator, IP66, charger"),
            (Kd("Camera"), "camera"),
        ],
        wide=62,
    )
    s.line(16, y - 1, 30, y - 1, w=0.4, c="#8a5a2a", st=(0, (4, 2)))
    s.text(33, y - 1, "conduit in the ground or under paving")
    y = head(s, 190, 118, "In the ground")
    notes(
        s,
        190,
        y,
        [
            "Heavy-duty orange conduit, 500 deep under lawn and paving, marker tape above (AS/NZS 3000 underground wiring, assumed). Beside a water, sewer or storm water pipe "
            "100 clear, as drawn; beside pipes above DN65 a guide asks 300, to be settled before anybody digs.",
            "Beside the ramps: conduit under the way, up through the bore of the rail's post to the lamp in the rail; glands at the foot, no joint below ground.",
            "Pumps, pool and sewage from DB-P on 30 mA; lamps in the pool are 12 V from a transformer at DB-P, outside the water zones.",
            "Nothing outside looks up, to a neighbour or to the sea; night and step lights by sensor and dusk cell.",
        ],
        210,
    )


def sheet_words(s):
    from draw import Words

    return Words(s)


BOARD_COLOUR = {"MSB": INK, "DB-S": "#1f5fa8", "DB-D": "#2e7d4f", "DB-P": "#8a5a2a"}


def way_half(no, w, half):
    """Where each circuit runs: conduits by board, the circuit written where it ends"""
    title = f"Cable ways, {HALVES[half][0]}"
    s = new(no, title, "1:75")
    head(s, 14, 284, title)
    v = Plan(s, 34, 46, 75, HALVES[half][1])
    room_box(v, w)
    board_of = {c["name"]: c["board"] for c in w.circuits}
    for n, a, b in segments(w.kit.data, r"^Conduit \d+ \{"):
        if aloft(a, b):
            continue
        circuits = n.split("{")[1][:-1].split(",")
        boards = [board_of.get(c, "MSB") for c in circuits if not c.startswith("SUB")]
        col = BOARD_COLOUR[collections.Counter(boards).most_common(1)[0][0] if boards else "MSB"]
        under = a[2] < -0.2 and b[2] < -0.2 and min(a[2], b[2]) < (-1.4 if a[1] > 28 else -0.4)
        g = rect(*v.window.bounds[:2], *v.window.bounds[2:]).intersection(line_of(a, b))
        if not g.is_empty and g.geom_type == "LineString":
            (p0, p1) = g.coords[0], g.coords[-1]
            v.s.line(*v.P(*p0), *v.P(*p1), w=min(0.9, 0.16 + 0.04 * len(circuits)), c=col, st=(0, (4, 2)) if under else "-")
    for n, a, b in segments(w.kit.data, r"^Data conduit \d+ \{"):
        g = v.window.intersection(line_of(a, b))
        if not g.is_empty and g.geom_type == "LineString" and not aloft(a, b):
            v.s.line(*v.P(*g.coords[0]), *v.P(*g.coords[-1]), w=0.2, c="#c0508a", st=(0, (1.5, 1.5)))
    for p in w.points:
        if p["kind"] == "Board" and v.has(*p["at"][:2]):
            symbol(s, p, v.P(*p["at"][:2]))
    v.grid()
    done = set()
    for p in w.points:  # the circuit at the first point of each room that it reaches
        k = (p["circuit"], p["room"])
        if k in done or upstairs(p) or p["kind"] in ("Data", "Point", "Camera", "Board") or not v.has(*p["at"][:2]):
            continue
        done.add(k)
        q = v.P(*p["at"][:2])
        s.circ(*q, 0.7, fill=BOARD_COLOUR.get(board_of.get(p["circuit"]), INK), w=0.1)
        label(v, q, p["circuit"], c=BOARD_COLOUR.get(board_of.get(p["circuit"]), INK))
    for p in w.points:
        if p["kind"] == "Board" and v.has(*p["at"][:2]):
            label(v, v.P(*p["at"][:2]), p["name"].split("[")[0].strip() if "name" in p else "board")
    for name, (bx, by) in (("MSB", (2.1, 7.12)), ("DB-S", (6.62, 26.9)), ("DB-D", (6.62, 27.6)), ("DB-P", (1.95, 35.1))):
        if v.has(bx, by, -0.3):
            q = v.P(bx, by)
            s.rect(q[0] - 2.2, q[1] - 1.0, 4.4, 2.0, fill=BOARD_COLOUR[name], w=0.2)
            label(v, q, name, c=BOARD_COLOUR[name])
    x = v.ox + v.w + 10
    y = head(s, x, 268, "Ways", wrap=405 - x)
    for name, col, st in (
        ("from MSB", BOARD_COLOUR["MSB"], "-"),
        ("from DB-S", BOARD_COLOUR["DB-S"], "-"),
        ("from DB-D", BOARD_COLOUR["DB-D"], "-"),
        ("from DB-P", BOARD_COLOUR["DB-P"], "-"),
        ("data, Cat 6A", "#c0508a", (0, (1.5, 1.5))),
        ("in the ground", INK, (0, (4, 2))),
    ):
        s.line(x, y, x + 12, y, w=0.5, c=col, st=st)
        s.text(x + 15, y, name)
        y -= 5.5
    y = head(s, x, y - 3, "How to run them", wrap=405 - x)
    notes(
        s,
        x,
        y,
        [
            "Level runs above the flat ceilings and between the rafters; down inside walls, straight above or below the box; never slantwise in a wall.",
            "A thicker line carries more cables. Cable sizes, lengths and voltage drop: the circuit schedule.",
            "Timbers are drilled at mid depth, holes of 25 or less, never notched at an edge. Cores of block walls are filled after the conduits are in.",
            "Light and power are never in one box with data; 50 apart where they run side by side.",
        ],
        405 - x,
    )


def line_of(a, b):
    from shapely.geometry import LineString

    return LineString([a[:2], b[:2]]) if math.dist(a[:2], b[:2]) > 1e-3 else LineString()


# ---------------------------------------------------------------- the whole supply in one figure
def block(s, x, y, w, h, title, lines=(), fill=PALE, edge=INK):
    s.rect(x, y, w, h, fill=fill, w=0.45, c=edge)
    s.text(x + 2.5, y + h - 4.5, title, 3.4, bold=True, bg=True)
    yy = y + h - 10
    for t in lines:
        for q in textwrap.wrap(t, int((w - 5) / (BODY * 0.54))):
            s.text(x + 2.5, yy, q, bg=True)
            yy -= 4.4


def wire(s, pts, label_="", where=None, c=INK, st="-"):
    s.pl(pts, w=0.7, c=c, st=st)
    if label_:
        s.text(*where, label_, c=c, bg=True, ha="center")


def supply_sheet(no, w, res):
    s = new(no, "The whole supply: street and sun to battery and boards", "no scale")
    head(s, 14, 284, "From the street and the sun to every circuit, and what runs when the grid is gone")
    kwp = sum(1 for p in w.kit.parts if p["name"].startswith("Solar panel") and p["name"].split()[-1].isdigit())
    ess = [c for c in w.circuits if c["essential"]]
    block(s, 14, 226, 74, 38, "Street", ["underground, 400/230 V, 3 phases and neutral", "service fuse by the network"])
    block(s, 112, 226, 74, 38, "Meter box at the gate", ["import and export meter", "main switch 100 A, 3 poles", "16 mm2 to the main board"])
    block(s, 14, 172, 74, 38, "Generator inlet", ["32 A, 3 phases, IP66", "portable diesel 15 kVA", "only with the main switch off: interlock"])
    block(
        s,
        210,
        186,
        92,
        78,
        "MSB, room for the machines",
        [
            "100 A main switch",
            "surge protection type 1+2",
            "MEN link and main earth bar; one electrode; slab and pile steel bonded",
            "change-over, mechanical interlock",
            "essential bar on the inverter",
            "30 mA on every final circuit",
        ],
    )
    block(
        s,
        326,
        226,
        78,
        38,
        f"Sun: {kwp} panels, {kwp * climate.G['panel'] / 1000:.1f} kWp",
        ["3 strings, DC isolators at the roof cable's end", "frames earthed; fixings for wind region C"],
        "#fbf1d8",
    )
    block(s, 326, 174, 78, 40, "Hybrid inverter, 15 kW, 3 phases", ["island capable, AS 4777.2", "keeps its own earth link without the grid"], "#fbf1d8")
    block(s, 326, 122, 78, 40, "Battery 3 x 20 kWh LFP", ["54 kWh usable", "own isolator, 600 clear of exits, non-combustible wall behind"], "#fbf1d8")
    wire(s, [(88, 245), (112, 245)])
    wire(s, [(186, 245), (210, 245)], "16 mm2", (198, 249.5))
    wire(s, [(88, 191), (196, 191), (196, 210), (210, 210)], "32 A", (140, 195.5))
    wire(s, [(326, 245), (315, 245), (315, 200), (326, 200)], "DC", (319, 222), AMBER)
    wire(s, [(365, 174), (365, 162)], "DC", (372, 168), AMBER)
    wire(s, [(326, 188), (302, 188)], "AC", (314, 192.5))
    n = {b: sum(1 for c in w.circuits if c["board"] == b) for b in ("MSB", "DB-S", "DB-D", "DB-P")}
    subs = [
        ("DB-S", "suites and closed way", "10 mm2, 63 A"),
        ("DB-D", "sea end, kitchen, upper floor", "16 mm2, 63 A"),
        ("DB-P", "ponds, pool, sewage", "10 mm2, 40 A"),
        ("RACK", "network, cameras, calls, own UPS", "circuit IT1"),
    ]
    for k, (b, what, cable) in enumerate(subs):
        x = 14 + 74 * k
        wire(s, [(256, 186), (256, 112), (x + 34, 112), (x + 34, 102)])
        run = w.sub.get(b)
        lines = [what, f"{n.get(b, 0)} circuits" if b != "RACK" else "PoE switch, recorder", cable + (f", {run:.0f} m" if run else "")]
        block(s, x, 70, 68, 32, b, lines)
    y = head(s, 14, 165, "Three days without the grid")
    notes(
        s,
        14,
        y,
        [
            f"Essential circuits: {len(ess)} of {len(w.circuits)}, marked E on the boards.",
            *climate.storm_words(),
            "Longer: the generator, about 3 hours a day (assumed).",
        ],
        236,
    )
    y = head(s, 14, 60, "Runs without the grid")
    words = "; ".join(f"{c['name']} {c['what']}" for c in ess)
    for k, q in enumerate(textwrap.wrap(words, 175)[:5]):
        s.text(14, y - 4.4 * k, q)


# ---------------------------------------------------------------- the boards
BOARD_NAME = {"MSB": "MSB, main board, room for the machines", "DB-S": "DB-S, closed way", "DB-D": "DB-D, way of the parents", "DB-P": "DB-P, side way"}
FEED = {
    "MSB": "from the meter: 100 A, 3 poles, 16 mm2; surge type 1+2",
    "DB-S": "from MSB: 63 A, 4C+E 10 mm2",
    "DB-D": "from MSB: 63 A, 4C+E 16 mm2",
    "DB-P": "from MSB: 40 A, 4C+E 10 mm2; surge type 2",
}


def board(s, w, name, x, wide, top, floor):
    rows = [c for c in w.circuits if c["board"] == name]
    s.text(x, top, BOARD_NAME[name], 3.4, bold=True)
    s.text(x, top - 6, FEED[name])
    y, bus = top - 14, x + 3
    step = min(10.5, (y - floor) / max(len(rows), 1))
    s.line(bus, y + 4, bus, y - step * (len(rows) - 1), w=1.0)
    for c in rows:
        s.line(bus, y, bus + 6, y, w=0.35)
        s.line(bus + 6, y, bus + 10, y + 2.4, w=0.35)
        s.line(bus + 10.5, y, bus + 14, y, w=0.35)
        phase = "3 ph" if c["phase"] == 123 else f"L{c['phase']}"
        s.text(bus + 16, y, f"{c['name']}{' E' if c['essential'] else ''}", bold=True)
        s.text(bus + 34, y, f"{c['amps']} A {phase}")
        s.text(bus + 54, y, f"{c['mm2']:g} mm2, {c['far']:.0f} m" if c["far"] is not None else f"{c['mm2']:g} mm2")
        lines = textwrap.wrap(c["what"], int((wide - 92) / (BODY * 0.54)))[:2]
        for j, q in enumerate(lines):
            s.text(bus + 84, y + (1.9 if len(lines) > 1 else 0) - 3.9 * j, q)
        y -= step
    return y


def board_sheets(w):
    s = new("E-10", "Boards: MSB and DB-D", "diagram")
    head(s, 14, 284, "Boards: MSB and DB-D")
    board(s, w, "MSB", 14, 196, 272, 36)
    board(s, w, "DB-D", 212, 196, 272, 36)
    s = new("E-11", "Boards DB-S and DB-P; earthing and protection", "diagram")
    head(s, 14, 284, "Boards DB-S and DB-P; earthing and protection")
    board(s, w, "DB-S", 14, 196, 272, 170)
    board(s, w, "DB-P", 212, 196, 272, 170)
    y = head(s, 14, 152, "Earthing, bonding and protection")
    notes(
        s,
        14,
        y,
        [
            "MEN system to AS/NZS 3000; one earth electrode at the MSB; slab and pile reinforcement connected to the main earth bar (a cast-in point, asked of the structure).",
            "Swimming pool: shell reinforcement, every metal part within arm's reach, fence feet, ladders and light niches bonded with 6 mm2 to a point at DB-P.",
            "Ponds and stream: pumps, filter and air on 30 mA; lamps in water class III 12 V with the transformer outside the zones; metal rails near the water bonded to earth.",
            "Surge protection type 1+2 at the MSB, type 2 at DB-P; the network rack on its own surge strip; antenna and panel frames bonded.",
            "Without the grid the inverter keeps its own earth link; the generator connects only with the main switch off (mechanical interlock).",
            "The energy manager sheds what is not essential; the car chargers take only the free capacity of each phase.",
        ],
        390,
    )
    y = head(s, 14, 72, "Labels on the boards")
    notes(
        s,
        14,
        y,
        [
            "Every breaker is labelled with its number, what it feeds and E where essential; a copy of the circuit schedule is kept in each board door.",
            "Main switch, essential bar, inverter isolator, battery isolator and DC isolators each carry their own red label.",
        ],
        390,
    )


def circuit_rows(w):
    out = []
    for c in w.circuits:
        cores = "4C+E" if c["phase"] == 123 else "2C+E"
        out.append(
            (
                c["name"],
                c["board"],
                f"{c['amps']} A",
                f"{cores} {c['mm2']:g} mm2",
                f"{c['far']:.0f}" if c["far"] is not None else "",
                f"{c['total']:.0f}",
                f"{c['amps_used']:.1f}",
                f"{c['vd']:.1f}" if c["vd"] is not None else "",
                c["count"],
                c["what"],
            )
        )
    return out


CABLE_RULES = [
    "Far m: the longest way along the conduits from the board; drop: at that point, with the sub-main. Lengths without tails: add 10 %.",
    "Roof spaces and walls: PVC conduit, 20 mm, 32 mm where five or more cables share it. Sleeved and sealed through concrete.",
    "Rafters and joists are drilled only across, in the middle of their height, with 20 mm of wood left above and below. Trusses are never drilled: lines lie on them.",
    "Test and certify to AS/NZS 3000 before cover: insulation, polarity, earth continuity, RCD trip time.",
]


def circuit_sheet(no, w):
    cols = [
        ("circuit", 18),
        ("board", 16),
        ("breaker", 17),
        ("cable, TPS copper", 34),
        ("far m", 14),
        ("cable m", 18),
        ("A used", 16),
        ("drop %", 16),
        ("points", 15),
        ("feeds", 228),
    ]
    rows = circuit_rows(w)
    s = new(no, "Circuits: breaker, cable, way, load", "schedule")
    head(s, 14, 284, "Circuits: breaker, cable, way, load")
    table(s, 14, 275, cols, rows, h=min(4.9, 240 / (len(rows) + 1)))


class Flow:
    """Tables one after another in two columns, sheet after sheet, so that no sheet stays half empty"""

    def __init__(f, start, title):
        f.no, f.title, f.col, f.y, f.s, f.n = start, title, 2, 0, None, 0

    def column(f):
        if f.col >= 1:
            title = f.title + ("" if f.n == 0 else f", {f.n + 1}")
            f.s = new(f"E-{f.no:02d}", title, "schedule")
            head(f.s, 14, 284, title)
            f.no, f.col, f.n = f.no + 1, 0, f.n + 1
        else:
            f.col += 1
        f.y = 274

    def table(f, heading, cols, rows):
        rows = list(rows)
        while rows:
            if f.s is None or f.y < 36 + 5 * 4:
                f.column()
            fit = int((f.y - 34 - 6) / 4.9) - 1
            x = 14 + 199 * f.col
            f.s.text(x, f.y, heading, 3.4, bold=True)
            y = table(f.s, x, f.y - 3, cols, rows[:fit], h=4.9)
            rows, f.y = rows[fit:], y - 6


def point_schedules(start, w):
    f = Flow(start, "Points and switches")
    lamps = [p for p in w.points if p["kind"] == "Light"]
    cols = [("mark", 14), ("lamp", 46), ("room or place", 58), ("height", 22), ("circuit", 18), ("worked by", 36)]
    f.table(
        "Lamps: height above the floor in m (RL: level)",
        cols,
        [(p["mark"], LAMP_NAME.get(p["code"], p["code"]), SHORT.get(p["room"], p["room"])[:33], w.height(p), p["circuit"], p["by"][:21]) for p in lamps],
    )
    sw = [p for p in w.points if p["kind"] == "Switch"]
    rows = []
    for p in sw:
        mine = w.rockers.get(p["id"])
        if not mine:
            rows.append(
                (
                    p["mark"],
                    SHORT.get(p["room"], p["room"])[:22],
                    w.height(p),
                    p["circuit"],
                    "button",
                    "all out" if "All out" in p["comp"] else plain(p["comp"])[:38],
                )
            )
            continue
        for k, rocker in enumerate(mine, 1):
            what = " and ".join(n for n, _ in rocker)
            lamps_ = runs(w, [key for _, ls in rocker for key in ls])
            text = f"{what}: {lamps_}"
            chunks_ = textwrap.wrap(text, 40) or [""]
            for j, t in enumerate(chunks_):
                rows.append(
                    (
                        p["mark"] if k == 1 and j == 0 else "",
                        SHORT.get(p["room"], p["room"])[:22] if k == 1 and j == 0 else "",
                        w.height(p) if k == 1 and j == 0 else "",
                        p["circuit"] if k == 1 and j == 0 else "",
                        str(k) if j == 0 else "",
                        t,
                    )
                )
    f.table(
        "Switches: what each rocker works, from the top down",
        [("mark", 14), ("room", 42), ("height", 18), ("circuit", 18), ("rocker", 16), ("works these lamps and fans", 86)],
        rows,
    )
    pw = [p for p in w.points if p["kind"] in ("Socket", "Outlet", "Isolator", "Charger", "Motor")]
    cols = [("mark", 14), ("what", 82), ("room or place", 58), ("height", 22), ("circuit", 18)]

    def what_of(p):
        c = p["comp"]
        if p["kind"] == "Socket" and c.startswith("Double"):
            return "double socket 10 A" + (", USB-C" if "USB" in c else "")
        return c.replace("Outlet for a fixed appliance, ", "outlet: ").replace("Isolator, ", "isolator: ").split(", UV")[0][:50]

    f.table(
        "Sockets, outlets, isolators, chargers", cols, [(p["mark"], what_of(p), SHORT.get(p["room"], p["room"])[:33], w.height(p), p["circuit"]) for p in pw]
    )
    data = [p for p in w.points if p["kind"] in ("Data", "Point", "Camera", "Call", "Bell", "Chime", "Intercom")]
    f.table(
        "Data, access points, cameras, calls, bell",
        cols,
        [(p["mark"], plain(p["comp"])[:50], SHORT.get(p["room"], p["room"])[:33], w.height(p), p["circuit"]) for p in data],
    )
    safe = [p for p in w.points if p["kind"] in ("Smoke", "Heat", "Sensor", "Fan")]
    f.table("Alarms, sensors, fans", cols, [(p["mark"], plain(p["comp"])[:50], SHORT.get(p["room"], p["room"])[:33], w.height(p), p["circuit"]) for p in safe])
    if f.y > 90:
        y = head(f.s, 14 + 199 * f.col, f.y, "Rules for all cables")
        notes(f.s, 14 + 199 * f.col, y, CABLE_RULES, 190)
    return f.no


# ---------------------------------------------------------------- cooling and air
PIPES = {2.5: ("6.35", "9.52"), 3.5: ("6.35", "9.52"), 5.0: ("6.35", "12.7"), 6.0: ("6.35", "12.7"), 7.1: ("9.52", "15.9"), 8.0: ("9.52", "15.9")}


def units_of(w):
    out = []
    for p in w.kit.parts:
        n = p["name"]
        if re.search(r"^Cooling unit, [^,]*(?<! slot)$|^Outdoor unit \d$", n):
            c = (p["lo"] + p["hi"]) / 2
            out.append((n, c, p["lo"], p["hi"]))
    return out


def free_round(w, lo, hi):
    """Clear distance in m from each face of a box to the nearest thing that stands there: -x, +x, -y, +y"""
    out = []
    for axis, side in ((0, -1), (0, 1), (1, -1), (1, 1)):
        best = 3.0
        for p in w.kit.parts:
            if p["tag"][:2] not in ("03", "05", "08", "09", "11") or p["name"].startswith("Outdoor unit"):
                continue
            o = 1 - axis
            if p["hi"][o] <= lo[o] + 0.02 or p["lo"][o] >= hi[o] - 0.02 or p["hi"][2] <= lo[2] + 0.02 or p["lo"][2] >= hi[2] - 0.02:
                continue
            gap = lo[axis] - p["hi"][axis] if side < 0 else p["lo"][axis] - hi[axis]
            if -0.005 <= gap < best:
                best = max(gap, 0.0)
        out.append(best)
    return out


def cooling_plan(no, w, res, half):
    title = f"Cooling, drains and air, {HALVES[half][0]}"
    s = new(no, title, "1:75")
    head(s, 14, 284, title)
    v = Plan(s, 34, 46, 75, HALVES[half][1])
    room_box(v, w)
    lines = ((r"^Refrigerant ", BROWN, 0.6, "-"), (r"^Condensate, ", BLUE, 0.6, (0, (4, 2))), (r"^Duct of ", GREEN, 1.1, "-"))
    for pattern, col, wd, st in lines:
        for _, a, b in segments(w.kit.data, pattern):
            if aloft(a, b):
                continue
            g = v.window.intersection(line_of(a, b))
            if not g.is_empty and g.geom_type == "LineString":
                v.s.line(*v.P(*g.coords[0]), *v.P(*g.coords[-1]), w=wd, c=col, st=st)
    marks = []
    for n, c, lo, hi in units_of(w):
        if aloft(c, c) or not v.has(c[0], c[1]):
            continue
        out = n.startswith("Outdoor")
        v.shape(rect(lo[0], lo[1], hi[0], hi[1]), fill="#777777" if out else "#9fb4c8", w=0.2)
        if out:  # the air that the maker wants free: 0.3 behind (to the street), 0.6 before the fan, 0.15 at the sides
            v.s.pl(
                [v.P(x, y) for x, y in ((lo[0] - 0.15, lo[1] - 0.3), (hi[0] + 0.15, lo[1] - 0.3), (hi[0] + 0.15, hi[1] + 0.6), (lo[0] - 0.15, hi[1] + 0.6))],
                w=0.2,
                c=GREY,
                st=(0, (2, 2)),
                close=True,
            )
        marks.append((n, c))
    for p in w.kit.parts:
        if p["name"].startswith("Exhaust ") and p["name"].endswith("grille"):
            c = (p["lo"] + p["hi"]) / 2
            if v.has(c[0], c[1]) and not aloft(c, c):
                q = v.P(c[0], c[1])
                s.circ(*q, 1.6, fill="#ffffff", w=0.4, c=GREEN)
                s.line(q[0] - 1.1, q[1] - 1.1, q[0] + 1.1, q[1] + 1.1, w=0.3, c=GREEN)
    v.grid()
    for n, c in marks:
        t = n.replace("Cooling unit, ", "").replace("Outdoor unit ", "outdoor ")
        kw = next((u for r_, u in res["units"].items() if r_.lower().startswith(t.lower())), None)
        label(v, v.P(c[0], c[1]), t + (f" {kw} kW" if kw else ""))
    room_names(v, [n for n in P.ROOMS if n not in UPPER])
    x = v.ox + v.w + 10
    y = head(s, x, 268, "Signs", wrap=405 - x)
    for k, (col, st, what) in enumerate(
        ((BROWN, "-", "refrigerant pair in sleeve"), (BLUE, (0, (4, 2)), "condensate, fall 1.2 %"), (GREEN, "-", "exhaust duct to the roof"))
    ):
        s.line(x, y, x + 12, y, w=0.7, c=col, st=st)
        s.text(x + 15, y, what)
        y -= 5.5
    for fill, what in (("#9fb4c8", "indoor unit"), ("#777777", "outdoor unit, free space dashed")):
        s.rect(x + 2, y - 1.5, 7, 3, fill=fill, w=0.2)
        s.text(x + 15, y, what)
        y -= 5.5
    s.circ(x + 6, y, 1.6, fill="#ffffff", w=0.4, c=GREEN)
    s.text(x + 15, y, "exhaust fan, grille in ceiling")
    y = head(s, x, y - 9, "Fitting", wrap=405 - x)
    notes(
        s,
        x,
        y,
        [
            "Sizes of pipes and drains: the schedule of cooling. Pipes insulated, joints only at the units, pressure test with nitrogen, vacuum before charging.",
            "Condensate DN20 falls all the way, inside walls, to the point shown; trap where it joins a waste.",
            "Bath exhaust DN125, hoods DN150, smooth wall, insulated in the roof space, fall back to nothing.",
            "Rooms make up their air under doors with 12 mm gap.",
            "Pipes cross rafters only in the middle of their height, and never go through a truss.",
        ],
        405 - x,
    )


def cooling_schedule(no, w, res):
    s = new(no, "Cooling: units, pipes, drains, outdoor units, exhaust", "schedule")
    head(s, 14, 284, "Indoor units")
    rows = []
    lower = {r.lower(): r for r in res["units"]}
    for system, rooms in dry.SYSTEMS.items():
        for room in rooms:
            r = next((v for k, v in lower.items() if k.startswith(room)), None)
            unit = res["units"].get(r) if r else None
            load = res["loads"][r]["total"] / 1000 if r else None
            run = sum(math.dist(a, b) for n, a, b in segments(w.kit.data, rf"^Refrigerant {system}\.") if room in n.split("{")[1][:-1].split(";"))
            drain = sum(math.dist(a, b) for n, a, b in segments(w.kit.data, rf"^Condensate, {re.escape(room)} "))
            pipes = PIPES.get(unit, ("9.52", "15.9"))
            where = "the plumber's waste, membrane trap at the unit" if room in dry.TRAPS else "the plumber's storm line (sheets of water)"
            rows.append(
                (
                    room,
                    f"{load:.1f}" if load else "-",
                    f"{unit} kW" if unit else "2 units",
                    f"{pipes[0]} / {pipes[1]}",
                    f"{run:.0f}",
                    f"DN20, {drain:.0f} m",
                    where,
                    f"outdoor {system}",
                )
            )
    y = table(
        s,
        14,
        276,
        [("room", 48), ("load kW", 20), ("unit", 20), ("liquid / gas mm", 36), ("pipe m", 18), ("condensate", 34), ("drains to", 80), ("on", 26)],
        rows,
        h=7.0,
    )
    y = head(s, 14, y - 8, "Outdoor units: size in mm and the clear air round them in m")
    out = []
    for n, c, lo, hi in units_of(w):
        if not n.startswith("Outdoor"):
            continue
        f = free_round(w, lo, hi)
        size = " x ".join(f"{(hi[i] - lo[i]) * 1000:.0f}" for i in range(3))
        kw = sum(res["loads"][r]["total"] for rm in dry.SYSTEMS[int(n[-1])] for r in res["loads"] if r.lower().startswith(rm)) / 1000
        out.append((n, size, f"{f[0]:.2f}", f"{f[1]:.2f}", f"{f[2]:.2f}", f"{f[3]:.2f}", f"rooms {kw:.1f} kW; at least {kw / 1.3:.0f} kW nominal, 3 phases"))
    y = table(s, 14, y, [("unit", 34), ("w x d x h mm", 40), ("to -x", 16), ("to +x", 16), ("behind", 20), ("in front", 20), ("size to buy", 134)], out, h=7.0)
    y = head(s, 14, y - 8, "Exhaust")
    rows = []
    for n, (_, _, flow, circ, _) in dry.EXHAUSTS.items():
        run = sum(math.dist(a, b) for m, a, b in segments(w.kit.data, rf"^Duct of {re.escape(n)},"))
        rows.append((n, f"{flow} l/s", "DN125", f"{run:.1f}", circ))
    for n, key in (("Kitchen hood", "the kitchen hood"), ("Second kitchen hood", "the second hood")):
        run = sum(math.dist(a, b) for m, a, b in segments(w.kit.data, rf"^Duct of {key},"))
        rows.append((n, "150 l/s", "DN150", f"{run:.1f}", "EX3"))
    cols = [("from", 66), ("air", 22), ("duct", 20), ("m", 14), ("circuit", 20)]
    half = (len(rows) + 1) // 2
    table(s, 14, y, cols, rows[:half], h=7.0)
    table(s, 14 + 196, y, cols, rows[half:], h=7.0)


def results(data, start):
    text, res = climate.climate(data)
    s = new(f"M-{start:02d}", "Cooling loads, damp and noise", "calculation")
    head(s, 14, 284, "Heat on the hottest afternoon, damp and noise")
    rows = [
        (
            n,
            f"{r['floor']:.1f}",
            f"{res['loads'][n]['glass']:.1f}",
            f"{res['loads'][n]['sun']:.0f}",
            f"{res['loads'][n]['latent']:.0f}",
            f"{res['loads'][n]['total']:.0f}",
            (res["units"][n] or "two") if any(n.lower().startswith(room) for rooms in dry.SYSTEMS.values() for room in rooms) else "none",
            f"{res['loads'][n]['total'] / r['floor']:.0f}",
        )
        for n, r in res["rooms"].items()
    ]
    y = table(
        s,
        14,
        276,
        [("room", 70), ("floor m2", 26), ("glass m2", 26), ("sun W", 24), ("damp W", 24), ("total W", 26), ("unit kW", 24), ("W/m2", 20)],
        rows,
        h=7.6,
    )
    chunk = text.split("DAMP AND MOULD")[1].split("WHAT IS ASSUMED")[0]
    paras = [" ".join(p.split()) for p in re.split(r"\n\n+", "DAMP AND MOULD" + chunk) if p.strip()]
    paras = [re.sub(r"^(DAMP AND MOULD|NOISE|MAKE-UP AIR AND EXHAUST) ", "", p) for p in paras]
    paras.append(
        "The entrance, the upper hall and the other passages have a load in the table but no unit of their own: they are cooled from the rooms beside them."
    )
    half = (len(paras) + 1) // 2
    notes(s, 14, y - 7, paras[:half], 192)
    notes(s, 212, y - 7, paras[half:], 192)
    e = new(f"M-{start + 1:02d}", "Energy of a year, days without grid, scenes of light", "calculation")
    head(e, 14, 284, "Energy of a year and days without grid")
    y = 274
    for t in climate.energy(data, res).split("\n")[3:]:
        for q in textwrap.wrap(t.strip(), 118) or [""]:
            if y > 34:
                e.text(14, y, re.sub(r"  +", "   ", q))
                y -= 4.5
    y = head(e, 222, 274, "Light in scenes")
    for t in climate.SCENES.split("\n")[5:]:
        if t:
            name, what, how = t[:9].strip(), t[9:91].strip(), t[91:].strip()
            e.text(222, y, name, bold=True)
            for q in textwrap.wrap(f"{what}. Called by: {how}.", 100):
                e.text(242, y, q)
                y -= 4.5
            y -= 2.5


def details():
    s = new("E-90", "Details: heights, lamps, zones of the conduits", "1:20, 1:1 and notes")
    head(s, 14, 284, "Heights above the finished floor, 1:20")
    x0, y0, k = 30, 150, 50
    s.line(x0 - 6, y0, x0 + 110, y0, w=0.6)
    s.rect(x0, y0, 0.92 * k, 2.1 * k, w=0.3, c=GREY)
    s.text(x0 + 0.46 * k, y0 + 2.1 * k - 7, "door", ha="center", c=GREY, bg=True)
    for h, what in (
        (0.35, "socket 0.35 to 0.60, from a wheelchair"),
        (1.0, "switch 1.00, 0.16 beside frame"),
        (1.25, "socket over a bench 1.10 to 1.30"),
        (1.95, "wall light outside, down"),
    ):
        s.rect(x0 + 1.08 * k - 2.9, y0 + h * k - 1.9, 5.8, 3.8, fill="#ffffff", w=0.3)
        s.line(x0 + 1.08 * k + 3, y0 + h * k, x0 + 68, y0 + h * k, w=0.12, c=GREY)
        s.text(x0 + 69, y0 + h * k, what)
    head(s, 214, 284, "Light under the rail along the water, 1:1")
    cx, cy = 262, 248
    s.rect(cx - 19, cy, 38, 12, fill="#7d8a76", w=0.4)
    for dx in (-22, 16):
        s.rect(cx + dx, cy - 28, 6, 28, fill="#7d8a76", w=0.3)
    s.rect(cx - 8, cy - 12, 16, 12, fill="#e8b45a", w=0.3)
    s.text(cx + 26, cy + 6, "flat rail of fence, 38 x 12")
    s.text(cx + 26, cy - 8, "strip 2200 K in the groove")
    s.text(cx + 26, cy - 22, "two lips of 316, 28 deep:")
    s.text(cx + 26, cy - 27, "seen only from right below")
    head(s, 214, 200, "Lamp over the long table, 1:20")
    bx, by = 258, 112
    s.line(bx - 30, by, bx + 30, by, w=0.6)
    s.text(bx + 34, by, "table top")
    top = by + 0.70 * 50
    dome = [
        (bx - 12.5, top),
        (bx - 11.5, top + 6),
        (bx - 9, top + 10),
        (bx - 4, top + 15),
        (bx + 4, top + 15),
        (bx + 9, top + 10),
        (bx + 11.5, top + 6),
        (bx + 12.5, top),
    ]
    s.poly(dome, fill="#ded0b0", w=0.35)
    s.line(bx, top + 15, bx, top + 38, w=0.3)
    s.line(bx + 18, by, bx + 18, top, w=0.15, c=GREY)
    s.text(bx + 21, by + 17, "0.70")
    s.text(bx + 34, top + 14, "woven cord, 0.50 wide,")
    s.text(bx + 34, top + 9, "0.30 high, 316 frame,")
    s.text(bx + 34, top + 4, "lamp deep inside, IP44")
    y = head(s, 14, 92, "Where conduits and pipes run; the other trades keep these free")
    notes(
        s,
        14,
        y,
        [
            "In walls only straight up or down behind a box, or level at the height of the box where a window is in the way; never slantwise.",
            "Level runs above the flat ceilings and in the roof space; under the ways outside in the ground.",
            "Where pipes pass a bond beam, a sleeve is cast in before the concrete (walls 1 and 40). Conduits in block walls go in before the cores are filled.",
            "Everything is reached: boards in the plant room and in cupboards, drivers of lamps come out through their own holes, pumps and isolators under lids.",
        ],
        390,
    )


def mark_of_model(data):
    """A short name for exactly this model, as evidence.fingerprint names it"""
    text = json.dumps([evidence._settled(data)], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def make(model, results_=None):
    mark = mark_of_model(model)
    block_ = dict(sheet.BLOCK)
    sheet.BLOCK.update(about="Power, light, data and cooling", note=f"Drawn from model {mark}. Levels m, sizes mm")
    w = Wiring(model)
    res = climate.climate(model)[1]
    room_circuits = lambda kinds: lambda n: " ".join(sorted({p["circuit"] for p in w.points if p["room"] == n and p["kind"] in kinds}))
    light_signs = [
        (L("DL"), "downlight"), (L("PD"), "pendant"), (L("RAIL"), "hidden strip"), (L("COVE"), "ledge, shelf strip"), (L("WALL"), "wall light, down"),
        (L("NIGHT"), "step, night light"), (L("RD"), "reading light"), (Kd("Fan"), "ceiling fan"), (Kd("Switch"), "switch S"), (Kd("Sensor"), "sensor PIR"),
    ]  # fmt: skip
    power_signs = [
        (Kd("Socket"), "socket, outlet G"), (Kd("Isolator"), "isolator I, EV, M"), (Kd("Data"), "data D"), (Kd("Point"), "access point AP"),
        (Kd("Camera"), "camera CAM"), (Kd("Smoke"), "smoke alarm SA"), (Kd("Heat"), "heat alarm HA"), (Kd("Call"), "call, bell"), (Kd("Board"), "board"),
    ]  # fmt: skip
    for half in (0, 1):
        plan_half(
            f"E-{1 + half:02d}",
            f"Light and switching, {HALVES[half][0]}",
            w,
            half,
            ("Light", "Switch", "Sensor", "Fan"),
            light_signs,
            "Read with this plan",
            [
                "A number alone is a lamp. Under each room name: its circuits of light and fans.",
                "Dashed: from a switch to the lamps of one rocker. Two-way places and reading lights: the schedule of switches.",
                "Night and step lights of the N circuits have no switch: sensor and dusk cell.",
                "Switches 1.00 above the floor, 0.16 beside the frame on the latch side.",
                "Every lamp 2700 K or warmer; outside and night 1800 to 2200 K; nothing points up.",
                "Without the grid: {1:.0f} h with the panels whole; no sun {2:.0f} h, {4:.0f} h with F02, HW1, FN1, FN3 off (E-09).".format(*climate.storm()),
            ],
            link=True,
            circuit_of=room_circuits(("Light", "Fan")),
            below=side_switches,
        )
    for half in (0, 1):
        plan_half(
            f"E-{3 + half:02d}",
            f"Power, data and alarms, {HALVES[half][0]}",
            w,
            half,
            ("Socket", "Outlet", "Isolator", "Charger", "Motor", "Data", "Point", "Camera", "Smoke", "Heat", "Call", "Bell", "Chime", "Intercom", "Board"),
            power_signs,
            "Read with this plan",
            [
                "Under each room name: its socket circuits. Heights and every circuit: the schedules.",
                "No socket within reach of shower, bath or pool; outside IP56 with lids. All circuits 30 mA.",
                "Data: Cat 6A home run to the rack in the room for the machines.",
                "Smoke alarms photoelectric, interconnected, 240 V with 10 year battery, AS 3786: every bedroom, every way out, each storey. Heat alarms in kitchens and laundry.",
                "Cameras look at the own gate and side way only.",
            ],
            circuit_of=room_circuits(("Socket", "Outlet", "Isolator")),
            below=side_outlets,
        )
    upper_sheet("E-05", w)
    site_sheet("E-06", w)
    way_half("E-07", w, 0)
    way_half("E-08", w, 1)
    supply_sheet("E-09", w, res)
    board_sheets(w)
    circuit_sheet("E-12", w)
    point_schedules(13, w)
    for half in (0, 1):
        cooling_plan(f"M-{1 + half:02d}", w, res, half)
    cooling_schedule("M-03", w, res)
    results(model, 4)
    details()
    sheet.BLOCK.clear()
    sheet.BLOCK.update(block_)


if __name__ == "__main__":
    from matplotlib.backends.backend_pdf import PdfPages

    sheet.BLOCK.update(
        project="The stream house",
        mark="DRAFT, NOT FINISHED",
        limit="NOT FOR CONSTRUCTION",
        checked="Not checked by an engineer",
        **REVISION,
    )
    data_ = json.loads(pathlib.Path(sys.argv[1]).read_text())
    mark_ = mark_of_model(data_)
    make(data_)
    small = [f"{s.no} text too small: {t.get_text()[:30]!r}" for s in sheet.SHEETS for t in s.ax.texts if t.get_fontsize() < BODY * 2.45 - 0.01]
    faults = small + [f for s in sheet.SHEETS for f in sheet.layout_faults(s)]
    with PdfPages(sys.argv[2]) as pdf:
        for s in sheet.SHEETS:
            pdf.savefig(s.fig)
    print("\n".join(faults[:60]))
    print(f"=> {len(sheet.SHEETS)} sheets, {len(faults)} layout faults, model {mark_}")
