"""The frame of one half in three dimensions, with the raft it stands on and the soil as springs. Linear, static. kN and m.

Six columns, all in the side walls, so that no room has one inside. Floor and roof beams in both directions. The raft is a grillage of
strips, and under every crossing the soil pushes as much as it is pressed, and never pulls. Both halves are the same, so one is calculated:
with a floor over the opening of the stair and with the load of a stair as well, so that it holds for either.
"""

import json
import math
import sys

import numpy as np
import scipy.sparse as sp
from levels import BACK, BALCONY, COL, EDGE, FRONT, GAP, LINES, ROOF, ROWS, SLAB1, SLAB2, STAIR
from project import CHOICE, PLOT, STD
from scipy.sparse.linalg import splu

P = dict(SDS=PLOT["SDS"], SD1=PLOT["SD1"], QA=PLOT["soil_pressure"], KS=PLOT["soil_spring"], GAP=GAP, FC=CHOICE["concrete_strength"])
R_, CD, IE, RHO, EV = (STD["seismic." + k] for k in ("response_modification", "deflection_amplification", "importance", "redundancy", "vertical_share_of_sds"))
# name: width, height, share of the stiffness that is left after cracking (SNI 2847:2019, table 6.6.3.1.1(a))
SECTIONS = {"col": (COL, COL, 0.70), "B": (0.30, 0.45, 0.35), "A": (0.25, 0.40, 0.35), "T": (0.25, 0.40, 0.35), "R": (0.25, 0.40, 0.35)}
SLAB = 0.13
RAFT = 0.20
RIB = (0.40, 0.70)  # raft included
EDGE_OF_RAFT = (0.05, 0.60)  # it ends this far from the lines at the sides, and reaches this far beyond the floor above, in front and behind
RIBS = (5.35, 9.40)  # further ribs across, besides those under the columns, that spread the load of the edges
Z = {"raft": SLAB1 - RAFT / 2, "floor": SLAB2 - SECTIONS["B"][1] / 2, "roof": ROOF - SECTIONS["R"][1] / 2}
G_FLOOR, PARTITIONS, G_ROOF, G_DECK = SLAB * 24 + 1.2, 1.0, 1.0, 1.0  # floor: slab, screed, tile, ceiling, services. roof: sheet, truss, ceiling, sun panels
G_STAIR = 1.0  # a stair of steel and timber, that can be put in and taken out
L_FLOOR, L_BALCONY, L_STAIR, L_ROOF = (STD["load." + k] for k in ("floor", "balcony", "stair", "roof"))
WALL, LIGHT = 1.3, 0.5  # light blocks of 100 mm, plastered on both sides, and the cladding of the gable under the roof, kPa
ROOF_RISE = 0.105  # the roof falls to the street by this much in each metre
E_OF = lambda fc: 4700 * math.sqrt(fc) * 1000


