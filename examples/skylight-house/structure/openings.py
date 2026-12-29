"""Where pipes and cables go through the concrete of a half. Bars keep clear of them, and the ribs are calculated with what is left.

All of it is read from the services of the home, so a pipe that is moved asks the structure again."""

import functools

import frame as fr
import numpy as np
from levels import SLAB1

ROOM = 0.01  # between a pipe and its sleeve or the next bar


@functools.lru_cache(maxsize=1)
def runs():
    """[(name, radius, from, to)]: every straight piece of pipe and cable in the left half, as u, y, z"""
    import house
    import services

    house.build()
    return [
        (services.KINDS[kind][0], d / 2, np.array(a, float), np.array(b, float))
        for h, kind, d, pts, _ in services.RUNS
        if h == "L"
        for a, b in zip(pts, pts[1:])
    ]


def under_the_house():
    """[(u, radius of the opening, height at a place y)]: pipes that lie along the house and pass the ribs across"""
    out = []
    for _, r, a, b in runs():
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) > 0.25 and max(a[2], b[2]) < SLAB1 - fr.RAFT:
            lo, hi = (a, b) if a[1] < b[1] else (b, a)
            out.append((float(a[0]), r + ROOM, lambda y, lo=lo, hi=hi: float(np.interp(y, (lo[1], hi[1]), (lo[2], hi[2]), left=np.nan, right=np.nan))))
    return out


def crossing(y):
    """[(u, radius, z)] of the pipes that pass a rib across at y"""
    return [(u, r, z(y)) for u, r, z in under_the_house() if np.isfinite(z(y))]


def holes(which):
    """[(u0, u1, y0, y1)] left free in the raft or in the floor"""
    import services

    return [(u0, u1, y0, y1) for u0, y0, u1, y1 in (services.HOLES_RAFT if which == "raft" else services.HOLES_FLOOR).values()]


def apart(p, q, a, b):
    """The least distance between straight pieces p-q (many) and one piece a-b"""
    u, v, w = q - p, b - a, p - a
    A, B, C, D, E = (u * u).sum(1), u @ v, float(v @ v), (u * w).sum(1), w @ v
    den = A * C - B * B
    s = np.clip(np.where(den > 1e-12, (B * E - C * D) / np.where(den > 1e-12, den, 1), 0), 0, 1)
    t = np.clip((B * s + E) / max(C, 1e-12), 0, 1)
    s = np.clip(np.where(A > 1e-12, (B * t - D) / np.where(A > 1e-12, A, 1), 0), 0, 1)
    return np.linalg.norm(w + s[:, None] * u - t[:, None] * v, axis=1)
