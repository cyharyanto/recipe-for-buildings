"""Pictures of every scene of a .skp, for looking at it. usage: python pictures.py file.skp folder [scene numbers]"""

import sys, pyvista as pv, read_model as skpread

S, _, model, _ = skpread.load(sys.argv[1])
only = sys.argv[3:]
pv.OFF_SCREEN = True
NAME = {i: p.name for i, p in enumerate(model.pages, 1)}


def level(m, i):
    """Plans are cut 1.2 m above their floor, so that doors, windows and openings show instead of the tops of walls."""
    z = next((v for k, v in {"2": 1.4, "5": 1.4, "3": 4.5, "6": 4.5}.items() if NAME[i].split()[0] == k), None)
    if z is None or m.bounds[1][2] <= z:
        return pv.wrap(m)
    if m.bounds[0][2] >= z:
        return pv.PolyData()
    import trimesh

    b = m.bounds
    k = trimesh.creation.box(bounds=[b[0] - 1, [b[1][0] + 1, b[1][1] + 1, z]])
    return pv.wrap(trimesh.boolean.intersection([m, k], engine="manifold"))


for i, pg in enumerate(model.pages, 1):
    if only and NAME[i].split()[0] not in only:
        continue
    pl = pv.Plotter(off_screen=True, window_size=(1500, 1000))
    pl.set_background("#e6ecf0")
    for g, n, t, m, mt in S:
        if t in pg.hidden_layers:
            continue
        c = mt["pbrMetallicRoughness"]["baseColorFactor"] if isinstance(mt, dict) else mt.base_color_factor
        ghost = NAME[i][0] in "89" and t[:2] in ("03", "06", "12", "13", "14", "01")
        d = level(m, i)
        if not d.n_points:
            continue
        pl.add_mesh(d, color=[x ** (1 / 2.2) for x in c[:3]], opacity=0.18 if ghost else c[3], ambient=0.35, diffuse=0.7)
        if not ghost:
            pl.add_mesh(d.extract_feature_edges(25, boundary_edges=False, manifold_edges=False), color="#333333", line_width=1)
    pl.camera.position, pl.camera.focal_point, pl.camera.up = ([k * 0.0254 for k in v] for v in (pg.eye, pg.target, pg.up))
    if pg.parallel:
        pl.camera.parallel_projection = True
        pl.camera.parallel_scale = pg.ortho_height * 0.0254 / 2
    else:
        pl.camera.view_angle = pg.fov
    pl.camera.clipping_range = (0.1, 200)
    pl.enable_anti_aliasing("ssaa")
    pl.screenshot(f"{sys.argv[2]}/e{NAME[i].split()[0]}.png")