class Frame:
    def __init__(s, **other):
        s.P = dict(P, **other)
        s.E = E_OF(s.P["FC"])
        s.nodes, s.index, s.el, s.lines = [], {}, [], {}
        s.w = {c: {} for c in ("D", "L", "Lr")}  # {case: {element: kN/m, downwards}}
        s.at = {c: {} for c in ("D", "L", "Lr")}  # {case: {node: kN, downwards}}
        s.mass = {"floor": [], "roof": []}
        s.geometry()
        s.loading()

    # ---- geometry
    def node(s, *p):
        k = tuple(round(float(v), 4) for v in p)
        if k not in s.index:
            s.index[k] = len(s.nodes)
            s.nodes.append(k)
        return s.index[k]

    def line(s, name, kind, a, b, cuts=(), step=0.3):
        a, b = np.array(a, float), np.array(b, float)
        L = np.linalg.norm(b - a)
        face = COL / 2 / L
        must = sorted(
            {0.0, 1.0, *(t for t in (float((np.array(c) - a) @ (b - a)) / L**2 for c in cuts) if 0.001 < t < 0.999)}
            | ({face, 1 - face} if kind != "col" else set())
        )
        ts = [0.0]
        for t0, t1 in zip(must, must[1:]):
            n = max(1, round((t1 - t0) * L / step))
            ts += [t0 + (t1 - t0) * k / n for k in range(1, n + 1)]
        if kind == "col":
            ts = [0.0, 1.0]
        s.lines[name] = []
        for t0, t1 in zip(ts, ts[1:]):
            s.lines[name].append(len(s.el))
            s.el.append((s.node(*(a + (b - a) * t0)), s.node(*(a + (b - a) * t1)), kind))

    def geometry(s):
        X, Y = LINES, ROWS
        for l in X:
            for r in Y:
                s.line(f"K-{l}{r}-1", "col", (X[l], Y[r], Z["raft"]), (X[l], Y[r], Z["floor"]))
                s.line(f"K-{l}{r}-2", "col", (X[l], Y[r], Z["floor"]), (X[l], Y[r], Z["roof"]))
        z = Z["floor"]
        for r in Y:
            s.line(f"B-{r}", "B", (X["A"], Y[r], z), (X["B"], Y[r], z), cuts=[(STAIR[0], Y[r], z)] if r == 2 else ())
            s.line(f"R-{r}", "R", (X["A"], Y[r], Z["roof"]), (X["B"], Y[r], Z["roof"]))
        for l in X:
            for a, b in ((1, 2), (2, 3)):
                s.line(f"B-{l}{a}{b}", "B", (X[l], Y[a], z), (X[l], Y[b], z), cuts=[(X[l], EDGE, z)] if a == 2 else ())
                s.line(f"R-{l}{a}{b}", "R", (X[l], Y[a], Z["roof"]), (X[l], Y[b], Z["roof"]))
        s.line("A-1", "A", (X["A"], EDGE, z), (X["B"], EDGE, z), cuts=[(STAIR[0], EDGE, z)])
        s.line("T-1", "T", (STAIR[0], Y[2], z), (STAIR[0], EDGE, z))
        # the raft: strips about 0.6 m wide, on lines that pass under the columns
        cut = lambda pts, step: sorted({round(float(v), 4) for a, b in zip(pts, pts[1:]) for v in np.linspace(a, b, max(1, round((b - a) / step)) + 1)})
        (u0, u1), (y0, y1) = s.outline = (EDGE_OF_RAFT[0], 6 - EDGE_OF_RAFT[0]), (FRONT - EDGE_OF_RAFT[1], BACK + EDGE_OF_RAFT[1])
        s.us = cut([u0 + 0.05, X["A"], X["B"], u1 - 0.05], 0.6)
        s.ys = cut(sorted([y0 + 0.05, *Y.values(), *RIBS, y1 - 0.05]), 0.6)

        def share(q, lo, hi):
            """How wide the strip on each line is: half way to its neighbours, or to the edge."""
            edges = [lo, *((a + b) / 2 for a, b in zip(q, q[1:])), hi]
            return {v: b - a for v, a, b in zip(q, edges, edges[1:])}

        s.bu, s.by = share(s.us, u0, u1), share(s.ys, y0, y1)
        s.ribs_u, s.ribs_y = tuple(X.values()), (*Y.values(), *RIBS)
        s.soil = {}
        for i, u in enumerate(s.us):
            for y0, y1 in zip(s.ys, s.ys[1:]):
                s.strip(f"G-u{i}", (u, y0), (u, y1), s.bu[u], u in s.ribs_u)
        for i, y in enumerate(s.ys):
            for u0, u1 in zip(s.us, s.us[1:]):
                s.strip(f"G-y{i}", (u0, y), (u1, y), s.by[y], y in s.ribs_y)
        for u in s.us:
            for y in s.ys:
                s.soil[s.node(u, y, Z["raft"])] = s.bu[u] * s.by[y]
        s.n = len(s.nodes)

    def strip(s, name, a, b, wide, rib):
        s.lines.setdefault(name, []).append(len(s.el))
        s.el.append((s.node(*a, Z["raft"]), s.node(*b, Z["raft"]), ("rib" if rib else "raft", round(wide, 4))))

    def section(s, kind):
        """width, height, area, inertia upright, inertia flat, torsion"""
        if isinstance(kind, tuple):
            name, b = kind
            if name == "raft":
                i = 0.25 * b * RAFT**3 / 12  # cracked slab, 0.25 of the whole
                return b, RAFT, b * RAFT, i, 0.25 * RAFT * b**3 / 12, 0.1 * b * RAFT**3 / 3
            w, h = RIB
            a1, a2 = b * RAFT, w * (h - RAFT)
            yc = (a1 * RAFT / 2 + a2 * (RAFT + (h - RAFT) / 2)) / (a1 + a2)
            i = b * RAFT**3 / 12 + a1 * (yc - RAFT / 2) ** 2 + w * (h - RAFT) ** 3 / 12 + a2 * (RAFT + (h - RAFT) / 2 - yc) ** 2
            return b, h, a1 + a2, 0.35 * i, 0.35 * RAFT * b**3 / 12, 0.1 * (b * RAFT**3 + (h - RAFT) * w**3) / 3
        b, h, f = SECTIONS[kind]
        lo, hi = min(b, h), max(b, h)
        return b, h, b * h, f * b * h**3 / 12, f * h * b**3 / 12, 0.2 * hi * lo**3 * (1 / 3 - 0.21 * lo / hi)

    # ---- loads
    def load(s, case, name, f, lo=-99, hi=99, mass=()):
        """f(c): kN/m downwards along a beam, c being u or y. mass: [(level, share)]"""
        for i in s.lines[name]:
            p, q = np.array(s.nodes[s.el[i][0]]), np.array(s.nodes[s.el[i][1]])
            ax = int(abs(q[1] - p[1]) > abs(q[0] - p[0]))
            c0, c1 = sorted((p[ax], q[ax]))
            a, b = max(c0, lo), min(c1, hi)
            if b <= a:
                continue
            w = f((a + b) / 2) * (b - a) / (c1 - c0)
            s.w[case][i] = s.w[case].get(i, 0) + w
            for level, part in mass:
                s.mass[level].append((w * (c1 - c0) * part, *((p + q) / 2)[:2]))

    def panel(s, case, q, u0, u1, y0, y1, sides, mass=()):
        """A slab that carries to the beams around it. sides: the beams at u0, u1, y0, y1, with None where there is none"""
        lu, ly = u1 - u0, y1 - y0
        both = any(sides[:2]) and any(sides[2:])
        for name in sides[:2]:
            if name:
                s.load(case, name, (lambda y: q * min(y - y0, y1 - y, lu / 2)) if both else (lambda y: q * lu / 2), y0, y1, mass)
        for name in sides[2:]:
            if name:
                s.load(case, name, (lambda u: q * min(u - u0, u1 - u, ly / 2)) if both else (lambda u: q * ly / 2), u0, u1, mass)

    def loading(s):
        X, Y, floor, roof = LINES, ROWS, [("floor", 1.0)], [("roof", 1.0)]
        half = [("floor", 0.5), ("roof", 0.5)]
        for name, ids in s.lines.items():
            kind = s.el[ids[0]][2]
            if kind in ("B", "A", "T", "R"):
                b, h, _ = SECTIONS[kind]
                s.load("D", name, lambda c: 24 * b * (h - (0 if kind == "R" else SLAB)), mass=roof if kind == "R" else floor)
        g = G_FLOOR + PARTITIONS
        rooms = [
            (X["A"], X["B"], Y[1], Y[2], ("B-A12", "B-B12", "B-1", "B-2")),
            (X["A"], STAIR[0], Y[2], EDGE, ("B-A23", "T-1", "B-2", "A-1")),
            (X["A"], X["B"], EDGE, Y[3], ("B-A23", "B-B23", "A-1", "B-3")),
        ]
        for u0, u1, y0, y1, sides in rooms:
            s.panel("D", g, u0, u1, y0, y1, sides, floor)
            s.panel("L", L_FLOOR, u0, u1, y0, y1, sides)
        deck = (
            STAIR[0],
            X["B"],
            Y[2],
            EDGE,
            (None, None, "B-2", "A-1"),
        )  # nothing lies there today; the load stays, for the case that somebody lays a floor into the opening
        s.panel("D", G_DECK, *deck, floor)
        s.panel("L", L_FLOOR, *deck)
        s.load("D", "T-1", lambda y: G_STAIR * 1.2)  # and the upper end of a stair, at the same time
        s.load("L", "T-1", lambda y: L_STAIR * 1.2)
        gb = SLAB * 24 + 1.6
        s.load("D", "B-1", lambda u: gb * (FRONT - BALCONY + COL / 2), mass=floor)
        s.load("L", "B-1", lambda u: L_BALCONY * (FRONT - BALCONY + COL / 2))
        for l in X:  # the strip of slab outside the lines
            for a in ("12", "23"):
                s.load("D", f"B-{l}{a}", lambda y: g * COL / 2, mass=floor)
                s.load("L", f"B-{l}{a}", lambda y: L_FLOOR * COL / 2)
        up = Z["roof"] - Z["floor"] - 0.45
        for n in ("B-A12", "B-A23", "B-B12", "B-B23", "B-1", "B-3"):
            s.load("D", n, lambda c: WALL * up, mass=half)
        side = (X["B"] - X["A"]) / 2 + 0.2
        for l in X:
            for a in ("12", "23"):
                s.load("D", f"R-{l}{a}", lambda y: G_ROOF * side + LIGHT * (0.15 + ROOF_RISE * (y - FRONT)), mass=roof)
                s.load("Lr", f"R-{l}{a}", lambda y: L_ROOF * side)
        for r, wide in ((1, 0.9), (3, 0.9)):
            s.load("D", f"R-{r}", lambda u: G_ROOF * wide / 2 + LIGHT * (0.15 + ROOF_RISE * (Y[r] - FRONT)), mass=roof)
        # columns, at their upper ends
        w = 24 * COL**2
        h1, h2 = Z["floor"] - SLAB1, Z["roof"] - Z["floor"]
        for l in X:
            for r in Y:
                for level, down, m in (("floor", h1, (h1 + h2) / 2), ("roof", h2, h2 / 2)):
                    n = s.node(X[l], Y[r], Z[level])
                    s.at["D"][n] = s.at["D"].get(n, 0) + w * down
                    s.mass[level].append((w * m, X[l], Y[r]))
        # on the raft: itself, its floor, partitions, walls around the ground floor, and people
        low = Z["floor"] - SLAB1 - 0.45
        for n, a in s.soil.items():
            u, y, _ = s.nodes[n]
            s.at["D"][n] = s.at["D"].get(n, 0) + a * (RAFT * 24 + 1.2 + 1.0)
            s.at["L"][n] = a * L_FLOOR
        for u in s.us:
            for y in s.ys:
                n = s.node(u, y, Z["raft"])
                ribs = (u in s.ribs_u) * s.by[y] + (y in s.ribs_y) * s.bu[u]
                s.at["D"][n] += 24 * RIB[0] * (RIB[1] - RAFT) * ribs
                if u in X.values() and y > 4.4:
                    s.at["D"][n] += WALL * low * s.by[y]
                if y == Y[3] or abs(y - 5.05) == min(abs(v - 5.05) for v in s.ys):
                    s.at["D"][n] += WALL * low * s.bu[u]
        s.mass["floor"] += [(WALL * low / 2 * 7.6, X[l], 8.8) for l in X] + [(WALL * low / 2 * 5.8, 3.0, y) for y in (5.05, Y[3])]

    # ---- stiffness and solution
    def stiffness(s, i):
        a, b, kind = s.el[i]
        p, q = np.array(s.nodes[a]), np.array(s.nodes[b])
        L = np.linalg.norm(q - p)
        x = (q - p) / L
        ref = np.array([1.0, 0, 0]) if abs(x[2]) > 0.99 else np.array([0, 0, 1.0])
        z = ref - x * (ref @ x)
        z /= np.linalg.norm(z)
        y = np.cross(z, x)
        _, _, A, Iy, Iz, J = s.section(kind)
        E, G = s.E, s.E / 2.4
        K = np.zeros((12, 12))
        for j, v in ((0, E * A / L), (3, G * J / L)):
            K[j, j] = K[j + 6, j + 6] = v
            K[j, j + 6] = K[j + 6, j] = -v
        for I, (t, r), sg in ((Iz, (1, 5), 1), (Iy, (2, 4), -1)):
            k1, k2, k3, k4 = 12 * E * I / L**3, 6 * E * I / L**2 * sg, 4 * E * I / L, 2 * E * I / L
            d = [t, r, t + 6, r + 6]
            K[np.ix_(d, d)] += np.array([[k1, k2, -k1, k2], [k2, k3, -k2, k4], [-k1, -k2, k1, -k2], [k2, k4, -k2, k3]])
        return K, np.kron(np.eye(4), np.vstack([x, y, z])), L

    @staticmethod
    def clamped(L, w):
        """End forces of a clamped beam under w downwards."""
        return np.array([0, 0, w * L / 2, 0, -w * L * L / 12, 0, 0, 0, w * L / 2, 0, w * L * L / 12, 0])

    dofs = staticmethod(lambda a, b: [6 * a + j for j in range(6)] + [6 * b + j for j in range(6)])

    def solve(s):
        nd = 6 * s.n
        s.k = [s.stiffness(i) for i in range(len(s.el))]
        rows, cols, vals = [], [], []
        for (a, b, _), (k, T, _) in zip(s.el, s.k):
            d = s.dofs(a, b)
            rows += np.repeat(d, 12).tolist()
            cols += d * 12
            vals += (T.T @ k @ T).ravel().tolist()
        s.K0 = sp.csr_matrix(sp.coo_matrix((vals, (rows, cols)), shape=(nd, nd)))
        s.W = {l: sum(m[0] for m in s.mass[l]) for l in s.mass}
        s.CM = {l: tuple(sum(m[0] * m[j] for m in s.mass[l]) / s.W[l] for j in (1, 2)) for l in s.mass}
        if bad := faults(s):
            raise SystemExit("; ".join(bad))
        s.level = {i: l for i, p in enumerate(s.nodes) for l in s.mass if abs(p[2] - Z[l]) < 1e-6}
        free = [6 * i + j for i in range(s.n) for j in range(6) if not (i in s.level and j in (0, 1, 5))]
        s.m0 = len(free)
        C = sp.lil_matrix((nd, s.m0 + 6))
        for c, d in enumerate(free):
            C[d, c] = 1
        s.master = {"floor": s.m0, "roof": s.m0 + 3}
        for i, l in s.level.items():  # each floor moves as one plate
            c = s.master[l]
            dx, dy = s.nodes[i][0] - s.CM[l][0], s.nodes[i][1] - s.CM[l][1]
            for j, col, v in ((0, 0, 1), (0, 2, -dy), (1, 1, 1), (1, 2, dx), (5, 2, 1)):
                C[6 * i + j, c + col] = v
        s.C = C.tocsr()
        s.lu = s.factor(set())
        # earthquake
        hn = ROOF - SLAB1
        s.T = STD["seismic.period_ct"] * hn ** STD["seismic.period_x"]
        s.Cs = max(
            min(s.P["SDS"] / (R_ / IE), s.P["SD1"] / (s.T * R_ / IE)),
            STD["seismic.least_coefficient_share_of_sds"] * s.P["SDS"] * IE,
            STD["seismic.least_coefficient"],
        )
        s.V = s.Cs * sum(s.W.values())
        h = {"floor": SLAB2 - SLAB1, "roof": ROOF - SLAB1}
        den = sum(s.W[l] * h[l] for l in h)
        s.Fx = {l: s.V * s.W[l] * h[l] / den for l in h}
        s.F = {}
        for c in s.w:
            f = np.zeros(nd)
            for i, w in s.w[c].items():
                f[s.dofs(*s.el[i][:2])] -= s.k[i][1].T @ s.clamped(s.k[i][2], w)
            for n, w in s.at[c].items():
                f[6 * n + 2] -= w
            s.F[c] = s.C.T @ f
        size = (6 - 2 * GAP, BACK - FRONT)
        ecc = STD["seismic.accidental_eccentricity"]
        for c, j in (("x", 0), ("y", 1)):
            f, t = np.zeros(s.m0 + 6), np.zeros(s.m0 + 6)
            for l, m in s.master.items():
                f[m + j], t[m + 2] = s.Fx[l], s.Fx[l] * ecc * size[1 - j]
            s.F["E" + c], s.F["T" + c] = f, t
        s.U = {c: s.C @ s.lu.solve(f) for c, f in s.F.items()}
        s.twist = {}
        corners = [(GAP, FRONT), (6 - GAP, FRONT), (GAP, BACK), (6 - GAP, BACK)]
        for c, j in (("x", 0), ("y", 1)):
            worst = 0
            for l, m in s.master.items():
                for sg in (1, -1):
                    q = s.lu.solve(s.F["E" + c] + sg * s.F["T" + c])[m : m + 3]
                    e = [abs(q[j] + (-(y - s.CM[l][1]) if j == 0 else (x - s.CM[l][0])) * q[2]) for x, y in corners]
                    worst = max(worst, max(e) / ((max(e) + min(e)) / 2))
            s.twist[c] = (worst, min(3, max(1, (worst / STD["seismic.torsion_threshold"]) ** 2)))
            s.F["T" + c] = s.F["T" + c] * s.twist[c][1]
            s.U["T" + c] = s.U["T" + c] * s.twist[c][1]
        s.f = {c: s.ends(U, s.w.get(c, {})) for c, U in s.U.items()}
        return s

    def factor(s, lifted):
        """The soil only pushes: springs in `lifted` are left out."""
        K = s.K0.tolil(copy=True)
        for n, a in s.soil.items():
            K[6 * n + 2, 6 * n + 2] += 0 if n in lifted else s.P["KS"] * a
            for j in (0, 1):
                K[6 * n + j, 6 * n + j] += 0.5 * s.P["KS"] * a  # friction; nothing in the frame hangs on its value
        return splu((s.C.T @ K.tocsr() @ s.C).tocsc())

    def ends(s, U, w=None):
        out = np.zeros((len(s.el), 12))
        for i, (a, b, _) in enumerate(s.el):
            k, T, L = s.k[i]
            out[i] = k @ (T @ U[s.dofs(a, b)])
            if w and i in w:
                out[i] += s.clamped(L, w[i])
        return out

    # ---- what is asked of it
    def combos(s, service=False):
        """[(name, {case: factor}, is it an earthquake)]: all of one direction with 30 % of the other, and both ways of twisting"""
        quakes, other = [], STD["seismic.other_direction"]
        for mx, my in ((1, other), (other, 1)):
            for sx in (1, -1):
                for sy in (1, -1):
                    for st in (1, -1):
                        quakes.append({"Ex": mx * sx, "Ey": my * sy, ("Tx" if mx == 1 else "Ty"): st})
        ev = EV * s.P["SDS"]
        if service:
            out = [("D+L", dict(D=1, L=1), 0), ("D+Lr", dict(D=1, Lr=1), 0), ("D+0.75L+0.75Lr", dict(D=1, L=0.75, Lr=0.75), 0)]
            for q in quakes:
                q = {k: 0.7 * v for k, v in q.items()}
                out += [("D+0.7E", {"D": 1 + 0.7 * ev, **q}, 1), ("0.6D+0.7E", {"D": 0.6 - 0.7 * ev, **q}, 1)]
            return out
        out = [("1.4D", dict(D=1.4), 0), ("1.2D+1.6L+0.5Lr", dict(D=1.2, L=1.6, Lr=0.5), 0), ("1.2D+L+1.6Lr", dict(D=1.2, L=1, Lr=1.6), 0)]
        for q in quakes:
            q = {k: RHO * v for k, v in q.items()}
            out += [("1.2D+0.5L+E", {"D": 1.2 + ev, "L": 0.5, **q}, 1), ("0.9D+E", {"D": 0.9 - ev, **q}, 1)]
        return out

    def pressure(s, comb):
        """Pressure on the soil at each crossing in kPa, after the raft has lifted where it wants to. Returns also the moments of the strips."""
        f, lifted = sum(v * s.F[c] for c, v in comb.items()), set()
        for _ in range(25):
            U = s.C @ (s.lu if not lifted else s.factor(lifted)).solve(f)
            pulls = {n for n in s.soil if n not in lifted and U[6 * n + 2] > 1e-9}
            back = {n for n in lifted if U[6 * n + 2] < 0}
            if not pulls and not back:
                break
            lifted = (lifted | pulls) - back
        return {n: max(0.0, -s.P["KS"] * U[6 * n + 2]) for n in s.soil}, U, len(lifted) / len(s.soil)

    def forces(s, comb):
        return sum(v * s.f[c] for c, v in comb.items())

    def stations(s, name, f):
        """[(distance, moment with + for sagging, shear)] between the faces of the columns, and the length between axes"""
        out, t = [], 0.0
        for i in s.lines[name]:
            L = s.k[i][2]
            out += [(t, f[i][4], f[i][2]), (t + L, -f[i][10], -f[i][8])]
            t += L
        lo = 0 if name[0] in "T" else COL / 2 - 1e-3
        return [q for q in out if lo <= q[0] <= t - lo], t

    def drift(s):
        """Leaning of each storey in the design earthquake, and how far each floor moves at its edges"""
        out = {}
        for c, j in (("x", 0), ("y", 1)):
            d = {l: max(abs(s.U["E" + c][6 * i + j]) + abs(s.U["T" + c][6 * i + j]) for i, k in s.level.items() if k == l) * CD / IE for l in s.mass}
            out[c] = dict(
                floor=d["floor"], roof=d["roof"], lower=d["floor"] / (Z["floor"] - Z["raft"]), upper=(d["roof"] - d["floor"]) / (Z["roof"] - Z["floor"])
            )
        return out


