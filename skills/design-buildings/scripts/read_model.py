"""Reads a building back as solids: (group, name, tag, mesh, material).

A .skp is read from SketchUp's own faces and edges with openskp, a reader that shares nothing with the library that wrote the file. So a check
sees what is really in the file. A .json model is read as well, for a computer without SketchUp, such as the one that runs CI.
"""

import json, os
import numpy as np, trimesh, manifold3d


def from_json(path):
    """The solids of a model before it goes to SketchUp. Same tuple as load()."""
    data, S, open_edges = json.load(open(path, encoding="utf-8")), [], []
    for p in data["parts"]:
        v = np.array(p["vec"], float)
        n = v / np.linalg.norm(v)
        u = np.cross(n, [0, 0, 1] if abs(n[2]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        rings = []
        for i, ring in enumerate([p["outline"], *p["holes"]]):
            q = np.array(ring, float)
            a, b = q @ u, q @ w
            ccw = (a * np.roll(b, -1) - np.roll(a, -1) * b).sum() > 0
            rings.append(q if ccw == (i == 0) else q[::-1])
        pts = np.concatenate(rings)
        k = len(pts)
        cap = np.array(manifold3d.triangulate([np.c_[q @ u, q @ w] for q in rings]))
        side, at = [], 0
        for q in rings:
            i = at + np.arange(len(q))
            j = at + (np.arange(len(q)) + 1) % len(q)
            at += len(q)
            side += [np.c_[i, j, j + k], np.c_[i, j + k, i + k]]
        m = trimesh.Trimesh(np.concatenate([pts, pts + v]), np.concatenate([cap[:, ::-1], cap + k, *side]), process=False)
        if not m.is_watertight:
            open_edges.append(p["name"])
        r, g, b, a = data["materials"][p["material"]]
        S.append(
            (
                p["group"],
                p["name"],
                p["tag"],
                m,
                dict(pbrMetallicRoughness=dict(baseColorFactor=[(c / 255) ** 2.2 for c in (r, g, b)] + [a]), name=p["material"]),
            )
        )
    return S, open_edges, None, None


def note(path):
    """What the file says about itself, such as that it is a draft."""
    if os.path.splitext(path)[1] == ".json":
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("note", "")
    from openskp import SkpFile

    model = SkpFile.open(path).parse()
    return getattr(model, "description", "") or ""


def load(path):
    if os.path.splitext(path)[1] == ".json":
        return from_json(path)
    from openskp import SkpFile

    skp = SkpFile.open(path)
    model = skp.parse()
    open_edges = []

    def solid(name, df):
        """The solid from SketchUp's own faces and edges. openskp's ready-made triangles do not always meet along faces
        with several holes, so each face is triangulated here. Closed means every edge has exactly two faces."""
        ids = {i: k for k, i in enumerate(df.vertices)}
        pts = np.array([(float(v.x), float(v.y), float(v.z)) for v in df.vertices.values()]) * 0.0254
        uses, tris = {}, []
        for f in df.faces.values():
            n = np.array(f.normal, float)
            u = np.cross(n, [0, 0, 1] if abs(n[2]) < 0.9 else [1, 0, 0])
            u /= np.linalg.norm(u)
            w = np.cross(n, u)
            rings = []
            for loop in f.loops:
                for e, _ in loop:
                    uses[e] = uses.get(e, 0) + 1
                rings.append([ids[df.edges[e].v1_id if way == 1 else df.edges[e].v2_id] for e, way in loop])
            flat = [np.c_[pts[q] @ u, pts[q] @ w] for q in rings]
            area = lambda p: (p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum()
            for i, p in enumerate(flat):
                if (area(p) > 0) != (i == 0):  # outer ring counter-clockwise, holes clockwise
                    flat[i], rings[i] = p[::-1], rings[i][::-1]
            tris.append(np.concatenate(rings)[manifold3d.triangulate(flat)])
        if any(k != 2 for k in uses.values()) or len(uses) != len(df.edges):
            open_edges.append(name)
        return trimesh.Trimesh(pts, np.concatenate(tris), process=False)

    from openskp.transforms import instance_matrix_to_4x4

    byid = model.definitions
    S = []
    memo = {}

    def colour(mid):
        c = model.materials_by_id[mid]
        return dict(pbrMetallicRoughness=dict(baseColorFactor=[(v / 255) ** 2.2 for v in c.color[:3]] + [float(c.transparency)]), name=c.name)

    def matrix(i):
        M = np.array(instance_matrix_to_4x4(i.matrix), float).reshape(4, 4).T
        M[:3, 3] *= 0.0254
        return M

    def walk(unit, inst, M, name, tag):
        """Groups are the solids; component copies are followed down, each with its own place, turned over or not."""
        d = byid[inst.ref_idx]
        M = M @ matrix(inst)
        if d.faces:
            if inst.ref_idx not in memo:
                memo[inst.ref_idx] = solid(name, d)
            x = memo[inst.ref_idx].copy()
            if not np.allclose(M, np.eye(4)):
                x.apply_transform(M)
            if x.volume < 0:
                x.invert()
            S.append((unit, name, tag, x, colour(inst.material_id)))
            return
        for k in d.instances:
            if d.name.startswith("Structure"):
                walk(unit, k, M, k.name, k.layer or tag)
                continue  # a container: members keep their own name and tag
            walk(unit, k, M, name if not k.is_group or k.name == "body" else f"{name} {k.name}", tag)

    for top in model.root.instances:
        T = matrix(top)
        for i in byid[top.ref_idx].instances:
            walk(top.name, i, T, i.name, i.layer)
    return S, open_edges, model, None
