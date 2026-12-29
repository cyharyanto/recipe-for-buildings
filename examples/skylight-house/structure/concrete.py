"""Concrete to SNI 2847:2019, special moment frame (SRPMK), from the forces of frame.py. N and mm inside, kN and m outside.

  python3 concrete.py            every rule with its value and its limit. Fails when one is broken or when nobody thought about something
  python3 concrete.py range      how far soil and earthquake may differ from what was assumed before a rule breaks

One layout of bars for each kind of member, and every member is checked with it. Beams yield before columns, and shear follows from what the
bars can really give. Formulas follow ACI 318-14, which the standard is based on. Method and several formulas come from the twin house.
"""

import math
import sys

import actions
import frame as fr
import numpy as np
from actions import Open, Rule, Small
from levels import GAP, ROWS
import openings
from project import CHOICE, STD
from scipy.spatial import ConvexHull

FC, FY = CHOICE["concrete_strength"], CHOICE["steel_yield"]
A = lambda n, d: n * math.pi * d * d / 4
COVER, HOOP = STD["concrete.cover"], 10
# width, height, bars above (n, d), bars below, legs of a hoop, its spacing near the columns and in the middle
FAM = {
    "B": dict(name="Balok lantai B1", b=300, h=450, top=(4, 16), bot=(3, 16), side=(2, 10), legs=2, s1=90, s2=125),
    "A": dict(name="Balok anak BA1", b=250, h=400, top=(3, 13), bot=(4, 16), legs=2, s1=100, s2=100),
    "T": dict(name="Balok anak BA2", b=250, h=400, top=(2, 13), bot=(3, 13), legs=2, s1=150, s2=150),
    "R": dict(name="Balok atap RB1", b=250, h=400, top=(3, 13), bot=(3, 13), legs=2, s1=75, s2=150),
    "rib": dict(name="Rusuk rakit RR1", b=400, h=700, top=(5, 16), bot=(5, 16), side=(2, 16), legs=2, s1=150, s2=150),
}
KOL = dict(name="Kolom K1", b=400, n=8, d=19, hoop=10, legs=3, s1=70, s2=100, lo=600)
PLAT = dict(name="Pelat lantai", h=130, d=10, s=175)
RAKIT = dict(name="Pelat rakit", h=round(fr.RAFT * 1000), d=13, s=150)
FRAMES = "BR"  # families that take part in the earthquake frame
LAP = 1000


def deff(k, face="bot"):
    F = FAM[k]
    return F["h"] - ((75 if face == "bot" else COVER) if k == "rib" else COVER) - HOOP - F[face][1] / 2


def mn(As, d, b, fy=FY):
    """Strength in bending, kNm, and its safety factor"""
    a = As * fy / (0.85 * FC * b)
    et = 0.003 * (d - a / 0.85) / (a / 0.85)
    return As * fy * (d - a / 2) / 1e6, min(0.9, max(0.65, 0.65 + (et - 0.002) * 250 / 3))


phi_mn = lambda *a: math.prod(mn(*a))
as_min = lambda b, d: max(0.25 * math.sqrt(FC) / FY, 1.4 / FY) * b * d
vc = lambda b, d: 0.17 * math.sqrt(FC) * b * d / 1e3


def twist_threshold(b, h):
    """Below this, in kNm, twisting may be left out (22.7.4.1)"""
    return 0.75 * 0.083 * math.sqrt(FC) * (b * h) ** 2 / (2 * (b + h)) / 1e6


