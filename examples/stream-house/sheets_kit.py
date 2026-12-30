"""What every sheet of the structure is drawn with: the sheet and its title, text that stays readable, the grid axes, plans and tables.

No text is smaller than BODY (the h of Sheet.text), the same floor as the architect's set. small_text() reports any that is.
"""

import collections
import textwrap

import numpy as np
import plan as P
import sheet
from draw import BODY, Words, chain
from sheet import BLUE, BROWN, GREEN, GREY, INK, RED, Sheet
from shapely.geometry import LineString, MultiPoint, Polygon, box
from shapely.ops import unary_union

__all__ = ["BLUE", "BODY", "BROWN", "GREEN", "GREY", "INK", "RED"]
CONC, STEEL, WOOD, MASON, SOIL, GLASS = "#d8d8d8", "#5f6b73", "#e6c99a", "#c9b7a6", "#efe6d2", "#bcd9ea"
AXIS = "#8a2a20"

# ---- the grid: the same axes on every plan and section. Letters count across the plot (x), numbers from the street to the sea (y)
GRID_X = dict(A=2.0, B=5.43, C=6.62, D=10.95, E=14.9, F=16.3)
GRID_Y = {"1": 8.4, "2": 9.9, "3": 14.9, "4": 20.0, "5": 26.6, "6": 28.6, "7": 30.2, "8": 35.0, "9": 39.3}
# ---- the two halves of the home, as windows of the plans at 1:75
HALVES = (("street half", (6.6, 25.0)), ("sea half", (23.0, 41.4)))
ACROSS = (1.2, 17.0)  # the x that the plans of the home show


def new(no, title, scale):
    """A new sheet; the floor of the text size holds for everything on it, the title block too"""
    s = Sheet(no, title, scale)
    small = s.text
    s.text = lambda x, y, t, h=BODY, *a, **kw: small(x, y, t, max(h, BODY), *a, **kw)
    for t in s.ax.texts:
        t.set_fontsize(max(t.get_fontsize(), BODY * 2.45))
    return s


def small_text():
    """Every text of every sheet is at least BODY high"""
    out = []
    for s in sheet.SHEETS:
        out += [f"{s.no} text too small ({t.get_fontsize() / 2.45:.1f} mm): {t.get_text()[:40]!r}" for t in s.ax.texts if t.get_fontsize() < BODY * 2.45 - 0.01]
    return out


def width_of(t, h=BODY):
    return len(str(t)) * h * 0.6


def head(s, x, y, t, sub="", wrap=None):
    """A title of a part of a sheet; returns the y below it"""
    y = min(y, 282.4)  # the top margin of the sheet
    s.text(x, y, t, 4.0, bold=True)
    s.line(x, y - 3.4, x + min(392, max(40, len(t) * 2.9)), y - 3.4, w=0.4)
    y -= 8
    if sub:
        for line in textwrap.wrap(sub, int((wrap or 390) / (BODY * 0.54))):
            s.text(x, y, line, BODY, c="#555555")
            y -= 4.4
    return y - 1


def notes(s, x, y, lines, width, numbered=True):
    for n, t in enumerate(lines, 1):
        for j, line in enumerate(textwrap.wrap(t, max(12, int((width - 6) / (BODY * 0.55))))):
            if j == 0 and numbered:
                s.text(x, y, f"{n}.")
            s.text(x + (6 if numbered else 0), y, line)
            y -= 4.5
        y -= 1.2
    return y


def table(s, x, y, cols, rows, h=5.0, colour=None):
    """cols: [(title, width mm)]; a cell that is too long is cut with a mark. Returns the y below the table"""
    W = sum(w for _, w in cols)
    s.rect(x, y - h, W, h, fill="#1f3a4d", w=0.2)
    cx = x
    for t, w in cols:
        s.text(cx + 1, y - h / 2, t, c="white", bold=True)
        cx += w
    yy = y - h
    for r in rows:
        cx = x
        for (t, w), v in zip(cols, r):
            text = str(v)
            fits = max(2, int((w - 1.2) / (BODY * 0.56)))
            if len(text) > fits:
                text = text[: fits - 1] + "~"
            s.text(cx + 1, yy - h / 2, text, c=(colour(t, v) if colour else None) or INK)
            cx += w
        yy -= h
        s.line(x, yy, x + W, yy, w=0.1, c=GREY)
    return yy


def wrapped(s, x, y, cols, rows, lh=4.4, colour=None):
    """A table whose cells wrap, so that nothing is cut. Returns the y below it"""
    W = sum(w for _, w in cols)
    s.rect(x, y - 6, W, 6, fill="#1f3a4d", w=0.2)
    cx = x
    for t, w in cols:
        s.text(cx + 1, y - 3, t, c="white", bold=True)
        cx += w
    y -= 6
    for r in rows:
        cells = [textwrap.wrap(str(v), max(3, int((w - 2) / (BODY * 0.55)))) or [""] for v, (_, w) in zip(r, cols)]
        cx = x
        for c, (t, w), v in zip(cells, cols, r):
            for j, line in enumerate(c):
                s.text(cx + 1, y - 0.7 - lh * (j + 0.5), line, c=(colour(t, v) if colour else None) or INK)
            cx += w
        y -= max(len(c) for c in cells) * lh + 1.4
        s.line(x, y, x + W, y, w=0.1, c=GREY)
    return y


