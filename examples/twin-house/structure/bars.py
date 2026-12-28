"""Every concrete part and every bar of the left unit, in metres. Drawings, bar schedule, quantities and the SketchUp model
all read this list, so they cannot disagree. Sizes and spacings come from concrete.py; nothing is typed twice.

Datum 0.00 = plot ground at the carport. Bars are centre lines. Cut length = centre line + hook tails, no bend deduction.
"""

import math
import numpy as np
from shapely.geometry import LineString, Polygon, box as sbox
import frame as fr, concrete as rc

G = fr.P["GAP"]
X, YR = fr.xgrid(), fr.YR
SLOOF_TOP, SLAB_TOP, ROOF_TOP = 0.05, 3.15 + fr.RISE, 5.97 + fr.RISE
FT, FB = -0.60, -0.90  # footing top and bottom
C, HB = 0.04, 0.010  # cover to hoops, hoop bar
W = {"beam": rc.FAM["B"]["b"] / 1e3, "BA": rc.FAM["A"]["b"] / 1e3}
AXB = dict(X)  # beams centred on columns: only then do their bars pass between the column bars
VOID = (AXB["A"] + 0.125, AXB["B"] - 0.125, fr.YS + 0.1, YR[3] - 0.125)
HOLES = {  # openings in the upper slab: name -> x0, x1, y0, y1. Pipes and shafts go through these and nowhere else.
    "vent shaft": (0.36, 0.66, 8.39, 8.69),
    "bath stack": (5.30, 5.60, 5.30, 5.60),
    "rear downpipe": (0.43, 0.57, 12.50, 12.64),
    "carport downpipe": (3.05, 3.16, 4.16, 4.28),
    "AC1 line up": (4.06, 4.14, 4.86, 4.94),
    "AC2 line down": (3.05, 3.13, 3.96, 4.04),
    "AC2 line up": (4.93, 5.01, 4.86, 4.94),
    "upper toilet": (5.40, 5.54, 6.13, 6.27),
    "upper floor drain": (4.36, 4.46, 5.51, 5.61),
    "upper basin": (4.66, 4.74, 6.94, 7.02),
    "upper water": (4.97, 5.03, 7.07, 7.13),
    "AC drain left": (2.59, 2.65, 12.51, 12.57),
    "AC drain right": (5.55, 5.61, 12.51, 12.57),
    "back gully": (0.45, 0.55, 13.70, 13.80),
    "back gully 2": (5.40, 5.50, 13.70, 13.80),
    "front gully": (3.25, 3.35, 3.70, 3.80),
}
SLAB_POLY = Polygon([(G, 2.5), (3.075, 2.5), (3.075, fr.YF), (6 - G, fr.YF), (6 - G, fr.YB), (G, fr.YB)]).difference(sbox(VOID[0], VOID[2], VOID[1], VOID[3]))
for _h in HOLES.values():
    SLAB_POLY = SLAB_POLY.difference(sbox(_h[0], _h[2], _h[1], _h[3]))
LAP = (1.00, 1.85)  # column lap, inside the middle half of the ground storey
tail = lambda d: 15.5 * d  # 90 degree hook on the centre line: 12 d straight + bend radius 3.5 d
BACK, LEG = lambda d: 7 * d, lambda d: 7.5 * d  # 180 degree hook: 7 d across, 4 d straight + 3.5 d down

bars, solids = [], []


def bar(kind, member, d, pts, closed=False, extra=0.0, label=""):
    pts = [tuple(round(float(v), 4) for v in p) for p in pts]
    L = sum(math.dist(a, b) for a, b in zip(pts, pts[1:] + (pts[:1] if closed else [])))
    bars.append(dict(kind=kind, member=member, d=d, pts=pts, closed=closed, cut=L + extra, label=label))


def solid(kind, name, x0, x1, y0, y1, z0, z1):
    solids.append(dict(kind=kind, name=name, b=(x0, x1, y0, y1, z0, z1)))


