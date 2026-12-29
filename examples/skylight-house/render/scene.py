"""Pictures of the home as somebody would see it. Blender (bpy), Cycles.

usage: python scene.py MODEL.glb ASSETS OUT.png SHOT [width] [samples]     SHOT: one of SHOTS below, or "names" to list the solids

Walls, windows, stairs, railings and lamps come from the model, and so does the place and size of every piece of furniture. Sofas, chairs and beds wear
a softer body of the same size. What is added is not building: colours of the finishes that the specification names, light, plants, cloth, and the
small things that people own. ASSETS holds what assets.csv names.
"""

import math
import os
import random
import sys

import bpy  # isort: skip  (it brings bmesh and mathutils along)
import bmesh
import numpy as np
from mathutils import Matrix, Vector

src, AS, out, SHOT = sys.argv[1:5]
WID, SPP = int(sys.argv[5]) if len(sys.argv) > 5 else 960, int(sys.argv[6]) if len(sys.argv) > 6 else 64
random.seed(3)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc, col = bpy.context.scene, bpy.context.scene.collection
F1, F2 = 0.25, 3.49

# where one stands, what one looks at, the lens, how bright, and how much of the sky comes in
SHOTS = {
    "front": ((1.35, -7.9, 1.60), (6.05, 4.0, 3.75), 23, 0.45, 0.95),
    "family": ((7.55, 7.42, F1 + 1.30), (10.6, 8.62, F1 + 1.45), 15, 2.0, 3.0),
    "guests": ((9.02, 7.12, F1 + 1.42), (5.2, 5.55, F1 + 0.95), 16, 1.6, 2.0),
    "dining": ((8.45, 9.55, F1 + 1.5), (4.6, 11.7, F1 + 0.95), 18, 1.5, 1.8),
    "upstairs": ((6.75, 9.05, F2 + 1.50), (10.2, 7.95, F2 + 0.75), 15, 2.0, 2.8),
    "bedroom": ((3.55, 6.88, F2 + 1.40), (1.35, 4.2, F2 + 0.72), 16, 2.1, 2.4),
    "garden": ((9.3, 13.2, F1 + 1.4), (5.2, 14.15, F1 + 0.75), 18, 0.7, 1.3),
    "bath": ((9.45, 6.95, F1 + 1.45), (10.6, 5.2, F1 + 0.8), 15, 1.6, 1.4),
}


# ---- finishes
def mat(name, color=None, tex=None, scale=1.0, rough=0.6, metal=0.0, mix=0.0, bump=0.4, emit=0.0, turn=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    if color:
        b.inputs["Base Color"].default_value = (*color, 1)
    if emit:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), emit
    if tex:
        co, mp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
        l.new(co.outputs["Object"], mp.inputs["Vector"])
        mp.inputs["Scale"].default_value = (1 / scale,) * 3
        if turn:
            mp.inputs["Rotation"].default_value = turn

        def img(kind, data):
            p = next((f for f in os.listdir(f"{AS}/tex") if f.startswith(f"{tex}_{kind}")), None)
            if not p:
                return None
            i = n.new("ShaderNodeTexImage")
            i.image, i.projection, i.projection_blend = bpy.data.images.load(f"{AS}/tex/{p}"), "BOX", 0.15
            if data:
                i.image.colorspace_settings.name = "Non-Color"
            l.new(mp.outputs["Vector"], i.inputs["Vector"])
            return i

        o = img("diff", False).outputs["Color"]
        if color:
            x = n.new("ShaderNodeMix")
            x.data_type, x.inputs["Factor"].default_value = "RGBA", mix
            l.new(o, x.inputs[6])
            x.inputs[7].default_value = (*color, 1)
            o = x.outputs[2]
        l.new(o, b.inputs["Base Color"])
        if r := img("rough", True):
            l.new(r.outputs["Color"], b.inputs["Roughness"])
        if q := img("nor", True):
            k = n.new("ShaderNodeNormalMap")
            k.inputs["Strength"].default_value = bump
            l.new(q.outputs["Color"], k.inputs["Color"])
            l.new(k.outputs["Normal"], b.inputs["Normal"])
    return m


def tiles(name, color, joint, size):
    """Large tiles with a fine joint"""
    m = mat(name, color, rough=0.35)
    n, l = m.node_tree.nodes, m.node_tree.links
    co, br = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexBrick")
    br.offset = 0.0
    for k, v in {"Scale": 1.0, "Mortar Size": 0.0025, "Brick Width": size, "Row Height": size, "Mortar Smooth": 0.1}.items():
        br.inputs[k].default_value = v
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value, br.inputs["Mortar"].default_value = (
        (*color, 1),
        (*(c * 0.97 for c in color), 1),
        (*joint, 1),
    )
    l.new(co.outputs["Object"], br.inputs["Vector"])
    l.new(br.outputs["Color"], n["Principled BSDF"].inputs["Base Color"])
    return m


