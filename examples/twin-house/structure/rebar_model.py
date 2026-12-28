"""The left unit's frame with every bar as a solid, in the same place as in the house, for sketchup.py."""

import json, math, sys
import numpy as np
import bars
import project

TAG = {
    "Fondasi": "S1 Beton fondasi",
    "Sloof": "S2 Beton sloof",
    "Kolom": "S3 Beton kolom",
    "Balok lantai": "S4 Beton balok lantai 2",
    "Pelat": "S5 Beton pelat lantai 2",
    "Balok atap": "S6 Beton ring balok",
}
RT = {
    "Fondasi": "T1 Tulangan fondasi",
    "Sloof": "T2 Tulangan sloof",
    "Kolom": "T3 Tulangan kolom",
    "Sengkang kolom": "T4 Sengkang kolom",
    "Balok lantai": "T5 Tulangan balok lantai 2",
    "Sengkang balok lantai": "T6 Sengkang balok dan sloof",
    "Sengkang sloof": "T6 Sengkang balok dan sloof",
    "Sengkang balok atap": "T6 Sengkang balok dan sloof",
    "Pelat": "T7 Tulangan pelat",
    "Balok atap": "T8 Tulangan ring balok",
}
MAT = {
    "Beton": (205, 205, 200, 0.25),
    "Tulangan utama": (184, 50, 40, 1),
    "Sengkang": (40, 130, 70, 1),
    "Tulangan pelat dan fondasi": (40, 95, 170, 1),
    "Garis batas": (220, 40, 40, 1),
    "Tanah": (214, 209, 196, 0.35),
}
parts = []


def add(g, n, t, m, o, v, holes=()):
    parts.append(
        dict(
            group=g,
            name=n,
            tag=t,
            material=m,
            outline=[list(map(float, p)) for p in o],
            holes=[[list(map(float, p)) for p in h] for h in holes],
            vec=[float(x) for x in v],
        )
    )


def rod(g, n, t, m, p, q, d, sides=6):
    p, q = np.array(p), np.array(q)
    a = (q - p) / np.linalg.norm(q - p)
    u = np.cross(a, [0, 0, 1] if abs(a[2]) < 0.9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(a, u)
    add(g, n, t, m, [p + d / 2 * (u * math.cos(k * 2 * math.pi / sides) + w * math.sin(k * 2 * math.pi / sides)) for k in range(sides)], q - p)


bars.build()
bars.schedule(bars.bars)
for s in bars.solids:
    x0, x1, y0, y1, z0, z1 = s["b"]
    if "poly" in s:
        add(
            "Beton unit kiri",
            s["name"],
            TAG[s["kind"]],
            "Beton",
            [(*p, z0) for p in list(s["poly"].exterior.coords)[:-1]],
            (0, 0, z1 - z0),
            [[(*p, z0) for p in list(h.coords)[:-1]] for h in s["poly"].interiors],
        )
    else:
        add("Beton unit kiri", s["name"], TAG[s["kind"]], "Beton", [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, z1 - z0))
for b in bars.bars:
    d, P = b["d"] / 1e3, b["pts"]
    t = RT[b["kind"]]
    n = f"{b['mark']} D{b['d']}"
    m = "Sengkang" if "engkang" in b["kind"] else "Tulangan pelat dan fondasi" if b["kind"] in ("Pelat", "Fondasi") else "Tulangan utama"
    g = "Tulangan " + b["kind"].lower().replace("tulangan ", "")
    if b["closed"]:
        c = np.mean(P, axis=0)
        ax = [i for i in range(3) if max(p[i] for p in P) - min(p[i] for p in P) < 1e-6][0]
        v = np.zeros(3)
        v[ax] = d
        ring = lambda s: [[p[i] + (s * d / 2 * np.sign(p[i] - c[i]) if i != ax else -d / 2) for i in range(3)] for p in P]
        add(g, n, t, m, ring(1), v, [ring(-1)])
    else:
        for p, q in zip(P, P[1:]):
            rod(g, n, t, m, p, q, d, 6 if m == "Tulangan utama" else 4)
for x in (0, 6):
    add(
        "Batas kavling",
        "Garis batas",
        "R1 Garis batas",
        "Garis batas",
        [(x - 0.01, 0, 0), (x + 0.01, 0, 0), (x + 0.01, 15, 0), (x - 0.01, 15, 0)],
        (0, 0, 0.02),
    )
tags = list(dict.fromkeys([*TAG.values(), *RT.values(), "R1 Garis batas"]))
conc = set(TAG.values())
view = dict(eye=(-9, -9, 9), target=(3, 8, 2.2), ortho=0)
near = dict(eye=(0.2, 4.6, 5.4), target=(2.925, 8.25, 2.9), ortho=0)
sc = [
    dict(name="1 Beton dan tulangan", tags=tags, **view),
    dict(name="2 Tulangan saja", tags=[t for t in tags if t not in conc], **view),
    dict(name="3 Beton saja", tags=[t for t in tags if t[0] != "T"], **view),
    dict(name="4 Joint B3 dari dekat", tags=[t for t in tags if t not in conc and "pelat" not in t], **near),
    dict(
        name="5 Tulangan pelat lantai 2",
        tags=["T7 Tulangan pelat", "S5 Beton pelat lantai 2", "S3 Beton kolom", "R1 Garis batas"],
        eye=(3, 8, 40),
        target=(3, 8, 0),
        ortho=16,
    ),
]
json.dump(dict(note=project.NOTE, parts=parts, tags=tags, materials=MAT, scenes=sc), open(sys.argv[1], "w"))
print(len(parts), "solids")
