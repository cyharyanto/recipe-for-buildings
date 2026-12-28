"""3D frame of ONE unit (left): geometry, loads, linear static analysis. kN, m.

Each unit is its own building: 11 columns, floor beams, roof beams, tie beams (sloof), footings on soil springs. The right
unit is the mirror image. Nothing structural crosses the border, so the units can part without touching the frame.
project.json says what nobody has measured, such as the soil. assumptions.py shows what changes when they do.
"""

import json
import math
import sys
import numpy as np
import scipy.sparse as sp_
from project import CHOICE, PLOT, STD
from scipy.sparse.linalg import splu

# ---- assumptions -------------------------------------------------------------------------------------------------
P = dict(SDS=PLOT["SDS"], SD1=PLOT["SD1"], QA=PLOT["soil_pressure"], GAP=CHOICE["seismic_gap"], FC=CHOICE["concrete_strength"])
R_, CD, IE, RHO, EV = (STD["seismic." + k] for k in ("response_modification", "deflection_amplification", "importance", "redundancy", "vertical_share_of_sds"))
COL, BW, BH, RH, SW, SH, TW, TH = 0.30, 0.25, 0.35, 0.35, 0.20, 0.30, 0.25, 0.50  # RH: roof beams
SLAB = 0.12
RISE = 0.10  # ground floor storey 3.10 m: the owner's choice, room for a flat ceiling under the beams
Z = [-0.60, -0.20, 2.975 + RISE, 5.795 + RISE]  # footing top, tie beam axis, floor beam axis, roof beam axis
YR = {1: 2.65, 2: 5.15, 3: 8.25, 4: 12.35}
YS = 6.225  # secondary beam at the edge of the stair bay
YB, YF = 13.90, 3.60  # balcony edges
G_FLOOR = SLAB * 24 + 1.2  # slab + screed, tile, ceiling, services
L_H, L_BAL, L_ST, L_R = (STD["load." + k] for k in ("floor", "balcony", "stair", "roof"))
PART, G_ROOF, G_ST = 1.0, 1.0, 1.0
W15, W10, H_UP, H_GR = 1.6, 1.3, 2.65, 2.85 + RISE  # plastered AAC walls, kPa; clear heights


def xgrid():
    return {"A": P["GAP"] + COL / 2, "B": 2.925, "C": 6 - P["GAP"] - COL / 2}


COLS = [("A", r) for r in (1, 2, 3, 4)] + [("B", r) for r in (1, 2, 3, 4)] + [("C", r) for r in (2, 3, 4)]
FOOT = {}  # (line, row): (Bx, By), filled by sizes()


def sizes(f=None):
    base = {k: ((1.2, 1.6) if k[0] in "AC" else (1.4, 1.4)) for k in COLS}
    base.update(f or {})
    FOOT.clear()
    FOOT.update(base)
    return dict(FOOT)


sizes()
roof_h = lambda y: max(0, (min(y, 15 - y) - 2.5) * math.tan(math.radians(25)))  # gable height above the roof beam