LYING = (0, math.radians(90), 0)
PLASTER = mat("plaster", (0.80, 0.765, 0.70), "white_plaster_02", 2.2, mix=0.6, bump=0.35)
INSIDE = mat("inside paint", (0.82, 0.785, 0.72), "white_plaster_02", 2.6, mix=0.8, bump=0.12)
CEILING = mat("ceiling paint", (0.86, 0.85, 0.82), rough=0.95)
OAK = mat("oak", (0.50, 0.345, 0.215), "oak_veneer_01", 1.2, mix=0.45, bump=0.22)
OAKV = mat("oak upright", (0.50, 0.345, 0.215), "oak_veneer_01", 2.0, mix=0.62, bump=0.2, turn=LYING)
LIGHT_OAK = mat("light oak", (0.66, 0.50, 0.33), "oak_veneer_01", 1.2, mix=0.35, bump=0.2)
DECK = mat("deck", (0.48, 0.33, 0.21), "wood_floor_deck", 2.0, mix=0.25, bump=0.5)
FLOOR = tiles("floor tile", (0.60, 0.545, 0.46), (0.42, 0.38, 0.32), 0.60)
WET = tiles("bath tile", (0.46, 0.44, 0.40), (0.34, 0.32, 0.29), 0.30)
WALLTILE = tiles("wall tile", (0.70, 0.67, 0.60), (0.60, 0.57, 0.51), 0.20)
PAVING = mat("paving", (0.50, 0.47, 0.42), "concrete_floor_02", 2.4, mix=0.35)
GRID = mat("grass blocks", (0.33, 0.36, 0.24), "concrete_floor_02", 1.8, mix=0.55)
ROAD = mat("road", (0.20, 0.20, 0.20), "asphalt_02", 3, mix=0.25)
LAWN = mat("lawn", (0.075, 0.125, 0.028), "grass_ground", 2.0, mix=0.7)
ROOF = mat("roof", (0.56, 0.55, 0.52), rough=0.5, metal=0.1)  # light, as the specification asks: it keeps the heat out
PAINTED = mat("painted steel", (0.62, 0.60, 0.56), rough=0.5)
BLACK = mat("dark steel", (0.028, 0.027, 0.027), rough=0.4, metal=0.5)
CHROME = mat("brushed steel", (0.55, 0.54, 0.52), rough=0.32, metal=0.9)
WHITE = mat("white", (0.78, 0.77, 0.74), rough=0.4)
CERAMIC = mat("ceramic", (0.82, 0.81, 0.78), rough=0.12)
STONE = mat("worktop", (0.10, 0.095, 0.09), rough=0.3)
TANK = mat("tank", (0.36, 0.34, 0.31), rough=0.6)
SAGE = mat("sage cloth", (0.27, 0.32, 0.24), "rough_linen", 0.5, mix=0.75, bump=0.7)
LINEN = mat("linen", (0.72, 0.66, 0.56), "rough_linen", 0.5, mix=0.55, bump=0.6)
SHEET = mat("sheet", (0.80, 0.77, 0.71), "rough_linen", 0.35, mix=0.8, bump=0.35)
CLAY = mat("clay cloth", (0.42, 0.20, 0.12), "rough_linen", 0.5, mix=0.7, bump=0.7)
YELLOW = mat("yellow paint", (0.62, 0.42, 0.12), rough=0.5)
TERRY = mat("towel", (0.60, 0.42, 0.30), "rough_linen", 0.10, mix=0.8, bump=1.0)
RUG = mat("rug", (0.50, 0.41, 0.30), "rough_linen", 0.22, mix=0.88, bump=1.0)
LAMP = mat("lamp", (1, 0.82, 0.62), emit=5)
SCREEN = mat("tv", (0.01, 0.01, 0.012), rough=0.15)
MIRROR = mat("mirror", (0.9, 0.9, 0.9), rough=0.02, metal=1.0)


