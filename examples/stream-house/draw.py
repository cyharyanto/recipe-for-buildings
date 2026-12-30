#!/usr/bin/env python3
"""The drawings of the stream house, and the means to draw them.   python3 draw.py FOLDER OUT.pdf [PHOTO]

FOLDER holds what the programs wrote for the design that is drawn: adults.json, family.json, work.json (house.py), routes.json and walk.txt
(walk.py). What is missing there is made now. Every line of a plan, an elevation or a section is cut out of, or seen on, the solids of the
finished model, so that a sheet cannot show another house. Numbers come from plan.py or from a program that ran on that model.

make(model, results) in sheets_arch.py and sheets_garden.py add the sheets; index() writes the list of sheets after all of them exist, so call
it last when other trades are bound in. results: FOLDER, or a dict with "folder" (and "photo").

A plan or a view is a picture of the model at 500 dots an inch with hidden lines removed; cut faces, dimensions and words lie on it as vectors.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import textwrap

import numpy as np
import read_model
import sheet
import shapely
from shapely.geometry import Polygon, box
from sheet import BLUE, GREY, INK, RED, Sheet  # noqa: F401  BLUE and RED are passed on to the sheet modules

HERE = pathlib.Path(__file__).resolve().parent
DPI = 500
PHOTO = HERE / "result/pictures/cover.jpg"  # none: the cover goes without
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
neg = lambda a: tuple(-q for q in a)
SERVICES = ("20", "21", "22", "23", "24", "25", "26", "30", "31", "32", "33", "34")


# No text on a sheet is smaller than this (the h of Sheet.text): 2.5 mm letters on the printed A3, read on paper and on a phone
BODY = 2.9


def block():
    """The title block, the same on every sheet of this set"""
    sheet.BLOCK.update(
        project="The stream house",
        about="A family home for several generations, drawn for Cairns first",
        note="Metres and millimetres. Levels in metres above the street. Ground levels are assumed: no survey yet",
        mark="DRAFT, NOT FINISHED",
        limit="NOT FOR CONSTRUCTION",
        checked="Not checked by engineer, certifier",
        rev="4",
        date="30-12-2026",
    )


block()


# ---- what there is to draw
class Home:
    """One model: its solids, and its triangles side by side"""

    def __init__(s, data, folder):
        s.data, s.folder = data, folder
        s.solids = read_model.from_data(data).solids
        parts = data["parts"]
        s.name = [p["name"] for p in parts]
        s.tag = [p["tag"][:2] for p in parts]
        s.mat = [p["material"] for p in parts]
        s.inst = [p.get("inst") for p in parts]
        s.lo = np.array([q.lo for q in s.solids])
        s.hi = np.array([q.hi for q in s.solids])
        s.tris = [q.mesh.triangles for q in s.solids]

    def pick(s, without=(), names=(), keep=None, box_=None):
        """Numbers of the solids, without the layers `without` and the names that begin with `names`; box_: x0, x1, y0, y1, z0, z1 that they reach"""
        out = []
        for i in range(len(s.solids)):
            if s.tag[i] in without or s.name[i].startswith(tuple(names)) if names else s.tag[i] in without:
                continue
            if keep and not keep(i):
                continue
            if box_ and any(s.hi[i][k] < box_[2 * k] or s.lo[i][k] > box_[2 * k + 1] for k in range(3)):
                continue
            out.append(i)
        return out


def load(results, use="adults"):
    folder = pathlib.Path(results["folder"] if isinstance(results, dict) else results)
    file = folder / f"{use}.json"
    # a model older than what builds it could show another house than plan.py: build it anew
    built = [HERE / n for n in ("plan.py", "house.py", "joinery.py", "finish.py", "planting.py", "places.py", "wet.py", "dry.py")]
    built += list((HERE / "structure").glob("*.py"))
    newest = max(p.stat().st_mtime for p in built if p.exists())
    if not file.exists() or file.stat().st_mtime < newest:
        run("house.py", file, use)
    return Home(json.loads(file.read_text(encoding="ascii")), folder)


FOUND = []  # what a program found that the sheets now show. The set is drawn, and ends as one with faults


def run(program, *args, out=None):
    """One of the programs of this house, on this house. Its failure stops the drawings. A check that ran to its end and found something has not
    failed: its numbers are true, and what it found is told"""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(HERE.parents[1] / "skills/design-buildings/scripts"), str(HERE)]))
    got = subprocess.run([sys.executable, str(HERE / program), *map(str, args)], env=env, capture_output=True, text=True)
    last = (got.stdout.strip().splitlines() or [""])[-1]
    if got.returncode and last.startswith("=> "):
        FOUND.append(f"{program}: {last[3:]}")
    elif got.returncode:
        raise SystemExit(f"draw.py: {program} failed; the sheets cannot show its numbers.\n{got.stderr[-2000:]}")
    if out:
        pathlib.Path(out).write_text(got.stdout, encoding="utf-8")
    return got.stdout


def folder_of(results):
    if results is None:
        results = tempfile.mkdtemp()
    return pathlib.Path(results["folder"] if isinstance(results, dict) else results)


# ---- seeing: a picture with hidden lines removed
def colour_of(home, i, pale):
    c = np.array(home.data["materials"][home.mat[i]][:3], float) / 255
    return 1 - (1 - c) * (1 - pale)


def raster(home, ids, U, V, D, window, scale, near=None, far=-1e9, pale=0.45, tint=None, lines=True):
    """An image of the solids `ids` seen along -D, over window = (u0, u1, v0, v1) of model metres. near: a depth, or a function of the pixel
    coordinates (u, v arrays) that gives the depth beyond which nothing is seen: a cut. tint: {number of a solid: rgb 0..1}"""
    u0, u1, v0, v1 = window
    ppm = 1000 / scale / 25.4 * DPI  # pixels for a metre
    W, H = max(1, int(round((u1 - u0) * ppm))), max(1, int(round((v1 - v0) * ppm)))
    zbuf = np.full((H, W), -1e9, np.float32)
    nbuf = np.zeros((H, W), np.int16)
    mbuf = np.zeros((H, W), np.int16)
    img = np.full((H, W, 3), 255, np.uint8)
    if callable(near):
        uu, vv = np.meshgrid(u0 + (np.arange(W) + 0.5) / ppm, v1 - (np.arange(H) + 0.5) / ppm)
        limit = near(uu, vv).astype(np.float32)
    else:
        limit = np.full((1, 1), 1e9 if near is None else near, np.float32)
    top = float(limit.max())
    U, V, D = (np.array(q, float) for q in (U, V, D))
    mats = {m: k + 1 for k, m in enumerate(home.data["materials"])}
    for i in ids:
        T = home.tris[i]
        if not len(T):
            continue
        pu, pv, pd = (T @ U - u0) * ppm - 0.5, (v1 - T @ V) * ppm - 0.5, T @ D
        x0 = np.maximum(np.ceil(pu.min(1)).astype(int), 0)
        x1 = np.minimum(np.floor(pu.max(1)).astype(int), W - 1)
        y0 = np.maximum(np.ceil(pv.min(1)).astype(int), 0)
        y1 = np.minimum(np.floor(pv.max(1)).astype(int), H - 1)
        area = (pu[:, 1] - pu[:, 0]) * (pv[:, 2] - pv[:, 0]) - (pu[:, 2] - pu[:, 0]) * (pv[:, 1] - pv[:, 0])
        good = (x1 >= x0) & (y1 >= y0) & (np.abs(area) > 1e-3) & (pd.max(1) > far) & (pd.min(1) <= top)
        if not good.any():
            continue
        base = colour_of(home, i, pale) if not tint or i not in tint else np.array(tint[i])
        m = mats[home.mat[i]]
        cr = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        cr /= np.maximum(np.linalg.norm(cr, axis=1), 1e-12)[:, None]
        for t in np.nonzero(good)[0]:
            a, b, c, d, e, f = x0[t], x1[t] + 1, y0[t], y1[t] + 1, area[t], cr[t]
            gx = np.arange(a, b)
            gy = np.arange(c, d)[:, None]
            X_, Y_ = pu[t], pv[t]
            w0 = ((X_[1] - gx) * (Y_[2] - gy) - (X_[2] - gx) * (Y_[1] - gy)) / e
            w1 = ((X_[2] - gx) * (Y_[0] - gy) - (X_[0] - gx) * (Y_[2] - gy)) / e
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not inside.any():
                continue
            depth = (w0 * pd[t, 0] + w1 * pd[t, 1] + w2 * pd[t, 2]).astype(np.float32)
            z = zbuf[c:d, a:b]
            lim = limit if limit.size == 1 else limit[c:d, a:b]
            win = inside & (depth > z + 1e-4) & (depth <= lim) & (depth > far)
            if not win.any():
                continue
            z[win] = depth[win]
            facing = abs(float(f @ D))
            shade = 0.84 + 0.16 * facing
            img[c:d, a:b][win] = (np.clip(base * shade, 0, 1) * 255).astype(np.uint8)
            q = np.round(f * np.sign(f @ D or 1) * 3).astype(int)
            nbuf[c:d, a:b][win] = (q[0] + 3) * 49 + (q[1] + 3) * 7 + q[2] + 3 + 1
            mbuf[c:d, a:b][win] = m
    if lines:
        edge = np.zeros((H, W), bool)
        heavy = np.zeros((H, W), bool)
        for ax in (0, 1):
            s0 = [slice(None), slice(None)]
            s1 = [slice(None), slice(None)]
            s0[ax], s1[ax] = slice(None, -1), slice(1, None)
            s0, s1 = tuple(s0), tuple(s1)
            dz = np.abs(zbuf[s1] - zbuf[s0])
            step = np.maximum(3.0 / ppm * 2.2, 0.012)
            edge[s0] |= (mbuf[s1] != mbuf[s0]) | (nbuf[s1] != nbuf[s0]) | (dz > step)
            heavy[s0] |= dz > 0.35
        thick = edge.copy()
        thick[1:] |= edge[:-1]
        thick[:, 1:] |= edge[:, :-1]
        for k in (1, 2):
            thick[k:] |= heavy[:-k]
            thick[:, k:] |= heavy[:, :-k]
        img[thick] = (img[thick] * 0.22).astype(np.uint8)
    return img


class Draw(sheet.View):
    """A part of a sheet that shows the model: its lower left corner at (ox, oy) mm, at 1:scale, seen along -D"""

    def __init__(s, sh, home, ox, oy, scale, window, U=X, V=Z, D=neg(Y)):
        super().__init__(sh, ox, oy, scale, window[0], window[2])
        s.home, s.scale, s.window = home, scale, window
        s.U, s.V, s.D = (np.array(q, float) for q in (U, V, D))
        s.w, s.h = (window[1] - window[0]) * s.k, (window[3] - window[2]) * s.k

    def see(s, ids, **kw):
        u0, u1, v0, v1 = s.window
        img = raster(s.home, ids, s.U, s.V, s.D, s.window, s.scale, **kw)
        ax = s.s.ax
        ax.imshow(img, extent=(s.ox, s.ox + s.w, s.oy, s.oy + s.h), interpolation="none", zorder=0.5)
        ax.set_xlim(0, 420)
        ax.set_ylim(0, 297)
        ax.set_aspect("auto")

    def seen(s, p):
        """Model point to paper"""
        p = np.asarray(p, float)
        return s.P(p @ s.U, p @ s.V)

    def cut(s, ids, at, clip=None):
        """[(number of solid, polygon in u, v)]: where the plane D = at goes through the solids"""
        out = []
        D = s.D
        pane = box(s.window[0], s.window[2], s.window[1], s.window[3])
        if clip is not None:
            pane = pane.intersection(clip)
        for i in ids:
            lo, hi = sorted((s.home.lo[i] @ D, s.home.hi[i] @ D))
            if not lo < at - 1e-4 < hi:
                continue
            sec = s.home.solids[i].mesh.section(plane_origin=D * (at - 1e-4), plane_normal=D)
            if sec is None:
                continue
            shape = None
            for loop in sec.discrete:
                if len(loop) < 4:
                    continue
                q = Polygon(np.c_[loop @ s.U, loop @ s.V]).buffer(0)
                shape = q if shape is None else shape.symmetric_difference(q)
            if shape is None:
                continue
            shape = shape.intersection(pane)
            for g in getattr(shape, "geoms", [shape]):
                if g.geom_type == "Polygon" and g.area > 2e-5:
                    out.append((i, g))
        return out

    def poche(s, got, style=None, w=0.18):
        for i, g in got:
            fill, hatch = (style or CUT)(s.home, i)
            s.fill(g, fill=fill, hatch=hatch, w=w)

    def fill(s, g, fill=None, hatch=None, w=0.18, c=INK):
        for q in getattr(g, "geoms", [g]):
            if q.geom_type != "Polygon" or q.is_empty:
                continue
            q = shapely.set_precision(q, 1e-4)
            if q.geom_type != "Polygon" or q.is_empty:
                continue
            path = _path(s, q)
            from matplotlib.patches import PathPatch

            if hatch:
                # the hatching is quieter than the outline of what is cut
                import matplotlib

                matplotlib.rcParams["hatch.linewidth"] = 0.35
                s.s.ax.add_patch(PathPatch(path, fc=fill or "none", ec="#8d877c", lw=0, hatch=hatch, zorder=1))
                fill = None
            s.s.ax.add_patch(PathPatch(path, fc=fill or "none", ec=c, lw=w * 2.835, zorder=1))


def _path(v, q):
    from matplotlib.path import Path

    pts, codes = [], []
    for ring in (q.exterior, *q.interiors):
        c = [v.P(*p) for p in ring.coords]
        pts += c
        codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    return Path(pts, codes)


def CUT(home, i):
    """Fill of a cut face by what it is made of"""
    m, tag = home.mat[i], home.tag[i]
    if m == "Soil":
        return "#d8c8a8", None
    if m in ("Water", "Pool water", "Falling water"):
        return "#a9d3df", None
    if m == "Glass":
        return "#8fc0e0", None
    if m in ("Rock", "Pebbles", "Granite", "Stone light", "Paving"):
        return "#9f988a", None
    if m in ("Concrete", "Floor", "Concrete pit"):
        return "#7d8084", None
    if m in ("Wall", "Stone"):
        return "#44484c", None
    if m.startswith(("Timber", "Boards", "LVL", "Floor boards")) or m in ("Cane", "Cabinet"):
        return "#b07c48", None
    if tag in ("20", "21", "22", "23", "24", "25", "26"):
        return "#5f86a8", None
    return "#3f4245", None


# ---- words and dimensions that do not lie on each other
class Words:
    """Places labels on one sheet where no other label is. Keeps the box of each label it placed"""

    def __init__(s, sh):
        s.sh, s.boxes = sh, []
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        s.rn = FigureCanvasAgg(sh.fig).get_renderer()
        s.inv = sh.ax.transData.inverted()

    def extent(s, t):
        (x0, y0), (x1, y1) = s.inv.transform(t.get_window_extent(s.rn).get_points())
        return box(x0, y0, x1, y1)

    def block(s, x0, y0, x1, y1):
        s.boxes.append(box(x0, y0, x1, y1))

    def put(s, x, y, t, h=2.0, tries=((0, 0),), force=True, **kw):
        h = max(h, BODY)
        kw.setdefault("ha", "center")
        kw.setdefault("bg", True)
        for dx, dy in tries:
            s.sh.text(x + dx, y + dy, t, h, **kw)
            last = s.sh.ax.texts[-1]
            b = s.extent(last).buffer(0.25, join_style=2)
            x0, y0, x1, y1 = b.bounds
            if x0 > 12.3 and x1 < 407.7 and y0 > 31.3 and y1 < 284.7 and not any(b.intersects(q) for q in s.boxes):
                s.boxes.append(b)
                return (x + dx, y + dy)
            last.remove()
        if force:
            s.sh.text(x, y, t, h, **kw)
            s.boxes.append(s.extent(s.sh.ax.texts[-1]))
        return None


def chain(sh, at, pts, values, axis="x", size=3.2, side=1):
    """A chain of dimensions on the line `at` of the paper. pts: paper positions along it; values: the same in model metres. A figure that
    does not fit between its ticks steps out, away from the drawing (side)"""
    size = max(size, BODY)
    order = np.argsort(pts)
    pts, values = [pts[i] for i in order], [values[i] for i in order]
    h = axis == "x"
    line = lambda a, b, c, d, w: sh.line(a, b, c, d, w=w) if h else sh.line(b, a, d, c, w=w)
    line(pts[0] - 1.2, at, pts[-1] + 1.2, at, 0.13)
    for p in pts:
        line(p - 0.7, at - 0.7, p + 0.7, at + 0.7, 0.3)
        line(p, at - 1.3, p, at + 1.3, 0.13)
    level = 0
    for a, b, va, vb in zip(pts, pts[1:], values, values[1:]):
        t = f"{abs(vb - va) * 1000:.0f}"
        need = len(t) * size * 0.66 + 1.2
        if b - a >= need:
            level, m = 0, (a + b) / 2
        else:
            level = (level + 1) % 3 if level else 1
            m = (a + b) / 2
        off = side * (1.3 + size * 0.7 + level * (size + 0.9))
        x, y = (m, at + off) if h else (at + off, m)
        sh.text(x, y, t, size, ha="center", rot=0 if h else 90, bg=level > 0)


def wrap_table(sh, x, y, cols, rows, size=2.1, pad=1.0, fills=None):
    """A table whose cells wrap. cols: [(title, width mm)]. Returns the y below it"""
    size = max(size, BODY)
    W = sum(w for _, w in cols)
    lh = size * 1.45
    sh.rect(x, y - lh - 1.6, W, lh + 1.6, fill="#2f3d42", w=0.1)
    cx = x
    for t, w in cols:
        sh.text(cx + pad, y - (lh + 1.6) / 2, t, size, c="white", bold=True)
        cx += w
    y -= lh + 1.6
    for r in rows:
        cells = [textwrap.wrap(str(v), max(4, int((w - 2 * pad) / (size * 0.56)))) or [""] for v, (_, w) in zip(r, cols)]
        high = max(len(c) for c in cells) * lh + 1.2
        cx = x
        for c, (_, w) in zip(cells, cols):
            for j, line in enumerate(c):
                sh.text(cx + pad, y - 0.6 - lh * (j + 0.5), line, size)
            cx += w
        y -= high
        sh.line(x, y, x + W, y, w=0.1, c=GREY)
    return y


def table_pages(rows, cols, size, height, pad=1.0):
    """The rows cut into pieces that wrap_table can set in a table of that height (mm), head included"""
    size = max(size, BODY)
    lh = size * 1.45
    pages, page, used = [], [], lh + 1.6
    for r in rows:
        lines = max(len(textwrap.wrap(str(v), max(4, int((w - 2 * pad) / (size * 0.56)))) or [""]) for v, (_, w) in zip(r, cols))
        if page and used + lines * lh + 1.2 > height:
            pages.append(page)
            page, used = [], lh + 1.6
        page.append(r)
        used += lines * lh + 1.2
    return pages + [page]


def paragraph(sh, x, y, t, width, size=2.3, c=INK, gap=1.5):
    size = max(size, BODY)
    for line in textwrap.wrap(t, max(10, int(width / (size * 0.52)))):
        sh.text(x, y, line, size, c=c)
        y -= size * 1.55
    return y - gap


def notes(sh, x, y, lines, width, size=2.3):
    size = max(size, BODY)
    for n, t in enumerate(lines, 1):
        sh.text(x, y, f"{n}.", size)
        y = paragraph(sh, x + 5, y, t, width - 5, size, gap=1.0)
    return y


def title(sh, x, y, t, sub=""):
    sh.text(x, y, t, 3.4, bold=True)
    if sub:
        sh.text(x, y - 5.0, sub, 2.1, c="#555555")


INDEX = {}


def new(no, name, scale, who=""):
    """A new sheet of this set"""
    block()
    sh = Sheet(no, name, scale)
    # the floor of the text size holds for every text of the sheet, the title block of sheet.py too
    small = sh.text
    sh.text = lambda x, y, t, h=BODY, *a, **kw: small(x, y, t, max(h, BODY), *a, **kw)
    for t in sh.ax.texts:
        t.set_fontsize(max(t.get_fontsize(), BODY * 2.45))
    INDEX[no] = who
    return sh


def index():
    """The list of sheets, on the sheet G-01, from every sheet that was made"""
    listed = [q for q in sheet.SHEETS]
    sh = next(q for q in listed if q.no == "G-01")
    rows = [(q.no, q.title, q.scale) for q in listed]
    if before := os.environ.get("FIRST_PAGES"):
        (no, called), *walk = json.loads(pathlib.Path(before).read_text(encoding="utf-8"))
        rows[:0] = [(no, called, "-"), ("P", f"A walk through the home in pictures: {walk[0][0]} to {walk[-1][0]}", "-")]
    if trades := os.environ.get("SHEETS_OF_THE_TRADES"):  # bind.py: the sheets of the trades follow in the same book
        for called, numbers in json.loads(pathlib.Path(trades).read_text(encoding="utf-8")):
            letters = list(dict.fromkeys(no.split("-")[0] for no in numbers))
            ranges = [[no for no in numbers if no.split("-")[0] == q] for q in letters]
            rows.append((" ".join(letters), f"{called}: " + ", ".join(f"{q[0]} to {q[-1]}" for q in ranges), "-"))
    half = (len(rows) + 1) // 2
    cols = [("Sheet", 20), ("Shows", 144), ("Scale", 28)]
    size = 3.0
    wrap_table(sh, 14, 279, cols, rows[:half], size=size)
    if rows[half:]:
        wrap_table(sh, 214, 279, cols, rows[half:], size=size)


def bind(out):
    order = {"G": 0, "A": 1, "D": 2, "L": 3, "W": 4, "R": 5}
    sheets = sorted(sheet.SHEETS, key=lambda q: (order.get(q.no.split("-")[0], 9), q.no))
    sheet.SHEETS[:] = sheets
    index()
    faults = [f for q in sheets for f in sheet.layout_faults(q)] + FOUND
    print(*faults[:40], f"=> {len(sheets)} sheets, {len(faults)} faults", sep="\n")
    from matplotlib.backends.backend_pdf import PdfPages

    with PdfPages(out) as pdf:
        for q in sheets:
            pdf.savefig(q.fig, dpi=DPI)
    return len(faults)


if __name__ == "__main__":
    sys.modules["draw"] = sys.modules["__main__"]  # the sheet modules say "import draw", and shall meet this one
    import sheets_arch
    import sheets_garden

    folder = pathlib.Path(sys.argv[1])
    results = dict(folder=str(folder), photo=sys.argv[3] if len(sys.argv) > 3 else str(PHOTO))
    model = None  # loaded by the modules, and built anew where a source is younger
    sheets_arch.make(model, results)
    sheets_garden.make(model, results)
    sys.exit(bool(bind(sys.argv[2])))
