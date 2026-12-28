#!/usr/bin/env python3
"""One pack for each room, for an inspector who has not seen the work: a plan, eye-level pictures and a measured list of what stands there.

  python3 room_packs.py MODEL rooms.json OUT [ROOM ...]        MODEL is the saved .skp, or the .json model

rooms.json belongs to the building:
  {"tags": {"hide": [...], "walls": [...], "not_in_plan": [...],      the first two characters of tags
            "parts": [...],              words with which this building names the pieces of a thing
            "cut": h, "reach": h},       the plan is cut this far above the floor; what begins higher than reach is left out
   "rooms": {"NAME": {"what": "...", "box": [x0, x1, y0, y1], "floor": z, "views": [[eye, target], ...]}}}

The pack holds facts and pictures, and nothing about what the maker thinks of them. Keep it so: an inspector who is told what was
checked looks where the maker looked.
"""

import json
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import read_model  # noqa: E402
from shapely.geometry import MultiPoint  # noqa: E402


def colour(material):
    return [q ** (1 / 2.2) for q in material["pbrMetallicRoughness"]["baseColorFactor"][:3]]


def thing(name, parts):
    """The object that a solid belongs to. parts: words with which this building names the pieces of a thing."""
    return re.sub(rf"\s({'|'.join(parts)})\b.*$", "", name) if parts else name


def in_room(solids, box, low, high):
    x0, x1, y0, y1 = box
    for s in solids:
        lo, hi = s[3].bounds
        if hi[0] >= x0 and lo[0] <= x1 and hi[1] >= y0 and lo[1] <= y1 and hi[2] >= low and lo[2] <= high:
            yield s, lo, hi


def plan(name, room, solids, tags, path):
    """What stands in the room, seen from above. Each object has a number, and the key beside the plan names it. Names written into the
    plan itself pushed each other off the page as soon as a room was full."""
    (x0, x1, y0, y1), z = room["box"], room["floor"]
    k = min(11 / (x1 - x0), 11 / (y1 - y0))
    fig = plt.figure(figsize=((x1 - x0) * k + 5.2, max((y1 - y0) * k, 6) + 0.9), dpi=95)
    w, h = fig.get_size_inches()
    ax = fig.add_axes([0.5 / w, 0.45 / h, (x1 - x0) * k / w, (y1 - y0) * k / h])
    found = {}
    for s, lo, hi in sorted(in_room(solids, room["box"], z + 0.01, z + tags["reach"]), key=lambda q: q[2][2]):
        t = s[2][:2]
        if t in tags["not_in_plan"]:
            continue
        cut = lo[2] < z + tags["cut"] < hi[2]
        if cut:
            sec = s[3].section(plane_origin=[0, 0, z + tags["cut"]], plane_normal=[0, 0, 1])
            shapes = [p[:, :2] for p in sec.discrete] if sec is not None else []
        else:
            hull = MultiPoint(s[3].vertices[:, :2]).convex_hull
            shapes = [np.array(hull.exterior.coords)] if hull.geom_type == "Polygon" else []
        above, wall = lo[2] >= z + tags["cut"], t in tags["walls"]
        fill = "none" if above else "#777777" if wall else colour(s[4])
        for p in shapes:
            ax.fill(p[:, 0], p[:, 1], fc=fill, ec="#b03060" if above else "#222222", lw=0.8, ls="--" if above else "-", alpha=0.95)
        if not wall and "#" not in s[1]:
            b = found.setdefault((thing(s[1], tags.get("parts", ())), s[0]), [9e9, -9e9, 9e9, -9e9, 9e9])
            b[:] = [min(b[0], lo[0]), max(b[1], hi[0]), min(b[2], lo[1]), max(b[3], hi[1]), min(b[4], lo[2] - z)]
    key = []
    for n, ((what, _), b) in enumerate(sorted(found.items()), 1):
        x, y = (max(b[0], x0) + min(b[1], x1)) / 2, (max(b[2], y0) + min(b[3], y1)) / 2
        ax.text(x, y, str(n), fontsize=6.5, ha="center", va="center", clip_on=True, bbox=dict(fc="white", ec="#888888", lw=0.4, pad=0.8))
        key.append(f"{n:3} {what}" + (f"  (h {b[4]:.2f})" if b[4] > 0.3 else ""))
    side = fig.add_axes([1 - 4.5 / w, 0.45 / h, 4.4 / w, (h - 0.9) / h])
    side.axis("off")
    rows = max(1, int((h - 0.9) / 0.125))
    for i in range(0, len(key), rows):
        side.text(i / rows * 0.5, 1, "\n".join(q[:36] for q in key[i : i + rows]), fontsize=6, va="top", family="monospace", transform=side.transAxes)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.grid(alpha=0.35)
    fig.suptitle(f"{name}: cut {tags['cut']} m above the floor; dashed is higher; metres; h is the height above the floor", fontsize=8)
    fig.savefig(path)
    plt.close(fig)
    return len(key)


def listing(name, room, solids, tags, path):
    z = room["floor"]
    rows = [
        f"{g[:6]:7}{n:52} x {lo[0]:6.3f}..{hi[0]:6.3f}  y {lo[1]:6.3f}..{hi[1]:6.3f}  above floor {lo[2] - z:6.3f}..{hi[2] - z:6.3f}   [{t}]"
        for (g, n, t, _, _), lo, hi in in_room(solids, room["box"], z - 0.5, z + room.get("reach", tags["reach"]))
        if t[:2] not in tags["hide"]
    ]
    head = f"{name}: {room['what']}\nMetres. The finished floor of this space is at z = {z:.2f}. Each line gives the box around an object; what slopes fills only a part of it.\n\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(sorted(rows)) + "\n")
    return len(rows)


def pictures(room, solids, tags, folder):
    import pyvista as pv

    pv.OFF_SCREEN = True
    for i, (eye, target, *wide) in enumerate(room["views"], 1):
        pl = pv.Plotter(off_screen=True, window_size=(1280, 860), lighting="light kit")
        pl.set_background("#dfe9f0")
        for _, n, t, m, mt in solids:
            if t[:2] in tags["hide"]:
                continue
            e = pv.wrap(m)
            pl.add_mesh(e, color=colour(mt), opacity=mt["pbrMetallicRoughness"]["baseColorFactor"][3], ambient=0.42, diffuse=0.62)
            pl.add_mesh(e.extract_feature_edges(25, boundary_edges=False, manifold_edges=False), color="#444444", line_width=1)
        pl.camera.position, pl.camera.focal_point, pl.camera.up = eye, target, (0, 0, 1)
        pl.camera.view_angle = 45 if wide else 74
        pl.camera.clipping_range = (0.05, 120)
        pl.enable_anti_aliasing("ssaa")
        pl.screenshot(f"{folder}/view{i}.png")
        pl.close()


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    solids = read_model.load(sys.argv[1]).solids
    with open(sys.argv[2], encoding="utf-8") as f:
        data = json.load(f)
    for name in sys.argv[4:] or data["rooms"]:
        room, folder = data["rooms"][name], os.path.join(sys.argv[3], name)
        os.makedirs(folder, exist_ok=True)
        a = plan(name, room, solids, data["tags"], folder + "/plan.png")
        b = listing(name, room, solids, data["tags"], folder + "/objects.txt")
        pictures(room, solids, data["tags"], folder)
        print(f"{name}: {a} things in the plan, {b} solids in the list, {len(room['views'])} pictures")
