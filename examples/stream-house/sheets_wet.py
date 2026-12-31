#!/usr/bin/env python3
"""The hydraulic sheets (H) of the stream house: what an engineer reads first, the plans at 1:75 on the structural grid, the riser schemes, a
bathroom and the second kitchen at 1:25, pool and pond as schemes, the two machine rooms, and the schedules of pits, valves, outlets and
sleeves. A3.

  python3 sheets_wet.py MODEL.json OUT.pdf      draws them alone and runs the layout test

make(model, results) adds them to the set that somebody else binds.

A plumber lays from these sheets, so what a sheet says of a pipe is read from that pipe in the model: its size, its fall, its levels. The
material belongs to the system (LEGEND). A run that no sheet names is reported as a fault, so that no pipe goes out without a size.
"""

import collections
import hashlib
import json
import math
import pathlib
import re
import sys

import draw
import numpy as np
import plan as P
import shapely
import sheet
import wet_checks as W
from sheets_kit import BLUE, BROWN, GREEN, GREY, HALVES, INK, RED, Plan, head, new, notes, shadow, small_text, table, wrapped
from shapely.geometry import LineString, MultiPoint, box

TEAL, HOT, ORANGE, PALE = "#14777a", "#b0452a", "#c77800", "#dcecf2"
# system: (code on the sheets, colour, line style, what it is, material)
LEGEND = {
    "SW": ("SW", TEAL, "-", "storm water", "uPVC DWV; DN"),
    "DP": ("DP", INK, "-", "downpipe", "prefinished aluminium; diameter"),
    "WS": ("W", BROWN, "-", "waste water", "uPVC DWV; DN"),
    "VT": ("V", GREEN, (0, (4, 2)), "vent", "uPVC DWV; DN"),
    "RM": ("RM", RED, (0, (8, 2, 2, 2)), "pumped waste and sludge", "PE100; outside diameter"),
    "C": ("C", BLUE, "-", "cold drinking water", "PE-X; outside diameter"),
    "H": ("H", HOT, "-", "hot water flow", "PE-X, lagged; outside diameter"),
    "HR": ("R", ORANGE, (0, (4, 2)), "hot ring return", "PE-X, lagged; outside diameter"),
    "RW": ("RW", "#6c3f91", "-", "rain water in use", "PE-X, lilac; outside diameter"),
    "ST": ("P", TEAL, "-", "pond and stream", "uPVC pressure; DN"),
    "AIR": ("A", GREY, (0, (2, 2)), "air to the pond", "PE; outside diameter"),
    "PL": ("S", "#1f5fa8", "-", "swimming pool, salt", "uPVC pressure; DN"),
}
DN = {0.160: 150, 0.110: 100, 0.075: 65, 0.065: 65, 0.063: 50, 0.050: 50, 0.043: 40, 0.025: 25, 0.020: 20}
BY_DN = ("SW", "WS", "VT", "ST", "PL")  # the others are named by their outside diameter, as they are sold
SEEN = set()  # runs whose size some sheet says


def size(p):
    od = round(p.od, 3)
    return DN.get(od, round(od * 1000)) if p.sys in BY_DN else round(od * 1000)


def code(p):
    return f"{LEGEND[p.sys][0]}{size(p)}"


def fall(p):
    """'1:60' of a gravity pipe that runs more along than down"""
    flat, down = math.hypot(*p.s.v[:2]), abs(float(p.s.v[2]))
    if p.sys not in ("SW", "WS") or flat < 0.5 or flat < 2 * down:
        return ""
    return "level" if down < flat / 400 else f"1:{flat / down:.0f}"


def invert(p, end):
    return float((p.a if end == 0 else p.b)[2]) - p.od / 2


def one(m, start):
    """The box (lo, hi) round everything whose name begins so, or None"""
    got = [q for q in m.all if q.name == start or q.name.startswith((start + " ", start + ","))]
    return (np.min([q.lo for q in got], axis=0), np.max([q.hi for q in got], axis=0)) if got else None


def runs_of(m):
    out = collections.defaultdict(list)
    for p in m.pipes:
        out[p.sys, p.run].append(p)
    return out


def short(name):
    for a, b in (("Sink of the cooking place outside", "outdoor sink"), ("Basin at the dining place", "basin, dining"),
                 ("Toilet at the dining place", "WC, dining"), ("of the second kitchen", "2nd kitchen"), ("Capped point of suite 1", "capped, suite 1"),
                 ("Floor waste of the laundry", "floor waste"), ("Washing machine", "washer"), ("Dishwasher", "dishw."), (" of the ", " "),
                 ("grandparents", "grandpar."), ("Toilet", "WC")):  # fmt: skip
        name = name.replace(a, b)
    return name


def middle(q):
    return [(a + b) / 2 for a, b in zip(q.lo, q.hi)]


def valve_marks(m):
    """(mark, solid) of every valve, counted from the street"""
    got = [
        s
        for s in m.all
        if s.tag[:1] == "2" and re.search(r"[Vv]alve", s.name) and not W.NAME.match(s.name) and not s.name.startswith(("Sleeve", "Cover", "Lid", "Spindle"))
    ]
    got.sort(key=lambda s: (s.tag, round(middle(s)[1], 1), s.name))
    return [(f"V{n:02d}", s) for n, s in enumerate(got, 1)]


def outlets(m):
    """{fixture: {system: height above its floor}} from the last point of the pipe that goes to it"""
    runs, out = runs_of(m), {}
    for name, f in sorted(W.fixtures(m).items()):
        got = out[name] = dict(floor=f["floor"], at=((f["lo"][0] + f["hi"][0]) / 2, (f["lo"][1] + f["hi"][1]) / 2), lo=f["lo"], hi=f["hi"])
        for sys_ in ("C", "H", "RW"):
            for run in (runs.get((sys_, f"to {name}")),):
                if run:
                    got[sys_] = float(run[-1].b[2]) - f["floor"]
        if (w := runs.get(("WS", name))) is not None:
            got["WS"] = float(w[0].a[2]) - f["floor"]
    return out


def H(no, title, scale, mark):
    """A new sheet of this set, with the title block of the whole set and the short mark of the model it is drawn from"""
    draw.block()
    sheet.BLOCK.update(note=f"Hydraulic, from model {mark}. Not checked. Levels assumed")
    return new(no, title, scale)


def symbols(s, x, y, systems, wide=196):
    """The key: code, line, what it is and of what"""
    for n, k in enumerate(systems):
        c, colour, st, what, mat = LEGEND[k]
        yy = y - 5.2 * n
        s.line(x, yy, x + 10, yy, w=0.7, c=colour, st=st)
        s.text(x + 13, yy, c, bold=True)
        s.text(x + 24, yy, f"{what}: {mat}")
    return y - 5.2 * len(systems)


# ---------------------------------------------------------------- plans at 1:75
def walls(v, upper=False):
    for w in P.WALLS:
        if (w.floor >= P.U - 0.5) != upper:
            continue
        holes = sorted((a, b) for a, b, sill, head_, what in w.openings if sill < 1.2 < head_)
        k, spans = w.a, []
        for a, b in holes:
            spans.append((k, a))
            k = b
        for a, b in [*spans, (k, w.b)]:
            if b - a > 0.05:
                x0, x1, y0, y1 = (a, b, w.lo, w.lo + w.t) if w.way == "x" else (w.lo, w.lo + w.t, a, b)
                v.shape(box(x0, y0, x1, y1), fill="#d4d4d0", w=0.08, c="#8c8c86")


def place(v, x, y, text, c=INK, reach=(2.6, 5, 7.5, 10.5, 14, 18, 23, 29, 36), lead=True):
    """A label at the paper place (x, y) or beside it, with a leader when it had to move; None when there is no room"""
    tries = [(0, 0)]
    for r in reach:
        tries += [(0, r), (0, -r), (r + 4, 0), (-r - 4, 0), (r, r * 0.7), (-r, r * 0.7), (r, -r * 0.7), (-r, -r * 0.7)]
    got = v.words.put(x, y, text, tries=tries, force=False, c=c)
    if got and lead and math.hypot(got[0] - x, got[1] - y) > 3.5:
        t = v.words.sh.ax.texts[-1]
        b = v.words.extent(t)
        end = LineString([(x, y), got]).difference(b.buffer(0.4))
        if end.geom_type == "LineString" and not end.is_empty:
            v.words.sh.line(*end.coords[0], *end.coords[-1], w=0.12, c=c)
    return got


def draw_pipes(s, v, m, systems, zmax=None):
    drawn = []
    for p in m.pipes:
        if p.sys not in systems:
            continue
        _, colour, st, *_ = LEGEND[p.sys]
        g = LineString([p.a[:2], p.b[:2]])
        if math.hypot(*p.s.v[:2]) < 0.04:
            if v.has(*p.a[:2]):
                s.circ(*v.P(*p.a[:2]), 0.55, w=0.3, c=colour)
                drawn.append(p)
            continue
        q = g.intersection(v.window)
        if q.geom_type == "LineString" and not q.is_empty:
            s.line(*v.P(*q.coords[0]), *v.P(*q.coords[-1]), w=0.45, c=colour, st=st)
            drawn.append(p)
    return drawn


def size_labels(v, drawn, missed):
    """One label a run on this sheet, at its longest length here; runs that lie together share a label"""
    best = {}
    for p in drawn:
        q = LineString([p.a[:2], p.b[:2]]).intersection(v.window) if math.hypot(*p.s.v[:2]) >= 0.04 else None
        L = q.length if q is not None and q.geom_type == "LineString" else 0.0
        at_ = tuple(q.interpolate(0.5, normalized=True).coords[0]) if L else (float(p.a[0]), float(p.a[1]))
        key = (p.sys, p.run)
        if key not in best or L > best[key][0]:
            best[key] = (L, at_, p)
    groups = []
    for key, (L, at_, p) in sorted(best.items(), key=lambda kv: -kv[1][0]):
        g = next((g for g in groups if math.dist(g["at"], at_) < 0.55 and len(g["keys"]) < 4), None)
        if g is None:
            groups.append(g := dict(at=at_, keys=[], text=[], p=p))
        g["keys"].append(key)
        t = f"{code(p)} {fall(p)}".strip()
        if t not in g["text"]:
            g["text"].append(t)
    for g in groups:
        c = LEGEND[g["p"].sys][1] if len({k[0] for k in g["keys"]}) == 1 else INK
        if place(v, *v.P(*g["at"]), " ".join(g["text"]), c=c):
            SEEN.update(g["keys"])
        else:
            missed.append((g, c))


