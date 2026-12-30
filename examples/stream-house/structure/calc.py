"""The calculation of the stream house: how every load gets to the ground, what each member can take, and what changes when the ground,
the water or the wind is worse. kN, m.

  python3 -m structure.calc [FOLDER]     run from the folder of the house; writes FOLDER/reports/structure.txt and structure.json

Everything rests on structure/design.py (the layout) and structure/loads.py (the numbers, with how each is known). Simple methods on
purpose: tributary areas, lever rule, simply supported members, walls as cantilevers with a rigid roof. structure/second_solver.py
repeats the two places where a simple method could mislead with OpenSees. NOT CHECKED BY AN ENGINEER.
"""

import collections
import json
import functools
import math
import pathlib
import sys

import numpy as np
import plan as P
from actions import OPEN

from structure import design as S
from structure import loads as L

q_wind, uplift_roof = L.q_wind, L.uplift_roof
PITCH = math.hypot(1, P.SLOPE)


# ------------------------------------------------------------------ roof
def roof_reactions(**k):
    """Per support line: list of (place along it, G, Q, W up) in kN, from every rafter"""
    V = dict(L.V, **k)
    _, rafters, _, lines = S.roof_framing()
    out, hung = collections.defaultdict(list), collections.defaultdict(lambda: np.zeros(3))
    worst = 0.0
    for r in rafters:
        marks = [s for s, _ in r["supports"]]
        for j, (s, i) in enumerate(r["supports"]):
            a = (marks[j - 1] + s) / 2 if j else r["s0"]
            b = (marks[j + 1] + s) / 2 if j + 1 < len(marks) else r["s1"]
            area = max(b - a, 0) * S.RAFTER_S
            open_ = r["size"] != "truss" and r["roof"] in ("water", "front", "grandparents")
            up = uplift_roof(open_=open_, **k) if open_ else uplift_roof(**k)
            f = np.array([V["G_roof"] * area * PITCH, V["Q_roof"] * area, up * area])
            worst = max(worst, f[2])
            if i is None:
                hung[r["roof"]] += f
            else:
                out[i].append((r["at"], *f, r["roof"]))
    # ridges and hips hand their load to the walls and beams below, in the share that each of these already has of this roof
    for roof, f in hung.items():
        got = [(i, k_, e) for i, es in out.items() for k_, e in enumerate(es) if e[4] == roof]
        total = sum(e[1] for _, _, e in got) or 1.0
        for i, k_, e in got:
            share = e[1] / total
            out[i][k_] = (e[0], e[1] + f[0] * share, e[2] + f[1] * share, e[3] + f[2] * share, roof)
    return out, lines, worst


# ------------------------------------------------------------------ takedown
def lever(s, at):
    """Shares of a load at s between the supports at the sorted places `at`"""
    if not at:
        return {}
    if s <= at[0]:
        return {0: 1.0}
    if s >= at[-1]:
        return {len(at) - 1: 1.0}
    k = int(np.searchsorted(at, s)) - 1
    t = (s - at[k]) / (at[k + 1] - at[k])
    return {k: 1 - t, k + 1: t}


def takedown(**k):
    """Loads of every wall and post, then of every pile. Forces are arrays [G, Q, wind uplift]"""
    V = dict(L.V, **k)
    reactions, lines, worst_strap = roof_reactions(**k)
    Z = lambda: np.zeros(3)
    wall = {i: Z() for i in range(1, len(P.WALLS) + 1)}
    for i, w in enumerate(P.WALLS, 1):
        h = S.wall_z1(w) - w.floor
        face = (w.b - w.a) * h - sum((b - a) * min(head, h - 0.12) for a, b, sill, head, _ in w.openings)
        kpa = V[dict(block="w_block", stud="w_stud", light="w_light")[S.kind_of(w)]]
        wall[i][0] += kpa * face
    posts = collections.defaultdict(Z)  # (x, y) of a post -> load
    house_posts = [(x, y) for x, y in P.POSTS] + [(P.W2 + 0.1, 39.3), (P.E0 - 0.1, 39.3), (P.W2 + 0.14, 28.46), (P.UP + 0.95, 28.46)]
    porch = [(x, P.PORCH[2] + 0.245) for x in (2.0, 4.5, 7.6, 10.1, P.PORCH[1] - 0.17)]
    beams_load = {}
    for i, es in reactions.items():
        ln = lines[i]
        G, Q, W = (sum(e[j] for e in es) for j in (1, 2, 3))
        if ln["wall"]:
            wall[ln["wall"]] += (G, Q, W)
            continue
        beams_load[ln["what"]] = dict(G=G, Q=Q, W=W, span=0.0, a=ln["a"], b=ln["b"])
        if ln["kind"] == "ledger":  # into the walls of the upper room, which carry it down
            upper = [n for n, w in enumerate(P.WALLS, 1) if w.floor == P.U and w.way == ln["way"] and abs(S.centre_line(w) - ln["at"]) < 0.3]
            if not upper:  # a valley board on the roof beside it: down that roof's rafters into the nearest wall of its terrace
                near = [(abs(S.centre_line(w) - ln["at"]), n) for n, w in enumerate(P.WALLS, 1) if w.floor == ln["floor"] and w.way == ln["way"]]
                upper = [min(near)[1]]
            wall[upper[0]] += (G, Q, W)
            continue
        cand = porch if ln["what"] == "Beam of the porch roof" else house_posts
        along = lambda p: p[0] if ln["way"] == "x" else p[1]
        across = lambda p: p[1] if ln["way"] == "x" else p[0]
        on = sorted((p for p in cand if abs(across(p) - ln["at"]) < 0.2 and ln["a"] - 0.3 <= along(p) <= ln["b"] + 0.3), key=along)
        for e in es:
            for j, share in lever(e[0], [along(p) for p in on]).items():
                posts[on[j]] += np.array(e[1:4]) * share
        places = [along(p) for p in on]
        span = max((b - a for a, b in zip(places, places[1:])), default=ln["b"] - ln["a"])
        beams_load[ln["what"]]["span"] = span
    # the porch roof, which is a plane of its own: half to its beam and posts, half to the street wall of the home
    x0, x1, y0, y1, *_ = P.PORCH
    area = (x1 - x0) * (y1 - y0) / 2
    half = np.array([V["G_roof"] * area, V["Q_roof"] * area, uplift_roof(open_=True, **k) * area])
    for j, x in enumerate((2.0, 4.5, 7.6, 10.1, P.PORCH[1] - 0.17)):
        posts[porch[j]] += half * (0.14 if j == 0 else 0.215)
    wall[1] += half
    beams_load["Beam of the porch roof"] = dict(G=half[0], Q=half[1], W=half[2], span=2.6, a=x0, b=x1)
    # the upper floor: joists between the walls at W2 and E0
    below = lambda x, ylo, yhi: [
        (n, w) for n, w in enumerate(P.WALLS, 1) if w.way == "y" and w.floor == P.D and abs(w.at - x) < 0.01 and w.b > ylo and w.a < yhi
    ]
    for x in (P.W2, P.E0):
        for n, w in below(x, P.KITCHEN, P.BACK):
            lo, hi = max(w.a, P.KITCHEN), min(w.b, P.BACK)
            for a, b, g, q in (
                (lo, min(hi, 37.9), V["G_timber_floor"] + V["G_partitions"], V["Q_floor"]),
                (max(lo, 37.9), hi, V["G_timber_floor"] + V["G_paving"], V["Q_balcony"]),
            ):
                if b > a:
                    area = (b - a) * (P.E0 - P.W2) / 2
                    wall[n] += (g * area, q * area, 0)
    # upper walls stand on the lower walls, or on the floor beam of the sea frame
    index = {(w.way, round(w.at, 2), w.floor): n for n, w in enumerate(P.WALLS, 1)}
    for n, w in enumerate(P.WALLS, 1):
        if w.floor != P.U:
            continue
        load = wall[n]
        if w.way == "y" and w.at == P.W2:
            wall[index["y", round(P.W2, 2), P.D]] += load
        elif w.way == "y" and w.at == P.E0:
            targets = below(P.E0, P.KITCHEN, 37.9)
            total = sum(min(t.b, 37.9) - max(t.a, P.KITCHEN) for _, t in targets)
            for m, t in targets:
                wall[m] += load * (min(t.b, 37.9) - max(t.a, P.KITCHEN)) / total
        elif w.way == "x" and w.at == 37.9:
            for x in (P.W2, P.E0):
                m = [m for m, t in below(x, 37.0, P.BACK)][0]
                wall[m] += load / 2
        else:  # the street wall of the upper room and its partition
            wall[index["x", round(P.KITCHEN, 2), P.D]] += load
    return dict(wall=wall, posts=posts, beams=beams_load, strap=worst_strap, reactions=reactions, lines=lines, house_posts=house_posts)


def pile_loads(take, **k):
    """(G, Q, wind uplift) of every pile, with its own weight at the length it is built with"""
    N, total_in, points = pile_shares(take, **k)
    N[:, 0] += [own_weight(length) for length in pile_lengths()]
    return N, total_in, points


def own_weight(length):
    """Of one pile, less the water it displaces, kN"""
    return 24 * math.pi * S.PILE_D**2 / 4 * length * 0.6


@functools.lru_cache(maxsize=None)
def pile_lengths():
    """The shortest of S.PILE_LENGTHS with which each pile carries its load, with a twentieth to spare, in ground half as strong as assumed"""
    weak = dict(pile_skin=L.V["pile_skin"] / 2, pile_end=L.V["pile_end"] / 2)
    N = pile_shares(takedown())[0]
    return tuple(
        next((h for h in S.PILE_LENGTHS if n[0] + own_weight(h) + 0.7 * n[1] <= 0.95 * pile_capacity(h, **weak)["push"]), S.PILE_LENGTHS[-1]) for n in N
    )


