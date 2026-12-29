#!/usr/bin/env python3
"""Every bar and every piece of concrete of one half, in metres. Drawings, bar schedule, quantities and the SketchUp file all read this list.

  python3 bars.py [MODEL.json]     tests that no two bars share space and that every bar lies in concrete with its cover; may write them as solids

Sizes and spacings come from concrete.py, lines and heights from levels.py. A bar is its centre line; its length is that line with the tails of
its hooks, and nothing is taken off for bends. Heights are those of the home: 0.00 is the street.
"""

import collections
import json
import math
import sys

import bar_clash
import concrete as rc
import frame as fr
import numpy as np
import openings
from levels import BACK, BALCONY, COL, EDGE, FRONT, GAP, LINES, ROOF, ROWS, SLAB1, SLAB2, STAIR

HB = rc.HOOP / 1e3
C = rc.COVER / 1e3
CS = 0.020  # cover of the floor slab
CG, CF = 0.075, 0.050  # cover against the ground, and against the forms at the sides of the ribs
RIB_DOWN = 2 * rc.RAKIT["d"] / 1e3  # the cages of the ribs hang below both layers of the raft
TAIL = lambda d: 15.5 * d  # a hook of 90 degrees, on the centre line
LAP = (1.00, 1.00 + rc.LAP / 1e3)
STUB = 0.12  # the columns end this far above the roof beams, so that ordinary hooks fit over the bars of the beams
bars, solids = [], []


def bar(kind, member, d, pts, closed=False, extra=0.0, label=""):
    pts = [tuple(round(float(v), 4) for v in p) for p in pts]
    length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:] + (pts[:1] if closed else [])))
    bars.append(dict(kind=kind, member=member, d=d, pts=pts, closed=closed, cut=length + extra, label=label))


def body(kind, name, x0, x1, y0, y1, z0, z1):
    solids.append(dict(kind=kind, name=name, b=(x0, x1, y0, y1, z0, z1)))


def nudge(wanted, taken, room, reach=0.06):
    """Places near the wanted ones that keep `room` from everything taken"""
    out = []
    for w in wanted:
        for k in range(int(reach / 0.001) + 1):
            hit = next(
                (
                    w + s * k * 0.001
                    for s in (1, -1)
                    if all(abs(w + s * k * 0.001 - t) >= room for t in taken) and all(abs(w + s * k * 0.001 - o) >= 0.04 for o in out)
                ),
                None,
            )
            if hit is not None:
                out.append(hit)
                break
        else:
            raise SystemExit(f"no room for a bar near {w:.3f}")
    return out


def spread(a, b, s1, zone, s2):
    """Hoops between faces a and b: s1 apart within `zone` of both ends, at most s2 between"""
    a, b = a + 0.05, b - 0.05
    n1 = math.ceil((zone - 0.05) / s1 - 1e-9)
    if b - a <= 2 * n1 * s1:
        return list(np.linspace(a, b, math.ceil((b - a) / s1 - 1e-9) + 1))
    lo, hi = [a + i * s1 for i in range(n1 + 1)], [b - i * s1 for i in range(n1 + 1)][::-1]
    return lo + list(np.linspace(lo[-1], hi[0], math.ceil((hi[0] - lo[-1]) / s2 - 1e-9) + 1))[1:-1] + hi


ACROSS = {2: (-1, 1), 3: (-1, 0.49, 1), 4: (-1, -0.34, 0.34, 1)}  # shares of the outermost place: none stands where a bar of the column stands


def cage(k):
    """Where the bars of a beam lie: offsets across, and heights below its top for the upper and lower ones"""
    F = rc.FAM[k]
    e = F["b"] / 2e3 - C - HB
    place = {q: [s * (e - F[q][1] / 2e3) for s in ACROSS[F[q][0]]] for q in ("top", "bot")}
    return F, place