def spread(a, b, first, s1, zone, s2):
    """Hoop positions between faces a and b: s1 inside `zone` at both ends, at most s2 between."""
    a, b = a + first, b - first
    n1 = math.ceil((zone - first) / s1 - 1e-9)
    if b - a <= 2 * n1 * s1:
        n = math.ceil((b - a) / s1 - 1e-9)
        return list(np.linspace(a, b, n + 1))
    lo = [a + i * s1 for i in range(n1 + 1)]
    hi = [b - i * s1 for i in range(n1 + 1)][::-1]
    n = math.ceil((hi[0] - lo[-1]) / s2 - 1e-9)
    return lo + list(np.linspace(lo[-1], hi[0], n + 1))[1:-1] + hi


def levels(z0, z1, bands, step):
    """Hoop levels from z0 to z1. A set (hoop and two ties) fills z-5 to z+25 mm and must miss the `bands` of beam bars.
    Spacing is step(z); beside a band it may reach 66 mm, still inside the confinement limit checked in concrete.py."""
    N = round((z1 - z0) * 1000)
    free = [all(z0 + k / 1e3 + 0.0249 <= a or z0 + k / 1e3 - 0.0049 >= b for a, b in bands) for k in range(N + 1)]
    assert free[0], "the first hoop meets a beam bar"
    best, prev = [0.0] + [math.inf] * N, [None] * (N + 1)  # fewest hoops; a step over the nominal spacing costs extra
    for k in range(1, N + 1):
        if not free[k]:
            continue
        for t in range(25, 97):
            if k - t < 0 or best[k - t] == math.inf:
                continue
            nom = round(step(z0 + (k - t) / 1e3) * 1000)
            if t > nom + 6:
                continue
            c = best[k - t] + 1 + (0.4 + 0.05 * (t - nom) if t > nom else 0) + 1e-4 * (nom - t if t < nom else 0)
            if c < best[k]:
                best[k], prev[k] = c, k - t
    k = max(q for q in range(N + 1) if best[q] < math.inf)
    assert N - k <= 40, "hoops cannot reach the top"
    out = []
    while k is not None:
        out.append(z0 + k / 1e3)
        k = prev[k]
    return out[::-1]


def layers(fam, top):
    """Heights taken by the beam bars that pass a joint: (from, to) at the top and at the bottom, both directions."""
    F = rc.FAM[fam]
    d = F["top"][1] / 1e3
    e = F.get("cover", 1e3 * C) / 1e3 + HB
    zb = top - F["h"] / 1e3
    return [(top - e - 2 * d, top - e), (zb + e, zb + e + 2 * d)]


def columns():
    K = rc.KOL
    o = K["b"] / 2e3 - C - HB - K["d"] / 2e3
    d = K["d"] / 1e3
    r = K["b"] / 2e3 - C - HB / 2
    T = tail(d)
    tie = (d + HB) / 2
    rot = lambda v, a: (v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a))
    top = ROOF_TOP - rc.FAM["R"]["cover"] / 1e3 - HB - 2 * 0.013 - d / 2  # just under the roof beam bars
    for l, rw in fr.COLS:
        x, y, m = X[l], YR[rw], f"K1 {l}{rw}"
        solid("Kolom", m, x - 0.15, x + 0.15, y - 0.15, y + 0.15, FT, ROOF_TOP)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                if not (i or j):
                    continue
                bx, by = x + i * o, y + j * o
                t = (0, -j * d) if j else (-i * d, 0)  # the lapped bar lies beside its partner, inside the hoop
                # feet: outward along y; the two bars at mid height of the section turn 20 degrees and pass between the others
                zf = FB + 0.075 + 0.026 + d / 2
                ft = (0, j) if j else rot((-i, 0), -math.radians(20))
                bar("Kolom", m, K["d"], [(bx + ft[0] * T, by + ft[1] * T, zf), (bx, by, zf), (bx, by, LAP[1])], label="stek + lt 1")
                # tops: 180 degree hooks, the only ones that fit in the core. Corner bars fold to the middle, the others one level lower, 40 degrees off
                if i and j:
                    h = (-i / 2**0.5, -j / 2**0.5)
                    zt = top
                else:
                    h = rot((-i, -j), -math.radians(40))
                    zt = top - d
                hx, hy = bx + h[0] * BACK(d), by + h[1] * BACK(d)
                bar(
                    "Kolom",
                    m,
                    K["d"],
                    [
                        (bx + t[0], by + t[1], LAP[0]),
                        (bx + t[0], by + t[1], LAP[1]),
                        (bx, by, LAP[1] + 0.10),
                        (bx, by, zt),
                        (hx, hy, zt),
                        (hx, hy, zt - LEG(d)),
                    ],
                    label="lt 1 + lt 2",
                )
        s1, s2, lo = K["s1"] / 1e3, K["s2"] / 1e3, K["lo"] / 1e3
        bands = layers("S", SLOOF_TOP) + layers("B", SLAB_TOP) + layers("R", ROOF_TOP)
        roof_b = ROOF_TOP - fr.RH
        if not hasattr(columns, "zs"):
            columns.zs = levels(FT + 0.05, roof_b + rc.FAM["R"]["cover"] / 1e3 + 0.043, bands, lambda z: s2 if SLAB_TOP + lo < z < roof_b - lo - s2 else s1)
        zs = columns.zs
        full = [z for z in zs if z + 0.026 < top - d - LEG(d)]
        ring = [full[-1] + 0.06 * q for q in (1, 2, 3) if full[-1] + 0.06 * q < top + d / 2]
        for n, z in enumerate([FB + 0.15, FB + 0.25] + full + ring):
            bar("Sengkang kolom", m, 10, [(x - r, y - r, z), (x + r, y - r, z), (x + r, y + r, z), (x - r, y + r, z)], True, 2 * 0.105, "sengkang")
            if z in ring:
                continue  # the hooks of the column bars take the place of the ties here
            q = tie if n % 2 else -tie  # a tie passes beside the middle bar that it holds, alternately
            bar("Sengkang kolom", m, 10, [(x - r, y + q, z + 0.01), (x + r, y + q, z + 0.01)], False, 2 * 0.105, "kait silang")
            bar("Sengkang kolom", m, 10, [(x + q, y - r, z + 0.02), (x + q, y + r, z + 0.02)], False, 2 * 0.105, "kait silang")