def pile_shares(take, **k):
    V = dict(L.V, **k)
    beams, piles = S.foundation()
    N = np.zeros((len(piles), 3))
    total_in = np.zeros(3)
    points = []  # (beam index, place along, load), for the second solver

    def drop(B, bi, s, f):
        on = [(x, i) for x, i in B["piles"]]
        for j, share in lever(s, [x for x, _ in on]).items():
            N[on[j][1]] += f * share
        total_in[:] += f
        points.append((bi, s, f))

    def nearest(x, y, floor=None):
        best = None
        for bi, B in enumerate(beams):
            if not B["piles"] or floor is not None and abs(S.floor_z(B["floor"], *S.point(B["way"], B["at"], B["a"])) - floor) > 0.9:
                continue
            s, c = (x, y) if B["way"] == "x" else (y, x)
            t = min(max(s, B["a"]), B["b"])
            d = math.hypot(s - t, c - B["at"])
            if best is None or d < best[0]:
                best = (d, bi, t)
        return best

    for n, w in enumerate(P.WALLS, 1):
        if w.floor >= 1:
            continue
        step = max(1, round((w.b - w.a) / 0.25))
        for j in range(step):
            s = w.a + (w.b - w.a) * (j + 0.5) / step
            x, y = S.point(w.way, S.centre_line(w), s)
            d, bi, t = nearest(x, y, w.floor)
            drop(beams[bi], bi, t, take["wall"][n] / step)
    for (x, y), f in take["posts"].items():
        if (abs(y - P.PORCH[2] - 0.245) < 0.01) or (abs(y - 28.46) < 0.01):
            continue  # these stand on their own pads
        d, bi, t = nearest(x, y)
        drop(beams[bi], bi, t, f)
    for name, x0, x1, y0, y1, *_ in S.FLOORS:
        nx, ny = max(1, round((x1 - x0) / 0.25)), max(1, round((y1 - y0) / 0.25))
        a = (x1 - x0) * (y1 - y0) / nx / ny
        g = 24 * S.SLAB_T + V["G_slab_finish"]
        q = V["Q_balcony"] if name in ("terrace", "porch") else V["Q_floor"]
        own = [bi for bi, B in enumerate(beams) if B["floor"][0] == name]
        for i in range(nx):
            for j in range(ny):
                x, y = x0 + (x1 - x0) * (i + 0.5) / nx, y0 + (y1 - y0) * (j + 0.5) / ny
                best = None
                for bi, B in enumerate(beams):
                    if not B["piles"]:
                        continue
                    s, c = (x, y) if B["way"] == "x" else (y, x)
                    t = min(max(s, B["a"]), B["b"])
                    d = math.hypot(s - t, c - B["at"]) + (0 if bi in own else 0.05)
                    if best is None or d < best[0]:
                        best = (d, bi, t)
                drop(beams[best[1]], best[1], best[2], np.array([g * a, q * a, 0]))
    for bi, B in enumerate(beams):
        n = max(1, round((B["b"] - B["a"]) / 0.25))
        for j in range(n):
            drop(B, bi, B["a"] + (B["b"] - B["a"]) * (j + 0.5) / n, np.array([24 * S.BEAM_W * (S.BEAM_D - S.SLAB_T) * (B["b"] - B["a"]) / n, 0, 0]))
    return N, total_in, points


def pile_capacity(length=S.PILE_L, **k):
    V = dict(L.V, **k)
    skin = V["pile_skin"] * math.pi * S.PILE_D * (length - 1.0)
    return dict(push=skin + V["pile_end"] * math.pi * S.PILE_D**2 / 4, pull=0.7 * skin)


def pile_check(N, **k):
    """Every pile against its own length. The load and the capacity returned are those of the pile that is closest to its limit"""
    caps = [pile_capacity(h, **k) for h in pile_lengths()]
    G, Q, W = N[:, 0], N[:, 1], N[:, 2]
    push = G + 0.7 * Q  # working load against working capacity
    pull = np.maximum(W - 0.9 * G, 0)  # ultimate uplift against 1.1 x working capacity in tension (an assumed reduction factor on 2.5 x working)
    u = push / [c["push"] for c in caps]
    v = pull / [1.1 * c["pull"] for c in caps]
    i, j = int(np.argmax(u)), int(np.argmax(v))
    return dict(
        push_max=float(push[i]),
        push_use=float(u[i]),
        push_cap=caps[i]["push"],
        push_len=pile_lengths()[i],
        pull_max=float(pull[j]),
        pull_use=float(v[j]),
        pull_cap=1.1 * caps[j]["pull"],
    )


# ------------------------------------------------------------------ members
PORCH_PIER = S.PORCH_PIER


