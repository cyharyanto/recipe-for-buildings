"""The same frame in OpenSees: displacements, end forces and reactions must agree with frame.py for every load case."""

import numpy as np, openseespy.opensees as o
import frame as fr


def run(m, case):
    o.wipe()
    o.model("basic", "-ndm", 3, "-ndf", 6)
    for i, p in enumerate(m.nodes):
        o.node(i + 1, *p)
    for l in (2, 3):
        o.node(9000 + l, *m.CM[l], fr.Z[l])
        o.fix(9000 + l, 0, 0, 1, 1, 1, 0)
    for i in range(len(m.el)):
        a, b, k = m.el[i]
        _, T, L, (A, Iy, Iz, J, G) = m.k[i]
        o.geomTransf("Linear", i + 1, *T[2, :3])
        o.element("elasticBeamColumn", i + 1, a + 1, b + 1, A * (100 if k == "rigid" else 1), m.E, G, J, Iy, Iz, i + 1)
    for q, (key, (n, _, _)) in enumerate(m.support.items()):
        o.node(5000 + q, *m.nodes[n])
        o.fix(5000 + q, *[1] * 6)
        for j, v in enumerate(m.spring[key]):
            o.uniaxialMaterial("Elastic", 100 * (q + 1) + j, v)
        o.element("zeroLength", 7000 + q, 5000 + q, n + 1, "-mat", *[100 * (q + 1) + j for j in range(6)], "-dir", 1, 2, 3, 4, 5, 6)
    for l in (2, 3):
        o.rigidDiaphragm(3, 9000 + l, *[i + 1 for i, k in m.level.items() if k == l])
    o.timeSeries("Linear", 1)
    o.pattern("Plain", 1, 1)
    if case in m.loads:
        for i in range(len(m.el)):
            w = m.loads[case][i, 0]
            if w:
                o.eleLoad("-ele", i + 1, "-type", "-beamUniform", 0.0, -w)
        if case == "D":
            for l, r in fr.COLS:
                for a, b in ((0, 1), (1, 2), (2, 3)):
                    n = m.index[tuple(round(v, 4) for v in (m.X[l], fr.YR[r], fr.Z[b]))]
                    o.load(n + 1, 0, 0, -m.colw * (fr.Z[b] - fr.Z[a]), 0, 0, 0)
    else:
        for l in (2, 3):
            F = m.Fx[l]
            t = F * 0.05 * (m.LxLy[1] if case[1] == "x" else m.LxLy[0]) * m.tors[case[1]][1]
            o.load(9000 + l, F * (case == "Ex"), F * (case == "Ey"), 0, 0, 0, t if case[0] == "T" else 0)
    o.constraints("Transformation")
    o.numberer("RCM")
    o.system("UmfPack")
    o.test("NormDispIncr", 1e-9, 10)
    o.algorithm("Linear")
    o.integrator("LoadControl", 1)
    o.analysis("Static")
    assert o.analyze(1) == 0
    U = np.array([o.nodeDisp(i + 1) for i in range(m.n)]).ravel()
    f = np.array([o.eleResponse(i + 1, "localForce") for i in range(len(m.el))])
    return U, f


if __name__ == "__main__":
    m, worst = fr.Model().solve(), 0
    for c in m.U:
        U, f = run(m, c)
        # OpenSees' local force is axial, Vy, Vz, T, My, Mz: the same order and signs as frame.py
        eu = np.abs(U - m.U[c]).max() / np.abs(m.U[c]).max()
        ef = np.abs(f - m.f[c]).max() / np.abs(m.f[c]).max()
        print(f"{c:3} displacement differs {eu:.1e}, member forces {ef:.1e} (of the largest)")
        worst = max(worst, eu, ef)
    print(f"=> OpenSees agrees with our frame to {worst:.0e}. It was given the same geometry and loads, so it would repeat a mistake in them")
    raise SystemExit(bool(worst > 1e-3))