def across(n, e):
    """Bar positions across a beam. The inner two of four stand at 25 mm, clear of the column's middle bar and its ties."""
    return [-e, -0.025, 0.025, e] if n == 4 else [-e + 2 * e * i / (n - 1) for i in range(n)]


def beam(fam, name, ax, at, lo, hi, top, supports, cant=(), keep_out=()):
    """One continuous beam. ax: 0 along x, 1 along y; at: its axis; supports: column faces [(a, b)...] along it.
    keep_out: positions of bars of another beam that cross this one; hoops move aside for them."""
    F = rc.FAM[fam]
    b, h = F["b"] / 1e3, F["h"] / 1e3
    V_ = F.get("cover", 1e3 * C) / 1e3  # cover above and below; the sides keep C
    P = lambda u, v, z: (u, at + v, z) if ax == 0 else (at + v, u, z)
    lower = 0.0 if ax else F["top"][1] / 1e3  # x beams: bars one layer inside those of the y beams
    kind = {"S": "Sloof", "B": "Balok lantai", "K": "Balok lantai", "R": "Balok atap", "A": "Balok lantai"}[fam]
    zb = top - h
    for face, (n, d) in (("atas", F["top"]), ("bawah", F["bot"])):
        dm = d / 1e3
        e = b / 2 - C - HB - dm / 2
        z = top - V_ - HB - dm / 2 - lower if face == "atas" else zb + V_ + HB + dm / 2 + lower
        shallow = fam == "R"  # hooks from above and below overlap in height:
        end = C + HB + dm / 2 + (0.0125 if face == "atas" and not shallow else 0)  # floor and tie beams: the top hook stands one bar inside
        if fam == "A" and face == "bawah":
            end = 0.085  # behind the top hook, still 165 mm into the support (150 needed)
        aside = (
            0.0135 if face == "bawah" and shallow else 0
        )  # roof beams, where the column hooks need that place: the bottom bars are pushed one bar aside at their ends
        turn = -tail(dm) if face == "atas" else tail(dm)
        if fam == "B" and face == "atas" and ax == 0:
            turn = -min(tail(dm), z - (zb + C + HB + dm + lower) - dm / 2 - 0.001)  # ends just above the bottom bars
        for v in across(n, e):
            w = v - math.copysign(aside, v)
            run = [P(lo + end, w, z)] + ([P(lo + 0.40, v, z), P(hi - 0.40, v, z)] if aside else []) + [P(hi - end, w, z)]
            hook = fam != "A" or face == "atas"  # the small beam rests on two others: its bottom bars run in straight
            bar(kind, name, d, ([P(lo + end, w, z + turn)] if hook else []) + run + ([P(hi - end, w, z + turn)] if hook else []), label=f"tul. {face}")
    r, rz = b / 2 - C - HB / 2, (zb + V_ + HB / 2, top - V_ - HB / 2)
    hoops = []
    for (a0, a1), (b0, b1) in zip(supports, supports[1:]):
        hoops += spread(a1, b0, 0.05, F["s1"] / 1e3, 2 * h, F["s2"] / 1e3)
    for a, c in cant:
        hoops += spread(a, c, 0.05, rc.FAM["K"]["s1"] / 1e3, 99, 0.07)
    for u in hoops:
        for k in keep_out:
            if abs(u - k) < 0.013:
                u = k + math.copysign(0.013, u - k)
        bar("Sengkang " + kind.lower(), name, 10, [P(u, -r, rz[0]), P(u, r, rz[0]), P(u, r, rz[1]), P(u, -r, rz[1])], True, 2 * 0.105, "sengkang")
    q = (lo, hi, at - b / 2, at + b / 2) if ax == 0 else (at - b / 2, at + b / 2, lo, hi)
    solid(kind, name, *q, zb, top)


