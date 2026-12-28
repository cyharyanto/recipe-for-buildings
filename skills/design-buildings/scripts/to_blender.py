#!/usr/bin/env python3
"""Turns a saved SketchUp file into one that Blender opens by itself (File > Import > glTF 2.0).

  python3 to_blender.py MODEL.skp OUT.glb          a .json model works as well

Every solid keeps its name and its colour, and hangs under its tag, so that a whole layer, such as the facade, can be hidden at once.
Group, tag and material are also written into each mesh as custom properties, for scripts such as the render of the example.
"""

import sys

import numpy as np
import read_model
import trimesh

UP = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)  # glTF counts y upwards, a building z


def scene(solids):
    out, looks = trimesh.Scene(base_frame="building"), {}
    for tag in sorted({s[2] for s in solids}):
        out.graph.update(frame_to=tag, frame_from="building", matrix=UP)
    for i, (group, name, tag, mesh, look) in enumerate(solids):
        kind = look["name"]
        if kind not in looks:
            rgba = look["pbrMetallicRoughness"]["baseColorFactor"]
            looks[kind] = trimesh.visual.material.PBRMaterial(
                name=kind,
                baseColorFactor=[*rgba[:3], rgba[3]],
                metallicFactor=0.0,
                roughnessFactor=0.7,
                alphaMode="BLEND" if rgba[3] < 1 else "OPAQUE",
                doubleSided=rgba[3] < 1,
            )
        m = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False)
        m.visual = trimesh.visual.TextureVisuals(material=looks[kind])
        m.metadata.update(group=group, part=name, tag=tag, material=kind)
        out.add_geometry(m, node_name=f"{name} #{i}", geom_name=f"{name} #{i}", parent_node_name=tag)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    solids, open_edges, _, _ = read_model.load(sys.argv[1])
    if open_edges:
        raise SystemExit(f"{len(open_edges)} solids are not closed, for example {open_edges[0]}")
    whole = scene(solids)
    whole.metadata["note"] = read_model.note(sys.argv[1]) or "Draft. Not for construction."
    whole.export(sys.argv[2])
    print(len(solids), "solids in", len({s[2] for s in solids}), "tags")
