"""A second solver for the three places where a simple method could mislead, in OpenSees.

  python3 -m structure.second_solver [FOLDER]     writes FOLDER/reports/second-solver.txt

1. The ground beams as a grid on the piles as springs, against the lever rule that shared the load between neighbouring piles.
2. The closed steel frame of the upper storey, against our own stiffness method.
3. The roof as a stiff plate on its walls, against our own 3 x 3 solution.
The second solver gets the same loads and sizes, so it repeats a mistake in those. It finds mistakes of method.
"""

import math
import pathlib
import sys

import numpy as np
import openseespy.opensees as o

from structure import calc as C
from structure import design as S
from structure import loads as L

PILE_SPRING = 40000.0  # kN/m, a pile in soft ground; its value moves little as long as all are alike


def grid(points, beams, piles, forces=False):
    """Settle the beam grid under the same point loads as the takedown; returns the force in each pile, the load, and with forces also
    {beam: [(s0, s1, moment at s0, moment at s1, shear)]}, sagging moments positive"""
    E = L.M["concrete"]["E"] * 1000
    b, d = S.BEAM_W, S.BEAM_D
    A, Iy = b * d, b * d**3 / 12 * 0.5  # cracked
    Iz, J, G = d * b**3 / 12, 0.1 * b**3 * d / 3, E / 2.4
    marks = [set(s for s, _ in B["piles"]) | {B["a"], B["b"]} for B in beams]
    for bi, s, _ in points:
        marks[bi].add(round(min(max(s, beams[bi]["a"]), beams[bi]["b"]), 2))
    for i, B in enumerate(beams):
        for j, C_ in enumerate(beams):
            if B["way"] == "x" and C_["way"] == "y" and C_["a"] - 0.2 <= B["at"] <= C_["b"] + 0.2 and B["a"] - 0.2 <= C_["at"] <= B["b"] + 0.2:
                marks[i].add(min(max(C_["at"], B["a"]), B["b"]))
                marks[j].add(min(max(B["at"], C_["a"]), C_["b"]))
    o.wipe()
    o.model("basic", "-ndm", 3, "-ndf", 6)
    nodes, index = [], {}

    def node(x, y, level):
        key = (round(x / 0.2), round(y / 0.2), level)  # points nearer than 0.2 m are one joint
        if key not in index:
            index[key] = len(nodes) + 1
            nodes.append((x, y, level))
            o.node(index[key], x, y, 0.0)
            o.fix(index[key], 1, 1, 0, 0, 0, 1)
        return index[key]

    o.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
    ids, n_el = [], 0
    for bi, B in enumerate(beams):
        level = round(B["floor"][5])
        here = []
        for s in sorted(marks[bi]):
            tag = node(*S.point(B["way"], B["at"], s), level)
            if not here or here[-1][1] != tag:
                here.append((s, tag))
        for (_, i), (_, j) in zip(here, here[1:]):
            n_el += 1
            o.element("elasticBeamColumn", n_el, i, j, A, E, G, J, Iy, Iz, 1)
        ids.append(here)
    base = 100000
    springs = []
    for k, p in enumerate(piles):
        at = node(p["x"], p["y"], round(p["top"] + S.BEAM_D + S.BED))
        nearest = min((t for t in range(1, len(nodes) + 1) if t != at), key=lambda t: math.dist(nodes[t - 1][:2], nodes[at - 1][:2]), default=None)
        if not any(at == t for here in ids for _, t in here):  # a pile beside a beam end: tie it on
            n_el += 1
            o.element("elasticBeamColumn", n_el, at, nearest, A, E, G, J, Iy, Iz, 1)
        o.node(base + k, nodes[at - 1][0], nodes[at - 1][1], 0.0)
        o.fix(base + k, 1, 1, 1, 1, 1, 1)
        o.uniaxialMaterial("Elastic", base + k, PILE_SPRING)
        o.element("zeroLength", base + k, base + k, at, "-mat", base + k, "-dir", 3)
        springs.append(at)
    o.timeSeries("Linear", 1)
    o.pattern("Plain", 1, 1)
    load = np.zeros(len(nodes) + 1)
    for bi, s, f in points:
        tag = min(ids[bi], key=lambda q: abs(q[0] - s))[1]
        load[tag] += f[0] + 0.7 * f[1]
    for t in range(1, len(nodes) + 1):
        if load[t]:
            o.load(t, 0.0, 0.0, -float(load[t]), 0.0, 0.0, 0.0)
    o.system("UmfPack")
    o.numberer("RCM")
    o.constraints("Plain")
    o.integrator("LoadControl", 1.0)
    o.algorithm("Linear")
    o.analysis("Static")
    assert o.analyze(1) == 0, "OpenSees could not solve the grid: look for a beam that hangs on nothing"
    R = np.array([-PILE_SPRING * o.nodeDisp(t, 3) for t in springs])
    if not forces:
        return R, float(load.sum())
    elements, n = {}, 0
    for bi, here in enumerate(ids):
        for (s0, _), (s1, _) in zip(here, here[1:]):
            n += 1
            f = o.eleResponse(n, "localForce")
            elements.setdefault(bi, []).append((s0, s1, f[4], -f[10], f[2]))
    return R, float(load.sum()), elements