def side_bars():
    """Bars at half height in the beams that twist. They run on past the column until they hold, and between its hoops."""
    for line, (_, d) in rc.SIDE.items():
        l, a, b = line[2], int(line[3]), int(line[4])
        hold = rc.FY * d / (2.1 * math.sqrt(rc.FC)) / 1e3 + 0.02
        y0, y1 = YR[a] + 0.15 - hold, YR[b] - 0.15 + hold
        want = SLAB_TOP - rc.FAM["B"]["h"] / 2e3
        # a hoop and its two ties take from 5 mm under to 25 mm above their height; the bar goes into the middle of the free place
        gaps = [(p + 0.025, q - 0.005) for p, q in zip(columns.zs, columns.zs[1:]) if q - p - 0.03 >= d / 1e3 + 0.002]
        z = min((sum(g) / 2 for g in gaps), key=lambda v: abs(v - want))
        for side in (-1, 1):
            x = AXB[l] + side * 0.0685  # between the hooks of the beams that end here and the hooks of the small beam
            bar("Balok lantai", f"B1 as {l}", d, [(x, y0, z), (x, y1, z)], label="tul. pinggang")


def beams():
    face = lambda y: (y - 0.15, y + 0.15)
    e = rc.FAM["A"]["b"] / 2e3 - C - HB - 0.0065
    for fam, top, pre in (("S", SLOOF_TOP, "S1"), ("B", SLAB_TOP, "B1"), ("R", ROOF_TOP, "RB")):
        fl = fam == "B"
        for l in "ABC":
            rows = [r for r in YR if (l, r) in fr.COLS]
            sup = [face(YR[r]) for r in rows]
            lo, hi = sup[0][0], sup[-1][1]
            cant = []
            if fl:
                cant.append((hi, fr.YB))
                hi = fr.YB
                if l == "C":
                    cant.append((fr.YF, lo))
                    lo = fr.YF
            beam(fam, f"{pre} as {l}", 1, AXB[l], lo, hi, top, sup, cant, (fr.YS - e, fr.YS + e) if fl and l != "C" else ())
        for r in YR:
            ls = [l for l in "ABC" if (l, r) in fr.COLS]
            sup = [face(X[l]) for l in ls]
            beam(fam, f"{pre} as {r}", 0, YR[r], sup[0][0], sup[-1][1], top, sup)
    a, b = AXB["A"], AXB["B"]
    beam("A", "BA", 0, fr.YS, a - 0.125, b + 0.125, SLAB_TOP, [(a - 0.125, a + 0.125), (b - 0.125, b + 0.125)])