def clear(name, tint, rough=0.01, through=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    g = m.node_tree
    g.nodes.clear()
    o, mx, tr, gl, fr = (
        g.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeBsdfGlossy", "ShaderNodeFresnel")
    )
    gl.inputs["Roughness"].default_value, tr.inputs["Color"].default_value, fr.inputs["IOR"].default_value = rough, (*tint, 1), 1.5
    ge, out_ = g.nodes.new("ShaderNodeNewGeometry"), g.nodes.new("ShaderNodeMath")  # only the outer face of a pane reflects; from within it would turn black
    out_.operation = "MULTIPLY"
    inv = g.nodes.new("ShaderNodeMath")
    inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
    g.links.new(ge.outputs["Backfacing"], inv.inputs[1])
    g.links.new(fr.outputs[0], out_.inputs[0])
    g.links.new(inv.outputs[0], out_.inputs[1])
    g.links.new(out_.outputs[0], mx.inputs[0])
    g.links.new(tr.outputs[0], mx.inputs[1])
    g.links.new(gl.outputs[0], mx.inputs[2])
    if through < 1:  # frosted: it lets light pass and blurs what stands behind
        df, m2 = g.nodes.new("ShaderNodeBsdfTranslucent"), g.nodes.new("ShaderNodeMixShader")
        df.inputs["Color"].default_value, m2.inputs[0].default_value = (0.9, 0.93, 0.92, 1), 1 - through
        g.links.new(mx.outputs[0], m2.inputs[1])
        g.links.new(df.outputs[0], m2.inputs[2])
        mx = m2
    g.links.new(mx.outputs[0], o.inputs[0])
    return m


ETCHED = clear("etched", (0.94, 0.96, 0.95), 0.4, 0.80)
GLASS, FROSTED, MESH = clear("glass", (0.95, 0.97, 0.96)), clear("frosted", (0.9, 0.93, 0.92), 0.3, 0.25), clear("steel mesh", (0.72, 0.72, 0.71), 0.6)
CLOTH = bpy.data.materials.new("curtain")
CLOTH.use_nodes = True
_n, _l = CLOTH.node_tree.nodes, CLOTH.node_tree.links
_t, _m = _n.new("ShaderNodeBsdfTranslucent"), _n.new("ShaderNodeMixShader")
_t.inputs["Color"].default_value, _m.inputs[0].default_value = (0.92, 0.86, 0.76, 1), 0.5
_n["Principled BSDF"].inputs["Base Color"].default_value, _n["Principled BSDF"].inputs["Roughness"].default_value = (0.80, 0.75, 0.66, 1), 0.95
_l.new(_n["Principled BSDF"].outputs[0], _m.inputs[1])
_l.new(_t.outputs[0], _m.inputs[2])
_l.new(_m.outputs[0], _n["Material Output"].inputs[0])


# ---- the model
def read(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    new, got = [o for o in bpy.data.objects if o not in before], []
    for o in new:
        if o.type == "MESH":
            b = bmesh.new()
            b.from_mesh(o.data)
            b.transform(o.matrix_world)
            bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5)
            bmesh.ops.dissolve_limit(b, angle_limit=0.002, verts=b.verts, edges=b.edges)
            k = o.data
            me = bpy.data.meshes.new(k["part"])
            b.to_mesh(me)
            b.free()
            v = np.array([q.co for q in me.vertices])
            got.append(dict(name=k["part"], tag=k["tag"][:2], mat=k["material"], half=k["group"], mesh=me, lo=v.min(0), hi=v.max(0)))
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    return got


ALL = read(src)
if SHOT == "names":
    for p in ALL:
        if p["tag"] not in ("18",):
            print(p["half"], p["tag"], p["mat"], p["name"], p["lo"].round(2).tolist(), p["hi"].round(2).tolist())
    sys.exit()

UPPER = lambda p: p["hi"][2] > F2 + 0.1
PIPES = ("30", "31", "32")  # seen where they stand in the open, before the house
SOFT = (
    "Sofa",
    "Kursi tamu",
    "Tempat tidur",
    "Meja makan, kursi",
    "Pohon",
    "Semak",
    "Tanaman rambat",
    "Kloset",
    "Meja depan chair",
    "Meja depan seat",
    "Meja depan back",
)  # these get a body of the same size from a library, or one that is modelled below
UNSEEN = ("drop seal",)  # too fine for a picture: they would look like something left on the floor
AWAY = ("Mobil", "Motor", "Tetangga", "Seberang", "Kabel", "Pipa gas", "Selongsong", "Rak kabel", "Sambungan")


def finish(p):
    n, m, t = p["name"], p["mat"], p["tag"]
    inside = t in ("03", "04") and 4.6 < p["lo"][1] and p["hi"][1] < 12.4 or t == "04" and "batas" in n
    if m == "Glass":
        return MIRROR if "mirror" in n else GLASS
    if " mark " in n:
        return ETCHED
    if m == "Glass frosted":
        return FROSTED
    if m == "Screen":
        return MESH
    if m == "Wall, timber boards":
        return OAKV
    if n.startswith("Dinding KM") or n.startswith("Papan pipa") or n.startswith("Panel pipa"):
        return WALLTILE
    if n.startswith("Panel lantai di atas celah"):
        return LIGHT_OAK
    if n.startswith("Geladak"):
        return DECK
    if m in ("Timber",):
        return OAKV if any(k in n for k in ("Kisi kayu", "Pagar balkon", "Selubung", "Pagar depan", "Pagar geser", "door", "leaf", "P6", "P7", "P8")) else OAK
    if m == "Timber light":
        return LIGHT_OAK
    if m == "Tile":
        return FLOOR
    if m == "Tile rough":
        return WET if " KM " in n or "cuci" in n else PAVING
    if m == "Ceiling":
        return WALLTILE if "KM" in n and "Papan" in n else CEILING
    if m == "Roof":
        return ROOF
    if m in ("Dark metal",):
        return SCREEN if n.startswith("TV") else BLACK
    if n.startswith(("Kasau", "Gording", "Tumpuan")):
        return PAINTED
    if m == "Steel":
        return CHROME if t in ("12", "05", "15", "17") else BLACK if t in ("10", "20", "30", "09") else CHROME
    if m == "Stone":
        return STONE
    if m == "Tank":
        return TANK
    if m == "Paving":
        return PAVING
    if m == "Gravel":
        return GRID if p["hi"][1] < 6 else PAVING
    if m == "Grass":
        return LAWN
    if m == "Light":
        return WHITE if "malam" in n else LAMP  # the lights of the night sleep by day
    if m in ("White", "Switch"):
        return CERAMIC if any(k in n for k in ("Kloset", "Wastafel")) else WHITE
    if m == "Fabric":
        return CLOTH if "Tirai" in n else LINEN
    if m.startswith("Pipe") or m == "Red" or m == "Duct":
        return PLASTER
    if m in ("Wall", "Concrete painted", "Concrete", "Partition", "Panel"):
        if t == "03" and p["hi"][2] < 0.3:
            return PAVING
        return INSIDE if inside or m == "Partition" else PLASTER
    return WHITE


SKIP = {"01", "18", "36", "37"}


def show(p):
    if p["tag"] in ("31", "32") and not p["name"].startswith("Tutup pipa") and not p["name"].startswith("Bak"):
        return None
    if any(k in p["name"] for k in UNSEEN):
        return None
    if p["tag"] in SKIP or p["name"].startswith(AWAY) or p["name"].startswith(SOFT):
        return None
    o = bpy.data.objects.new(p["name"], p["mesh"])
    m = finish(p)
    p["mesh"].materials.clear()
    p["mesh"].materials.append(m)
    col.objects.link(o)
    if m not in (GLASS, FROSTED, MESH, LAWN, CLOTH) and p["tag"] not in ("03", "04", "07", "06"):
        b = o.modifiers.new("edge", "BEVEL")
        b.width, b.segments, b.limit_method = min(0.003, 0.2 * min(p["hi"] - p["lo"])), 2, "ANGLE"
    return o


for p in ALL:
    show(p)


def unit(half, name):
    """Lowest and highest corner of a thing of the model, and the way its back shows"""
    own = [p for p in ALL if p["half"] == half and (p["name"] == name or p["name"].startswith(name + " ")) and p["tag"] != "18"]
    if not own:
        raise SystemExit(f"{half} {name} is not in the model")
    lo, hi = np.min([p["lo"] for p in own], 0), np.max([p["hi"] for p in own], 0)
    back = next((p for p in own if p["name"].endswith((" back", " head"))), None)
    d = ((back["lo"] + back["hi"]) / 2 - (lo + hi) / 2)[:2] if back else np.array([0, 1.0])
    k = np.argmax(abs(d))
    way = np.zeros(2)
    way[k] = np.sign(d[k])
    return lo, hi, way


# ---- things from the library
LIB = {}


def load(n):
    if n not in LIB:
        with bpy.data.libraries.load(f"{AS}/assets/{n}/{n}.blend", link=False) as (a, b):
            b.objects = a.objects
        obs = [o for o in b.objects if o and o.type == "MESH" and not any(k in o.name for k in ("LOD1", "LOD2", "LOD3", "geo"))]
        LIB[n] = obs
    return LIB[n]


def thing(n, at, size=None, turn=0.0, height=None, pick=None, stretch=None, cloth=None, wood=None):
    """One thing with its foot at `at`. size: width and depth that it fills; height: its height; stretch: (x, y, z) sizes that it takes exactly"""
    obs = [o for o in load(n) if pick is None or pick in o.name]
    pts = np.array([o.matrix_world @ v.co if False else (o.matrix_basis @ v.co) for o in obs for v in o.data.vertices])
    lo, hi = pts.min(0), pts.max(0)
    span = hi - lo
    s = (
        np.array(stretch) / span
        if stretch is not None
        else np.full(3, (height / span[2]) if height else min(size[0] / span[0], size[1] / span[1]) if size else 1.0)
    )
    M = (
        Matrix.Translation(Vector(at))
        @ Matrix.Rotation(turn, 4, "Z")
        @ Matrix.Diagonal((*s, 1))
        @ Matrix.Translation(Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    )
    for o in obs:
        me = o.data
        if cloth:  # the same body in the cloth and wood of this home
            me = o.data.copy()
            for i, m in enumerate(me.materials):
                me.materials[i] = wood if wood and m and any(k in m.name.lower() for k in ("wood", "leg", "metal", "frame")) else cloth
        q = bpy.data.objects.new(n, me)
        col.objects.link(q)
        q.matrix_world = M @ o.matrix_basis
    return span * s


def soft(name, lo, hi, m, r=0.05, swell=0.0, levels=2):
    """A cushion or a mattress: a box with round edges"""
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    bmesh.ops.subdivide_edges(b, edges=b.edges, cuts=5, use_grid_fill=True)
    lo, hi = np.array(lo, float), np.array(hi, float)
    c, h = (lo + hi) / 2, (hi - lo) / 2
    for v in b.verts:
        q = np.array(v.co) * 2
        bulge = 1 + swell * (1 - q[0] ** 2) * (1 - q[1] ** 2) if abs(q[2]) > 0.99 else 1
        v.co = c + h * np.array([q[0], q[1], q[2] * bulge])
    me = bpy.data.meshes.new(name)
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new(name, me)
    me.materials.append(m)
    col.objects.link(o)
    w = o.modifiers.new("round", "BEVEL")
    w.width, w.segments, w.limit_method, w.angle_limit = r, 4, "ANGLE", 1.0
    for f in me.polygons:
        f.use_smooth = True
    return o


def drape(name, x0, x1, y0, y1, top, fall, m, wave=0.012, sides="xXyY"):
    """A cover that lies on a bed and hangs over its sides"""
    n = 90
    X, Y = (
        np.linspace(x0 - (fall if "x" in sides else 0), x1 + (fall if "X" in sides else 0), n),
        np.linspace(y0 - (fall if "y" in sides else 0), y1 + (fall if "Y" in sides else 0), n),
    )
    rng = np.random.default_rng(5)
    ph = rng.uniform(0, 6.28, 8)
    V = []
    for x in X:
        for y in Y:
            over = max(x0 - x, x - x1, 0), max(y0 - y, y - y1, 0)
            d = max(over)
            z = top - d
            px, py = min(max(x, x0 - 0.015), x1 + 0.015), min(max(y, y0 - 0.015), y1 + 0.015)
            fold = wave * (math.sin(4 * x + ph[0]) * math.sin(5 * y + ph[1]) + 0.6 * math.sin(13 * x + 4 * y + ph[2]) + 0.5 * math.sin(11 * y - 6 * x + ph[3]))
            if d > 0:
                out_ = 0.012 + 0.007 * math.sin(11 * (y if over[0] >= over[1] else x) + ph[4])
                px += np.sign(x - (x0 + x1) / 2) * out_ * (over[0] > 0)
                py += np.sign(y - (y0 + y1) / 2) * out_ * (over[1] > 0)
            V.append((px, py, z + fold * (d == 0) + 0.01))
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], f)
    o = bpy.data.objects.new(name, me)
    me.materials.append(m)
    col.objects.link(o)
    s = o.modifiers.new("s", "SUBSURF")
    s.levels = s.render_levels = 1
    t = o.modifiers.new("t", "SOLIDIFY")
    t.thickness = 0.018
    for q in me.polygons:
        q.use_smooth = True