class Column:
    """Strength of the column about both axes by fibres, as a convex hull in (P, Mx, My)"""

    def __init__(s, fy=FY, phi=True):
        b, c = KOL["b"], KOL["b"] / 2 - COVER - HOOP - KOL["d"] / 2
        bx, by = np.array([(x, y) for x in (-c, 0, c) for y in (-c, 0, c) if x or y]).T
        ab, n = A(1, KOL["d"]), 40
        g = (np.arange(n) + 0.5) / n * b - b / 2
        gx, gy = (q.ravel() for q in np.meshgrid(g, g))
        da, steel = (b / n) ** 2, A(KOL["n"], KOL["d"])
        P0 = 0.85 * FC * (b * b - steel) + fy * steel
        pts = [(-(0.9 if phi else 1) * fy * steel / 1e3, 0, 0)]
        for t in np.radians(np.arange(0, 360, 15)):
            u, ub = gx * math.cos(t) + gy * math.sin(t), bx * math.cos(t) + by * math.sin(t)
            top = u.max() + b / n / 2
            for c_ in np.concatenate([np.linspace(15, b, 70), np.linspace(b * 1.05, 3 * b, 12)]):
                conc = u > top - 0.85 * c_
                e = 0.003 * (c_ - (top - ub)) / c_
                fs = np.clip(e * 2e5, -fy, fy) - np.where(ub > top - 0.85 * c_, 0.85 * FC, 0)
                f = min(0.9, max(0.65, 0.65 + (-e.min() - 0.002) * 250 / 3)) if phi else 1
                p = f * (0.85 * FC * da * conc.sum() + (fs * ab).sum()) / 1e3
                m = [f * (0.85 * FC * da * q[conc].sum() + (fs * ab * qb).sum()) / 1e6 for q, qb in ((gx, bx), (gy, by))]
                pts.append((min(p, 0.65 * 0.8 * P0 / 1e3) if phi else p, *m))
        s.scale = np.array([1000.0, 100.0, 100.0])
        s.eq = ConvexHull(np.array(pts) / s.scale).equations

    def dcr(s, P, Mx, My):
        return float((s.eq[:, :3] @ (np.array([P, Mx, My]) / s.scale) / -s.eq[:, 3]).max())

    def moment(s, P):
        """Strength about one axis at axial load P"""
        num, den = -s.eq[:, 3] - s.eq[:, 0] * P / s.scale[0], s.eq[:, 1] / s.scale[1]
        return float(min(num[den > 1e-12] / den[den > 1e-12]))


def beam(m, name, com):
    k = m.el[m.lines[name][0]][2]
    k = k if isinstance(k, str) else k[0]
    F, ids = FAM[k], m.lines[name]
    crossing = FAM[k]["top"][1] if name[2:3].isdigit() and k != "rib" else 0  # bars of beams along the street lie inside the others
    cap = {q: phi_mn(A(*F[q]), deff(k, q) - crossing, F["b"]) for q in ("top", "bot")}
    r = dict(line=name, fam=k, Mneg=0, Mpos=0, V=0, Vmid=0, T=0, N=0)
    for _, f, _, _ in com:
        st, L = m.stations(name, f)
        r["Mneg"], r["Mpos"] = max(r["Mneg"], -min(q[1] for q in st)), max(r["Mpos"], max(q[1] for q in st))
        r["V"] = max(r["V"], max(abs(q[2]) for q in st))
        r["Vmid"] = max(r["Vmid"], max([abs(v) for t, _, v in st if 2 * F["h"] / 1e3 < t < L - 2 * F["h"] / 1e3] or [0]))
        r["T"] = max(r["T"], max(abs(f[i][3]) for i in ids))
        r["N"] = max(r["N"], max(-f[i][0] for i in ids))
    d = deff(k) - crossing
    r["L"], r["dcr_top"], r["dcr_bot"] = L, r["Mneg"] / cap["top"], r["Mpos"] / cap["bot"]
    Ve = r["V"]
    if k in FRAMES:  # what the bars can give when they yield at both ends
        ln = L - fr.COL
        own = sum((1.36 * m.w["D"].get(i, 0) + 0.5 * m.w["L"].get(i, 0)) * m.k[i][2] for i in ids) / L
        Ve = sum(mn(A(*F[q]), deff(k, q) - crossing, F["b"], 1.25 * FY)[0] for q in ("top", "bot")) / ln + own * ln / 2
    Vs = lambda sp: min(A(F["legs"], HOOP) * FY * d / sp, 0.66 * math.sqrt(FC) * F["b"] * d) / 1e3
    r["Ve"] = Ve
    r["dcr_V"] = max(
        Ve / (0.75 * (Vs(F["s1"]) + (0 if k in FRAMES else vc(F["b"], d)))), max(r["Vmid"], Ve if k in FRAMES else 0) / (0.75 * (Vs(F["s2"]) + vc(F["b"], d)))
    )
    r["threshold"] = twist_threshold(F["b"], F["h"])
    if r["T"] > r["threshold"]:
        b, h = F["b"], F["h"]
        T = max(r["T"], 4 * r["threshold"])  # a beam that cracks shares its twisting out anew; it is made for that much at least (22.7.3.2)
        x, y = b - 2 * COVER - HOOP, h - 2 * COVER - HOOP
        ph, Aoh = 2 * (x + y), x * y
        At = T * 1e6 / (0.75 * 2 * 0.85 * Aoh * FY)
        Al = max(At * ph, 0.42 * math.sqrt(FC) * b * h / FY - max(At, 0.175 * b / FY) * ph)
        side = F.get("side", (0, 0))
        face = (x + y / 2) / ph if side[0] else 0.5
        need = [max(0, r["V"] / 0.75 - vc(b, d)) * 1e3 / (FY * d) + 2 * At]
        r["dcr_T"] = max(need[0] * F["s2"] / A(F["legs"], HOOP), *(r[f"dcr_{q}"] + face * Al / A(*F[q]) for q in ("top", "bot")))
    return r