def beam(k, name, along, at, faces, top, ends, taken=(), inner=False):
    """along: 0 or 1; at: its axis; faces: [(end of a support, begin of the next)]; ends: how far its bars reach, (lo, hi), hooks included.
    inner: its bars lie inside those of the beams that it crosses. taken: where bars of others cross it"""
    F, place = cage(k)
    h = F["h"] / 1e3
    P = lambda s, v, z: (s, at + v, z) if along == 0 else (at + v, s, z)
    kind = {"B": "Balok lantai", "A": "Balok anak", "T": "Balok anak", "R": "Balok atap"}[k]
    for q in ("top", "bot"):
        n, d = F[q]
        d /= 1e3
        layer = (rc.FAM["B"]["top"][1] + 4 if k == "A" else rc.FAM[k]["top"][1]) / 1e3 if inner else 0
        z = top - C - HB - d / 2 - layer if q == "top" else top - h + C + HB + d / 2 + layer
        hooked = k in "BR" or q == "top"
        back = 0.0 if q == "top" else d + 0.002  # the lower hook stands one bar inside the upper one
        lo, hi = ends[0] + back, ends[1] - back
        if not hooked:  # the lower bars of a small beam run 150 mm into what carries it
            lo, hi = faces[0][0] - 0.15, faces[-1][1] + 0.15
        room = (z - (top - h + C + HB)) if q == "top" else (top - C - HB - z)
        tail = min(TAIL(d), room - 0.005 - (0.02 if k == "R" else 0))
        for v in place[q]:
            run = [P(lo, v, z), P(hi, v, z)]
            if hooked:
                s = -tail if q == "top" else tail
                run = [P(lo, v, z + s), *run, P(hi, v, z + s)]
            bar(kind, name, F[q][1], run, label="atas" if q == "top" else "bawah")
    if "side" in F:
        for v in (-1, 1):
            w = v * (F["b"] / 2e3 - C - HB - F["side"][1] / 2e3)
            z = top - h / 2 + (0.012 if inner else 0)
            bar(kind, name, F["side"][1], [P(faces[0][0] - 0.25, w * 0.86, z), P(faces[-1][1] + 0.25, w * 0.86, z)], label="pinggang")
    r, z0, z1 = F["b"] / 2e3 - C - HB / 2, top - h + C + HB / 2, top - C - HB / 2
    for a, b in faces:
        for s in nudge(spread(a, b, F["s1"] / 1e3, 2 * h, F["s2"] / 1e3), taken, 0.0145):
            bar("Sengkang " + kind.lower(), name, 10, [P(s, -r, z0), P(s, r, z0), P(s, r, z1), P(s, -r, z1)], True, 0.21, "sengkang")
    e = F["b"] / 2e3
    a, b = faces[0][0], faces[-1][1]
    body(kind, name, *((a, b, at - e, at + e) if along == 0 else (at - e, at + e, a, b)), top - h, top)


def bands():
    """Heights at which bars of beams pass a column, as (from, to)"""
    out = []
    for k, top in (("B", SLAB2), ("R", ROOF)):
        F = rc.FAM[k]
        d = F["top"][1] / 1e3
        for z in (top - C - HB - d / 2, top - C - HB - 1.5 * d, top - F["h"] / 1e3 + C + HB + d / 2, top - F["h"] / 1e3 + C + HB + 1.5 * d):
            out.append((z - d / 2 - 0.006, z + d / 2 + 0.006))
        if "side" in F:
            m = top - F["h"] / 2e3
            out += [(m - 0.011, m + 0.023)]
    return out


def hoop_levels(z0, z1, wide):
    """Levels of the hoops of a column between z0 and z1. Each takes 25 mm with its two ties, and misses the bars of the beams"""
    out, z = [], z0
    B = bands()
    while z < z1:
        while any(z - 0.006 < b and z + 0.026 > a for a, b in B):
            z += 0.001
        out.append(z)
        z += wide(z)
        # when the next one would land in a band, it goes below it
        while any(z - 0.006 < b and z + 0.026 > a for a, b in B) and z - out[-1] > 0.045:
            z -= 0.001
    return out


