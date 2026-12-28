"""Reinforced concrete design to SNI 2847:2019 (SRPMK) from the forces of frame.py. N, mm inside; kN, m outside.

One bar layout per member family; every member is then checked with it, so each row of the result is a demand over
capacity. Capacity design first: beams yield before columns, shear and joints are sized for the beams' real strength.
"""

import math
import numpy as np
from scipy.spatial import ConvexHull
import frame as fr
from project import CHOICE, STD

FC, FY = fr.P["FC"], CHOICE["steel_yield"]
A = lambda n, d: n * math.pi * d * d / 4
COVER = STD["concrete.cover"]
FAM = {  # width, height, bars top (n, d), bars bottom, hoop: legs, spacing at the ends, spacing in the middle
    "B": dict(name="Balok lantai B1", b=250, h=350, top=(4, 13), bot=(2, 13), legs=2, s1=70, s2=140),
    "K": dict(name="Balok kantilever BK", b=250, h=350, top=(4, 13), bot=(2, 13), legs=2, s1=70, s2=70),
    # 48 mm cover above and below: keeps the roof beams weak enough for columns 1.2 times stronger (18.7.3.2) at every joint. The code
    # that SNI 2847:2019 follows, ACI 318-14, makes no exception for joints at roof level
    "R": dict(name="Balok atap RB", b=250, h=350, top=(2, 13), bot=(2, 13), legs=2, s1=65, s2=130, cover=48),
    "A": dict(name="Balok anak BA", b=200, h=300, top=(2, 13), bot=(2, 13), legs=2, s1=100, s2=120),
    "S": dict(name="Sloof S1", b=250, h=500, top=(4, 13), bot=(4, 13), legs=2, s1=75, s2=150),
}
KOL = dict(b=300, n=8, d=16, hoop=10, legs=3, s1=60, s2=90, lo=550)
SLABS = dict(h=120, d=10, s=200)
HOOP = 10
deff = lambda f, d=None: f["h"] - f.get("cover", COVER) - HOOP - (d or f["top"][1]) / 2


def mn(As, d, b, fy=FY):
    a = As * fy / (0.85 * FC * b)
    et = 0.003 * (d - a / 0.85) / (a / 0.85)
    return As * fy * (d - a / 2) / 1e6, min(0.9, max(0.65, 0.65 + (et - 0.002) * 250 / 3))


def as_min(b, d):
    return max(0.25 * math.sqrt(FC) / FY, 1.4 / FY) * b * d


class Column:
    """Biaxial strength of the column by fibres; the phi surface as a convex hull in (P, Mx, My)."""

    def __init__(s, fy=FY, phi=True):
        b, c = KOL["b"], KOL["b"] / 2 - COVER - HOOP - KOL["d"] / 2
        s.bars = [(x, y) for x in (-c, 0, c) for y in (-c, 0, c) if x or y]
        ab, n = A(1, KOL["d"]), 40
        g = (np.arange(n) + 0.5) / n * b - b / 2
        gx, gy = np.meshgrid(g, g)
        gx, gy = gx.ravel(), gy.ravel()
        da = (b / n) ** 2
        bx, by = np.array(s.bars).T
        P0 = 0.85 * FC * (b * b - A(KOL["n"], KOL["d"])) + fy * A(KOL["n"], KOL["d"])
        pts = [(-(0.9 if phi else 1) * fy * A(KOL["n"], KOL["d"]) / 1e3, 0, 0)]
        for t in np.radians(np.arange(0, 360, 15)):
            u = gx * math.cos(t) + gy * math.sin(t)
            ub = bx * math.cos(t) + by * math.sin(t)
            top = u.max() + b / n / 2
            for cc in np.concatenate([np.linspace(15, 300, 58), np.linspace(320, 900, 12)]):
                conc = u > top - 0.85 * cc
                e = 0.003 * (cc - (top - ub)) / cc
                fs = np.clip(e * 2e5, -fy, fy) - np.where(ub > top - 0.85 * cc, 0.85 * FC, 0)
                f = (min(0.9, max(0.65, 0.65 + (-e.min() - 0.002) * 250 / 3))) if phi else 1
                p = 0.85 * FC * da * conc.sum() + (fs * ab).sum()
                mx, my = 0.85 * FC * da * gx[conc].sum() + (fs * ab * bx).sum(), 0.85 * FC * da * gy[conc].sum() + (fs * ab * by).sum()
                pn = f * p / 1e3
                if phi:
                    pn = min(pn, 0.65 * 0.8 * P0 / 1e3)
                pts.append((pn, f * mx / 1e6, f * my / 1e6))
        s.pts = np.array(pts)
        s.scale = np.array([500.0, 50.0, 50.0])
        s.eq = ConvexHull(s.pts / s.scale).equations

    def dcr(s, P, Mx, My):
        q = np.array([P, Mx, My]) / s.scale
        return float((s.eq[:, :3] @ q / -s.eq[:, 3]).max())

    def moment(s, P):
        """Strength about one axis at axial load P."""
        return 50 / s.ray(P)

    def ray(s, P):
        # largest m with (P, m, 0) inside the hull
        q0, d = np.array([P / s.scale[0], 0, 0]), np.array([0, 1 / s.scale[1], 0])
        num, den = -s.eq[:, 3] - s.eq[:, :3] @ q0, s.eq[:, :3] @ d
        m = min(num[den > 1e-12] / den[den > 1e-12])
        return 50 / m