def plan_sheet(no, what, half, mark, m, systems, extra=None, key=None, lines=()):
    """One half of the home at 1:75: walls, grid, the pipes of these systems, what extra() adds, and the sizes"""
    k, (name, ys) = half
    s = H(no, f"{what}, {name}", "1:75", mark)
    head(s, 14, 284, f"{what}, {name}")
    v = Plan(s, 40, 37.5, 75, ys, xs=(0.3, 16.9))  # from the side way to the stream
    walls(v)
    drawn = draw_pipes(s, v, m, systems)
    v.grid()
    s.text(v.ox, 35, "< street" if k == 0 else "< street (other half)", bold=True)
    s.text(v.ox + v.w, 35, "sea (other half) >" if k == 0 else "sea >", ha="right", bold=True)
    x = v.ox + v.w + 9
    v.words.block(x - 2, 30, 410, 287)
    missed = []
    if extra:
        extra(s, v)
    size_labels(v, drawn, missed)
    y = head(s, x, 268, "Key")
    y = symbols_narrow(s, x, y, key or systems, 405 - x)
    y = head(s, x, y - 4, "Read with this plan", wrap=405 - x)
    y = notes(s, x, y, list(lines), 405 - x)
    for n, (g, c) in enumerate(missed, 1):  # no room beside the pipe: a number there, and the size here
        if place(v, *v.P(*g["at"]), f"({n})", c=c):
            y = notes(s, x, y, [f"({n}) {' '.join(g['text'])}"], 405 - x, numbered=False) + 1.0
            SEEN.update(g["keys"])
    return s, v


def symbols_narrow(s, x, y, systems, wide):
    for k in systems:
        c, colour, st, what, mat = LEGEND[k]
        s.line(x, y, x + 8, y, w=0.7, c=colour, st=st)
        s.text(x + 10, y, c, bold=True)
        y = notes(s, x + 20, y, [f"{what}; {mat}"], wide - 20, numbered=False) - 0.4
    return y


def storm_plans(m, mark, no):
    pits = sorted(
        {s.name.rsplit(",", 1)[0] for s in m.all if s.name.startswith(("Court pit", "Pit of the side", "First flush pit")) and s.name.endswith(", floor")}
    )

    def extra(s, v):
        for q in m.named("Gutter "):
            v.shape(box(q.lo[0], q.lo[1], q.hi[0], q.hi[1]), fill="#b9ccd9", w=0.08, c="#5d7d95")
        for n, name in enumerate(pits, 1):
            lo, hi = one(m, f"{name}, floor")
            x, y = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
            if v.has(x, y):
                v.shape(box(lo[0], lo[1], hi[0], hi[1]), fill="#cfe0e0", w=0.2)
                il = hi[2] + 0.12
                place(v, *v.P(x, y), f"P{n} IL {il:+.2f}, {m.ground(x, y) - il:.2f} deep", c=TEAL)
        tops = {}
        for p in m.pipes:
            if p.sys == "DP" and v.has(*p.a[:2], 0.05) and (p.run not in tops or p.a[2] > tops[p.run][2]):
                tops[p.run] = p.a
        for run, a in sorted(tops.items()):
            s.circ(*v.P(*a[:2]), 0.9, fill=INK, w=0.2)
            if place(v, *v.P(*a[:2]), f"{run} {size(next(p for p in m.pipes if p.run == run and p.sys == 'DP'))}"):
                SEEN.add(("DP", run))
        for p in m.pipes:  # where a drain leaves the house for the side way
            if p.sys == "SW" and min(p.a[0], p.b[0]) < 2.0 < max(p.a[0], p.b[0]):
                t = (2.0 - p.a[0]) / p.s.v[0]
                y, z = p.a[1] + p.s.v[1] * t, p.a[2] + p.s.v[2] * t - p.od / 2
                if v.has(2.0, y):
                    place(v, *v.P(2.0, y), f"out IL {z:+.2f}", c=TEAL)

    for k, half in enumerate(HALVES):
        plan_sheet(
            f"H-{no + k:02d}", "Roof water and storm water", (k, half), mark, m, ("SW", "DP"), extra,
            lines=[
                "Gutters (blue fill) 150 x 110 prefinished aluminium with leaf guard, on brackets at 1 m, falling 1:500 to their outlets; overflow slots in the front face, below the back; a stop end wherever no other gutter goes on.",
                "At the wall of the upper room a saddle of roof sheet carries the rain past the corner of the grandparents' eave, where no gutter fits: upper edge folded in under the roof sheet, turned up 100 mm behind the boards of the wall.",
                "Falls are of the pipe as drawn; IL is the invert. P marks: pits, see the pit schedule.",
                "Under floors the pipes run in fill. A drain passes beside a ground beam, never down through it (sleeves: own sheets).",
            ],
        )  # fmt: skip


def waste_plans(m, mark, no):
    shaft = one(m, "Pumps for the waste water, shaft")

    def extra(s, v):
        lo, hi = shaft
        x, y = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        if v.has(x, y):
            v.shape(box(lo[0], lo[1], hi[0], hi[1]), fill=None, w=0.4)
            inlet = min(invert(p, e) for p in m.pipes if p.sys == "WS" for e, q in ((0, p.a), (1, p.b)) if math.dist(q[:2], (x, y)) < 0.6)
            place(v, *v.P(x, y), f"shaft: inlet IL {inlet:+.2f}, floor {lo[2]:+.2f}", c=RED)
        for q in m.named("Trap of "):
            c = middle(q)
            if v.has(c[0], c[1]) and not q.name.startswith("Trap of the condensate"):  # these are on the sheets of the cooling
                s.circ(*v.P(c[0], c[1]), 0.9, fill=BROWN, w=0.2, c=BROWN)
                place(v, *v.P(c[0], c[1]), short(q.name[8:]), c=GREY)
        for q in m.named("Cover of inspection opening", "Cleanout cover"):
            c = middle(q)
            if v.has(c[0], c[1]):
                p = min((p for p in m.pipes if p.sys == "WS"), key=lambda p: p.near(np.array((c[0], c[1], p.a[2])))[0])
                place(v, *v.P(c[0], c[1]), f"rod IL {invert(p, 0):+.2f}", c=BROWN)
        for p in m.pipes:
            if p.sys == "WS" and min(p.a[0], p.b[0]) < 2.0 < max(p.a[0], p.b[0]):
                t = (2.0 - p.a[0]) / p.s.v[0]
                y, z = p.a[1] + p.s.v[1] * t, p.a[2] + p.s.v[2] * t - p.od / 2
                if v.has(2.0, y):
                    place(v, *v.P(2.0, y), f"out IL {z:+.2f}", c=BROWN)

    for k, half in enumerate(HALVES):
        plan_sheet(
            f"H-{no + k:02d}", "Waste water and vents", (k, half), mark, m, ("WS", "VT", "RM"), extra,
            lines=[
                "Drains are drawn by their axes. Make every turn, and the foot of every drop, of two bends of 45 degrees and never of one of 90: waste blocks in a sharp corner.",
                "Waste falls 1:60 or more to the shaft. A trap at every fixture (brown dot).",
                "Vents go up through the roof; see the riser scheme.",
                "Upper bath: its stack runs down in the boxed corner to the trunk under the kitchen.",
                "Condensate of the cooling units has its trap at the unit, see the sheets of the cooling; the dryer drains into the washer standpipe.",
            ],
        )  # fmt: skip