def slab():
    """D10-200 both ways, top and bottom, laid bay by bay between the parallel beams. Each bar is shifted a little where a
    stirrup stands in its way, so that it really can be laid."""
    S = rc.SLABS
    d, s = S["d"] / 1e3, S["s"] / 1e3
    x0, y0, x1, y1 = SLAB_POLY.bounds
    solids.append(dict(kind="Pelat", name="Pelat lantai 2 t=120", poly=SLAB_POLY, b=(x0, x1, y0, y1, SLAB_TOP - 0.12, SLAB_TOP)))
    fixed = [
        (p, q, b["d"] / 2e3)
        for b in bars
        for p, q in zip(b["pts"], b["pts"][1:] + ([b["pts"][0]] if b["closed"] else []))
        if max(p[2], q[2]) > SLAB_TOP - 0.125 and min(p[2], q[2]) < SLAB_TOP
    ]
    A_, B_ = np.array([f[0] for f in fixed]), np.array([f[1] for f in fixed])
    R_ = np.array([f[2] for f in fixed])
    lo_, hi_ = np.minimum(A_, B_) - (R_ + d / 2 - 0.001)[:, None], np.maximum(A_, B_) + (R_ + d / 2 - 0.001)[:, None]  # the bars met here run along the axes

    def blocked(p, q):
        a, b = np.minimum(p, q), np.maximum(p, q)
        return ((lo_ < b) & (hi_ > a)).all(1).any()

    off = 0.125 + 0.045
    rows = [(YR[r] - off, YR[r] + off) for r in YR] + [(fr.YS - 0.1 - 0.045, fr.YS + 0.1 + 0.045), (fr.YF - 0.045, fr.YF + 0.045)]
    cols_ = [(X[l] - off, X[l] + off) for l in "ABC"]
    for face, z in (("bawah", SLAB_TOP - 0.12 + 0.02 + d / 2), ("atas", SLAB_TOP - 0.02 - d / 2)):
        inn = d if face == "bawah" else -d
        for ax, (a, b, c0, c1), taken in ((0, (y0, y1, x0, x1), rows), (1, (x0, x1, y0, y1), cols_)):
            zz = z + (inn if ax == 0 else 0)
            edges = sorted([(a - 1, a + 0.06)] + taken + [(b - 0.06, b + 1)])
            bays = []
            end = edges[0][1]
            for u0, u1 in edges[1:]:
                if u0 - end > 0.02:
                    bays.append((end, u0))
                end = max(end, u1)
            for u0, u1 in bays:
                n = max(1, math.ceil((u1 - u0) / s))
                for u in np.linspace(u0, u1, n + 1):
                    ln = LineString([(c0 - 1, u), (c1 + 1, u)] if ax == 0 else [(u, c0 - 1), (u, c1 + 1)]).intersection(SLAB_POLY)
                    for g in ln.geoms if hasattr(ln, "geoms") else [ln]:
                        if g.length < 0.3:
                            continue
                        e = 0.025 if face == "atas" else 0.045
                        lo, hi = sorted(c[ax] for c in (g.coords[0], g.coords[-1]))

                        def path(w, e=e):
                            f = lambda t, h: (t, w, h) if ax == 0 else (w, t, h)
                            line = [f(lo + e, zz), f(hi - e, zz)]
                            return [f(lo + e, zz - 0.05)] + line + [f(hi - e, zz - 0.05)] if face == "atas" else line

                        beside = lambda w: any(
                            h[2 - 2 * ax] - 0.031 < w < h[3 - 2 * ax] + 0.031 and lo < h[1 + 2 * ax] and hi > h[0 + 2 * ax] for h in HOLES.values()
                        )
                        shifts = [k * 0.002 * sg for k in range(0, 41) for sg in (1, -1)]
                        # first choice: a small shift sideways; second: the hook a little further from the edge, clear of a crossing bar
                        w, e = next(
                            (
                                (u + k, e + g)
                                for g in (0, 0.012, 0.024, 0.036)
                                for k in shifts
                                if u0 - 0.035 <= u + k <= u1 + 0.035
                                and not beside(u + k)
                                and not any(blocked(np.array(p), np.array(q)) for p, q in zip(path(u + k, e + g), path(u + k, e + g)[1:]))
                            ),
                            (None, e),
                        )
                        if w is None:
                            raise SystemExit(f"no free place for a slab bar: {face} {'xy'[ax]} {u:.3f}")
                        for p, q in zip(path(w, e), path(w, e)[1:]):  # bars laid later must miss this one too
                            p, q = np.array(p), np.array(q)
                            m_ = d - 0.001
                            lo_ = np.vstack([lo_, np.minimum(p, q) - m_])
                            hi_ = np.vstack([hi_, np.maximum(p, q) + m_])
                        bar("Pelat", "Pelat lantai 2", S["d"], path(w, e), label=f"{face} arah {'x' if ax == 0 else 'y'}")