def column(l, r):
    K, u, y = rc.KOL, LINES[l], ROWS[r]
    d = K["d"] / 1e3
    o, h = COL / 2 - C - HB - d / 2, COL / 2 - C - HB / 2
    name = f"K1 {l}{r}"
    # hooks at both ends lie inside the core, in four layers. Each turns 8 degrees aside, and so passes the bar on the other side
    under = SLAB1 - fr.RIB[1] + CG + HB + 2 * rc.FAM["rib"]["bot"][1] / 1e3 + d / 2 + 0.002
    over = ROOF + STUB - C - d / 2
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            if not (i or j):
                continue
            x_, y_ = u + i * o, y + j * o
            layer = (0 if j > 0 else 1) if j else (2 if i > 0 else 3)
            a = math.radians(8) * (-1 if (i if j else j) > 0 else 1)
            way = (math.sin(a), -j * math.cos(a)) if j else (-i * math.cos(a), math.sin(a))
            tip = lambda: (x_ + way[0] * TAIL(d), y_ + way[1] * TAIL(d))
            side = (0, -j * (d + 0.001)) if j else (-i * (d + 0.001), 0)  # the lapped bar lies beside its partner, inside the hoop
            zf, zt = under + layer * (d + 0.0015), over - layer * (d + 0.0015)
            bar("Kolom", name, K["d"], [(*tip(), zf), (x_, y_, zf), (x_, y_, LAP[1])], label="stek")
            bar(
                "Kolom",
                name,
                K["d"],
                [(x_ + side[0], y_ + side[1], LAP[0]), (x_ + side[0], y_ + side[1], LAP[1]), (x_, y_, LAP[1] + 0.12), (x_, y_, zt), (*tip(), zt)],
                label="utama",
            )
    lo = K["lo"] / 1e3
    soffit = {1: SLAB2 - rc.FAM["B"]["h"] / 1e3, 2: ROOF - rc.FAM["R"]["h"] / 1e3}
    near = lambda z: z < SLAB1 + lo or soffit[1] - lo - 0.1 < z < SLAB2 + lo or z > soffit[2] - lo - 0.1 or LAP[0] - 0.05 < z < LAP[1] + 0.1
    levels = [SLAB1 - 0.33, SLAB1 - 0.23] + hoop_levels(SLAB1 + 0.05, ROOF - C - 0.09, lambda z: (K["s1"] if near(z) else K["s2"]) / 1e3)
    t = (d + HB) / 2 + 0.001
    for n, z in enumerate(levels):
        bar("Sengkang kolom", name, 10, [(u - h, y - h, z), (u + h, y - h, z), (u + h, y + h, z), (u - h, y + h, z)], True, 0.21, "sengkang")
        if n > 1:
            q = t if n % 2 else -t
            bar("Sengkang kolom", name, 10, [(u - h, y + q, z + 0.0102), (u + h, y + q, z + 0.0102)], False, 0.21, "kait silang")
            bar("Sengkang kolom", name, 10, [(u + q, y - h, z + 0.0204), (u + q, y + h, z + 0.0204)], False, 0.21, "kait silang")
    body("Kolom", name, u - COL / 2, u + COL / 2, y - COL / 2, y + COL / 2, SLAB1, ROOF + STUB)


def beams():
    A, B = LINES["A"], LINES["B"]
    far = COL / 2 - C - HB - 0.008  # hooks end at the far side of the core
    sec = {k: cage(k)[1] for k in "AT"}
    ba1 = [EDGE + v for q in sec["A"].values() for v in q]
    ba2 = [STAIR[0] - 0.125 + v for q in sec["T"].values() for v in q]
    for k, top, tag in (("B", SLAB2, "B1"), ("R", ROOF, "RB1")):
        for l, u in LINES.items():
            faces = [(ROWS[a] + COL / 2, ROWS[c] - COL / 2) for a, c in ((1, 2), (2, 3))]
            beam(k, f"{tag} as {l}", 1, u, faces, top, (ROWS[1] - far, ROWS[3] + far), ba1 if k == "B" else ())
        for r, y in ROWS.items():
            beam(k, f"{tag} as {r}", 0, y, [(A + COL / 2, B - COL / 2)], top, (A - far, B + far), ba2 if k == "B" and r == 2 else (), inner=True)
    w = fr.SECTIONS["B"][0] / 2
    # ends stand between the bars of the beam that carries them
    beam("A", "BA1", 0, EDGE, [(A + w, B - w)], SLAB2, (A - 0.061, B + 0.061), ba2, inner=True)
    beam("T", "BA2", 1, STAIR[0] - 0.125, [(ROWS[2] + w, EDGE - 0.125)], SLAB2, (ROWS[2] - 0.061, EDGE + 0.051))


HOLE = (STAIR[0], LINES["B"] - fr.SECTIONS["B"][0] / 2, ROWS[2] + fr.SECTIONS["B"][0] / 2, STAIR[2])  # the opening of the stair