def chunks(rows, n):
    return [rows[i : i + n] for i in range(0, len(rows), n)]


# ---- the model
class Model:
    def __init__(m, data):
        m.data = data
        m.parts = []
        for p in data["parts"]:
            o, v = np.array(p["outline"], float), np.array(p["vec"], float)
            pts = np.vstack([o, o + v])
            m.parts.append(dict(p, o=o, v=v, lo=pts.min(0), hi=pts.max(0)))

    def named(m, pattern, tags=None):
        import re

        r = re.compile(pattern)
        return [p for p in m.parts if r.match(p["name"]) and (tags is None or p["tag"][:2] in tags)]


def shadow(p):
    """A part seen from above, with its holes"""
    if abs(p["v"][0]) + abs(p["v"][1]) < 1e-9:
        return Polygon(p["o"][:, :2], [np.array(h, float)[:, :2] for h in p.get("holes") or []]).buffer(0)
    pts = np.vstack([p["o"], p["o"] + p["v"]])[:, :2]
    return MultiPoint(pts).convex_hull


def cut(p, ax, pos):
    """A part cut by the plane axis = pos, as a polygon in (other horizontal axis, z)"""
    if not p["lo"][ax] + 1e-6 < pos < p["hi"][ax] - 1e-6:
        return None
    other = 1 - ax
    o, v = p["o"], p["v"]
    if abs(v[0]) + abs(v[1]) < 1e-9 and np.ptp(o[:, 2]) < 1e-9:  # a plate or a prism that stands: its footprint decides, holes and notches kept
        foot = shadow(p)
        lo, hi = foot.bounds[other] - 1, foot.bounds[other + 2] + 1
        line = [[0, 0], [0, 0]]
        for k, end in enumerate((lo, hi)):
            line[k][ax], line[k][other] = pos, end
        inside = foot.intersection(LineString(line))
        z0, z1 = float(p["lo"][2]), float(p["hi"][2])
        pieces = []
        for q in getattr(inside, "geoms", [inside]):
            if q.geom_type == "LineString" and q.length > 1e-4:
                a, b = sorted(c[other] for c in q.coords)[:: len(q.coords) - 1]
                pieces.append(box(a, z0, b, z1))
        return unary_union(pieces) if pieces else None
    ring = np.vstack([o, o[:1]])
    ends = [(a, b) for a, b in zip(ring, ring[1:])] + [(a + v, b + v) for a, b in zip(ring, ring[1:])] + [(a, a + v) for a in o]
    pts = []
    for a, b in ends:
        if (a[ax] - pos) * (b[ax] - pos) <= 0 and abs(a[ax] - b[ax]) > 1e-9:
            q = a + (b - a) * (pos - a[ax]) / (b[ax] - a[ax])
            pts.append((q[other], q[2]))
    if len(pts) < 3:
        return None
    g = MultiPoint(pts).convex_hull
    return g if g.geom_type == "Polygon" else None


# ---- plans
class Plan:
    """A window of the home seen from above: the street on the left, the sea on the right, letters down the side"""

    def __init__(v, s, ox, oy, scale, ys, xs=ACROSS):
        v.s, v.ox, v.oy, v.k, v.ys, v.xs, v.scale = s, ox, oy, 1000 / scale, ys, xs, scale
        v.w, v.h = (ys[1] - ys[0]) * v.k, (xs[1] - xs[0]) * v.k
        v.window = box(xs[0], ys[0], xs[1], ys[1])
        v.words = Words(s)

    def P(v, x, y):
        return v.ox + (y - v.ys[0]) * v.k, v.oy + (v.xs[1] - x) * v.k

    def shape(v, g, fill=None, w=0.18, c=INK):
        if g is None or g.is_empty:
            return
        g = g.intersection(v.window)
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 1e-5:
                v.s.poly([v.P(*p) for p in list(q.exterior.coords)[:-1]], fill=fill, w=w, c=c)

    def parts(v, parts, fill=None, w=0.18, c=INK):
        for p in parts:
            v.shape(shadow(p), fill, w, c)

    def dot(v, x, y, r, fill, c=None):
        if v.has(x, y):
            v.s.circ(*v.P(x, y), r, fill=fill, w=0.15, c=c or fill)

    def has(v, x, y, pad=0.0):
        return v.xs[0] + pad < x < v.xs[1] - pad and v.ys[0] + pad < y < v.ys[1] - pad

    def mark(v, x, y, t, c=INK, tries=None, force=False, off=4.0):
        """A label at or beside the place (x, y); left out rather than laid over another"""
        if not v.has(x, y):
            return None
        d = off
        tries = tries or [
            (0, 0),
            (0, d),
            (0, -d),
            (d + 2, 0),
            (-d - 2, 0),
            (d, d),
            (-d, -d),
            (d, -d),
            (-d, d),
            (0, 2 * d),
            (0, -2 * d),
            (2 * d + 3, 0),
            (-2 * d - 3, 0),
        ]
        return v.words.put(*v.P(x, y), t, BODY, tries=tries, force=force, c=c)

    def grid(v):
        """The axes, their bubbles and the chains of dimensions between them"""
        s = v.s
        top, left = v.oy + v.h, v.ox
        ys = [(n, y) for n, y in GRID_Y.items() if v.ys[0] + 0.1 < y < v.ys[1] - 0.1]
        xs = [(n, x) for n, x in GRID_X.items() if v.xs[0] + 0.1 < x < v.xs[1] - 0.1]
        for n, y in ys:
            px = v.P(v.xs[0], y)[0]
            s.line(px, v.oy - 2, px, top + 12, w=0.13, c=AXIS, st=(0, (9, 3, 2, 3)))
            bubble(s, px, top + 15.5, n)
        for n, x in xs:
            py = v.P(x, v.ys[0])[1]
            s.line(left - 12, py, v.ox + v.w + 2, py, w=0.13, c=AXIS, st=(0, (9, 3, 2, 3)))
            bubble(s, left - 15.5, py, n)
        if len(ys) > 1:
            chain(s, top + 6, [v.P(v.xs[0], y)[0] for _, y in ys], [y for _, y in ys])
        if len(xs) > 1:
            chain(s, left - 6, [v.P(x, v.ys[0])[1] for _, x in xs], [x for _, x in xs], axis="y", side=-1)
        v.words.boxes += [v.words.extent(t) for t in s.ax.texts[s.fixed[0] :]]