class Model:
    """Beams are cut into short pieces so that slab triangles, walls and point loads sit where they act."""

    def __init__(s):
        s.X = xgrid()
        s.nodes, s.index, s.el, s.lines = [], {}, [], {}
        s.E = 4700 * math.sqrt(P["FC"]) * 1000
        X, sec = s.X, dict(col=(COL, COL, 0.7), beam=(BW, BH, 0.35), roof=(BW, RH, 0.35), sec=(SW, SH, 0.35), tie=(TW, TH, 0.35), rigid=(1, 1, 50.0))
        s.sec = sec
        s.support = {}
        for l, r in COLS:
            x, y = X[l], YR[r]
            s.line(f"K-{l}{r}-0", "col", (x, y, Z[0]), (x, y, Z[1]), 1)
            s.line(f"K-{l}{r}-1", "col", (x, y, Z[1]), (x, y, Z[2]), 1)
            s.line(f"K-{l}{r}-2", "col", (x, y, Z[2]), (x, y, Z[3]), 1)
            bx, by = FOOT[l, r]
            xf = bx / 2 if l == "A" else 6 - bx / 2 if l == "C" else x
            s.support[l, r] = (s.node((xf, y, Z[0] - 0.3)), bx, by)
            s.line(f"F-{l}{r}", "rigid", (xf, y, Z[0] - 0.3), (x, y, Z[0]), 1)
        for lev, tag, kind in ((1, "S", "tie"), (2, "B", "beam"), (3, "R", "roof")):
            z = Z[lev]
            extra = [YS] if lev == 2 else []
            for l in "ABC":
                rows = [r for r in YR if (l, r) in COLS]
                for a, b in zip(rows, rows[1:]):
                    s.line(f"{tag}-{l}{a}{b}", kind, (X[l], YR[a], z), (X[l], YR[b], z), cuts=[(X[l], q, z) for q in extra if l != "C"])
            for r, pairs in ((1, "AB"), (2, "AB BC"), (3, "AB BC"), (4, "AB BC")):
                for a, b in pairs.split():
                    s.line(f"{tag}-{r}{a}{b}", kind, (X[a], YR[r], z), (X[b], YR[r], z))
            if lev == 2:
                s.line("BA-S", "sec", (X["A"], YS, z), (X["B"], YS, z))
                for l in "ABC":
                    s.line(f"KB-{l}", "beam", (X[l], YR[4], z), (X[l], YB, z))
                s.line("KF-C", "beam", (X["C"], YR[2], z), (X["C"], YF, z))
        s.n = len(s.nodes)
        s.loads = {c: np.zeros((len(s.el), 1)) for c in ("D", "L", "Lr")}
        s.mass = {2: [], 3: []}  # (weight, x, y) for the seismic weight
        s.apply()

    def node(s, p):
        k = tuple(round(v, 4) for v in p)
        if k not in s.index:
            s.index[k] = len(s.nodes)
            s.nodes.append(k)
        return s.index[k]

    def line(s, name, kind, a, b, n=None, cuts=()):
        a, b = np.array(a, float), np.array(b, float)
        L = np.linalg.norm(b - a)
        cuts = [c for c in cuts if 0 < (np.array(c) - a) @ (b - a) / L**2 < 1]  # only points on this span
        ts = (
            [0, 1]
            if n == 1
            else sorted({0, 1, 0.15 / L, 1 - 0.15 / L, *np.linspace(0, 1, max(2, int(L / 0.2)) + 1), *[np.linalg.norm(np.array(c) - a) / L for c in cuts]})
        )
        keep = [ts[0]]
        need = {0, 1, 0.15 / L, 1 - 0.15 / L} | {np.linalg.norm(np.array(c) - a) / L for c in cuts}
        for t in ts[1:]:
            if (t - keep[-1]) * L < 0.04:
                if t in need and keep[-1] not in need:
                    keep[-1] = t
                elif t not in need:
                    continue
                else:
                    keep.append(t)
            else:
                keep.append(t)
        ids = []
        for t0, t1 in zip(keep, keep[1:]):
            ids.append(len(s.el))
            s.el.append((s.node(a + (b - a) * t0), s.node(a + (b - a) * t1), kind))
        s.lines[name] = ids

    # ---- loads
    def put(s, case, name, f, lo=-99, hi=99, mass=None):
        """f(c) in kN/m downward along a beam line, c = the running coordinate (x or y)."""
        ax = 0 if name[2:3].isdigit() or name == "BA-S" else 1
        tot = 0
        for i in s.lines[name]:
            p, q = np.array(s.nodes[s.el[i][0]]), np.array(s.nodes[s.el[i][1]])
            c0, c1 = sorted((p[ax], q[ax]))
            a, b = max(c0, lo), min(c1, hi)
            if b <= a:
                continue
            w = f((a + b) / 2) * (b - a) / (c1 - c0)
            s.loads[case][i, 0] += w
            tot += w * (c1 - c0)
            if mass:
                m = (p + q) / 2
                for lev, share in mass:
                    s.mass[lev].append((w * (c1 - c0) * share, m[0], m[1]))
        return tot

    def ylines(s, tag, l, y0, y1):
        """Beam lines on column line l that cover y0..y1, balconies included."""
        out = []
        for n, ids in s.lines.items():
            if n.startswith(f"{tag}-{l}") or (tag == "B" and n in (f"KB-{l}", f"KF-{l}")):
                ys = [s.nodes[k][1] for i in ids for k in s.el[i][:2]]
                if min(ys) < y1 - 0.01 and max(ys) > y0 + 0.01:
                    out.append(n)
        return out

    def panel(s, case, q, a, b, y0, y1, rows, way="two", mass=None):
        """Slab panel between column lines a, b and y0..y1; rows = names of the x-direction beams on its y edges."""
        x0, x1 = s.X[a], s.X[b]
        lx, ly = x1 - x0, y1 - y0
        if way in ("two", "x"):
            f = (lambda y: q * min(y - y0, y1 - y, lx / 2)) if way == "two" else (lambda y: q * lx / 2)
            for l in (a, b):
                for n in s.ylines("B", l, y0, y1):
                    s.put(case, n, f, y0, y1, mass)
        if way in ("two", "y"):
            f = (lambda x: q * min(x - x0, x1 - x, ly / 2)) if way == "two" else (lambda x: q * ly / 2)
            for n in rows:
                if n:
                    s.put(case, n, f, mass=mass)

    def apply(s):
        X = s.X
        for name, ids in s.lines.items():  # self weight (beam below the slab)
            for i in ids:
                a, b, k = s.el[i]
                if k == "rigid":
                    continue
                bw, h, _ = s.sec[k]
                w = 24 * bw * (h - (SLAB if name[0] in "BK" and k in ("beam", "sec") else 0))
                if k == "col":
                    continue
                s.loads["D"][i, 0] += w
                L = np.linalg.norm(np.subtract(s.nodes[a], s.nodes[b]))
                m = np.add(s.nodes[a], s.nodes[b]) / 2
                if name[0] != "S":
                    s.mass[3 if name[0] == "R" else 2].append((w * L, m[0], m[1]))
        s.colw = 24 * COL**2  # kN/m, applied at column tops
        M2 = ((2, 1.0),)
        g = G_FLOOR + PART
        for a, b, y0, y1, rows in (
            ("A", "B", YR[1], YR[2], ("B-1AB", "B-2AB")),
            ("B", "C", YR[2], YR[3], ("B-2BC", "B-3BC")),
            ("A", "B", YR[3], YR[4], ("B-3AB", "B-4AB")),
            ("B", "C", YR[3], YR[4], ("B-3BC", "B-4BC")),
        ):
            s.panel("D", g, a, b, y0, y1, rows, mass=M2)
            s.panel("L", L_H, a, b, y0, y1, rows)
        s.panel("D", g, "A", "B", YR[2], YS, ("B-2AB", "BA-S"), "y", M2)
        s.panel("L", L_H, "A", "B", YR[2], YS, ("B-2AB", "BA-S"), "y")
        s.panel("D", G_ST, "A", "B", YS, YR[3], ("BA-S", "B-3AB"), "y", M2)
        s.panel("L", L_ST, "A", "B", YS, YR[3], ("BA-S", "B-3AB"), "y")
        gb = SLAB * 24 + 0.8 + 0.8  # finish, rail
        for a, b, y0, y1 in (("A", "B", YR[4], YB), ("B", "C", YR[4], YB), ("B", "C", YF, YR[2])):
            s.panel("D", gb, a, b, y0, y1, (), "x", M2)
            s.panel("L", L_BAL, a, b, y0, y1, (), "x")
        for l in "AC":  # slab strip outside the column axis
            for n in s.ylines("B", l, 0, 15):
                s.put("D", n, lambda y: g * 0.15, mass=M2)
                s.put("L", n, lambda y: L_H * 0.15)
        half = ((2, 0.5), (3, 0.5))

        def walls(tag, h, mass):
            for l, w, lo, hi in (("A", W15, 0, 12.5), ("C", W15, 5, 12.5), ("B", W15, 0, 5.15), ("B", W10, 5.15, 12.5)):
                for n in [k for k in s.lines if k.startswith(f"{tag}-{l}")]:
                    s.put("D", n, lambda y, w=w: w * h, lo, hi, mass)
            for n, w in (("1AB", W15), ("2BC", W15), ("3AB", W10), ("4AB", W15), ("4BC", W15)):
                s.put("D", f"{tag}-{n}", lambda x, w=w: w * h, mass=mass)

        walls("B", H_UP, half)
        s.put("D", "BA-S", lambda x: W10 * H_UP, mass=half)
        walls("S", H_GR, ((2, 0.5),))
        M3 = ((3, 1.0),)
        trib = {"1AB": (1.9, 3.9), "2AB": (3.9, 6.7), "3AB": (6.7, 10.3), "4AB": (10.3, 13.1), "2BC": (4.4, 6.7), "3BC": (6.7, 10.3), "4BC": (10.3, 13.1)}
        for n, (a, b) in trib.items():
            s.put("D", f"R-{n}", lambda x: G_ROOF * (b - a), mass=M3)
            s.put("Lr", f"R-{n}", lambda x: L_R * (b - a))
        for l in "AC":
            for n in [k for k in s.lines if k.startswith(f"R-{l}")]:
                s.put("D", n, lambda y: W15 * roof_h(y), mass=M3)
        s.put("D", "R-2BC", lambda x: W15 * roof_h(5), mass=M3)
        for l, r in COLS:
            h1, h2 = Z[2] - Z[1], Z[3] - Z[2]
            s.mass[2].append((s.colw * (h1 + h2) / 2, X[l], YR[r]))
            s.mass[3].append((s.colw * h2 / 2, X[l], YR[r]))

    # ---- stiffness
    def stiff(s, i):
        a, b, k = s.el[i]
        p, q = np.array(s.nodes[a]), np.array(s.nodes[b])
        L = np.linalg.norm(q - p)
        x = (q - p) / L
        ref = np.array([1.0, 0, 0]) if abs(x[2]) > 0.99 else np.array([0, 0, 1.0])
        z = ref - x * (ref @ x)
        z /= np.linalg.norm(z)
        y = np.cross(z, x)
        bw, h, f = s.sec[k]
        A, E, Gm = bw * h, s.E, s.E / 2.4
        Iy, Iz = f * bw * h**3 / 12, f * h * bw**3 / 12  # about local y: bending in the z (vertical) direction
        if k == "rigid":
            Iy = Iz = f
        lo, hi = min(bw, h), max(bw, h)
        J = (0.2 if k != "rigid" else 50) * hi * lo**3 * (1 / 3 - 0.21 * lo / hi)
        K = np.zeros((12, 12))
        for (i1, j1), v in {(0, 0): E * A / L * (100 if k == "rigid" else 1), (3, 3): Gm * J / L}.items():
            K[i1, i1] += v
            K[i1 + 6, i1 + 6] += v
            K[i1, i1 + 6] -= v
            K[i1 + 6, i1] -= v
        for I, (t, r), sg in ((Iz, (1, 5), 1), (Iy, (2, 4), -1)):
            k1, k2, k3, k4 = 12 * E * I / L**3, 6 * E * I / L**2 * sg, 4 * E * I / L, 2 * E * I / L
            d = [t, r, t + 6, r + 6]
            K[np.ix_(d, d)] += np.array([[k1, k2, -k1, k2], [k2, k3, -k2, k4], [-k1, -k2, k1, -k2], [k2, k4, -k2, k3]])
        Rm = np.vstack([x, y, z])
        T = np.kron(np.eye(4), Rm)
        return K, T, L, (A, Iy, Iz, J, Gm)

    def fixed_end(s, i, w):
        """Local end forces of a clamped element under w kN/m downward (global -z); w=0 for columns."""
        a, b, k = s.el[i]
        L = np.linalg.norm(np.subtract(s.nodes[b], s.nodes[a]))
        q = -w  # local z is up for beams
        return -np.array([0, 0, q * L / 2, 0, -q * L * L / 12, 0, 0, 0, q * L / 2, 0, q * L * L / 12, 0])

    def solve(s):
        nd = 6 * s.n
        s.k = []
        rows, cols, vals = [], [], []
        for i in range(len(s.el)):
            k, T, L, pr = s.stiff(i)
            s.k.append((k, T, L, pr))
            d = [6 * s.el[i][0] + j for j in range(6)] + [6 * s.el[i][1] + j for j in range(6)]
            rows += np.repeat(d, 12).tolist()
            cols += d * 12
            vals += (T.T @ k @ T).ravel().tolist()
        K = sp_.lil_matrix(sp_.coo_matrix((vals, (rows, cols)), shape=(nd, nd)))
        ks = 120 * P["QA"]
        s.spring = {}
        for key, (n, bx, by) in s.support.items():
            kz = ks * bx * by
            sp = [1e7, 1e7, kz, ks * bx * by**3 / 12, ks * by * bx**3 / 12, 1e6]
            s.spring[key] = sp
            for j, v in enumerate(sp):
                K[6 * n + j, 6 * n + j] += v
        # rigid floors: every node of a level follows one master (Ux, Uy, Rz) at the centre of mass
        s.W = {l: sum(m[0] for m in s.mass[l]) for l in (2, 3)}
        s.CM = {l: (sum(m[0] * m[1] for m in s.mass[l]) / s.W[l], sum(m[0] * m[2] for m in s.mass[l]) / s.W[l]) for l in (2, 3)}
        level = {i: l for i, p in enumerate(s.nodes) for l in (2, 3) if abs(p[2] - Z[l]) < 1e-6}
        s.level = level
        free = [6 * i + j for i in range(s.n) for j in range(6) if not (i in level and j in (0, 1, 5))]
        pos = {d: c for c, d in enumerate(free)}
        m0 = len(free)
        C = sp_.lil_matrix((nd, m0 + 6))
        for d, c in pos.items():
            C[d, c] = 1
        for i, l in level.items():
            c = m0 + 3 * (l - 2)
            dx, dy = s.nodes[i][0] - s.CM[l][0], s.nodes[i][1] - s.CM[l][1]
            C[6 * i, c] = 1
            C[6 * i, c + 2] = -dy
            C[6 * i + 1, c + 1] = 1
            C[6 * i + 1, c + 2] = dx
            C[6 * i + 5, c + 2] = 1
        C = C.tocsr()
        s.C, s.m0 = C, m0
        lu = splu((C.T @ K.tocsr() @ C).tocsc())
        s.q = lambda f: lu.solve(np.asarray(f, float))
        # seismic forces
        s.T = STD["seismic.period_ct"] * (Z[3] + 0.2) ** STD["seismic.period_x"]
        s.Cs = max(
            min(P["SDS"] / (R_ / IE), P["SD1"] / (s.T * R_ / IE)),
            STD["seismic.least_coefficient_share_of_sds"] * P["SDS"] * IE,
            STD["seismic.least_coefficient"],
        )
        WT = s.W[2] + s.W[3]
        s.V = s.Cs * WT
        h = {2: Z[2] + 0.2, 3: Z[3] + 0.2}
        den = sum(s.W[l] * h[l] for l in h)
        s.Fx = {l: s.V * s.W[l] * h[l] / den for l in h}
        F = {}
        for c in ("D", "L", "Lr"):
            f = np.zeros(nd)
            for i in range(len(s.el)):
                w = s.loads[c][i, 0]
                if w:
                    d = [6 * s.el[i][0] + j for j in range(6)] + [6 * s.el[i][1] + j for j in range(6)]
                    f[d] -= s.k[i][1].T @ s.fixed_end(i, w)
            if c == "D":
                for l, r in COLS:
                    for a, b in ((0, 1), (1, 2), (2, 3)):
                        n = s.index[tuple(round(v, 4) for v in (s.X[l], YR[r], Z[b]))]
                        f[6 * n + 2] -= s.colw * (Z[b] - Z[a])
            F[c] = C.T @ f
        s.LxLy = (6.0, 11.4)
        for c, (dx, dy) in (("Ex", (1, 0)), ("Ey", (0, 1))):
            f = np.zeros(m0 + 6)
            t = np.zeros(m0 + 6)
            for l in (2, 3):
                f[m0 + 3 * (l - 2)] = s.Fx[l] * dx
                f[m0 + 3 * (l - 2) + 1] = s.Fx[l] * dy
                t[m0 + 3 * (l - 2) + 2] = s.Fx[l] * STD["seismic.accidental_eccentricity"] * (s.LxLy[1] if dx else s.LxLy[0])
            F[c], F["T" + c[1]] = f, t
        s.U = {c: C @ s.q(f) for c, f in F.items()}
        s.F = F
        # torsion amplification
        s.tors = {}
        for c, j, corners in (("x", 0, [(3, 2.65), (3, 12.35)]), ("y", 1, [(0, 8), (6, 8)])):
            worst = (0, 0)
            for l in (2, 3):
                for sg in (1, -1):
                    u = s.q(F["E" + c] + sg * F["T" + c])
                    q = u[m0 + 3 * (l - 2) : m0 + 3 * (l - 2) + 3]
                    e = [q[j] + (-(y - s.CM[l][1]) if j == 0 else (x - s.CM[l][0])) * q[2] for x, y in corners]
                    worst = max(worst, (max(map(abs, e)) / abs(sum(e) / 2), l))
            s.tors[c] = (worst[0], min(3, max(1, (worst[0] / STD["seismic.torsion_threshold"]) ** 2)))
            s.U["T" + c] = s.U["T" + c] * s.tors[c][1]
        # element end forces per case, local axes
        s.f = {}
        for c, U in s.U.items():
            out = np.zeros((len(s.el), 12))
            for i in range(len(s.el)):
                d = [6 * s.el[i][0] + j for j in range(6)] + [6 * s.el[i][1] + j for j in range(6)]
                out[i] = s.k[i][0] @ (s.k[i][1] @ U[d])
                if c in s.loads and s.loads[c][i, 0]:
                    out[i] += s.fixed_end(i, s.loads[c][i, 0])
            s.f[c] = out
        return s

    def combos(s, service=False):
        """[(name, {case: factor}, seismic?)]; 100 % + 30 % in both directions, both torsion signs."""
        out, sd = [], P["SDS"]
        quake = []
        ot = STD["seismic.other_direction"]
        for mx, my in ((1, ot), (ot, 1)):
            for sx in (1, -1):
                for sy in (1, -1):
                    for st in (1, -1):
                        q = {"Ex": mx * sx, "Ey": my * sy}
                        q["Tx" if mx == 1 else "Ty"] = st
                        quake.append(q)
        if service:
            out = [("D+L", dict(D=1, L=1), 0), ("D+Lr", dict(D=1, Lr=1), 0), ("D+.75L+.75Lr", dict(D=1, L=0.75, Lr=0.75), 0)]
            for q in quake:
                out.append(("D+.7E", {"D": 1 + 0.14 * sd, **{k: 0.7 * v for k, v in q.items()}}, 1))
                out.append((".6D+.7E", {"D": 0.6 - 0.14 * sd, **{k: 0.7 * v for k, v in q.items()}}, 1))
            return out
        out = [("1,4D", dict(D=1.4), 0), ("1,2D+1,6L+0,5Lr", dict(D=1.2, L=1.6, Lr=0.5), 0), ("1,2D+1,0L+1,6Lr", dict(D=1.2, L=1, Lr=1.6), 0)]
        for q in quake:
            out.append(("(1,2+0,2SDS)D+L+rE", {"D": 1.2 + EV * sd, "L": 0.5, **{k: RHO * v for k, v in q.items()}}, 1))
            out.append(("(0,9-0,2SDS)D+rE", {"D": 0.9 - EV * sd, **{k: RHO * v for k, v in q.items()}}, 1))
        return out

    def forces(s, comb):
        return sum(v * s.f[c] for c, v in comb.items())

    def stations(s, name, f, faces=True):
        """[(position, My (+ = sagging), Vz)] along a beam line, between column faces."""
        out, t = [], 0
        ids = s.lines[name]
        for i in ids:
            L = s.k[i][2]
            out.append((t, f[i][4], f[i][2]))
            out.append((t + L, -f[i][10], -f[i][8]))
            t += L
        lo = 0.149 if faces else 0
        hi = t - (0.149 if faces and not name.startswith("K") else -1)
        return [q for q in out if lo <= q[0] <= hi], t

    def drift(s):
        """Design drift per storey and largest inelastic displacement at the floor edges."""
        res = {}
        for c, j in (("x", 0), ("y", 1)):
            d = {}
            for l in (2, 3):
                best = 0
                for sg in (1, -1):
                    U = s.U["E" + c] + sg * s.U["T" + c]
                    best = max([best] + [abs(U[6 * i + j]) for i, k in s.level.items() if k == l])
                d[l] = best * CD / IE
            res[c] = dict(d2=d[2], d3=d[3], s1=d[2] / (Z[2] - Z[1]), s2=(d[3] - d[2]) / (Z[3] - Z[2]))
        return res

    def period(s):
        out = {}
        for c, j in (("x", 0), ("y", 1)):
            q = s.q(s.F["E" + c])
            dl = {l: q[s.m0 + 3 * (l - 2) + j] for l in (2, 3)}
            out[c] = 2 * math.pi * math.sqrt(sum(s.W[l] * dl[l] ** 2 for l in dl) / (9.81 * sum(s.Fx[l] * dl[l] for l in dl)))
        return out