def footings(m):
    """Service pressure under each footing from the spring forces; footing and soil weight included."""
    out = {}
    own = 0.3 * 24 + 0.6 * 17
    for k, (n, bx, by) in m.support.items():
        q = {}
        for nm, comb, eq in m.combos(service=True):
            u = sum(v * m.U[c][6 * n : 6 * n + 6] for c, v in comb.items())
            sp = m.spring[k]
            N, Mx, My = -sp[2] * u[2], sp[3] * u[3], sp[4] * u[4]
            wt = own * (0.6 if nm[0] == "." else 1)
            hi = N / (bx * by) + wt + abs(Mx) * 6 / (bx * by**2) + abs(My) * 6 / (by * bx**2)
            lo = 2 * (N / (bx * by) + wt) - hi
            a = q.setdefault("E" if eq else "G", [0, 1e9])
            a[0] = max(a[0], hi)
            a[1] = min(a[1], lo)
        out[k] = q
    return out


def design(m):
    _X, _rows, _ok = {}, [], True
    C, C1, Cpr = Column(), Column(phi=False), Column(fy=1.25 * FY, phi=False)
    com = [(n, m.forces(c), e, c) for n, c, e in m.combos()]
    fam = lambda n: "K" if n[0] == "K" and n[1] in "BF" else "A" if n.startswith("BA") else n[0]
    beams = []
    for n, ids in m.lines.items():
        if n[0] in "F" or n.startswith("K-"):
            continue
        F = FAM[fam(n)]
        env = {}
        for nm, f, eq, _ in com:
            st, L = m.stations(n, f)
            for t, M, V in st:
                e = env.setdefault(round(t, 3), [0, 0, 0])
                e[0] = max(e[0], M)
                e[1] = min(e[1], M)
                e[2] = max(e[2], abs(V))
        env = [(t, *v) for t, v in sorted(env.items())]
        d = deff(F) - (F["top"][1] if n[2:3].isdigit() else 0)
        Mt, Mb = -min(e[2] for e in env), max(e[1] for e in env)
        r = dict(line=n, fam=fam(n), L=round(L, 2), Mneg=Mt, Mpos=Mb, Vu=max(e[3] for e in env), env=env)
        r["cap_top"], r["cap_bot"] = (lambda q: q[0] * q[1])(mn(A(*F["top"]), d, F["b"])), (lambda q: q[0] * q[1])(mn(A(*F["bot"]), d, F["b"]))
        r["dcr_top"], r["dcr_bot"] = Mt / r["cap_top"], Mb / r["cap_bot"]
        w = [1.2 + fr.EV * fr.P["SDS"], 0.5]
        wu = sum((w[0] * m.loads["D"][i, 0] + w[1] * m.loads["L"][i, 0]) * m.k[i][2] for i in ids) / L
        if fam(n) in "BRS":
            ln = L - fr.COL
            mp = [mn(A(*F[q]), d, F["b"], 1.25 * FY)[0] for q in ("top", "bot")]
            r["Ve"] = sum(mp) / ln + wu * ln / 2
            r["ln_d"] = ln / (d / 1000)
        else:
            r["Ve"] = r["Vu"]
        Vs = A(F["legs"], HOOP) * FY * d / F["s1"] / 1e3
        Vc = 0.17 * math.sqrt(FC) * F["b"] * d / 1e3
        lim = 0.66 * math.sqrt(FC) * F["b"] * d / 1e3
        r["cap_V"] = 0.75 * (min(Vs, lim) + (0 if fam(n) in "BRS" else Vc))
        Vm = A(F["legs"], HOOP) * FY * d / F["s2"] / 1e3
        r["cap_Vmid"] = 0.75 * (min(Vm, lim) + Vc)
        r["dcr_V"] = max(r["Ve"] / r["cap_V"], r["Ve"] / r["cap_Vmid"])
        beams.append(r)
    cols = []
    for l, rw in fr.COLS:
        for seg in (1, 2):
            i = m.lines[f"K-{l}{rw}-{seg}"][0]
            H = fr.Z[seg + 1] - fr.Z[seg]
            hb = {1: (fr.TH / 2, fr.BH / 2), 2: (fr.BH / 2, fr.RH / 2)}[seg]
            worst = dict(dcr=0)
            Pr = [1e9, -1e9]
            V = 0
            for nm, f, eq, _ in com:
                q = f[i]
                P = q[0]
                Pr = [min(Pr[0], P, q[0]), max(Pr[1], P)]
                V = max(V, math.hypot(q[1], q[2]))
                for end in (0, 6):
                    # moment at the beam face, not at the axis
                    o = hb[0] / H if end == 0 else 1 - hb[1] / H
                    Mx = q[4] + (-q[10] - q[4]) * o
                    My = q[5] + (-q[11] - q[5]) * o
                    z = C.dcr(P, Mx, My)
                    if z > worst["dcr"]:
                        worst = dict(dcr=z, P=P, Mx=Mx, My=My, combo=nm)
            lu = H - sum(hb)
            Mpr = max(Cpr.moment(p) for p in np.linspace(Pr[0], Pr[1], 5))
            Ve = max(2 * Mpr / lu, V)
            d = KOL["b"] - COVER - HOOP - KOL["d"] / 2
            Vs = A(KOL["legs"], KOL["hoop"]) * FY * d / KOL["s1"] / 1e3
            cols.append(
                dict(
                    line=f"{l}{rw}",
                    seg=seg,
                    **worst,
                    Pmin=Pr[0],
                    Pmax=Pr[1],
                    Ve=Ve,
                    dcr_V=Ve / (0.75 * min(Vs, 0.66 * math.sqrt(FC) * KOL["b"] * d / 1e3)),
                    lu=lu,
                    Mn=C1.moment(Pr[0]),
                )
            )
    # strong column, weak beam, and joint shear, at every floor and roof joint, both directions
    cc = {(c["line"], c["seg"]): c for c in cols}
    joints = []
    for l, rw in fr.COLS:
        for lev, tag, fm in ((2, "B", "B"), (3, "R", "R")):
            F = FAM[fm]
            pcol = [min(C1.moment(cc[f"{l}{rw}", s]["Pmin"]), C1.moment(cc[f"{l}{rw}", s]["Pmax"])) for s in ((1, 2) if lev == 2 else (2,))]
            nb = {
                "x": [q for q in m.lines if q.startswith(f"{tag}-{rw}") and l in q[3:]],
                "y": [q for q in m.lines if q.startswith(f"{tag}-{l}") and str(rw) in q[3:]]
                + ([q for q in m.lines if lev == 2 and ((q == f"KB-{l}" and rw == 4) or (q == f"KF-{l}" and rw == 2))]),
            }
            faces4 = sum(map(len, nb.values()))
            for ax, bs in nb.items():
                if not bs:
                    continue
                d = deff(F) - (F["top"][1] if ax == "x" else 0)
                # slab bars inside the effective flange yield with the top steel (18.7.3.2)
                edge = (l in "AC") if ax == "y" else (rw == 1)
                fl = 0 if lev == 3 else (200 if edge else 600)
                top = mn(A(*F["top"]) + 2 * fl / SLABS["s"] * A(1, SLABS["d"]) * 0.5, d, F["b"])[0]
                bot = mn(A(*F["bot"]), d, F["b"])[0]
                Mb = top + (bot if len(bs) > 1 else 0)
                T = 1.25 * FY * (A(*F["top"]) + (A(*F["bot"]) if len(bs) > 1 else 0)) / 1e3
                Mpr = mn(A(*F["top"]), d, F["b"], 1.25 * FY)[0] + (mn(A(*F["bot"]), d, F["b"], 1.25 * FY)[0] if len(bs) > 1 else 0)
                Vj = T - Mpr / 3.0 * (0.5 if lev == 2 else 0)
                gam = 1.2 if faces4 >= 3 and len(bs) == 2 else 1.0
                capj = 0.85 * gam * math.sqrt(FC) * KOL["b"] ** 2 / 1e3
                joints.append(dict(joint=f"{l}{rw}", level=lev, dir=ax, SMc=sum(pcol), SMb=Mb, ratio=sum(pcol) / Mb, Vj=Vj, capj=capj, dcr_j=Vj / capj))
    # slab, per metre
    wu = 1.2 * (fr.G_FLOOR + fr.PART) + 1.6 * fr.L_H
    lx = m.X["C"] - m.X["B"]
    lx = max(lx, m.X["B"] - m.X["A"])
    wb = 1.2 * (fr.SLAB * 24 + 1.6) + 1.6 * fr.L_BAL
    ds = SLABS["h"] - STD["concrete.cover_slab"] - 15
    As = A(1, SLABS["d"]) * 1000 / SLABS["s"]
    c = mn(As, ds, 1000)
    Mu = max(wu, wb) * lx**2 / 10
    slab = dict(
        wu=max(wu, wb),
        lx=lx,
        Mu=Mu,
        cap=c[0] * c[1],
        dcr=Mu / (c[0] * c[1]),
        As=As,
        Asmin=0.0018 * 1000 * SLABS["h"],
        Vu=max(wu, wb) * lx / 2,
        capV=0.75 * 0.17 * math.sqrt(FC) * 1000 * ds / 1e3,
        h_min=lx * 1000 / 24,
    )
    # footings
    foot = []
    bear = footings(m)
    for k, (n, bx, by) in m.support.items():
        qu = 0
        Nu = 0
        for nm, f, eq, comb in com:
            u = sum(v * m.U[c][6 * n : 6 * n + 6] for c, v in comb.items())
            sp = m.spring[k]
            N, Mx, My = -sp[2] * u[2], abs(sp[3] * u[3]), abs(sp[4] * u[4])
            qu = max(qu, N / (bx * by) + 6 * Mx / (bx * by**2) + 6 * My / (by * bx**2))
            Nu = max(Nu, N)
        d = 300 - STD["concrete.cover_footing"] - 13 - 6.5
        ax = bx - 0.30 - (fr.P["GAP"] if k[0] in "AC" else (bx - 0.3) / 2)
        ay = (by - 0.3) / 2
        Mu = qu * max(ax, ay) ** 2 / 2
        cp = mn(A(1, 13) * 1000 / 150, d, 1000)
        Vu = qu * max(0, max(ax, ay) - d / 1000)
        bo = 2 * (300 + d) + 2 * (300 + d) if k[0] == "B" else 2 * (300 + d / 2 + fr.P["GAP"] * 1000) + (300 + d)
        Vp = Nu
        capP = 0.75 * 0.33 * math.sqrt(FC) * bo * d / 1e3 * (1 if k[0] == "B" else 0.6)
        G, E = bear[k]["G"], bear[k]["E"]
        foot.append(
            dict(
                foot=f"{k[0]}{k[1]}",
                bx=bx,
                by=by,
                qG=G[0],
                qE=E[0],
                qmin=min(G[1], E[1]),
                dcr_G=G[0] / fr.P["QA"],
                dcr_E=E[0] / (CHOICE["soil_pressure_in_an_earthquake"] * fr.P["QA"]),
                qu=qu,
                Mu=Mu,
                dcr_M=Mu / (cp[0] * cp[1]),
                dcr_V=Vu / (0.75 * 0.17 * math.sqrt(FC) * d),
                dcr_P=Vp / capP,
            )
        )
    return dict(beams=beams, cols=cols, joints=joints, slab=slab, foot=foot, C=C)


