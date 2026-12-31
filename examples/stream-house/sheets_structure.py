#!/usr/bin/env python3
"""The sheets of the structure of the stream house, A3.

  python3 sheets_structure.py MODEL.json OUT.pdf [--planted]      draws them alone and runs the layout test

make(model, results) adds them to the set that somebody else binds. Plans and sections are cut from the model; numbers come from
structure/calc.py and structure/bars.py. The order: what a sceptical engineer reads first (the way of the forces, the second solver, what
if), then the plans in two halves on one grid, the reinforcement, the sections and details, the schedules and the bar list, the results.
The title block of every sheet carries the mark of the model that it was drawn from.
"""

import collections
import itertools
import json
import pathlib
import re
import sys

import numpy as np
import evidence
import plan as P
from revision import REVISION
import sheet
import sheets_forces
import sheets_rebar
from sheets_kit import (
    BLUE,
    BODY,
    BROWN,
    CONC,
    FILLS,
    GLASS,
    GREEN,
    GREY,
    GRID_X,
    GRID_Y,
    HALVES,
    INK,
    MASON,
    RED,
    SOIL,
    STEEL,
    WOOD,
    Elev,
    Model,
    Plan,
    Words,
    bubble,
    chunks,
    head,
    new,
    notes,
    shadow,
    small_text,
    table,
    wrapped,
)
from structure import bars as B
from structure import calc
from structure import design as S

NUMBER = itertools.count(1)


def next_no():
    return f"S-{next(NUMBER):02d}"


# ------------------------------------------------------------------ what the marks mean
def beam_marks():
    return [dict(b, mark=f"GB{k}") for k, b in enumerate(S.foundation()[0], 1)]


def pile_marks():
    return [dict(p, mark=f"P{k}") for k, p in enumerate(S.foundation()[1], 1)]


def lintel_marks():
    return {name: f"L{k}" for k, (name, *_) in enumerate(S.lintels(), 1)}


def roof_marks(m):
    """Every roof member of the model -> its mark: trusses T and rafters R by section and length, hips H each"""
    out, kinds = {}, collections.defaultdict(list)
    for p in m.named(r"(Truss top chord|Rafter|Hip or ridge) \d+"):
        ext = p["hi"] - p["lo"]
        length = round(float(np.sqrt((ext**2).sum())) * 10) / 10
        if p["name"].startswith("Hip"):
            kinds["H", p["name"].split(",")[0]].append((p, length))
        elif p["name"].startswith("Truss"):
            kinds["T", f"{length:5.1f}"].append((p, length))
        else:
            deep = S.RAFTER["exposed deep"][1] if length > 4.0 else S.RAFTER["exposed"][1]
            kinds["R", f"{deep:.2f} {length:5.1f}"].append((p, length))
    count = collections.Counter()
    rows = []
    for (letter, key), got in sorted(kinds.items(), key=lambda kv: (kv[0][0], len(kv[0][1]), kv[0][1])):
        count[letter] += 1
        mark = f"{letter}{count[letter]}"
        for p, _ in got:
            out[p["name"]] = mark
        rows.append((mark, letter, len(got), max(length for _, length in got), got[0][0]))
    return out, rows


# ------------------------------------------------------------------ plans
def plan_pair(title, sub, draw, side=None, scale=75):
    """A plan of the home in two halves at 1:75, each on its own sheet with the same grid; side(s, v, half) fills the right margin"""
    for k, (half, ys) in enumerate(HALVES):
        s = new(next_no(), f"{title}, {half}", f"1:{scale}")
        head(s, 14, 284, f"{title}, {half}")
        v = Plan(s, 40, 46, scale, ys)
        draw(s, v)
        v.grid()
        x = v.ox + v.w + 12
        s.text(v.ox, 37, "< street" if k == 0 else "< street (other half)", bold=True)
        s.text(v.ox + v.w, 37, "sea (other half) >" if k == 0 else "sea >", ha="right", bold=True)
        y = head(s, x, 268, "Read with this plan", wrap=405 - x)
        notes(s, x, y, [sub, *(side or [])], 405 - x)


def walls_low(m):
    return [p for p in m.named(r"Wall \d+") if p["tag"].startswith("03") and p["lo"][2] < 0.6]


def wall_fill(p):
    return "#a9a9a9" if p["material"] == "Stone" else WOOD


def foundation_plan(m, r):
    beams, piles = beam_marks(), pile_marks()

    def draw(s, v):
        v.parts(m.named(r"(Ground beam|Footing beam)"), fill=CONC, w=0.13)
        for p in piles:
            v.dot(p["x"], p["y"], S.PILE_D / 2 * v.k, "#8a9499", INK)
        v.words.boxes += []
        for p in piles:
            v.mark(p["x"], p["y"], p["mark"], tries=[(0, 3.6), (0, -3.6), (5, 0), (-5, 0), (5, 3.6), (-5, -3.6), (0, 7), (0, -7)])
        for b in beams:
            for share in (0.5, 0.3, 0.7):
                x, y = S.point(b["way"], b["at"], b["a"] + (b["b"] - b["a"]) * share)
                if v.mark(x, y, b["mark"], c=BLUE, tries=[(0, 0), (0, 3.4), (0, -3.4), (5, 0), (-5, 0)]):
                    break

    plan_pair(
        "Foundation: piles and ground beams",
        "P marks: piles, see the pile schedule (place, length, loads). GB marks (blue): ground beams, see the beam schedule.",
        draw,
        [
            f"Piles {S.PILE_D * 1000:.0f} diameter, bored or augered, cast in place, concrete for salt and acid soil. No steel screw piles. Length and method are set by a geotechnical report.",
            f"Ground beams {S.BEAM_W * 1000:.0f} x {S.BEAM_D * 1000:.0f} with the slab, 4 N16 top and bottom, N10 stirrups at 200. No floor rests on fill.",
            "Footings of the boundary walls, pool and garden: see the site plan.",
        ],
    )


def site_plan(m, r):
    s = new(next_no(), "Site: footings of boundary, pool and garden", "1:150")
    head(s, 14, 284, "Footings outside the home")
    k = 1000 / 150
    pt = lambda x, y: (30 + y * k, 236 - x * k)
    for p in m.named(r"(Footing beam|Ground beam|Swimming pool, (floor|shell)|Room of the pond, (walls|floor)|Rainwater tank|Low wall|Capping beam)"):
        g = shadow(p)
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 0.01:
                s.poly([pt(x, y) for x, y in list(q.exterior.coords)[:-1]], fill=CONC if "beam" in p["name"] else "#eeeeee", w=0.13)
    for p in m.named(r"(Bored pier|Short pile|Concrete pile|Pile of|Pier under)"):
        c = (p["lo"] + p["hi"]) / 2
        s.circ(*pt(c[0], c[1]), max((p["hi"][0] - p["lo"][0]) / 2 * k, 0.7), fill="#8a9499", w=0.1)
    for n, y in GRID_Y.items():
        px = pt(0, y)[0]
        s.line(px, pt(P.WIDE, 0)[1] - 2, px, 240, w=0.13, c="#8a2a20", st=(0, (9, 3, 2, 3)))
        bubble(s, px, 244, n)
    for n, x in GRID_X.items():
        py = pt(x, 0)[1]
        s.line(24, py, pt(0, P.DEEP)[0] + 2, py, w=0.13, c="#8a2a20", st=(0, (9, 3, 2, 3)))
        bubble(s, 19, py, n)
    from draw import chain

    for axis_y in (256,):
        ys = [0.0, *GRID_Y.values(), P.DEEP]
        chain(s, axis_y, [pt(0, y)[0] for y in ys], ys)
    xs = [0.0, *GRID_X.values(), P.WIDE]
    chain(s, pt(0, P.DEEP)[0] + 9, [pt(x, 0)[1] for x in xs], xs, axis="y", side=1)
    s.text(30, 96, "street", bold=True)
    s.text(pt(0, P.DEEP)[0], 96, "sea", bold=True, ha="right")
    notes(
        s,
        18,
        88,
        [
            f"Boundary walls: footing beam on bored piers {S.WALL_PIER_D * 1000:.0f} x {S.WALL_PIER_L} m at {S.WALL_PIER_S} m, wholly inside the plot.",
            "Pool and pond room: shells of 316 bars (see the sheets of the reinforcement). The rain tank is held down by four tension piles against floating.",
            "Pool glass, seat walls and the wall at the end of the garden: footing beams on short piles.",
        ],
        380,
    )