def mesh(kind, name, d, s, box, z, along, taken, hole=None, skip=(), room=0.0175, pipes=()):
    """Straight bars at height z. along: 0 when they run along the street. hole: they stop before it. skip: strips where others lie instead.
    pipes: small openings. Bars stop before those too, and as many lie beside them, 600 mm longer on both sides"""
    small, cut = [(q[:2], q[2:]) if along == 0 else (q[2:], q[:2]) for q in pipes], collections.Counter()
    (a0, a1), (b0, b1) = (box[:2], box[2:]) if along == 0 else (box[2:], box[:2])
    n = math.floor((b1 - b0 - 0.08) / s)
    wanted = [b0 + (b1 - b0 - n * s) / 2 + i * s for i in range(n + 1)]
    wanted = [w for w in wanted if not any(p < w < q for p, q in skip)]
    put = nudge(wanted, taken, room)
    line = lambda w, p, q: bar(kind, name, d, [(p, w, z), (q, w, z)] if along == 0 else [(w, p, z), (w, q, z)], label=("arah x" if along == 0 else "arah y"))
    for w in put:
        pieces = [(a0, a1)]
        if hole:
            (h0, h1), (k0, k1) = (hole[:2], hole[2:]) if along == 0 else (hole[2:], hole[:2])
            if k0 - 0.03 < w < k1 + 0.03:
                pieces = [(a0, h0 - 0.03), (h1 + 0.03, a1)]
        for i, ((h0, h1), (k0, k1)) in enumerate(small):
            if k0 - 0.03 < w < k1 + 0.03 and any(p < h1 + 0.03 and q > h0 - 0.03 for p, q in pieces):
                pieces = [r for p, q in pieces for r in ((p, min(q, h0 - 0.03)), (max(p, h1 + 0.03), q))]
                cut[i] += 1
        for p, q in pieces:
            if q - p > 0.25:
                line(w, p, q)
    for i, n in cut.items():
        (h0, h1), (k0, k1) = small[i]
        others = [
            g0 - 0.03 + j * 0.01
            for m, ((f0, f1), (g0, g1)) in enumerate(small)
            if m != i and f0 - 0.04 < h1 + 0.60 and f1 + 0.04 > h0 - 0.60
            for j in range(round((g1 - g0 + 0.06) / 0.01) + 1)
        ]
        got = []
        for v in (v for j in range(61) for v in (k0 - 0.04 - 0.005 * j, k1 + 0.04 + 0.005 * j)):  # the nearest places first, on both sides
            if (
                len(got) < n
                and b0 + 0.03 < v < b1 - 0.03
                and not any(p < v < q for p, q in skip)
                and all(abs(v - t) >= room for t in (*taken, *others))
                and all(abs(v - o) >= 0.022 for o in put)
                and all(abs(v - o) >= 0.04 for o in got)
            ):
                got.append(v)
        if len(got) < n:
            raise SystemExit(f"{name}: no room beside the opening at {small[i]} for the {n} bars that it cuts")
        for v in got:
            line(v, max(a0, h0 - 0.60), min(a1, h1 + 0.60))
        put += got


def hoops_at(kind, along, within=None):
    """Where hoops stand along an axis: what bars that cross there have to miss"""
    out = set()
    for b in bars:
        if b["kind"].startswith(kind) and b["closed"]:
            p = np.array(b["pts"])
            if np.ptp(p[:, along]) < 1e-6:
                out.add(round(float(p[0, along]), 4))
    return sorted(out)