def members(take, **k):
    """A list of dict(group, name, what, demand, capacity, unit)"""
    V = dict(L.V, **k)
    out = []
    add = lambda group, name, what, d, c, unit: out.append(dict(group=group, name=name, what=what, demand=float(d), capacity=float(c), unit=unit))
    q = q_wind(**k)
    faces, rafters, hips, _ = S.roof_framing()
    up, up_local, up_open = uplift_roof(**k), uplift_roof(local=True, **k), uplift_roof(open_=True, **k)
    grav = 1.2 * V["G_roof"] * PITCH + 1.5 * V["Q_roof"]
    for size, panel in (("exposed", None), ("exposed deep", None), ("truss", 1.8)):
        rs = [r for r in rafters if r["size"] == size]
        span = panel or max(r["span"] for r in rs)
        b, d = S.RAFTER[size]
        p = up_open if size != "truss" else up
        M = p * S.RAFTER_S * span**2 / 8
        label = f"{size} rafter {b * 1000:.0f} x {d * 1000:.0f} LVL at {S.RAFTER_S * 1000:.0f}, span {span:.2f}"
        add("roof", label, "bending, wind lifting", M, L.lvl_bending(b, d, 1.0), "kNm")
        add("roof", label, "bending, own weight and a worker", grav * S.RAFTER_S * span**2 / 8, L.lvl_bending(b, d, 0.8), "kNm")
        I = b * d**3 / 12
        add(
            "roof",
            label,
            "sag, G + Q (span/250)",
            L.beam_defl((V["G_roof"] * PITCH + V["Q_roof"]) * S.RAFTER_S, span, L.M["lvl"]["E"], I) * 1000,
            span / 0.25,
            "mm",
        )
        add(
            "roof",
            label,
            "lift in a frequent storm (span/150)",
            L.beam_defl(p * V["V_s_ratio"] ** 2 * S.RAFTER_S, span, L.M["lvl"]["E"], I) * 1000,
            span / 0.15,
            "mm",
        )
    b, d = S.RAFTER["truss"]
    bw, bd = S.BATTEN
    Zb = bw * bd * bd / 6
    for name, p, s_b in (("battens, field of the roof", up, S.BATTEN_S), ("battens, edges, ridges, corners", up_local, 0.6)):
        M = p * s_b * S.RAFTER_S**2 / 8
        add("roof", f"{name}: 70 x 35 MGP12 at {s_b * 1000:.0f}", "bending, wind", M, 0.9 * L.M["mgp"]["fb"] * 1000 * Zb * 1.14, "kNm")
        add("roof", f"{name}: 2 x 14g stainless screws to each rafter", "pulled, wind", p * s_b * S.RAFTER_S, 2 * 2.5, "kN")
    add("roof", "strap or bracket, rafter to wall or beam (316 stainless)", "pulled, wind, worst bearing", take["strap"], 16.0, "kN")
    # where the upper roof meets the beams that lie flush in it
    J = S.eave_joints()
    w_up, w_dn = up_local * S.RAFTER_S, grav * S.RAFTER_S
    a, span = max(J["tails"]), max(J["spans"])
    M = max(w_up * a * a / 2, w_dn * a * a / 2 + 1.5 * 1.1 * a)
    add(
        "roof",
        f"tail of a rafter past a flush beam, {a:.2f}: strap 2 x 40 in 316 over the top, 10 screws 14g",
        "pulled, wind or a worker on the tip",
        M / 0.12,
        15.0,
        "kN",
    )
    add(
        "roof",
        "the same tail: rod M12 in 316 through the beam near the bottom, an angle with 8 screws each end",
        "pulled, the other way of the couple",
        M / 0.12,
        15.0,
        "kN",
    )
    add(
        "roof",
        f"face hanger of a rafter at a flush beam, 316, 6 screws each side, span {span:.2f}",
        "down, G and Q with the tail",
        w_dn * (span / 2 + a) + 1.5 * 1.1,
        8.0,
        "kN",
    )
    add("roof", "the same hanger", "lifted, wind", w_up * (span / 2 + a), 6.0, "kN")
    h = max(J["hip_tails"])
    wide = 1.2  # what a hip collects past the beam, taken as two rafter spacings
    M = max(up_local * wide * h * h / 2, grav * wide * h * h / 2 + 1.5 * 1.1 * h)
    add(
        "roof",
        f"tail of a hip past a flush beam, {h:.2f}: two straps 2 x 40 and an M16 rod, angles with 12 screws",
        "pulled, the couple of the tail",
        M / 0.17,
        24.0,
        "kN",
    )
    add("roof", "face hanger of a hip, 316, 8 screws each side", "lifted or pushed", max(up_local, grav) * wide * (h + 0.6), 12.0, "kN")
    for name, length in J["beams"].items():
        w = max(up_local, grav) * (span / 2 + a)
        add("roof", f"welded saddle of the {name.lower()} on its side beams, 316, 2 M12", "one end, wind", w * length / 2, 20.0, "kN")
    add("roof", "solar panel: 4 clamps fixed into battens and rafters", "pulled, wind, one clamp", up_local * 2.0 / 4, 3.5, "kN")
    # house beams of glulam
    for name, bl in take["beams"].items():
        if "Beam" not in name and "Eave" not in name:
            continue
        span, length = bl["span"], bl["b"] - bl["a"]
        wu = max(bl["W"] - 0.9 * 0, 0) / max(length, 0.1)
        wg = (1.2 * bl["G"] + 1.5 * bl["Q"]) / max(length, 0.1)
        bb, dd = (0.13, 0.27)
        if name == "Beam of the porch roof":
            bb, dd = 0.065, 0.126
        if "Eave" in name:
            bb, dd = 0.09, 0.17
        add(
            "beams",
            f"{name}: {bb * 1000:.0f} x {dd * 1000:.0f} GL17, span {span:.2f}",
            "bending, wind",
            1.15 * wu * span**2 / 8,
            L.lvl_bending(bb, dd, 1.0, "gl"),
            "kNm",
        )
        add(
            "beams",
            f"{name}: {bb * 1000:.0f} x {dd * 1000:.0f} GL17, span {span:.2f}",
            "bending, gravity",
            1.15 * wg * span**2 / 8,
            L.lvl_bending(bb, dd, 0.8, "gl"),
            "kNm",
        )
    # posts
    worst_up = max(float(f[2] - 0.9 * f[0]) for f in take["posts"].values())
    worst_dn = max(float(1.2 * f[0] + 1.5 * f[1]) for f in take["posts"].values())
    add("posts", "post head and foot: stainless stirrup with 2 M16 through bolts", "pulled, wind, worst post", worst_up, 56.0, "kN")
    add("posts", "timber post 140 x 140 GL17, 3.5 m long", "pushed", worst_dn, 180.0, "kN")
    add("posts", f"steel post SHS {S.POST_SHS * 1000:.0f} x 5 in the piers, 3.0 m", "pushed", worst_dn, 290.0, "kN")
    # lintels: the load of the wall above, spread over its length
    seen = {}
    for name, i, way, at, a, b, z0, z1, thick, kind in S.lintels():
        w = P.WALLS[i - 1]
        f = take["wall"][i] / (w.b - w.a)
        span = max(o[1] - o[0] for o in w.openings if a - 0.01 <= o[0] and o[1] <= b + 0.01)
        down, lift = 1.2 * f[0] + 1.5 * f[1], max(f[2] - 0.9 * f[0], 0)
        M = max(down, lift) * span**2 / 8
        depth = z1 - z0
        if kind == "block":
            cap = L.rc_bending(L.bar_area(2, 16), max(depth - 0.06, 0.05), thick, fc=12.0, phi=0.75)
            label = f"block lintel {depth * 1000:.0f} deep, 2 N16 top and bottom"
        elif kind == "LVL":
            cap = L.lvl_bending(thick, depth, 0.8)
            label = f"LVL lintel 2/45 x {depth * 1000:.0f}"
        else:
            cap = 0.9 * L.M["steel"]["fy"] * 1000 * {0.30: 2.6e-4, 0.24: 1.9e-4, 0.19: 1.3e-4}.get(round(depth, 2), 1.3e-4)
            label = f"steel channel {depth * 1000:.0f} deep"
        use = M / cap
        if use > seen.get(kind, (0,))[0]:
            seen[kind] = (use, f"{label}, worst: wall {i}, span {span:.2f}", M, cap)
    for _, name, M, cap in seen.values():
        add("lintels", name, "bending", M, cap, "kNm")
    # a column of the sea frame of the upper room comes down over the glass doors of the living room
    u = upper(**k)
    P_col = u["couple"] + 1.2 * u["weight"] / 4
    a_, span = 1.09, 2.41
    label = "lintel under the column of the sea frame: 190 block 390 deep with the bond beam, 2 N16 top and bottom"
    add("lintels", label, "bending, column load from above", P_col * a_ * (span - a_) / span, L.rc_bending(402, 0.39 - 0.06, 0.188), "kNm")
    add("lintels", label, "shear", P_col * (span - a_) / span, L.rc_shear(0.188, 0.39 - 0.06, Asv_mm2=157, s_m=0.2), "kN")
    # the upper floor
    span = P.E0 - P.W2
    wq = V["Q_floor"] * 0.45
    w = (V["G_timber_floor"] + V["G_partitions"]) * 0.45 + wq
    I = 0.045 * 0.24**3 / 12
    add("upper floor", "joist 240 x 45 LVL at 450, span 4.33", "bending", (1.2 * (w - wq) + 1.5 * wq) * span**2 / 8, L.lvl_bending(0.045, 0.24, 0.8), "kNm")
    add("upper floor", "joist 240 x 45 LVL at 450, span 4.33", "sag, G + Q (span/300)", L.beam_defl(w, span, L.M["lvl"]["E"], I) * 1000, span / 0.3, "mm")
    add(
        "upper floor",
        "joist 240 x 45 LVL at 450, span 4.33",
        "bounce: sag under 1 kN (mm)",
        1000 * 1.0 * span**3 / (48 * L.M["lvl"]["E"] * 1000 * I) / 3,
        2.0,
        "mm",
    )
    # the balcony: under its tray, so shallower
    wq = V["Q_balcony"] * 0.45
    w = (V["G_timber_floor"] + 0.2) * 0.45 + wq
    I = 0.090 * 0.17**3 / 12
    label = "joist of the balcony 2/170 x 45 LVL at 450 under the drained tray, span 4.33"
    add("upper floor", label, "bending", (1.2 * (w - wq) + 1.5 * wq) * span**2 / 8, L.lvl_bending(0.090, 0.17, 0.8), "kNm")
    add("upper floor", label, "sag, G + Q (span/300)", L.beam_defl(w, span, L.M["lvl"]["E"], I) * 1000, span / 0.3, "mm")
    # slab and ground beams
    span = max_slab_span()
    wu = 1.2 * (24 * S.SLAB_T + V["G_slab_finish"]) + 1.5 * V["Q_balcony"]
    add(
        "ground floor",
        f"suspended slab {S.SLAB_T * 1000:.0f}, N12 at 200 top and bottom, both ways, span {span:.2f}",
        "bending",
        wu * span**2 / 8,
        L.rc_bending(565, S.SLAB_T - 0.051),
        "kNm/m",
    )
    add("ground floor", "suspended slab 200", "span over effective depth (32)", span / (S.SLAB_T - 0.051), 32.0, "-")
    beams, piles = S.foundation()
    N, _, points = pile_loads(take, **k)
    worst = (0, 0, 0, 0)
    for bi, B in enumerate(beams):
        at = [s for s, _ in B["piles"]]
        if len(at) < 1:
            continue
        marks = sorted({B["a"], *at, B["b"]})
        for a, b in zip(marks, marks[1:]):
            here = sum((f for j, s, f in points if j == bi and a <= s < b), np.zeros(3))
            gap = b - a
            if gap < 0.3:
                continue
            w = max(1.2 * here[0] + 1.5 * here[1], here[2] - 0.9 * here[0]) / gap
            M = w * gap**2 / (8 if a in at and b in at else 2)
            V_ = w * gap / (2 if a in at and b in at else 1)
            if M > worst[0]:
                worst = (M, max(V_, worst[1]), gap, w)
            worst = (worst[0], max(V_, worst[1]), worst[2], worst[3])
    As = L.bar_area(4, 16)
    add(
        "ground floor",
        f"ground beam {S.BEAM_W * 1000:.0f} x {S.BEAM_D * 1000:.0f}, 4 N16 top and bottom, worst span {worst[2]:.2f}",
        "bending",
        worst[0],
        L.rc_bending(As, S.BEAM_D - 0.076, S.BEAM_W),
        "kNm",
    )
    add("ground floor", "ground beam, N10 stirrups at 200", "shear", worst[1], L.rc_shear(S.BEAM_W, S.BEAM_D - 0.076, Asv_mm2=157, s_m=0.2), "kN")
    pc = pile_check(N, **k)
    add(
        "piles",
        f"concrete pile {S.PILE_D * 1000:.0f} dia, {pc['push_len']:.0f} m, closest to its limit",
        "pushed, G + 0.7 Q (working)",
        pc["push_max"],
        pc["push_cap"],
        "kN",
    )
    add("piles", "the pile closest to lifting", "pulled, wind less 0.9 G (ultimate)", pc["pull_max"], pc["pull_cap"], "kN")
    add("piles", "6 N16 in the pile", "steel in tension", pc["pull_max"], 0.85 * 6 * 201 * 500 / 1000, "kN")
    # walls of block, across their face
    p = V["Cp_wall"] * q
    h = 2.9
    add(
        "block walls",
        "190 block, N16 at 400 in filled cores",
        "wind on the face, 2.9 m between slab and bond beam",
        p * h**2 / 8,
        block_bending(0.095, 503),
        "kNm/m",
    )
    add(
        "block walls",
        "stud walls to the court, 90 x 45 F17 at 450",
        "wind on the face, 3.0 m",
        p * 0.45 * 3.0**2 / 8,
        0.9 * 45 * 1000 * 0.045 * 0.09**2 / 6,
        "kNm",
    )
    up_line = max((max(take["wall"][i][2] - 0.9 * take["wall"][i][0], 0) / (w.b - w.a) for i, w in enumerate(P.WALLS, 1) if not S.is_block(w)), default=0)
    add("block walls", "tie-down rod M12 in stud and upper walls, at most 1.8 apart", "pulled, wind", up_line * 1.8, 0.8 * 84 * 400 / 1000, "kN")
    up_block = max(max(take["wall"][i][2] - 0.9 * take["wall"][i][0], 0) / (w.b - w.a) for i, w in enumerate(P.WALLS, 1) if S.is_block(w))
    add("block walls", "N16 at 400 from beam to bond beam", "uplift per metre", up_block, 0.85 * 503 * 500 / 1000, "kN/m")
    porch_up = max((float(f[2] - 0.9 * f[0]) for (x, y), f in take["posts"].items() if abs(y - P.PORCH[2] - 0.245) < 0.01), default=0.0)
    pull = 0.7 * V["pile_skin"] * math.pi * S.PILE_D * (PORCH_PIER - 0.3)
    add(
        "posts",
        f"porch post: its own concrete pile {S.PILE_D * 1000:.0f} x {PORCH_PIER}",
        "pulled, wind less the post's own weight",
        max(porch_up, 0),
        1.1 * pull + 24 * math.pi * S.PILE_D**2 / 4 * PORCH_PIER * 0.9,
        "kN",
    )
    anchors = panel_anchors(**k)
    T, _, i, n = max(anchors)
    add("bracing", f"M20 8.8 rod at the end of a panel, wall {i}, cast into the ground beam", "pulled, couple of the panel", T, 160.0, "kN")
    T, ground, i, n = max(anchors, key=lambda r: r[0] / r[1])
    add("bracing", f"ground beam and piles under the end of a panel, wall {i}", "pulled, couple of the panel", T, ground, "kN")
    out += outdoor(**k)
    return out