def curtain(p, q, z0, z1, waves=9, deep=0.035):
    """Linen that hangs between two points of the plan"""
    n, p, q = 140, np.array(p, float), np.array(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    side = np.array([-d[1], d[0]])
    V = []
    for i in range(n + 1):
        t = i / n
        a = p + (q - p) * t + side * deep * math.sin(t * waves * 2 * math.pi) * (0.8 + 0.2 * math.sin(9 * t))
        V += [(*a, z0), (*a, z1)]
    me = bpy.data.meshes.new("curtain")
    me.from_pydata(V, [], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)])
    o = bpy.data.objects.new("curtain", me)
    me.materials.append(CLOTH)
    col.objects.link(o)
    for f in me.polygons:
        f.use_smooth = True


def rug(x0, x1, y0, y1, z, m=RUG):
    soft("rug", (x0, y0, z), (x1, y1, z + 0.012), m, 0.004)


FACING = lambda way: math.atan2(-way[0], way[1])  # library things look towards -y: their back is at +y


def seat_like(half, name, n, cloth=None, wide=None):
    lo, hi, way = unit(half, name)
    w, d = (hi - lo)[:2] if way[0] == 0 else (hi - lo)[:2][::-1]
    thing(n, ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]), turn=FACING(way), stretch=(w, d, (hi - lo)[2] if wide is None else wide), cloth=cloth, wood=OAK)


def frame_of(way, lo, hi):
    """(at, turn) so that own x runs along the thing, own y from its front to its back"""
    c = (lo + hi) / 2
    return Matrix.Translation(Vector((c[0], c[1], lo[2]))) @ Matrix.Rotation(FACING(way), 4, "Z")


def sofa(half, name, m):
    """A low sofa of the size in the model: arms, cushions and slim wooden legs"""
    lo, hi, way = unit(half, name)
    M = frame_of(way, lo, hi)
    w, d = (hi - lo)[:2] if way[0] == 0 else (hi - lo)[:2][::-1]
    x, y, arm = w / 2, d / 2, 0.11 if w > 1 else 0.07
    n = max(1, round((w - 2 * arm) / 0.75))
    k = (w - 2 * arm) / n
    own = [
        soft("base", (-x + 0.01, -y + 0.04, 0.13), (x - 0.01, y - 0.02, 0.27), m, 0.02),
        soft("back", (-x + 0.01, y - 0.17, 0.20), (x - 0.01, y, 0.72), m, 0.05),
    ]
    own += [soft("arm", (a, -y + 0.03, 0.14), (a + arm, y - 0.05, 0.56), m, 0.04) for a in (-x, x - arm)]
    for i in range(n):
        a = -x + arm + i * k
        own += [soft("seat", (a + 0.004, -y, 0.26), (a + k - 0.004, y - 0.16, 0.43), m, 0.05, 0.25)]
        q = soft("cushion", (a + 0.015, -0.085, -0.21), (a + k - 0.015, 0.085, 0.21), m, 0.07, 0.0)
        q.matrix_world = Matrix.Translation((0, y - 0.235, 0.63)) @ Matrix.Rotation(math.radians(-14), 4, "X")
        own += [q]
    for a in (-x + 0.08, x - 0.08):
        for b in (-y + 0.10, y - 0.10):
            own += [soft("leg", (a - 0.018, b - 0.018, 0), (a + 0.018, b + 0.018, 0.14), OAK, 0.004)]
    if w > 1.4:
        for a, c, r in ((-x + arm + 0.17, CLAY, 0.25), (x - arm - 0.18, LINEN, -0.3)):
            q = pillow((-0.21, -0.20, -0.055), (0.21, 0.20, 0.055), c)
            q.matrix_world = Matrix.Translation((a, y - 0.37, 0.62)) @ Matrix.Rotation(r, 4, "Z") @ Matrix.Rotation(math.radians(68), 4, "X")
            own += [q]
    for o in own:
        o.matrix_world = M @ o.matrix_world


def chair(half, name):
    """A plain wooden chair with a round back and a seat of cloth, of the size in the model"""
    lo, hi, way = unit(half, name)
    M = frame_of(way, lo, hi)
    w, d = (hi - lo)[:2] if way[0] == 0 else (hi - lo)[:2][::-1]
    x, y = w / 2, d / 2
    own = [
        soft("seat", (-x + 0.01, -y + 0.01, 0.425), (x - 0.01, y - 0.05, 0.47), LINEN, 0.02, 0.2),
        soft("apron", (-x + 0.02, -y + 0.03, 0.375), (x - 0.02, y - 0.06, 0.425), OAK, 0.006),
    ]
    for a in (-1, 1):
        own += [soft("leg", (a * (x - 0.03) - 0.016, -y + 0.02, 0), (a * (x - 0.03) + 0.016, -y + 0.052, 0.40), OAK, 0.010)]
        own += [soft("post", (a * (x - 0.03) - 0.016, y - 0.045, 0), (a * (x - 0.03) + 0.016, y - 0.013, 0.82), OAK, 0.010)]
    own += [soft("back", (-x + 0.012, y - 0.040, 0.66), (x - 0.012, y - 0.016, 0.82), OAK, 0.010)]
    for o in own:
        o.matrix_world = M @ o.matrix_world


