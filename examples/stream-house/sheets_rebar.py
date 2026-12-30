"""The reinforcement, drawn from the bar model: the slab bars in plan, a ground beam, a pile, a bond beam over an opening, the pool and the
end wall in elevation, sections cut through the bars, and the bar list with the bending shape of every mark."""

import collections
import textwrap

import numpy as np
import plan as P
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from sheets_forces import most_loaded_beam
from sheets_kit import BLUE, GREEN, HALVES, RED, Elev, Plan, chunks, cut, head, key_of, legs, mark_of, marks_text, new, notes, shadow, table
from structure import bars as B
from structure import design as S

COVERED = "#e4e4e4"


def colour(b):
    return GREEN if b["closed"] else BLUE if b["steel"] == "316" else RED


# ------------------------------------------------------------------ slabs
def slab_sheets(m, bars, mk, next_no):
    for layer, word in (("slab bottom", "bottom"), ("slab top", "top")):
        for half, ys in HALVES:
            s = new(next_no(), f"Slab bars, {word} layer, {half}", "1:75")
            head(s, 14, 284, f"Slab bars, {word} layer, {half}")
            v = Plan(s, 40, 46, 75, ys)
            for p in m.named(r"Suspended slab"):
                v.shape(shadow(p), fill="#f4f4f2", w=0.3)
            mine = [b for b in bars if b["kind"] == layer]
            for b in mine:
                pts = [(p[0], p[1]) for p in b["pts"]]
                along_y = abs(pts[0][0] - pts[-1][0]) < abs(pts[0][1] - pts[-1][1])
                g = LineString(pts).intersection(v.window)
                for q in getattr(g, "geoms", [g]):
                    if q.geom_type == "LineString" and not q.is_empty:
                        s.pl([v.P(*c) for c in q.coords], w=0.1, c=BLUE if along_y else "#9a6a3a")
                length = LineString(pts).length
                for k in range(1, b["laps"] + 1):  # a lap, 650 long, where the stock length ends
                    lap = LineString([LineString(pts).interpolate(min(length, k * B.STOCK - B.LAP)), LineString(pts).interpolate(min(length, k * B.STOCK))])
                    if lap.intersects(v.window) and lap.length > 0.05:
                        s.pl([v.P(*c) for c in lap.coords], w=0.9, c=RED)
            v.grid()
            groups = collections.defaultdict(list)
            for b in mine:
                pts = b["pts"]
                along = "along y" if abs(pts[0][0] - pts[-1][0]) < abs(pts[0][1] - pts[-1][1]) else "along x"
                groups[b["member"], along].append(b)
            rows = []
            for n, (member, along) in enumerate(sorted(groups), 1):
                got = groups[member, along]
                mid = np.mean([np.mean(b["pts"], 0) for b in got], 0)
                if not ys[0] < mid[1] < ys[1]:
                    continue
                tag = f"S{len(rows) + 1}"
                x, y = mid[0] + (0.45 if along == "along x" else -0.45), mid[1]
                v.mark(x, y, tag, c=BLUE if along == "along y" else "#7a4a1a", force=True)
                rows.append((tag, member.replace("slab, ", ""), along, f"N{got[0]['d']}-200", len(got), marks_text(got, mk)))
            x = v.ox + v.w + 8
            y = head(s, x, 270, "Bars", wrap=405 - x)
            lines = [
                "Blue: along y (street to sea). Brown: along x. Thick red: a lap of 650, where a bar passes 12 m.",
                "Cover 50 over void formers and under finishes. Bars run past the middle of the beams they end in.",
                "Each S mark: the bars of one slab in one direction, at 200; their B marks are in the bar list.",
            ]
            notes(s, x, y, lines, 405 - x)
            for n, part in enumerate(chunks(rows, 40)[:1]):
                table(
                    s,
                    v.ox + v.w + 4,
                    205 - n,
                    [("S", 10), ("slab", 45), ("way", 17), ("bar", 15), ("no.", 9), ("marks", 405 - (v.ox + v.w + 4) - 96)],
                    part,
                    h=5.2,
                )


# ------------------------------------------------------------------ elevations with every bar
def draw_bars(v, bars, project, w=0.35):
    """project(point) -> (u, z). A closed bar is drawn closed"""
    for b in bars:
        pts = b["pts"] + (b["pts"][:1] if b["closed"] else [])
        line = [project(p) for p in pts]
        if np.ptp([q[0] for q in line]) < 1e-3 and np.ptp([q[1] for q in line]) < 1e-3:
            x, y = v.P(*line[0])
            if v.window.contains(LineString([line[0], (line[0][0] + 1e-6, line[0][1])]).centroid):
                v.s.circ(x, y, 0.6, fill=colour(b), w=0.05, c=colour(b))
            continue
        v.line(line, w=w, c=colour(b))