def max_slab_span():
    """Twice the largest distance from a point of the slab to the nearest beam"""
    beams, _ = S.foundation()
    worst = 0.0
    for name, x0, x1, y0, y1, *_ in S.FLOORS:
        for i in range(int((x1 - x0) / 0.15)):
            for j in range(int((y1 - y0) / 0.15)):
                x, y = x0 + 0.15 * (i + 0.5), y0 + 0.15 * (j + 0.5)
                best = 99
                for B in beams:
                    s, c = (x, y) if B["way"] == "x" else (y, x)
                    best = min(best, math.hypot(s - min(max(s, B["a"]), B["b"]), c - B["at"]))
                worst = max(worst, best)
    return 2 * worst


def block_bending(d, As, fm=8.0):
    """Design strength of a filled and reinforced block wall across its face, kNm per m"""
    a = As * 500 / (0.85 * fm * 1000)  # mm
    return 0.75 * As * 500 * (d * 1000 - a / 2) / 1e6


def broms_short(D, length, e, su):
    """Ultimate sideways force on a free head pier in cohesive ground (Broms), for a force at height e over the ground"""
    lo, hi = 0.1, 2000.0
    for _ in range(60):
        H = (lo + hi) / 2
        f = H / (9 * su * D)
        g = length - 1.5 * D - f
        need = H * (e + 1.5 * D + 0.5 * f)
        if g > 0 and need <= 2.25 * D * su * g * g:
            lo = H
        else:
            hi = H
    return lo