def ring(H, forces=False):
    o.wipe()
    o.model("basic", "-ndm", 2, "-ndf", 3)
    E = L.M["steel"]["E"] * 1000
    pts = [(0, 0), (C.FRAME_SPAN, 0), (C.FRAME_SPAN, C.FRAME_H), (0, C.FRAME_H)]
    for i, p in enumerate(pts, 1):
        o.node(i, *p)
    o.fix(1, 1, 1, 0)
    o.fix(2, 0, 1, 0)
    o.geomTransf("Linear", 1)
    for k, (i, j, (A, I)) in enumerate(((1, 4, C.FRAME_COL), (2, 3, C.FRAME_COL), (4, 3, C.FRAME_RHS), (1, 2, C.FRAME_RHS)), 1):
        o.element("elasticBeamColumn", k, i, j, A, E, I, 1)
    o.timeSeries("Linear", 1)
    o.pattern("Plain", 1, 1)
    o.load(4, H, 0, 0)
    o.system("BandGeneral")
    o.numberer("Plain")
    o.constraints("Plain")
    o.integrator("LoadControl", 1.0)
    o.algorithm("Linear")
    o.analysis("Static")
    assert o.analyze(1) == 0
    if forces:  # in the order of calc.ring_frame: the two columns, the top beam, the bottom beam
        return dict(
            drift=o.nodeDisp(4, 1), members=[(i, j, list(o.eleResponse(k, "localForce"))) for k, (i, j) in enumerate(((0, 3), (1, 2), (3, 2), (0, 1)), 1)]
        )
    return o.nodeDisp(4, 1)


def diaphragm(walls, centre, F, at):
    """The same plate with a master node and a spring for each wall"""
    o.wipe()
    o.model("basic", "-ndm", 3, "-ndf", 6)
    o.node(1, centre[0], centre[1], 0.0)
    o.fix(1, 0, 0, 1, 1, 1, 0)
    slaves = []
    for k, (way, line, mid, _, stiff, *_r) in enumerate(walls, 1):
        x, y = (mid, line) if way == "x" else (line, mid)
        s, g = 10 + k, 1000 + k
        o.node(s, x, y, 0.0)
        o.node(g, x, y, 0.0)
        o.fix(g, 1, 1, 1, 1, 1, 1)
        o.fix(s, 0, 0, 1, 1, 1, 0)
        o.uniaxialMaterial("Elastic", k, stiff)
        o.element("zeroLength", k, g, s, "-mat", k, "-dir", 1 if way == "x" else 2)
        slaves.append(s)
    for s in slaves:
        o.rigidLink("beam", 1, s)
    o.timeSeries("Linear", 1)
    o.pattern("Plain", 1, 1)
    o.load(1, F[0], F[1], 0.0, 0.0, 0.0, (at[0] - centre[0]) * F[1] - (at[1] - centre[1]) * F[0])
    o.constraints("Transformation")
    o.numberer("RCM")
    o.system("BandGeneral")
    o.integrator("LoadControl", 1.0)
    o.algorithm("Linear")
    o.analysis("Static")
    assert o.analyze(1) == 0
    return [w[4] * o.nodeDisp(10 + k, 1 if w[0] == "x" else 2) for k, w in enumerate(walls, 1)]