def bed(half, name, cover, throw=None):
    lo, hi, way = unit(half, name)
    own = {p["name"][len(name) + 1 :]: p for p in ALL if p["half"] == half and p["name"].startswith(name + " ") and p["tag"] != "18"}
    for k, p in own.items():
        if k in ("head", "frame", "box") or k.startswith("leg"):
            o = bpy.data.objects.new(k, p["mesh"])
            p["mesh"].materials.clear()
            p["mesh"].materials.append(OAK if k != "box" else LINEN)
            col.objects.link(o)
    m = own["mattress"]
    soft("mattress", m["lo"], m["hi"], SHEET, 0.05)
    a, b = m["lo"].copy(), m["hi"].copy()
    k = int(np.argmax(abs(way)))
    if way[k] > 0:
        b[k] -= 0.62
    else:
        a[k] += 0.62
    sides = "xXyY".replace({(0, 1): "X", (0, -1): "x", (1, 1): "Y", (1, -1): "y"}[(k, int(way[k]))], "")
    drape("cover", a[0], b[0], a[1], b[1], b[2], 0.165, cover, sides=sides)
    if throw:
        c, d = a.copy(), b.copy()
        if way[k] > 0:
            d[k] = a[k] + 0.62
            c[k] = a[k] + 0.12
        else:
            c[k] = b[k] - 0.62
            d[k] = b[k] - 0.12
        drape("throw", c[0], d[0], c[1], d[1], b[2] + 0.022, 0.16, throw, 0.008, sides={0: "yY", 1: "xX"}[k])
    for q in (p for n, p in own.items() if n.startswith("pillow")):
        pillow(q["lo"], q["hi"] + (0.0, 0.0, 0.03), SHEET, random.uniform(-0.06, 0.06))


def pillow(lo, hi, m, turn=0.0):
    """Thick in the middle and thin at its seam"""
    n, lo, hi = 22, np.array(lo, float), np.array(hi, float)
    c, h = (lo + hi) / 2, (hi - lo) / 2
    V, F = [], []
    for side in (1, -1):
        for i in range(n + 1):
            for j in range(n + 1):
                a, b = 2 * i / n - 1, 2 * j / n - 1
                t = (max(0, 1 - abs(a) ** 3) * max(0, 1 - abs(b) ** 3)) ** 0.55
                pull = 1 - 0.06 * (1 - abs(b)) * abs(a) ** 6, 1 - 0.06 * (1 - abs(a)) * abs(b) ** 6
                V.append((h[0] * a * pull[0], h[1] * b * pull[1], side * h[2] * t * 1.35 + 0.004 * math.sin(9 * a + 5 * b)))
        k = 0 if side == 1 else (n + 1) ** 2
        F += [
            (k + i * (n + 1) + j, k + (i + 1) * (n + 1) + j, k + (i + 1) * (n + 1) + j + 1, k + i * (n + 1) + j + 1)[::side] for i in range(n) for j in range(n)
        ]
    me = bpy.data.meshes.new("pillow")
    me.from_pydata(V, [], F)
    o = bpy.data.objects.new("pillow", me)
    me.materials.append(m)
    col.objects.link(o)
    o.location, o.rotation_euler = c, (0, 0, turn)
    for f in me.polygons:
        f.use_smooth = True
    return o


def toilet(half, name):
    """The same size as in the model, with the round shape that such a thing has"""
    lo, hi, _ = unit(half, name)
    own = [p for p in ALL if p["half"] == half and p["name"].startswith(name + " ")]
    for p in own:
        part = p["name"][len(name) + 1 :]
        if part in ("bowl", "seat", "foot"):
            a, b = p["lo"], p["hi"]
            soft(part, a, b, CERAMIC, 0.45 * min((b - a)[:2]) if part != "seat" else 0.012, 0.0)
        elif part == "cistern":
            soft(part, p["lo"], p["hi"], CERAMIC, 0.035)
        else:
            o = bpy.data.objects.new(part, p["mesh"])
            p["mesh"].materials.clear()
            p["mesh"].materials.append(CHROME)
            col.objects.link(o)


def towel(x, y, z, wide, long, m, along="x", deep=0.05):
    """Hung over a rail at height z"""
    dx, dy = (wide / 2, deep / 2) if along == "x" else (deep / 2, wide / 2)
    soft("towel", (x - dx, y - dy, z - long), (x + dx, y + dy, z + 0.012), m, 0.02)


def slippers(x, y, z, m, turn=0.0):
    for k in (-0.055, 0.055):
        for lo, hi, q, r in (((-0.042, -0.13, 0), (0.042, 0.13, 0.016), m, 0.008), ((-0.044, -0.075, 0.010), (0.044, -0.025, 0.040), m, 0.014)):
            o = soft("slipper", np.array(lo) + (k, 0, 0), np.array(hi) + (k, 0, 0), q, r)
            o.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z") @ o.matrix_world


def blocks(x, y, z, n=9):
    """What a child left on the floor"""
    for i in range(n):
        a = 0.034
        o = soft("toy", (-a / 2, -a / 2, 0), (a / 2, a / 2, a), (CLAY, SAGE, OAK, YELLOW)[i % 4], 0.004)
        o.location, o.rotation_euler = (x + random.uniform(-0.22, 0.22), y + random.uniform(-0.16, 0.16), z), (0, 0, random.uniform(0, 3))


def books(x, y, z, wide, turn=0.0, lying=False):
    """A row of books, or a small pile"""
    t, own = 0.0, []
    while t < (0.09 if lying else wide):
        d, h, m = random.uniform(0.018, 0.045), random.uniform(0.18, 0.25), random.choice((CLAY, SAGE, LINEN, OAK, BLACK, YELLOW, WHITE))
        if lying:
            own.append((soft("book", (-h / 2, -0.08, t), (h / 2, 0.08, t + d), m, 0.003), random.uniform(-0.15, 0.15)))
        else:
            own.append((soft("book", (t - wide / 2, -0.075, 0), (t - wide / 2 + d - 0.002, 0.075, h), m, 0.003), 0.0))
        t += d
    for o, a in own:
        o.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn + a, 4, "Z") @ o.matrix_world


def disc(x, y, z, r, h, m):
    b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, segments=48, radius1=r * 0.62, radius2=r, depth=h)
    me = bpy.data.meshes.new("plate")
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new("plate", me)
    me.materials.append(m)
    o.location = (x, y, z + h / 2)
    col.objects.link(o)