def footings():
    d = 0.013
    for (l, r), (bx, by) in fr.FOOT.items():
        y = YR[r]
        x0 = 0.0 if l == "A" else 6 - bx if l == "C" else X[l] - bx / 2
        nm = ("F1" if l in "AC" else "F2") + f" {l}{r}"
        solid("Fondasi", nm, x0, x0 + bx, y - by / 2, y + by / 2, FB, FT)
        z = FB + 0.075 + d / 2
        for ax, (n0, w, m0, L) in ((0, (y - by / 2, by, x0, bx)), (1, (x0, bx, y - by / 2, by))):
            n = math.ceil((w - 0.15) / 0.15)
            zz = z + d * ax
            for u in np.linspace(n0 + 0.100, n0 + w - 0.100, n + 1):
                a, b = m0 + 0.0815, m0 + L - 0.0815
                P = (lambda t, h: (t, u, h)) if ax == 0 else (lambda t, h: (u, t, h))
                bar("Fondasi", nm, 13, [P(a, zz + 0.10), P(a, zz), P(b, zz), P(b, zz + 0.10)], label=f"arah {'xy'[ax]}")


def build():
    bars.clear()
    solids.clear()
    footings()
    columns()
    side_bars()
    beams()
    slab()
    return bars, solids


def schedule(bs):
    """Identical bars share a mark: same use, diameter and dimensions."""
    pre = {
        "Kolom": "K",
        "Sengkang kolom": "SK",
        "Balok lantai": "B",
        "Sengkang balok lantai": "SB",
        "Balok atap": "R",
        "Sengkang balok atap": "SR",
        "Sloof": "S",
        "Sengkang sloof": "SS",
        "Pelat": "P",
        "Fondasi": "F",
    }
    rows, count = {}, {}
    for b in bs:
        seg = [round(math.dist(p, q), 2) for p, q in zip(b["pts"], b["pts"][1:])]
        key = (b["kind"], b["d"], b["closed"], tuple(min(seg, seg[::-1])))
        if key not in rows:
            count[b["kind"]] = count.get(b["kind"], 0) + 1
            rows[key] = dict(
                mark=f"{pre[b['kind']]}{count[b['kind']]:02d}",
                kind=b["kind"],
                d=b["d"],
                closed=b["closed"],
                seg=seg,
                n=0,
                cut=0,
                label="",
                labels=[],
                members=set(),
            )
        r = rows[key]
        r["n"] += 1
        r["cut"] = max(r["cut"], b["cut"])
        r["members"].add(b["member"])
        r["labels"] += [b["label"]] * (b["label"] not in r["labels"])
        b["mark"] = r["mark"]
    for r in rows.values():
        l = r["labels"]
        r["label"] = (
            "atas + bawah"
            if l == ["tul. atas", "tul. bawah"]
            else l[0].replace("bawah", "bawah + atas")
            if len(l) == 2 and l[0].startswith("bawah")
            else " / ".join(l)
        )
    return list(rows.values())


kgm = lambda d: 7850 * math.pi * (d / 1e3) ** 2 / 4


def stock(rows, d, length=12.0):
    """How many 12 m bars to buy: longest first, each cut from the first bar with room."""
    left = []
    for c in sorted((r["cut"] for r in rows if r["d"] == d for _ in range(r["n"])), reverse=True):
        for i, v in enumerate(left):
            if v >= c - 1e-9:
                left[i] -= c
                break
        else:
            left.append(length - c)
    return len(left)


