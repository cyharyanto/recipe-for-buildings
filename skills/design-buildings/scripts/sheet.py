"""Engineering drawings on A3 sheets, as vector PDF, and the test that nothing on them collides.

A Sheet has a border, a title block and helpers for lines, text, tables and notes, in millimetres of paper. A View puts metres of a building on
it at a scale. layout_faults() finds what stands outside the margins, labels that cover each other, and lines that run through a label. It
works on what was drawn, so it also finds what nobody thought of.
"""

import numpy as np
import matplotlib

matplotlib.use("pdf")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Circle
from shapely.geometry import LineString

plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "figure.max_open_warning": 0})
INK, GREY, RED, BLUE, GREEN, FILL, BROWN = "#111111", "#888888", "#c0281c", "#1f5fa8", "#2c7a3f", "#dcdcdc", "#9a6a3a"
SHEETS = []
# What stands in every title block. A project fills it in, in its own language, before it makes the first sheet.
BLOCK = dict(
    project="PROJECT",
    about="",
    note="",
    mark="DRAFT FOR REVIEW",
    limit="NOT FOR CONSTRUCTION",
    checked="Not checked by an engineer",
    scale="Scale (A3)",
    revision="Revision",
    number="Drawing",
    rev="A",
    date="",
)


class Sheet:
    def __init__(s, no, title, scale):
        s.no, s.title, s.scale = no, title, scale
        s.fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
        s.ax = s.fig.add_axes([0, 0, 1, 1])
        s.ax.set_xlim(0, 420)
        s.ax.set_ylim(0, 297)
        s.ax.axis("off")
        SHEETS.append(s)
        s.rect(8, 8, 404, 281, w=0.7)
        s.line(8, 28, 412, 28, w=0.5)
        for x in (150, 262, 312, 342, 372):
            s.line(x, 8, x, 28, w=0.3)
        B = BLOCK
        s.text(11, 21.5, B["project"], 4, bold=True)
        s.text(11, 15.5, B["about"], 2.7)
        s.text(11, 10.8, B["note"], 2.2, c=GREY)
        s.text(153, 21.5, title, 3.6, bold=True, wrap=46)
        s.text(265, 22, B["mark"], 2.7, c=RED, bold=True)
        s.text(265, 17.2, B["limit"], 2.4, c=RED, bold=True)
        s.text(265, 11.5, B["checked"], 2.3, c=RED)
        for x, a, b, h in ((315, B["scale"], scale, 2.9), (345, B["revision"], f"{B['rev']}  {B['date']}", 2.5), (375, B["number"], no, 5.5)):
            s.text(x, 23.5, a, 2.2, c=GREY)
            s.text(x, 14.5, b, h, bold=True)
        s.fixed = len(s.ax.texts), len(s.ax.lines), len(s.ax.patches)

    def line(s, x0, y0, x1, y1, w=0.25, c=INK, st="-"):
        s.ax.plot([x0, x1], [y0, y1], lw=w * 2.835, color=c, ls=st, solid_capstyle="butt")

    def pl(s, pts, w=0.25, c=INK, st="-", close=False):
        p = list(pts) + ([pts[0]] if close else [])
        s.ax.plot([q[0] for q in p], [q[1] for q in p], lw=w * 2.835, color=c, ls=st, solid_joinstyle="round")

    def poly(s, pts, fill=None, w=0.25, c=INK, hatch=None):
        s.ax.add_patch(MP(pts, closed=True, fc=fill or "none", ec=c, lw=w * 2.835, hatch=hatch))

    def rect(s, x, y, a, b, fill=None, w=0.25, c=INK, hatch=None):
        s.poly([(x, y), (x + a, y), (x + a, y + b), (x, y + b)], fill, w, c, hatch)

    def circ(s, x, y, r, fill=None, w=0.25, c=INK):
        s.ax.add_patch(Circle((x, y), r, fc=fill or "none", ec=c, lw=w * 2.835))

    def text(s, x, y, t, h=2.5, ha="left", va="center_baseline", rot=0, c=INK, bold=False, wrap=None, bg=False):
        if wrap:
            import textwrap

            t = "\n".join(textwrap.wrap(t, wrap))
        s.ax.text(
            x,
            y,
            t,
            fontsize=h * 2.45,
            ha=ha,
            va=va,
            rotation=rot,
            color=c,
            fontweight="bold" if bold else "normal",
            linespacing=1.25,
            bbox=dict(fc="white", ec="none", pad=0.6) if bg else None,
        )

    def head(s, x, y, t, sub=""):
        s.text(x, y, t, 3.6, bold=True)
        s.line(x, y - 3, x + max(40, len(t) * 2.7), y - 3, w=0.4)
        if sub:
            s.text(x, y - 5.6, sub, 2.3, c=GREY)

    def table(s, x, y, cols, rows, h=4.6, size=2.2, colour=None):
        """cols: [(title, width)]; returns the y below the table."""
        W = sum(w for _, w in cols)
        s.rect(x, y - h, W, h, fill="#1f3a4d", w=0.2)
        cx = x
        for t, w in cols:
            s.text(cx + 1, y - h / 2, t, size, c="white", bold=True)
            cx += w
        for k, r in enumerate(rows):
            yy = y - h * (k + 2)
            cx = x
            for (t, w), v in zip(cols, r):
                col = colour(t, v) if colour else INK
                s.text(cx + 1, yy + h / 2, str(v), size, c=col or INK)
                cx += w
            s.line(x, yy, x + W, yy, w=0.12, c=GREY)
        return y - h * (len(rows) + 1)

    def notes(s, x, y, lines, size=2.5, wrap=100, gap=None):
        """wrap = width in mm"""
        import textwrap

        gap, wrap = size * 1.75, int((wrap - 5) / (size * 0.49))
        for n, t in enumerate(lines, 1):
            for j, q in enumerate(textwrap.wrap(t, wrap)):
                if j == 0:
                    s.text(x, y, f"{n}.", size)
                s.text(x + 5, y, q, size)
                y -= gap
        return y


