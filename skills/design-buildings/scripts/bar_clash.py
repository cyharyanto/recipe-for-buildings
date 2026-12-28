"""Do any two bars occupy the same space? Exact distance between bar centre lines against the sum of their radii."""

import numpy as np
from scipy.spatial import cKDTree


def segdist(p1, q1, p2, q2):
    """Closest distance between segments, vectorised, and where."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = (d1 * d1).sum(1), (d2 * d2).sum(1), (d2 * r).sum(1)
    c, b = (d1 * r).sum(1), (d1 * d2).sum(1)
    den = a * e - b * b
    s = np.where(den > 1e-12, np.clip((b * f - c * e) / np.where(den > 1e-12, den, 1), 0, 1), 0)
    t = np.clip((b * s + f) / e, 0, 1)
    s = np.clip((b * t - c) / a, 0, 1)
    x, y = p1 + d1 * s[:, None], p2 + d2 * t[:, None]
    return np.linalg.norm(x - y, axis=1), (x + y) / 2


def find(bars, tol=0.0015):
    """bars: dicts with d (mm), pts (the centre line in metres), closed, and kind, label and member for the report.
    Returns {pair of kinds: [how many, deepest overlap in metres, where]}; empty when nothing touches."""
    P, Q, B = [], [], []
    for i, b in enumerate(bars):
        pts = b["pts"] + ([b["pts"][0]] if b["closed"] else [])
        for p, q in zip(pts, pts[1:]):
            P.append(p)
            Q.append(q)
            B.append(i)
    P, Q, B = np.array(P, float), np.array(Q, float), np.array(B)
    L = np.linalg.norm(Q - P, axis=1)
    n = np.ceil(L / 0.04).astype(int) + 1
    own = np.repeat(np.arange(len(P)), n)
    t = np.concatenate([np.linspace(0, 1, k) for k in n])
    pts = P[own] + (Q - P)[own] * t[:, None]
    pr = cKDTree(pts).query_pairs(0.05, output_type="ndarray")
    pr = np.unique(np.sort(own[pr], axis=1), axis=0)
    pr = pr[B[pr[:, 0]] != B[pr[:, 1]]]
    d, at = segdist(P[pr[:, 0]], Q[pr[:, 0]], P[pr[:, 1]], Q[pr[:, 1]])
    D = np.array([b["d"] / 1e3 for b in bars])
    deep = (D[B[pr[:, 0]]] + D[B[pr[:, 1]]]) / 2 - d
    k = deep > tol
    out = {}
    for (i, j), v, x in zip(B[pr[k]], deep[k], at[k]):
        a, b = bars[i], bars[j]
        key = tuple(sorted((f"{a['kind']} {a['label']}", f"{b['kind']} {b['label']}")))
        o = out.setdefault(key, [0, 0, None])
        o[0] += 1
        if v > o[1]:
            o[1], o[2] = v, (a["member"], b["member"], x.round(3).tolist())
    return out