def supply_plans(m, mark, no):
    out, valves = outlets(m), valve_marks(m)

    def extra(s, v):
        for k in range(1, 7):
            if q := one(m, f"Manifold M{k}"):
                lo, hi = q
                if v.has((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2):
                    v.shape(box(lo[0], lo[1], hi[0], hi[1]), fill="#9fb4c8", w=0.25)
                    place(v, *v.P((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2), f"M{k}")
        for mk, q in valves:
            c = middle(q)
            if q.tag[:2] in ("23", "24") and v.has(c[0], c[1]) and not q.name.startswith("Manifold"):
                s.circ(*v.P(c[0], c[1]), 0.9, fill=RED, w=0.2, c=RED)
                place(v, *v.P(c[0], c[1]), mk, c=RED)
        for name, got in out.items():
            x, y = got["at"]
            hs = {k: got[k] for k in ("C", "H", "RW") if k in got}
            if hs and v.has(x, y):
                text = f"{short(name)} " + " ".join(f"{LEGEND[k][0]}{1000 * z:+.0f}" for k, z in hs.items())
                s.circ(*v.P(x, y), 0.6, fill=INK, w=0.1)
                place(v, *v.P(x, y), text, c=GREY)
        for n, t in (("Water meter", "meter"), ("Heat pump for hot water, front", "hot water, front"), ("Heat pump for hot water, back", "hot water, back")):
            if q := one(m, n):
                lo, hi = q
                if v.has((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2):
                    v.shape(box(lo[0], lo[1], hi[0], hi[1]), fill="#999999", w=0.2)
                    place(v, *v.P((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2), t)

    for k, half in enumerate(HALVES):
        plan_sheet(
            f"H-{no + k:02d}", "Cold, hot and rain water", (k, half), mark, m, ("C", "H", "HR", "RW"), extra,
            lines=[
                "+550 is the height of the outlet in mm above the floor of its room.",
                "M1 to M6: manifolds behind a door, one valve on every pipe. V marks: see the valve schedule.",
                "Hot: lagged, in a ring to every manifold. Rain water never meets drinking water.",
                "Pipes lie in fill and walls. A beam is crossed in the middle of its depth, in a sleeve, clear of its main bars.",
            ],
        )  # fmt: skip


def outside(m, mark, no):
    """The street end and the sea end of the plot, which the plans of the home do not show"""
    s = H(f"H-{no:02d}", "Pipes outside the home", "1:100", mark)
    head(s, 14, 284, "Street end of the plot")
    head(s, 214, 284, "Sea end of the plot")
    systems = ("SW", "DP", "WS", "RM", "C", "H", "HR", "RW", "PL", "ST", "AIR", "VT")
    missed = []
    for ox, ys in ((34, (-0.3, 9.0)), (228, (40.0, 50.3))):
        v = Plan(s, ox, 52, 100, ys, xs=(-0.2, 20.2))
        s.rect(*v.P(20.2, ys[0]), v.w, v.h, w=0.1, c=GREY)
        a, b, c, d = P.SWIM
        v.shape(box(c, a, d, b) if False else box(a, c, b, d) if b < 25 else None, fill=PALE, w=0.3, c=BLUE)
        v.shape(P.stream(*P.POOLS[-1][:2]), fill=PALE, w=0.2, c=TEAL)
        drawn = draw_pipes(s, v, m, systems)

        for name, label in (("Rainwater tank under the cars, walls", "rain water tank"), ("Water meter", "meter"), ("First flush pit, floor", "first flush"),
                            ("Spreader at the end of the garden", "spreader, gravel"), ("Pumps for the waste water, shaft", "sewage shaft"),
                            ("Machines of the swimming pool, in a box", "pool machines"), ("Room of the pond", "pond room")):  # fmt: skip
            if q := one(m, name):
                lo, hi = q
                if v.has((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2):
                    v.shape(box(lo[0], lo[1], hi[0], hi[1]), w=0.25)
                    place(v, *v.P((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2), label)
        size_labels(v, drawn, missed)
    y = symbols_narrow(s, 340, 268, systems, 66)
    for n, (g, c) in enumerate(missed[:8]):
        s.text(340, y - 6 - 4.4 * n, " ".join(g["text"]), c=c)
        SEEN.update(g["keys"])


# ---------------------------------------------------------------- riser schemes
def fixtures_of(m):
    """{manifold: {fixture: {system: code}}} by where the branch starts"""
    runs = runs_of(m)
    boxes = {k: one(m, f"Manifold M{k}") for k in range(1, 7)}
    out = {k: collections.defaultdict(dict) for k in boxes}
    for (sys_, run), ps in runs.items():
        if sys_ not in ("C", "H", "RW") or not run.startswith("to "):
            continue
        a = ps[0].a
        near = {k: float(np.linalg.norm(np.maximum(0, np.maximum(lo - a, a - hi)))) for k, (lo, hi) in boxes.items()}
        k = min(near, key=near.get)
        if near[k] < 0.6:
            out[k][run[3:]][sys_] = code(ps[0])
            SEEN.add((sys_, run))
    return out


def sizes_of(m, sys_, match):
    """'C32 and C25': the sizes of the runs of a system whose name matches"""
    got = []
    for (s_, run), ps in runs_of(m).items():
        if s_ == sys_ and re.search(match, run):
            SEEN.add((s_, run))
            for p in ps:
                if code(p) not in got:
                    got.append(code(p))
    return ", ".join(got) or "none"


def box_text(s, x, y, w, lines, fill="#eef1f3", c=INK):
    h = 4.6 * len(lines) + 2.4
    s.rect(x, y - h, w, h, fill=fill, w=0.3)
    for n, t in enumerate(lines):
        s.text(x + w / 2, y - 3.6 - 4.6 * n, t, ha="center", c=c)
    return y - h


def riser_water(m, mark, no):
    s = H(f"H-{no:02d}", "Riser scheme: cold and hot water with rings", "no scale", mark)
    head(s, 14, 284, "Cold and hot water", "How it hangs together. Sizes are outside diameters of PE-X, mm. Not to scale.")
    by = fixtures_of(m)
    xs = {k: 62 + 58 * (k - 1) for k in range(1, 7)}
    yc, yh, yr = 228, 218, 209
    box_text(s, 12, 246, 34, ["meter", "stop, check,", "500 kPa"])
    s.line(29, 230, 29, yc, w=0.7, c=BLUE)
    s.line(29, yc, xs[6] + 6, yc, w=0.7, c=BLUE)
    s.text(52, yc + 3, f"main {sizes_of(m, 'C', '^from the meter|^main')}", c=BLUE)
    box_text(s, 60, 264, 76, ["heat pump, front, 60 C", "tempering valve 50 C, ring pump"])
    box_text(s, 218, 264, 76, ["heat pump, back, 60 C", "tempering valve 50 C, ring pump"])
    for x, ks, hp in ((98, (1, 2), "front"), (256, (3, 4, 5, 6), "back")):
        lo, hi = min(min(xs[k] for k in ks) - 2, x), max(max(xs[k] for k in ks) - 2, x)
        s.line(x - 10, yc, x - 10, 252.4, w=0.5, c=BLUE)  # the cold feed of the store
        s.line(x - 2, 252.4, x - 2, yh, w=0.7, c=HOT)
        s.line(x + 4, 252.4, x + 4, yr, w=0.5, c=ORANGE, st=(0, (4, 2)))
        s.line(lo, yh, hi, yh, w=0.7, c=HOT)
        s.line(lo + 3, yr, hi + 6, yr, w=0.5, c=ORANGE, st=(0, (4, 2)))
        s.text(x + 9, 240, f"flow {sizes_of(m, 'H', f'^flow of the {hp}')}", c=HOT)
        s.text(x + 9, 235, f"return {sizes_of(m, 'HR', f'^return of the {hp}|^turn of the ring at M[' + ''.join(map(str, ks)) + ']')}", c=ORANGE)
        sizes_of(m, "C", f"^to the hot water, {hp}")
        s.text(x + 9, 245, f"cold feed {sizes_of(m, 'C', f'^to the hot water, {hp}')}", c=BLUE)
    for k, x in xs.items():
        top = 188
        my = top - 6
        for dx, c, y0 in ((-6, BLUE, yc), (-2, HOT, yh), (2, ORANGE, yr)):
            s.line(x + dx, y0, x + dx, top, w=0.45, c=c)
        box_text(s, x - 16, top, 32, [f"M{k}, upper" if k == 5 else f"M{k}"], fill="#cfdbe6")
        up = f"up {sizes_of(m, 'C', f'^up to M{k}|^to M{k}$')}"
        s.text(x + 4, top + 6, up, c=BLUE)
        rows = sorted(by[k].items())
        y = my - 6
        s.line(x - 13, top - 7, x - 13, y - 9.2 * (len(rows) - 1) - 1, w=0.35)
        for name, got in rows:
            s.line(x - 13, y - 1, x - 10, y - 1, w=0.35)
            s.text(x - 9, y, short(name)[:22])
            s.text(x - 9, y - 4.4, " ".join(got.values()), c=BLUE)
            y -= 9.2
    notes(s, 14, 62, [
        "Each branch starts at its own valve in the manifold: no joint is hidden in a floor between the manifold and the fixture.",
        f"Drinking water filter under each kitchen sink. Cold also fills the pool through a tundish ({sizes_of(m, 'C', '^fill of the pool')}) "
        f"and tops up the rain tank through an air gap ({sizes_of(m, 'C', '^top-up of the tank')}).",
        "Store at 60 C against legionella; a tap gives at most 50 C. Return pumps run by timer and button.",
    ], 392)  # fmt: skip


def trunk_of(m):
    """{fixture: the trunk that its waste runs into}, walked downhill on the model"""
    net = W.rooted(W.Net(m, ("WS",)))
    shaft = one(m, "Pumps for the waste water, shaft")
    goal = set(net.inside(shaft[0] - 0.02, shaft[1] + 0.02))
    trunks = ("stack of the upper bath", "trunk under the kitchen", "trunk of the front", "trunk across the court", "main of the side way")
    out = {}
    for name, f in W.fixtures(m).items():
        if not f["waste"]:
            continue
        for i in W.ends_in(net, f, above=0.9)[:1]:
            dist, by = net.paths([i], downhill=True)
            got = [g for g in goal if g in dist]
            if got:
                way = [p.run for u, v, p, L in net.way(by, min(got, key=dist.get)) if p is not None]
                out[name] = next((r for r in way if r in trunks), "main of the side way")
    return out


def joins(m, trunks):
    """{trunk: the trunk it runs into}, walked downhill from its head"""
    net = W.rooted(W.Net(m, ("WS",)))
    lo, hi = one(m, "Pumps for the waste water, shaft")
    goal, runs, out = set(net.inside(lo - 0.02, hi + 0.02)), runs_of(m), {}
    for t in trunks:
        if ("WS", t) not in runs:
            continue
        a = runs["WS", t][0].a
        dist, by = net.paths(net.inside(a - 0.03, a + 0.03), downhill=True)
        if got := [g for g in goal if g in dist]:
            way = [p.run for u, v, p, L in net.way(by, min(got, key=dist.get)) if p is not None]
            if after := next((r for r in way if r in trunks and r != t), None):
                out[t] = after
    return out


def vent_from(m):
    """{vent: the nearest waste pipe it is joined to}"""
    net = W.Net(m, ("WS", "VT"), [one(m, "Pumps for the waste water, shaft")])
    wet_ = {}
    for u, v, p, L in net.edges:
        if p is not None and p.sys == "WS":
            wet_.setdefault(u, p.run)
            wet_.setdefault(v, p.run)
    out = {}
    for (sys_, run), ps in runs_of(m).items():
        if sys_ == "VT":
            dist, _ = net.paths(net.inside(ps[0].a - 0.04, ps[0].a + 0.04))
            if near := sorted((d, wet_[i]) for i, d in dist.items() if i in wet_):
                out[run] = near[0][1]
    return out


def riser_waste(m, mark, no):
    s = H(f"H-{no:02d}", "Riser scheme: waste water and vents", "no scale", mark)
    head(s, 14, 284, "Waste water and vents", "Which fixture hangs on which pipe. DN of uPVC. Not to scale.")
    runs, by = runs_of(m), collections.defaultdict(list)
    for name, t in trunk_of(m).items():
        by[t].append(name)
    order = ("trunk of the front", "trunk across the court", "stack of the upper bath", "trunk under the kitchen", "main of the side way")
    y, spine, bases, into = 266, 398, {}, joins(m, order)
    from_ = vent_from(m)
    vents = sorted(run for sys_, run in runs if sys_ == "VT")
    opens = {}
    for n, run in enumerate(vents, 1):
        opens.setdefault(from_.get(run), []).append(n)
    for t in order:
        rows = sorted(by.get(t, []))
        lines_ = max(1, math.ceil(len(rows) / 8))
        ps = runs.get(("WS", t))
        if not ps:
            continue
        SEEN.add(("WS", t))
        base_ = bases[t] = y - 18 * lines_ - 1
        for n, name in enumerate(rows):
            x, yy = 14 + 46 * (n % 8), y - 18 * (n // 8)
            own = runs.get(("WS", name))
            SEEN.add(("WS", name))
            s.text(x, yy, short(name)[:20])
            s.text(x, yy - 4.6, code(own[0]) if own else "", c=BROWN)
            s.line(x + 14, yy - 6.5, x + 14, base_ if lines_ == 1 else yy - 12, w=0.45, c=BROWN)
            s.circ(x + 14, yy - 9, 1.2, fill=BROWN, w=0.2, c=BROWN)
            if name in opens:
                s.line(x + 14, yy - 9, x + 16.5, yy - 6.5, w=0.4, c=GREEN, st="--")
                s.text(x + 18, yy - 4.6, "vent " + ", ".join(map(str, opens[name])), c=GREEN)
            if lines_ > 1 and yy - 12 > base_:
                s.line(x + 14, yy - 12, x + 40, yy - 12, w=0.3, c=BROWN)
                s.line(x + 40, yy - 12, x + 40, base_, w=0.3, c=BROWN)
        s.line(14, base_, spine if into.get(t) in (None, "main of the side way") else 384, base_, w=0.9, c=BROWN)
        flat = [(fall(p), math.hypot(*p.s.v[:2])) for p in ps if fall(p)]
        ends = f"IL {max(invert(p, 0) for p in ps):+.2f} to {min(invert(p, 1) for p in ps):+.2f}"
        into_ = f", into the {into[t]}" if t in into else ", into the shaft"
        s.text(16, base_ - 4, f"{t}: {code(ps[0])} {max(flat, key=lambda q: q[1])[0] if flat else ''}, {ends}{into_}", c=BROWN, bg=True)
        if t in opens:
            s.line(336, base_, 342, base_ + 5, w=0.4, c=GREEN, st="--")
            s.text(343, base_ + 4, "vent " + ", ".join(map(str, opens[t])), c=GREEN)
        y = base_ - 11
    for t, base_ in bases.items():
        if into.get(t) not in (None, "main of the side way") and into[t] in bases:
            s.line(384, base_, 384, bases[into[t]], w=0.9, c=BROWN)
    others = [b for t, b in bases.items() if into.get(t) == "main of the side way"]
    last = bases["main of the side way"]
    s.line(spine, max([*others, last]), spine, y + 6, w=0.9, c=BROWN)
    lo, hi = one(m, "Pumps for the waste water, shaft")
    box_text(s, 322, y + 6, 82, ["sewage shaft, two pumps", f"floor {lo[2]:+.2f}", f"rising main {sizes_of(m, 'RM', '.')}", "to the street sewer"])
    head(s, 14, 66, "Vents, up through the roof, and the waste pipe that each opens from")
    for n, run in enumerate(vents):
        SEEN.add(("VT", run))
        x, yy = 16 + 131 * (n % 3), 56 - 4.6 * (n // 3)
        s.text(x, yy, f"{n + 1} {code(runs['VT', run][0])} {run}: {short(from_.get(run, 'its own room'))}"[:64], c=GREEN)
    sizes_of(m, "WS", "^cleanout|^inspection|^overflow relief|^wash-down|^drain of the condensate|^Dishwasher|^Dryer")


def riser_rain(m, mark, no):
    s = H(f"H-{no:02d}", "Riser scheme: rain water, from roof to use", "no scale", mark)
    head(s, 14, 284, "Rain water", "Collected from the front roof and the porch, used for toilets, washing machine, garden and pond. Not to scale.")
    feeds = (("D01, D02, D03, D04", "by gravity", "^from D0[1-4]$|^front collector"), ("D05, D06, D24, D25", "charged pipes", "^charged from"))
    y = 258
    for names_, how, match in feeds:
        for x, name in enumerate(names_.split(", ")):
            box_text(s, 16 + 18 * x, y, 15, [name])
            s.line(23.5 + 18 * x, y - 7, 23.5 + 18 * x, y - 14, w=0.5, c=TEAL)
        s.line(23.5, y - 14, 130, y - 14, w=0.6, c=TEAL)
        s.text(96, y - 4, how, c=TEAL)
        s.text(30, y - 18, sizes_of(m, "SW", match), c=TEAL)
        y -= 34
    box_text(s, 130, 240, 40, ["first flush", "pit"])
    s.line(130, 244, 140, 240, w=0.6, c=TEAL)
    s.line(130, 210, 140, 228.4, w=0.6, c=TEAL)
    s.line(170, 233, 188, 233, w=0.7, c=TEAL)
    s.text(150, 250, f"in {sizes_of(m, 'SW', '^into the tank')}", c=TEAL)
    box_text(s, 188, 244, 66, ["rain water tank", "leaf screen under hatch", "submersible pump on", "floating suction"], fill=PALE)
    s.line(254, 233, 284, 233, w=0.7, c=TEAL)
    s.text(256, 238, f"overflow {sizes_of(m, 'SW', '^overflow of the tank')}", c=TEAL)
    box_text(s, 284, 240, 54, ["side way drain to", "spreader at the back"])
    box_text(s, 186, 196, 70, ["sediment filter and UV", "cabinet in the yard"])
    s.line(221, 219.6, 221, 196, w=0.7, c="#6c3f91")
    s.text(224, 208, sizes_of(m, "RW", "^from the pump|^behind the filter"), c="#6c3f91")
    s.line(221, 184.4, 221, 168, w=0.7, c="#6c3f91")
    s.line(34, 168, 390, 168, w=0.7, c="#6c3f91")
    s.text(36, 172, f"main {sizes_of(m, 'RW', '^main up')}", c="#6c3f91")
    by = fixtures_of(m)
    for k in range(1, 7):
        x = 34 + 52 * (k - 1)
        s.line(x, 168, x, 152, w=0.5, c="#6c3f91")
        box_text(s, x - 12, 152, 24, [f"M{k}"], fill="#e4dbee")
        s.text(x + 2, 160, sizes_of(m, "RW", f"^to M{k}$|^up to M{k}"), c="#6c3f91")
        y = 138
        for name, got in sorted(by[k].items()):
            if "RW" in got:
                s.text(x - 14, y, f"{got['RW']} {short(name)}"[:28])
                y -= 5
    other = (("hose tap, front", "^to the hose tap, front"), ("hose tap, garden", "^to the hose tap, garden"),
             ("pond top-up, air gap", "^top-up of the pond"), ("valve of the beds", "^to the valve"), ("drip lines of four beds", "^drip"))  # fmt: skip
    head(s, 14, 96, "Also from the main")
    for n, (name, match) in enumerate(other):
        s.text(16 + 130 * (n % 3), 84 - 6 * (n // 3), f"{sizes_of(m, 'RW', match)}  {name}", c="#6c3f91")
    head(s, 14, 66, "When the tank is empty")
    notes(s, 14, 57, [
        "A float valve lets drinking water into the tank through an air gap, so that nothing can flow back.",
        "First flush throws away the dirty start of a shower; a full tank overflows to the spreader. Flush the charged pipes once a year.",
    ], 392)  # fmt: skip


# ---------------------------------------------------------------- rooms at 1:25
def room(s, m, places, win, scale, z0, z1, systems, floor):
    """Plan of a window of the home with its fixtures and the pipes in it, and two views; heights are above the floor"""
    x0, x1, y0, y1 = win
    k = 1000 / scale

    def inside(p):
        g = LineString([p.a[:2], p.b[:2]]) if math.hypot(*p.s.v[:2]) > 0.02 else None
        lo, hi = sorted((float(p.a[2]), float(p.b[2])))
        flat = box(x0, y0, x1, y1).intersects(g) if g else x0 <= p.a[0] <= x1 and y0 <= p.a[1] <= y1
        return flat and hi >= z0 and lo <= z1

    pipes = [p for p in m.pipes if p.sys in systems and inside(p)]
    fx = {n: f for n, f in outlets(m).items() if x0 < f["at"][0] < x1 and y0 < f["at"][1] < y1 and abs(f["floor"] - floor) < 0.5}
    (px, py), (ex, ey) = places
    spread = [np.ptp([f["at"][i] for f in fx.values()]) if fx else 0.0 for i in (0, 1)]
    along = 1 if spread[1] > spread[0] else 0
    lo_, span_ = (y0, y1 - y0) if along else (x0, x1 - x0)
    views = (
        ("seen from above", px, py, (lambda q: (px + (q[1] - y0) * k, py + (x1 - q[0]) * k)), (y1 - y0) * k, (x1 - x0) * k),
        (
            "seen from the left neighbour" if along else "seen from the street",
            ex,
            ey,
            (lambda q: (ex + (q[along] - lo_) * k, ey + (q[2] - z0) * k)),
            span_ * k,
            (z1 - z0) * k,
        ),
    )
    for what, vx, vy, f, wd, ht in views:
        s.rect(vx, vy, wd, ht, w=0.4, c=GREY)
        s.text(vx, vy - 5, what, c=GREY)
        words = draw.Words(s)
        for name, got in fx.items():
            a, b = f((*got["lo"][:2], got["lo"][2])), f((*got["hi"][:2], got["hi"][2]))
            ax0, ax1 = sorted((a[0], b[0]))
            ay0, ay1 = sorted((a[1], b[1]))
            ax0, ay0 = max(ax0, vx), max(ay0, vy)
            ax1, ay1 = min(ax1, vx + wd), min(ay1, vy + ht)
            if ax1 > ax0 and ay1 > ay0:
                s.rect(ax0, ay0, ax1 - ax0, max(0.6, ay1 - ay0), fill="#eeeeea", w=0.2, c=GREY)
        if what != "seen from above":
            fy = vy + (floor - z0) * k
            s.line(vx, fy, vx + wd, fy, w=0.6)
            s.text(vx + wd + 1, fy - 3, "floor")
        else:
            for w in P.WALLS:
                wx0, wx1, wy0, wy1 = (w.a, w.b, w.lo, w.lo + w.t) if w.way == "x" else (w.lo, w.lo + w.t, w.a, w.b)
                if abs(w.floor - floor) < 0.5 and wx0 < x1 and wx1 > x0 and wy0 < y1 and wy1 > y0:
                    a, b, c, d = max(wx0, x0), max(wy0, y0), min(wx1, x1), min(wy1, y1)
                    s.rect(*f((c, b)), (d - b) * k, (c - a) * k, fill="#d4d4d0", w=0.15, c=GREY)
        seen, said_ = {}, []
        for p in pipes:
            _, colour, st, *_ = LEGEND[p.sys]
            a, b = f(p.a), f(p.b)
            clip = LineString([a, b]).intersection(box(vx, vy, vx + wd, vy + ht))
            if math.dist(a, b) < 0.6:
                if vx <= a[0] <= vx + wd and vy <= a[1] <= vy + ht:
                    s.circ(*a, max(0.6, p.od / 2 * k), w=0.3, c=colour)
                continue
            if clip.geom_type != "LineString" or clip.is_empty:
                continue
            s.line(*clip.coords[0], *clip.coords[-1], w=max(0.3, min(p.od * k, 2.4) * 0.35), c=colour, st=st)
            buried = what != "seen from above" and max(p.a[2], p.b[2]) < floor
            if not buried and clip.length > seen.get((p.sys, p.run), (0,))[0]:
                seen[p.sys, p.run] = (clip.length, clip.interpolate(0.5, normalized=True).coords[0], p)
        words.block(0, 0, 420, vy - 12)
        for key, (_, at_, p) in sorted(seen.items()):
            holder = type("v", (), dict(words=words))
            if any(t == code(p) and math.dist(at_, q) < 22 for t, q in said_):
                SEEN.add(key)
            elif place(holder, *at_, code(p), c=LEGEND[p.sys][1], reach=(2.6, 5, 8, 11, 15)):
                said_.append((code(p), at_))
                SEEN.add(key)
        for name, got in fx.items():
            for sys_ in ("C", "H", "RW", "WS"):
                if sys_ in got and what != "seen from above":
                    run = ("WS", name) if sys_ == "WS" else (sys_, f"to {name}")
                    ps = [p for p in pipes if (p.sys, p.run) == run]
                    if not ps:
                        continue
                    end = ps[0].a if sys_ == "WS" else ps[-1].b
                    a = f(end)
                    if vx <= a[0] <= vx + wd and vy <= a[1] <= vy + ht:
                        holder = type("v", (), dict(words=words))
                        place(holder, *a, f"{1000 * got[sys_]:+.0f}", c=LEGEND[sys_][1], reach=(3, 6, 9))
            if what == "seen from above":
                holder = type("v", (), dict(words=words))
                place(holder, *f((*got["at"], floor)), short(name), c=GREY, reach=(3, 6, 9, 13))
    return fx


def at_fixtures(s, m, fx, x, y):
    """A table of what each fixture of a room gets: size of the pipe and height of the outlet above the floor"""
    runs = runs_of(m)
    cols = (("C", "cold"), ("H", "hot"), ("RW", "rain"), ("WS", "waste"))
    s.text(x, y, "at", bold=True)
    for i, (_, t) in enumerate(cols):
        s.text(x + 44 + 30 * i, y, t, bold=True)
    for n, (name, got) in enumerate(sorted(fx.items()), 1):
        yy = y - 5.4 * n
        s.text(x, yy, short(name)[:24])
        for i, (sys_, _) in enumerate(cols):
            ps = runs.get(("WS", name) if sys_ == "WS" else (sys_, f"to {name}"))
            if ps and sys_ in got:
                end = ps[0] if sys_ == "WS" else ps[-1]
                SEEN.add((sys_, end.run))
                s.text(x + 44 + 30 * i, yy, f"{code(end)}, {1000 * got[sys_]:+.0f}", c=LEGEND[sys_][1])


def rooms(m, mark, no):
    for n, (title, key, pad) in enumerate((("Bathroom of the parents", "Bath", None), ("Second kitchen", "Second kitchen", None))):
        name = "Parents' bath, dressing" if n == 0 else "Second kitchen"
        rx0, rx1, ry0, ry1, floor = P.ROOMS[name]
        s = H(f"H-{no + n:02d}", f"{title} with its risers", "1:25", mark)
        head(
            s, 14, 284, f"{title}: every pipe, seen from above and from the wet wall", "Codes are sizes; a number with a sign is a height above the floor, mm."
        )
        win = (rx0 - 0.08, rx1 + 0.08, ry0 - 0.08, ry1 + 0.08)
        fx = room(s, m, ((22, 118), (222, 150)), win, 25, floor - 0.35, floor + 2.25, ("C", "H", "HR", "RW", "WS", "VT"), floor)
        head(s, 222, 132, "At each fixture: pipe and height of its outlet")
        at_fixtures(s, m, fx, 222, 122)
        symbols_narrow(s, 16, 106, ("WS", "VT", "C", "H", "HR", "RW"), 190)


# ---------------------------------------------------------------- pool and pond
def then(a, b):
    """A size, and the size it becomes where that is another one"""
    return a if a == b else f"{a}, then {b}"


def valve_sign(s, x, y, mk, up=True, side=False):
    s.poly([(x - 3, y - 1.8), (x - 3, y + 1.8), (x + 3, y - 1.8), (x + 3, y + 1.8)], fill="white", w=0.3)
    if side:  # on an upright length the mark stands beside it
        s.text(x + 5, y, mk, c=RED, bg=True)
    else:
        s.text(x, y + 5 if up else y - 5, mk, ha="center", c=RED, bg=True)


def pump_sign(s, x, y):
    s.circ(x, y, 5.5, fill="white", w=0.4)
    s.poly([(x - 2.5, y - 3.5), (x - 2.5, y + 3.5), (x + 5.2, y)], fill=INK, w=0.2)


def flow(s, pts, c, st="-", w=0.7):
    s.pl(pts, w=w, c=c, st=st)
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    L = math.hypot(x1 - x0, y1 - y0) or 1
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    s.poly([(x1, y1), (x1 - 3.2 * ux - 1.4 * uy, y1 - 3.2 * uy + 1.4 * ux), (x1 - 3.2 * ux + 1.4 * uy, y1 - 3.2 * uy - 1.4 * ux)], fill=c, w=0.1, c=c)


def mark_of(m, start):
    return next((mk for mk, q in valve_marks(m) if q.name.startswith(start)), "-")


def pool(m, mark, no, said):
    s = H(f"H-{no:02d}", "Swimming pool: scheme of the water", "no scale", mark)
    head(s, 14, 284, "Swimming pool, salt water", "Every valve, pump, filter and the way of the wash water. Not to scale. S: uPVC pressure pipe, DN.")
    c = LEGEND["PL"][1]
    q = lambda match: sizes_of(m, "PL", match)
    s.rect(24, 150, 150, 80, fill=PALE, w=0.6, c=BLUE)
    s.text(99, 190, "pool", 4.0, ha="center", c=BLUE)
    for x in (70, 110):
        s.rect(x - 7, 151, 14, 4, fill=INK)
    s.text(90, 160, "two main drains, anti-entrapment", ha="center")
    for y in (222, 206):
        s.rect(170, y - 4, 8, 8, fill="#777777")
    s.text(168, 236, "two skimmers", ha="right")
    for y in (218, 195, 172):
        s.circ(24, y, 2.2, fill=TEAL)
    s.text(30, 236, "three returns")
    flow(s, [(70, 151), (70, 130), (236, 130)], c)
    s.line(110, 151, 110, 130, w=0.7, c=c)
    s.text(72, 134, then(q("^main drain [12]$"), q("^main drains to the box")), c=c)
    valve_sign(s, 215, 130, mark_of(m, "Valve of the main drains"), up=False)
    flow(s, [(178, 222), (192, 222), (192, 144), (236, 144)], c)
    s.line(178, 206, 192, 206, w=0.7, c=c)
    s.text(194, 226, then(q("^skimmer [12]$"), q("^skimmers to")), c=c)
    valve_sign(s, 215, 144, mark_of(m, "Valve of the skimmers"))
    s.line(236, 130, 236, 144, w=0.7, c=c)
    flow(s, [(236, 137), (254, 137)], c)
    pump_sign(s, 260, 137)
    s.text(260, 126, "pump", ha="center")
    s.text(260, 121, "variable speed", ha="center")
    flow(s, [(266, 137), (292, 137)], c)
    s.rect(292, 122, 22, 30, fill="#e8eef0", w=0.4)
    s.text(303, 116, "cartridge filter", ha="center")
    flow(s, [(314, 137), (338, 137)], c)
    s.rect(338, 130, 30, 14, fill="#e8eef0", w=0.4)
    s.text(353, 116, "salt chlorinator", ha="center")
    s.text(268, 141, q("^pump to filter"), c=c)
    s.text(316, 141, q("^filter to"), c=c)
    s.pl([(368, 137), (392, 137), (392, 262), (14, 262), (14, 172)], w=0.7, c=c)
    for y in (218, 195, 172):
        flow(s, [(14, y), (21.8, y)], c)
    valve_sign(s, 392, 160, mark_of(m, "Valve on the pressure"), side=True)
    s.text(200, 266, f"back to the pool {q('^back to the pool')}; returns {q('^return ')}", c=c, ha="center")
    s.rect(250, 108, 126, 46, w=0.3, c=GREY)
    s.text(252, 158, "in the lined box beside the pool", c=GREY)
    flow(s, [(99, 150), (99, 105), (150, 105)], TEAL, st=(0, (5, 2)))
    s.text(152, 105, f"overflow {q('^overflow of the pool')} to the storm outlet", c=TEAL)
    s.text(152, 97, f"fill: cold water through a tundish (air gap), then {q('^from the tundish')} to the skimmer line", c=BLUE)
    s.text(152, 89, "relief valve in the floor against ground water under an empty pool")
    flow(s, [(303, 108), (303, 80), (340, 80)], BROWN, st=(0, (5, 2)))
    s.text(342, 80, "wash-down to shaft", c=BROWN)
    head(s, 14, 76, "Looking after it")
    notes(s, 14, 66, [t for t in said["ponds"] if t.startswith("pool")] + [
        "A cartridge filter has no backwash: lift it out and hose it at the wash-down gully, which drains to the sewage shaft, never to garden or sea.",
        "Close the valves of drains, skimmers and pressure side before the pump or filter is opened. No pipe joins pool and pond.",
    ], 392)  # fmt: skip
    head(s, 260, 236, "Valves")
    rows = [(mk, q_.name.split(",")[0]) for mk, q_ in valve_marks(m) if q_.tag[:2] == "26"]
    wrapped(s, 260, 226, [("mark", 16), ("valve", 108)], rows)


def pond(m, mark, no):
    s = H(f"H-{no:02d}", "Stream and pond: scheme of the water", "no scale", mark)
    head(s, 14, 284, "Stream and pond", "The water goes round: pond, drum filter, biofilter, two pumps, lamp, spring, five pools, pond. P: uPVC, DN.")
    q = lambda match: sizes_of(m, "ST", match)
    c = TEAL
    s.rect(16, 188, 96, 46, fill=PALE, w=0.6, c=c)
    s.text(64, 226, "pond", 4.0, ha="center", c=c)
    s.text(64, 194, "two bottom drains, skimmer", ha="center")
    for x in (34, 60):
        s.rect(x - 5, 189, 10, 3, fill=INK)
    s.rect(104, 216, 8, 8, fill="#777777")

    def unit(x, y, w, lines):
        box_text(s, x, y + 3 + 2.3 * len(lines), w, lines, fill="#e8eef0")

    for x, mk in ((34, mark_of(m, "Valve of bottom drain 1")), (60, mark_of(m, "Valve of bottom drain 2"))):
        s.line(x, 189, x, 168, w=0.7, c=c)
        valve_sign(s, x, 178, mk, side=True)
    flow(s, [(34, 168), (134, 168)], c)
    flow(s, [(112, 220), (123, 220), (123, 176), (134, 176)], c)
    s.text(36, 162, f"drains {q('^bottom drain')}, skimmer {q('^skimmer')}", c=c)
    unit(134, 170, 34, ["drum", "filter"])
    flow(s, [(168, 172), (180, 172)], c)
    unit(180, 170, 34, ["bio-", "filter"])
    s.line(214, 172, 226, 172, w=0.7, c=c)
    s.text(228, 165, f"then {q('^biofilter to')}", c=c)
    s.line(226, 150, 226, 194, w=0.7, c=c)
    for y, name, start in ((194, "stream", "stream"), (150, "pond", "pond")):
        flow(s, [(226, y), (246, y)], c)
        valve_sign(s, 236, y, mark_of(m, f"Valve before the pump of the {start}"))
        pump_sign(s, 252, y)
        s.line(258, y, 286, y, w=0.7, c=c)
        valve_sign(s, 272, y, mark_of(m, f"Check valve and union behind the pump of the {start}"))
        s.text(252, y - 10, f"pump of the {name}", ha="center")
        s.line(286, y, 286, 172, w=0.7, c=c)
    flow(s, [(286, 172), (300, 172)], c)
    unit(300, 170, 30, ["UV", "lamp"])
    s.pl([(286, 182), (293, 182), (293, 192), (337, 192), (337, 172), (330, 172)], w=0.5, c=c, st=(0, (4, 2)))
    s.text(300, 196, f"way round {q('^way round')}", c=c)
    s.pl([(330, 166), (350, 166)], w=0.7, c=c)
    flow(s, [(350, 166), (350, 250), (326, 250)], c)
    s.text(353, 232, f"up {q('^up to the spring')}", c=c)
    unit(270, 246, 56, ["spring at the gate", "above its water"])
    flow(s, [(270, 250), (200, 250)], c)
    unit(134, 246, 64, ["stream, five pools", "with a refuge above"])
    flow(s, [(134, 250), (64, 250), (64, 236)], c)
    flow(s, [(350, 166), (350, 130), (96, 130), (96, 188)], c)
    s.text(150, 134, f"valve {mark_of(m, 'Valve between stream and jet')} shares the flow: jet into the pond {q('^jet into')}", c=c)
    valve_sign(s, 350, 148, mark_of(m, "Valve between stream and jet"), side=True)
    s.text(16, 118, f"Air: pump on battery, {sizes_of(m, 'AIR', '.')} to two diffusers in the pond and one in the refuge.")
    s.text(
        16,
        111,
        f"Top-up from the rain water through a float valve {mark_of(m, 'Float valve of the top-up of the pond')} with an air gap, falling "
        f"into a cup, {q('^from the cup')} to the drum filter.",
    )
    s.text(16, 104, f"Backwash: the drum filter rinses itself; its sludge is pumped to the sewage shaft ({sizes_of(m, 'RM', '^sludge')}) through an air gap.")
    s.text(16, 97, "Monsoon: the pond goes over its lip into a box under a grate and two DN150 pipes to the outlet at the back.")
    sizes_of(m, "ST", "^suction|^pumps to|^pump of the pond to|^behind the lamp")
    s.text(16, 90, f"Suctions {q('^suction')}; pumps to lamp {q('^pumps to|^pump of the pond to|^behind')}.")
    s.head(14, 80, "Long section of the stream, heights enlarged")
    levels = [level for _, _, level in P.POOLS]
    Z = lambda z: 46 + (z - min(levels)) * 22 / (max(levels) - min(levels))
    lo_y, hi_y = P.POOLS[0][0], P.POOLS[-1][1]
    X = lambda y: 20 + (y - lo_y) * 380 / (hi_y - lo_y)
    for k, (y0, y1, level) in enumerate(P.POOLS):
        s.rect(X(y0), Z(level) - 4, X(y1) - X(y0), 4, fill=PALE, w=0.25, c=c)
        s.text((X(y0) + X(y1)) / 2, Z(level) - 7.5, f"{level:+.2f}", ha="center", bg=True)


# ---------------------------------------------------------------- machine rooms
def free_space(m, x0, x1, y0, y1, z0, z1, step=0.05):
    """The largest clear rectangle of a floor, as (area, x0, x1, y0, y1): where the person who looks after the machines stands"""
    nx, ny = int((x1 - x0) / step), int((y1 - y0) / step)
    xy = np.array([(x0 + (i + 0.5) * step, y0 + (j + 0.5) * step) for i in range(nx) for j in range(ny)])
    taken = np.zeros(len(xy), bool)
    for q in m.all:
        if q.hi[2] <= z0 or q.lo[2] >= z1 or q.hi[0] < x0 or q.lo[0] > x1 or q.hi[1] < y0 or q.lo[1] > y1:
            continue
        if q.name.startswith(("Sleeve", "Room of the pond", "Machines of the swimming pool", "Lining of the box")) or q.tag[:2] in ("07", "12"):
            continue
        upright = abs(q.v[0]) + abs(q.v[1]) < 1e-9
        ends = np.vstack([q.o, q.o + q.v])[:, :2]
        g = shadow(dict(o=q.o, v=q.v, holes=q.p["holes"])) if upright else MultiPoint(ends).convex_hull
        taken |= shapely.contains_xy(g.buffer(0.01), xy[:, 0], xy[:, 1])
    taken = taken.reshape(nx, ny)
    best, run = (0.0, x0, x0, y0, y0), np.zeros(ny, int)
    for i in range(nx):
        run = np.where(taken[i], 0, run + 1)
        for j in range(ny):
            h = run[j]
            for k in range(j, ny):
                h = min(h, run[k])
                if h == 0:
                    break
                w = k - j + 1
                if min(h, w) * step >= 0.45 and h * w * step * step > best[0]:
                    best = (h * w * step * step, x0 + (i - h + 1) * step, x0 + (i + 1) * step, y0 + j * step, y0 + (k + 1) * step)
    return best


def machine(s, m, ox, oy, lo, hi, title, tags, marks, stand):
    """Plan and section at 1:25 of a box of the model, with what stands in it and the place of the person"""
    k = 40.0
    x0, x1, y0, y1, z0, z1 = lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]
    plan_ = lambda x, y: (ox + (y - y0) * k, oy + (x1 - x) * k)
    gap = 14 + (max(0.0, stand[2] - x1) * k if stand else 0.0)
    sec = lambda y, z: (ox + (y - y0) * k, oy - gap - (z1 - z0) * k + (z - z0) * k)
    head(s, ox, oy + (x1 - x0) * k + (max(0.0, x0 - stand[1]) * k if stand else 0.0) + 12, title)  # above the person's place
    here = [
        q
        for q in m.all
        if q.tag[:2] in tags
        and all(q.hi[i] > lo[i] - 0.02 and q.lo[i] < hi[i] + 0.02 for i in range(3))
        and not W.NAME.match(q.name)
        and not q.name.startswith(("Sleeve", "Room of the pond", "Lining", "Machines of"))
    ]
    s.rect(*plan_(x1, y0), (y1 - y0) * k, (x1 - x0) * k, w=0.8)
    s.rect(*sec(y0, z0), (y1 - y0) * k, (z1 - z0) * k, w=0.8)
    words = draw.Words(s)
    holder = type("v", (), dict(words=words))
    named = []
    for q in sorted(here, key=lambda q: q.lo[2]):
        a, b = max(q.lo[0], x0), min(q.hi[0], x1)
        c, d = max(q.lo[1], y0), min(q.hi[1], y1)
        e, f = max(q.lo[2], z0), min(q.hi[2], z1)
        if b > a and d > c and f > e:
            s.rect(*plan_(b, c), (d - c) * k, (b - a) * k, fill="#c9d8d8", w=0.2)
            s.rect(*sec(c, e), (d - c) * k, (f - e) * k, fill="#c9d8d8", w=0.2)
            base_ = q.name.split(",")[0]
            if base_ not in named and (d - c) * (b - a) > 0.015:
                named.append(base_)
    said = set()
    for p in m.pipes:
        if all(max(p.a[i], p.b[i]) > lo[i] and min(p.a[i], p.b[i]) < hi[i] for i in range(3)):
            colour = LEGEND[p.sys][1]
            for f_, ax in ((plan_, (0, 1)), (sec, (1, 2))):
                a, b = f_(*[p.a[i] for i in ax]), f_(*[p.b[i] for i in ax])
                frame = box(*f_(x1, y0), *f_(x0, y1)) if ax == (0, 1) else box(*f_(y0, z0), *f_(y1, z1))
                g = LineString([a, b]).intersection(frame) if math.dist(a, b) > 0.6 else None
                if g is not None and g.geom_type == "LineString" and not g.is_empty:
                    s.line(*g.coords[0], *g.coords[-1], w=0.4, c=colour)
                    if f_ == plan_ and g.length > 14 and code(p) not in said:
                        if place(holder, *g.interpolate(0.5, normalized=True).coords[0], code(p), c=colour, reach=(3, 6, 9)):
                            said.add(code(p))
    for n, base_ in enumerate(named, 1):
        q = next(q for q in here if q.name.split(",")[0] == base_)
        c = middle(q)
        place(holder, *plan_(min(max(c[0], x0), x1), min(max(c[1], y0), y1)), str(n), reach=(3, 6, 9))
    if stand:
        _, a, b, c, d = stand
        s.rect(*plan_(b, c), (d - c) * k, (b - a) * k, w=0.6, c=RED, hatch="//")
        s.text(ox, sec(y0, z0)[1] - 5, f"Hatched: free floor {d - c:.2f} x {b - a:.2f} m to stand or kneel.", c=RED)
    s.text(ox, sec(y0, z0)[1] - 10, f"Inside {y1 - y0:.2f} x {x1 - x0:.2f} m, {z1 - z0:.2f} m high. Above: plan; below: section.")
    return named


def machines(m, mark, no):
    s = H(f"H-{no:02d}", "Room of the pond and box of the pool machines", "1:25", mark)
    walls_ = m.named("Room of the pond, walls")
    floor_ = one(m, "Room of the pond, floor")
    lo = np.min([q.lo for q in walls_], axis=0)
    hi = np.max([q.hi for q in walls_], axis=0)
    inner = (np.array((lo[0] + 0.15, lo[1] + 0.15, floor_[1][2])), np.array((hi[0] - 0.15, hi[1] - 0.15, hi[2])))
    stand = free_space(m, inner[0][0], inner[1][0], inner[0][1], inner[1][1], inner[0][2] + 0.03, inner[0][2] + 1.2)
    named = machine(s, m, 16, 266 - (inner[1][0] - inner[0][0]) * 40, inner[0], inner[1], "Room of the pond", ("11", "25"), None, stand if stand[0] else None)
    box_ = one(m, "Machines of the swimming pool, in a box")
    sides = [
        free_space(m, a, b, box_[0][1], box_[1][1], box_[0][2] + 0.03, box_[0][2] + 1.2)
        for a, b in ((box_[1][0], box_[1][0] + 0.9), (box_[0][0] - 0.9, box_[0][0]))
    ]
    beside = max(sides)
    top_ = 262 - (box_[1][0] - box_[0][0]) * 40 - 14 - (max(0.0, box_[0][0] - beside[1]) * 40 if beside[0] else 0.0)
    named_ = machine(s, m, 250, top_, box_[0], box_[1], "Box of the pool machines", ("26",), None, beside if beside[0] else None)
    y = 58
    for x, title, rows in ((16, "room", named), (250, "box", named_)):
        head(s, x, y + 7, f"In the {title}")
        for n, t in enumerate(rows[:12], 1):
            s.text(
                x + (n - 1) // 4 * 64,
                y - 4 - 4.6 * ((n - 1) % 4),
                f"{n} {t}".replace(" of the room of the pond", "")
                .replace(" of the pond", "")
                .replace("Check valve and union behind the", "Check valve,")
                .replace(" of the pool", "")[:36],
            )
    s.text(250, 33, "One kneels on the lawn (top of the plan) and lifts the lid; the lining is at the garden wall.")
    s.text(16, 33, "Down by the ladder under a lockable cover, a few times a year. Vent, sump pump and alarm float.")


# ---------------------------------------------------------------- schedules and figures
def schedules(m, mark, no):
    s = H(f"H-{no:02d}", "Schedules: pits, levels, valves, outlets", "no scale", mark)
    head(s, 14, 284, "Pits and levels")
    rows, n = [], 0
    for name in sorted(
        {q.name.rsplit(",", 1)[0] for q in m.all if q.name.startswith(("Court pit", "Pit of the side", "First flush pit")) and q.name.endswith(", floor")}
    ):
        n += 1
        lo, hi = one(m, f"{name}, floor")
        x, y = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        rows.append((f"P{n}", name, f"{x:.2f}", f"{y:.2f}", f"{m.ground(x, y):+.2f}", f"{hi[2] + 0.12:+.2f}", f"{m.ground(x, y) - hi[2] - 0.12:.2f}"))
    lo, hi = one(m, "Pumps for the waste water, shaft")
    x, y = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    inlet = min(invert(p, 1) for p in m.pipes if p.sys == "WS" and math.dist(p.b[:2], (x, y)) < 0.6)
    rows.append(("S", "sewage shaft", f"{x:.2f}", f"{y:.2f}", f"{m.ground(x, y):+.2f}", f"{inlet:+.2f}", f"{m.ground(x, y) - inlet:.2f}"))
    y = table(s, 14, 278, [("mark", 14), ("pit", 56), ("x", 16), ("y", 16), ("top", 18), ("invert", 18), ("deep", 16)], rows, h=4.6)
    head(s, 14, y - 10, "Valves")
    vrows = []
    for mk, q in valve_marks(m):
        c = middle(q)
        vrows.append((mk, re.sub(r", in the box|, turned from above|: the air gap.*|: air gap.*", "", q.name), f"{c[0]:.2f}", f"{c[1]:.2f}", f"{c[2]:+.2f}"))
    cols = [("mark", 12), ("valve", 122), ("x", 14), ("y", 14), ("level", 16)]
    room_ = int((y - 18 - 30) / 4.6) - 1
    table(s, 14, y - 18, cols, vrows[:room_], h=4.6)
    head(s, 214, 284, "Outlets above their floor, mm")
    orows = [(short(n_), *(f"{1000 * got[k]:.0f}" if k in got else "" for k in ("C", "H", "RW", "WS"))) for n_, got in outlets(m).items()]
    table(s, 214, 278, [("fixture", 80), ("cold", 24), ("hot", 24), ("rain", 24), ("waste", 24)], orows[:52], h=4.6)
    if vrows[room_:] or orows[52:]:
        s2 = H(f"H-{no + 1:02d}", "Schedules: valves and outlets, continued", "no scale", mark)
        head(s2, 14, 284, "Valves, continued")
        table(s2, 14, 278, cols, vrows[room_:][:46])
        if orows[52:]:
            head(s2, 214, 284, "Outlets, continued")
            table(s2, 214, 278, [("fixture", 80), ("cold", 24), ("hot", 24), ("rain", 24), ("waste", 24)], orows[52:104])
        return 2
    return 1


def sleeves(m):
    """Every sleeve through a beam, plate or joist: one for each pipe and place"""
    got = []
    for q in m.all:
        if (
            not q.name.startswith("Sleeve ")
            or q.tag[:1] != "2"
            or " for " not in q.name
            or not re.search(r"beam|Beam|Top plate|joist", q.name.split(" through ")[-1])
        ):
            continue
        member = re.sub(r", wall", " wall", q.name.split(" through ")[1])
        c = middle(q)
        pipe = next(p for p in m.pipes if p.s.name == q.name.split(" for ")[1].split(" through ")[0])
        if not any(g["member"] == member and math.dist(g["c"], c) < 0.15 for g in got):
            got.append(dict(member=member, c=c, d=pipe.od + 0.004, pipe=code(pipe)))
    got.sort(key=lambda g: (round(g["c"][1]), g["c"][0]))
    for n, g in enumerate(got, 1):
        g["mark"] = str(n)
    return got


def sleeve_sheets(m, mark, no):
    got = sleeves(m)
    for k, half in enumerate(HALVES):
        name, ys = half
        s = H(f"H-{no + k:02d}", f"Sleeves through beams, {name}", "1:75", mark)
        head(s, 14, 284, f"Sleeves through beams and plates, {name}")
        v = Plan(s, 40, 37.5, 75, ys, xs=(0.3, 16.9))  # from the side way to the stream
        walls(v)
        for q in m.named("Ground beam"):
            v.shape(box(q.lo[0], q.lo[1], q.hi[0], q.hi[1]), fill="#efeee9", w=0.08, c="#aaaaaa")
        v.grid()
        mine = (
            [g for g in got if ys[0] <= g["c"][1] < (ys[1] if k else HALVES[1][1][0]) and v.has(*g["c"][:2])]
            if k == 0
            else [g for g in got if g["c"][1] >= HALVES[1][1][0] and v.has(*g["c"][:2])]
        )
        for g in mine:
            s.circ(*v.P(*g["c"][:2]), 0.8, w=0.3, c=RED)
        left = [g for g in mine if not place(v, *v.P(*g["c"][:2]), g["mark"], c=RED, reach=(2.6, 4.5, 6.5, 9, 12, 16, 21))]
        x = v.ox + v.w + 9
        y = head(s, x, 268, "Read")
        notes(s, x, y, [
            "Each number: one sleeve, see the schedule of sleeves for level and size.",
            "Grey: ground beams, from the structural model.",
            "Sleeves are cast in; no beam is cored afterwards without the engineer. No drain or vent goes down through a beam.",
            *([f"Too close to number here, see the schedule: {', '.join(g['mark'] for g in left)}."] if left else []),
        ], 405 - x)  # fmt: skip
    per, n = 4 * 50, 0
    for page in range(math.ceil(len(got) / per)):
        s = H(f"H-{no + 2 + page:02d}", "Schedule of sleeves", "no scale", mark)
        head(
            s,
            14,
            284,
            "Sleeves through beams and plates",
            "Place in metres (x from the left neighbour, y from the street), level of the axis, the pipe, inside size of the sleeve in mm.",
        )
        for col in range(4):
            part = got[page * per + col * 50 : page * per + (col + 1) * 50]
            if not part:
                continue
            x0 = 14 + 99 * col
            y = 268
            for t, dx in (("no", 0), ("x", 9), ("y", 21), ("level", 33), ("pipe", 47), ("mm", 60), ("through", 69)):
                s.text(x0 + dx, y, t, bold=True)
            for i, g in enumerate(part):
                yy = y - 4.6 * (i + 1)
                kinds = (("Ground", "ground beam"), ("Footing", "footing"), ("Top", "plate"), ("Floor", "joist"))
                kind = next((b for a, b in kinds if g["member"].startswith(a)), "bond beam")
                row = (g["mark"], f"{g['c'][0]:.2f}", f"{g['c'][1]:.2f}", f"{g['c'][2]:+.2f}", g["pipe"], f"{1000 * g['d']:.0f}", kind)
                for t, dx in zip(row, (0, 9, 21, 33, 47, 60, 69)):
                    s.text(x0 + dx, yy, t)
        n += 1
    return 2 + n, len(got)


QUESTIONS = (
    ("Why pump the sewage?", "The floors lie below the street sewer; two pumps, on the battery; 789 L of room if all fails."),
    ("Why the rain tank under the cars?", "No room lost, water dark and cool; standing in the garden it is what one sees from the gate."),
    ("Why two hot water units?", "One would mean 25 m and more of ring to the back, losing heat; with two, one still works."),
    ("Why six manifolds?", "Each tap shuts off alone behind a door, no joint in a floor, hot water within 15 s."),
    ("Why does the pond overflow at the sea end?", "Lowest side, 3 m to the low wall; by the terrace the pipes would have to pass the pool."),
    ("What keeps a child or dog out of it?", "Four flush stones of 19 kg with 10 mm slots, and a comb with 10 mm gaps under them."),
    ("What if a third of its comb is blocked?", "It still takes 45 L/s, twice the 21 L/s of the design cloudburst."),
    ("Where is the pond room, and why?", "Under the terrace at pond level: filters fill by themselves, nothing is seen or heard."),
    ("Why are the pool machines so far?", "17.3 m from the nearest bed, lined towards the neighbour, along the wall: no box before the sea."),
    ("What if nobody is home for three weeks?", "Pond and tank top up by themselves; a burst is closed by the leak valve."),
)


def key_plan(s, m, ox, oy):
    """The whole plot at 1:250 with where each thing of the water stands; street left, sea right"""
    k = 4.0
    at = lambda x, y: (ox + y * k, oy + (20 - x) * k)
    s.rect(ox, oy, 50 * k, 20 * k, w=0.3, c=GREY)
    for w in P.WALLS:
        a, b, c, d = (w.a, w.b, w.lo, w.lo + w.t) if w.way == "x" else (w.lo, w.lo + w.t, w.a, w.b)
        if w.floor < P.U - 0.5:
            s.rect(*at(b, c), (d - c) * k, (b - a) * k, fill="#d4d4d0", w=0.1, c=GREY)
    a, b, c, d = P.SWIM
    s.rect(*at(b, c), (d - c) * k, (b - a) * k, fill=PALE, w=0.25, c=BLUE)
    things = (
        ("Water meter", "meter", 0, 3),
        ("Rainwater tank under the cars, walls", "rain water tank", 0, -1),
        ("Heat pump for hot water, front", "heat pump, front", 8, 5),
        ("Heat pump for hot water, back", "heat pump, back", -14, -6),
        ("Pumps for the waste water, shaft", "sewage shaft", 3, -7),
        ("Manifold M3, cabinet", "manifolds M1 to M6", 3, 5),
        ("Room of the pond", "pond room", -10, 7),
        ("Machines of the swimming pool, in a box", "pool machines", -14, -6),
        ("Spreader at the end of the garden", "spreader", -16, 4),
    )
    for name, label, dx, dy in things:
        q = one(m, name)
        lo, hi = q
        x, y = at((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)
        s.circ(x, y, 1.1, fill=TEAL, w=0.2, c=TEAL)
        s.line(x, y, x + dx, y + dy, w=0.2, c=INK)
        s.text(x + dx, y + dy - (3 if dy < 0 else 0), label, bg=True)


def figures(m, mark, said, sheets, counted):
    """The front sheet: what an engineer reads first"""
    s = H("H-01", "Hydraulic: figures, assumptions, sheets", "no scale", mark)
    y = head(s, 14, 284, "Figures, walked and measured on the model")
    lines_ = [t for k in ("gutters", "storm", "waste", "supply", "ponds", "quiet") for t in said[k]]
    notes(s, 14, y, lines_, 192)
    head(s, 14, 134, "Where the things of the water stand (1:250, street left, sea right)")
    key_plan(s, m, 14, 42)
    y = head(s, 214, 284, "Assumed, to be confirmed before building")
    a = W.ASSUMED
    y = notes(s, 214, y, [
        f"Design burst {a['rain']:.0f} mm/h over 5 minutes (read the Bureau of Meteorology figure); a downpipe takes {a['downpipe']} L/s.",
        f"Mains {a['mains']:.0f} kPa, at least {a['residual']:.0f} kPa left at a tap; hot water at the tap within {a['wait']:.0f} s.",
        f"{a['persons_litres']:.0f} L of waste a day; the shaft keeps {a['storage_hours']:.0f} h of it.",
        "Sizes and falls follow common practice of AS/NZS 3500, from memory: the text of the standard was not read.",
        "Ground levels, soil and ground water are assumed: no survey yet.",
        f"Pipe by the sea: {W.MATERIALS}.",
    ], 192)  # fmt: skip
    y = head(s, 214, y - 4, "Not calculated, and open")
    y = notes(s, 214, y, [f"Not calculated: {W.NOT_CALCULATED}.", f"Open: {W.OPEN}.",
                          "A hydraulic designer and a licensed plumber size and lay every pipe. Nothing here is approved for building."], 192)  # fmt: skip
    y = head(s, 214, y - 4, "Sheets")
    for k, (lo, hi, what) in enumerate(sheets):
        s.text(214, y - 4.6 * k, f"H-{lo:02d}" + (f" to H-{hi:02d}" if hi > lo else ""), bold=True)
        s.text(246, y - 4.6 * k, what)
    y = head(s, 220, y - 4.6 * len(sheets) - 4, "Ten questions an inspector asks")
    for k, (q, ans) in enumerate(QUESTIONS):
        s.text(220, y - 8.4 * k, q, bold=True)
        s.text(220, y - 8.4 * k - 4.1, ans)


def make(model=None, results=None):
    """Draws the set. model: the data of a model, or None to read adults.json of the folder of the results"""
    if model is None:
        folder = results["folder"] if isinstance(results, dict) else results
        model = json.loads((pathlib.Path(folder) / "adults.json").read_text())
    mark = hashlib.sha1(json.dumps(model, sort_keys=True).encode()).hexdigest()[:8]
    m = W.Model(model)
    said = {name: check(m)[1] for name, check in W.CHECKS.items()}
    SEEN.clear()
    first = len(sheet.SHEETS)
    storm_plans(m, mark, 2)
    waste_plans(m, mark, 4)
    supply_plans(m, mark, 6)
    outside(m, mark, 8)
    riser_water(m, mark, 9)
    riser_waste(m, mark, 10)
    riser_rain(m, mark, 11)
    rooms(m, mark, 12)
    pool(m, mark, 14, said)
    pond(m, mark, 15)
    machines(m, mark, 16)
    n = schedules(m, mark, 17)
    k, counted = sleeve_sheets(m, mark, 17 + n)
    end = 17 + n + k - 1
    listed = [
        (2, 3, "roof water and storm water, 1:75"), (4, 5, "waste water and vents, 1:75"), (6, 7, "cold, hot and rain water, 1:75"),
        (8, 8, "pipes outside the home, 1:100"), (9, 11, "riser schemes: water, waste, rain water"),
        (12, 13, "bathroom of the parents, second kitchen, 1:25"), (14, 15, "pool and pond, schemes"), (16, 16, "pond room and pool machines, 1:25"),
        (17, 16 + n, "schedules: pits, valves, outlets"), (17 + n, 18 + n, "sleeves through beams, 1:75"),
        (19 + n, end, f"schedule of {counted} sleeves"),
    ]  # fmt: skip
    figures(m, mark, said, listed, counted)
    sheet.SHEETS[first:] = sorted(sheet.SHEETS[first:], key=lambda q: q.no)


def unnamed(data):
    """Runs of pipe whose size no sheet says"""
    return sorted(set(runs_of(W.Model(data))) - SEEN)


if __name__ == "__main__":
    from matplotlib.backends.backend_pdf import PdfPages

    data = json.loads(pathlib.Path(sys.argv[1]).read_text())
    make(data)
    faults = [f for s in sheet.SHEETS for f in sheet.layout_faults(s)] + small_text()
    faults += [f"no sheet says the size of '{a} {b}'" for a, b in unnamed(data)]
    with PdfPages(sys.argv[2]) as pdf:
        for s in sheet.SHEETS:
            pdf.savefig(s.fig)
    print("\n".join(faults[:70]))
    print(f"=> {len(sheet.SHEETS)} sheets, {len(faults)} faults")
    sys.exit(int(bool(faults)))  # a sheet that cannot be read, or a pipe without its size, stops whoever runs this