def one_pile_gone(points, beams, piles):
    """Each pile in turn taken away: how many of those cases overload a beam (working moment x 1.35 against its bending strength) or a pile,
    and the largest beam moment"""
    cap = np.array([C.pile_capacity(h)["push"] - C.own_weight(h) for h in C.pile_lengths()])
    beam_holds = L.rc_bending(L.bar_area(4, 16), S.BEAM_D - 0.076, S.BEAM_W)
    bad, worst, hardest = 0, 0.0, 0.0
    for k in range(len(piles)):
        rest = [dict(B, piles=[(s, i - (i > k)) for s, i in B["piles"] if i != k]) for B in beams]
        R, _, el = grid(points, rest, piles[:k] + piles[k + 1 :], forces=True)
        m = max(max(abs(a), abs(b)) for v in el.values() for _, _, a, b, _ in v)
        use = float(np.max(R / np.delete(cap, k)))
        worst, hardest = max(worst, m), max(hardest, use)
        bad += m * 1.35 > beam_holds or use > 1.0
    return bad, worst, beam_holds, hardest


def run():
    take = C.takedown()
    N, _, points = C.pile_loads(take)
    beams, piles = S.foundation()
    R, total = grid(points, beams, piles)
    own = np.array([C.own_weight(h) for h in C.pile_lengths()])
    lever = N[:, 0] - own + 0.7 * N[:, 1]
    cap = np.array([C.pile_capacity(h)["push"] for h in C.pile_lengths()]) - own
    t = ["SECOND SOLVER (OpenSees). The same loads and sizes; a different method.", ""]
    t.append(f"1. Ground beams as a grid on {len(piles)} springs of {PILE_SPRING / 1000:.0f} kN/mm, load G + 0.7 Q = {total:.0f} kN")
    t.append(f"   sum of pile forces {R.sum():.0f} kN (lever rule {lever.sum():.0f} kN)")
    t.append(f"   most loaded pile {R.max():.0f} kN (lever rule {lever.max():.0f}); piles over the working capacity of their length: {(R > cap).sum()}")
    t.append(
        f"   piles in tension under gravity: {(R < -1).sum()}; middle difference between the two methods {np.median(np.abs(R - lever)):.1f} kN, 95 of 100 within {np.percentile(np.abs(R - lever), 95):.0f} kN"
    )
    ok = abs(R.sum() - lever.sum()) < 0.01 * lever.sum() and (R <= cap).all()
    H = C.upper()["Fx"] / 2
    a, b = C.ring_frame(H)[0], ring(H)
    t.append(f"\n2. Steel frame under {H:.1f} kN: OpenSees {b * 1000:.2f} mm, our method {a * 1000:.2f} mm")
    ok = ok and abs(a - b) < 0.02 * abs(a)
    worst = 0.0
    for zone in C.ZONES:
        walls = C.bracing_walls(zone)
        centre = ((zone[3] + zone[4]) / 2, (zone[1] + zone[2]) / 2)
        for F in ((100.0, 0.0), (0.0, 100.0)):
            at = (centre[0] + 0.8, centre[1] + 0.8)
            ours, _, _ = C.rigid_diaphragm(walls, centre, F, at)
            theirs = diaphragm(walls, centre, F, at)
            worst = max(worst, max(abs(p - q) for p, q in zip(ours, theirs)))
    t.append(f"\n3. Rigid roof on its walls, four parts, 100 kN each way, pushed off the middle: largest difference in a wall {worst:.3f} kN")
    ok = ok and worst < 0.5
    bad, worst, holds_, hardest = one_pile_gone(points, beams, piles)
    t.append(
        f"\n4. Any one pile gone: {bad} of {len(piles)} cases overload a beam or a pile; largest beam moment {worst:.0f} x 1.35 of {holds_:.0f} kNm, hardest pile {hardest:.2f}"
    )
    ok = ok and not bad
    t.append(f"\n=> {'the two methods agree' if ok else 'THE TWO METHODS DISAGREE: see above'}")
    return "\n".join(t) + "\n", ok


if __name__ == "__main__":
    folder = pathlib.Path(next((a for a in sys.argv[1:] if not a.startswith("-")), "."))
    if "--planted" in sys.argv:  # without the twin piles three single failures must be seen
        S.TWIN_PILES = ()
        S.foundation.cache_clear()
        C.pile_lengths.cache_clear()
        take = C.takedown()
        _, _, points = C.pile_loads(take)
        bad = one_pile_gone(points, *S.foundation())[0]
        print("noticed the twin piles left out" if bad else "MISSED the twin piles left out")
        raise SystemExit(not bad)
    text, ok = run()
    (folder / "reports").mkdir(parents=True, exist_ok=True)
    (folder / "reports" / "second-solver.txt").write_text(text)
    print(text)
    raise SystemExit(not ok)