def design(m):
    com = [(n, m.forces(c), e, c) for n, c, e in m.combos()]
    C, C1, Cpr = Column(), Column(phi=False), Column(fy=1.25 * FY, phi=False)
    beams = [beam(m, n, com) for n, ids in m.lines.items() if n[0] in "BART"]
    ribs = [beam(m, n, com) for n, ids in m.lines.items() if n[0] == "G" and m.el[ids[0]][2][0] == "rib"]
    cols = []
    for l in fr.LINES:
        for r in fr.ROWS:
            for seg in (1, 2):
                i = m.lines[f"K-{l}{r}-{seg}"][0]
                H = m.k[i][2]
                ends = ((fr.RAFT / 2, FAM["B"]["h"] / 2e3), (FAM["B"]["h"] / 2e3, FAM["R"]["h"] / 2e3))[seg - 1]
                c = dict(line=f"{l}{r}", seg=seg, dcr=0, Pmin=1e9, Pmax=-1e9, V=0, T=0)
                for name, f, _, _ in com:
                    q = f[i]
                    c["Pmin"], c["Pmax"] = min(c["Pmin"], q[0]), max(c["Pmax"], q[0])
                    c["V"], c["T"] = max(c["V"], math.hypot(q[1], q[2])), max(c["T"], abs(q[3]))
                    for o in (ends[0] / H, 1 - ends[1] / H):
                        c["dcr"] = max(c["dcr"], C.dcr(q[0], q[4] + (-q[10] - q[4]) * o, q[5] + (-q[11] - q[5]) * o))
                lu = H - sum(ends)
                c["Ve"] = max(2 * max(Cpr.moment(p) for p in np.linspace(c["Pmin"], c["Pmax"], 5)) / lu, c["V"])
                d = KOL["b"] - COVER - HOOP - KOL["d"] / 2
                c["dcr_V"] = c["Ve"] / (0.75 * min(A(KOL["legs"], HOOP) * FY * d / KOL["s1"], 0.66 * math.sqrt(FC) * KOL["b"] * d) / 1e3)
                cols.append(c)
    by = {(c["line"], c["seg"]): c for c in cols}
    joints = []
    for l in fr.LINES:
        for r in fr.ROWS:
            for level, k in (("floor", "B"), ("roof", "R")):
                F = FAM[k]
                c = sum(min(C1.moment(by[f"{l}{r}", s][p]) for p in ("Pmin", "Pmax")) for s in ((1, 2) if level == "floor" else (2,)))
                for way, n in (("x", 1), ("y", 2 if r == 2 else 1)):
                    d = [deff(k, q) - (F["top"][1] if way == "x" else 0) for q in ("top", "bot")]
                    # bars of the slab within the flange yield together with those of the beam (18.7.3.2)
                    slab = 0 if level == "roof" else 2 * A(1, PLAT["d"]) * (450 if way == "x" and r == 2 else 250) / PLAT["s"]
                    Mb = mn(A(*F["top"]) + slab, d[0], F["b"])[0] + (mn(A(*F["bot"]), d[1], F["b"])[0] if n == 2 else 0)
                    pull = 1.25 * FY * (A(*F["top"]) + (A(*F["bot"]) if n == 2 else 0)) / 1e3
                    capacity = 0.85 * (1.2 if n == 2 else 1.0) * math.sqrt(FC) * KOL["b"] ** 2 / 1e3
                    joints.append(dict(joint=f"{l}{r}", level=level, way=way, ratio=c / Mb, dcr_j=pull / capacity))
    # floor slab, per metre: over the longest way that it carries, in the middle panel and as the balcony
    lx = min(fr.LINES["B"] - fr.LINES["A"], fr.ROWS[2] - fr.ROWS[1])
    w = 1.2 * (fr.G_FLOOR + fr.PARTITIONS) + 1.6 * fr.L_FLOOR
    out = fr.FRONT - fr.BALCONY + 0.05
    wb = 1.2 * (fr.SLAB * 24 + 1.6) + 1.6 * fr.L_BALCONY
    ds, As = PLAT["h"] - STD["concrete.cover_slab"] - 15, A(1, PLAT["d"]) * 1000 / PLAT["s"]
    slab = dict(M=w * lx**2 / 10, Mb=wb * out**2 / 2 + 1.6 * 0.75 * out, lx=lx, cap=phi_mn(As, ds, 1000), As=As, V=w * lx / 2, capV=0.75 * vc(1000, ds))
    slab["dcr"], slab["dcr_V"] = max(slab["M"], slab["Mb"]) / slab["cap"], slab["V"] / slab["capV"]
    # raft between the ribs, per metre, and the columns that want to go through it
    raft, w = dict(M=0, V=0), fr.RIB[0] / 2
    dr = RAKIT["h"] - 75 - 1.5 * RAKIT["d"]
    for i, (a, b, kind) in enumerate(m.el):
        if kind[0] == "raft":
            along = int(m.nodes[a][0] == m.nodes[b][0])  # 1 when the strip runs from the street to the back
            on_rib = [m.nodes[n][along] in (m.ribs_y if along else m.ribs_u) for n in (a, b)]
            for _, f, _, _ in com:
                q = f[i]
                for M, V, rib in ((q[4], q[2], on_rib[0]), (q[10], q[8], on_rib[1])):  # at the face of a rib, not at its middle
                    raft["M"] = max(raft["M"], (abs(M) - (abs(V) * w if rib else 0)) / kind[1])
                raft["V"] = max(raft["V"], abs(q[2]) / kind[1])
    raft["As"] = A(1, RAKIT["d"]) * 1000 / RAKIT["s"]
    raft["cap"] = phi_mn(raft["As"], dr, 1000)
    raft["dcr"], raft["dcr_V"] = raft["M"] / raft["cap"], raft["V"] / (0.75 * vc(1000, dr))
    P = max(c["Pmax"] for c in cols)
    dp, b = deff("rib"), KOL["b"]
    raft["punch"] = P
    raft["dcr_P"] = P / (0.6 * 0.75 * 0.33 * math.sqrt(FC) * 2 * (b + dp / 2 + b / 2) * dp / 1e3)  # two sides stand near the edge; 0.6 for the moment
    soil = dict(usual=0, quake=0, lifted=0)
    for _, comb, e in m.combos(service=True):
        p, _, up = m.pressure(comb)
        k = "quake" if e else "usual"
        soil[k], soil["lifted"] = max(soil[k], max(p.values())), max(soil["lifted"], up)
    _, U, _ = m.pressure(dict(D=1.0, L=0.3))
    sinks = [-U[6 * n + 2] * 1000 for n in m.soil]
    soil.update(sinks=max(sinks), uneven=max(sinks) - min(sinks))
    soil["dcr"], soil["dcr_E"] = soil["usual"] / m.P["QA"], soil["quake"] / (CHOICE["soil_pressure_in_an_earthquake"] * m.P["QA"])
    return dict(beams=beams, ribs=ribs, cols=cols, joints=joints, slab=[slab], raft=[raft], soil=[soil])