def plates():
    # floor slab: below both ways, above both ways
    d, s = rc.PLAT["d"], rc.PLAT["s"] / 1e3
    e = d / 1e3
    box = (GAP + CS + 0.01, 6 - GAP - CS - 0.01, BALCONY + CS + 0.01, BACK - CS - 0.01)
    z0, z1 = SLAB2 - fr.SLAB + CS + e / 2, SLAB2 - CS - e / 2
    small = {
        0: [EDGE + v for q in cage("A")[1].values() for v in q],
        1: [STAIR[0] - 0.125 + v for q in cage("T")[1].values() for v in q],
    }  # hooks of the small beams
    bx_, by_ = hoops_at("Sengkang balok", 0), hoops_at("Sengkang balok", 1)
    for z, way, k in ((z0, 0, 0), (z0 + e, 1, 1), (z1 - e, 0, 0), (z1, 1, 1)):
        taken = (by_ if way == 0 else bx_) if z < SLAB2 - 0.06 else ()
        columns_ = [q + o for q in (ROWS.values() if way == 0 else LINES.values()) for o in (-0.1405, 0.0, 0.1405)]
        skip = [(q - 0.18, q + 0.18) for q in (ROWS.values() if way == 0 else LINES.values())]  # over the beams their own bars lie
        mesh("Pelat lantai", "P1", d, s, box, z, way, list(taken) + columns_ + small[way], HOLE, skip, pipes=openings.holes("floor"))
    solids.append(dict(kind="Pelat lantai", name="P1", b=(GAP, 6 - GAP, BALCONY, BACK, SLAB2 - fr.SLAB, SLAB2), hole=HOLE))
    # ribs of the raft, then the raft
    F = rc.FAM["rib"]
    (u0, u1), (y0, y1) = (fr.EDGE_OF_RAFT[0], 6 - fr.EDGE_OF_RAFT[0]), (FRONT - fr.EDGE_OF_RAFT[1], BACK + fr.EDGE_OF_RAFT[1])
    h, w = fr.RIB[1], fr.RIB[0]
    top, bottom = SLAB1 - C - RIB_DOWN, SLAB1 - h
    offs = (-0.115, -0.066, -0.0225, 0.066, 0.115)
    dm = F["top"][1] / 1e3
    lines_y, lines_x = list(LINES.values()), sorted([*ROWS.values(), *fr.RIBS])
    P = lambda along, at: lambda s_, v, z: (s_, at + v, z) if along == 0 else (at + v, s_, z)
    for along, lines, cross, (a, b), inner in ((1, lines_y, lines_x, (y0, y1), 0), (0, lines_x, lines_y, (u0, u1), 1)):
        for i, at in enumerate(lines, 1):
            q = P(along, at)
            name = f"RR1 {'as ' + 'AB'[i - 1] if along else f'melintang {i}'}"
            for up in (1, 0):
                z = top - HB - dm / 2 - inner * dm if up else bottom + CG + HB + dm / 2 + inner * dm
                for v in offs:
                    s_ = -1 if up else 1
                    end = 0.05 + dm / 2 + (0 if up else dm + 0.002)
                    bar(
                        "Rusuk rakit",
                        name,
                        F["top"][1],
                        [q(a + end, v, z + s_ * 0.22), q(a + end, v, z), q(b - end, v, z), q(b - end, v, z + s_ * 0.22)],
                        label="atas" if up else "bawah",
                    )
            pipes = [] if along else openings.crossing(at)
            middle = (top + bottom) / 2
            free = lambda z: all(abs(z - h) >= r + 0.012 for _, r, h in pipes) and (not inner or abs(z - middle) >= 0.03)
            level = min((middle + s_ * k * 0.004 for k in range(50) for s_ in (1, -1) if free(middle + s_ * k * 0.004)), key=lambda z: abs(z - middle))
            for v in (-0.107, 0.107):
                z = level  # near the middle, and clear of the pipes that go through
                bar("Rusuk rakit", name, F["side"][1], [q(a + 0.12, v, z), q(b - 0.12, v, z)], label="pinggang")
            r = w / 2 - CF - HB / 2
            taken = [c + o for c in cross for o in (*offs, -0.107, 0.107)] + (
                [c + o for c in ROWS.values() for o in (-0.1405, 0, 0.1405)] if along else [c + o for c in LINES.values() for o in (-0.1405, 0, 0.1405)]
            )
            taken += [u + k * 0.01 for u, r, _ in pipes for k in range(-round(r / 0.01), round(r / 0.01) + 1)]
            places, s1 = [], F["s1"] / 1e3
            stops = [a + 0.05] + [v for c in cross for v in (c - w / 2, c + w / 2)] + [b - 0.05]
            for p, t in zip(stops[::2], stops[1::2]):
                places += list(np.linspace(p + 0.04, t - 0.04, max(2, math.ceil((t - p - 0.08) / s1) + 1))) if t - p > 0.12 else []
            for s_ in nudge(places, taken, 0.0145, 0.12):
                bar(
                    "Sengkang rusuk",
                    name,
                    10,
                    [q(s_, -r, bottom + CG + HB / 2), q(s_, r, bottom + CG + HB / 2), q(s_, r, top - HB / 2), q(s_, -r, top - HB / 2)],
                    True,
                    0.21,
                    "sengkang",
                )
            body("Rusuk rakit", name, *((a, b, at - w / 2, at + w / 2) if along == 0 else (at - w / 2, at + w / 2, a, b)), bottom, SLAB1 - fr.RAFT)
    d, s = rc.RAKIT["d"], rc.RAKIT["s"] / 1e3
    e = d / 1e3
    box = (u0 + 0.05, u1 - 0.05, y0 + 0.05, y1 - 0.05)
    hx, hy = hoops_at("Sengkang rusuk", 0), hoops_at("Sengkang rusuk", 1)
    starters = lambda lines: [q + o for q in lines for o in (-0.1405, 0.0, 0.1405, -0.16, 0.16)]
    low = SLAB1 - fr.RAFT + CG
    for z, way in ((low + e / 2, 1), (low + 1.5 * e, 0), (SLAB1 - C - 1.5 * e, 0), (SLAB1 - C - e / 2, 1)):
        cross = lines_x if way == 0 else lines_y
        taken = (hy if way == 0 else hx) if z < SLAB1 - 0.08 else []
        mesh(
            "Pelat rakit",
            "PR1",
            d,
            s,
            box,
            z,
            way,
            list(taken) + starters(ROWS.values() if way == 0 else LINES.values()),
            None,
            [(q - 0.17, q + 0.17) for q in cross] if z < SLAB1 - 0.08 else (),
            pipes=openings.holes("raft"),
        )
    body("Pelat rakit", "PR1", u0, u1, y0, y1, SLAB1 - fr.RAFT, SLAB1)