def outdoor(**k):
    """Walls, fences, water structures, stair, bridge"""
    V = dict(L.V, **k)
    out = []
    add = lambda group, name, what, d, c, unit: out.append(dict(group=group, name=name, what=what, demand=float(d), capacity=float(c), unit=unit))
    q = q_wind(**k)
    p = V["Cp_free"] * q
    for name, high, t, d_bar in (("wall to the street, 190 block, N16 at 400", 2.19, 0.20, 0.095), ("garden wall, 140 block, N16 at 400", 2.0, 0.15, 0.07)):
        add("boundary walls", name, "bending at its foot, storm", p * high**2 / 2, block_bending(d_bar, 503), "kNm/m")
        H = p * high * S.WALL_PIER_S
        ult = broms_short(S.WALL_PIER_D, S.WALL_PIER_L, high / 2 + 0.35, V["soil_su"])
        add(
            "boundary walls",
            f"{name}: pier {S.WALL_PIER_D * 1000:.0f} x {S.WALL_PIER_L:.1f} at {S.WALL_PIER_S}",
            "sideways, storm (0.6 of Broms)",
            H,
            0.6 * ult,
            "kN",
        )
        add("boundary walls", f"{name}: pier, 6 N16", "bending", H * (high / 2 + 0.35 + 0.5), 62.0, "kNm")
    # the shutters of the parents, shut in a storm: the track takes half of their wind, and the beam its own face
    w = p * (2.3 / 2 + 0.2)
    add(
        "fences",
        "beam over the shutters of the parents, 200 deep x 120 GL17 on two posts, span 4.52",
        "bending sideways as if held at its ends only",
        w * 4.52**2 / 8,
        L.lvl_bending(0.2, 0.12, 1.0, "gl"),
        "kNm",
    )
    # its two posts. Shut: the angles hold the beam, so a post takes the wind on its own face and on the leaf beside it. Open: the three leaves
    # stand one behind the other before one post, and it takes half of the wind on such a stack
    face, stack = p * 0.10 * 3.6, p * 1.25 * 2.3
    weight = 3 * 0.35 + 4.52 * 0.12 * 0.2 * 9 / 2
    lift = max(p * 4.52 * 0.12 / 2 - 0.9 * (4.52 * 0.12 * 0.2 * 9 / 2 + 0.3), 0.0)
    post = "post 100 x 95 GL17 of the shutter beam"
    add("posts", post, "down, the beam and three leaves", 1.2 * weight + 0.4, 90.0, "kN")
    add("posts", post, "bending, storm, shut (leaf beside it)", (face + p * 0.6 * 2.3) * 3.6 / 8, L.lvl_bending(0.095, 0.10, 1.0, "gl"), "kNm")
    add("posts", post, "bending, storm, leaves stacked before it", (face + stack) * 3.6 / 8, L.lvl_bending(0.095, 0.10, 1.0, "gl"), "kNm")
    add(
        "posts",
        "foot of the shutter post: 316 base plate, 2 M12 anchors in the slab, stirrup with 2 M12",
        "sheared, storm, leaves stacked",
        (face + stack) / 2,
        12.0,
        "kN",
    )
    add("posts", "the same foot", "lifted, storm on the beam, less its weight", lift, 14.0, "kN")
    add("posts", "head of the shutter post: 2 straps in 316 past the track, 4 screws each", "sheared, storm, leaves stacked", (face + stack) / 2, 9.0, "kN")
    add("fences", "the same: a stainless angle to every rafter above it, at 0.6", "pulled, wind", w * 0.6, 5.0, "kN")
    add(
        "boundary walls",
        "car gate, sliding, on a ground beam with two guide posts 125 x 6 SHS 316",
        "post bending, storm (gate shut)",
        p * 4.9 * 1.9 * 0.7 / 2 * 1.0,
        0.9 * 205 * 1000 * 1.1e-4,
        "kNm",
    )
    # the pedestrian gate: two piers 1.7 long with a roof. The wind pushes both across, one in part behind the other (1.5 piers in all)
    y0, y1 = S.GATE_PIER_Y
    face = (y1 - y0) * 2.66
    push = V["Cp_free"] * q * face
    M = push * 1.33
    add(
        "retaining",
        "gate pier: filled core 200, 5 N16 from its footing",
        "bending at its foot, storm",
        M,
        block_bending(0.10, 1005 / 1.7 * 1.0) * (y1 - y0),
        "kNm",
    )
    lever = S.gate_piers()[1] - S.gate_piers()[0]
    couple = 1.5 * push * (1.33 + 0.35) / lever  # the two footings turn as one frame with the cross beams
    lifted = couple + uplift_roof(open_=True, **k) * 2.2 * 2.0 / 2
    weight = 22 * S.GATE_PIER_W * face + 24 * 0.45 * S.GATE_FOOT_DEEP * 1.8
    skin = V["pile_skin"] * math.pi * S.PILE_D * S.GATE_PILE_L
    add(
        "retaining",
        "gate piers: two short piles under each",
        "pulled: overturning and the roof, less 0.9 of the weight",
        max(lifted - 0.9 * weight, 0) / 2,
        1.1 * 0.7 * skin,
        "kN",
    )
    add(
        "retaining",
        "gate piers: two cross beams 300 x 350 under the path, 4 N16",
        "bending, holding the two footings against turning",
        1.5 * push * 1.68 / 2,
        L.rc_bending(L.bar_area(2, 16), S.GATE_FOOT_DEEP - 0.076, 0.30),
        "kNm",
    )
    w = S.bed_wall()
    high, k0 = P.BANK_BED - P.GARDEN, V["soil_k0"]  # soil and water the wall holds above the lawn
    push = 1.5 * 10 * high**2 / 2 + 1.5 * k0 * 2.5 * high
    add(
        "retaining",
        "wall of the bed at the dining place, concrete 100, N10 (316) at 250 both ways",
        "bending at the lawn, soil and water behind it, people on the bed",
        1.5 * 10 * high**3 / 6 + 1.5 * k0 * 2.5 * high**2 / 2,
        L.rc_bending(314, 0.05),
        "kNm/m",
    )
    deep = P.GARDEN - w["foot"]
    add("retaining", "the same: the ground before its foot", "pushed over, held by the ground below the lawn", push, 0.6 * 3.0 * 8 * deep**2 / 2, "kN/m")
    # glass fences
    # the pool glass stands 100 deep in a channel; per metre of fence the storm, or 0.75 kN/m leaning at 1.2 (assumed)
    push = V["Cp_glassfence"] * q * 1.2
    turn = max(push * 0.65, 0.75 * 1.25)
    add(
        "fences",
        "channel of the glass in its rebate: the couple of its two faces, 80 apart, on the concrete",
        "bearing over 30 of the depth",
        turn / 0.08 / 30,
        0.6 * 32 * 1000 / 1000,
        "MPa",
    )
    add(
        "fences",
        "rebate: lip of concrete 110 wide beside the channel, with the rebate 85 deep",
        "shear at its root",
        turn / 0.08,
        0.75 * 0.17 * 32**0.5 * 0.11 * 1000,
        "kN/m",
    )
    add("fences", "rails of stair, landing and balcony, posts at 1.2", "bending at the foot, 0.35 kN/m or 0.6 kN", max(0.35 * 1.2, 0.6) * 1.05, 1.8, "kNm")
    # stair and bridge
    add(
        "stair", "tread 290 x 42 spotted gum, span 1.0", "bending, 1.8 kN on one tread", 1.8 * 1.0 / 4 * 1.5, 0.9 * 45 * 1000 * 0.29 * 0.042**2 / 6 * 0.8, "kNm"
    )
    add("stair", "beam 65 x 300 F17, two, span 4.6", "bending", (1.2 * 0.6 + 1.5 * 2.0) * 0.5 * 4.6**2 / 8, L.lvl_bending(0.065, 0.3, 0.8, "f17"), "kNm")
    w = (1.2 * 0.6 + 1.5 * 3.0) * 1.5 / 2
    wide, deep = S.BRIDGE_BEAM
    add("bridge", "beam 85 x 170 F17, two, span 2.4 onto the two piers", "bending", w * 2.4**2 / 8, L.lvl_bending(wide, deep, 0.8, "f17"), "kNm")
    add("bridge", "the same", "sag, G + Q (span/300)", L.beam_defl((0.6 + 3.0) * 0.75, 2.4, L.M["f17"]["E"], wide * deep**3 / 12) * 1000, 8.0, "mm")
    # water: pressure on walls of empty basins, and lifting when the ground is full of water
    water = -V["water_depth"]  # level of the water table against the natural ground
    gs, k0, gw = V["soil_weight"], V["soil_k0"], 10.0
    for name, h, t, As, d in (
        ("swimming pool wall 200, N12 at 200 both faces (316)", 1.50, 0.20, 565, 0.144),
        ("rain tank wall 150, N12 at 200", 1.20, 0.15, 565, 0.09),
        ("pond room wall 150, N12 at 200", 1.57, 0.15, 565, 0.09),
    ):
        M = 1.5 * (k0 * (gs - gw) + gw) * h**3 / 6 + 1.5 * k0 * 2.5 * h**2 / 2 * (name.startswith("rain"))
        add("water structures", name, "empty, wet ground outside", M, L.rc_bending(As, d), "kNm/m")
    for name, lift, hold, note in flotation(water, **k):
        add("water structures", name, f"held down when empty ({note})", lift, 0.9 * hold, "kN")
    add(
        "retaining",
        "kitchen wall behind the court, 190 block: 0.55 of soil and water",
        "bending at its foot",
        1.5 * gw * 0.55**3 / 6 + 1.5 * k0 * 5 * 0.55**2 / 2,
        block_bending(0.095, 503),
        "kNm/m",
    )
    add(
        "retaining",
        f"stream and pond shell 150, N12 at 200, on piers at 2.4, under {P.DEEP_POND:.2f} of water",
        "bending between piers, water and stone",
        (1.2 * (24 * 0.15 + 4.0) + 1.5 * 10 * P.DEEP_POND) * 2.4**2 / 8,
        L.rc_bending(565, 0.09),
        "kNm/m",
    )
    # the garden side. The glass: a line load of wind on the pane
    push = V["Cp_glassfence"] * q * 1.2  # kN per m of fence
    H, arm = push * 2.4, 0.65 + 0.2
    ult = broms_short(S.PILE_D, S.GLASS_PILE_L, arm, V["soil_su"])
    add(
        "fences",
        "footing beam of the glass 300 x 450, 4 N16 (316), N10 at 200",
        "twisting between piles at 2.4",
        push * arm * 1.2,
        0.75 * 2 * 0.05 * 79 * 500 / 0.2 / 1000 * 0.9,
        "kNm",
    )
    add("fences", f"short pile 350 x {S.GLASS_PILE_L} under the glass, at 2.4", "sideways, storm (0.6 of Broms)", H, 0.6 * ult, "kN")
    add(
        "retaining",
        "seat wall before the beds: 140 block, N12 at 400, faced with stone",
        "bending at its foot, soil and a surcharge",
        1.5 * (k0 * gs * 0.45**3 / 6 + k0 * 5 * 0.45**2 / 2),
        block_bending(0.07, 283),
        "kNm/m",
    )
    add(
        "retaining",
        "seat wall: footing 350 x 300 on piles at 2.4",
        "a person jumping on the cap (4 kN) and its own weight, per pile",
        4.0 + 2.4 * (22 * 0.27 * 0.95 + 24 * 0.35 * 0.3),
        pile_capacity(**k)["push"],
        "kN",
    )
    h = 0.85
    soil = k0 * gs * h**2 / 2 + k0 * 5 * h
    M = 1.5 * (k0 * gs * h**3 / 6 + k0 * 5 * h**2 / 2) + push * (h + 0.65)
    # the glass at the end: per metre, the storm on 1.25 of glass or 0.75 kN/m leaning at 1.2 (assumed), about the foot of its side channel
    wind = V["Cp_glassfence"] * q * 1.25
    at_floor = max(wind * 0.65, 0.75 * 1.2 * 1.5)
    shear = max(wind, 0.75 * 1.5)
    foot = at_floor + shear * S.CAP_REBATE[1]
    arm = S.CAP_REBATE[1] - S.CAP_ANCHOR["down"]
    add(
        "fences",
        "glass at the end of the garden: channel 200 deep bolted to the side of the capping beam, M12 316 chemical at 200",
        "pulled, per anchor (supplier to confirm)",
        foot / arm * S.CAP_ANCHOR["apart"],
        12.0,
        "kN",
    )
    add(
        "fences",
        "the same: concrete behind the anchors, 210 wide, 110 embedment",
        "shear on the breaking face, per metre",
        foot / arm,
        0.75 * 0.17 * 32**0.5 * 0.11 * 1000,
        "kN/m",
    )
    add(
        "fences",
        "the same: N16 at 400 of the end wall, up into the capping beam",
        "bending under the cap",
        at_floor + shear * S.CAP_DEEP,
        L.rc_bending(503, 0.19, 1.0),
        "kNm/m",
    )
    add(
        "retaining",
        "wall at the end of the garden, 250, N16 at 400: holds 0.85 of fill and the glass",
        "bending at its foot",
        M,
        block_bending(0.12, 503),
        "kNm/m",
    )
    H = (soil + push) * 1.8
    e = M * 1.8 / H
    add(
        "retaining",
        f"its short piles 350 x {S.END_PILE_L} at 1.8",
        "sideways (0.6 of Broms)",
        H,
        0.6 * broms_short(S.PILE_D, S.END_PILE_L, e, V["soil_su"]),
        "kN",
    )
    add("retaining", "its short piles, 6 N16", "bending", M * 1.8, 42.0, "kNm")
    return out


def flotation(water, **k):
    """(name, upward force, weight that holds, note). water: level of the ground water, against the natural ground"""
    skin = dict(L.V, **k)["pile_skin"]
    held = lambda d, length: 0.7 * skin * math.pi * d * length  # one pile in tension
    out = []
    # rain tank: outer 4.6 x 2.3, toes 0.25, from z = -2.30 to -0.70, cover up to the drive
    a, c, b, d = 2.30, 1.90, 6.90, 4.20
    top = P.land(3.0) + water
    lift = 10 * max(top - (-2.30), 0) * (b - a + 0.5) * (d - c + 0.5)
    plan = (b - a + 0.5) * (d - c + 0.5)
    hold = 24 * (0.2 * plan * 2 + 0.15 * 1.2 * 2 * (b - a + d - c)) + 18 * (0.195 * 3.0 / 6.0 - (-0.70)) * plan
    hold += len(S.TANK_PILES) * held(S.PILE_D, S.TANK_PILE_L)
    out.append(("rain tank under the cars, on 4 tension piles", lift, hold, "lid, floor, walls, the drive above and its piles"))
    a, b, c, d = P.SWIM
    plan = (b - a + 0.43) * (d - c + 0.43)
    under = P.GARDEN - P.SWIM_DEEP - 0.3
    lift = 10 * max(P.land((c + d) / 2) + water - under, 0) * plan
    hold = 25 * (0.3 * plan + 0.2 * (P.SWIM_DEEP) * 2 * (b - a + d - c))
    piles = 8 * held(0.35, 5.0)
    out.append(("swimming pool shell with its 8 piles", lift, hold + piles, "own weight and piles; a pressure relief valve besides"))
    x0, x1, y0, y1 = P.CHAMBER
    plan = (x1 - x0) * (y1 - y0)
    under = P.POOLS[-1][2] - 0.55 - 0.20
    lift = 10 * max(P.land(40.5) + water - under, 0) * plan
    hold = 25 * (0.2 * plan + 0.15 * 1.5 * 2 * (x1 - x0 + y1 - y0)) + 4 * held(0.35, 5.0)
    out.append(("pond room with 4 piles", lift, hold, "own weight and piles"))
    # the shells of the stream and the pond, emptied while the ground is full of water: the one that lifts hardest against what holds it
    worst = []
    for (k, shape, under), (y0, y1, _) in zip(S.stream_shell(), P.POOLS):
        lift = 10 * max(P.land((max(y0, 0) + y1) / 2) + water - (under - 0.15), 0) * shape.area
        lengths = [S.stream_pier_length(y) for _, y, _ in S.stream_piers() if y0 <= y < y1]
        piers = sum(held(S.STREAM_PIER_D, n) + 24 * math.pi * (S.STREAM_PIER_D / 2) ** 2 * n for n in lengths)
        hold = (24 * 0.15 + 18 * 0.12) * shape.area + piers
        worst.append((lift / hold, k, lift, hold))
    _, k, lift, hold = max(worst)
    out.append((f"shell of pool {k + 1} of the stream, empty, with its piers", lift, hold, "rock bed, shell and piers in the ground"))
    return out