def rules(m, D):
    """[(clause, what, value, limit, does it hold)]: sizes and spacings, sway and gap"""
    out = []

    def rule(clause, what, value, limit, ok):
        out.append((clause, what, value, limit, bool(ok)))

    least = lambda clause, what, v, lim, u="mm", n=0: rule(clause, what, f"{v:.{n}f} {u}", f">= {lim:.{n}f} {u}", v >= lim - 1e-9)
    most = lambda clause, what, v, lim, u="mm", n=0: rule(clause, what, f"{v:.{n}f} {u}", f"<= {lim:.{n}f} {u}", v <= lim + 1e-9)
    K, b = KOL, KOL["b"]
    least("18.7.2.1", "Dimensi kolom terkecil", b, STD["concrete.least_column"])
    rho = A(K["n"], K["d"]) / b**2 * 100
    least("18.7.4.1", "Tulangan kolom, paling sedikit", rho, 100 * STD["concrete.column_steel_least"], "%", 2)
    most("18.7.4.1", "Tulangan kolom, paling banyak", rho, 100 * STD["concrete.column_steel_most"], "%", 2)
    hx = (b - 2 * (COVER + HOOP) - K["d"]) / 2
    so = min(150, max(100, 100 + (350 - hx) / 3))
    most("18.7.5.3", "Spasi sengkang kolom di daerah lo", K["s1"], min(b / 4, 6 * K["d"], so))
    bc = b - 2 * COVER
    least("18.7.5.4", "Luas sengkang pengekang Ash", A(K["legs"], HOOP), max(0.3 * (b * b / bc**2 - 1), 0.09) * FC / FY * K["s1"] * bc, "mm2")
    most("18.7.5.5", "Spasi sengkang kolom di luar lo", K["s2"], min(6 * K["d"], 150))
    least("18.7.5.1", "Panjang daerah lo", K["lo"], max(b, (fr.Z["floor"] - fr.SLAB1) * 1000 / 6, 450))
    for k in FRAMES:
        F, d = FAM[k], deff(k) - FAM[k]["top"][1]
        db = min(F["top"][1], F["bot"][1])
        least("18.6.2.1", f"{F['name']}: lebar", F["b"], max(STD["concrete.least_beam_width"], 0.3 * F["h"]))
        least("18.6.3.1", f"{F['name']}: tulangan minimum tiap sisi", min(A(*F["top"]), A(*F["bot"])), as_min(F["b"], d), "mm2")
        least("18.6.3.2", f"{F['name']}: M+ tumpuan dibagi M-", mn(A(*F["bot"]), d, F["b"])[0] / mn(A(*F["top"]), d, F["b"])[0], 0.5, "", 2)
        most("18.6.4.4", f"{F['name']}: spasi sengkang daerah 2h", F["s1"], min(d / 4, 6 * db, 150))
        most("18.6.4.6", f"{F['name']}: spasi sengkang tengah", F["s2"], d / 2)
    big = max(FAM[k][q][1] for k in FRAMES for q in ("top", "bot"))
    least("18.8.2.3", "Lebar joint / diameter tulangan balok", b / big, STD["concrete.joint_width_in_bar_diameters"], "", 1)
    least("18.8.5.1", f"Panjang kait tersedia (D{big})", b - COVER - HOOP, max(FY * big / (5.4 * math.sqrt(FC)), 8 * big, 150))
    # the columns end 120 mm above the roof beams. Counted from the underside of the beam to the lowest of the four layers of hooks
    least(
        "18.8.5.1",
        f"Panjang kait tulangan kolom di atas ring balok (D{K['d']})",
        FAM["R"]["h"] + 120 - COVER - 4 * (K["d"] + 1.5),
        FY * K["d"] / (5.4 * math.sqrt(FC)),
    )
    least("25.5.2.1", f"Sambungan lewatan kolom kelas B (D{K['d']})", LAP, 1.3 * FY * K["d"] / (2.1 * math.sqrt(FC)))
    j = min(D["joints"], key=lambda r: r["ratio"])
    least(
        "18.7.3.2",
        f"Kolom kuat balok lemah, terlemah {j['joint']} {'atap' if j['level'] == 'roof' else 'lt 2'} arah {j['way']}",
        j["ratio"],
        STD["concrete.column_over_beam"],
        "",
        2,
    )
    shares = {"B": 18.5, "R": 18.5, "A": 16, "T": 16}  # table 9.3.1.1, as if only one end ran on
    for k, part in shares.items():
        least("9.3.1.1", f"{FAM[k]['name']}: tinggi terhadap lendutan", FAM[k]["h"], max(r["L"] for r in D["beams"] if r["fam"] == k) * 1000 / part)
    least("7.3.1.1", "Tebal pelat terhadap lendutan", PLAT["h"], D["slab"][0]["lx"] * 1000 / 28)
    most("8.7.2.2", "Spasi tulangan pelat", PLAT["s"], min(2 * PLAT["h"], 450))
    most("24.3.2", "Spasi tulangan pelat terhadap retak", PLAT["s"], min(380 - 2.5 * STD["concrete.cover_slab"], 300))
    most("24.3.2", "Spasi tulangan rakit terhadap retak", RAKIT["s"], min(380 - 2.5 * 75, 300))
    least("24.4.3.2", "Tulangan susut pelat", A(1, PLAT["d"]) * 1000 / PLAT["s"], 0.0018 * 1000 * PLAT["h"], "mm2")
    least("24.4.3.2", "Tulangan susut rakit, atas dan bawah", 2 * D["raft"][0]["As"], 0.0018 * 1000 * RAKIT["h"], "mm2")
    gaps = {F["name"]: (F["b"] - 2 * (COVER + HOOP) - F[q][1]) / (F[q][0] - 1) for F in FAM.values() for q in ("top", "bot")}
    worst = max(gaps, key=gaps.get)
    most("24.3.2", f"Jarak tulangan balok terhadap retak, terbesar {worst}", gaps[worst], min(380 - 2.5 * (COVER + HOOP), 300))
    for r in D["beams"] + D["ribs"]:
        if "dcr_T" in r:
            F = FAM[r["fam"]]
            ph = 2 * (F["b"] + F["h"] - 4 * COVER - 2 * HOOP)
            most("9.7.6.3.3", f"Balok {r['line']} terpuntir: spasi sengkang", F["s2"], min(ph / 8, 300))
            most(
                "9.7.5.1",
                f"Balok {r['line']} terpuntir: jarak tulangan keliling",
                (F["h"] - 2 * (COVER + HOOP) - F["top"][1]) / (2 if F.get("side") else 1),
                300,
            )
    # pipes pass the ribs of the raft across: the ribs have to do with what is left beside the largest opening
    through = [(y, u, r, z) for y in (*ROWS.values(), *fr.RIBS) for u, r, z in openings.crossing(y)]
    F, d = FAM["rib"], min(deff("rib"), deff("rib", "bot"))
    big = max(2000 * r for _, _, r, _ in through)
    worst = max(r["dcr_V"] for r in D["ribs"])
    most("praktik", f"Rusuk dengan lubang pipa {big:.0f} mm: geser terhadap kekuatan sisa", 100 * worst * d / (d - big), 100, "%")
    least(
        "praktik",
        "Beton utuh di atas dan di bawah lubang rusuk, terhadap balok tekan",
        min(min(1000 * (fr.SLAB1 - z - r), 1000 * (z - r - fr.SLAB1) + F["h"]) for _, _, r, z in through),
        max(A(*F[q]) for q in ("top", "bot")) * FY / (0.85 * FC * F["b"]),
    )
    side = sorted({(y, u, r) for y, u, r, _ in through})
    least(
        "praktik",
        "Beton di antara dua lubang rusuk",
        min(
            (
                1000 * (v - u - r - q)
                for y in {y for y, *_ in side}
                for (_, u, r), (_, v, q) in zip([k for k in side if k[0] == y], [k for k in side if k[0] == y][1:])
            ),
            default=999,
        ),
        100,
    )
    lim = STD["seismic.drift_limit"] / fr.RHO * 100
    d = m.drift()
    for a in "xy":
        most("1726: 7.12.1.1", f"Simpangan antar tingkat arah {a}", 100 * max(d[a]["lower"], d[a]["upper"]), lim, "% h", 2)
    most("1726: 7.12.3", "Gerak atap ke garis batas", d["x"]["roof"] * 1000, GAP * 1000)
    return out