def details(m):
    """Geometry rules that do not depend on forces: (clause, what, value, limit, ok)."""
    out = []

    def rule(cl, what, v, lim, ok):
        out.append((cl, what, v, lim, bool(ok)))

    b = KOL["b"]
    rho = A(KOL["n"], KOL["d"]) / b**2
    bc = b - 2 * COVER
    ach = bc**2
    rule("18.7.2.1", "Dimensi kolom terkecil", f"{b} mm", f">= {STD['concrete.least_column']} mm", b >= STD["concrete.least_column"])
    rule(
        "18.7.4.1",
        "Rasio tulangan kolom",
        f"{rho:.2%}",
        f"{STD['concrete.column_steel_least']:.0%} - {STD['concrete.column_steel_most']:.0%}",
        STD["concrete.column_steel_least"] <= rho <= STD["concrete.column_steel_most"],
    )
    hx = (b - 2 * (COVER + HOOP) - KOL["d"]) / 2
    so = min(150, max(100, 100 + (350 - hx) / 3))
    lim = min(b / 4, 6 * KOL["d"], so)
    rule("18.7.5.3", "Spasi sengkang kolom di daerah lo", f"{KOL['s1']} mm", f"<= {lim:.0f} mm", KOL["s1"] <= lim)
    ash = max(0.3 * (b * b / ach - 1), 0.09) * FC / FY * KOL["s1"] * bc
    rule("18.7.5.4", "Luas sengkang pengekang Ash", f"{A(KOL['legs'], KOL['hoop']):.0f} mm2", f">= {ash:.0f} mm2", A(KOL["legs"], KOL["hoop"]) >= ash)
    rule("18.7.5.5", "Spasi sengkang kolom di luar lo", f"{KOL['s2']} mm", f"<= {min(6 * KOL['d'], 150)} mm", KOL["s2"] <= min(6 * KOL["d"], 150))
    lo = max(b, (fr.Z[2] - fr.Z[1]) * 1000 / 6, 450)
    rule("18.7.5.1", "Panjang daerah lo", f"{KOL['lo']} mm", f">= {lo:.0f} mm", KOL["lo"] >= lo)
    for k in "BRS":
        F = FAM[k]
        d = deff(F) - F["top"][1]
        db = min(F["top"][1], F["bot"][1])
        rule(
            "18.6.2.1",
            f"{F['name']}: lebar",
            f"{F['b']} mm",
            f">= {max(STD['concrete.least_beam_width'], 0.3 * F['h']):.0f} mm",
            F["b"] >= max(STD["concrete.least_beam_width"], 0.3 * F["h"]),
        )
        rule(
            "18.6.3.1",
            f"{F['name']}: tulangan minimum tiap sisi",
            f"{min(A(*F['top']), A(*F['bot'])):.0f} mm2",
            f">= {as_min(F['b'], d):.0f} mm2",
            min(A(*F["top"]), A(*F["bot"])) >= as_min(F["b"], d),
        )
        rule(
            "18.6.3.2",
            f"{F['name']}: M+ tumpuan / M- tumpuan",
            f"{mn(A(*F['bot']), d, F['b'])[0] / mn(A(*F['top']), d, F['b'])[0]:.2f}",
            ">= 0.50",
            A(*F["bot"]) >= 0.5 * A(*F["top"]),
        )
        lim = min(d / 4, 6 * db, 150)
        rule("18.6.4.4", f"{F['name']}: spasi sengkang daerah 2h", f"{F['s1']} mm", f"<= {lim:.0f} mm", F["s1"] <= lim)
        rule("18.6.4.6", f"{F['name']}: spasi sengkang tengah", f"{F['s2']} mm", f"<= {d / 2:.0f} mm", F["s2"] <= d / 2)
    rule(
        "18.8.2.3",
        "Lebar joint / diameter tulangan balok",
        f"{b / 13:.1f}",
        f">= {STD['concrete.joint_width_in_bar_diameters']}",
        b >= STD["concrete.joint_width_in_bar_diameters"] * 13,
    )
    ldh = max(FY * 13 / (5.4 * math.sqrt(FC)), 8 * 13, 150)
    rule("18.8.5.1", "Panjang kait ldh tersedia (D13)", f"{b - COVER - HOOP} mm", f">= {ldh:.0f} mm", b - COVER - HOOP >= ldh)
    dc = KOL["d"]
    need = FY * dc / (5.4 * math.sqrt(FC))
    have = fr.RH * 1000 - FAM["R"]["cover"] - HOOP - 2 * 13 - dc  # lowest hook of the column tops
    rule("18.8.5.1", "Panjang kait ldh tulangan kolom di ring balok (D16)", f"{have:.0f} mm", f">= {need:.0f} mm", have >= need)
    D_ = design(m)
    j_ = min(D_["joints"], key=lambda r: r["ratio"])
    rule(
        "18.7.3.2",
        f"Kolom kuat balok lemah, joint terlemah {j_['joint']} ({'atap' if j_['level'] == 3 else 'lt 2'}, arah {j_['dir']})",
        f"{j_['ratio']:.2f}",
        f">= {STD['concrete.column_over_beam']:.2f}",
        j_["ratio"] >= STD["concrete.column_over_beam"],
    )
    rule("25.3.1", "Kait 180 derajat D16 muat di inti kolom", f"{8 * dc} mm", f"<= {b - 2 * (COVER + HOOP)} mm", 8 * dc <= b - 2 * (COVER + HOOP))
    lap = 1.3 * FY * dc / (2.1 * math.sqrt(FC))
    rule("25.5.2.1", "Sambungan lewatan kolom kelas B (D16)", "850 mm", f">= {lap:.0f} mm", 850 >= lap)
    d = m.drift()
    lim = STD["seismic.drift_limit"] / RHO
    for a in "xy":
        rule(
            "1726: 7.12.1.1", f"Simpangan antar tingkat arah {a}", f"{max(d[a]['s1'], d[a]['s2']):.4f} h", f"<= {lim:.4f} h", max(d[a]["s1"], d[a]["s2"]) <= lim
        )
    rule("1726: 7.12.3", "Jarak ke garis batas (arah x)", f"{fr.P['GAP'] * 1000:.0f} mm", f">= {d['x']['d3'] * 1000:.0f} mm", fr.P["GAP"] >= d["x"]["d3"])
    return out