def slab_plan(m, r):
    def draw(s, v):
        for p in m.named(r"Suspended slab"):
            g = shadow(p)
            v.shape(g, fill=CONC, w=0.3)
        v.parts(m.named(r"Ground beam"), fill=None, c=GREY, w=0.1)
        for p in m.named(r"Suspended slab"):
            g = shadow(p).intersection(v.window)
            if g.is_empty or g.area < 1.0:
                continue
            c = g.representative_point()
            name = p["name"].split(",", 1)[-1].strip()
            v.mark(c.x, c.y, f"{name}\ntop {p['hi'][2]:+.2f}", tries=[(0, 0), (0, 9), (0, -9), (14, 0), (-14, 0)], force=True)

    plan_pair(
        "Ground floor slabs, suspended, 200",
        "Top of concrete in m above the street: finished floor less 50 of bed and finish. Grey lines: the ground beams below.",
        draw,
        [
            "200 thick, N40 concrete (assumed for 100 m from the sea). Bars: see the sheets of the slab reinforcement.",
            f"Longest span it may take as reinforced: {calc.max_slab_span():.2f} m; the beam lines keep it shorter.",
            "Vapour barrier and termite collars at every pipe. No pipe inside a beam except in the sleeves of the wet trade. Falls of wet floors are made in the bed, never in the slab.",
        ],
    )


def wall_plan(m, r):
    def draw(s, v):
        low = walls_low(m)
        for p in low:
            v.shape(shadow(p), fill=wall_fill(p), w=0.13)
        v.parts(m.named(r"(Steel post|Steel core|Post \d+$|Post of the)"), fill=STEEL)
        v.parts(m.named(r"Steel bracing panel"), fill=RED, c=RED)
        for p in m.named(r"Tie-down rod"):
            c = (p["lo"] + p["hi"]) / 2
            if p["lo"][2] < 0.6:
                v.dot(c[0], c[1], 0.7, BLUE)
        for i, w in enumerate(P.WALLS, 1):
            if w.floor >= 1:
                continue
            for share in (0.5, 0.3, 0.7, 0.15):
                s_ = w.a + (w.b - w.a) * share
                x, y = S.point(w.way, S.centre_line(w), s_)
                if v.mark(x, y, f"W{i}", tries=[(0, 3.6), (0, -3.6), (5, 0), (-5, 0)]):
                    break
        for k, (name, x, y, *_) in enumerate(S.steel_posts(), 1):
            v.mark(x, y, f"SP{k}", c="#12476e", tries=[(0, -4), (0, 4), (7, 0), (-7, 0), (7, 4), (-7, -4)])

    plan_pair(
        "Walls, posts and bracing",
        "Grey: 190 block, all cores filled. Tan: timber stud. Dark: steel. Red: strap-braced steel panels. Blue dots: tie-down rods. W marks: walls; SP marks: steel posts (schedule of walls and posts).",
        draw,
        [
            "Block walls: N16 at 400 from the ground beams, N12 level bar at mid height, bond beam of 4 N16 at the head.",
            f"Two bars in the end cores of every solid stretch, N20 in walls {', '.join(map(str, S.STRONG_ENDS))}.",
            "Stud walls: M12 galvanised rods from top plate to slab at both sides of every opening, at most 1.8 m apart.",
            "Steel panels 24 kN/m (a maker states it; assumed), M20 8.8 rod into the ground beam at each end.",
        ],
    )


def lintel_plan(m, r):
    marks = lintel_marks()

    def draw(s, v):
        for p in walls_low(m):
            v.shape(shadow(p), fill="#eeeeee", c=GREY, w=0.1)
        v.parts(m.named(r"(Bond beam|Top plate)"), fill=None, c=BROWN, w=0.25)
        v.parts(m.named(r"Lintel"), fill=RED, c=RED)
        v.parts(m.named(r"Steel channel"), fill=STEEL)
        for name, i, way, at, a, b, *_ in S.lintels():
            if P.WALLS[i - 1].floor >= 1:
                continue
            x, y = S.point(way, at, (a + b) / 2)
            v.mark(x, y, marks[name], c=RED, tries=[(0, 3.6), (0, -3.6), (5.5, 0), (-5.5, 0), (0, 7), (0, -7)], force=False)

    plan_pair(
        "Lintels and bond beams",
        "Red: a lintel over every door, window and shutter (L marks, see the lintel schedule). Brown lines: bond beams on block walls, top plates on stud walls.",
        draw,
        [
            "Where no L mark stands over an opening, the steel frame beam or the channel over the glass along the court carries it.",
            "Block lintels are poured in the block course together with the bond beam, 200 bearing each side.",
        ],
    )


def roof_plan(m, r):
    marks, _ = roof_marks(m)

    def draw(s, v):
        for p in walls_low(m):
            v.shape(shadow(p), fill="#eeeeee", c=GREY, w=0.08)
        v.parts(m.named(r"Truss top chord"), fill=WOOD, w=0.05, c=WOOD)
        v.parts(m.named(r"Rafter \d+"), fill=BROWN, w=0.05, c=BROWN)
        v.parts(m.named(r"Hip or ridge"), fill="#7a5a3a", w=0.1)
        v.parts(m.named(r"(Ledger|Valley board)"), fill=GREEN, c=GREEN)
        v.parts(m.named(r"(Beam |Eave beam|Side beam|Outrigger)"), fill=STEEL, w=0.05)
        for p in sorted(m.named(r"(Hip or ridge|Truss top chord|Rafter) \d+"), key=lambda p: not p["name"].startswith("Hip")):
            if p["name"] not in marks:
                continue
            g = shadow(p).intersection(v.window)
            if g.is_empty:
                continue
            c = g.centroid
            v.mark(c.x, c.y, marks[p["name"]], tries=[(0, 0), (0, 5), (0, -5), (6, 0), (-6, 0)])

    plan_pair(
        "Roof framing",
        "Tan: trusses, where a flat ceiling hides them. Brown: exposed LVL rafters. Dark: hips and ridges. Green: ledgers and valley boards. T, R and H marks: schedule of the roof members.",
        draw,
        [
            "All at 600 centres. A stainless strap at every bearing; short jacks hang from the hip in hangers. A member stops at the face of a wall that rises past it.",
            "Battens 70 x 35 at 900 (600 at edges, ridges and corners).",
            "Strap braces in the plane of each roof and the truss bracing are asked of the truss maker. NOT CALCULATED: the roof plane as a diaphragm.",
        ],
    )


def upper_plan(m, r):
    u = r["upper"]
    s = new(next_no(), "Upper room: floor framing, two steel frames, walls", "1:40")
    head(s, 14, 284, "Floor of the upper room and balcony")
    v = Plan(s, 44, 90, 40, (28.0, 40.2), (6.2, 11.4))
    for pat, fill, c in (
        (r"Floor joist", WOOD, INK),
        (r"Steel frame .*column", STEEL, INK),
        (r"Steel frame .*beam below", None, RED),
        (r"(Side beam|Outrigger|Eave beam)", WOOD, BROWN),
        (r"Steel stool", STEEL, INK),
        (r"Trimmer", WOOD, INK),
    ):
        v.parts(m.named(pat), fill=fill, w=0.3 if fill is None else 0.15, c=c)
    for p in m.named(r"(Wall \d+|Boards up)"):
        if p["tag"].startswith("03") and p["lo"][2] > P.U - 0.5 and p["lo"][1] > 28.0 and p["hi"][1] < 40.0 and p["lo"][0] > 6.3 and p["hi"][0] < 11.3:
            v.shape(shadow(p), fill=None, w=0.25, c=GREY)
    for p in m.named(r"Tie-down rod"):
        if p["lo"][2] > 1.3:
            c = (p["lo"] + p["hi"]) / 2
            v.dot(c[0], c[1], 1.0, BLUE)
    v.grid()
    for t, (x, y) in (("steel frame to the street", (8.8, 29.3)), ("steel frame to the sea", (8.8, 38.3))):
        v.mark(x, y, t, c=RED, force=True)
    for i, w in enumerate(P.WALLS, 1):
        if w.floor >= 1:
            x, y = S.point(w.way, S.centre_line(w), (w.a + w.b) / 2)
            v.mark(x, y, f"W{i}", force=True)
    marks = lintel_marks()
    for name, i, way, at, a, b, *_ in S.lintels():
        if P.WALLS[i - 1].floor >= 1:
            v.mark(*S.point(way, at, (a + b) / 2), marks[name], c=RED, force=True)
    js = S.upper_joists()
    v.mark(9.6, 33.0, f"{len(js)} joists LVL 240 x 45 at 450\n(balcony: 2/170 x 45 under the tray)", force=True)
    notes(
        s,
        18,
        70,
        [
            f"Frames: columns and beams RHS 200 x 100 x 9 (C350), welded corners, bolted site splice. Along x {u['Fx']:.0f} kN (design storm); moment {u['moment']:.1f} of {u['capacity']:.0f} kNm: see the diagrams.",
            f"Sway {u['drift_service']:.1f} mm in a frequent storm (limit {u['limit']:.1f}), {u['drift_ult']:.0f} mm in the design storm: the glass doors need that room in heads and jambs.",
            f"Along y the two side walls, 7 mm structural ply, take {u['Fy']:.0f} kN; end rods {u['rod']:.0f} kN each. Balcony posts stand on a steel stool on the block wall.",
        ],
        388,
    )