def faults(m):
    """What would make the calculation tell about another building than the one that is drawn."""
    out = []
    for u in m.ribs_u:
        for a, b, kind in m.el:
            if isinstance(kind, tuple) and m.nodes[a][0] == m.nodes[b][0] == round(u, 4) and kind[0] != "rib":
                out.append(f"the raft has no rib at u = {u}")
    for y in m.ribs_y:
        found = [kind for a, b, kind in m.el if isinstance(kind, tuple) and m.nodes[a][1] == m.nodes[b][1] == round(y, 4)]
        out += [] if found and all(k[0] == "rib" for k in found) else [f"the raft has no rib at y = {y}"]
    if sum(k == "col" for *_, k in m.el) != len(LINES) * len(ROWS) * 2:
        out.append("columns are missing")
    (u0, u1), (y0, y1) = m.outline
    if abs(sum(m.soil.values()) - (u1 - u0) * (y1 - y0)) > 1e-6:
        out.append("the soil under the raft is not as large as the raft")
    return sorted(set(out))


def as_data(m):
    r = lambda d: {str(k): round(float(v), 6) for k, v in d.items()}
    return dict(
        nodes=m.nodes,
        elements=m.el,
        sections=SECTIONS,
        raft=RAFT,
        rib=RIB,
        beams={c: r(v) for c, v in m.w.items()},
        points={c: r(v) for c, v in m.at.items()},
        soil=r(m.soil),
        mass={k: round(sum(w for w, *_ in v), 6) for k, v in m.mass.items()},
    )


if __name__ == "__main__":
    m = Frame()
    if bad := faults(m):
        raise SystemExit("; ".join(bad))
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(as_data(m), f)
    print(m.n, "nodes,", len(m.el), "pieces; weight", {k: round(sum(w for w, *_ in v)) for k, v in m.mass.items()}, "kN")