RHO = fr.RHO

if __name__ == "__main__":
    m = fr.Model().solve()
    D = design(m)
    pick = lambda rows, *k: max(((r[q], r.get("line") or r.get("foot") or r.get("joint"), q) for r in rows for q in k))
    print("V", round(m.V, 1), "Ax", m.tors)
    for f in "BKRAS":
        g = [r for r in D["beams"] if r["fam"] == f]
        for q in ("dcr_top", "dcr_bot", "dcr_V"):
            v = max(g, key=lambda r: r[q])
            print(f, q, round(v[q], 2), v["line"], end=" | ")
        print()
    print("cols", pick(D["cols"], "dcr"), pick(D["cols"], "dcr_V"), "P", min(c["Pmin"] for c in D["cols"]), max(c["Pmax"] for c in D["cols"]))
    j = min(D["joints"], key=lambda r: r["ratio"])
    print("SCWB", {k: j[k] for k in ("joint", "level", "dir", "SMc", "SMb", "ratio")}, "joint shear", pick(D["joints"], "dcr_j"))
    print("slab", {k: round(v, 2) for k, v in D["slab"].items()})
    for r in D["foot"]:
        print({k: (round(float(v), 2) if not isinstance(v, str) else v) for k, v in r.items()})
    R = details(m)
    print(
        "Clauses of SNI 2847:2019 unless another standard is named. Known: read = in the text of the standard, quoted = in a paper that quotes it, family = from ACI 318-14, not looked up in the SNI."
    )
    for r in R:
        seismic = r[0].startswith("1726")
        known = STD.clause_known("SNI 1726:2019" if seismic else "SNI 2847:2019", r[0].split(": ")[-1])
        print("ok  " if r[-1] else "FAIL", *r[:-1], known, sep=" | ")
    over = [(k, max(v for q, v in r.items() if q.startswith("dcr"))) for k, rows in D.items() if isinstance(rows, list) for r in rows]
    worst = {k: round(float(max(v for q, v in over if q == k)), 2) for k in dict(over)}
    bad = [r for r in R if not r[-1]] + [k for k, v in worst.items() if v > 1]
    print(len(R), "rules,", len(bad), "broken; highest demand over capacity", worst)
    raise SystemExit(bool(bad))