def concrete(v, m, axis, pos, pattern):
    shapes = []
    for p in m.named(pattern):
        g = cut(p, axis, pos)
        if g is not None:
            shapes.append(g)
    body = unary_union(shapes)
    for g in getattr(body, "geoms", [body]):
        v.shape(g, fill=COVERED, w=0.3)


def bar_table(s, x, y, groups, mk, width):
    rows = []
    for what, got in groups:
        if not got:
            continue
        rows.append((what, f"N{got[0]['d']}{' 316' if got[0]['steel'] == '316' else ''}", len(got), f"{max(b['cut'] for b in got):.2f}", marks_text(got, mk)))
    from sheets_kit import wrapped

    return wrapped(s, x, y, [("bars", width - 112), ("size", 18), ("no.", 12), ("cut m", 17), ("marks", 65)], rows)


def beam_elevation(m, bars, mk, next_no):
    bi, _ = most_loaded_beam()
    beams, piles = S.foundation()
    b0 = beams[bi]
    name = f"ground beam {bi + 1}"
    mine = [b for b in bars if b["member"] == name]
    ax = 1 if b0["way"] == "y" else 0
    top = lambda t: S.floor_z(b0["floor"], *S.point(b0["way"], b0["at"], t)) - S.BED
    a, b_ = b0["a"], b0["b"]
    ztop = max(top(a), top(b_))
    zlow = min(top(a), top(b_)) - S.BEAM_D
    s = new(next_no(), f"Reinforcement of ground beam GB{bi + 1}", "1:40 and 1:10")
    head(
        s,
        14,
        284,
        f"Ground beam GB{bi + 1}, the most loaded: elevation with every bar",
        "The beam along its length, seen from the side; the pile heads under it with their bars.",
    )
    scale = max(40, int((b_ - a + 0.4) * 1000 / 370) + 1)
    v = Elev(s, 24, 196, scale, a - 0.2, b_ + 0.2, zlow - 0.55, ztop + 0.1)
    concrete(v, m, 1 - ax, b0["at"], r"(Ground beam|Concrete pile|Suspended slab)")
    heads = [
        bb
        for bb in bars
        if bb["kind"] in ("pile",)
        and any(abs(np.mean([p[ax] for p in bb["pts"]]) - t) < 0.25 and abs(np.mean([p[1 - ax] for p in bb["pts"]]) - b0["at"]) < 0.3 for t, _ in b0["piles"])
    ]
    draw_bars(v, heads, lambda p: (p[ax], p[2]), w=0.25)
    draw_bars(v, mine, lambda p: (p[ax], p[2]))
    for t, i in b0["piles"]:
        x = v.P(t, zlow)[0]
        s.text(x, 192.5, f"P{i + 1}", ha="center")
    pos = [a, *[t for t, _ in b0["piles"]], b_]
    from draw import chain

    chain(s, 181, [v.P(t, 0)[0] for t in pos], pos)
    s.text(24, 174, f"Scale 1:{scale}. Top of concrete {ztop:+.2f}.")
    groups = [
        ("top bars", [q for q in mine if q["kind"] == "beam top"]),
        ("bottom bars", [q for q in mine if q["kind"] == "beam bottom"]),
        ("stirrups at 200", [q for q in mine if q["kind"] == "beam stirrup"]),
        ("pile bars under it (6 to a pile)", heads),
    ]
    bar_table(s, 14, 164, groups, mk, 196)
    for k, (title_, t) in enumerate(
        (
            ("at mid span", a + (b0["piles"][0][0] + b0["piles"][1][0]) / 2 - a if len(b0["piles"]) > 1 else (a + b_) / 2),
            ("over a pile", b0["piles"][len(b0["piles"]) // 2][0]),
        )
    ):
        x0 = 232 + k * 92
        s.text(x0, 160, f"Section {title_}, 1:10", bold=True)
        zt = top(t)
        u = b0["at"]
        w = Elev(s, x0, 76, 10, u - 0.42, u + 0.42, zt - 0.70, zt + 0.08)
        concrete(w, m, ax, t + 0.001, r"(Ground beam|Concrete pile|Suspended slab)")
        for q in bars:
            pts = q["pts"] + (q["pts"][:1] if q["closed"] else [])
            for p0, p1 in zip(pts, pts[1:]):
                p0, p1 = np.array(p0), np.array(p1)
                if (p0[ax] - t - 0.001) * (p1[ax] - t - 0.001) < 0:
                    c = p0 + (p1 - p0) * (t + 0.001 - p0[ax]) / (p1[ax] - p0[ax])
                    if u - 0.3 < c[1 - ax] < u + 0.3 and zt - 0.65 < c[2] < zt:
                        s.circ(*w.P(c[1 - ax], c[2]), q["d"] / 2000 * w.k, fill=colour(q), w=0.05, c=colour(q))
                elif q["kind"] == "beam stirrup" and abs(p0[ax] - t) < 0.11 and abs(p1[ax] - t) < 0.11 and abs(p0[1 - ax] - u) < 0.3:
                    w.line([(p0[1 - ax], p0[2]), (p1[1 - ax], p1[2])], w=1.0, c=GREEN)
        s.text(x0, 70, f"{S.BEAM_W * 1000:.0f} x {S.BEAM_D * 1000:.0f}, cover 50")
    notes(
        s,
        232,
        60,
        ["4 N16 top and bottom, N10 closed stirrups at 200; bars longer than 12 m lap 650.", "Red: main bars. Green: stirrups and ties."],
        172,
    )
    return bi


def pile_and_bond(m, bars, mk, bi, next_no):
    beams, piles = S.foundation()
    i = beams[bi]["piles"][1][1] if len(beams[bi]["piles"]) > 1 else beams[bi]["piles"][0][1]
    p = piles[i]
    mine = [b for b in bars if b["member"] == f"pile {i + 1}"]
    low = min(q[2] for b in mine for q in b["pts"])
    high = max(q[2] for b in mine for q in b["pts"])
    s = new(next_no(), f"Reinforcement of pile P{i + 1} and of a bond beam over an opening", "1:25 to 1:50")
    head(s, 14, 284, f"Pile P{i + 1}")
    scale = max(40, int((high - low + 0.3) * 1000 / 200) + 1)
    v = Elev(s, 24, 56, scale, p["x"] - 0.4, p["x"] + 0.4, low - 0.15, high + 0.1)
    v.shape(
        Polygon(
            [(p["x"] - S.PILE_D / 2, low - 0.075), (p["x"] + S.PILE_D / 2, low - 0.075), (p["x"] + S.PILE_D / 2, p["top"]), (p["x"] - S.PILE_D / 2, p["top"])]
        ),
        fill=COVERED,
        w=0.3,
    )
    draw_bars(v, mine, lambda q: (q[0], q[2]), w=0.2)
    s.text(24, 48, f"1:{scale}")
    ties = [q for q in mine if q["kind"] == "pile tie"]
    mains = [q for q in mine if q["kind"] == "pile"]
    s.text(46, 252, "6 N16 upright")
    s.text(46, 246, f"N10 ties: {len(ties)}")
    s.text(46, 240, "75 cover")
    s.text(46, 228, f"top {p['top']:+.2f}")
    s.text(46, 222, f"toe {low - 0.075:+.2f}")
    s.text(46, 216, "bars 300 up")
    s.text(46, 210, "into the beam")
    s.text(46, 180, "Section 1:10", bold=True)
    cx, cy = 70, 148
    s.circ(cx, cy, S.PILE_D / 2 * 100, fill=COVERED, w=0.3)
    z = p["top"] - 1.0
    for q in mains:  # the upright leg of each of the six
        at = min(q["pts"], key=lambda c: c[2])
        s.circ(cx + (at[0] - p["x"]) * 100, cy + (at[1] - p["y"]) * 100, 0.8, fill=RED, w=0.05, c=RED)
    _ = z
    r_ = max(np.hypot(pt[0] - p["x"], pt[1] - p["y"]) for pt in ties[0]["pts"])
    s.circ(cx, cy, r_ * 100, w=0.8, c=GREEN)
    # the bond beam and its lintel over the first opening of a street wall
    w_i = 1
    w = P.WALLS[w_i - 1]
    a, b, sill, hd, _ = w.openings[0]
    head(s, 108, 284, f"Bond beam and lintel over the opening in wall W{w_i}")
    u0, u1 = a - 0.75, b + 0.75
    top = max(z for _, z in S.profile(w, u0, min(u1, w.b)))
    tall = max(25, int((top + 0.75 - w.floor) * 1000 / 132) + 1)
    e = Elev(s, 120, 132, tall, u0, min(u1, w.b), w.floor - 0.65, top + 0.1)
    ax = 0 if w.way == "x" else 1
    concrete(e, m, 1 - ax, S.centre_line(w), rf"(Wall {w_i}$|Lintel, wall {w_i},|Bond beam, wall {w_i},|Ground beam)")
    near = [q for q in bars if q["member"] in (f"wall {w_i}", f"lintel, wall {w_i}, opening 1")]
    draw_bars(e, near, lambda q: (q[ax], q[2]))
    from draw import chain

    marks = [u0, a, b, min(u1, w.b)]
    chain(s, 126, [e.P(t, 0)[0] for t in marks], marks)
    s.text(120, 118, f"1:{tall}. Opening {b - a:.2f} wide, sill {w.floor + sill:+.2f}, head {w.floor + hd:+.2f}. Lintel bears 200 each side.")
    groups = [
        ("bond beam, 2 top and 2 bottom", [q for q in near if q["kind"] == "bond beam"]),
        ("lintel, 2 top and 2 bottom", [q for q in near if q["kind"] == "lintel"]),
        ("uprights in filled cores", [q for q in near if q["kind"] == "wall upright"]),
        ("starters from the ground beam", [q for q in near if q["kind"] == "starter"]),
        ("level bar at mid height", [q for q in near if q["kind"] == "wall level bar"]),
    ]
    bar_table(s, 108, 108, groups, mk, 298)


def water_and_end(m, bars, mk, next_no):
    s = new(next_no(), "Reinforcement of the pool wall and of the retaining wall at the end of the garden", "1:25 to 1:50")
    x0, x1, y0 = P.SWIM[0], P.SWIM[1], P.SWIM[2]
    head(s, 14, 284, "Swimming pool: the long wall on the home side, with every bar (316)")
    zt, zb = P.GARDEN + 0.1, P.GARDEN - P.SWIM_DEEP - 0.45
    scale = max(25, int((x1 - x0 + 0.6) * 1000 / 250) + 1)
    v = Elev(s, 24, 196, scale, x0 - 0.3, x1 + 0.3, zb, zt)
    concrete(v, m, 1, y0 + 0.1, r"Swimming pool, (shell|floor)")
    mine = [b for b in bars if b["member"] == "swimming pool" and b["kind"] != "pool floor" and min(q[1] for q in b["pts"]) < y0 + 0.25]
    draw_bars(v, mine, lambda q: (q[0], q[2]), w=0.25)
    s.text(24, 190, f"1:{scale}. Wall from x {x0:.2f} to {x1:.2f}; top {P.GARDEN:+.2f}; water {P.SWIM_DEEP:.2f} deep.")
    groups = [
        ("uprights", [q for q in mine if q["kind"] == "water wall upright"]),
        ("level bars", [q for q in mine if q["kind"] == "water wall level bar"]),
        ("floor of the pool, both ways", [q for q in bars if q["kind"] == "pool floor"]),
    ]
    bar_table(s, 14, 182, groups, mk, 200)
    head(s, 14, 136, "Retaining wall and capping beam at the end of the garden, a 5 m stretch")
    e = Elev(s, 24, 62, 25, 2.0, 7.0, P.GARDEN - 0.95, P.GARDEN + 0.1)
    concrete(e, m, 1, P.EDGE + 0.12, r"(Low wall|Capping beam)")
    end = [b for b in bars if b["member"] in ("wall at the end of the garden", "capping beam of the end wall")]
    draw_bars(e, end, lambda q: (q[0], q[2]), w=0.25)
    s.text(24, 56, "1:25, seen from the garden. It holds up to 0.9 m of soil; drain holes by the garden trade.")
    groups = [
        ("cap bars, 4", [q for q in end if q["kind"] == "cap bar"]),
        ("links at 200", [q for q in end if q["kind"] == "cap link"]),
        ("uprights at 400, into the cap", [q for q in end if q["kind"] == "end wall upright"]),
        ("level bars", [q for q in end if q["kind"] == "end wall level bar"]),
    ]
    bar_table(s, 228, 182, groups, mk, 178)


# ------------------------------------------------------------------ cuts through the bar model
def bar_cut(s, cell, title, m, bars, mk, axis, pos, window, scale, note):
    """A section through the bars: concrete cut from the model, every bar that crosses the plane a dot, every bar beside it a line"""
    cx, cy = 16 + (cell % 2) * 198, 284 - (cell // 2) * 126
    head(s, cx, cy, title)
    u0, u1, z0, z1 = window
    scale = max(scale, (u1 - u0) * 1000 / 100, (z1 - z0) * 1000 / 100)
    s.text(cx, cy - 8, f"1:{scale:.0f}")
    k = 1000 / scale
    v = Elev(s, cx + 2 + (100 - (u1 - u0) * k) / 2, cy - 112, scale, u0, u1, z0, z1)
    shapes = []
    block = []
    for p in m.parts:
        concrete_ = p["tag"][:2] in ("12", "13") and p["material"] == "Concrete"
        concrete_ |= p["name"].startswith(("Swimming pool, shell", "Swimming pool, floor of the shell", "Room of the pond, "))
        masonry = p["material"] == "Stone" and p["tag"][:2] in ("03", "08")
        if concrete_ or masonry:
            g = cut(p, axis, pos)
            if g is not None:
                (shapes if concrete_ else block).append(g)
    body = unary_union(shapes)
    walls = unary_union(block).difference(body)
    for g in getattr(walls, "geoms", [walls]):
        v.shape(g, fill="#d9ccbd", w=0.2)
    for g in getattr(body, "geoms", [body]):
        v.shape(g, fill=COVERED, w=0.3)
    other = 1 - axis
    used = collections.defaultdict(list)
    for b in bars:
        pts = b["pts"] + (b["pts"][:1] if b["closed"] else [])
        for p, q in zip(pts, pts[1:]):
            p, q = np.array(p), np.array(q)
            col = colour(b)
            if (p[axis] - pos) * (q[axis] - pos) < 0:
                c = p + (q - p) * (pos - p[axis]) / (q[axis] - p[axis])
                if u0 < c[other] < u1 and z0 < c[2] < z1:
                    s.circ(*v.P(c[other], c[2]), max(b["d"] / 2000 * k, 0.6), fill=col, w=0.05, c=col)
                    used[b["kind"], b["d"], b["steel"]].append(b)
            elif abs(p[axis] - pos) < 0.12 and abs(q[axis] - pos) < 0.12:
                line = LineString([(p[other], p[2]), (q[other], q[2])]).intersection(v.window)
                if line.geom_type == "LineString" and line.length > 0.03:
                    s.pl([v.P(*c) for c in line.coords], w=max(b["d"] / 1000 * k, 0.35), c=col)
                    used[b["kind"], b["d"], b["steel"]].append(b)
    y = cy - 14
    for text in [note, *[f"{kind} N{d}{' 316' if st == '316' else ''}: {marks_text(got, mk)}" for (kind, d, st), got in used.items()]]:
        for line in textwrap.wrap(text, 52):
            if y < cy - 118:
                break
            s.text(cx + 110, y, line)
            y -= 4.4
        y -= 1.0


def upright_at(bars, kind, member, near):
    """The x of the upright of this kind and member that stands closest to near"""
    got = [b["pts"][0][0] for b in bars if b["kind"] == kind and b["member"] == member]
    return min(got, key=lambda x: abs(x - near)) + 0.001 if got else near


def cuts(m, bars, mk, next_no):
    beams, piles = S.foundation()
    p = piles[5]
    b0 = beams[7]
    ax = 0 if b0["way"] == "x" else 1
    mid = (b0["a"] + b0["b"]) / 2 + 0.55
    top = S.floor_z(b0["floor"], *S.point(b0["way"], b0["at"], mid)) - S.BED
    _, way, c, a, b, ground = S.boundary_beams()[0]
    sheet_cuts = [
        ("Pile head and ground beam", 1, p["y"] + 0.001, (p["x"] - 0.6, p["x"] + 0.6, p["top"] - 1.0, p["top"] + 0.6), 12, "Cut through a pile."),
        ("Ground beam and slab", ax, mid, (b0["at"] - 0.55, b0["at"] + 0.55, top - 0.65, top + 0.1), 11, "Across a ground beam at mid span."),
        ("Block wall from its beam", 0, upright_at(bars, "wall upright", "wall 2", 4.0), (7.9, 9.1, -0.45, 1.3), 18, "Across the street wall of the home."),
        (
            "Boundary wall, beam and pier",
            0,
            upright_at(bars, "boundary wall upright", next(b_["member"] for b_ in bars if b_["kind"] == "boundary wall upright"), a + 0.55),
            (c - 0.6, c + 0.6, -1.9, 1.0),
            25,
            "Across the wall to the street.",
        ),
        ("Pool shell", 0, 6.0, (P.SWIM[2] - 0.5, P.SWIM[2] + 1.0, P.GARDEN - P.SWIM_DEEP - 0.45, P.GARDEN + 0.1), 18, "Wall and floor of the pool, all 316."),
        (
            "Footing of the pool glass",
            0,
            4.75,
            (P.GLASS_Y - 0.45, P.GLASS_Y + 0.45, P.GARDEN - 0.65, P.GARDEN + 0.1),
            10,
            "Across the footing beam of the glass.",
        ),
        ("Capping beam of the end wall", 0, 3.0, (P.EDGE - 0.25, P.EDGE + 0.45, P.GARDEN - 0.60, P.GARDEN + 0.10), 8, "Across the end wall."),
        (
            "Pond room wall",
            0,
            14.5,
            (P.CHAMBER[2] - 0.3, P.CHAMBER[2] + 0.8, P.POOLS[-1][2] - 0.75, P.D + 0.05),
            15,
            "Across the street-side wall of the pond room.",
        ),
    ]
    for n, group in enumerate(chunks(sheet_cuts, 4)):
        s = new(next_no(), "Reinforcement: sections cut through the bar model", "1:8 to 1:25")
        for cell, (title, axis, pos, window, scale, note) in enumerate(group):
            bar_cut(s, cell, title, m, bars, mk, axis, pos, window, scale, note)
        _ = n


def drawings(m, r, bars, next_no):
    mk = mark_of(B.marks(bars))
    slab_sheets(m, bars, mk, next_no)
    bi = beam_elevation(m, bars, mk, next_no)
    pile_and_bond(m, bars, mk, bi, next_no)
    water_and_end(m, bars, mk, next_no)
    cuts(m, bars, mk, next_no)


# ------------------------------------------------------------------ bar list
def shape(s, x, y, w, h, bar):
    """The bar as it is bent, seen where it shows most, inside the box of w x h at (x, y)"""
    pts = np.array(bar["pts"] + (bar["pts"][:1] if bar["closed"] else []))
    q = pts - pts.mean(0)
    _, _, axes = np.linalg.svd(q, full_matrices=False)
    f = q @ axes[:2].T
    wide, high = np.ptp(f[:, 0]) or 1.0, np.ptp(f[:, 1])
    kx = w / wide
    ky = min(kx, h / high) if high > 1e-6 else kx
    if len(pts) > 6:  # a round tie keeps its shape
        kx = ky = min(w / wide, h / (high or 1))
    cx, cy = x + w / 2 - (f[:, 0].max() + f[:, 0].min()) / 2 * kx, y - (f[:, 1].max() + f[:, 1].min()) / 2 * ky
    s.pl([(cx + a * kx, cy + b * ky) for a, b in f], w=0.4, c=colour(bar))


def bar_list(bars, next_no):
    rows = B.marks(bars)
    total = sum(x["kg"] for x in rows)
    by_key = {}
    for b in bars:
        by_key.setdefault(key_of(b), b)
    per, hgt = 45, 5.0
    cols = [("mark", 14), ("where", 42), ("size", 17), ("shape", 24), ("legs mm, in order", 49), ("cut m", 15), ("no.", 13), ("kg", 15)]
    for page in chunks(chunks(rows, per), 2):
        s = new(next_no(), "Bar list with bending shapes", "table")
        head(
            s,
            14,
            284,
            f"Bars: {len(bars)} in {len(rows)} marks, {total / 1000:.1f} t",
            "Cut length along the centre line with hooks and laps (650 where a bar passes 12 m). D500N unless 316. Shapes are not to scale; legs along the centre line.",
        )
        for col, part in enumerate(page):
            x = 14 + col * 199
            body, shapes = [], []
            for row in part:
                b = by_key[row["kind"], row["d"], row["steel"], row["length"]]
                leg = legs(b)
                text = f"ring, {len(leg)} sides of {leg[0]}" if len(leg) > 7 else "-".join(map(str, leg))
                body.append(
                    (
                        row["mark"],
                        row["kind"],
                        f"N{row['d']}{' 316' if row['steel'] == '316' else ''}",
                        "",
                        text,
                        f"{row['length']:.2f}",
                        row["count"],
                        f"{row['kg']:.0f}",
                    )
                )
                shapes.append(b)
            table(s, x, 266, cols, body, h=hgt)
            for i, b in enumerate(shapes):
                shape(s, x + 74, 266 - hgt * (i + 1.5), 21, 3.6, b)