# ------------------------------------------------------------------ sideways
def wall_stiffness(length, h, E=8.0e6, t=0.19):
    """A cantilever wall, kN per m of movement, cracked (half the section)"""
    I = 0.5 * t * length**3 / 12
    return 1 / (h**3 / (3 * E * I) + 1.2 * h / (0.4 * E * 0.5 * t * length))


def block_shear(length, h, wall=None):
    """What one solid stretch of filled block can hold sideways, kN: the less of bending (2 bars at each end) and sliding shear"""
    return min(0.75 * L.bar_area(2, 20 if wall in S.STRONG_ENDS else 16) * 500 / 1000 * 0.8 * length / h, 60 * length)


ZONES = [  # name, y from, y to, x from, x to, floor, height of wall, rise of roof
    ("front terrace", P.FRONT, P.F1, P.W0, P.E2, P.A, 2.9, 1.9),
    ("suites wing", P.F1, P.WEST2, P.W0, P.W2, P.M, 2.9, 1.2),
    ("wing beside the stream", P.F1, P.EAST2, P.E0, P.E2, P.M, 2.9, 1.5),
    ("sea end, ground floor", 26.6, P.BACK, P.W0, P.E2, P.D, 3.0, 2.3),
]
PLY = dict(k=600.0, held=6.4)  # a stud wall lined with 7 mm structural ply: kN per m of movement per metre of wall; kN per metre
PANEL = dict(k=1500.0, held=24.0)  # a steel strap-braced panel inside a stud wall, of a maker who states its strength (assumed)
# SHS 89 x 5 end posts and a cross of 75 x 5 flat straps G300 on both faces: by the straps 2 x 101 kN at 18 degrees from upright = 62 kN. Taken as 45
HEAVY = dict(k=2600.0, held=45.0)


def bracing_walls(zone):
    """The stretches of wall that brace a zone: (way, line, middle along, length, stiffness, strength, what, wall)"""
    name, y0, y1, x0, x1, floor, hw, _ = zone
    out = []
    for i, w in enumerate(P.WALLS, 1):
        c = S.centre_line(w)
        inside_c = (y0 - 0.3 <= c <= y1 + 0.3) if w.way == "x" else (x0 - 0.3 <= c <= x1 + 0.3)
        overlap = min(w.b, x1 if w.way == "x" else y1) - max(w.a, x0 if w.way == "x" else y0)
        if w.floor != floor or not inside_c or overlap < 0.55:
            continue
        for a, b in S.stretches(w):
            a, b = max(a, x0 - 0.3 if w.way == "x" else y0 - 0.3), min(b, x1 + 0.3 if w.way == "x" else y1 + 0.3)
            if S.is_block(w) and b - a >= 0.55:
                out.append((w.way, c, (a + b) / 2, b - a, wall_stiffness(b - a, hw), block_shear(b - a, hw, i), "block", i))
            elif not S.is_block(w) and b - a >= 0.9:
                kind, T_ = ("steel panel", HEAVY if i in S.HEAVY_PANELS else PANEL) if i in S.STEEL_PANELS else ("ply", PLY)
                out.append((w.way, c, (a + b) / 2, b - a, T_["k"] * (b - a), T_["held"] * (b - a), kind, i))
    return out


def rigid_diaphragm(walls, centre, F, at):
    """A stiff roof on the walls. F: (Fx, Fy), pushing at the point `at`. Returns (force in each wall, movement of the centre in m, turn)"""
    xc, yc = centre
    K, load = np.zeros((3, 3)), np.array([F[0], F[1], (at[0] - xc) * F[1] - (at[1] - yc) * F[0]])
    rows = []
    for way, line, mid, *_rest in walls:
        k = _rest[1]
        r = np.array([1.0, 0.0, -(line - yc)]) if way == "x" else np.array([0.0, 1.0, line - xc])
        rows.append((k, r))
        K += k * np.outer(r, r)
    u = np.linalg.solve(K, load)
    return [k * float(r @ u) for k, r in rows], u[:2], float(u[2])


def storey_shears(**k):
    """Wind and earthquake against what the walls hold, for each part of the home and each direction, with the twist of the roof on its walls.
    The force pushes a tenth of the width off the middle, to either side, whichever is worse."""
    V = dict(L.V, **k)
    q = q_wind(**k)
    out = []
    for zone in ZONES:
        name, y0, y1, x0, x1, floor, hw, hr = zone
        walls = bracing_walls(zone)
        ends = {}
        middle = ((x0 + x1) / 2, (y0 + y1) / 2)
        for way in ("x", "y"):  # the direction of the force
            face = y1 - y0 if way == "x" else x1 - x0
            F_wind = q * (V["Cp_drag"] * face * hw / 2 + V["Cp_roofdrag"] * face * hr * 0.75)
            if name.startswith("sea end"):
                F_wind += upper_wind(way, **k) * (0.6 if way == "x" else 1.0)  # the upper storey hands its force down
            W = (x1 - x0) * (y1 - y0) * 0.8 + sum(
                (w.b - w.a) * hw / 2 * V["w_block"]
                for w in P.WALLS
                if w.floor == floor
                and S.is_block(w)
                and y0 <= (w.at if w.way == "x" else (w.a + w.b) / 2) <= y1
                and x0 <= (w.at if w.way == "y" else (w.a + w.b) / 2) <= x1
            )
            if name.startswith("sea end"):
                W += 130.0  # the upper storey and its floor, rounded up from the takedown
            F_quake = L.quake_coefficient(**k) * W
            F = max(F_wind, F_quake)
            best = None
            for sign in (-1, 1):
                off = sign * 0.1 * face
                at = (middle[0], middle[1] + off) if way == "x" else (middle[0] + off, middle[1])
                forces, move, turn = rigid_diaphragm(walls, middle, (F, 0) if way == "x" else (0, F), at)
                uses = [abs(f) / w[5] for f, w in zip(forces, walls)]
                j = int(np.argmax(uses))
                drift = max(abs(f) / w[4] for f, w in zip(forces, walls)) * V["V_s_ratio"] ** 2 * 1000
                for f, w in zip(forces, walls):
                    if w[6] == "steel panel":  # the couple at the ends, with nothing taken off for the weight above
                        ends[w[7]] = max(ends.get(w[7], 0.0), abs(f) / w[3] * hw)
                if best is None or uses[j] > best[0]:
                    best = (uses[j], j, drift, turn)
            use, j, drift, turn = best
            along = [w for w in walls if w[0] == way]
            out.append(
                dict(
                    zone=name,
                    way=way,
                    wind=F_wind,
                    quake=F_quake,
                    weight=W,
                    held=sum(w[5] for w in along),
                    stretches=len(along),
                    use=use,
                    worst=f"wall {walls[j][7]} ({walls[j][6]}, {walls[j][3]:.2f} m)",
                    drift=drift,
                    height=hw,
                    panel_ends=dict(ends),
                )
            )
    return out


def panel_anchors(**k):
    """What the rod at the end of a bracing panel pulls, against the rod and against the piles that hold its ground beam down"""
    pulls = {}
    for s in storey_shears(**k):
        for i, T in s["panel_ends"].items():
            pulls[i] = max(T, pulls.get(i, 0.0))
    _, piles = S.foundation()
    lengths = pile_lengths()
    out = []
    for i, n, a, b in S.panels():
        w = P.WALLS[i - 1]
        for end in (a, b):
            x, y = S.point(w.way, S.centre_line(w), end)
            near = [1.1 * pile_capacity(h, **k)["pull"] for p, h in zip(piles, lengths) if math.hypot(p["x"] - x, p["y"] - y) < 2.4]
            ground = sum(near) + 0.9 * 24 * (S.BEAM_W * S.BEAM_D + 1.0 * S.SLAB_T) * 2.4  # beam and a strip of slab
            out.append((pulls.get(i, 0.0), ground, i, n))
    return out


def upper_wind(way, **k):
    """Wind on the upper storey and its roof at roof level and floor level, kN. way: the direction of the force"""
    V = dict(L.V, **k)
    q = q_wind(**k)
    face, hr = (8.3 + 2.0, 1.28) if way == "x" else (P.E0 - P.W2 + 1.34, 1.28)
    return q * (V["Cp_drag"] * (8.3 if way == "x" else 4.33) * 1.45 + V["Cp_roofdrag"] * face * hr * 0.75)