def light(at, size, watts, color=(1, 0.87, 0.72), down=True):
    l = bpy.data.lights.new("lamp", "AREA")
    l.energy, l.size, l.color = watts, size, color
    o = bpy.data.objects.new("lamp", l)
    o.location = at
    if not down:
        o.rotation_euler = (math.radians(180), 0, 0)
    col.objects.link(o)


def lamps(least=0.0):
    """Every lamp of the model that lights a room gives light in the picture"""
    for p in ALL:
        if p["mat"] == "Light" and p["tag"] == "34" and p["name"].startswith("Lampu") and "malam" not in p["name"]:
            c = (p["lo"] + p["hi"]) / 2
            light((c[0], c[1], p["lo"][2] - 0.02), 0.16, 9)


def plants(where):
    for n, x, y, z, h, turn in where:
        thing(n, (x, y, z), height=h, turn=turn)


# ---- each place, as somebody lives in it
def people_live_here():
    for h, n in (("R", "Sofa keluarga 1"), ("R", "Sofa keluarga 2"), ("R", "Sofa tamu")):
        sofa(h, n, SAGE)
    for h, n in (("L", "Kursi tamu 1"), ("R", "Kursi tamu 2")):
        sofa(h, n, LINEN)
    for p in [p for p in ALL if p["name"].startswith("Meja makan, kursi") and p["name"].endswith(" seat")]:
        chair(p["half"], p["name"][:-5])
    bed("L", "Tempat tidur depan", SHEET, CLAY)
    bed("R", "Tempat tidur depan", SHEET, SAGE)
    bed("L", "Tempat tidur bawah", SHEET, SAGE)
    bed("R", "Tempat tidur tamu", SHEET, CLAY)
    for h, n in (("L", "Kloset KM bawah"), ("R", "Kloset KM bawah")):
        toilet(h, n)
    lamps()


def small_things():
    rug(8.35, 10.85, 7.55, 8.42, F1)
    t = unit("R", "Meja keluarga")
    thing("tea_set_01", ((t[0][0] + t[1][0]) / 2, (t[0][1] + t[1][1]) / 2, t[1][2]), size=(0.36, 0.26), turn=0.3)
    t = unit("R", "Meja sudut")
    thing("potted_plant_04", ((t[0][0] + t[1][0]) / 2, (t[0][1] + t[1][1]) / 2 + 0.05, t[1][2]), height=0.30)
    blocks(8.95, 7.85, F1 + 0.014)
    thing("rubber_duck_toy", (9.32, 7.72, F1 + 0.014), height=0.10, turn=2.2)
    thing("wicker_basket_01", (8.55, 9.02, F1), size=(0.40, 0.32), turn=0.2)
    soft("blanket", (8.42, 8.92, F1 + 0.06), (8.68, 9.12, F1 + 0.20), CLAY, 0.05)
    # the shelves of the family: books, a picture, a vase
    lo, hi, _ = unit("R", "Rak buku keluarga")
    x, z = (lo[0] + hi[0]) / 2, [p["hi"][2] for p in ALL if p["half"] == "R" and p["name"].startswith("Rak buku keluarga shelf")]
    z = sorted(z)
    for i, h in enumerate(z[1:-1]):
        y = lo[1] + 0.30 + 0.33 * (i % 2)
        books(x + 0.02, y, h, 0.40, 1.57)
        y2 = hi[1] - 0.20 if i % 2 == 0 else lo[1] + 0.17
        if i == 0:
            thing("wicker_basket_02", (x, y2, h), height=0.20, turn=1.5)
        elif i == 1:
            thing("standing_picture_frame_01", (x + 0.03, y2, h), height=0.24, turn=1.9)
        else:
            thing("ceramic_vase_01", (x, y2, h), height=0.24)
    # the table of the family, half laid
    thing("wooden_bowl_01", (6.75, 10.62, F1 + 0.75), size=(0.30, 0.30))
    for i, (dx, dy) in enumerate(((0.05, 0.02), (-0.05, 0.04), (0.0, -0.06), (0.06, -0.05))):
        thing("food_apple_01" if i % 2 else "food_lime_01", (6.75 + dx, 10.62 + dy, F1 + 0.785), height=0.075, turn=i)
    thing("ceramic_vase_03", (6.72, 11.12, F1 + 0.75), height=0.26)
    for x, y in ((6.48, 10.02), (7.02, 10.02), (6.48, 10.62)):
        disc(x, y, F1 + 0.75, 0.125, 0.018, CERAMIC)
        disc(x, y, F1 + 0.768, 0.075, 0.045, SAGE)
    # the kitchen
    thing("wooden_cutting_board", (3.62, 11.72, F1 + 0.862), size=(0.42, 0.25), turn=1.45)
    thing("pot_enamel_01", (3.66, 11.33, F1 + 0.90), size=(0.26, 0.2), turn=0.9)
    thing("vintage_electric_kettle", (3.60, 10.62, F1 + 0.862), height=0.24, turn=2.0)
    thing("potted_plant_04", (4.55, 12.36, F1 + 0.862), height=0.24)
    thing("food_lime_01", (3.60, 11.66, F1 + 0.885), height=0.06)
    towel(3.985, 11.38, F1 + 0.80, 0.30, 0.42, TERRY, "y", 0.03)
    # guests
    thing("potted_plant_02", (5.62, 7.0, F1), height=0.85)
    for x, y, m, r in ((8.30, 4.98, CLAY, 0.2), (8.52, 4.92, SAGE, -0.15)):
        slippers(x, y, F1, m, r)


def picture(n, at, wide, turn):
    thing(n, at, size=(wide, 9), turn=turn)


def family():
    small_things()
    picture("hanging_picture_frame_02", (9.75, 9.262, F1 + 1.35), 0.80, 0.0)
    picture("hanging_picture_frame_01", (9.05, 9.262, F1 + 1.28), 0.46, 0.0)


def laundry(half):
    """Some of the wash hangs on the lines above the stair"""
    lines = [p for p in ALL if p["half"] == half and p["name"].startswith("Jemuran katrol line") and p["name"].endswith("a")]
    for i, p in enumerate(lines[::2]):
        y = (p["lo"][1] + p["hi"][1]) / 2
        x0 = min(p["lo"][0], p["hi"][0]) + 0.9
        for k, (w, h, m) in enumerate(((0.55, 0.62, SHEET), (0.38, 0.50, TERRY), (0.42, 0.55, SAGE), (0.5, 0.66, LINEN))[i : i + 3]):
            curtain((x0 + k * 0.62, y), (x0 + k * 0.62 + w, y), p["lo"][2] - h, p["lo"][2] + 0.01, 1.5, 0.02)
            col.objects[-1].data.materials[0] = m