def bubble(s, x, y, t, r=3.6):
    s.circ(x, y, r, fill="white", w=0.3, c=AXIS)
    s.text(x, y, t, 3.2, ha="center", c=AXIS, bold=True, bg=True)


# ---- elevations and sections
class Elev:
    """(u, z) of the model on the paper at 1:scale, the lower left of the window at (ox, oy)"""

    def __init__(v, s, ox, oy, scale, u0, u1, z0, z1):
        v.s, v.ox, v.oy, v.k, v.u0, v.u1, v.z0, v.z1 = s, ox, oy, 1000 / scale, u0, u1, z0, z1
        v.w, v.h = (u1 - u0) * v.k, (z1 - z0) * v.k
        v.window = box(u0, z0, u1, z1)

    def P(v, u, z):
        return v.ox + (u - v.u0) * v.k, v.oy + (z - v.z0) * v.k

    def shape(v, g, fill=None, w=0.18, c=INK):
        if g is None or g.is_empty:
            return
        g = g.intersection(v.window)
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > 1e-6:
                v.s.poly([v.P(*p) for p in list(q.exterior.coords)[:-1]], fill=fill, w=w, c=c)

    def line(v, pts, w=0.25, c=INK):
        g = LineString(pts).intersection(v.window)
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "LineString" and not q.is_empty:
                v.s.pl([v.P(*p) for p in q.coords], w=w, c=c)

    def cut(v, m, ax, pos, fills=None, names=None, w=0.1):
        fills = fills or FILLS
        out = []
        for p in m.parts:
            t = p["tag"][:2]
            if t not in fills or "Seams" in p["name"]:
                continue
            g = cut(p, ax, pos)
            if g is not None and g.intersects(v.window):
                v.shape(g, fill=fills[t], w=w)
                out.append((p, g))
        return out

    def level(v, z, name, x=None):
        x = v.ox + v.w + 2 if x is None else x
        y = v.P(v.u0, z)[1]
        v.s.line(x, y, x + 5, y, w=0.2)
        v.s.text(x + 6, y, f"{name} {z:+.2f}")


FILLS = {"01": SOIL, "02": "#e8e0d0", "03": MASON, "06": "#d9a48f", "12": "#9a9a9a", "13": STEEL, "14": WOOD}


def legs(bar):
    """The straight lengths of a bar in mm, to 10"""
    pts = bar["pts"] + (bar["pts"][:1] if bar["closed"] else [])
    out = [float(np.linalg.norm(np.subtract(q, p))) for p, q in zip(pts, pts[1:])]
    merged, last = [], None
    for (p, q), L in zip(zip(pts, pts[1:]), out):
        u = np.subtract(q, p) / max(L, 1e-9)
        if last is not None and float(u @ last) > 0.9995:
            merged[-1] += L
        else:
            merged.append(L)
        last = u
    return [round(L * 100) * 10 for L in merged]


def mark_of(rows):
    """(kind, d, steel, length) -> the mark of the bar list"""
    return {(r["kind"], r["d"], r["steel"], r["length"]): r["mark"] for r in rows}


def key_of(b):
    import math

    return (b["kind"], b["d"], b["steel"], math.ceil(b["cut"] * 20 - 1e-6) / 20)


def marks_text(bars, mk):
    """B001-B003, B010: the marks of these bars"""
    got = collections.Counter(mk[key_of(b)] for b in bars)
    nums = sorted(int(k[1:]) for k in got)
    runs = []
    for n in nums:
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(f"B{a:03d}" if a == b else f"B{a:03d}-B{b:03d}" for a, b in runs)


_ = (P, BROWN, GREEN, RED, BLUE)