def shs(b, t):
    """Area m2 and second moment m4 of a square hollow section"""
    i = b - 2 * t
    return b * b - i * i, (b**4 - i**4) / 12


def rhs(h, b, t):
    hi, bi = h - 2 * t, b - 2 * t
    return h * b - hi * bi, (b * h**3 - bi * hi**3) / 12


FRAME_COL = rhs(S.FRAME_COL[1], S.FRAME_COL[0], 0.009)
FRAME_RHS = rhs(S.FRAME_BEAM[1], S.FRAME_BEAM[0], 0.009)
FRAME_H = S.FRAME_TOP - 0.10 - (P.U - 0.18)  # between the middles of the two beams
FRAME_SPAN = S.FRAME_X[1] - S.FRAME_X[0]


def ring_frame(H, forces=False):
    """The closed steel frame in its own plane, by the stiffness method: H at the top left. Returns (drift m, largest moment kNm), or with
    forces also the end forces of each member: dict(drift, members=[(node i, node j, [N, V, M, N, V, M])])"""
    E = L.M["steel"]["E"] * 1000
    nodes = [(0, 0), (FRAME_SPAN, 0), (FRAME_SPAN, FRAME_H), (0, FRAME_H)]
    members_ = [(0, 3, FRAME_COL), (1, 2, FRAME_COL), (3, 2, FRAME_RHS), (0, 1, FRAME_RHS)]
    K = np.zeros((12, 12))
    keep = []
    for i, j, (A, I) in members_:
        p, q = np.array(nodes[i], float), np.array(nodes[j], float)
        ln = np.linalg.norm(q - p)
        c, s = (q - p) / ln
        a, b = E * A / ln, E * I / ln**3
        k = np.array(
            [
                [a, 0, 0, -a, 0, 0],
                [0, 12 * b, 6 * b * ln, 0, -12 * b, 6 * b * ln],
                [0, 6 * b * ln, 4 * b * ln**2, 0, -6 * b * ln, 2 * b * ln**2],
                [-a, 0, 0, a, 0, 0],
                [0, -12 * b, -6 * b * ln, 0, 12 * b, -6 * b * ln],
                [0, 6 * b * ln, 2 * b * ln**2, 0, -6 * b * ln, 4 * b * ln**2],
            ]
        )
        r = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        T = np.block([[r, np.zeros((3, 3))], [np.zeros((3, 3)), r]])
        dof = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
        K[np.ix_(dof, dof)] += T.T @ k @ T
        keep.append((k, T, dof))
    fixed = [0, 1, 4]  # held sideways and down at one foot, down at the other: by the floor and the walls
    free = [d for d in range(12) if d not in fixed]
    F = np.zeros(12)
    F[3 * 3] = H
    u = np.zeros(12)
    u[free] = np.linalg.solve(K[np.ix_(free, free)], F[free])
    moment = max(max(abs((k @ T @ u[dof])[m]) for m in (2, 5)) for k, T, dof in keep)
    if forces:
        return dict(drift=float(u[9]), members=[(i, j, [float(q) for q in k @ T @ u[dof]]) for (i, j, _), (k, T, dof) in zip(members_, keep)])
    return float(u[9]), float(moment)


def upper(**k):
    V = dict(L.V, **k)
    Fx, Fy = upper_wind("x", **k), upper_wind("y", **k)
    weight = 67 * V["G_roof"] * PITCH + V["w_light"] * 2 * (8.3 + 4.33) * 2.9 / 2 + 0.3 * V["Q_floor"] * 36
    quake = L.quake_coefficient(**k) * weight * 1.5  # more at the top
    # at roof level each end frame takes half of the force along x
    drift, M = ring_frame(Fx / 2)
    slow = drift * V["V_s_ratio"] ** 2
    Z = FRAME_COL[1] / (S.FRAME_COL[1] / 2)
    couple = Fx / 2 * FRAME_H / FRAME_SPAN
    ply = 8.3 - (1.1 + 1.4 + 1.4)
    out = dict(
        Fx=Fx,
        Fy=Fy,
        weight=weight,
        quake=quake,
        drift_ult=drift * 1000,
        drift_service=slow * 1000,
        limit=FRAME_H * 1000 / 300,
        moment=M,
        capacity=0.9 * L.M["steel"]["fy"] * 1000 * Z,
        couple=couple,
        ply_length=ply,
        ply_held=2 * ply * 6.0,
        rod=Fy / 2 * 2.9 / ply + 3.0,
    )
    return out


# ------------------------------------------------------------------ all of it
def weights(take, N):
    return dict(
        total_G=float(N[:, 0].sum()),
        total_Q=float(N[:, 1].sum()),
        uplift=float(sum(f[2] for f in take["wall"].values()) + sum(f[2] for f in take["posts"].values())),
    )


def whatif():
    rows = []
    cases = [
        ("as designed", {}),
        ("ground half as strong (skin 10, end 150 kPa)", dict(pile_skin=10.0, pile_end=150.0, soil_su=15.0)),
        ("ground twice as strong", dict(pile_skin=40.0, pile_end=600.0, soil_su=60.0)),
        ("ground water 1 m down instead of at the surface", dict(water_depth=1.0)),
        ("ground water 0.5 m above the ground (flood)", dict(water_depth=-0.5)),
        ("wind 10% faster (V 72.6 m/s)", dict(V_R=72.6)),
        ("wind of region D (V 80 m/s)", dict(V_R=80.0)),
        ("no broken opening (inside pressure 0.2)", dict(Cpi=0.2)),
    ]
    for name, k in cases:
        take = takedown(**k)
        N, _, _ = pile_loads(take, **k)
        ms = members(take, **k)
        pc = pile_check(N, **k)
        worst = max(ms, key=lambda m: m["demand"] / m["capacity"])
        over = sorted({m["name"].split(",")[0].split(":")[0] for m in ms if m["demand"] > m["capacity"] * 1.0001})
        over += [f"sideways, {x['zone']} along {x['way']}" for x in storey_shears(**k) if x["use"] > 1.0001]
        if upper(**k)["drift_service"] > upper(**k)["limit"]:
            over.append("upper storey drift")
        rows.append(
            dict(
                case=name,
                pile_push=pc["push_use"],
                pile_pull=pc["pull_use"],
                strap=take["strap"],
                drift=upper(**k)["drift_service"],
                worst=f"{worst['name'][:58]} ({worst['demand'] / worst['capacity']:.2f})",
                over=over,
            )
        )
    return rows


def bali(take, N):
    """The same plan at SDS 0.8 g (SNI 1726), wind of 30 m/s"""
    W_all = float(N[:, 0].sum() + 0.3 * N[:, 1].sum())
    W_slab = sum(24 * S.SLAB_T * (f[2] - f[1]) * (f[4] - f[3]) for f in S.FLOORS)
    above = sum(float(f[0]) for f in take["wall"].values()) + 67 * L.V["G_roof"] + 36 * 1.4 + 520 * L.V["G_roof"] * PITCH
    SDS = 0.8
    Cs_wall = SDS / 5.0  # special reinforced masonry shear walls, R = 5
    u = upper()
    Cs_up = SDS / 3.5  # steel frames with light walls, R = 3.5
    return dict(
        weight_above=above,
        V_base=Cs_wall * above,
        V_cairns_quake=L.quake_coefficient() * above,
        wind_cairns=sum(s["wind"] for s in storey_shears() if s["way"] == "x"),
        upper_V=Cs_up * u["weight"] * 1.5,
        upper_wind_cairns=u["Fx"],
        upper_drift=ring_frame(Cs_up * u["weight"] * 1.5 / 2)[0] * 1000 * 4.0,
        Cs_wall=Cs_wall,
        Cs_up=Cs_up,
        zones=[dict(zone=s["zone"], way=s["way"], V=Cs_wall * s["weight"], held=s["held"]) for s in storey_shears()],
        pile_weight=W_all,
        slab_weight=W_slab,
    )


DRIFT_SHARE = 0.7  # so much of the drift limit may be used
MUST_HOLD = ("ground half", "ground water 0.5", "wind 10%")


def run():
    take = takedown()
    N, total_in, _ = pile_loads(take)
    beams, piles = S.foundation()
    ms = members(take)
    res = dict(
        wind=dict(q=q_wind(), uplift=uplift_roof(), local=uplift_roof(local=True), open=uplift_roof(open_=True), quake=L.quake_coefficient()),
        members=ms,
        upper=upper(),
        sideways=storey_shears(),
        piles=dict(
            n=len(piles),
            lengths={f"{h:.0f}": pile_lengths().count(h) for h in S.PILE_LENGTHS},
            **pile_check(N),
            table=[
                dict(x=p["x"], y=p["y"], top=p["top"], length=h, G=float(n[0]), Q=float(n[1]), W=float(n[2]), capacity=pile_capacity(h)["push"])
                for p, n, h in zip(piles, N, pile_lengths())
            ],
        ),
        totals=dict(**weights(take, N), into_piles=float(total_in[0]), at_piles=float(N[:, 0].sum() - sum(own_weight(h) for h in pile_lengths()))),
        walls={i: [float(v) for v in f] for i, f in take["wall"].items()},
        beams=take["beams"],
        lever_total=[float(v) for v in total_in],
    )
    res["bali"] = bali(take, N)
    res["whatif"] = whatif()
    res["faults"] = [f"{m['name']} / {m['what']}: {m['demand']:.1f} over {m['capacity']:.1f} {m['unit']}" for m in ms if m["demand"] > m["capacity"]]
    res["faults"] += [f"sideways {s['zone']} along {s['way']}: {s['worst']} at {s['use']:.2f}" for s in res["sideways"] if s["use"] > 1]
    if res["upper"]["drift_service"] > DRIFT_SHARE * res["upper"]["limit"]:
        res["faults"].append(f"upper storey drift over {DRIFT_SHARE:.1f} of height/300: no reserve left for the glass doors")
    for row in res["whatif"]:  # the person leans to the safe side: these two doubts must not bring anything over its capacity
        if row["case"].startswith(MUST_HOLD) and row["over"]:
            res["faults"].append(f"what if {row['case']}: over capacity: {'; '.join(row['over'])}")
    return res