def upstairs():
    family()
    laundry("L")
    z = F2
    thing("potted_plant_02", (6.45, 7.62, z), height=0.8)
    thing("wicker_basket_02", (6.52, 9.18, z), size=(0.40, 0.32), turn=1.4)
    soft("wash", (6.40, 9.08, z + 0.10), (6.64, 9.28, z + 0.30), SHEET, 0.06)
    thing("rubber_duck_toy", (7.55, 8.55, z), height=0.09, turn=0.8)
    slippers(8.02, 9.28, z, CLAY, 1.3)


def bedroom():
    z = F2
    lo, hi, _ = unit("L", "Tempat tidur depan")
    rug(lo[0] + 0.7, hi[0] + 0.45, lo[1] - 0.35, hi[1] + 0.35, z)
    picture("hanging_picture_frame_02", (0.245, 5.2, z + 1.35), 0.85, 1.57)
    books(1.75, 5.62, z + 0.535, 0.2, 0.5, lying=True)
    slippers(2.62, 4.55, z + 0.012, SAGE, 1.9)
    lo, hi, _ = unit("L", "Meja depan")
    thing("desk_lamp_arm_01", (hi[0] - 0.22, 3.72, z + 0.75), height=0.48, turn=2.6)
    books(lo[0] + 0.32, 3.62, z + 0.75, 0.30, 3.14)
    thing("ceramic_vase_01", (lo[0] + 0.72, 3.68, z + 0.75), height=0.26)
    c = (lo[0] + hi[0]) / 2
    for dx in (-1, 1):
        for dy in (0.62, 0.98):
            soft("leg", (c + dx * 0.19 - 0.015, 3.48 + dy, z), (c + dx * 0.19 + 0.015, 3.51 + dy, z + (0.82 if dy > 0.9 else 0.43)), OAK, 0.008)
    soft("seat", (c - 0.22, 4.08, z + 0.43), (c + 0.22, 4.50, z + 0.47), LINEN, 0.02)
    soft("back", (c - 0.20, 4.465, z + 0.64), (c + 0.20, 4.49, z + 0.82), OAK, 0.008)
    lo, hi, _ = unit("L", "J6")
    for a, b in ((lo[0] - 0.22, lo[0] + 0.42), (hi[0] - 0.42, hi[0] + 0.22)):
        curtain((a, 3.60), (b, 3.60), z + 0.03, z + 2.42, 7)
    thing("potted_plant_02", (0.62, 3.95, z), height=0.8)


def garden():
    planting(back=True)
    thing("tea_set_01", (5.45, 14.12, F1 + 0.44), size=(0.4, 0.25), turn=0.2)
    slippers(7.05, 13.55, F1 - 0.02, CLAY, 0.4)
    thing("planter_pot_clay", (4.35, 13.72, F1 - 0.02), height=0.22)
    thing("potted_plant_04", (4.35, 13.72, F1 + 0.12), height=0.32)


def front():
    planting()
    for h in "LR":
        s = -1 if h == "L" else 1
        if h == "L":  # one door is shut, as somebody leaves it; the other lets the guests in
            pivot = Matrix.Translation((6 - 1.495, 4.63, 0))
            for o in [
                o
                for o in col.objects
                if o.name.startswith("P1 ")
                and (o.bound_box[0][0] + o.bound_box[6][0]) / 2 < 6
                and any(k in o.name for k in ("P1 leaf", "of the leaf", "drop seal"))
            ]:
                o.matrix_world = pivot @ Matrix.Rotation(math.radians(90), 4, "Z") @ pivot.inverted() @ o.matrix_world
        lo, hi, _ = unit(h, "J6")
        for a, b in ((lo[0] + 0.02, lo[0] + 0.42), (hi[0] - 0.42, hi[0] - 0.02)):
            curtain((a, 3.62), (b, 3.62), F2 + 0.03, F2 + 2.42, 5)
        for x, y, z, w in ((6 + s * 3.2, 4.6, F2 + 2.4, 110), (6 + s * 1.7, 5.6, F1 + 2.4, 70), (6 + s * 1.3, 8.3, F1 + 2.4, 60)):
            light((x, y, z), 0.8, w)
        slippers(6 + s * 1.15, 4.02, F1 - 0.02, CLAY, 0.2)
    thing("potted_plant_01", (6 + 2.72, 3.95, F1 - 0.02), height=1.15)
    thing("planter_pot_clay", (6 - 2.70, 4.05, F1 - 0.02), height=0.30)
    thing("potted_plant_04", (6 - 2.70, 4.05, F1 + 0.18), height=0.42)


def bath():
    # the rails stand folded up, as they do when nobody needs them
    for o in [o for o in col.objects if o.name.split(",")[0].startswith("Pegangan lipat") and "folds up" in o.name]:
        hinge = Matrix.Translation((0, 5.175, F1 + 0.66))
        o.matrix_world = hinge @ Matrix.Rotation(math.radians(88), 4, "X") @ hinge.inverted() @ o.matrix_world
    lo, hi, _ = unit("R", "Pegangan pancuran")
    towel((lo[0] + hi[0]) / 2 - 0.02, (lo[1] + hi[1]) / 2, F1 + 0.83, 0.32, 0.48, TERRY, "y", 0.045)
    lo, hi, _ = unit("R", "Kursi lipat pancuran")
    thing("rubber_duck_toy", ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2 + 0.05, hi[2] - 0.07), height=0.09, turn=2.6)
    lo, hi, _ = unit("R", "Wastafel KM bawah bowl")
    thing("potted_plant_04", (lo[0] + 0.05, lo[1] + 0.05, hi[2]), height=0.15)
    rug(9.45, 9.95, 6.15, 6.85, F1, TERRY)


def scatter(n, x0, x1, y0, y1, z, count, h, pick=None):
    obs = load(n)
    for _ in range(count):
        o = random.choice(obs)
        b = np.array([v for v in o.bound_box])
        s = random.uniform(*h) / max(1e-3, (b[:, 2].max() - b[:, 2].min()))
        q = bpy.data.objects.new(n, o.data)
        q.scale, q.rotation_euler = (s,) * 3, (0, 0, random.uniform(0, 6.28))
        x, y = random.uniform(x0, x1), random.uniform(y0, y1)
        q.location = (x, y, z(x, y) if callable(z) else z)
        col.objects.link(q)


def one(n, x, y, z, h, turn=0.0, k=None):
    """One plant of a library file that holds several"""
    obs = load(n)
    whole = [o for o in obs if "LOD0" in o.name] or obs
    o = whole[(k or 0) % len(whole)]
    b = np.array([v for v in o.bound_box])
    s = h / (b[:, 2].max() - b[:, 2].min())
    q = bpy.data.objects.new(n, o.data)
    q.scale, q.rotation_euler = (s,) * 3, (0, 0, turn)
    c = (b.min(0) + b.max(0)) / 2
    r = Matrix.Rotation(turn, 3, "Z") @ Vector((c[0] * s, c[1] * s, 0))
    q.location = (x - r.x, y - r.y, z - b[:, 2].min() * s)
    col.objects.link(q)


