"""Walls, slabs, pipes and boxes of a half, given by u (from the border) and y (from the street), and turned over for the left half."""

import math

import numpy as np
from levels import x_of
from shapely.geometry import Polygon, box as rect
from shapely.ops import unary_union
from solids import prism


def polygons(g):
    if g.is_empty:
        return []
    return [q for q in (g.geoms if hasattr(g, "geoms") else [g]) if q.geom_type == "Polygon" and q.area > 1e-6]


def bx(half, name, tag, mat, u0, u1, y0, y1, z0, z1):
    x0, x1 = sorted((x_of(half, u0), x_of(half, u1)))
    prism(half, name, tag, mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, z1 - z0))


def flat(half, name, tag, mat, shape, z0, z1):
    """A plate with this outline in (u, y)"""
    for i, q in enumerate(polygons(shape)):
        ring = lambda c: [(x_of(half, u), y, z0) for u, y in list(c.coords)[:-1]]
        prism(half, name if i == 0 else f"{name} {i + 1}", tag, mat, ring(q.exterior), (0, 0, z1 - z0), [ring(h) for h in q.interiors])


def tilted(half, name, tag, mat, shape, z_at, thick):
    """A plate that lies on a slope: its underside is at z_at(y), a straight line in y"""
    for i, q in enumerate(polygons(shape)):
        ring = lambda c: [(x_of(half, u), y, z_at(y)) for u, y in list(c.coords)[:-1]]
        prism(half, name if i == 0 else f"{name} {i + 1}", tag, mat, ring(q.exterior), (0, 0, thick), [ring(k) for k in q.interiors])


def wedge(half, name, tag, mat, u0, u1, z0, z1, below, y0, y1):
    """A floor that falls along u: its top is at z0 at u0 and at z1 at u1"""
    prism(half, name, tag, mat, [(x_of(half, u0), y0, below), (x_of(half, u1), y0, below), (x_of(half, u1), y0, z1), (x_of(half, u0), y0, z0)], (0, y1 - y0, 0))


def upright(half, name, tag, mat, shape, along, at):
    """A wall: shape in (its own length, z), and its two faces"""
    for i, q in enumerate(polygons(shape)):
        if along == "u":
            ring, vec = (lambda c: [(x_of(half, s), at[0], z) for s, z in list(c.coords)[:-1]]), (0, at[1] - at[0], 0)
        else:
            ring, vec = (lambda c: [(x_of(half, at[0]), s, z) for s, z in list(c.coords)[:-1]]), (x_of(half, at[1]) - x_of(half, at[0]), 0, 0)
        prism(half, name if i == 0 else f"{name} {i + 1}", tag, mat, ring(q.exterior), vec, [ring(h) for h in q.interiors])


def cut_by(shape, along, at, bodies, room=0.0):
    """What is left of a wall where other bodies (u0, u1, y0, y1, z0, z1) stand in its thickness"""
    i, j = (0, 2) if along == "u" else (2, 0)
    for q in bodies:
        if q[j] < at[1] - 1e-6 and q[j + 1] > at[0] + 1e-6:
            shape = shape.difference(rect(q[i], q[4] - room, q[i + 1], q[5] + 0.001))
    return shape


def wall(half, w, floor, tag, mat=None, name=None, bodies=(), walls=()):
    """A wall of the plan: its openings are cut out, and it stops 20 mm under the frame and at the walls that stand already"""
    holes = unary_union([rect(o.a, floor + o.z0 - (0.2 if o.z0 == 0 else 0), o.b, min(floor + o.z1, 99)) for o in w.openings]) if w.openings else Polygon()
    shape = cut_by(cut_by(rect(w.span[0], w.z[0], w.span[1], w.z[1]).difference(holes), w.along, w.at, bodies, 0.02), w.along, w.at, walls)
    upright(half, name or w.name, tag, mat or w.mat, shape, w.along, w.at)


def rod(half, name, tag, mat, a, b, d, long=0.0):
    """A pipe, duct or bar from a to b, each (u, y, z). long: how far it reaches beyond both ends, so that elbows meet"""
    p, q = (np.array([x_of(half, v[0]), v[1], v[2]], float) for v in (a, b))
    v = (q - p) / np.linalg.norm(q - p)
    p, q = p - v * long, q + v * long
    e = np.cross(v, [0, 0, 1.0] if abs(v[2]) < 0.9 else [1.0, 0, 0])
    e /= np.linalg.norm(e)
    f = np.cross(v, e)
    n = 8
    ring = [
        tuple(p + d / 2 * (math.cos(2 * math.pi * (k + 0.5) / n) * e + math.sin(2 * math.pi * (k + 0.5) / n) * f) / math.cos(math.pi / n)) for k in range(n)
    ]
    prism(half, name, tag, mat, ring, tuple(q - p))