# ------------------------------------------------------------------ sections
def leader(s, v, words, u, z, t, tx, ty, c=INK):
    """A name beside the drawing with a line to the part"""
    x, y = v.P(u, z)
    words.put(tx, ty, t, BODY, force=True, c=c, ha="left")
    s.line(x, y, tx - 1, ty, w=0.15, c=c)
    s.circ(x, y, 0.6, fill=c, w=0.05, c=c)


def levels(v, names):
    """Level marks to the right of an elevation; the lines of terraces that nearly agree are spread so that each can be read"""
    last = -99
    for name, z in sorted(names, key=lambda q: q[1]):
        y = max(v.P(v.u0, z)[1], last + 4.6)
        x = v.ox + v.w + 3
        v.s.line(x - 3, v.P(v.u0, z)[1], x, v.P(v.u0, z)[1], w=0.2)
        v.s.line(x, v.P(v.u0, z)[1], x + 3, y, w=0.15)
        v.s.text(x + 4, y, f"{name} {z:+.2f}")
        last = y


LEVELS = (("street", 0.0), ("A", None), ("M", None), ("D", None), ("garden", None), ("U", None))


def level_list():
    return [("street", 0.0), ("front terrace A", P.A), ("terrace M", P.M), ("dining D", P.D), ("garden", P.GARDEN), ("upper floor U", P.U)]


NAMES = dict(
    [
        ("Rafter", "rafter on its wall"),
        ("Truss top", "truss"),
        ("Hip", "hip or ridge"),
        ("Bond beam", "bond beam"),
        ("Top plate", "top plate"),
        ("Lintel", "lintel"),
        ("Wall", "wall"),
        ("Floor joist", "floor joist"),
        ("Steel frame", "steel frame"),
        ("Post", "post"),
        ("Suspended slab", "slab 200"),
        ("Ground beam", "ground beam"),
        ("Concrete pile", "pile"),
    ]
)


def name_parts(s, v, got):
    """One part of each kind that the section cuts, named with a line to it; laid clear of everything that stands on the sheet"""
    words = Words(s)
    words.boxes += [words.extent(t) for t in s.ax.texts[s.fixed[0] :]]
    words.block(0, v.oy + v.h - 1.5, 420, 297)  # the titles stand above the window
    for key, text in NAMES.items():
        hits = [(p, g) for p, g in got if p["name"].startswith(key) and g.intersection(v.window).area > 0.003]
        if not hits:
            continue
        _, g = min(hits, key=lambda q: q[1].centroid.x)
        c = g.intersection(v.window).representative_point()
        px, py = v.P(c.x, c.y)
        above = py > v.P(v.u0, 0.8)[1]
        tries = [(dx, dy) for dy in ((10, 16, 22, 5, -6) if above else (-9, -15, -21, 8)) for dx in (-9, 9, -23, 23, -38, 38)]
        at = words.put(px, py, text, BODY, tries=tries, force=False)
        if at:
            s.line(px, py, at[0], at[1] + (-2.4 if at[1] > py else 2.4), w=0.13)
            s.circ(px, py, 0.6, fill=INK, w=0.05)


def axes_under(s, v, axes, z):
    """The grid axes of a section, their bubbles at the foot so that they cover no member"""
    for name, u in axes.items():
        if not v.u0 + 0.2 < u < v.u1 - 0.2:
            continue
        px, py = v.P(u, z)
        s.line(px, py + 3, px, v.oy + v.h - 4, w=0.1, c="#8a2a20", st=(0, (9, 3, 2, 3)))
        bubble(s, px, py, name, r=3.0)


SECTION_FILLS = dict(FILLS, **{"04": "#e3eef6", "05": WOOD})


def long_section(m, r):
    s = new(next_no(), "Long section through the home, cut at x = 8.80", "1:75")
    head(s, 14, 284, "Long section, cut at x = 8.80, seen toward the stream")
    s.text(196, 282, "Grey: concrete. Dark: steel. Tan: timber. Pale blue: doors and glass. The land falls to the sea.", c="#555555")
    for k, (u0, u1) in enumerate(((5.0, 27.0), (24.0, 46.0))):
        oy = 150 - k * 119
        v = Elev(s, 34, oy, 75, u0, u1, -3.7, 5.1)
        got = v.cut(m, 0, 8.8, fills=SECTION_FILLS)
        levels(v, level_list())
        axes_under(s, v, GRID_Y, -3.45)
        s.text(14, oy + v.h - 6, "street half" if k == 0 else "sea half", bold=True)
        name_parts(s, v, got)


def cross_sections(m, r):
    for cuts in (
        ((12.0, "front terrace"), (25.0, "the two wings and the court")),
        ((36.0, "kitchen, upper room and dining place"), (33.0, "parents and dining")),
    ):
        s = new(next_no(), "Cross sections", "1:75")
        for n, (y, what) in enumerate(cuts):  # both titles first, so that no name is laid over one
            head(s, 14, 284 - n * 127, f"Cut at y = {y:.1f}: {what}, seen toward the sea")
        for n, (y, what) in enumerate(cuts):
            v = Elev(s, 36, 159 - n * 128, 75, 0.0, P.WIDE, -3.05, 5.8)
            got = v.cut(m, 1, y, fills=SECTION_FILLS)
            levels(v, level_list())
            axes_under(s, v, GRID_X, -2.8)
            name_parts(s, v, got)