def planting(back=False):
    G = lambda x, y: 0.02 + max(0.0, min(y, 3.0)) / 13
    for x in (6 - 0.30, 6 + 0.30, 6 - 0.72, 6 + 0.72):
        one("shrub_03" if abs(x - 6) < 0.5 else "fern_02", x, 0.52, 0.05, 0.62 if abs(x - 6) < 0.5 else 0.42, x * 3)
    for h in (-1, 1):
        one("calathea_orbifolia_01", 6 + h * 0.86, 0.60, 0.05, 0.45, h, 4)
    scatter("grass_medium_01", 5.0, 7.0, 0.36, 2.7, G, 1600, (0.03, 0.06))
    for h in (-1, 1):  # the garden behind
        one("tree_small_02", 6 + h * 0.50, 14.51, 0.10, 2.9, h)
        one("shrub_02", 6 + h * 2.72, 14.62, 0.10, 0.75, h)
        one("fern_02", 6 + h * 0.95, 14.62, 0.10, 0.45, h)
        one("fern_02", 6 + h * 2.35, 14.68, 0.10, 0.40, 2 * h)
        one("calathea_orbifolia_01", 6 + h * 3.1, 14.6, 0.10, 0.55, h, 4)
        for u, wide in ((0.53, 0.86), (2.72, 0.80)):  # the climbers on the wall, leaf by leaf
            for _ in range(70 if back else 25):
                one(
                    "shrub_03",
                    6 + h * (u + random.uniform(-wide / 2, wide / 2)),
                    14.86,
                    random.uniform(0.85, 2.15),
                    random.uniform(0.16, 0.34),
                    random.uniform(0, 6),
                )
    if back:
        scatter("grass_medium_01", 0.2, 11.8, 13.98, 14.88, 0.10, 5000, (0.03, 0.06))


def street():
    def box(name, a, b, c, d, z0, z1, m):
        me = bpy.data.meshes.new(name)
        me.from_pydata(
            [(a, c, z0), (b, c, z0), (b, d, z0), (a, d, z0), (a, c, z1), (b, c, z1), (b, d, z1), (a, d, z1)],
            [],
            [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        )
        o = bpy.data.objects.new(name, me)
        me.materials.append(m)
        col.objects.link(o)

    box("road", -700, 700, -60, -0.62, -0.4, -0.06, ROAD)
    box("kerb", -700, 700, -0.62, 0.0, -0.4, -0.005, PAVING)
    box("lawn left", -700, -0.02, 0, 700, -0.35, 0.0, LAWN)
    box("lawn right", 12.02, 700, 0, 700, -0.35, 0.0, LAWN)
    box("lawn behind", -0.02, 12.02, 15.02, 700, -0.35, 0.0, LAWN)
    for i in range(95):
        one("tree_small_02", -34 + i * 1.7 + random.uniform(-1, 1), random.uniform(38, 60), 0, random.uniform(7, 12), i)
    for x, y, h in ((-3.4, 2.0, 5.2), (-6.5, 8, 7), (15.6, 2.6, 5.4), (18.5, 9, 7), (-12, 20, 9), (24, 18, 9), (4, 27, 10), (12, 30, 11)):
        one("tree_small_02", x, y, 0, h, x)
    for x, y in ((-0.7, 0.7), (-1.6, 1.2), (12.8, 0.8), (13.9, 1.4)):
        one("shrub_01", x, y, 0, 0.7, x)
    scatter("grass_medium_01", -7, -0.05, 0.02, 7, 0.0, 14000, (0.04, 0.09))
    scatter("grass_medium_01", 12.05, 26, 0.02, 11, 0.0, 30000, (0.04, 0.09))


people_live_here()
street() if SHOT in ("front", "garden") else None
planting() if SHOT not in ("front", "garden") else None
{"front": front, "garden": garden, "family": family, "guests": family, "dining": small_things, "upstairs": upstairs, "bedroom": bedroom, "bath": bath}[SHOT]()

# ---- sky, sun, eye
eye, at, lens, expo, sky = SHOTS[SHOT]
w = bpy.data.worlds.new("w")
sc.world, w.use_nodes = w, True
n, l = w.node_tree.nodes, w.node_tree.links
e, mp, tc = n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeMapping"), n.new("ShaderNodeTexCoord")
e.image = bpy.data.images.load(f"{AS}/tex/kloppenheim_06_puresky.hdr")
mp.inputs["Rotation"].default_value = (0, 0, math.radians(120))
l.new(tc.outputs["Generated"], mp.inputs[0])
l.new(mp.outputs[0], e.inputs[0])
l.new(e.outputs[0], n["Background"].inputs[0])
n["Background"].inputs[1].default_value = sky
s = bpy.data.lights.new("sun", "SUN")
s.energy, s.angle, s.color = 4.4, math.radians(1.2), (1, 0.82, 0.62)
so = bpy.data.objects.new("sun", s)
so.rotation_euler = (
    math.radians(58 if SHOT in ("front", "bedroom", "guests") else 36),
    0,
    math.radians({"garden": 150, "dining": 150, "upstairs": 40}.get(SHOT, -34)),
)
col.objects.link(so)
c = bpy.data.cameras.new("eye")
c.lens, c.clip_start = lens, 0.05
co = bpy.data.objects.new("eye", c)
co.location = eye
d = Vector(at) - Vector(eye)
flat = Vector((d.x, d.y, 0))
co.rotation_euler = (math.radians(90), 0, math.atan2(-d.x, d.y))  # upright lines stay upright; the look up or down is a shift of the picture
c.shift_y = (d.z / flat.length) * lens / 36
col.objects.link(co)
sc.camera = co
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "CUDA"
pr.get_devices()
for q in pr.devices:
    q.use = q.type == "CUDA"
cy = sc.cycles
cy.device, cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = "GPU", SPP, True, 0.012
cy.use_denoising, cy.denoiser, cy.max_bounces, cy.diffuse_bounces, cy.transparent_max_bounces, cy.sample_clamp_indirect = True, "OPENIMAGEDENOISE", 14, 8, 24, 8
sc.render.resolution_x, sc.render.resolution_y = WID, int(WID * 2 / 3)
sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", "AgX - Medium High Contrast", expo
if SHOT not in ("front", "garden"):  # the eye grows used to the warm light of lamps
    sc.view_settings.use_white_balance, sc.view_settings.white_balance_temperature = True, 5850
sc.render.filepath = os.path.abspath(out)
sc.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True)