def answers(D):
    """For every kind of part: who answers for each thing that acts on it"""
    out = {}
    for k, F in FAM.items():
        rows = [r for r in D["beams"] + D["ribs"] if r["fam"] == k]
        twisted = [r["line"] for r in rows if "dcr_T" in r]
        out[F["name"]] = {
            actions.BENDING: Rule("dcr_top, dcr_bot"),
            actions.SHEAR: Rule("dcr_V" + (", from the strength of the bars" if k in FRAMES else "")),
            actions.PULL: Small("the raft holds the feet together in one piece, 7.13.7.2 of SNI 1726")
            if k == "rib"
            else Open("the floor is taken as rigid, so forces that run along a beam to the frames are not known"),
            actions.TWIST: Rule("dcr_T for " + ", ".join(twisted))
            if twisted
            else Small(f"at most {max(r['T'] / r['threshold'] for r in rows):.0%} of what has to be designed for, 22.7.4.1"),
            actions.SAG: Small("it lies on the ground; see the soil") if k == "rib" else Rule("least depth, 9.3.1.1"),
            actions.CRACKS: Rule("distance between bars, 24.3.2"),
        }
    out[KOL["name"]] = {
        actions.BENDING: Rule("dcr, both ways together with the load; stronger than the beams, 18.7.3.2"),
        actions.SHEAR: Rule("dcr_V, from the strength of the bars; joints: dcr_j"),
        actions.PULL: Rule("part of dcr"),
        actions.TWIST: Small(f"at most {max(c['T'] for c in D['cols']) / twist_threshold(KOL['b'], KOL['b']):.0%} of what has to be designed for"),
        actions.SAG: Rule("sway, 1726: 7.12.1.1"),
        actions.CRACKS: Open("bars from the outside in, not calculated"),
    }
    out[PLAT["name"]] = {
        actions.BENDING: Rule("dcr of the slab, and of the balcony"),
        actions.SHEAR: Rule("dcr_V of the slab"),
        actions.PULL: Open("forces in the plane of the floor in an earthquake, also around the opening of the stair"),
        actions.TWIST: Open("corners of the slab that want to lift"),
        actions.SAG: Rule("least thickness, 7.3.1.1"),
        actions.CRACKS: Rule("distance between bars, 24.3.2"),
    }
    out[RAKIT["name"]] = {
        actions.BENDING: Rule("dcr of the raft between its ribs"),
        actions.SHEAR: Rule("dcr_V, and the column that wants to go through: dcr_P"),
        actions.PULL: Open("friction under the raft against sliding, with soil that nobody has tested"),
        actions.TWIST: Small("strips in both directions share it"),
        actions.SAG: Open("settling over years: the springs only tell the first part, and nobody has tested the soil"),
        actions.CRACKS: Rule("distance between bars, 24.3.2, and shrinkage, 24.4.3.2"),
    }
    return out