# ------------------------------------------------------------------ details
def detail(s, cell, title, size, shapes, marks, legend, scale=10):
    """shapes: (kind, data, fill) in millimetres of the real thing; marks: (x, y, number); legend: lines"""
    cx, cy = 16 + (cell % 2) * 198, 284 - (cell // 2) * 126
    pts = []
    for kind, data, _ in shapes:
        pts += [data[:2], data[2:]] if kind == "r" else [(data[0], data[1])] if kind == "c" else list(data)
    pts += [(x, y) for x, y, _ in marks]
    lo, hi = np.min(pts, 0), np.max(pts, 0)
    k = min(1 / scale, 78 / (hi[0] - lo[0]), 98 / (hi[1] - lo[1]))
    head(s, cx, cy, title)
    s.text(cx, cy - 8, f"1:{1 / k:.0f}")
    ox, oy = cx + 2 - lo[0] * k + (78 - (hi[0] - lo[0]) * k) / 2, cy - 114 - lo[1] * k + (98 - (hi[1] - lo[1]) * k) / 2
    pt = lambda x, y: (ox + x * k, oy + y * k)
    for kind, data, fill in shapes:
        if kind == "r":
            x0, y0, x1, y1 = data
            s.poly([pt(x0, y0), pt(x1, y0), pt(x1, y1), pt(x0, y1)], fill=fill, w=0.2)
        elif kind == "p":
            s.poly([pt(*q) for q in data], fill=fill, w=0.2)
        elif kind == "l":
            s.pl([pt(*q) for q in data], w=0.5, c=fill or INK)
        elif kind == "c":
            x, y, d = data
            s.circ(*pt(x, y), d / 2 * k, fill=fill or INK, w=0.1)
    for x, y, n in marks:
        px, py = pt(x, y)
        s.circ(px, py, 2.6, fill="white", w=0.25, c=RED)
        s.text(px, py, str(n), ha="center", c=RED, bold=True, bg=True)
    y = cy - 14
    import textwrap

    for n, t in enumerate(legend, 1):
        for j, line in enumerate(textwrap.wrap(t, 62)):
            if j == 0:
                s.text(cx + 86, y, str(n), c=RED, bold=True)
            s.text(cx + 91, y, line)
            y -= 4.4
        y -= 1.6


def block_wall(x0, x1, y0, y1):
    return [("r", (x0, y0, x1, y1), MASON)] + [("l", [(x0, y), (x1, y)], GREY) for y in range(int(y0) + 200, int(y1), 200)]


class Cells:
    """Details four to a sheet"""

    def __init__(c, title):
        c.title, c.n, c.s = title, 0, None

    def add(c, *a, **kw):
        if c.n % 4 == 0:
            c.s = new(next_no(), c.title, "1:7 to 1:10")
        detail(c.s, c.n % 4, *a, **kw)
        c.n += 1


def details():
    c = Cells("Details: joints of the load path")
    c.add(
        "1  Rafter on the bond beam",
        (600, 620),
        [
            *block_wall(200, 390, 0, 300),
            ("r", (200, 300, 390, 490), CONC),
            ("c", (245, 345, 16), None),
            ("c", (345, 345, 16), None),
            ("c", (245, 445, 16), None),
            ("c", (345, 445, 16), None),
            ("p", [(0, 430), (600, 565), (600, 760), (0, 625)], WOOD),
            ("l", [(230, 330), (230, 520), (330, 545)], RED),
            ("r", (270, 660, 340, 695), WOOD),
            ("l", [(0, 660), (600, 795)], STEEL),
        ],
        [(295, 395, 1), (420, 590, 2), (230, 420, 3), (305, 700, 4), (100, 690, 5)],
        [
            "Bond beam in 190 block, 4 N16.",
            "LVL rafter 45 x 190, notched no deeper than 1/4.",
            "Stainless strap cast 200 into the beam, over the rafter, 6 nails each side.",
            "Batten 70 x 35, 316 screws into the rafter.",
            "Roof sheet tested for cyclones, screwed with cyclone washers.",
        ],
    )
    c.add(
        "2  Head and foot of a tie-down rod",
        (600, 700),
        [
            ("r", (0, 0, 600, 200), CONC),
            ("r", (255, 200, 345, 290), WOOD),
            ("r", (255, 290, 300, 590), WOOD),
            ("r", (255, 590, 345, 680), WOOD),
            ("l", [(322, 60), (322, 710)], STEEL),
            ("r", (297, 680, 347, 690), STEEL),
            ("c", (322, 700, 26), None),
        ],
        [(120, 100, 1), (322, 100, 2), (278, 440, 3), (300, 635, 4), (370, 690, 5)],
        [
            "Slab 200 on ground beam.",
            "M12 galvanised rod, chemical anchor 140 deep.",
            "Stud at the side of every opening.",
            "Top plate 2 x 45 x 90.",
            "50 x 50 x 5 washer and nut, re-tightened before lining.",
        ],
    )
    c.add(
        "3  Steel post at the glass of the court",
        (600, 620),
        [
            ("r", (0, 0, 600, 200), CONC),
            ("r", (200, 200, 400, 210), STEEL),
            ("r", (255, 210, 345, 620), STEEL),
            ("r", (140, 200, 255, 250), CONC),
            ("r", (345, 200, 460, 250), CONC),
            ("l", [(225, 205), (225, 40)], STEEL),
            ("l", [(375, 205), (375, 40)], STEEL),
            ("r", (345, 560, 600, 600), STEEL),
        ],
        [(80, 100, 1), (300, 215, 2), (225, 90, 3), (300, 420, 4), (500, 580, 5), (420, 230, 6)],
        [
            "Slab and beam.",
            "Base plate 200 x 200 x 10, welded, on 20 of grout.",
            "4 M16 galvanised chemical anchors.",
            "SHS 89 x 5, hot-dip galvanised and painted.",
            "Channel over the glass doors, bolted to the post.",
            "Floor bed and finish cover the plate.",
        ],
    )
    c.add(
        "4  Timber post at the water",
        (600, 620),
        [
            ("r", (0, 0, 600, 180), CONC),
            ("r", (215, 180, 385, 186), STEEL),
            ("r", (240, 186, 252, 320), STEEL),
            ("r", (348, 186, 360, 320), STEEL),
            ("r", (252, 216, 348, 620), WOOD),
            ("c", (300, 260, 14), None),
            ("c", (300, 300, 14), None),
            ("l", [(300, 186), (300, 560)], STEEL),
            ("r", (150, 180, 215, 230), "#e8e0d0"),
        ],
        [(90, 90, 1), (400, 183, 2), (246, 340, 3), (300, 450, 4), (170, 210, 5)],
        [
            "Slab edge over the ground beam.",
            "Stainless 316 base on its anchors.",
            "Cheeks of 316, 2 M16 bolts through; 30 of air under the end grain.",
            "Hardwood post over a galvanised steel core.",
            "Paving kept 5 clear so that water runs off.",
        ],
    )
    c.add(
        "5  Ground beam on a pile",
        (700, 900),
        [
            ("r", (175, 0, 525, 520), CONC),
            ("r", (0, 400, 700, 700), CONC),
            ("r", (0, 700, 700, 900), "#c6c6c6"),
            *[("c", (x, y, 16), None) for x in (240, 310, 390, 460) for y in (455, 790)],
            ("l", [(230, 40), (230, 840)], RED),
            ("l", [(470, 40), (470, 840)], RED),
            *[("l", [(225, y), (475, y)], GREEN) for y in (80, 230, 380)],
            ("l", [(225, 440), (475, 440), (475, 815), (225, 815), (225, 440)], GREEN),
        ],
        [(350, 200, 1), (230, 620, 2), (350, 560, 3), (350, 850, 4), (580, 400, 5)],
        [
            "Pile 350, 6 N16, N10 ties at 200, 75 cover to the soil.",
            "Pile bars run 300 into the beam.",
            "Ground beam 350 wide, 4 N16 top and bottom, N10 stirrups at 200, 50 cover.",
            "Slab 200 cast with the beam. A pipe of 65 to 110 may step across the beam in its lower half, 80 under the top: bars bent aside, none cut.",
            "Beam on 50 blinding and a membrane.",
        ],
    )
    c.add(
        "6  Beam along the seat wall",
        (800, 850),
        [
            ("r", (0, 0, 800, 100), SOIL),
            ("r", (250, 100, 600, 400), CONC),
            ("r", (320, 400, 510, 850), MASON),
            ("r", (290, 850, 540, 900), "#b8b0a8"),
            ("r", (510, 400, 800, 780), SOIL),
            ("r", (0, 100, 250, 400), SOIL),
            *[("c", (x, y, 16), None) for x in (320, 530) for y in (175, 325)],
            ("l", [(520, 250), (415, 250), (415, 820)], RED),
            ("l", [(250, 100), (600, 100), (600, 400), (250, 400), (250, 100)], INK),
        ],
        [(415, 200, 1), (415, 620, 2), (660, 590, 3), (415, 875, 4)],
        [
            "Footing beam 350 x 300 on short piles at 2.4, top below the garden.",
            "140 to 190 block, filled, N12 at 400, faced with stone.",
            "Planted bed, soil to 0.38; a drain behind the wall foot.",
            "Granite cap at seat height, 0.45.",
        ],
    )
    c.add(
        "14  Rafter or truss on a stud wall",
        (600, 700),
        [
            ("r", (255, 0, 345, 330), WOOD),
            ("r", (255, 330, 345, 420), WOOD),
            ("p", [(0, 420), (600, 540), (600, 640), (0, 520)], WOOD),
            ("l", [(352, 200), (352, 470), (300, 585)], RED),
            ("l", [(285, 0), (285, 450)], STEEL),
            ("l", [(0, 545), (600, 665)], STEEL),
        ],
        [(320, 150, 1), (300, 375, 2), (130, 490, 3), (380, 300, 4), (270, 80, 5), (480, 665, 6)],
        [
            "Stud 90 x 45; F17 hardwood at 450 in the walls to the court.",
            "Top plate 2 x 45 x 90.",
            "Rafter or truss top chord at 600.",
            "Stainless strap from over the rafter down the stud, 6 nails each side.",
            "M12 rod beside an opening, plate to slab.",
            "Roof sheet on battens.",
        ],
    )
    c.add(
        "15  Jack rafter on a hip",
        (700, 500),
        [
            ("r", (200, 100, 245, 340), WOOD),
            ("p", [(245, 120), (700, 210), (700, 400), (245, 310)], WOOD),
            ("l", [(245, 290), (245, 125), (330, 140)], RED),
            ("l", [(245, 250), (330, 265)], INK),
            ("l", [(150, 350), (222, 362), (700, 455)], STEEL),
        ],
        [(222, 230, 1), (520, 270, 2), (290, 150, 3), (560, 430, 4)],
        [
            "Hip or ridge LVL 45 x 240.",
            "Jack rafter LVL 45 x 190, cut to the face of the hip.",
            "Stainless face-fixed hanger, nailed to both.",
            "Battens and roof sheet over the hip, screwed to both sides of it.",
        ],
        scale=8,
    )
    c.add(
        "6a  Rafter or hip at a flush beam",
        (700, 700),
        [
            ("r", (300, 200, 390, 370), WOOD),
            # the levels of the joint at the beam to the sea: beam 4.45 to 4.62, rafter 4.50 to 4.71 at its middle, pitch 0.45
            ("p", [(0, 95), (300, 230), (300, 438), (0, 303)], WOOD),
            ("p", [(390, 270), (690, 405), (690, 613), (390, 478)], WOOD),
            ("r", (210, 254, 300, 366), STEEL),
            ("r", (390, 270, 480, 366), STEEL),
            ("l", [(150, 370), (300, 438), (345, 459), (390, 478), (540, 546)], STEEL),
            ("r", (240, 274, 450, 286), RED),
            ("r", (240, 260, 280, 310), GREY),
            ("r", (410, 260, 450, 310), GREY),
        ],
        [(345, 222, 1), (100, 240, 2), (255, 340, 3), (520, 537, 4), (345, 280, 5)],
        [
            "Beam 90 LVL within the depth of the roof members; drawn at the beam to the sea, its top 90 under the rafter top.",
            "Rafter 190 or hip 240 deep, cut at both faces of the beam.",
            "Face hanger in 316 each side of each end, 6 screws each side (hip 8).",
            "Tail: strap 2 x 40 in 316 over the top, 10 screws (hip: two straps).",
            "Tail: M12 rod in 316 through the beam low down, an angle each end with 8 screws (hip: M16, 12).",
        ],
        scale=8,
    )
    c.add(
        "6b  Foot and head of a shutter post",
        (700, 800),
        [
            ("r", (0, 0, 600, 200), CONC),
            ("r", (0, 200, 600, 250), "#b8b0a8"),
            ("r", (250, 250, 350, 620), WOOD),
            ("r", (200, 200, 400, 208), STEEL),
            ("r", (265, 208, 335, 430), STEEL),
            ("l", [(285, 90), (285, 208)], INK),
            ("l", [(315, 90), (315, 208)], INK),
            ("r", (250, 620, 350, 680), STEEL),
            ("r", (150, 680, 500, 800), WOOD),
            ("r", (280, 450, 320, 790), GREY),
        ],
        [(100, 100, 1), (300, 204, 2), (300, 380, 3), (300, 650, 4), (430, 740, 5)],
        [
            "Slab of the terrace, 200.",
            "Base plate 316, 8 thick, 2 M12 chemical anchors, under the paving.",
            "Cheek plates each side of the post, 2 M12 through it.",
            "Track of the shutters between post and beam.",
            "Timber beam 120 x 200, its post strapped to it past the track; an angle to every rafter above.",
        ],
        scale=8,
    )
    c = Cells("Details: water, wind and boundary")
    c.add(
        "7  Foot of the pool glass",
        (600, 700),
        [
            ("r", (100, 0, 500, 315), CONC),
            ("r", (100, 315, 260, 400), CONC),
            ("r", (340, 315, 500, 400), CONC),
            ("r", (270, 320, 330, 440), STEEL),
            ("r", (294, 340, 306, 700), GLASS),
            ("r", (0, 400, 270, 440), "#b8b0a8"),
            ("r", (330, 400, 600, 440), "#b8b0a8"),
            *[("c", (x, y, 16), None) for x in (175, 425) for y in (80, 230)],
            ("l", [(160, 65), (440, 65), (440, 245), (160, 245), (160, 65)], GREEN),
        ],
        [(200, 180, 1), (130, 360, 2), (300, 360, 3), (300, 660, 4), (540, 420, 5)],
        [
            "Footing beam 300 x 450 on short piles, 4 N16 of 316.",
            "Rebate 80 wide x 85 deep in its top, a lip each side.",
            "Stainless channel 120 deep, grouted in, wedges hold the glass 100 deep.",
            "Toughened laminated glass 12, frameless, no rail.",
            "Strip of rough granite, drained, flush with the channel.",
        ],
    )
    c.add(
        "8  Boundary wall on beam and pier",
        (800, 900),
        [
            ("r", (175, 0, 625, 300), CONC),
            ("r", (175, 300, 625, 600), CONC),
            ("r", (60, 600, 800, 640), SOIL),
            ("r", (260, 600, 410, 900), MASON),
            *[("c", (x, y, 16), None) for x in (250, 550) for y in (375, 525)],
            ("l", [(400, 360), (335, 360), (335, 880)], RED),
            ("l", [(230, 20), (230, 560)], RED),
            ("l", [(570, 20), (570, 560)], RED),
            ("l", [(100, 620), (100, 900)], RED),
        ],
        [(400, 150, 1), (480, 450, 2), (335, 750, 3), (100, 760, 4), (700, 620, 5)],
        [
            f"Bored pier 450 x {S.WALL_PIER_L} m at 2.4, inside the plot.",
            "Footing beam 450 x 350, top 300 below the ground.",
            "150 to 190 wall, N16 at 400 from the beam, N12 level bars.",
            "The boundary.",
            "Ground falls away from the wall.",
        ],
    )
    c.add(
        "9  Corner of a steel frame upstairs",
        (700, 700),
        [
            ("r", (250, 0, 375, 600), STEEL),
            ("r", (375, 400, 700, 600), STEEL),
            ("r", (250, 600, 375, 610), STEEL),
            ("p", [(375, 400), (475, 400), (375, 300)], STEEL),
            ("r", (130, 450, 250, 600), WOOD),
            ("l", [(440, 385), (440, 615)], INK),
            ("l", [(520, 385), (520, 615)], INK),
        ],
        [(312, 200, 1), (600, 500, 2), (400, 360, 3), (480, 630, 4), (170, 525, 5)],
        [
            "Column RHS 200 x 100 x 9, the 200 along the wall.",
            "Beam RHS 200 x 100 x 9, upright.",
            "Haunch plate 10, welded all round.",
            "Site splice: end plates and 4 M16 8.8, galvanised.",
            "Timber packer bolted through for the lining.",
        ],
    )
    c.add(
        "10  Stream shell on its pier",
        (900, 800),
        [
            ("r", (325, 0, 575, 350), CONC),
            ("p", [(0, 350), (900, 350), (900, 700), (750, 700), (750, 500), (150, 500), (150, 700), (0, 700)], CONC),
            ("r", (150, 500, 750, 560), "#8d8676"),
            ("r", (150, 560, 750, 660), "#cfe3ee"),
            *[("c", (x, 425, 12), None) for x in range(100, 850, 200)],
            ("l", [(40, 390), (40, 660)], RED),
            ("l", [(860, 390), (860, 660)], RED),
        ],
        [(450, 150, 1), (300, 425, 2), (450, 530, 3), (450, 610, 4), (75, 640, 5)],
        [
            "Pier 300 at 2.4, 6 N16: 2.5 long under the stream, 4.0 under the pond, where it also holds the emptied shell down.",
            "Shell 150, N12 of 316 at 200, crystalline waterproofing in the mix.",
            "Membrane and rock bed by the water trade.",
            f"Water: stream to {P.DEEP_STREAM:.2f}, pond to {P.DEEP_POND:.2f}.",
            "Edge stones set on the upstand, not cantilevered.",
        ],
    )
    c.add(
        "10a  Wall that holds the bed at the dining place",
        (900, 1300),
        [
            ("r", (0, 0, 300, 1250), SOIL),
            ("r", (400, 0, 900, 800), SOIL),
            ("r", (300, 0, 400, 820), CONC),
            ("r", (300, 870, 400, 1220), CONC),
            ("l", [(344, 40), (344, 780)], RED),
            ("l", [(344, 910), (344, 1180)], RED),
            *[("c", (356, y, 12), None) for y in (60, 310, 560, 1060)],
        ],
        [(150, 600, 1), (350, 660, 2), (350, 845, 3), (650, 400, 4)],
        [
            "Bed soil, 0.45 above the lawn; a drain of pebbles behind the wall.",
            "Concrete 100, N10 in 316 at 250 both ways, in the middle of its thickness.",
            "Weep holes at 1.4: no bar passes through them.",
            "Lawn and the bank of the pond: the wall goes 0.8 down into it, without a footing.",
        ],
    )
    c.add(
        "11  Lintel in a block wall",
        (700, 700),
        [
            *block_wall(0, 200, 0, 700),
            *block_wall(500, 700, 0, 700),
            ("r", (0, 380, 700, 580), CONC),
            ("r", (0, 580, 700, 700), CONC),
            *[("l", [(40, y), (660, y)], RED) for y in (420, 540, 620, 670)],
            ("l", [(100, 0), (100, 700)], RED),
            ("l", [(600, 0), (600, 700)], RED),
        ],
        [(350, 480, 1), (350, 660, 2), (100, 250, 3), (350, 200, 4)],
        [
            "Lintel filled in the block course, 2 N16 top and bottom, 200 bearing.",
            "Bond beam over it, poured with it.",
            "Uprights N16 at both sides of the opening.",
            "Opening: shutter or glass door, 10 clear at its head.",
        ],
    )
    c.add(
        "12  Ledger at the upper wall",
        (600, 700),
        [
            *block_wall(0, 190, 0, 700),
            ("r", (190, 260, 235, 450), WOOD),
            ("l", [(40, 355), (245, 355)], STEEL),
            ("p", [(235, 280), (600, 190), (600, 390), (235, 470)], WOOD),
            ("l", [(190, 250), (300, 250), (300, 450)], RED),
            ("l", [(190, 520), (330, 500), (600, 440)], BLUE),
        ],
        [(95, 600, 1), (212, 300, 2), (120, 355, 3), (450, 290, 4), (350, 500, 5)],
        [
            "Block wall of the lower storey.",
            "LVL ledger 45 x 190.",
            "M12 through anchors at 600, stainless washers.",
            "Rafter or joist in a stainless hanger.",
            "Flashing chased 25 into the wall, over the sheet.",
        ],
    )
    c.add(
        "13  Head of the end wall: glass in its outer edge",
        (500, 600),
        [
            ("r", (100, 0, 350, 100), MASON),
            ("r", (100, 100, 310, 400), CONC),
            ("r", (310, 100, 350, 200), CONC),
            ("r", (310, 200, 350, 400), STEEL),
            ("r", (332, 250, 344, 600), GLASS),
            ("r", (200, 309, 310, 321), STEEL),
            *[("c", (x, y, 12), None) for x in (150, 265) for y in (160, 350)],
            ("l", [(138, 148), (277, 148), (277, 355), (138, 355), (138, 148)], GREEN),
        ],
        [(180, 60, 1), (210, 250, 2), (330, 215, 3), (240, 315, 4), (338, 520, 5)],
        [
            "End wall below, its N16 at 400 carried up into the cap.",
            "Capping beam 250 x 300, 4 N12 and N10 links at 200, all 316.",
            "Stainless channel 40 x 200 in a rebate, flush with the outer face.",
            "M12 316 chemical anchor at 200, 110 into the concrete behind.",
            "Toughened laminated glass, 150 deep in the channel: no ledge outside.",
        ],
        scale=5,
    )
    c.add(
        "16  Stool of a balcony post",
        (600, 700),
        [
            ("r", (205, 0, 395, 200), MASON),
            ("r", (205, 200, 395, 420), CONC),
            ("r", (220, 420, 380, 430), STEEL),
            ("r", (260, 430, 340, 650), STEEL),
            ("r", (0, 560, 260, 640), WOOD),
            ("r", (340, 560, 600, 640), WOOD),
            ("r", (250, 650, 350, 850), WOOD),
            ("l", [(240, 425), (240, 280)], STEEL),
            ("l", [(360, 425), (360, 280)], STEEL),
            *[("c", (x, y, 16), None) for x in (240, 360) for y in (240, 380)],
        ],
        [(300, 310, 1), (300, 500, 2), (120, 600, 3), (300, 780, 4)],
        [
            "Bond beam of the wall below, its top 280 under the upper floor.",
            "Galvanised stool, SHS 89 x 5 on a base plate, 2 M12 anchors into the bond beam.",
            "Balcony floor and its drained tray, dressed up around the stool.",
            "Balcony post bolted on the stool; end grain kept clear of water.",
        ],
    )


# ------------------------------------------------------------------ schedules
def pile_schedule(r):
    rows = [
        (
            f"P{k}",
            f"{p['x']:.2f}",
            f"{p['y']:.2f}",
            f"{p['top']:+.2f}",
            f"{p['length']:.0f}",
            f"{p['G']:.0f}",
            f"{p['Q']:.0f}",
            f"{p['W']:.0f}",
            f"{p['capacity']:.0f}",
            f"{(p['G'] + 0.7 * p['Q']) / p['capacity']:.2f}",
        )
        for k, p in enumerate(r["piles"]["table"], 1)
    ]
    for page in chunks(chunks(rows, 42), 2):
        s = new(next_no(), "Pile schedule", "table")
        head(
            s,
            14,
            284,
            "Loads on each pile, kN",
            "G dead, Q live (working); W largest lift by wind (ultimate). L length in m; holds: working capacity in the assumed ground; use of it. All 350 diameter, 6 N16, N10 ties at 200.",
        )
        for col, part in enumerate(page):
            table(
                s,
                14 + col * 199,
                264,
                [("pile", 14), ("x", 19), ("y", 19), ("top", 19), ("L", 10), ("G", 19), ("Q", 17), ("W", 19), ("holds", 19), ("use", 19)],
                part,
                h=5.0,
            )


def beam_schedule(r):
    beams, piles = S.foundation()
    lines = []
    for k, b in enumerate(beams, 1):
        axis = "y" if b["way"] == "x" else "x"
        floor = b["floor"][0]
        on = [f"P{i + 1}" for _, i in b["piles"]]
        lines.append(
            (
                f"GB{k}",
                f"{axis} = {b['at']:.2f}",
                f"{b['a']:.2f} to {b['b']:.2f}",
                f"{b['b'] - b['a']:.2f}",
                floor,
                f"{S.BEAM_W * 1000:.0f} x {S.BEAM_D * 1000:.0f}",
                ", ".join(on) if on else "on the crossing beams",
            )
        )
    for page in chunks(lines, 39):
        s = new(next_no(), "Ground beam schedule", "table")
        head(
            s,
            14,
            284,
            "Ground beams",
            "Every ground beam: 4 N16 top, 4 N16 bottom, N10 stirrups at 200, 50 cover. The elevation of the most used one and the bar list give each bar.",
        )
        wrapped(s, 14, 264, [("beam", 18), ("line at", 30), ("from, to", 42), ("long m", 22), ("floor", 62), ("section", 30), ("on piles", 188)], page, lh=4.4)


def wall_schedule(r):
    walls = []
    for i, w in enumerate(P.WALLS, 1):
        axis = "y" if w.way == "x" else "x"
        kind = dict(block="190 block, filled", stud="timber stud 90", light="light frame")[S.kind_of(w)]
        walls.append(
            (
                f"W{i}",
                kind,
                f"{axis} = {S.centre_line(w):.2f}",
                f"{w.a:.2f} to {w.b:.2f}",
                f"{w.floor:+.2f}",
                f"{S.wall_z1(w):+.2f}",
                "steel panels" if i in S.STEEL_PANELS else "N20 ends" if i in S.STRONG_ENDS else "",
            )
        )
    posts = [(f"SP{k}", name, f"{x:.2f}", f"{y:.2f}", "SHS 89 x 5", f"{z0:+.2f}", f"{z1:+.2f}") for k, (name, x, y, z0, z1) in enumerate(S.steel_posts(), 1)]
    s = new(next_no(), "Schedule of walls and posts", "table")
    head(s, 14, 284, "Walls and steel posts", "Levels in m above the street; the top is lower where the roof lies on the wall.")
    half = (len(walls) + 1) // 2
    for col, part in enumerate((walls[:half], walls[half:])):
        low = table(
            s, 14 + col * 199, 268, [("wall", 13), ("kind", 40), ("line at", 25), ("from, to", 36), ("floor", 18), ("top", 18), ("bracing", 30)], part, h=4.8
        )
        if col == 0:
            wrapped(s, 14, low - 5, [("post", 14), ("where", 200), ("x", 20), ("y", 20), ("section", 40), ("from", 20), ("to", 20)], posts, lh=4.2)


def lintel_schedule(r):
    marks = lintel_marks()
    names = dict(block="concrete in block, 2 N16 top and bottom", LVL="LVL 2 pieces", steel="galvanised steel section")
    rows = [
        (marks[name], f"W{i}", f"{b - a:.2f}", f"{(z1 - z0) * 1000:.0f}", f"{thick * 1000:.0f}", f"{z0:+.2f}", names[kind])
        for name, i, way, at, a, b, z0, z1, thick, kind in S.lintels()
    ]
    for page in chunks(chunks(rows, 42), 2):
        s = new(next_no(), "Lintel schedule", "table")
        head(s, 14, 284, "Lintels", "Length includes the bearing (200 each side in block, 90 in stud). Depth, width and underside.")
        for col, part in enumerate(page):
            table(s, 14 + col * 199, 268, [("lintel", 14), ("wall", 13), ("long m", 19), ("deep", 13), ("wide", 13), ("under", 18), ("of", 102)], part, h=5.0)


def roof_schedule(m, r):
    _, rows = roof_marks(m)
    what = {}
    out = []
    for mark, letter, n, length, p in rows:
        if letter == "T":
            sec = "LVL 45 x 90, truss top chord (truss by maker)"
        elif letter == "H":
            sec = "LVL 45 x 240, hip or ridge"
        else:
            sec = f"LVL 45 x {(S.RAFTER['exposed deep'][1] if length > 4.0 else S.RAFTER['exposed'][1]) * 1000:.0f}, exposed rafter"
        out.append((mark, sec, n, f"{length:.1f}", f"{p['lo'][0]:.1f}, {p['lo'][1]:.1f}"))
    _ = what
    for page in chunks(chunks(out, 44), 2):
        s = new(next_no(), "Schedule of the roof members", "table")
        head(s, 14, 284, "Roof members", "Length is measured corner to corner of the member, to cut from; the truss maker sets the webs and bottom chords.")
        for col, part in enumerate(page):
            table(s, 14 + col * 199, 268, [("mark", 14), ("section", 108), ("no.", 13), ("long m", 20), ("first at x, y", 35)], part, h=4.8)


# ------------------------------------------------------------------ results
def results_sheets(r):
    groups = collections.OrderedDict()
    for x in r["members"]:
        groups.setdefault(x["group"], []).append(x)
    rows = []
    for g, xs in groups.items():
        rows.append((g.upper(), "", "", "", ""))
        rows += [(x["name"], x["what"], f"{x['demand']:.1f} {x['unit']}", f"{x['capacity']:.1f}", f"{x['demand'] / x['capacity']:.2f}") for x in xs]
    pages, page, used = [], [], 0
    import textwrap

    for row in rows:
        high = max(len(textwrap.wrap(row[0], 118)), len(textwrap.wrap(row[1], 66)), 1) * 4.1 + 1.4
        if page and used + high > 230:
            pages.append(page)
            page, used = [], 0
        page.append(row)
        used += high
    for page in [*pages, page]:
        s = new(next_no(), "Results: members and connections", "table")
        head(
            s,
            14,
            284,
            "What each part is asked, and what it holds",
            "Share above 0.9 in red. The calculation and its assumptions are in reports/structure.txt.",
        )
        wrapped(
            s,
            14,
            268,
            [("part", 190), ("what", 110), ("asked", 42), ("holds", 28), ("share", 22)],
            page,
            lh=4.1,
            colour=lambda t, v: RED if t == "share" and v and float(v) > 0.9 else None,
        )


def notes_block(s, r, x, y):
    y = head(s, x, y, "Read before relying on any sheet")
    w = r["wind"]
    y = notes(
        s,
        x + 2,
        y - 1,
        [
            "NOT CHECKED BY AN ENGINEER. NOT FOR CONSTRUCTION. A first design for an engineer to start from.",
            f"Wind AS/NZS 1170.2 region C, V 66 m/s, Mc 1.05, Mz 0.91: q {w['q']:.2f} kPa; internal pressure +0.7 (one opening broken). Earthquake AS 1170.4: {w['quake']:.3f} of the weight (soft soil assumed): wind governs.",
            "Every value of a code is from memory and marked 'assumed' in structure/loads.py. The engineer reads AS/NZS 1170, AS 2870, AS 2159, AS 3600, AS 3700, AS 4100, AS 1720, AS 4600.",
            "Ground: unknown. Pile length, skin friction, liquefaction, acid sulfate soil, ground water and settlement need a geotechnical investigation with boreholes to at least 10 m.",
            "Survey: the natural ground is taken as falling 0.06 per metre; every level is made up. Storm tide, tsunami and the floor level the council asks are open.",
            "By suppliers, to the forces given: trusses and their bracing, windows and shutters and their debris rating, glass doors (with the sway of the frames), glass channels and wedges, solar clamps, braced steel panels.",
            "NOT CALCULATED: roof and floor diaphragms, connections bolt by bolt, fire, fatigue, vibration beyond the joists, construction stages, cracking of water-holding concrete beyond its minimum bars.",
            "Durability, 100 m from the sea: N40 concrete or better, cover 50 to ground and air, 75 to cast against soil; stainless 316 where water stands; steel hot-dip galvanised and painted; fixings 316.",
            "Inspection while building: pile logs, bar inspection before every pour, rods tightened before lining, straps counted before ceilings close.",
        ],
        405 - x - 2,
    )
    y = head(s, x, y - 2, "How to read the set")
    notes(
        s,
        x + 2,
        y - 1,
        [
            "Grid: letters A to F count across the plot (x), numbers 1 to 9 from the street to the sea (y). The same axes on every plan and section.",
            "Plans of the home at 1:75 in two halves, street and sea, that overlap by 2 m. Levels in m above the street; sizes in mm.",
            "Marks: P pile, GB ground beam, W wall, SP steel post, L lintel, T truss, R rafter, H hip or ridge, B bar mark of the bar list.",
        ],
        405 - x - 2,
    )


def index_sheet(s, r):
    listed = [q for q in sheet.SHEETS if q is not s]
    rows = [(q.no, q.title, q.scale) for q in listed]
    y = head(s, 14, 284, "Sheets", "Read the way of the forces, the second solver and the what-if first.")
    low = y
    for col, part in enumerate((rows[:46], rows[46:])):
        low = table(s, 14 + col * 199, y - 2, [("sheet", 17), ("shows", 146), ("scale", 30)], part, h=5.0)
    notes_block(s, r, 213, low - 6)


# the questions an inspector is most likely to ask, with what was weighed; the same answers stand in why/structure.json for every thing
QUESTIONS = (
    (
        "Why piles, and not a slab on the ground?",
        "Sandy soil by the sea that nobody has drilled, a floor above storm water, and a cyclone that lifts. A raft would settle and crack and has only its own weight against uplift.",
    ),
    (
        "Why so many piles, when the most used one is at {pile_use}?",
        "The reserve is against the ground: at half the assumed strength the hardest worked pile is at {pile_half}. The owner asked to lean to the safe side until data say otherwise. A borehole may take piles out.",
    ),
    (
        "Why steel frames upstairs, and not plywood walls?",
        "The two short walls of the upper room are nearly all glass. A plywood wall or a brace would stand across the view the room is there for.",
    ),
    (
        "Why bracing panels in these walls, and not in all?",
        "Only where the solid block does not carry the wind from that side. They are hidden inside the wall; a brace at a glass wall would be seen.",
    ),
    (
        "Why do the beams under the upper eaves lie in the depth of the rafters?",
        "Below the rafters they would cut the view from the balcony and make the eave heavy. The price is a hanger at every end and a tie for every tail that runs past.",
    ),
    (
        "Why a strap and a rod at each tail, and not one of them?",
        "The wind lifts a tail and a worker stands on it: the pull changes side. The strap takes one direction, the rod the other.",
    ),
    (
        "Why trusses in one place and rafters in another?",
        "Trusses where a flat ceiling hides them and ducts need the space; rafters where the roof is the ceiling, for height and moving air.",
    ),
    (
        "Why two posts at the car gate?",
        "A shut gate takes a storm like a wall. Held at one end only, the free end would swing; the posts stand behind the boundary wall.",
    ),
    (
        "Why do thin timber walls have steel rods inside?",
        "A strap holds the roof to the top plate only. The rod takes the plate down to the floor, at both sides of each opening and at most 1.8 m apart.",
    ),
    (
        "Why stainless, and not galvanised, at so many joints?",
        "100 m from the sea galvanising at a cut or a screw hole rusts within years, and these joints are closed in where nobody can look.",
    ),
)


WHAT_IF = (
    (
        "What if a cyclone comes and one shutter is left open?",
        "That is the design case: the wind is taken with one opening broken and the pressure inside. No member is over.",
    ),
    (
        "What if one pile fails?",
        "Tried for each of the {piles} piles in turn: no beam and no pile is over its strength. Three twin piles stand where one failure alone would have overloaded a beam.",
    ),
    (
        "What if a pile settles 20 mm more than its neighbour?",
        "Then it fails to stay whole: the beam and the block wall on it crack. Without a good answer until boreholes show that the ground cannot do this; the engineer should bring it under 5 mm.",
    ),
    (
        "What after thirty years of salt?",
        "Cover and concrete grade follow the rule for 100 m from the sea and fixings are 316, but no calculation of thirty years has been made. Without a good answer; inspect.",
    ),
    (
        "What if twenty people stand on the bridge or the balcony?",
        "With two beams 85 x 170 on two piers they are at about 0.3 in bending. That depth is needed over the whole span: checked on the model, and a beam arched thinner is reported.",
    ),
    (
        "What if the family wants to open a wall?",
        "Block walls and walls with braced panels carry roof and wind: only with an engineer. Plain stud walls can take an opening with a lintel.",
    ),
    (
        "What if a timber hanger or strap rusts or breaks?",
        "Those under boards can be reached by taking a board off; those above a ceiling through the roof. 316 stainless is chosen so that it should not come to it.",
    ),
)


def why_sheet(r):
    piles = max((p["G"] + 0.7 * p["Q"]) / p["capacity"] for p in r["piles"]["table"])
    half = next(float(x["demand"]) / float(x["capacity"]) for x in r["members"] if x["group"] == "piles" and "closest to its limit" in x["name"]) * 2
    s = new(next_no(), "Why here, and not there: ten questions", "table")
    head(
        s,
        14,
        284,
        "Why is it here, and not there instead?",
        "What an inspector is most likely to point at. Every single part of the structure has its own answer in why/structure.json.",
    )
    rows = [(q.format(pile_use=f"{piles:.2f}"), a.format(pile_half=f"{half:.2f}")) for q, a in QUESTIONS]
    wrapped(s, 14, 266, [("question", 120), ("answer", 272)], rows, lh=4.8)
    s = new(next_no(), "What if: the answers, also the bad ones", "table")
    head(s, 14, 284, "What if?", "The cases people ask about. Where the answer is that it fails or that nobody knows, it says so.")
    wrapped(s, 14, 266, [("what if", 120), ("answer", 272)], [(q, a.format(piles=len(r["piles"]["table"]))) for q, a in WHAT_IF], lh=4.8)


def agreement(m, r):
    """What one sheet says, the others say too: every mark of a plan stands in its schedule and the other way round, every level of a slab
    is one of the levels of the sections, the piles are as many everywhere, and every bar mark that is named is in the bar list"""
    out = []

    def texts(*titles):
        return [t.get_text() for s in sheet.SHEETS if s.title.startswith(titles) for t in s.ax.texts]

    families = (
        ("P", ("Foundation: piles",), ("Pile schedule",)),
        ("GB", ("Foundation: piles",), ("Ground beam schedule",)),
        ("W", ("Walls, posts and bracing", "Upper room"), ("Schedule of walls",)),
        ("SP", ("Walls, posts and bracing",), ("Schedule of walls",)),
        ("L", ("Lintels and bond beams", "Upper room"), ("Lintel schedule",)),
        ("T", ("Roof framing",), ("Schedule of the roof",)),
        ("R", ("Roof framing",), ("Schedule of the roof",)),
        ("H", ("Roof framing",), ("Schedule of the roof",)),
    )
    for letter, plans, schedules in families:
        mark = re.compile(rf"{letter}\d+")
        on_plan, listed = ({t for t in texts(*titles) if mark.fullmatch(t)} for titles in (plans, schedules))
        if not listed:
            out.append(f"agreement: no {letter} mark in its schedule")
        for what, got in (("on a plan but in no schedule", on_plan - listed), ("in the schedule but on no plan", listed - on_plan)):
            if got:
                out.append(f"agreement: {letter} marks {what}: {', '.join(sorted(got, key=lambda t: int(t[len(letter) :]))[:12])} ({len(got)})")
    levels_ = [z for _, z in level_list()]
    for t in texts("Ground floor slabs"):
        for z in re.findall(r"top ([+-]\d+\.\d+)", t):
            if not any(abs(float(z) + S.BED - q) < 0.006 for q in levels_):
                out.append(f"agreement: a slab top at {z} belongs to no level of the sections")
    counts = dict(
        plan=len({t for t in texts("Foundation: piles") if re.fullmatch(r"P\d+", t)}),
        schedule=len({t for t in texts("Pile schedule") if re.fullmatch(r"P\d+", t)}),
        calculation=len(r["piles"]["table"]),
        model=len(m.named(r"Concrete pile \d+")),
    )
    counts.update({"second solver": int(n) for t in texts("The second solver") for n in re.findall(r"on (\d+) springs", t)})
    if len(set(counts.values())) > 1:
        out.append(f"agreement: piles counted differently: {counts}")
    listed = {t for t in texts("Bar list") if re.fullmatch(r"B\d{3}", t)}
    named = {q for s in sheet.SHEETS for t in s.ax.texts for q in re.findall(r"\bB\d{3}\b", t.get_text())}
    if named - listed:
        out.append(f"agreement: bar marks named but not in the bar list: {', '.join(sorted(named - listed)[:12])}")
    return out


def make(model, results_=None):
    m = Model(model)
    r = calc.run()
    bars = B.build().bars
    index = new("S-00", "Sheets of the structure", "-")
    why_sheet(r)
    sheets_forces.make(m, r, bars, next_no)
    site_plan(m, r)
    foundation_plan(m, r)
    slab_plan(m, r)
    wall_plan(m, r)
    lintel_plan(m, r)
    roof_plan(m, r)
    upper_plan(m, r)
    sheets_rebar.drawings(m, r, bars, next_no)
    long_section(m, r)
    cross_sections(m, r)
    details()
    pile_schedule(r)
    beam_schedule(r)
    wall_schedule(r)
    lintel_schedule(r)
    roof_schedule(m, r)
    sheets_rebar.bar_list(bars, next_no)
    results_sheets(r)
    index_sheet(index, r)
    return m, r


def main(source, out, planted=False):
    from matplotlib.backends.backend_pdf import PdfPages

    mark = evidence.fingerprint(source)
    sheet.BLOCK.update(
        project="The stream house",
        about="Structure, a first design",
        note=f"Drawn from model {mark}. Levels m, sizes mm",
        mark="DRAFT, NOT FINISHED",
        limit="NOT FOR CONSTRUCTION",
        checked="Not checked by an engineer",
        **REVISION,
    )
    m, r = make(json.loads(pathlib.Path(source).read_text()))
    if planted:  # a label too small to read: the check of the text size has to say so
        sheet.SHEETS[1].ax.text(100, 100, "planted small text", fontsize=2.0 * 2.45)
    faults = small_text()
    if planted:
        print("noticed text too small" if faults else "MISSED text too small")
        mark = next(t for s in sheet.SHEETS if s.title.startswith("Foundation") for t in s.ax.texts if t.get_text() == "P7")
        mark.set_text("")
        seen = any("P marks in the schedule but on no plan" in f for f in agreement(m, r))
        print("noticed a pile mark left off its plan" if seen else "MISSED a pile mark left off its plan")
        return 0 if faults and seen else 1
    faults += agreement(m, r)
    faults += [f for s in sheet.SHEETS for f in sheet.layout_faults(s)]
    with PdfPages(out, metadata={"CreationDate": None}) as pdf:
        for s in sheet.SHEETS:
            pdf.savefig(s.fig)
    print("\n".join(faults[:60]))
    print(f"=> {len(sheet.SHEETS)} sheets, {len(faults)} layout faults, model {mark}")
    return len(faults)


if __name__ == "__main__":
    raise SystemExit(bool(main(sys.argv[1], sys.argv[2], "--planted" in sys.argv)))