def layout_faults(s, pad=4):
    """Drawing content must stay `pad` mm inside the border and above the title block; labels must not cover each other."""
    rn = s.fig.canvas.get_renderer() if hasattr(s.fig.canvas, "get_renderer") else None
    if rn is None:
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        rn = FigureCanvasAgg(s.fig).get_renderer()
    inv = s.ax.transData.inverted()
    out = []
    T = []
    a, b, c = s.fixed
    lim = (8 + pad, 412 - pad, 28 + pad - 1, 289 - pad)

    def inside(x0, y0, x1, y1):
        return x0 >= lim[0] - 0.01 and x1 <= lim[1] + 0.01 and y0 >= lim[2] - 0.01 and y1 <= lim[3] + 0.01

    for k, t in enumerate(s.ax.texts):
        if not t.get_text().strip():
            continue
        (x0, y0), (x1, y1) = inv.transform(t.get_window_extent(rn).get_points())
        T.append((x0, y0, x1, y1, t.get_text()))
        if k >= a and not inside(x0, y0, x1, y1):
            out.append(f"{s.no} text outside: {t.get_text()[:40]!r} {x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}")
        if k < a and (x1 > 411 or x0 < 9):
            out.append(f"{s.no} title block: {t.get_text()[:40]!r}")
    for l in s.ax.lines[b:]:
        d = np.array(l.get_xydata())
        if not inside(d[:, 0].min(), d[:, 1].min(), d[:, 0].max(), d[:, 1].max()):
            out.append(f"{s.no} line outside: {d.min(0).round()} {d.max(0).round()}")
    for p in s.ax.patches[c:]:
        d = p.get_path().transformed(p.get_patch_transform()).vertices
        if not inside(d[:, 0].min(), d[:, 1].min(), d[:, 0].max(), d[:, 1].max()):
            out.append(f"{s.no} shape outside: {d.min(0).round()} {d.max(0).round()}")
    # nothing drawn may run through a label, unless the label has its own white ground that covers the line
    from shapely.geometry import box as sb

    labels = [
        (sb(x0 + 0.25, y0 + 0.25, x1 - 0.25, y1 - 0.25), t.get_text())
        for t in s.ax.texts[a:]
        if t.get_text().strip() and t.get_bbox_patch() is None
        for (x0, y0), (x1, y1) in [inv.transform(t.get_window_extent(rn).get_points())]
        if x1 - x0 > 0.6 and y1 - y0 > 0.6
    ]
    from shapely.strtree import STRtree

    tree = STRtree([q for q, _ in labels])
    strokes = [("line", LineString(l.get_xydata())) for l in s.ax.lines[b:] if len(l.get_xydata()) > 1]
    for p in s.ax.patches[c:]:
        if p.get_linewidth() < 0.06:
            continue
        d = p.get_path().to_polygons(p.get_patch_transform()) if hasattr(p.get_path(), "to_polygons") else []
        strokes += [("edge", LineString(q)) for q in d if len(q) > 1]
    hit = {}
    for k, g in strokes:
        for i in tree.query(g):
            L = g.intersection(labels[i][0]).length
            if L > 0.15:
                hit.setdefault((int(i), k), []).append(L)
    for (i, k), L in hit.items():
        out.append(f"{s.no} {k} through label: {labels[i][1][:44]!r} x{len(L)} at {labels[i][0].centroid.x:.0f},{labels[i][0].centroid.y:.0f}")
    for i, p in enumerate(T):
        for q in T[i + 1 :]:
            if min(p[2], q[2]) - max(p[0], q[0]) > 0.1 and min(p[3], q[3]) - max(p[1], q[1]) > 0.1:
                out.append(f"{s.no} labels overlap: {p[4][:32]!r} / {q[4][:32]!r}")
    return out