PARTS = [F["name"] for F in FAM.values()] + [KOL["name"], PLAT["name"], RAKIT["name"]]


def worst_of(D):
    """{group: {what: (share of the limit, where)}}"""
    out = {}
    for group, rows in D.items():
        for r in rows:
            for q, v in r.items():
                if q.startswith("dcr"):
                    name = r.get("line") or r.get("joint") or group
                    key = f"{group}, {FAM[r['fam']]['name']}" if "fam" in r else group
                    if v > out.setdefault(key, {}).get(q, (0, ""))[0]:
                        out[key][q] = (float(v), name)
    return out


def broken(m):
    D = design(m)
    R = rules(m, D)
    over = [f"{g} {q} {v:.2f} at {n}" for g, d in worst_of(D).items() for q, (v, n) in d.items() if v > 1]
    return D, R, over + [f"{c} {w}: {v}, {lim}" for c, w, v, lim, ok in R if not ok]


def of_range():
    """The numbers that nobody has measured, one after the other: up to which value does everything still hold?"""
    base, good, bad_ = fr.P, {}, []
    cases = {"SDS": [0.6, 0.7, 0.8, 0.88, 0.95, 1.0, 1.1, 1.2], "QA": [30, 35, 40, 45, 50, 75, 100, 150]}
    word = {"SDS": "SDS of {} g", "QA": "soil of {} kPa"}

    def tell(what, bad):
        print(f"{what} {'everything holds' if not bad else f'{len(bad)} broken, such as: {bad[0]}'}")
        return not bad

    for key, values in cases.items():
        for v in values:
            other = {key: v} | ({"KS": 120 * v} if key == "QA" else {})
            if tell(f"{key} = {v:<5} {'(assumed)' if v == base[key] else ''}", broken(fr.Frame(**other).solve())[2]):
                good.setdefault(key, []).append(v)
            else:
                bad_.append(word[key].format(v))
    for factor in (0.5, 2, 4):
        if not tell(f"springs of the soil times {factor}:", broken(fr.Frame(KS=base["KS"] * factor).solve())[2]):
            bad_.append(f"soil {factor} times as stiff that bears no more")
    print(
        f"=> within SDS {min(good['SDS'])} to {max(good['SDS'])} g and soil of {min(good['QA'])} kPa and more. It DOES NOT hold for {', '.join(bad_) or 'nothing that was tried'}"
    )