def geometry_faults(m):
    """Every line must be as long as the distance between its ends, and no two pieces may lie on each other."""
    bad, seen = [], {}
    for n, ids in m.lines.items():
        a, b = m.nodes[m.el[ids[0]][0]], m.nodes[m.el[ids[-1]][1]]
        L = sum(math.dist(m.nodes[m.el[i][0]], m.nodes[m.el[i][1]]) for i in ids)
        if abs(L - math.dist(a, b)) > 1e-6:
            bad.append((n, "length"))
        if n[0] in "BRS" and n != "BA-S":
            r = [m.X[c] if c in "ABC" else YR[int(c)] for c in n[2:]]
            want = abs(r[2] - r[1])
            if abs(L - want) > 1e-6:
                bad.append((n, f"{L:.3f} m, grid says {want:.3f}"))
        for i in ids:
            k = tuple(round(v, 3) for v in np.add(m.nodes[m.el[i][0]], m.nodes[m.el[i][1]]) / 2)
            if k in seen:
                bad.append((n, "lies on " + seen[k]))
            seen[k] = n
    return bad


def as_data(m):
    """The frame with its loads, so that a change in either makes another design."""
    loads = {case: [round(float(w), 6) for w in rows[:, 0]] for case, rows in m.loads.items()}
    supports = {f"{line}{row}": [n, bx, by] for (line, row), (n, bx, by) in m.support.items()}
    return dict(
        nodes=m.nodes,
        elements=m.el,
        sections=m.sec,
        loads=loads,
        supports=supports,
        weights={str(k): round(sum(w for w, _, _ in v), 6) for k, v in m.mass.items()},
    )


if __name__ == "__main__":
    m = Model()
    if faults := geometry_faults(m):
        raise SystemExit(f"the frame does not fit its grid: {faults}")
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(as_data(m), f)
    print(m.n, "nodes,", len(m.el), "elements")