class View:
    def __init__(v, s, ox, oy, scale, u0=0, v0=0, flip=False):
        v.s, v.ox, v.oy, v.k, v.u0, v.v0 = s, ox, oy, 1000 / scale, u0, v0

    def P(v, u, w):
        return v.ox + (u - v.u0) * v.k, v.oy + (w - v.v0) * v.k

    def line(v, a, b, **k):
        v.s.line(*v.P(*a), *v.P(*b), **k)

    def pl(v, pts, **k):
        v.s.pl([v.P(*p) for p in pts], **k)

    def rect(v, u0, u1, w0, w1, **k):
        v.s.poly([v.P(u0, w0), v.P(u1, w0), v.P(u1, w1), v.P(u0, w1)], **k)

    def shape(v, g, **k):
        for q in g.geoms if hasattr(g, "geoms") else [g]:
            if q.geom_type != "Polygon" or q.is_empty:
                continue
            v.s.poly([v.P(*p) for p in q.exterior.coords[:-1]], **k)
            for h in q.interiors:
                v.s.poly([v.P(*p) for p in h.coords[:-1]], **{**k, "fill": "white"})

    def text(v, u, w, t, h=2.4, **k):
        v.s.text(*v.P(u, w), t, h, **k)

    def dim(v, pts, at, axis="u", size=2.1, off=0):
        """Chain dimension through model coordinates pts, on paper line `at` (mm) outside the view."""
        s = v.s
        pts = sorted(pts)
        q = [v.P(p, 0)[0] if axis == "u" else v.P(0, p)[1] for p in pts]
        L = (lambda a, b: s.line(a, at, b, at, w=0.15)) if axis == "u" else (lambda a, b: s.line(at, a, at, b, w=0.15))
        L(q[0] - 1.5, q[-1] + 1.5)
        for a in q:
            (s.line(a - 0.9, at - 0.9, a + 0.9, at + 0.9, w=0.3) if axis == "u" else s.line(at - 0.9, a - 0.9, at + 0.9, a + 0.9, w=0.3))
        for i in range(len(q) - 1):
            t = f"{(pts[i + 1] - pts[i]) * 1000:.0f}"
            m = (q[i] + q[i + 1]) / 2
            w = len(t) * size * 0.62 + 2.2  # room the figure needs between two ticks
            up, ha = 1.9, "center"
            if q[i + 1] - q[i] < w:  # too tight: an end figure goes outside the chain, an inner one above it
                if i == 0:
                    m, ha = q[0] - 1.6, "right"
                elif i == len(q) - 2:
                    m, ha = q[-1] + 1.6, "left"
                else:
                    up = 4.4
            s.text(m, at + up, t, size, ha=ha) if axis == "u" else s.text(at - up, m, t, size, ha=ha, rot=90)

    def grid(v, us, ws, u_rng, w_rng, r=3.2):
        for n, u in us.items():
            a, b = v.P(u, w_rng[0]), v.P(u, w_rng[1])
            v.s.line(*a, *b, w=0.12, c=RED, st=(0, (12, 3, 2, 3)))
            v.s.circ(b[0], b[1] + r, r, "white")
            v.s.text(b[0], b[1] + r, n, 3, ha="center", bold=True)
        for n, w in ws.items():
            a, b = v.P(u_rng[0], w), v.P(u_rng[1], w)
            v.s.line(*a, *b, w=0.12, c=RED, st=(0, (12, 3, 2, 3)))
            v.s.circ(b[0] + r, b[1], r, "white")
            v.s.text(b[0] + r, b[1], n, 3, ha="center", bold=True)