def report(r):
    w, u = r["wind"], r["upper"]
    t = []
    p = t.append
    p("STREAM HOUSE: STRUCTURE. NOT CHECKED BY AN ENGINEER. NOT FOR CONSTRUCTION.")
    p("=" * 100)
    p("\nTHE SYSTEM\n  roof sheet - battens - rafters/trusses - straps - bond beams, wall plates, post caps - core-filled block walls, rods in stud walls,")
    p("  steel posts - ground beams 350 x 500 - concrete piles 350, 6 to 10 m. A suspended slab 200 over all ground floors: no fill carries anything.")
    p("  Sideways: filled block walls (ground), plywood walls and two closed steel frames (upper storey).")
    p("\nACTIONS (loads.py lists each with its source; all from memory = 'assumed')")
    p(
        f"  wind region C: V {L.V['V_R']} x Mc {L.V['M_c']} x Mz {L.V['M_zcat']} -> q = {w['q']:.2f} kPa; roof uplift {w['uplift']:.2f} kPa net, edges {w['local']:.2f}, open roofs {w['open']:.2f}; one opening broken (Cpi +0.7)"
    )
    p(f"  earthquake AS 1170.4: base shear {w['quake']:.3f} W (soft soil Ee assumed). Wind governs everywhere at Cairns.")
    p("\nMEMBERS AND CONNECTIONS (demand / capacity)")
    for g in dict.fromkeys(m["group"] for m in r["members"]):
        p(f"  {g.upper()}")
        for m in r["members"]:
            if m["group"] == g:
                p(f"    {m['demand'] / m['capacity']:5.2f}  {m['name']}: {m['what']}: {m['demand']:.2f} of {m['capacity']:.2f} {m['unit']}")
    p("\nPILES")
    pl = r["piles"]
    p(
        f"  {pl['n']} concrete piles {S.PILE_D * 1000:.0f} dia below the ground beams: "
        + ", ".join(f"{n} of {h} m" for h, n in pl["lengths"].items() if n)
        + ". Lengths chosen for ground half as strong as assumed; a geotechnical report sets them."
    )
    p(
        f"  closest to its limit: {pl['push_max']:.0f} of {pl['push_cap']:.0f} kN working; closest to lifting: {pl['pull_max']:.0f} of {pl['pull_cap']:.0f} kN ultimate."
    )
    p(f"  check of the takedown: {r['totals']['into_piles']:.0f} kN of own weight put in, {r['totals']['at_piles']:.0f} kN arrives at the piles.")
    p("\nSIDEWAYS (both directions; force along x comes from the sides, along y from street or sea)")
    p("  the roof and ceiling as a stiff plate on the walls, pushed a tenth off its middle; the twist is taken by the walls of both directions")
    p(
        "  part                         dir  wind kN  quake kN  walls along hold kN  stretches  most used wall                    share  drift mm (frequent storm)"
    )
    for s in r["sideways"]:
        p(
            f"  {s['zone']:28} {s['way']}  {s['wind']:8.0f} {s['quake']:9.0f} {s['held']:19.0f} {s['stretches']:10}  {s['worst']:34} {s['use']:5.2f} {s['drift']:12.2f}"
        )
    p("  Stud walls used for bracing are lined with 7 mm structural ply behind the lining, nailed to the maker's table and tied at both ends.")
    p("  Strap braces in the plane of each roof are asked of the truss supplier. NOT CALCULATED: the diaphragm itself.")
    p("\nUPPER STOREY")
    p(f"  force along x {u['Fx']:.0f} kN, along y {u['Fy']:.0f} kN (ultimate). Weight at roof level {u['weight']:.0f} kN, quake {u['quake']:.1f} kN.")
    p(
        f"  along x: two closed steel frames (columns and beams RHS 200 x 100 x 9). drift {u['drift_service']:.1f} mm in a frequent storm (limit {u['limit']:.1f} = h/300),"
    )
    p(f"  {u['drift_ult']:.0f} mm in the design storm. Moment {u['moment']:.1f} of {u['capacity']:.0f} kNm. Push and pull below a column {u['couple']:.0f} kN.")
    p(f"  GLASS: the doors in these frames must take {u['drift_service']:.0f} mm of racking in service and not fall out at {u['drift_ult']:.0f} mm.")
    p(f"  along y: the two long walls, {u['ply_length']:.1f} m of 7 mm structural ply each, hold {u['ply_held']:.0f} kN; end rods {u['rod']:.0f} kN each.")
    p("\nWHAT IF (share of capacity used; above 1.00 is not enough)")
    p("  case                                                 piles push  pull   strap kN  drift mm  highest use")
    for x in r["whatif"]:
        p(f"  {x['case']:52} {x['pile_push']:8.2f} {x['pile_pull']:6.2f} {x['strap']:9.1f} {x['drift']:9.1f}  {x['worst']}")
        if x["over"]:
            p(f"      over capacity: {'; '.join(x['over'])}")
    b = r["bali"]
    p("\nTHE SAME PLAN IN BALI (SNI 1726, SDS 0.8 g; SNI 1727 wind is far weaker than Cairns)")
    p(
        f"  weight above the ground slab about {b['weight_above']:.0f} kN. Base shear {b['V_base']:.0f} kN (Cs {b['Cs_wall']:.2f}, reinforced masonry walls) against {b['V_cairns_quake']:.0f} kN of earthquake"
    )
    p(
        f"  and {b['wind_cairns']:.0f} kN of wind along x at Cairns. Upper storey: {b['upper_V']:.0f} kN (Cs {b['Cs_up']:.2f}) against {b['upper_wind_cairns']:.0f} kN of wind here; drift {b['upper_drift']:.0f} mm amplified."
    )
    for z in b["zones"]:
        p(f"    {z['zone']:28} {z['way']}: {z['V']:6.0f} kN asked, {z['held']:6.0f} kN held {'' if z['held'] >= z['V'] else '  <- NOT ENOUGH'}")
    p("  What changes: walls become confined or specially reinforced masonry to SNI with ring beams and closer bars (hoops at ends);")
    p("  ground beams and piles get ductile detailing (closer ties near joints, ACI/SNI 2847); piles checked for liquefaction;")
    p("  the upper storey keeps its light weight and needs both frames as special or intermediate moment frames; no clay tiles; the")
    p("  boundary walls get ring beams and columns at 3 m; glazing frames tolerate the larger drift. Corrosion and termites as severe.")
    p("\nASSUMED AND OPEN")
    for line in (
        "soil: unknown. Pile length, skin friction, liquefaction, acid sulfate soil and ground water need a geotechnical report.",
        "survey: natural ground is taken as falling 0.06 per metre; levels are made up.",
        "every code value is from memory; AS/NZS 1170, 2870, 2159 (piles), 3600, 3700, 4100, 1720, 4600 have to be read by the engineer.",
        "trusses, windows, glass, fence spigots, solar clamps: supplier's design to the forces given here.",
    ):
        p("  - " + line)
    for line in (  # these go to the page of what was checked
        "the forces in the plane of roofs and floors, and the connections bolt by bolt",
        "fire, fatigue, the states while it is being built, and vibration beyond the joists",
        "debris in a storm that hits an opening: screens or rated glass are asked of the supplier",
        "tsunami and storm tide: the council has not set the level of the floors yet",
        "trusses, windows, glass and solar clamps in detail: the design of their suppliers, to the forces given here",
    ):
        p(OPEN + line)
    p(
        f"\n=> {len(r['faults'])} findings: over capacity in the design case, at 10 % more wind, on ground half as strong or in a flood; or drift without its reserve"
    )
    t.extend("   " + f for f in r["faults"])
    return "\n".join(t) + "\n"


def planted():
    """The sizes of the first design, put back one at a time: the findings have to name each"""
    bad = 0
    for what, name, value, say in (
        ("boundary piers 2.7 m long again", "WALL_PIER_L", 2.7, "wall to the street"),
        ("the short wall of the front terrace with a common panel again", "HEAVY_PANELS", (), "front terrace"),
        ("columns of the upper frames 125 wide in their plane", "FRAME_COL", (0.10, 0.125), "drift"),
    ):
        was = getattr(S, name)
        setattr(S, name, value)
        global FRAME_COL
        col = FRAME_COL
        FRAME_COL = rhs(S.FRAME_COL[1], S.FRAME_COL[0], 0.009)
        got = run()["faults"]
        setattr(S, name, was)
        FRAME_COL = col
        ok = any(say in f for f in got)
        bad += not ok
        print("noticed" if ok else "MISSED ", what)
    return bad


if __name__ == "__main__":
    if "--planted" in sys.argv:
        raise SystemExit(bool(planted()))
    folder = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    r = run()
    (folder / "reports").mkdir(parents=True, exist_ok=True)
    (folder / "reports" / "structure.json").write_text(json.dumps(r, default=float))
    text = report(r)
    (folder / "reports" / "structure.txt").write_text(text)
    print(text)
