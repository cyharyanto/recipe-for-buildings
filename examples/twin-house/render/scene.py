"""The cover image: the SketchUp model with its facade layer on, rendered. Blender (bpy), Cycles.

usage: python scene.py MODEL.glb <asset folder> out.png [width] [samples]
MODEL.glb comes from the SketchUp file, through to_blender.py. The .json model works as well.
Every wall, window, board, pipe and canopy comes from the model (house.py + facade.py). This file adds only what is not
building: finishes, planting, curtains, light and the land around.
"""

import bpy, bmesh, json, math, os, random, sys
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

src, AS, out = sys.argv[1:4]
WID = int(sys.argv[4]) if len(sys.argv) > 4 else 960
SPP = int(sys.argv[5]) if len(sys.argv) > 5 else 48
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection


# ---- materials
def mat(name, color=None, tex=None, scale=1.0, rough=0.6, metal=0, tint=None, axis=None, bump=0.4, mix=0.0, emit=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if color:
        b.inputs["Base Color"].default_value = (*color, 1)
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if tex:
        co, mp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
        l.new(co.outputs["Object"], mp.inputs["Vector"])
        mp.inputs["Scale"].default_value = (1 / scale,) * 3
        if axis:
            mp.inputs["Rotation"].default_value = axis

        def img(kind, data):
            p = next((f for f in os.listdir(f"{AS}/tex") if f.startswith(f"{tex}_{kind}")), None)
            if not p:
                return None
            i = n.new("ShaderNodeTexImage")
            i.image = bpy.data.images.load(f"{AS}/tex/{p}")
            i.projection = "BOX"
            i.projection_blend = 0.15
            if data:
                i.image.colorspace_settings.name = "Non-Color"
            l.new(mp.outputs["Vector"], i.inputs["Vector"])
            return i

        d = img("diff", False)
        if d:
            o = d.outputs["Color"]
            if tint:
                x = n.new("ShaderNodeMix")
                x.data_type = "RGBA"
                x.blend_type = "MIX"
                x.inputs["Factor"].default_value = mix
                l.new(o, x.inputs[6])
                x.inputs[7].default_value = (*tint, 1)
                o = x.outputs[2]
            l.new(o, b.inputs["Base Color"])
        r = img("rough", True)
        if r:
            l.new(r.outputs["Color"], b.inputs["Roughness"])
        q = img("nor", True)
        if q:
            k = n.new("ShaderNodeNormalMap")
            k.inputs["Strength"].default_value = bump
            l.new(q.outputs["Color"], k.inputs["Color"])
            l.new(k.outputs["Normal"], b.inputs["Normal"])
    return m


V90 = (0, math.radians(90), 0)
PLASTER = mat("plaster", tex="white_plaster_02", scale=2.2, tint=(0.80, 0.76, 0.69), mix=0.55, bump=0.5)
OAK = mat("oak", tex="oak_veneer_01", scale=1.1, tint=(0.52, 0.33, 0.18), mix=0.35, axis=V90, bump=0.3)
OAKH = mat("oak flat", tex="oak_veneer_01", scale=1.1, tint=(0.52, 0.33, 0.18), mix=0.35, bump=0.3)
ROOF = mat("roof", color=(0.032, 0.033, 0.035), rough=0.55, metal=0.15)
BLACK = mat("black steel", color=(0.018, 0.018, 0.02), rough=0.38, metal=0.5)
STONE = mat("paving", tex="concrete_floor_02", scale=2.4, tint=(0.55, 0.53, 0.49), mix=0.35)
SLABS = mat("stepping stone", tex="concrete_floor_02", scale=1.6, tint=(0.62, 0.60, 0.56), mix=0.5)
ROAD = mat("road", tex="asphalt_02", scale=3, tint=(0.20, 0.20, 0.20), mix=0.25)
LAWN = mat("lawn", tex="grass_ground", scale=2.0, tint=(0.075, 0.125, 0.028), mix=0.8)
PEB = mat("pebbles", tex="clean_pebbles", scale=0.9, bump=1)
INNER = mat("inside wall", color=(0.72, 0.64, 0.54), rough=0.9)
FLOOR = mat("inside floor", tex="oak_veneer_01", scale=1.4)
LINEN = mat("linen", color=(0.86, 0.80, 0.70), rough=0.95)
WHITE = mat("white metal", color=(0.72, 0.72, 0.70), rough=0.45)
CLOTH = mat("cloth", color=(0.70, 0.66, 0.58), rough=0.95)
SAGE = mat("sage cloth", color=(0.36, 0.39, 0.32), rough=0.95)
LAMP = mat("lamp", color=(1, 0.62, 0.32), emit=14)
GLASS = bpy.data.materials.new("glass")
GLASS.use_nodes = True
g = GLASS.node_tree
g.nodes.clear()
o_ = g.nodes.new("ShaderNodeOutputMaterial")
mx = g.nodes.new("ShaderNodeMixShader")
tr = g.nodes.new("ShaderNodeBsdfTransparent")
gl = g.nodes.new("ShaderNodeBsdfGlossy")
fr_ = g.nodes.new("ShaderNodeFresnel")
gl.inputs["Roughness"].default_value = 0.01
tr.inputs["Color"].default_value = (0.93, 0.96, 0.95, 1)
fr_.inputs["IOR"].default_value = 1.6
g.links.new(fr_.outputs[0], mx.inputs[0])
g.links.new(tr.outputs[0], mx.inputs[1])
g.links.new(gl.outputs[0], mx.inputs[2])
g.links.new(mx.outputs[0], o_.inputs[0])
# linen lets light through
b_ = LINEN.node_tree.nodes["Principled BSDF"]
b_.inputs["Transmission Weight"].default_value = 0.0
b_.inputs["Subsurface Weight"].default_value = 0.0
tl = LINEN.node_tree.nodes.new("ShaderNodeBsdfTranslucent")
tl.inputs["Color"].default_value = (0.95, 0.85, 0.70, 1)
m2 = LINEN.node_tree.nodes.new("ShaderNodeMixShader")
m2.inputs[0].default_value = 0.5
LINEN.node_tree.links.new(b_.outputs[0], m2.inputs[1])
LINEN.node_tree.links.new(tl.outputs[0], m2.inputs[2])
LINEN.node_tree.links.new(m2.outputs[0], LINEN.node_tree.nodes["Material Output"].inputs[0])


# ---- geometry
PARTS = []  # every solid, for check_scene.py


def add(name, verts, faces, m, bevel=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    me.materials.append(m)
    col.objects.link(o)
    PARTS.append(o)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width = bevel
        b.segments = 2
        b.limit_method = "ANGLE"
    return o


def prism(p, m, bevel=0):
    if "faces" in p:
        return add(p["name"], p["points"], p["faces"], m, bevel)
    rings = [p["outline"]] + p["holes"]
    v = Vector(p["vec"])
    pts = [Vector(q) for r in rings for q in r]
    n = len(pts)
    tri = tessellate_polygon([[Vector(q) for q in r] for r in rings]) if p["holes"] or len(p["outline"]) > 4 else [tuple(range(len(p["outline"])))]
    faces = [tuple(t) for t in tri] + [tuple(i + n for i in reversed(t)) for t in tri]
    i = 0
    for r in rings:
        k = len(r)
        faces += [(i + a, i + (a + 1) % k, i + n + (a + 1) % k, i + n + a) for a in range(k)]
        i += k
    return add(p["name"], pts + [q + v for q in pts], faces, m, bevel)


def box(name, x0, x1, y0, y1, z0, z1, m, bevel=0.004, both=True):
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    for s in (0, 1) if both else (0,):
        a, b = (x0, x1) if not s else (12 - x1, 12 - x0)
        add(name, [(a, y0, z0), (b, y0, z0), (b, y1, z0), (a, y1, z0), (a, y0, z1), (b, y0, z1), (b, y1, z1), (a, y1, z1)], f, m, bevel)


def from_glb(path):
    """The solids of a file that to_blender.py made, taken out of Blender again as names, points and flat faces."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    new, out = [o for o in bpy.data.objects if o not in before], []
    for o in new:
        if o.type != "MESH":
            continue
        b = bmesh.new()
        b.from_mesh(o.data)
        b.transform(o.matrix_world)
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5)
        bmesh.ops.dissolve_limit(b, angle_limit=0.002, verts=b.verts, edges=b.edges)  # triangles of one flat side become one face again
        b.verts.index_update()
        k = o.data
        out.append(
            dict(
                name=k["part"],
                tag=k["tag"],
                material=k["material"],
                group=k["group"],
                points=[v.co.copy() for v in b.verts],
                faces=[tuple(v.index for v in f.verts) for f in b.faces],
            )
        )
        b.free()
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    return dict(parts=out)


D = from_glb(src) if src.endswith(".glb") else json.load(open(src))
SKIP = ("18", "19", "30", "31", "32", "33", "34", "35", "36", "37", "38")  # furniture, what comes later, buried or indoor services
SHOW = ("Talang tegak", "Talang kanopi", "AC outdoor", "KWH", "L14", "L28", "BEL", "V1", "EV ", "Pipa AC2", "Carport balcony channel", "Udara")
for p in D["parts"]:
    n, t, q = p["name"], p["tag"], p["material"]
    if t[:2] in SKIP and not any(k in n for k in SHOW) or n.endswith("swing") or n.startswith("Car "):
        continue
    if p["group"] == "Existing site" and n in ("Road", "Verge", "Kerb"):
        continue  # carried on to the horizon below
    if n.startswith("L1 ") or n in ("Yard paving",):
        continue
    if q == "Glass":
        m = GLASS
    elif q == "Facade oak":
        m = OAKH if any(k in n for k in ("soffit", "batten", "cap", "seat")) else OAK
    elif q in ("Facade black steel", "Frame dark", "Canopy"):
        m = BLACK
    elif q == "Facade roof sheet" or n.startswith("Roof,"):
        m = ROOF
    elif q == "Facade stone" or n.startswith("Entrance landing"):
        m = SLABS
    elif q in ("Garden", "Open ground"):
        m = LAWN
    elif q == "Concrete" and t[:2] in ("01", "02"):
        m = STONE
    elif q == "Door solid wood":
        m = OAK
    elif n.startswith(("Pipa AC", "Kondensat", "Saringan balkon")):
        m = PLASTER  # painted like the wall
    elif q in ("Pipe storm", "Steel"):
        m = BLACK if "Flashing" not in n or "roof" in n else PLASTER
    elif q == "Light on":
        m = LAMP
    elif q in ("Timber", "Door engineered"):
        m = OAKH
    elif q in ("Device white", "Fittings"):
        m = WHITE
    elif q == "Fabric":
        m = CLOTH
    elif q == "Sofa sage":
        m = SAGE
    elif q == "Plinth":
        m = STONE
    elif t[:2] == "02" and q == "Floor tile":
        m = FLOOR
    else:
        m = PLASTER
    prism(p, m, 0 if m in (GLASS, LAWN, PLASTER, OAK, OAKH, ROOF) else 0.003)
box("pebble strip", 0.1, 3.0, 2.36, 2.5, -0.12, -0.085, PEB, 0)

# street
for n, a, b, c0, c1, z0, z1, m in (
    ("lawn left", -700, -3, 0, 700, -0.35, -0.15, LAWN),
    ("lawn right", 15, 700, 0, 700, -0.35, -0.15, LAWN),
    ("lawn behind", -3, 15, 15, 700, -0.35, -0.15, LAWN),
    ("verge left", -700, -3, -1.1, 0, -0.35, -0.15, LAWN),
    ("verge right", 15, 700, -1.1, 0, -0.35, -0.15, LAWN),
    ("verge front left", -3, 2.95, -1.1, -0.85, -0.35, -0.15, LAWN),
    ("verge front right", 9.05, 15, -1.1, -0.85, -0.35, -0.15, LAWN),
    ("crossing apron", 2.95, 9.05, -1.1, -0.85, -0.35, -0.13, STONE),
    ("kerb", -700, 700, -1.25, -1.1, -0.35, -0.13, STONE),
    ("road", -700, 700, -60, -1.25, -0.4, -0.20, ROAD),
):
    box(n, a, b, c0, c1, z0, z1, m, 0, False)


# inside: warm rooms behind linen
def light(x, y, z, s, e, c=(1, 0.72, 0.45)):
    for a in (x, 12 - x):
        l = bpy.data.lights.new("room", "AREA")
        l.energy = e * 1.9
        l.size = s
        l.color = c
        o = bpy.data.objects.new("room", l)
        o.location = (a, y, z)
        col.objects.link(o)


light(1.5, 4.0, 2.78, 1.2, 55)
light(1.5, 4.0, 6.0, 1.2, 60)
light(4.4, 6.6, 2.55, 1.4, 90)
light(3.4, 6.5, 6.0, 0.6, 30)
light(4.9, 6.3, 6.0, 0.6, 18)
light(4.5, 10.0, 2.75, 1.4, 60)
light(4.5, 3.9, 2.42, 0.3, 10)
light(1.5, 2.2, 5.75, 0.25, 3)
light(4.4, 4.75, 6.95, 0.3, 6)


def curtain(x0, x1, y, z0, z1):
    for a, b in ((x0, x1), (12 - x1, 12 - x0)):
        n = 60
        v = []
        for i in range(n + 1):
            xx = a + (b - a) * i / n
            yy = y + 0.03 * math.sin(i * 1.35)
            v += [(xx, yy, z0), (xx, yy, z1)]
        o = add("curtain", v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)], LINEN)
        for q in o.data.polygons:
            q.use_smooth = True


curtain(0.55, 1.05, 2.74, 0.22, 2.6)
curtain(1.95, 2.45, 2.74, 0.22, 2.6)
curtain(0.55, 0.95, 2.74, 3.32, 5.7)
curtain(2.05, 2.45, 2.74, 3.32, 5.7)


# ---- plants
def load(n):
    p = f"{AS}/assets/{n}/{n}.blend"
    with bpy.data.libraries.load(p, link=False) as (a, b):
        b.objects = a.objects
    obs = {o.name: o for o in b.objects if o and o.type == "MESH"}
    if f"{n}_LOD0" in obs:
        return [[obs[f"{n}_LOD0"]]]  # one whole tree
    if n == "pachira_aquatica_01":
        return [[obs[f"{n}_bark_{k}"], obs[f"{n}_leaves_{k}"]] for k in "dc"]
    if n == "potted_plant_04":
        return [[o for o in obs.values()]]
    return [
        [o]
        for k, o in obs.items()
        if ("LOD" not in k or k.endswith("LOD0"))
        and "geo" not in k
        and k != "leaf_UV"
        and (n != "grass_medium_01" or any(q in k for q in ("tiny", "small", "mid")))
    ]


LIB = {
    n: load(n)
    for n in (
        "tree_small_02",
        "island_tree_02",
        "shrub_01",
        "shrub_02",
        "shrub_03",
        "fern_02",
        "grass_medium_01",
        "pachira_aquatica_01",
        "potted_plant_04",
        "boulder_01",
        "calathea_orbifolia_01",
        "searsia_lucida",
    )
}


def dims(o):
    b = [Vector(c) for c in o.bound_box]
    return min(c.z for c in b), max(c.z for c in b), sum(((c.x) for c in b)) / 8, sum((c.y) for c in b) / 8


bpy.context.view_layer.update()


def world_box(o):
    c = np.array([o.matrix_world @ Vector(q) for q in o.bound_box])
    return c.min(0), c.max(0)


SOIL = ("Plot ground", "Front garden", "lawn", "verge", "pebble strip")
SOLID = [(o.name, *world_box(o)) for o in PARTS if not o.name.startswith(SOIL)]
LO, HI = np.array([q[1] for q in SOLID]), np.array([q[2] for q in SOLID])
SAMPLE = {}


def cloud(o, most=6000):
    if o.name not in SAMPLE:
        v = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3)
        SAMPLE[o.name] = v[:: max(1, len(v) // most)]
    return SAMPLE[o.name]


def ground(x, y):
    if y < -1.1 or 3 < x < 9 and y < 5:
        return None
    return -0.15 if y < 0 or not 0 < x < 12 else -0.14 + 0.02 * y if y < 2.4 else -0.15


PLANTS, SKIPPED = [], []


def hits(n, x, y, h, z, r, pick, pad=0.015):
    """Names of the solids that this plant would enter, or come within `pad` of."""
    lo, hi = min(dims(o)[0] for o in pick), max(dims(o)[1] for o in pick)
    cx, cy = dims(pick[0])[2:]
    s_ = h / (hi - lo)
    c, k = math.cos(r), math.sin(r)
    out = set()
    for o in pick:
        p = cloud(o)
        q = np.c_[x + s_ * ((p[:, 0] - cx) * c - (p[:, 1] - cy) * k), y + s_ * ((p[:, 0] - cx) * k + (p[:, 1] - cy) * c), z + s_ * (p[:, 2] - lo)]
        a, b = q.min(0) - pad, q.max(0) + pad
        for i in np.flatnonzero(((LO < b) & (HI > a)).all(1)):
            if ((q > LO[i] - pad) & (q < HI[i] + pad)).all(1).any():
                out.add(SOLID[i][0].split(".")[0])
    return out


def put(n, x, y, h, z=None, k=None, rot=None, free=True, on=None):
    """One plant, h metres tall, its foot on the ground or in the pot named `on`. Refuses a place where it would enter a solid."""
    obs = LIB[n]
    pick = obs[k % len(obs)] if k is not None else random.choice(obs)
    r = random.uniform(0, 6.28) if rot is None else rot
    z = ground(x, y) if z is None else z
    if z is None:
        SKIPPED.append((n, "no soil"))
        return False
    if free:
        bad = {b for b in hits(n, x, y, h, z, r, pick) if b != on}
        if bad:
            SKIPPED.append((n, round(x, 2), round(y, 2), sorted(bad)[:3]))
            return False
    lo, hi = min(dims(o)[0] for o in pick), max(dims(o)[1] for o in pick)
    cx, cy = dims(pick[0])[2:]
    s_ = h / (hi - lo)
    for o in pick:
        q = bpy.data.objects.new(n, o.data)
        q.scale = (s_,) * 3
        q.rotation_euler = (0, 0, r)
        col.objects.link(q)
        q.location = (x - s_ * (cx * math.cos(r) - cy * math.sin(r)), y - s_ * (cx * math.sin(r) + cy * math.cos(r)), z - lo * s_)
    PLANTS.append((n, x, y, z, h, on))
    return True


def must(*a, **k):
    assert put(*a, **k), ("this plant has no free place", SKIPPED[-1])


def near(n, x, y, h, spread=0.5, tries=60, **k):
    """A shrub as close to the wished spot as it fits, away from the other shrubs."""
    for t in range(tries):
        d = spread * t / tries
        a, b = x + random.uniform(-d, d), y + random.uniform(-d, d)
        if any(p[0] != "grass_medium_01" and p[3] < 1 and (p[1] - a) ** 2 + (p[2] - b) ** 2 < (0.28 * (p[4] + h)) ** 2 and p[4] < 3 for p in PLANTS):
            continue
        if put(n, a, b, h, **k):
            return
    print("left out:", n, x, y)


must("tree_small_02", -3.5, 1.6, 6.0, rot=1.0)
must("tree_small_02", 15.3, 2.6, 5.4, rot=3.2)
near("island_tree_02", -0.95, 0.75, 2.2, rot=2.4, k=0)
near("island_tree_02", 12.5, 0.85, 2.1, rot=0.6, k=0)
for i in range(110):
    put("tree_small_02", -30 + i * 1.6 + random.uniform(-1, 1), random.uniform(42, 62), random.uniform(7, 12))
for i in range(90):
    put("shrub_02", -28 + i * 1.8 + random.uniform(-0.6, 0.6), random.uniform(36, 41), random.uniform(1.6, 3.2))
for x, y, h in ((-12, 26, 11), (-4, 30, 12), (5, 32, 11), (14, 29, 12), (23, 27, 11), (31, 32, 13), (-21, 31, 12), (20, 17, 7), (-9, 13, 7)):
    put("tree_small_02", x, y, h)
for x, y, h, n in (
    (0.35, 1.55, 0.6, "shrub_02"),
    (2.65, 1.5, 0.45, "shrub_03"),
    (2.4, 0.45, 0.45, "shrub_02"),
    (11.65, 1.55, 0.6, "shrub_02"),
    (9.35, 1.5, 0.45, "shrub_03"),
    (9.6, 0.4, 0.45, "shrub_01"),
    (11.4, 0.4, 0.5, "shrub_03"),
    (0.3, 0.3, 0.5, "shrub_01"),
    (-1.9, 0.6, 0.6, "shrub_01"),
    (13.4, 0.7, 0.6, "shrub_01"),
):
    near(n, x, y, h)
must("boulder_01", 1.75, 1.0, 0.30)
must("boulder_01", 10.25, 1.0, 0.34)
for x in (0.4, 0.55, 2.3, 2.6, 9.4, 9.7, 11.45, 11.6):
    near("fern_02", x, random.uniform(0.5, 1.7), random.uniform(0.22, 0.32))
for x in (5.5, 6.5):
    box("planter", x - 0.19, x + 0.19, 4.11, 4.49, -0.02, 0.40, SLABS, 0.02, False)
    must("pachira_aquatica_01", x, 4.3, 1.25, 0.40, k=0, rot=1.2 if x < 6 else 4.3, on="planter")
for x in (5.6, 6.4):
    box("balcony planter", x - 0.16, x + 0.16, 4.05, 4.37, 3.285, 3.60, SLABS, 0.02, False)
    must("calathea_orbifolia_01", x, 4.2, 0.5, 3.60, k=4, on="balcony planter")
no = [(a - 0.1, b + 0.1, c - 0.1, d + 0.1) for a, b, c, d in [(2.25, 2.95, 0.10 + 0.46 * i, 0.46 + 0.46 * i) for i in range(4)]] + [(1.3, 2.5, 1.88, 2.5)]
no += [(12 - b, 12 - a, c, d) for a, b, c, d in no]


def tufts(x0, x1, y0, y1, n, h):
    for _ in range(n):
        x, y = random.uniform(x0, x1), random.uniform(y0, y1)
        if any(a < x < b and c < y < d for a, b, c, d in no):
            continue
        put("grass_medium_01", x, y, random.uniform(*h), free=False)


tufts(0.1, 2.88, 0.08, 2.30, 5000, (0.04, 0.08))
tufts(9.12, 11.9, 0.08, 2.30, 5000, (0.04, 0.08))
tufts(-6, 3.35, -1.0, -0.06, 9000, (0.04, 0.09))
tufts(8.65, 26, -1.0, -0.06, 14000, (0.04, 0.09))
tufts(-9, -0.1, 0.05, 10, 26000, (0.05, 0.11))
tufts(12.1, 30, 0.05, 13, 46000, (0.05, 0.12))
print("plants", len([p for p in PLANTS if p[0] != "grass_medium_01"]), "tufts", len([p for p in PLANTS if p[0] == "grass_medium_01"]), "refused", len(SKIPPED))

if os.environ.get("CHECK"):
    dg = bpy.context.evaluated_depsgraph_get()
    bpy.context.view_layer.update()
    P = {}
    for i, o in enumerate(PARTS):
        me = o.data
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3) + np.array(o.matrix_world.translation, np.float32)
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", t)
        P[f"{i}|{o.name}"] = v[t.reshape(-1, 3)]
    np.savez(os.environ["CHECK"], **P)
    json.dump(PLANTS, open(os.environ["CHECK"].replace(".pieces.npz", ".plants.json"), "w"))
    sys.exit()

# ---- sky, sun, camera
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
n, l = w.node_tree.nodes, w.node_tree.links
e = n.new("ShaderNodeTexEnvironment")
e.image = bpy.data.images.load(f"{AS}/tex/" + os.environ.get("SKY", "kloppenheim_06_puresky") + ".hdr")
mp = n.new("ShaderNodeMapping")
tc = n.new("ShaderNodeTexCoord")
mp.inputs["Rotation"].default_value = (0, 0, math.radians(float(os.environ.get("SKYROT", 120))))
l.new(tc.outputs["Generated"], mp.inputs[0])
l.new(mp.outputs[0], e.inputs[0])
l.new(e.outputs[0], n["Background"].inputs[0])
n["Background"].inputs[1].default_value = float(os.environ.get("SKYK", 0.9))
s = bpy.data.lights.new("sun", "SUN")
s.energy = float(os.environ.get("SUN", 4.6))
s.angle = math.radians(1.2)
s.color = (1, 0.80, 0.58)
so = bpy.data.objects.new("sun", s)
so.rotation_euler = (math.radians(66), 0, math.radians(-38))
col.objects.link(so)
c = bpy.data.cameras.new("cam")
c.lens = 27
c.shift_y = 0.165
c.shift_x = 0.0
co = bpy.data.objects.new("cam", c)
co.location = (0.6, -10.6, 1.65)
co.rotation_euler = (math.radians(90), 0, math.radians(-21))
col.objects.link(co)
sc.camera = co
c.dof.use_dof = False
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "CUDA"
pr.get_devices()
for d in pr.devices:
    d.use = d.type == "CUDA"
cy = sc.cycles
cy.device = "GPU"
cy.samples = SPP
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.012
cy.use_denoising = True
cy.denoiser = "OPENIMAGEDENOISE"
cy.max_bounces = 10
cy.transparent_max_bounces = 24
cy.sample_clamp_indirect = 6
sc.render.resolution_x = WID
sc.render.resolution_y = int(WID * 2 / 3)
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = float(os.environ.get("EXPO", 0.5))
sc.render.filepath = os.path.abspath(out)
sc.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True)