def concrete():
    """Net volumes and formwork: columns run through, beams stop at column faces and under the slab."""
    q = {k: dict(vol=0.0, form=0.0) for k in ("Fondasi", "Kolom", "Sloof", "Balok lantai", "Balok atap", "Pelat")}
    from shapely.ops import unary_union

    colp = unary_union([sbox(s["b"][0], s["b"][2], s["b"][1], s["b"][3]) for s in solids if s["kind"] == "Kolom"])
    for s in solids:
        x0, x1, y0, y1, z0, z1 = s["b"]
        if s["kind"] == "Fondasi":
            q["Fondasi"]["vol"] += (x1 - x0) * (y1 - y0) * (z1 - z0)
            q["Fondasi"]["form"] += 2 * (x1 - x0 + y1 - y0) * (z1 - z0)
        elif s["kind"] == "Kolom":
            q["Kolom"]["vol"] += 0.09 * (z1 - z0)
            q["Kolom"]["form"] += 1.2 * (z1 - z0)
    for k in ("Sloof", "Balok lantai", "Balok atap"):
        ps = [(sbox(s["b"][0], s["b"][2], s["b"][1], s["b"][3]), s["b"]) for s in solids if s["kind"] == k]
        h = ps[0][1][5] - ps[0][1][4]
        cut = 0.12 if k == "Balok lantai" else 0
        u = unary_union([p for p, _ in ps]).difference(colp)
        q[k]["vol"] = u.area * (h - cut)
        q[k]["form"] = u.length * (h - cut) + (u.area if k != "Sloof" else 0)
        if k == "Balok lantai":
            beamp = u
    q["Pelat"]["vol"] = SLAB_POLY.difference(colp).area * 0.12
    q["Pelat"]["form"] = SLAB_POLY.difference(beamp).difference(colp).area + SLAB_POLY.length * 0.12
    return q


def cover_faults():
    """Every bar must lie inside concrete with its cover: 40 mm to beams and columns, 20 slab, 75 footing (less tolerance)."""
    from shapely.geometry import Point

    bad = {}
    box = [(s["kind"], s["b"], s.get("poly")) for s in solids]
    for b in bars:
        need = {"Pelat": 0.02, "Fondasi": 0.075}.get(b["kind"], 0.04) - 0.0011
        for p, q in zip(b["pts"], b["pts"][1:]):
            for t in np.linspace(0, 1, max(2, int(math.dist(p, q) / 0.1))):
                x, y, z = np.array(p) + (np.array(q) - np.array(p)) * t
                r = b["d"] / 2e3
                ok = False
                for k, (x0, x1, y0, y1, z0, z1), poly in box:
                    if not (x0 < x < x1 and y0 < y < y1 and z0 < z < z1):
                        continue
                    # cover counts only against faces of the union of concrete, so test points pushed outward
                    ok = True
                    break
                if not ok:
                    bad.setdefault((b["kind"], "outside concrete"), []).append((b["member"], round(x, 3), round(y, 3), round(z, 3)))
                    continue
                for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                    u = (x + dx * (need + r), y + dy * (need + r), z + dz * (need + r))
                    if not any(
                        x0 - 1e-6 <= u[0] <= x1 + 1e-6
                        and y0 - 1e-6 <= u[1] <= y1 + 1e-6
                        and z0 - 1e-6 <= u[2] <= z1 + 1e-6
                        and (poly is None or poly.buffer(1e-6).contains(Point(u[0], u[1])))
                        for k, (x0, x1, y0, y1, z0, z1), poly in box
                    ):
                        bad.setdefault((b["kind"], f"cover {(dx, dy, dz)}"), []).append((b["member"], round(x, 3), round(y, 3), round(z, 3)))
    return bad


if __name__ == "__main__":
    import bar_clash

    build()
    rows = schedule(bars)
    clash, cover = bar_clash.find(bars), cover_faults()
    kg = {}
    for r in rows:
        kg[r["d"]] = kg.get(r["d"], 0) + r["n"] * r["cut"] * kgm(r["d"])
    for k, (n, v, w) in clash.items():
        print(f"{n:5} x  up to {v * 1000:4.1f} mm  {k[0]}  /  {k[1]}   e.g. {w}")
    for k, v in cover.items():
        print("COVER", k, len(v), v[0])
    print(
        len(bars),
        "bars,",
        len(rows),
        "marks,",
        round(sum(kg.values())),
        "kg;",
        sum(v[0] for v in clash.values()),
        "pairs share space,",
        sum(map(len, cover.values())),
        "bars too near a surface",
    )
    raise SystemExit(bool(clash or cover))
