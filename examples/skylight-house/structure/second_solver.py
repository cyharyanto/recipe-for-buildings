"""The same frame, raft and soil in OpenSees: displacements and end forces have to agree with frame.py for every load."""

import frame as fr
import numpy as np
import openseespy.opensees as o
from levels import GAP, BACK, FRONT
from project import STD


def run(m, case):
    o.wipe()
    o.model("basic", "-ndm", 3, "-ndf", 6)
    for i, p in enumerate(m.nodes):
        o.node(i + 1, *p)
    masters = {"floor": 9001, "roof": 9002}
    for l, n in masters.items():
        o.node(n, *m.CM[l], round(fr.Z[l], 4))
        o.fix(n, 0, 0, 1, 1, 1, 0)
    for i, (a, b, kind) in enumerate(m.el):
        _, T, _ = m.k[i]
        _, _, A, Iy, Iz, J = m.section(kind)
        o.geomTransf("Linear", i + 1, *T[2, :3])
        o.element("elasticBeamColumn", i + 1, a + 1, b + 1, A, m.E, m.E / 2.4, J, Iy, Iz, i + 1)
    for q, (n, area) in enumerate(m.soil.items()):
        o.node(5000 + q, *m.nodes[n])
        o.fix(5000 + q, *[1] * 6)
        for j, k in enumerate((0.5, 0.5, 1.0)):
            o.uniaxialMaterial("Elastic", 10 * (q + 1) + j, k * m.P["KS"] * area)
        o.element("zeroLength", 20000 + q, 5000 + q, n + 1, "-mat", *[10 * (q + 1) + j for j in range(3)], "-dir", 1, 2, 3)
    for l, n in masters.items():
        o.rigidDiaphragm(3, n, *[i + 1 for i, k in m.level.items() if k == l])
    o.timeSeries("Linear", 1)
    o.pattern("Plain", 1, 1)
    if case in m.w:
        for i, w in m.w[case].items():
            o.eleLoad("-ele", i + 1, "-type", "-beamUniform", 0.0, -w)
        for n, w in m.at[case].items():
            o.load(n + 1, 0, 0, -w, 0, 0, 0)
    else:
        size, j = (6 - 2 * GAP, BACK - FRONT), "xy".index(case[1])
        for l, n in masters.items():
            F = m.Fx[l]
            t = F * STD["seismic.accidental_eccentricity"] * size[1 - j] * m.twist[case[1]][1]
            o.load(n, F * (case == "Ex"), F * (case == "Ey"), 0, 0, 0, t if case[0] == "T" else 0)
    o.constraints("Transformation")
    o.numberer("RCM")
    o.system("UmfPack")
    o.algorithm("Linear")
    o.integrator("LoadControl", 1)
    o.analysis("Static")
    assert o.analyze(1) == 0
    U = np.array([o.nodeDisp(i + 1) for i in range(m.n)]).ravel()
    return U, np.array([o.eleResponse(i + 1, "localForce") for i in range(len(m.el))])


if __name__ == "__main__":
    m, worst = fr.Frame().solve(), 0
    for c in m.U:
        U, f = run(m, c)
        a, b = np.abs(U - m.U[c]).max() / np.abs(m.U[c]).max(), np.abs(f - m.f[c]).max() / np.abs(m.f[c]).max()
        print(f"{c:3} displacements differ by {a:.1e}, end forces by {b:.1e} of the largest")
        worst = max(worst, a, b)
    print(f"=> OpenSees agrees with this frame to {worst:.0e}. It was given the same shape and loads, so it would repeat a mistake in them")
    raise SystemExit(bool(worst > 1e-3))