def main():
    if sys.argv[1:] == ["range"]:
        return of_range()
    m = fr.Frame().solve()
    D, R, bad = broken(m)
    print(
        f"Weight {sum(m.W.values()):.0f} kN, sideways force {m.V:.1f} kN for one half ({m.Cs:.3f} of the weight). Twisting of the plan {m.twist['x'][0]:.2f} and {m.twist['y'][0]:.2f}, from 1.2 it would count"
    )
    print("Share of its strength that is used, at the worst place:")
    for g, d in worst_of(D).items():
        print(f"  {g}: " + ", ".join(f"{q[4:] or 'P-M'} {v:.2f} ({n})" for q, (v, n) in d.items()))
    print(
        f"Soil: usual {D['soil'][0]['usual']:.0f} kPa, in an earthquake {D['soil'][0]['quake']:.0f}, sinks {D['soil'][0]['sinks']:.0f} mm at once, {D['soil'][0]['uneven']:.0f} mm more in one place than in another"
    )
    print("Clauses of SNI 2847:2019 unless another is named. read: looked up in its text. family: from ACI 318-14")
    known = {"24.4.3.2": "family", "praktik": "our own rule, the standard names no number"}
    for c, w, v, lim, ok in R:
        document = "SNI 1726:2019" if c.startswith("1726") else "SNI 2847:2019"
        print("ok  " if ok else "FAIL", c, w, v, lim, known.get(c) or STD.clause_known(document, c.split(": ")[-1]), sep=" | ")
    told = answers(D)
    print("What acts on each part, and who answers for it:")
    print(actions.as_text(told))
    bad += [f"nobody has thought about {w}" for w in actions.empty(told, PARTS)]
    print(*(f"FAIL | {b}" for b in bad), sep="\n", end="\n" if bad else "")
    top = max((v, f"{g} {q[4:]}") for g, d in worst_of(D).items() for q, (v, _) in d.items())
    print(f"=> {len(R)} rules, {len(bad)} broken; most used: {top[1]} {top[0]:.0%}")
    return bool(bad)


if __name__ == "__main__":
    raise SystemExit(main())