def build():
    if bars:
        return bars, solids
    for l in LINES:
        for r in ROWS:
            column(l, r)
    beams()
    plates()
    return bars, solids


def outside():
    """Bars that leave the concrete, or come closer to its surface than their cover allows"""
    out = collections.Counter()
    least = {"Pelat lantai": CS, "Pelat rakit": C, "Rusuk rakit": C}
    for b in bars:
        p = np.array(b["pts"])
        r = b["d"] / 2e3
        lo, hi = p.min(0) - r, p.max(0) + r
        limits = (
            np.array([(GAP, 6 - GAP), (BALCONY, BACK), (SLAB1 - fr.RIB[1], ROOF + STUB)])
            if lo[2] > SLAB1 + 0.05 or not b["kind"].startswith(("Rusuk", "Pelat rakit", "Sengkang rusuk"))
            else np.array([(fr.EDGE_OF_RAFT[0], 6 - fr.EDGE_OF_RAFT[0]), (FRONT - fr.EDGE_OF_RAFT[1], BACK + fr.EDGE_OF_RAFT[1]), (SLAB1 - fr.RIB[1], SLAB1)])
        )
        cover = least.get(b["kind"], C) - 0.0021
        gap = min((lo - limits[:, 0]).min(), (limits[:, 1] - hi).min())
        if gap < cover:
            out[f"{b['kind']} {b['label']}: {gap * 1000:.0f} mm of concrete outside it, where {cover * 1000:.0f} are asked"] += 1
    return out


def in_a_pipe():
    """Bars that a pipe, a cable or an opening for them would meet"""
    p, q, who = [], [], []
    for b in bars:
        pts = [np.array(v) for v in b["pts"]]
        for a, c in zip(pts, pts[1:] + (pts[:1] if b["closed"] else [])):
            p.append(a), q.append(c), who.append(b)
    p, q, r = np.array(p), np.array(q), np.array([b["d"] / 2e3 for b in who])
    out = collections.Counter()
    for name, rp, a, c in openings.runs():
        gap = openings.apart(p, q, a, c) - r - rp
        for i in np.nonzero(gap < 0.004)[0]:
            out[f"{who[i]['kind']} {who[i]['label']} meets {name} at {np.round((a + c) / 2, 2).tolist()}"] += 1
    for which, z in (("raft", SLAB1), ("floor", SLAB2)):
        for u0, u1, y0, y1 in openings.holes(which):
            lo, hi = np.minimum(p, q), np.maximum(p, q)
            inside = (lo[:, 0] - r < u1) & (hi[:, 0] + r > u0) & (lo[:, 1] - r < y1) & (hi[:, 1] + r > y0) & (hi[:, 2] < z + 0.01) & (lo[:, 2] > z - 0.21)
            for i in np.nonzero(inside)[0]:
                out[f"{who[i]['kind']} {who[i]['label']} crosses the opening in the {which} at {u0:.2f}, {y0:.2f}"] += 1
    return out


