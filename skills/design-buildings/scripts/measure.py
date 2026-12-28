"""Measurements that every building needs: do two bodies share space, how high is this surface, how far is that. In metres."""

import numpy as np
import trimesh

FAR = 50.0  # above and below every building


def boxes_overlap(lo_a, hi_a, lo_b, hi_b, by=0.0):
    """Whether two boxes share more than `by` along every axis. A negative `by` asks whether they come that close."""
    return bool((np.minimum(hi_a, hi_b) - np.maximum(lo_a, lo_b) > by).all())


def shared(a, b, least=0.0):
    """The body that two meshes have in common, or None when that is not more than `least` cubic metres."""
    both = trimesh.boolean.intersection([a, b], engine="manifold")
    return both if both.volume > least else None


def box(lo, hi):
    return trimesh.creation.box(bounds=[lo, hi])


def shared_with_box(solid, lo, hi, by=0.0, least=0.0):
    """What of a solid stands in a box. The boxes are compared first, because that is a thousand times cheaper."""
    return shared(solid.mesh, box(lo, hi), least) if boxes_overlap(solid.lo, solid.hi, lo, hi, by) else None


def heights(mesh, x, y, up=False):
    """Every height at which a plumb line at x, y meets a mesh, looking down or up."""
    start, way = ([x, y, -FAR], [0, 0, 1]) if up else ([x, y, FAR], [0, 0, -1])
    return mesh.ray.intersects_location([start], [way])[0][:, 2]


def top_at(solid, x, y):
    return heights(solid.mesh, x, y).max()


def underside_at(solid, x, y):
    return heights(solid.mesh, x, y, up=True).min()


def to_box(point, lo, hi):
    """Distance from a point to a box, 0 inside it."""
    p = np.asarray(point, float)
    return float(np.linalg.norm(np.maximum(np.maximum(lo - p, 0), p - hi)))


def to_segment(point, a, b):
    p, a, b = (np.asarray(q, float) for q in (point, a, b))
    t = np.clip(np.dot(p - a, b - a) / max(np.dot(b - a, b - a), 1e-9), 0, 1)
    return float(np.linalg.norm(p - a - t * (b - a)))


def to_line(point, points):
    """Distance from a point to a line of several segments, such as a pipe."""
    return min(to_segment(point, a, b) for a, b in zip(points, points[1:]))


def in_box(point, lo, hi):
    return bool((lo < point).all() and (hi > point).all())


def folds_back(mesh):
    """Does the surface turn back on itself along an edge? Such a skin has no thickness, yet its edges all close."""
    pairs = mesh.face_adjacency
    large = (mesh.area_faces > 1e-6)[pairs].all(axis=1)
    return bool((mesh.face_adjacency_angles[large] > np.pi - 1e-3).any())