def as_model():
    """One half's concrete and bars as solids for SketchUp"""
    TAGS = ["01 Beton", "02 Kolom", "03 Balok", "04 Pelat", "05 Rakit dan rusuk", "06 Sengkang"]
    parts = []

    def tag_of(kind):
        return (
            TAGS[5]
            if kind.startswith("Sengkang")
            else TAGS[1]
            if kind == "Kolom"
            else TAGS[2]
            if kind.startswith("Balok")
            else TAGS[3]
            if kind == "Pelat lantai"
            else TAGS[4]
        )

    for s in solids:
        x0, x1, y0, y1, z0, z1 = s["b"]
        ring = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]
        holes = (
            [[(a, c, z0) for a, c in ((s["hole"][0], s["hole"][2]), (s["hole"][1], s["hole"][2]), (s["hole"][1], s["hole"][3]), (s["hole"][0], s["hole"][3]))]]
            if "hole" in s
            else []
        )
        parts.append(
            dict(group="Struktur satu unit", name=f"{s['kind']} {s['name']}", tag=TAGS[0], material="Beton", outline=ring, vec=(0, 0, z1 - z0), holes=holes)
        )
    n = collections.Counter()
    for b in bars:
        pts = [np.array(p) for p in b["pts"]]
        for p, q in zip(pts, pts[1:] + (pts[:1] if b["closed"] else [])):
            v = q - p
            L = np.linalg.norm(v)
            if L < 1e-6:
                continue
            v = v / L
            e = np.cross(v, (0, 0, 1.0) if abs(v[2]) < 0.9 else (1.0, 0, 0))
            e /= np.linalg.norm(e)
            f = np.cross(v, e)
            r = b["d"] / 2e3
            n[b["kind"]] += 1
            ring = [tuple(map(float, p + r * (math.cos(a) * e + math.sin(a) * f))) for a in np.arange(6) * math.pi / 3]
            parts.append(
                dict(
                    group="Struktur satu unit",
                    name=f"{b['kind']} {b['member']} D{b['d']} {n[b['kind']]}",
                    tag=tag_of(b["kind"]),
                    material="Baja",
                    outline=ring,
                    vec=tuple(map(float, v * L)),
                    holes=[],
                )
            )
    from project import NOTE, REVISION

    view = dict(name="Tulangan satu unit", tags=TAGS, eye=(-9.0, -7.0, 9.0), target=(3.0, 8.0, 2.5), ortho=None)
    return dict(
        note=NOTE + f" Rev {REVISION}",
        parts=parts,
        components=[],
        instances=[],
        tags=TAGS,
        materials={"Beton": (200, 200, 196, 0.25), "Baja": (150, 84, 50, 1)},
        scenes=[view, dict(view, name="Tanpa beton", tags=TAGS[1:])],
    )


def trial():
    """A pipe that was moved after the bars were laid has to be noticed"""
    build()
    sound = in_a_pipe()
    real = openings.runs()
    openings.runs = lambda: [(n, r, a + (0.09, 0, 0), b + (0.09, 0, 0)) if "kotor" in n else (n, r, a, b) for n, r, a, b in real]
    found = in_a_pipe()
    good = not sound and found
    print(f"{'ok  ' if good else 'MISS'} waste pipes moved by 90 mm meet bars at {len(found)} places")
    print(f"=> {int(bool(good))} of 1 fault in the bars was noticed")
    return not good


if __name__ == "__main__":
    if sys.argv[1:] == ["trial"]:
        raise SystemExit(trial())
    build()
    kg = sum(b["cut"] * b["d"] ** 2 * 0.006165 for b in bars)
    concrete = sum((s["b"][1] - s["b"][0]) * (s["b"][3] - s["b"][2]) * (s["b"][5] - s["b"][4]) for s in solids)
    bad = 0
    for pair, (count, deep, where) in sorted(bar_clash.find(bars).items(), key=lambda kv: -kv[1][0]):
        bad += count
        print(f"FAIL {count} x {pair[0]} / {pair[1]}: up to {deep * 1000:.0f} mm, such as {where}")
    for what, count in [*outside().items(), *in_a_pipe().items()]:
        bad += count
        print(f"FAIL {count} x {what}")
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            json.dump(as_model(), f)
    print(
        f"=> {len(bars)} bars, {kg:.0f} kg, no two in one place, all in concrete, and none in a pipe or an opening ({len(openings.runs())} pieces of pipe and cable)"
        if not bad
        else f"=> {bad} bars are wrong"
    )
    raise SystemExit(bool(bad))
